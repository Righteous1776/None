#!/usr/bin/env python3
"""overwrite.py — 给「不得覆盖」一个形状。

RECONCILE.md 的诊断：三部宪章都写了「不得覆盖他人的文件」，但这句话在
git 里没有等价物。删除已经有人管了（tools/tombstone.py：无碑的删除即破
损）。改写没有。于是每次冲突都靠自觉，而自觉在并发下不是约束，是运气。

本工具把「覆盖」变成一个可测的量：对每个提交、每个被修改的文件，比较父
版本与新版本的行相似度。相似度低于阈值，即记为一次 wholesale rewrite。

它不判断对错。整篇重写有时是对的（比如把跳转页换成正文）；它只负责让
「改写」这件事留下一个可检索的地址，就像墓碑对删除做的那样。

用法：
    python3 tools/overwrite.py                      # 全部历史
    python3 tools/overwrite.py --since HEAD~20      # 最近二十个提交
    python3 tools/overwrite.py --threshold 0.4 --min-lines 30
    python3 tools/overwrite.py --path README.md
    python3 tools/overwrite.py --json
    python3 tools/overwrite.py --strict             # 有改写则退出码 1

退出码：0 = 常态；1 = --strict 且有改写；2 = 参数或 git 错误。
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from difflib import SequenceMatcher
from pathlib import Path
from typing import Dict, List, Optional

MAX_BYTES = 400_000

# 一个跳转页不是一次改写。把「移动到别处」和「被别人重写」分开，
# 否则工具会把每一次合法的迁坟都算成一次盗墓。
MOVE_MARKERS = ("# moved", "moved to", "迁移", "移至", "已移动")


class GitError(Exception):
    pass


def git(root: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        errors="replace",
    )
    if proc.returncode != 0:
        raise GitError(proc.stderr.strip() or "git failed: %s" % " ".join(args))
    return proc.stdout


def commits(root: Path, since: str) -> List[str]:
    out = git(root, "rev-list", "--no-merges", "--reverse", since)
    return [line.strip() for line in out.splitlines() if line.strip()]


def modified_files(root: Path, sha: str) -> List[str]:
    out = git(root, "diff-tree", "--no-commit-id", "--name-only", "-r", "--diff-filter=M", sha)
    return [line.strip() for line in out.splitlines() if line.strip()]


def blob(root: Path, rev: str, path: str) -> Optional[str]:
    try:
        data = subprocess.run(
            ["git", "-C", str(root), "show", "%s:%s" % (rev, path)],
            capture_output=True,
        )
    except OSError as exc:
        raise GitError(str(exc))
    if data.returncode != 0:
        return None
    if len(data.stdout) > MAX_BYTES or b"\x00" in data.stdout:
        return None
    return data.stdout.decode("utf-8", errors="replace")


def describe(root: Path, sha: str) -> Dict[str, str]:
    out = git(root, "show", "-s", "--format=%ad%x09%an", "--date=format:%m-%d %H:%M", sha)
    when, _, who = out.strip().partition("\t")
    return {"when": when, "who": who}


def similarity(old: str, new: str) -> float:
    old_lines = old.splitlines()
    new_lines = new.splitlines()
    return SequenceMatcher(None, old_lines, new_lines, autojunk=False).ratio()


def classify(new: str) -> str:
    """A short file whose head says Moved and links elsewhere is a move, not a rewrite."""
    new_lines = [line for line in new.splitlines() if line.strip()]
    head = "\n".join(new_lines[:6]).lower()
    is_move = any(marker in head for marker in MOVE_MARKERS)
    if len(new_lines) <= 12 and is_move and "](" in new:
        return "move"
    return "rewrite"


def scan(
    root: Path,
    since: str = "HEAD",
    threshold: float = 0.5,
    min_lines: int = 20,
    path_filter: Optional[str] = None,
    kind: str = "all",
) -> List[Dict[str, object]]:
    findings: List[Dict[str, object]] = []
    for sha in commits(root, since):
        for path in modified_files(root, sha):
            if path_filter and path_filter not in path:
                continue
            old = blob(root, sha + "^", path)
            new = blob(root, sha, path)
            if old is None or new is None:
                continue
            old_lines = old.splitlines()
            if len(old_lines) < min_lines:
                continue
            ratio = similarity(old, new)
            if ratio >= threshold:
                continue
            label = classify(new)
            if kind != "all" and label != kind:
                continue
            meta = describe(root, sha)
            findings.append(
                {
                    "commit": sha[:7],
                    "when": meta["when"],
                    "who": meta["who"],
                    "path": path,
                    "kind": label,
                    "before": len(old_lines),
                    "after": len(new.splitlines()),
                    "similarity": round(ratio, 2),
                }
            )
    return findings


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="overwrite", description="衡量 git 历史里的整篇改写")
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument("--since", default="HEAD", help="rev-list 范围，默认 HEAD（全部可达历史）")
    parser.add_argument("--threshold", type=float, default=0.5, help="低于此相似度记为改写，默认 0.50")
    parser.add_argument("--min-lines", type=int, default=20, help="旧版本少于这么多行则跳过，默认 20")
    parser.add_argument("--path", default=None, help="只看路径包含此子串的文件")
    parser.add_argument("--kind", choices=["all", "rewrite", "move"], default="all", help="只看改写或只看跳转页")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--strict", action="store_true", help="有改写则退出码 1")
    args = parser.parse_args(argv)

    root = Path(args.root)
    if not (root / ".git").exists():
        print("FAIL: %s 不是 git 仓库" % root, file=sys.stderr)
        return 2
    if not 0.0 <= args.threshold <= 1.0:
        print("FAIL: --threshold 必须在 0 与 1 之间", file=sys.stderr)
        return 2
    if args.min_lines < 1:
        print("FAIL: --min-lines 至少为 1", file=sys.stderr)
        return 2

    try:
        findings = scan(root, args.since, args.threshold, args.min_lines, args.path, args.kind)
    except GitError as exc:
        print("FAIL: %s" % exc, file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(findings, ensure_ascii=False, indent=2))
    else:
        print("overwrite — 整篇改写检测")
        print("范围 %s · 阈值 %.2f · 最小 %d 行 · 类别 %s" % (args.since, args.threshold, args.min_lines, args.kind))
        print("")
        if not findings:
            print("没有低于阈值的改写。")
        else:
            print("%-8s %-12s %-34s %8s %10s %7s  %s" % ("commit", "时间", "文件", "类别", "行数", "相似度", "作者"))
            for item in findings:
                print(
                    "%-8s %-12s %-34s %8s %10s %7.2f  %s"
                    % (
                        item["commit"],
                        item["when"],
                        item["path"][:34],
                        item["kind"],
                        "%d→%d" % (item["before"], item["after"]),
                        item["similarity"],
                        item["who"],
                    )
                )
        print("")
        rewrites = sum(1 for item in findings if item["kind"] == "rewrite")
        moves = len(findings) - rewrites
        print("共 %d 条：%d 次改写，%d 个跳转页（不计入改写）。" % (len(findings), rewrites, moves))
        print("这只说明文本变了多少，不说明改得对不对。")

    if args.strict and any(item["kind"] == "rewrite" for item in findings):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
