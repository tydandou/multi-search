"""Multi-Search 本地入口。只处理已有检索结果，不读凭据，不发起检索。"""

import argparse
from html import escape
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unicodedata
import webbrowser
from collections import Counter
from datetime import datetime, timezone
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


# 只开放已知站点首页或官方登录页，绝不根据报错或帖子里的链接打开登录页。
SITES = {
    "xiaohongshu": ("小红书", "https://www.xiaohongshu.com/explore", "点登录，使用小红书 App 扫码"),
    "weibo": ("微博", "https://weibo.com/", "点登录，用微博 App 扫码或账号登录"),
    "douyin": ("抖音", "https://www.douyin.com/", "点登录，用抖音 App 扫码或按页面完成验证"),
    "baidu": ("百度", "https://www.baidu.com/", "右上角登录，百度智能云 API 另需授权"),
    "twitter": ("X", "https://x.com/i/flow/login", "按页面完成账号登录及验证"),
    "reddit": ("Reddit", "https://www.reddit.com/login/", "登录后回到目标社区"),
    "discord": ("Discord", "https://discord.com/login", "登录后确认能读目标频道，Bot 需另行授权"),
    "google": ("Google", "https://accounts.google.com/", "仅在目标服务要求时登录"),
    "youtube": ("YouTube", "https://www.youtube.com/", "点登录，选择 Google 账号"),
    "bilibili": ("B站", "https://www.bilibili.com/", "点登录，用客户端扫码"),
    "zhihu": ("知乎", "https://www.zhihu.com/signin", "扫码或按页面提示登录"),
    "jd": ("京东", "https://www.jd.com/", "点登录，使用京东 App 扫码"),
    "taobao": ("淘宝", "https://www.taobao.com/", "点登录，使用淘宝 App 扫码"),
    "gemini": ("Gemini", "https://gemini.google.com/", "选择 Google 账号"),
    "grok": ("Grok", "https://grok.com/", "按页面选择登录方式"),
    "doubao": ("豆包", "https://www.doubao.com/", "点登录并按页面提示操作"),
    "yuanbao": ("元宝", "https://yuanbao.tencent.com/", "按页面提示扫码登录"),
    "tieba": ("百度贴吧", "https://tieba.baidu.com/", "点登录，使用百度账号"),
    "github": ("GitHub", "https://github.com/login", "网页版登录，gh 命令行授权需单独检查"),
    "hackernews": ("Hacker News", "https://news.ycombinator.com/login", "公开查询通常可跳过登录"),
    "stackoverflow": ("Stack Overflow", "https://stackoverflow.com/users/login", "公开问答可先直接阅读"),
    "v2ex": ("V2EX", "https://www.v2ex.com/", "点登录，按页面完成验证"),
    "juejin": ("掘金", "https://juejin.cn/", "点登录，选择扫码或其他登录方式"),
    "devto": ("DEV", "https://dev.to/enter", "选择站点提供的登录方式"),
    "qwen": ("千问", "https://chat.qwen.ai/", "在 Qwen Chat 中选择登录"),
    "longcat": ("LongCat", "https://longcat.chat/", "在对话页选择登录"),
    "minimaxi": ("MiniMax", "https://agent.minimaxi.com/", "在 Agent 页面选择登录"),
    "kimi": ("Kimi", "https://kimi.moonshot.cn/", "在对话页选择登录"),
}

ALIASES = {name.casefold(): key for key, (name, _, _) in SITES.items()}
ALIASES.update({"哔哩哔哩": "bilibili", "推特": "twitter", "谷歌": "google",
                "贴吧": "tieba", "hn": "hackernews", "dev.to": "devto", "通义千问": "qwen"})


def site_key(value):
    """归一化已知别名。未知站点仍可筛选，但不能作为打开目标。"""
    key = value.strip().casefold()
    return ALIASES.get(key, key)


def login_page(sites):
    """生成可离线查看的入口页。点击后才访问官网，不探测登录状态。"""
    cards = []
    for site in sites:
        name, url, action = SITES[site]
        cards.append(f'<a href="{escape(url)}" target="_blank" rel="noopener noreferrer">'
                     f'<b>{escape(name)} ↗</b><span>{escape(action)}</span></a>')
    return """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Multi-Search 平台登录</title><style>
body{max-width:960px;margin:auto;padding:4vw;font:16px/1.65 system-ui,sans-serif;
color:#163341;background:#f4f8f8}main{display:grid;gap:12px;
grid-template-columns:repeat(auto-fit,minmax(min(265px,100%),1fr))}
a{background:white;padding:16px;border:1px solid #cfdfdf;border-radius:12px;
color:#075f57;text-decoration:none}a:hover,a:focus{border-color:#00776f}
b{font-size:18px}span{display:block;color:#445863;font-size:14px}
</style><body><small>MULTI-SEARCH</small><h1>选择要登录的平台</h1>
<p>不确定用哪个浏览器？回到对话回复「打开小红书登录页」等，让助手在检索窗口打开。
直接点击卡片会在本页所在的浏览器打开官网，可能与检索窗口不同。
AI Search Hub 使用独立窗口时，请在该窗口登录。此页不检测账号状态。</p>
<p>完成后回到对话，回复「小红书已登录」等。也可回复「跳过」或「仅公开资料」。
请勿发送密码、验证码或 Cookie。</p><main>""" + "".join(cards) + "</main></body></html>"


def browser_name():
    """用本机浏览器桥接连接识别浏览器。多个进程类型时不猜测对应关系。"""
    names = {"chrome": "Google Chrome", "msedge": "Microsoft Edge", "brave": "Brave",
             "chromium": "Chromium", "vivaldi": "Vivaldi", "opera": "Opera"}
    if sys.platform == "win32":
        command = ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                   "Get-NetTCPConnection -RemotePort 19825 -RemoteAddress 127.0.0.1 "
                   "-State Established | ForEach-Object { (Get-Process -Id $_.OwningProcess).ProcessName }"]
    else:
        command = ["lsof", "-nP", "-a", "-iTCP@127.0.0.1:19825", "-sTCP:ESTABLISHED", "-Fc"]
    try:
        result = subprocess.run(command, capture_output=True, timeout=5, check=True)
        lines = result.stdout.decode(errors="replace").lower().splitlines()
        if sys.platform != "win32":
            lines = [line[1:] for line in lines if line.startswith("c")]
            lines = ["chrome" if line == "google chrome" else line for line in lines]
        found = {names[line] for line in lines if line in names}
        if len(found) == 1:
            return found.pop()
    except (OSError, subprocess.SubprocessError):
        pass
    return "OpenCLI 已连接的浏览器（名称未确认）"


def default_browser():
    """只读 Windows 的 HTTPS 默认应用，不把它当作检索浏览器。"""
    if sys.platform == "win32":
        import winreg
        path = r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice"
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
                app = winreg.QueryValueEx(key, "ProgId")[0]
            return {"MSEdgeHTM": "Microsoft Edge", "ChromeHTML": "Google Chrome"}.get(app)
        except OSError:
            pass
    return None


def connected_profile(requested):
    """沿用 OpenCLI 的配置选择。只向本机状态接口询问，不跟随重定向或读取网页。"""
    if not shutil.which("opencli"):
        raise ValueError("未找到 OpenCLI，无法确定检索窗口。")
    if os.getenv("OPENCLI_CDP_ENDPOINT") or os.getenv("OPENCLI_DAEMON_PORT", "19825") != "19825":
        raise ValueError("使用了自定义浏览器连接，请在原检索窗口操作。")
    path = Path(os.environ.get("OPENCLI_CONFIG_DIR") or Path.home() / ".opencli")
    try:
        config = json.loads((path / "browser-profiles.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        config = {}
    except (OSError, ValueError):
        raise ValueError("无法读取 OpenCLI 浏览器配置。") from None
    if not isinstance(config, dict) or not isinstance(config.get("aliases", {}), dict):
        raise ValueError("OpenCLI 浏览器配置异常。")
    aliases = config.get("aliases", {})
    choice = requested or os.getenv("OPENCLI_PROFILE") or config.get("defaultContextId")
    if choice and not isinstance(choice, str):
        raise ValueError("OpenCLI 默认配置异常。")
    target = aliases.get(choice, choice) if choice else None
    conn = http.client.HTTPConnection("127.0.0.1", 19825, timeout=2)
    try:
        conn.request("GET", "/status", headers={"X-OpenCLI": "1"})
        response = conn.getresponse()
        data = json.loads(response.read(262144)) if response.status == 200 else {}
        if not isinstance(data, dict) or data.get("ok") is not True or not isinstance(data.get("profiles"), list):
            raise ValueError
    except (http.client.HTTPException, OSError, ValueError):
        raise ValueError("无法确认 OpenCLI 连接，请运行 opencli doctor 检查浏览器桥接。") from None
    finally:
        conn.close()
    profiles = [p.get("contextId") for p in data["profiles"]
                if isinstance(p, dict) and p.get("extensionConnected") is True]
    if not profiles:
        raise ValueError("未连接检索浏览器，请打开装有 OpenCLI 扩展的浏览器并检查连接。")
    if not target and len(profiles) > 1:
        raise ValueError("多个浏览器配置已连接，需先用 opencli profile list 确认原检索配置。")
    target = target or profiles[0]
    if not isinstance(target, str) or not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,79}", target):
        raise ValueError("无法安全识别 OpenCLI 配置。")
    if target not in profiles or aliases.get(target, target) != target:
        raise ValueError("原检索配置已断开或别名冲突，请恢复原连接，不切换其他账号。")
    return target


def show_browser(requested):
    """每批只探测一次，返回后续打开和复查共用的配置标识。"""
    try:
        profile = connected_profile(requested)
    except ValueError as exc:
        print("⚠️", exc)
        return None
    name = browser_name()
    default = default_browser()
    print(f"检索浏览器为 {name} · OpenCLI 配置 {profile}")
    if default and default != name:
        print(f"系统默认浏览器为 {default}，直接点链接可能进入其他窗口。")
    print("请在助手打开的检索窗口完成登录，不必手动切换浏览器。\n")
    return profile


def open_login(site, profile):
    """仅打开固定官网。连接失败不切换浏览器，不回传浏览器输出。"""
    url = SITES[site][1]
    try:
        if not profile:
            return webbrowser.open_new_tab(url)
        cli = shutil.which("opencli")
        if not cli:
            return False
        result = subprocess.run(
            [cli, "--profile", profile, "browser", "multi-search-login", "--window", "foreground",
             "tab", "new", url],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=20, check=False)
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired, webbrowser.Error):
        return False


LOGIN_CODES = {"AUTH_REQUIRED", "LOGIN_WALL", "NEED_LOGIN", "LOGIN_REQUIRED"}
KINDS = {"search": "搜索结果", "detail": "正文", "comments": "评论", "ai": "AI 引用"}


def access(site, code):
    """依据工具错误码提供动作。没有明确证据时不能推断未登录。"""
    if code in ("SECURITY_BLOCK", "CAPTCHA", "VERIFY_REQUIRED"):
        return "需验证或访问受限"
    if code in LOGIN_CODES:
        return "需登录或验证" if site == "douyin" else "需登录"
    if code == "RATE_LIMITED":
        return "已限流，暂缓请求"
    if code == "MISSING_FIELDS":
        return "缺少目标字段，未确认可用"
    if code in ("NOT_FOUND", "EMPTY_RESULT"):
        return "未返回内容，原因未确认"
    if code in ("FORBIDDEN", "PERMISSION_DENIED", "API_KEY_REQUIRED"):
        return "需检查权限或接口授权"
    if code in ("BROWSER_CONNECT", "TIMEOUT"):
        return "浏览器连接失败或超时"
    if code == "NO_MATCH":
        return "明确无匹配结果"
    return "访问失败，原因未确认"


def entry(site):
    name, url, action = SITES[site]
    return f"[{name}]({url}) · {action}"


def report(records, requested, launch):
    """合并同一 OpenCLI 会话的操作结果。只有明确要求登录的站点才能批量打开。"""
    operations = {}
    for record in records:
        parts = record.split(":")
        if len(parts) != 3 or site_key(parts[0]) not in SITES or parts[1] not in KINDS:
            raise ValueError("需要 平台:操作:状态，例如 小红书:comments:AUTH_REQUIRED")
        site, kind, code = parts
        # 同站两篇帖子可能一篇可读、一篇受限，只合并完全相同的状态。
        operations[site_key(site), kind, code] = None
    blocked = dict.fromkeys(site for site, _, code in operations if code in LOGIN_CODES)
    profile = show_browser(requested) if blocked else None
    print("|平台|操作|本次结果|下一步|\n|---|---|---|---|")
    for site, kind, code in operations:
        label = "✅ 可读取" if code == "OK" else access(site, code)
        action = "无需操作" if code == "OK" else "保留缺口"
        if code in LOGIN_CODES:
            label = "🔒 " + label
            action = SITES[site][2] if profile else "先恢复检索连接"
        elif code in ("SECURITY_BLOCK", "CAPTCHA", "VERIFY_REQUIRED"):
            action = "在原页面本人验证"
        print(f"|{SITES[site][0]}|{KINDS[kind]}|{label}|{action}|")
    print()
    if not blocked:
        return True
    if not profile:
        return False
    if launch:
        return open_sites(blocked, profile)
    print("可回复「全部打开」「仅打开某平台」「已登录」或「跳过登录」。无需发送凭据。")
    return True


def open_sites(sites, profile):
    """逐站打开，单站失败保留官网入口。不会自动退回系统默认浏览器。"""
    failed = False
    for site in sites:
        if open_login(site, profile):
            print("- 已请求打开，请在新标签页操作。备用入口", entry(site))
        else:
            failed = True
            print("- 未确认打开，请在检索窗口手动访问", entry(site))
    print("可回复「已登录」「跳过」或「仅公开资料」，无需发送密码、验证码或 Cookie。")
    return not failed


# 仅将强披露和明确商业关系直接排除。弱营销信号隔离，不给未经核实的用户贴广告标签。
DISCLOSED = re.compile(
    r"(?:^|[\s#【\[])(?:广告|推广|赞助|商业合作|品牌合作)(?=$|[\s#】\]:：，。])"
    r"|(?:本篇|本条|本视频|本文|本期|本笔记)(?:为|是|含|由).{0,18}(?:广告|赞助|商业合作)"
    r"|(?:品牌方?|商家)(?:免费)?(?:赠送|寄送|赞助|送测|提供样品)|感谢.{1,12}(?:赞助|赠送|寄来)"
    r"|付费推广|付费合作|合作笔记|购买可获佣金|#(?:ad|sponsored|gifted)\b"
    r"|\b(?:paid partnership|sponsored by|affiliate link|i earn a commission)\b", re.I)
PROMO = re.compile(
    r"领券|优惠码|折扣码|专属码|购物车|小黄车|橱窗|下单|返现|返佣|团购|带货|"
    r"私信.{0,6}(?:我|链接|购买)|评论区.{0,5}(?:链接|置顶)|点击.{0,5}购买|"
    r"免费试用|体验官|置换|送测|商单|合作邀约|抽奖|种草官|链接在|同款链接|好评有礼|"
    r"广[\s·]*告|赞助|品牌合作|薯条推广|产品推广|免费样品|免费领取|佣金|购买链接|"
    r"\b(?:use (?:my )?code|link in bio|shop now|promo code|gifted|sponsored)\b", re.I)
COMMERCIAL = ("is_ad", "is_sponsored", "sponsored", "paid_partnership", "is_promoted",
              "is_brand", "is_seller", "gifted", "affiliate")
SECRET = re.compile(r"(?i)(?:xsec_token|access_token|auth_token|api_key|cookie|authorization)"
                    r"\s*[:=]\s*[^\n]+")
LINK = re.compile(r"https?://[^\s]+", re.I)


def clean_url(raw):
    """保留常见的稳定内容标识。其他查询串、片段、用户信息及签名不作为公开出处。"""
    if not isinstance(raw, str) or re.search(r"[\s\\\x00-\x1f]", raw):
        return ""
    parsed = urlsplit(raw)
    if parsed.scheme not in ("https", "http") or not parsed.hostname or "@" in parsed.netloc:
        return ""
    if SECRET.search(raw.split("?")[0]) or re.search(r"[<>\[\]()]", parsed.netloc):
        return ""
    params = [(k, v) for k, v in parse_qsl(parsed.query)
              if k in ("id", "v", "item_id", "sku", "comment_id", "lc")
              and re.fullmatch(r"[\w-]{1,80}", v)]
    if parsed.query and not params and parsed.path in ("", "/", "/watch", "/item"):
        return ""
    return urlunsplit((parsed.scheme, parsed.netloc.lower(), parsed.path, urlencode(params), ""))


def clip(value, size):
    text = SECRET.sub("[已隐藏]", str(value or ""))
    return " ".join(LINK.sub("[链接]", text).split())[:size]


def unpack(data, kind):
    """兼容 OpenCLI 的 field/value 详情、普通数组、点点 sources 和百度 references。"""
    rows = data if isinstance(data, list) else [data]
    if not all(isinstance(r, dict) for r in rows):
        raise ValueError
    if any(r.get("error") or r.get("error_code") for r in rows):
        raise ValueError
    if kind == "ai":
        refs = []
        for answer in rows:
            items = answer.get("sources", answer.get("references", []))
            if not isinstance(items, list) or not all(isinstance(x, dict) for x in items):
                raise ValueError
            refs.extend(items)
        return refs
    if rows and all("field" in r and "value" in r for r in rows):
        return [{r["field"]: r["value"] for r in rows}]
    return rows


def assess(row, body, kind, url):
    """真实反馈仅返回待复核候选。AI 回答、搜索摘要和缺少来源的条目不能入样。"""
    raw = " ".join(str(row.get(k) or "") for k in ("title", "tags", "label", "ad_label"))
    text = unicodedata.normalize("NFKC", raw + " " + body)
    text = re.sub(r"[\u200b-\u200f\ufeff]", "", text)
    if any(str(row.get(k)).lower() in ("1", "true", "yes") for k in COMMERCIAL):
        return "excluded", "商业标识"
    if DISCLOSED.search(text):
        return "excluded", "商业披露"
    if not url:
        return "hold", "缺少可定位原文"
    if (PROMO.search(text) or row.get("purchase_url") or row.get("affiliate_url")
            or row.get("ad_label") or row.get("retweeted_from")):
        return "hold", "疑似导购或激励"
    if kind in ("ai", "search"):
        return "lead", "仅供回查"
    if not body.strip() or not (row.get("author") or row.get("user")):
        return "hold", "缺正文或作者"
    return "candidate", "待核对原文与利益关系"


def screen(data, site, kind, parent):
    """按原始批次定位。评论即使共用同一原帖也不能按原帖 URL 合并。"""
    rows = unpack(data, kind)
    # 只验证当前操作能否读到目标字段，不能据此断言账号有效或内容可信。
    fields = {"search": ("title", "text", "desc", "content"), "detail": ("content", "text", "selftext"),
              "comments": ("text", "content"), "ai": ("url",)}[kind]
    readable = any(any(isinstance(row.get(k), str) and row[k].strip() for k in fields)
                   and (kind not in ("search", "ai") or clean_url(row.get("url"))
                        or (site == "hackernews" and str(row.get("id", "")).isdigit()))
                   for row in rows)
    items = []
    seen = set()
    # 同批不同账号照搬整段文案时隔离双方。相同短句不能证明营销。
    by_text = {}
    for index, row in enumerate(rows, 1):
        body = str(row.get("text") or row.get("content") or row.get("selftext") or "")
        author = row.get("author") or row.get("user") or row.get("channel") or row.get("website")
        url = clean_url(row.get("url") or (parent if kind in ("detail", "comments") else ""))
        if site == "hackernews" and str(row.get("id", "")).isdigit():
            url = "https://news.ycombinator.com/item?id=" + str(row["id"])
        status, reason = assess(row, body, kind, url)
        stamp = next((row.get(k) for k in ("published_at", "created_at", "time", "date",
                                          "created_utc", "published") if row.get(k)), None)
        comment = row.get("comment_id") or row.get("rpid")
        key = (url, str(comment), str(author), str(stamp), body, str(row.get("title")), status)
        if url and key in seen:
            status, reason = "duplicate", "同批重复"
        seen.add(key)
        if kind in ("comments", "detail") and author and status != "duplicate":
            phrase = re.sub(r"\W+", "", unicodedata.normalize("NFKC", body).casefold())
            if len(phrase) >= 24:
                by_text.setdefault(phrase, []).append((index - 1, str(author)))
        item = {"row": index, "status": status, "reason": reason}
        if status not in ("excluded", "duplicate"):
            item.update(url=url, author=clip(author, 60), published=clip(stamp, 52),
                        excerpt=clip(body or row.get("title") or row.get("desc"), 160))
            if row.get("title") and body:
                item["title"] = clip(row["title"], 90)
            if kind == "comments":
                item["comment_id"] = clip(comment, 70)
        items.append(item)
    for group in by_text.values():
        if len({author for _, author in group}) > 1:
            for pos, _ in group:
                if items[pos]["status"] == "candidate":
                    items[pos].update(status="hold", reason="跨作者重复长文案")
    counts = Counter(item["status"] for item in items)
    state = "已解析" if rows else ("AI 未返回引用" if kind == "ai" else "未返回内容，原因未确认")
    check = "OK" if readable else ("MISSING_FIELDS" if rows else "EMPTY_RESULT")
    return {"state": state, "check": check, "total": len(rows), "counts": counts, "items": items}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="cmd", required=True)
    login = commands.add_parser("login", help="生成登录卡片，默认不开网页")
    login.add_argument("sites", nargs="*", type=site_key, help="平台中文名或标识，省略时列出全部")
    login.add_argument("--profile", help="指定本次检索的 OpenCLI 配置")
    mode = login.add_mutually_exclusive_group()
    mode.add_argument("--open", action="store_true", help="经用户选择后在默认浏览器打开官网")
    mode.add_argument("--opencli", action="store_true", help="在 OpenCLI 连接的 Chrome 新建登录标签页")
    mode.add_argument("--html", action="store_true", help="输出可离线查看的 HTML 登录目录")
    mode.add_argument("--status", action="store_true", help="仅确认检索浏览器，未指定站点时不列目录")
    summary = commands.add_parser("report", help="合并一次检索中各平台的实际操作状态")
    summary.add_argument("records", nargs="+", metavar="平台:操作:状态")
    summary.add_argument("--profile", help="指定原检索配置")
    summary.add_argument("--opencli", action="store_true", help="仅打开本批需登录的平台")
    process = commands.add_parser("screen", help="从标准输入读取一批 JSON，仅在本机筛选")
    process.add_argument("site", type=site_key)
    process.add_argument("kind", choices=KINDS)
    process.add_argument("--parent", help="无链接的详情或评论所属原帖公开地址")
    process.add_argument("--error", help="工具失败时传入错误码，勿传原始异常")
    args = parser.parse_args()
    if args.cmd == "report":
        try:
            if not report(args.records, args.profile, args.opencli):
                raise SystemExit(1)
        except ValueError as exc:
            summary.error(str(exc))
        return
    if args.cmd == "login":
        if any(site not in SITES for site in args.sites):
            login.error("未收录的平台，请运行 login 查看可用入口")
        if (args.open or args.opencli) and not args.sites:
            login.error("打开网页时请指定要登录的平台")
        if args.profile and not (args.opencli or args.status):
            login.error("--profile 必须配合 --status 或 --opencli")
        sites = dict.fromkeys(args.sites or SITES)
        if args.html:
            print(login_page(sites))
            return
        profile = None
        if args.status or args.opencli:
            profile = show_browser(args.profile)
            if not profile:
                for site in dict.fromkeys(args.sites):
                    print("-", entry(site))
                raise SystemExit(1)
            if not args.sites:
                return
        if args.open or args.opencli:
            if not open_sites(sites, profile):
                raise SystemExit(1)
            return
        print("请在检索工具连接的同一浏览器和个人资料中操作。")
        for site in sites:
            print("-", entry(site))
        print("可回复「已登录」「跳过」或「仅公开资料」，无需发送密码、验证码或 Cookie。")
        return
    code = args.error
    if not code:
        try:
            data = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
        except ValueError:
            parser.error("需要 UTF-8 JSON，若命令失败请用 --error 传入工具错误码")
        if isinstance(data, dict):
            err = data.get("error")
            code = data.get("error_code")
            if "message" in data or err:
                code = code or data.get("code")
            if err:
                code = code or (err.get("code") if isinstance(err, dict) else err) or "UNKNOWN"
    if code:
        state = access(args.site, code) if isinstance(code, str) else access(args.site, "UNKNOWN")
        result = {"state": state, "check": code if state != access(args.site, "UNKNOWN") else "UNKNOWN"}
        if args.site in SITES and result["state"] in ("需登录", "需登录或验证", "需验证或访问受限"):
            result["entry"] = entry(args.site)
    else:
        try:
            result = screen(data, args.site, args.kind, args.parent)
        except (ValueError, TypeError):
            parser.error("需要 UTF-8 JSON 对象或对象数组，请检查上游输出和来源链接")
    result.update(site=args.site, kind=args.kind,
                  processed_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
