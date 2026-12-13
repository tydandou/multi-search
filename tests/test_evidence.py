"""通过 CLI 验证筛选和出处，所有社交平台内容均为合成样例。"""

import json
from contextlib import redirect_stdout
from html.parser import HTMLParser
import io
from pathlib import Path
import runpy
import subprocess
import sys
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "skills/multi-search/scripts/evidence.py"
POST = "https://www.xiaohongshu.com/explore/0123456789abcdef01234567"


def run(*args, data=None, success=True):
    result = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True,
                            input=json.dumps(data, ensure_ascii=False).encode(), timeout=10)
    if (result.returncode == 0) != success:
        raise AssertionError((result.returncode, result.stderr))
    return result.stdout.decode("utf-8")


def intake(kind, data, *args, site="xiaohongshu"):
    return json.loads(run("screen", site, kind, *args, data=data))


class EvidenceTest(unittest.TestCase):
    def test_login_catalog_and_aliases(self):
        listing = run("login")
        for label in ["小红书", "百度", "微博", "抖音", "X", "Reddit", "Discord", "Google",
                      "GitHub", "V2EX", "Hacker News", "掘金", "千问", "Kimi"]:
            self.assertIn(f"[{label}](https://", listing)
        short = run("login", "小红书", "xiaohongshu", "X", "推特", "twitter", "B站")
        self.assertEqual(short.count("https://"), 3)
        self.assertNotIn("https://weibo.com", short)
        self.assertIn("https://x.com/", short)
        for flag in ("--open", "--opencli"):
            run("login", flag, success=False)
        run("login", "小红书", "https://example.org", success=False)

    def test_offline_login_page(self):
        links = []

        class Links(HTMLParser):
            def handle_starttag(self, tag, attrs):
                if tag == "a":
                    links.append(dict(attrs)["href"])

        page = run("login", "--html")
        Links().feed(page)
        self.assertNotIn("<script", page)
        self.assertEqual(len(set(links)), len(links))
        self.assertEqual(len(links), run("login").count("](https://"))
        for link in links:
            self.assertTrue(link.startswith("https://"))

    def test_opencli_login_uses_new_tabs_and_retains_links_on_failure(self):
        main = runpy.run_path(str(SCRIPT))["main"]
        output = io.StringIO()
        with patch.dict(main.__globals__, show_browser=lambda requested: "primary"), \
                patch.object(sys, "argv", ["evidence.py", "login", "微博", "weibo", "X", "--opencli"]), \
                patch("shutil.which", return_value="opencli"), patch("webbrowser.open_new_tab") as default, \
                patch("subprocess.run", side_effect=[subprocess.CompletedProcess([], 0),
                      subprocess.TimeoutExpired("opencli", 20)]) as launch, redirect_stdout(output):
            with self.assertRaises(SystemExit) as result:
                main()
        self.assertEqual(result.exception.code, 1)
        default.assert_not_called()
        self.assertEqual(launch.call_count, 2)
        for call, url in zip(launch.call_args_list, ["https://weibo.com/", "https://x.com/i/flow/login"]):
            self.assertEqual(call.args[0][1:3], ["--profile", "primary"])
            self.assertEqual(call.args[0][-3:], ["tab", "new", url])
            self.assertIn(url, output.getvalue())

    def browser_cli(self, args, profiles, failed=False, config=None):
        """隔离本机 OpenCLI 和浏览器，只检查最终会打开哪些页面。"""
        main = runpy.run_path(str(SCRIPT))["main"]
        output = io.StringIO()
        status = {"ok": True, "profiles": [{"contextId": p, "extensionConnected": True} for p in profiles]}
        with patch.object(sys, "argv", ["evidence.py", *args]), patch.dict("os.environ", clear=True), \
                patch("pathlib.Path.home", return_value=SCRIPT.parent), \
                patch("pathlib.Path.read_text", return_value=json.dumps(config or {})), \
                patch("shutil.which", return_value="opencli"), patch("http.client.HTTPConnection") as conn, \
                patch.dict(main.__globals__, browser_name=lambda: "Google Chrome",
                           default_browser=lambda: "Microsoft Edge"), \
                patch("webbrowser.open_new_tab") as default, patch("subprocess.run") as launch, \
                redirect_stdout(output):
            response = conn.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(status).encode()
            launch.return_value.returncode = 0
            if failed:
                with self.assertRaises(SystemExit) as result:
                    main()
                self.assertNotEqual(result.exception.code, 0)
            else:
                main()
        default.assert_not_called()
        return output.getvalue(), [c.args[0] for c in launch.call_args_list], conn.call_count

    def test_report_only_opens_blocked_sites_once_in_original_profile(self):
        args = ["report", "小红书:search:OK", "小红书:comments:AUTH_REQUIRED",
                "xiaohongshu:comments:AUTH_REQUIRED", "微博:search:NOT_FOUND",
                "X:search:RATE_LIMITED", "B站:comments:OK", "知乎:search:CAPTCHA",
                "抖音:search:AUTH_REQUIRED", "--profile", "work"]
        config = {"aliases": {"work": "p2"}}
        output, calls, probes = self.browser_cli(args, ["p1", "p2"], config=config)
        self.assertIn("Google Chrome", output)
        self.assertIn("Microsoft Edge", output)
        self.assertEqual(output.count("|小红书|"), 2)
        self.assertEqual((calls, probes), ([], 1))
        _, calls, probes = self.browser_cli([*args, "--opencli"], ["p1", "p2"], config=config)
        self.assertEqual(probes, 1)
        self.assertEqual([c[-1] for c in calls], ["https://www.xiaohongshu.com/explore",
                                                 "https://www.douyin.com/"])
        self.assertTrue(all(c[1:3] == ["--profile", "p2"] for c in calls))

    def test_browser_ambiguous_missing_or_changed_never_falls_back(self):
        args = ["login", "小红书", "--opencli"]
        for profiles, extra in [([], []), (["p1", "p2"], []), (["p1"], ["--profile", "p2"]),
                                (["bad&cmd"], [])]:
            output, calls, _ = self.browser_cli(args + extra, profiles, failed=True)
            self.assertFalse(calls)
            self.assertIn("https://www.xiaohongshu.com/", output)

    def test_success_and_empty_report_do_not_probe_browser(self):
        output, calls, probes = self.browser_cli(["report", "微博:search:EMPTY_RESULT",
                                                 "X:search:OK", "--opencli"], [])
        self.assertEqual((calls, probes), ([], 0))
        self.assertNotIn("全部打开", output)
        run("report", "https://example.org:comments:AUTH_REQUIRED", success=False)

    def test_recheck_requires_operation_specific_fields(self):
        self.assertEqual(intake("search", [{"url": POST, "title": "题"}])["check"], "OK")
        self.assertEqual(intake("search", [{"title": "只有标题"}])["check"], "MISSING_FIELDS")
        self.assertEqual(intake("comments", [{"comments": 20}])["check"], "MISSING_FIELDS")
        self.assertEqual(intake("comments", [])["check"], "EMPTY_RESULT")
        self.assertEqual(intake("comments", [{"author": "甲", "text": "反馈"}])["check"], "OK")
        self.assertEqual(intake("detail", [{"field": "title", "value": "题"}])["check"], "MISSING_FIELDS")
        self.assertEqual(intake("detail", [{"field": "content", "value": "正文"}])["check"], "OK")
        self.assertEqual(intake("ai", {"answer": "无出处"})["check"], "EMPTY_RESULT")
        self.assertEqual(intake("comments", {"error": "sensitive"})["check"], "UNKNOWN")

    def test_known_login_error_only(self):
        for code in ("NEED_LOGIN", "LOGIN_REQUIRED"):
            self.assertIn("x.com", intake("search", None, "--error", code, site="X")["entry"])
        for code in ("TIMEOUT", "RATE_LIMITED", "BROWSER_CONNECT", "PERMISSION_DENIED"):
            self.assertNotIn("entry", intake("comments", None, "--error", code, site="微博"))

    def test_login_links_once_without_launch(self):
        result = run("login", "xiaohongshu", "weibo", "xiaohongshu")
        self.assertEqual(result.count("https://www.xiaohongshu.com/"), 1)
        self.assertIn("https://weibo.com/", result)
        run("login", "https://example.com", success=False)

    def test_login_and_verification(self):
        login = intake("comments", {"error": {"code": "AUTH_REQUIRED"}})
        self.assertIn("xiaohongshu.com", login["entry"])
        gate = intake("search", None, "--error", "AUTH_REQUIRED", site="douyin")
        self.assertIn("验证", gate["state"])
        self.assertIn("验证", intake("detail", None, "--error", "SECURITY_BLOCK")["state"])

    def test_empty_not_login(self):
        for batch in ([], {"error_code": "NOT_FOUND"}, {"error": {"code": "EMPTY_RESULT"}}):
            response = intake("search", batch, site="weibo")
            self.assertNotIn("entry", response)
            self.assertIn("未确认", response["state"])

    def test_failed_query_does_not_echo_secrets(self):
        result = intake("search", {"code": "AUTH_REQUIRED", "message": "Cookie: sensitive"})
        self.assertEqual(result["state"], "需登录")
        self.assertNotIn("sensitive", str(result))

    def test_repeated_copy_is_quarantined_even_without_ad_labels(self):
        copy = "这台机器是我今年买过最方便的家电每天回家它都把地板打扫得一尘不染"
        rows = [{"author": "甲", "text": copy}, {"author": "乙", "text": copy + "！"}]
        result = intake("comments", rows, "--parent", POST)
        self.assertEqual(result["counts"], {"hold": 2})

    def test_ai_citations_only(self):
        response = intake("ai", [{"answer": "虚构结果", "sources": [
            {"url": POST + "?xsec_token=secret", "title": "实测", "author": "甲"}]}])
        self.assertEqual(response["counts"], {"lead": 1})
        self.assertEqual(response["items"][0]["url"], POST)
        self.assertNotIn("虚构结果", str(response))
        self.assertEqual(intake("ai", {"answer": "未引证"})["total"], 0)

    def test_baidu(self):
        result = intake("ai", {"references": [{"website": "出版社", "date": "2025-10-10",
                        "url": "https://example.org/story?id=27&utm_source=baidu",
                        "content": "摘要"}]}, site="baidu")
        self.assertEqual(result["items"][0]["url"], "https://example.org/story?id=27")
        self.assertEqual(result["items"][0]["status"], "lead")

    def test_native_detail_and_secret_removal(self):
        fields = [{"field": k, "value": v} for k, v in [
            ("title", "半年体验"), ("author", "用户甲"), ("content", "刷头坏了 " + POST + "?xsec_token=secret")]]
        result = intake("detail", fields, "--parent", POST)
        self.assertNotIn("secret", str(result))
        self.assertEqual(result["counts"], {"candidate": 1})
        self.assertEqual(intake("detail", fields)["counts"], {"hold": 1})

    def test_promotion_and_ambiguity(self):
        comments = [
            {"text": "#广告 真实分享"}, {"text": "品牌方赠送的样机"},
            {"text": "体验", "is_ad": True}, {"text": "Paid partnership with Maker"},
            {"text": "测评 ＃ａｄ"}, {"text": "合作", "paid_partnership": "true"},
            {"text": "点橱窗领券"}, {"text": "送测体验"}, {"text": "link in bio"},
            {"text": "商家说好评返现，我拒绝了"}, {"text": "优惠\u200b码在主页"},
            {"text": "商品链接", "purchase_url": "https://example.org/product"},
            {"text": "自购无广，三周后返修"}, {"text": "每天使用，清洁很方便"},
            {"text": "请登录后查看这个报错是我的使用痛点"},
        ]
        rows = [dict(author=str(i), **r) for i, r in enumerate(comments)]
        result = intake("comments", rows, "--parent", POST)
        statuses = [it["status"] for it in result["items"]]
        self.assertEqual(statuses, ["excluded"] * 6 + ["hold"] * 6 + ["candidate"] * 3)
        self.assertEqual(sum(result["counts"].values()), len(rows))

    def test_distinct_comments_and_duplicate(self):
        a = {"text": "我的也坏了", "author": "甲", "time": "昨天", "comment_id": 1}
        result = intake("comments", [a, dict(a, comment_id=2), a], "--parent", POST)
        self.assertEqual(result["counts"], {"candidate": 2, "duplicate": 1})
        self.assertEqual(result["items"][0]["published"], "昨天")

    def test_bad_link_or_input(self):
        result = intake("detail", [{"url": u, "text": "使用", "author": "甲"} for u in
                                    ["javascript:void(0)", "https://user:key@host/path", ""]])
        self.assertEqual(result["counts"], {"hold": 3})
        run("screen", "xiaohongshu", "detail", data=["意外返回内容"], success=False)

    def test_search_never_counts_as_experience(self):
        result = intake("search", [{"title": "半年体验", "author": "作者", "url": POST}])
        self.assertEqual(result["counts"], {"lead": 1})


if __name__ == "__main__":
    unittest.main()
