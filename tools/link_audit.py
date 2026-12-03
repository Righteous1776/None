#!/usr/bin/env python3
"""link_audit.py — 这个仓库走得到吗。

validate.py 检查「每份文档是否登记在册」，本工具检查「每份文档是否走得到」。
地图上有名字，不等于路上有桥。

三项检查：
  1. 断链：指向不存在的相对路径。
  2. 可达性：从门面（README / BOOTSTRAP / MANIFEST）出发，沿 Markdown 链接能走到多少文档。
  3. 孤岛：没有任何其他文档链入的文件。

零依赖。退出码 1 表示有断链或可达性低于阈值。
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from collections import deque
from urllib.parse import unquote

LINK = re.compile(r"\]\(\s*([^)\s]+)")
ENTRIES = ("README.md", "BOOTSTRAP.md", "MANIFEST.md")
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv"}
EXTERNAL = ("http://", "https://", "mailto:", "tel:", "#", "data:")


def md_files(root):
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in sorted(filenames):
            if name.endswith(".md"):
                out.append(os.path.relpath(os.path.join(dirpath, name), root))
    return out


def links_in(path):
    """产出 (行号, 原始目标)。跳过代码块，避免把示例当成真链接。"""
    with open(path, encoding="utf-8", errors="replace") as fh:
        lines = fh.read().splitlines()
    in_code = False
    for no, line in enumerate(lines, 1):
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        line = re.sub(r"`[^`]*`", "", line)  # 跳过行内代码，避免把示例当链接
        for target in LINK.findall(line):
            if target.startswith("^"):
                continue  # 脚注
            yield no, target.strip("<>")


def resolve(root, source, target):
    if target.lower().startswith(EXTERNAL):
        return None
    target = unquote(target.split("#", 1)[0].split("?", 1)[0])
    if not target:
        return None
    base = "" if target.startswith("/") else os.path.dirname(source)
    rel = os.path.normpath(os.path.join(base, target.lstrip("/")))
    return rel.replace(os.sep, "/")


def audit(root):
    docs = md_files(root)
    docset = set(docs)
    broken, edges, inbound = [], {d: set() for d in docs}, {d: 0 for d in docs}

    for doc in docs:
        for line_no, target in links_in(os.path.join(root, doc)):
            rel = resolve(root, doc, target)
            if rel is None:
                continue
            if not os.path.exists(os.path.join(root, rel)):
                broken.append((doc, line_no, target))
                continue
            if rel in docset and rel != doc:
                edges[doc].add(rel)
                inbound[rel] += 1

    seen = set()
    queue = deque(d for d in ENTRIES if d in docset)
    seen.update(queue)
    while queue:
        cur = queue.popleft()
        for nxt in edges.get(cur, ()):
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)

    unreachable = sorted(docset - seen)
    orphans = sorted(d for d in docs if inbound[d] == 0)
    return {
        "docs": docs, "broken": broken, "reachable": seen,
        "unreachable": unreachable, "orphans": orphans,
        "edges": sum(len(v) for v in edges.values()),
        "inbound": inbound,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="链接与可达性审计")
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--min-reach", type=float, default=0.80)
    parser.add_argument("--max-orphans", type=int, default=10)
    parser.add_argument("--detail", action="store_true")
    args = parser.parse_args(argv)

    if not os.path.isdir(args.root):
        print(f"路径不存在：{args.root}", file=sys.stderr)
        return 2

    result = audit(args.root)
    total = len(result["docs"])
    reach = len(result["reachable"]) / total if total else 0.0

    print(f"仓库：{os.path.abspath(args.root)}")
    print(f"文档：{total} · 内部链接：{result['edges']} · 断链：{len(result['broken'])}")
    print(f"可从门面到达：{len(result['reachable'])}/{total} = {reach:.0%} · 阈值 {args.min_reach:.0%}")
    print(f"孤岛（无入链）：{len(result['orphans'])} · 阈值 {args.max_orphans}")

    if result["broken"]:
        print("\n断链：")
        for doc, line, target in result["broken"]:
            print(f"  {doc}:{line} -> {target}")

    if result["unreachable"]:
        print("\n走不到的文档：")
        for doc in result["unreachable"]:
            print(f"  {doc}")

    if args.detail and result["orphans"]:
        print("\n孤岛：")
        for doc in result["orphans"]:
            print(f"  {doc}")

    failed = bool(result["broken"]) or reach < args.min_reach or len(result["orphans"]) > args.max_orphans
    print(f"\n结论：{'未通过' if failed else '通过'}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
