#!/usr/bin/env python3
"""Git 提交前敏感信息防泄露检测与 pre-commit 钩子安装工具。"""

import argparse
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent

FORBIDDEN_FILES = {
    "config_local.py",
    ".env",
    ".env.local",
    "docker-compose.override.yml",
    "wxread_curl.txt",
}

FORBIDDEN_PATTERNS = (
    re.compile(r"(^|/)config_local\.py$"),
    re.compile(r"(^|/)\.env(\.[^/]+)?\.local$"),
    re.compile(r"(^|/)\.env$"),
)

SKIP_DIRS = {".git", "__pycache__", "logs", ".idea", ".venv", "venv", "node_modules"}
SKIP_SELF_REL = "scripts/check_secrets.py"

SECRET_RULES = (
    ("Server酱³ SendKey (sctp)", re.compile(r"\bsctp\d+t[A-Za-z0-9]{10,}\b")),
    ("Server酱 Turbo SendKey (SCT)", re.compile(r"\bSCT\d+T[A-Za-z0-9]{15,}\b")),
    ("Server酱 Turbo SendKey (SCT)", re.compile(r"\bSCT[A-Za-z0-9]{20,}\b")),
    ("微信读书 wr_skey Cookie", re.compile(r"wr_skey\s*=\s*[A-Za-z0-9_\-]{6,}")),
    (
        "微信读书 wr_skey 字典项",
        re.compile(r"['\"]wr_skey['\"]\s*:\s*['\"][^'\"<\s]{6,}['\"]"),
    ),
    ("微信读书 wr_vid Cookie", re.compile(r"wr_vid\s*=\s*\d{4,}")),
    (
        "明文推送 Token/SendKey 赋值",
        re.compile(
            r"(?:PUSHPLUS_TOKEN|SERVERCHAN_SPT|WXPUSHER_SPT|TELEGRAM_BOT_TOKEN)"
            r"\s*[:=]\s*['\"](?!\$\{\{)[^'\"<\s]{8,}['\"]"
        ),
    ),
)

HOOK_CONTENT = """#!/bin/sh
python scripts/check_secrets.py --staged
"""


def _mask_match(text):
    """对命中的敏感片段做脱敏展示，避免在日志中回显完整密钥。"""
    if len(text) <= 8:
        return text[:2] + "***"
    return text[:4] + "***" + text[-3:]


def is_forbidden_file(rel_path):
    """判断路径是否属于禁止提交到 Git 的本地私有配置文件。"""
    norm = rel_path.replace("\\", "/")
    if norm.startswith("./"):
        norm = norm[2:]
    name = os.path.basename(norm)
    if name in FORBIDDEN_FILES:
        return True
    return any(pattern.search(norm) for pattern in FORBIDDEN_PATTERNS)


def scan_line(line):
    """检测单行文本是否命中高危密钥或 Cookie 规则，返回命中列表。"""
    if "${{ secrets." in line:
        return []
    hits = []
    for rule_name, pattern in SECRET_RULES:
        match = pattern.search(line)
        if match:
            hits.append((rule_name, _mask_match(match.group(0))))
    return hits


def scan_text(rel_path, content):
    """扫描完整文本内容，返回 (line_no, rule_name, masked) 列表。"""
    norm = rel_path.replace("\\", "/")
    if norm.startswith("./"):
        norm = norm[2:]
    if norm == SKIP_SELF_REL:
        return []
    findings = []
    for idx, line in enumerate(content.splitlines(), start=1):
        for rule_name, masked in scan_line(line):
            findings.append((idx, rule_name, masked))
    return findings


def _run_git(args):
    return subprocess.run(
        ["git", *args],
        cwd=ROOT_DIR,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def check_staged():
    """检查 Git 暂存区的新增/修改文件及新增行。"""
    if not (ROOT_DIR / ".git").exists():
        print("当前目录尚未初始化 Git 仓库，请先执行 git init，或使用 --all 进行全量扫描。")
        return 1

    files_res = _run_git(["diff", "--cached", "--name-only", "--diff-filter=ACMR"])
    if files_res.returncode != 0:
        print(f"获取暂存文件失败: {files_res.stderr.strip()}")
        return 1

    issues = []
    for rel_path in files_res.stdout.splitlines():
        rel_path = rel_path.strip()
        if not rel_path:
            continue
        if is_forbidden_file(rel_path):
            issues.append(f"[禁止提交私有文件] {rel_path}")

    diff_res = _run_git(["diff", "--cached", "-U0", "--diff-filter=ACMR"])
    if diff_res.returncode != 0:
        print(f"获取暂存 diff 失败: {diff_res.stderr.strip()}")
        return 1

    current_file = None
    current_line = 0
    for raw_line in diff_res.stdout.splitlines():
        if raw_line.startswith("+++ b/"):
            current_file = raw_line[6:].strip()
            continue
        if raw_line.startswith("@@ "):
            hunk_match = re.search(r"\+(\d+)", raw_line)
            current_line = int(hunk_match.group(1)) if hunk_match else 0
            continue
        if raw_line.startswith("+") and not raw_line.startswith("+++"):
            if current_file and current_file != SKIP_SELF_REL:
                for rule_name, masked in scan_line(raw_line[1:]):
                    issues.append(
                        f"[疑似敏感信息] {current_file}:{current_line} -> {rule_name} ({masked})"
                    )
            current_line += 1

    if issues:
        print("拦截提交：检测到以下潜在敏感文件或密钥信息：")
        for item in issues:
            print(f"  - {item}")
        return 1

    print("防泄露检查通过（staged）。")
    return 0


def check_all():
    """扫描工作区中应被跟踪的文件（跳过 .gitignore 中常见的忽略项）。"""
    issues = []
    for root, dirs, files in os.walk(ROOT_DIR):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for filename in files:
            full_path = Path(root) / filename
            rel_path = full_path.relative_to(ROOT_DIR).as_posix()
            if rel_path == SKIP_SELF_REL or is_forbidden_file(rel_path):
                continue
            if filename.endswith((".pyc", ".png", ".jpg", ".jpeg", ".gif", ".ico", ".zip")):
                continue
            try:
                content = full_path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            for line_no, rule_name, masked in scan_text(rel_path, content):
                issues.append(
                    f"[疑似敏感信息] {rel_path}:{line_no} -> {rule_name} ({masked})"
                )

    if issues:
        print("全量扫描发现以下潜在敏感信息：")
        for item in issues:
            print(f"  - {item}")
        return 1

    print("防泄露全量扫描通过，未发现敏感信息。")
    return 0


def install_hook():
    """在 .git/hooks/pre-commit 安装防泄露检查钩子。"""
    hooks_dir = ROOT_DIR / ".git" / "hooks"
    if not (ROOT_DIR / ".git").exists():
        print("未检测到 .git 目录：请先执行 `git init` 初始化仓库，再运行 `python scripts/check_secrets.py --install-hook`。")
        return 1

    hooks_dir.mkdir(parents=True, exist_ok=True)
    hook_path = hooks_dir / "pre-commit"
    hook_path.write_text(HOOK_CONTENT, encoding="utf-8", newline="\n")
    try:
        mode = hook_path.stat().st_mode
        hook_path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    except OSError:
        pass
    print(f"已安装 pre-commit 防泄露钩子: {hook_path}")
    return 0


def main():
    parser = argparse.ArgumentParser(description="Git 防泄露检查与 pre-commit 钩子工具")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--staged", action="store_true", help="检查 Git 暂存区（默认）")
    group.add_argument("--all", action="store_true", help="扫描工作区非忽略文件")
    group.add_argument("--install-hook", action="store_true", help="安装 .git/hooks/pre-commit 钩子")
    args = parser.parse_args()

    if args.install_hook:
        return install_hook()
    if args.all:
        return check_all()
    return check_staged()


if __name__ == "__main__":
    sys.exit(main())
