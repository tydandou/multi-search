"""离线验收。隔离用户目录和网络，不接触真实安装或触发第三方脚本。"""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/multi-search/scripts/ensure_skills.py"
OFFLINE = """
import runpy, sys
def reject(event, args):
    if event in ('socket.connect', 'socket.getaddrinfo', 'urllib.Request'):
        raise RuntimeError('unexpected network access')
sys.addaudithook(reject)
runpy.run_path(sys.argv.pop(1), run_name='__main__')
"""


class InstallTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.root = self.home / ".agents/skills"

    def cli(self, *args, code=0):
        result = subprocess.run(
            [sys.executable, "-B", "-c", OFFLINE, str(SCRIPT), *args],
            env=dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home),
                     CODEX_HOME=str(self.home / ".codex"), PYTHONIOENCODING="utf-8"),
            capture_output=True, encoding="utf-8", timeout=10)
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertEqual(result.stdout, "")
        if code == 0:
            self.assertEqual(result.stderr, "")
        return result.stderr

    def existing(self):
        for name, files in {
            "last30days": ["scripts/last30days.py", "scripts/lib/pipeline.py", "references/runtime.md"],
            "opencli-usage": [],
            "ai-search-hub": ["ROUTING.md", "scripts/run_web_chat.py", "scripts/site_chat_core.py"],
        }.items():
            path = self.root / name
            path.mkdir(parents=True)
            (path / "SKILL.md").write_text(f"---\nname: {name}\n---\nlocal copy", encoding="utf8")
            for file in files:
                target = path / file
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("raise SystemExit(1)", encoding="utf8")

    def test_check_only_and_no_custom_dest(self):
        output = self.cli("--check", code=1)
        self.assertIn("last30days", output)
        self.assertNotIn("agent-reach", output)
        self.cli("--dest", str(self.home / ".codex"), code=2)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_install_self_and_repeat_offline(self):
        self.existing()
        self.cli()
        self.assertEqual(list(self.home.iterdir()), [self.home / ".agents"])
        self.assertFalse((self.root / "agent-reach").exists())
        self.assertEqual((self.root / "multi-search/scripts/ensure_skills.py").read_bytes(),
                         SCRIPT.read_bytes())
        self.assertIn("local copy", (self.root / "last30days/SKILL.md").read_text())
        before = {p: p.stat().st_mtime_ns for p in self.root.rglob("*")}
        self.cli()
        self.cli("--check")
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in self.root.rglob("*")})

    def test_incomplete_folder_is_preserved(self):
        self.existing()
        dest = self.root / "last30days/scripts/last30days.py"
        dest.unlink()
        self.assertIn("last30days", self.cli(code=1))
        self.assertFalse(dest.exists())
        self.assertIn("local copy", (self.root / "last30days/SKILL.md").read_text())

    def test_redirected_home_skills_is_refused(self):
        outside = self.home / "other"
        outside.mkdir()
        if os.name == "nt":
            # Windows 普通用户通常不能创建 symlink，目录联接也必须被拒绝。
            import _winapi
            _winapi.CreateJunction(str(outside), str(self.home / ".agents"))
        else:
            (self.home / ".agents").symlink_to(outside, target_is_directory=True)
        self.cli(code=1)
        self.assertEqual(list(outside.iterdir()), [])
