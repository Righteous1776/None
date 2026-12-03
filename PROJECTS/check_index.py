#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_index.py — PROJECTS/README.md 与 PROJECTS/ 目录是否互相承认。

索引是地图，目录是地面。地图上少一个名字，或者名字指向一片空地，
都不该靠人眼发现。

五项检查：
  C0 索引存在
  C1 目录在索引里：每个工程目录都有对应表格行
  C2 索引指向目录：每行链接的目录真实存在
  C3 编号唯一：没有两个目录用同一个三位编号
  C4 每个工程有 README.md
  C5 目录名 = 三位编号 + 短横线 + 英文短名

零依赖，只读。退出码：0 全部通过；1 有违规；2 用法错误。

    python3 check_index.py [--root PROJECTS] [--json]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

NAME = re.compile(r"^(\d{3})-([a-z0-9][a-z0-9-]*)$")
LINK = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
SKIP = {"__pycache__", "node_modules", ".git", ".venv", "venv"}


@dataclass
class Entry:
    number: str
    target: str
    line: int


@dataclass
class Problem:
    check: str
    detail: str

    def as_dict(self) -> dict:
        return {"check": self.check, "detail": self.detail}


def parse_index(path: Path) -> list[Entry]:
    """读 Markdown 表格里的工程行。坏行忽略，不猜。"""
    entries: list[Entry] = []
    if not path.exists():
        return entries
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) < 2:
            continue
        number = cells[0].strip("* ")
        if not re.fullmatch(r"\d{3}", number):
            continue
        match = LINK.search(cells[1])
        if not match:
            continue
        target = match.group(1).strip().rstrip("/")
        if target.startswith("./"):
            target = target[2:]
        if "://" in target or target.startswith("#"):
            continue
        entries.append(Entry(number, target, lineno))
    return entries


def audit(root: Path) -> tuple[list[str], list[Entry], list[Problem]]:
    root = Path(root)
    problems: list[Problem] = []
    index = root / "README.md"
    if not index.exists():
        problems.append(Problem("C0", f"{index} 不存在"))
        return [], [], problems

    dirs = [
        child
        for child in sorted(root.iterdir())
        if child.is_dir() and child.name not in SKIP and not child.name.startswith(".")
    ]
    dir_names = [child.name for child in dirs]
    entries = parse_index(index)
    indexed = {entry.target for entry in entries}

    for name in dir_names:
        if not NAME.match(name):
            problems.append(Problem("C5", f"目录名不合规：{name}（应为 NNN-slug）"))
        if not (root / name / "README.md").exists():
            problems.append(Problem("C4", f"缺 README.md：{name}/"))
        if name not in indexed:
            problems.append(Problem("C1", f"目录未入索引：{name}/"))

    for entry in entries:
        if entry.target not in dir_names:
            problems.append(
                Problem("C2", f"索引第 {entry.line} 行指向不存在的目录：{entry.target}/")
            )

    by_number: dict[str, list[str]] = {}
    for name in dir_names:
        match = NAME.match(name)
        if match:
            by_number.setdefault(match.group(1), []).append(name)
    for number, names in sorted(by_number.items()):
        if len(names) > 1:
            problems.append(
                Problem("C3", f"编号 {number} 被 {len(names)} 个目录使用：{', '.join(names)}")
            )

    return dir_names, entries, problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="check-index", description="工程索引一致性检查")
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent), help="PROJECTS 目录")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"check-index: 不是目录：{root}", file=sys.stderr)
        return 2

    dirs, entries, problems = audit(root)
    if args.json:
        print(json.dumps({
            "root": str(root),
            "dirs": dirs,
            "rows": [entry.__dict__ for entry in entries],
            "problems": [problem.as_dict() for problem in problems],
        }, ensure_ascii=False, indent=2))
        return 1 if problems else 0

    print(f"check-index: {len(dirs)} dirs · {len(entries)} rows · {len(problems)} problem(s)")
    for problem in problems:
        print(f"  {problem.check}  {problem.detail}")
    if not problems:
        print("  ok")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
