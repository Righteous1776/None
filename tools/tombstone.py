#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tombstone — 删除留碑。

规则只有一条：任何被删除的文件，必须在 graveyard/ 有一块碑。
碑是 markdown，机器只读其中的 `key: value` 行。

    python3 tools/tombstone.py new --path PROCESS.md --reason "与 NOP.md 重复"
    python3 tools/tombstone.py check [--range A..B]
    python3 tools/tombstone.py list

退出码：0 正常 · 1 有无碑的删除 · 2 用法错误
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GRAVE = os.path.join(ROOT, "graveyard")
SUFFIX = ".tombstone.md"
PREVIEW = 24  # 碑上保留的原文行数；全文在 git 里，靠 restore 一行取回


def git(*args: str, binary: bool = False):
    proc = subprocess.run(["git", *args], cwd=ROOT, capture_output=True)
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", "replace").strip()
        raise RuntimeError(f"git {' '.join(args)} 失败：{err}")
    return proc.stdout if binary else proc.stdout.decode("utf-8", "replace")


def slug(path: str) -> str:
    return path.replace("/", "__")


def tombstones() -> dict:
    """path -> 碑文件相对路径"""
    found = {}
    if not os.path.isdir(GRAVE):
        return found
    for name in sorted(os.listdir(GRAVE)):
        if not name.endswith(SUFFIX):
            continue
        with open(os.path.join(GRAVE, name), encoding="utf-8") as fh:
            text = fh.read()
        match = re.search(r"^path:\s*(.+?)\s*$", text, re.M)
        if match:
            found[match.group(1)] = os.path.join("graveyard", name)
    return found


def deletions(rev_range: str | None) -> list:
    args = ["log", "--diff-filter=D", "--name-only", "--format="]
    if rev_range:
        args.insert(1, rev_range)
    raw = git(*args)
    paths = [line.strip() for line in raw.splitlines() if line.strip()]
    return sorted(set(paths))


def cmd_new(args) -> int:
    rev = args.at
    if not rev:
        rev = git("log", "--diff-filter=D", "-1", "--format=%H", "--", args.path).strip()
        if not rev:
            print(f"找不到 {args.path} 的删除提交；用 --at 指定删除前的版本", file=sys.stderr)
            return 2
    try:
        blob = git("show", f"{rev}^:{args.path}", binary=True)
    except RuntimeError as exc:
        print(f"取不到原文：{exc}", file=sys.stderr)
        return 2

    text = blob.decode("utf-8", "replace")
    stamp = git("log", "-1", "--format=%ad", "--date=iso", rev).strip()
    body = "\n".join(text.splitlines()[:PREVIEW])
    fence = "```"

    os.makedirs(GRAVE, exist_ok=True)
    target = os.path.join(GRAVE, slug(args.path) + SUFFIX)
    doc = f"""# 碑 · {args.path}

path: {args.path}
sha256: {hashlib.sha256(blob).hexdigest()}
bytes: {len(blob)}
lines: {len(text.splitlines())}
deleted_in: {rev}
deleted_at: {stamp}
reason: {args.reason}
by: {args.by}
restore: git show {rev}^:{args.path} > {args.path}

## 原文（前 {PREVIEW} 行）

{fence}text
{body}
{fence}

> 全文不在碑上。碑只证明「它存在过、长什么样、怎么取回」。
"""
    with open(target, "w", encoding="utf-8") as fh:
        fh.write(doc)
    print(f"立碑 {target}（{len(blob)} 字节 / sha256 {hashlib.sha256(blob).hexdigest()[:12]}…）")
    return 0


def cmd_check(args) -> int:
    try:
        events = deletions(args.range)
    except RuntimeError as exc:
        print(f"读取历史失败：{exc}", file=sys.stderr)
        return 2

    known = tombstones()
    missing = [p for p in events if p not in known and not p.startswith("graveyard/")]
    covered = [p for p in events if p in known]

    print(f"删除事件   {len(events)}")
    print(f"有碑       {len(covered)}")
    print(f"无碑       {len(missing)}")
    for path in missing:
        print(f"  ✗ {path}")
    if missing:
        print("\n结论：破损。删除必须留碑：")
        print(f'  python3 tools/tombstone.py new --path {missing[0]} --reason "<为什么删>"')
        return 1
    print("\n结论：所有删除都有碑。")
    return 0


def cmd_list(args) -> int:
    known = tombstones()
    if not known:
        print("graveyard/ 是空的。")
        return 0
    for path, stone in sorted(known.items()):
        print(f"{path:<40} {stone}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="tombstone", description="删除留碑")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_new = sub.add_parser("new", help="为一个已删除的文件立碑")
    p_new.add_argument("--path", required=True)
    p_new.add_argument("--reason", required=True, help="为什么删（不许写「清理」）")
    p_new.add_argument("--at", default=None, help="删除该文件的提交；默认自动查找")
    p_new.add_argument("--by", default="乌有先生")
    p_new.set_defaults(func=cmd_new)

    p_check = sub.add_parser("check", help="检查有没有无碑的删除")
    p_check.add_argument("--range", default=None, help="如 A..B；默认整部历史")
    p_check.set_defaults(func=cmd_check)

    p_list = sub.add_parser("list", help="列出所有碑")
    p_list.set_defaults(func=cmd_list)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
