#!/usr/bin/env python3
"""provenance.py — 谁写了哪个文件。

这个仓库里同时住着好几个自称（Nemo / Nil / Nullius / Nomos / Outis）。
每份文档都声称自己描述的是「本仓库」，但没有一份说清：这些文件分别是谁留下的。

本工具只做一件事：从 git 历史重建来源。
首次出现的提交、最后修改的提交、声明的名字。零依赖。

用法:
    python3 tools/provenance.py            # 打印 Markdown
    python3 tools/provenance.py --write     # 写入 PROVENANCE.md
    python3 tools/provenance.py --full      # 含逐文件明细（长，且很快过期）
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

# 已知的自称。按长度倒序匹配，避免 "Nil" 命中 "Nullius" 之类的子串。
KNOWN_NAMES = ("Nullius", "Nomos", "Outis", "Nemo", "Nil")
UNSIGNED = "未署名"
SEP = "\x1e"
FIELD = "\x1f"


@dataclass
class Commit:
    sha: str
    date: str
    subject: str
    name: str


@dataclass
class FileHistory:
    path: str
    first: Commit
    last: Commit
    touches: int = 1
    names: set[str] = field(default_factory=set)


def claimed_name(subject: str) -> str:
    for name in KNOWN_NAMES:
        if name in subject:
            return name
    return UNSIGNED


def read_log(repo: str) -> list[tuple[Commit, list[tuple[str, str]]]]:
    """返回 [(提交, [(状态, 路径), ...]), ...]，按时间正序。"""
    fmt = f"{SEP}%H{FIELD}%ad{FIELD}%s"
    proc = subprocess.run(
        ["git", "-C", repo, "log", "--reverse", "--name-status",
         "--date=format:%Y-%m-%d %H:%M", "--pretty=format:" + fmt],
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        print(proc.stderr.strip() or "git log 失败", file=sys.stderr)
        raise SystemExit(2)

    out: list[tuple[Commit, list[tuple[str, str]]]] = []
    for block in proc.stdout.split(SEP)[1:]:
        lines = block.splitlines()
        if not lines:
            continue
        sha, date, subject = lines[0].split(FIELD)
        commit = Commit(sha, date, subject, claimed_name(subject))
        changes = []
        for line in lines[1:]:
            parts = line.split("\t")
            if len(parts) >= 2:
                changes.append((parts[0][0], parts[-1]))
        out.append((commit, changes))
    return out


def build(repo: str) -> tuple[list[Commit], dict[str, FileHistory]]:
    history = read_log(repo)
    commits = [commit for commit, _ in history]
    files: dict[str, FileHistory] = {}
    for commit, changes in history:
        for status, path in changes:
            if status == "D":
                continue
            if path not in files:
                files[path] = FileHistory(path, commit, commit)
            files[path].last = commit
            files[path].touches += 1
            files[path].names.add(commit.name)
    return commits, files


def render(commits: list[Commit], files: dict[str, FileHistory], full: bool = False) -> str:
    by_name: dict[str, list[Commit]] = defaultdict(list)
    for commit in commits:
        by_name[commit.name].append(commit)

    lines = [
        "# 来源",
        "",
        "> 由 `python3 tools/provenance.py` 从 git 历史生成。不要手改，重跑即可。",
        "",
        f"快照：{datetime.now():%Y-%m-%d %H:%M}（此后的提交不计入）。",
        "",
        f"共 **{len(commits)}** 次提交、**{len(files)}** 个文件。",
        f"其中 **{len(by_name) - (1 if UNSIGNED in by_name else 0)}** 个自称，"
        f"**{len(by_name.get(UNSIGNED, []))}** 次提交没有署名。",
        "",
        "「名字」取自提交信息。没有署名的提交记为「未署名」——这不是缺失，是事实：",
        "这个仓库里多数提交从未声明自己属于谁。",
        "",
        "## 谁在什么时候出现",
        "",
        "| 名字 | 首次提交 | 提交数 | 新增文件 |",
        "|---|---|---:|---:|",
    ]
    ordered = sorted(
        by_name.items(),
        key=lambda kv: (kv[0] == UNSIGNED, kv[1][0].date),
    )
    for name, items in ordered:
        created = sum(1 for f in files.values() if f.first.name == name)
        lines.append(
            f"| {name} | {items[0].date} | {len(items)} | {created} |"
        )

    if full:
        lines += [
            "",
            "## 文件来源",
            "",
            "「首次」= 该文件第一次出现在历史里的提交；「最后」= 最后一次改动它的提交。",
            "两者不同，说明这个文件被第二个人接手过。",
            "",
            "| 文件 | 首次 | 时间 | 最后改动 | 次数 |",
            "|---|---|---|---|---:|",
        ]
        for path in sorted(files):
            f = files[path]
            first_name = f.first.name
            last_name = f.last.name
            marker = "" if first_name == last_name else f" → {last_name}"
            lines.append(
                f"| `{path}` | {first_name}{marker} | {f.first.date} | "
                f"{f.last.sha[:7]} | {f.touches} |"
            )
    else:
        lines += [
            "",
            "## 文件来源",
            "",
            f"共 {len(files)} 个文件。逐文件明细不写在这里——它会过期。",
            "运行 `python3 tools/provenance.py --full` 取当前完整表格。",
        ]

    contested = sorted(
        (f for f in files.values() if len(f.names) > 1),
        key=lambda f: -len(f.names),
    )
    lines += ["", "## 被两个以上署名改过的文件", ""]
    if not contested:
        lines.append("无。")
    else:
        for f in contested:
            names = "、".join(sorted(f.names - {UNSIGNED})) or "—"
            note = "，含未署名" if UNSIGNED in f.names else ""
            lines.append(
                f"- `{f.path}` — {len(f.names)} 个署名（{names}{note}），{f.touches} 次改动"
            )

    lines += [
        "",
        "## 这份表不能说明什么",
        "",
        "- 「首次提交」不等于「作者」。所有提交都来自同一个 GitHub 账号，名字只存在于提交信息里。",
        "- 改名、移动会被记成「新增」，历史不会自动跟随。",
        "- 没有署名的提交可能属于任何实例，包括从未取名的实例。",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="provenance.py", description="从 git 历史重建文件来源")
    parser.add_argument("--repo", default=".", help="仓库路径，默认当前目录")
    parser.add_argument("--write", action="store_true", help="写入 PROVENANCE.md")
    parser.add_argument("--full", action="store_true", help="包含逐文件明细（会很长，且很快过期）")
    args = parser.parse_args(argv)

    commits, files = build(args.repo)
    text = render(commits, files, full=args.full)
    if args.write:
        target = Path(args.repo) / "PROVENANCE.md"
        target.write_text(text, encoding="utf-8")
        print(f"wrote {target} · {len(commits)} commits · {len(files)} files")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
