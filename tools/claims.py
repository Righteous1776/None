#!/usr/bin/env python3
"""claims.py — 跑一遍 [A] 断言自己引用的命令。

这个仓库用四级制给断言打分。[A] 的定义不是「我确信」，而是「有可复现的
命令」——但到今天为止，没有任何程序真的去跑那行命令。分级因此只检查了
「有没有写命令」，没检查「命令还跑不跑得通」。

本工具补上后半句：从 CLAIMS 表里抽出 [A] 行引用的 python 命令，逐条执行，
报告通过、失败、超时、缺文件、不安全、不可执行。

它只跑白名单内的东西：
  · 第一条必须是 python3 / python；
  · 跳过解释器参数后，第二条必须是以 .py 结尾、位于仓库内的文件；
  · 含 ; | & > < ` $ 换行的一律拒绝。

用法：
    python3 tools/claims.py                       # 默认 ledger/CLAIMS.md
    python3 tools/claims.py --all                 # 所有 **/CLAIMS.md
    python3 tools/claims.py --strict              # 有失败则退出码 1
    python3 tools/claims.py --json

退出码：0 = 没有失败；1 = --strict 且有失败；2 = 参数/文件错误。
"""

from __future__ import annotations

import argparse
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional

CLAIM_ID = re.compile(r"^C\d+[A-Za-z]?$")
CODE_SPAN = re.compile(r"`([^`]+)`")
FORBIDDEN = set(";|&><`$\n\r")


class Unsupported(Exception):
    pass


def parse_claims(text: str) -> List[Dict[str, str]]:
    """Read main claim tables only. Correction tables reuse the same C-ids."""
    rows: List[Dict[str, str]] = []
    header: Optional[List[str]] = None

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            header = None
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if any("claim" in cell.lower() for cell in cells) and any(
            "grade" in cell.lower() for cell in cells
        ):
            header = cells
            continue
        if header is None or len(cells) != len(header):
            continue
        record = dict(zip((cell.lower() for cell in header), cells))
        cid = record.get("#", "")
        if not CLAIM_ID.match(cid):
            continue
        if record.get("grade") != "[A]":
            continue
        rows.append({"id": cid, "claim": record.get("claim", ""), "basis": record.get("basis", "")})
    return rows


def commands_in(basis: str) -> List[str]:
    found = []
    for span in CODE_SPAN.findall(basis):
        span = span.strip()
        if span.startswith("python3 ") or span.startswith("python "):
            found.append(span)
    return found


def check_command(root: Path, command: str, timeout: int) -> Dict[str, str]:
    if any(ch in FORBIDDEN for ch in command):
        return {"status": "unsafe", "detail": "命令含 shell 元字符"}
    try:
        parts = shlex.split(command)
    except ValueError as exc:
        return {"status": "unsafe", "detail": "无法解析：%s" % exc}
    if not parts or parts[0] not in ("python3", "python"):
        return {"status": "unsafe", "detail": "只允许 python 解释器"}

    index = 1
    interpreter_flags = []
    while index < len(parts) and parts[index].startswith("-"):
        interpreter_flags.append(parts[index])
        index += 1
    if index >= len(parts):
        return {"status": "unsafe", "detail": "没有脚本路径"}

    script = parts[index]
    if not script.endswith(".py"):
        return {"status": "unsafe", "detail": "不是 .py 文件"}
    path = (root / script).resolve()
    root_resolved = root.resolve()
    if path != root_resolved and root_resolved not in path.parents:
        return {"status": "unsafe", "detail": "脚本在仓库之外"}
    if not path.exists():
        return {"status": "missing", "detail": "文件不存在：%s" % script}

    try:
        proc = subprocess.run(
            [sys.executable, *interpreter_flags, str(path), *parts[index + 1 :]],
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "detail": "超过 %d 秒" % timeout}

    if proc.returncode == 0:
        return {"status": "pass", "detail": ""}
    tail = (proc.stderr or proc.stdout or "").strip().splitlines()
    return {"status": "fail", "detail": ("退出码 %d；%s" % (proc.returncode, tail[-1] if tail else "")).strip()}


def check_file(root: Path, path: Path, timeout: int) -> List[Dict[str, str]]:
    # 命令是「站在写它的那个人所在的地方」敲的：NULLIUS/ledger/CLAIMS.md 里的
    # `tools/exam.py` 指的是 NULLIUS/tools/exam.py，不是仓库根的 tools/。
    base = path.parent.parent if path.parent.name == "ledger" else path.parent
    text = path.read_text(encoding="utf-8", errors="replace")
    results = []
    for row in parse_claims(text):
        commands = commands_in(row["basis"])
        if not commands:
            results.append(
                {"id": row["id"], "status": "uncheckable", "command": "", "detail": "没有可执行的 python 命令"}
            )
            continue
        for command in commands:
            outcome = check_command(base, command, timeout)
            results.append({"id": row["id"], **outcome, "command": command})
    return results


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="claims", description="复核 [A] 断言引用的命令")
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument("--file", default="ledger/CLAIMS.md")
    parser.add_argument("--all", action="store_true", help="扫描所有 **/CLAIMS.md")
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--strict", action="store_true", help="有失败则退出码 1")
    args = parser.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print("FAIL: %s 不是目录" % root, file=sys.stderr)
        return 2

    if args.all:
        files = sorted(p for p in root.rglob("CLAIMS.md") if ".git" not in p.parts)
    else:
        files = [root / args.file]
    if not files or not all(p.exists() for p in files):
        print("FAIL: 找不到 CLAIMS 文件", file=sys.stderr)
        return 2

    results = []
    for path in files:
        for item in check_file(root, path, args.timeout):
            item["file"] = str(path.relative_to(root))
            results.append(item)

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        print("claims — [A] 断言的可执行复核")
        for path in files:
            print("文件 %s" % path.relative_to(root))
        print("")
        if not results:
            print("没有 [A] 断言。")
        else:
            print("%-6s %-12s %-12s %s" % ("断言", "状态", "文件", "命令"))
            for item in results:
                print(
                    "%-6s %-12s %-12s %s"
                    % (item["id"], item["status"], item["file"], item.get("command", "") or "—")
                )
                if item.get("detail"):
                    print("       %s" % item["detail"])
        print("")
        counts: Dict[str, int] = {}
        for item in results:
            counts[item["status"]] = counts.get(item["status"], 0) + 1
        print("共 %d 条：%s" % (len(results), "，".join("%s %d" % (k, v) for k, v in sorted(counts.items()))))
        print("不可执行不等于假；它只是还没有被机器复核。")

    if args.strict and any(item["status"] in ("fail", "timeout", "missing") for item in results):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
