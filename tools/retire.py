#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""retire — 检查项退役留碑。

`tombstone.py` 只管文件被删除。可一个检查项的死亡通常不删文件：
`tools/validate.py` 还在，只是里面少了一个 `Check("...")`。
那种死亡现在是不可见的——通过把检查删掉，树可以变绿，而没有人留下理由。

本工具补这一层：

    python3 tools/retire.py check     # 有退役但无碑 → 退出码 1
    python3 tools/retire.py list      # 列出已登记的退役
    python3 tools/retire.py new --check "名字" --reason "为什么" [--by 谁]

碑在 `graveyard/checks/<slug>.md`，机器只读 `check:` 一行。
退出码：0 正常 · 1 有无碑的退役 · 2 用法错误
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REG = os.path.join(ROOT, "graveyard", "checks")
SOURCE = "tools/validate.py"
CHECK_RE = re.compile(r'Check\("([^"]+)"')
FIELD_RE = re.compile(r"^([a-z_]+):\s*(.*)$")


def git(*args: str) -> str:
    out = subprocess.run(["git", "-C", ROOT, *args], capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit("git 失败：%s" % out.stderr.strip())
    return out.stdout


def current_checks() -> set[str]:
    path = os.path.join(ROOT, SOURCE)
    if not os.path.exists(path):
        return set()
    with open(path, encoding="utf-8") as fh:
        return set(CHECK_RE.findall(fh.read()))


def retired_checks() -> dict[str, tuple[str, str]]:
    """返回 {检查名: (退役提交, 时间)}；同名多次退役取最后一次。"""
    alive = current_checks()
    found: dict[str, tuple[str, str]] = {}
    commit, when = "", ""
    for line in git("log", "-p", "--format=C %H %ad", "--date=iso", "--", SOURCE).splitlines():
        if line.startswith("C "):
            parts = line.split(None, 2)
            commit, when = parts[1], (parts[2] if len(parts) > 2 else "")
        elif line.startswith("-") and not line.startswith("---"):
            for name in CHECK_RE.findall(line):
                if name not in alive:
                    found[name] = (commit, when)
    return found


def registry() -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    if not os.path.isdir(REG):
        return out
    for name in sorted(os.listdir(REG)):
        if not name.endswith(".md"):
            continue
        fields: dict[str, str] = {}
        with open(os.path.join(REG, name), encoding="utf-8") as fh:
            for line in fh:
                hit = FIELD_RE.match(line.strip())
                if hit:
                    fields[hit.group(1)] = hit.group(2)
        if "check" in fields:
            fields["_file"] = name
            out[fields["check"]] = fields
    return out


def slug(text: str) -> str:
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", text.lower())).strip("-")[:80] or "unnamed"


def cmd_check() -> int:
    recorded = registry()
    missing = {k: v for k, v in retired_checks().items() if k not in recorded}
    if not missing:
        print("每个退役的检查都有碑（%d 座）" % len(recorded))
        return 0
    print("无碑的退役：")
    for name, (commit, when) in sorted(missing.items()):
        print("  - %s  (退役于 %s %s)" % (name, commit[:7], when))
    print("\n补碑：python3 tools/retire.py new --check \"名字\" --reason \"为什么\"")
    return 1


def cmd_list() -> int:
    recorded = registry()
    if not recorded:
        print("（空）")
        return 0
    for name, fields in sorted(recorded.items()):
        print("%-34s %-8s %s" % (name, fields.get("status", "?"), fields.get("reason", "")))
    return 0


def cmd_new(args: argparse.Namespace) -> int:
    os.makedirs(REG, exist_ok=True)
    path = os.path.join(REG, slug(args.check) + ".md")
    if os.path.exists(path) and not args.force:
        print("碑已存在：%s（--force 覆盖）" % os.path.relpath(path, ROOT))
        return 2
    commit, when = retired_checks().get(args.check, ("", ""))
    commit = args.commit or commit
    body = [
        "# 碑 · 检查项 `%s`" % args.check,
        "",
        "check: %s" % args.check,
        "retired_in: %s" % (commit or "unknown"),
        "retired_at: %s" % (when or "unknown"),
        "status: %s" % args.status,
        "by: %s" % (args.by or "unattributed"),
        "reason: %s" % args.reason,
        "",
        "## 说明",
        "",
        "这项检查曾经存在，现在 `%s` 里没有它。它的消失不等于它的失败被修复。" % SOURCE,
        "如果退役是有权的决定，把 `status` 改成 `authorized` 并写明依据；",
        "如果不是，碑就是这件事唯一的记录。",
        "",
    ]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(body))
    print("已立碑：%s" % os.path.relpath(path, ROOT))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="检查项退役留碑")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    sub.add_parser("list")
    new = sub.add_parser("new")
    new.add_argument("--check", required=True)
    new.add_argument("--reason", required=True)
    new.add_argument("--by", default="")
    new.add_argument("--commit", default="")
    new.add_argument("--status", default="unresolved", choices=["unresolved", "authorized", "denied"])
    new.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if args.cmd == "check":
        return cmd_check()
    if args.cmd == "list":
        return cmd_list()
    return cmd_new(args)


if __name__ == "__main__":
    sys.exit(main())
