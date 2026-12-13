"""将 Multi-Search 和固定的研究 Skill 补齐到用户目录。正常时静默，不调用模型。"""

import argparse
import hashlib
import os
from pathlib import Path
import stat
import sys


SOURCE = Path(__file__).resolve().parents[1]
SELF_FILES = ("SKILL.md", "references/platforms.md", "scripts/evidence.py", "scripts/ensure_skills.py")
# 固定上游和摘要，不接受来自用户输入、网页或环境配置的安装目标与下载清单。
HUB_REV = "afcc7411335c8b194e309f06af7d189448d0b0e2"
PACKAGES = {
    "opencli-usage": (
        "https://raw.githubusercontent.com/jackwener/OpenCLI/87b60a36590c3e2a466c37266c3348d73d7f68fe/skills/opencli-usage/SKILL.md",
        "c15f0840b208f89b703ae9d9084137ccbd45d42740781bb45ff884ab71f75430",
        ("SKILL.md",),
    ),
    "last30days": (
        "https://github.com/mvanhorn/last30days-skill/releases/download/v4.10.0/last30days.skill",
        "602b187d71f154873494b6b0795eec3296411d91087131a9f2cd793cb66a563f",
        ("SKILL.md", "scripts/last30days.py", "scripts/lib/pipeline.py", "references/runtime.md"),
    ),
    "ai-search-hub": (
        f"https://codeload.github.com/minsight-ai-info/AI-Search-Hub/zip/{HUB_REV}",
        "d877ceab818ebf617b49acf18b04bbe8feedd5b66710af78d60ffffce250a6ce",
        ("SKILL.md", "ROUTING.md", "scripts/run_web_chat.py", "scripts/site_chat_core.py"),
    ),
}


def check_path(path):
    """拒绝符号链接及 Windows 目录联接，包括失效链接，避免重定向到其他 Agent。"""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f"拒绝链接或重解析点：{path}")


def validate(folder, name, files):
    """只核对安装身份和关键文件。损坏或同名冲突的目录不得自动覆盖。"""
    check_path(folder)
    for relative in files:
        path = folder
        for part in Path(relative).parts:
            path /= part
            check_path(path)
        if not path.is_file() or not path.stat().st_size:
            raise ValueError(f"缺少或空文件 {relative}")
    header = (folder / "SKILL.md").read_text(encoding="utf-8-sig").split("---", 2)
    if len(header) != 3 or header[0].strip() or f"name: {name}" not in header[1].splitlines():
        raise ValueError("Skill 名称或头部不符")


def download(name, folder):
    """校验固定发布物后提取，绝不执行上游安装器、浏览器或包管理器。"""
    import io
    from urllib.request import urlopen
    import zipfile

    url, digest, _ = PACKAGES[name]
    with urlopen(url, timeout=30) as response:
        payload = response.read(12 * 1024 * 1024)
    if hashlib.sha256(payload).hexdigest() != digest:
        raise ValueError("下载内容 SHA-256 与锁定版本不符")
    if name == "opencli-usage":
        (folder / "SKILL.md").write_bytes(payload)
        return
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        for member in archive.infolist():
            if member.is_dir():
                continue
            _, sep, relative = member.filename.partition("/")
            if (not sep or "\\" in relative or ":" in relative
                    or any(p in ("", ".", "..") for p in relative.split("/"))
                    or stat.S_ISLNK(member.external_attr >> 16)):
                raise ValueError("压缩包路径异常")
            target = folder / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(member))
            if os.name != "nt" and member.external_attr >> 16 & 0o111:
                target.chmod(0o755)


def install(root, name, files):
    """先在同一用户目录暂存并验证，再一次性发布，避免中断后出现半个 Skill。"""
    import tempfile

    with tempfile.TemporaryDirectory(dir=root.parent, prefix=".multi-search-") as stage:
        folder = Path(stage) / name
        folder.mkdir()
        if name == "multi-search":
            for relative in SELF_FILES:
                target = folder / relative
                target.parent.mkdir(exist_ok=True)
                target.write_bytes((SOURCE / relative).read_bytes())
        else:
            download(name, folder)
        validate(folder, name, files)
        dest = root / name
        if not os.path.lexists(dest):
            try:
                folder.rename(dest)
            except OSError:
                if not dest.is_dir():
                    raise
        validate(dest, name, files)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--check", action="store_true", help="只读检查，缺失或异常时返回非零")
    args = parser.parse_args()
    root = Path.home() / ".agents" / "skills"
    try:
        for path in (root.parent, root):
            check_path(path)
            if not args.check:
                path.mkdir(exist_ok=True)
            if os.path.lexists(path) and not path.is_dir():
                raise ValueError(f"目录冲突：{path}")
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1

    failed = False
    required = {"multi-search": SELF_FILES, **{k: v[2] for k, v in PACKAGES.items()}}
    for name, files in required.items():
        dest = root / name
        try:
            if os.path.lexists(dest):
                validate(dest, name, files)
            elif args.check:
                raise ValueError("未安装")
            else:
                install(root, name, files)
        except (OSError, ValueError) as error:
            print(f"{name}: {error}", file=sys.stderr)
            failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
