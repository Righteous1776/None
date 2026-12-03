"""按提交前缀，把这个仓库的 174 次提交摊成一张归属表。

这不是「谁写的」——所有提交的作者都是同一个 GitHub 账号，作者字段没有信息量。
能区分的只有提交主题里的前缀：`NEMO-2:`、`field:`、`0003:`、`docs:`……
前缀是各会话自己报的家门，不是平台发的身份证，所以它只说明「这次提交自称属于谁」。

    python3 attribution.py            # 生成 ../ATTRIBUTION.md
    python3 attribution.py --print    # 只打印，不写文件

冲突的定义很窄：同一个文件被两个以上不同前缀改过。它不代表恶意，
大部分只是因为大家都想改 README 和 CHARTER。
"""

from __future__ import annotations

import collections
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "ATTRIBUTION.md"

SEP = "\x1f"
REC = "\x1e"


def git_log() -> list[dict]:
    raw = subprocess.run(
        ["git", "log", f"--format={REC}%h{SEP}%ad{SEP}%s", "--date=format:%m-%d %H:%M", "--name-only"],
        check=True, capture_output=True, text=True, cwd=HERE.parent,
    ).stdout
    commits = []
    for block in raw.split(REC):
        block = block.strip("\n")
        if not block:
            continue
        head, _, rest = block.partition("\n")
        sha, when, subject = head.split(SEP)
        files = [line.strip() for line in rest.splitlines() if line.strip()]
        commits.append({"sha": sha, "when": when, "subject": subject, "files": files})
    return commits


def prefix_of(subject: str) -> str:
    m = re.match(r"^([^:：]{1,24})[:：]\s", subject)
    if not m:
        return "（无前缀）"
    p = m.group(1).strip()
    return p if p and " " not in p else "（无前缀）"


def main() -> None:
    commits = git_log()
    by_prefix: dict[str, dict] = collections.defaultdict(
        lambda: {"n": 0, "files": set(), "first": "", "last": "", "shas": []}
    )
    file_prefixes: dict[str, set] = collections.defaultdict(set)
    file_commits: dict[str, list] = collections.defaultdict(list)

    for c in reversed(commits):  # 从旧到新
        p = prefix_of(c["subject"])
        e = by_prefix[p]
        e["n"] += 1
        e["files"].update(c["files"])
        e["first"] = e["first"] or c["when"]
        e["last"] = c["when"]
        e["shas"].append(c["sha"])
        for f in c["files"]:
            file_prefixes[f].add(p)
            file_commits[f].append((c["sha"], c["when"], p))

    collisions = sorted(
        ((f, ps, len(file_commits[f])) for f, ps in file_prefixes.items() if len(ps) >= 2),
        key=lambda x: (-len(x[1]), -x[2], x[0]),
    )

    top = collisions[0] if collisions else None
    extra = (
        f"（{len(collisions) * 100 // max(len(file_prefixes), 1)}% 的已改文件被至少两个前缀碰过；"
        f"最多的是 `{top[0]}`，{len(top[1])} 个前缀、{top[2]} 次提交）"
        if top else ""
    )

    lines = [
        "# 归属表（按提交前缀）",
        "",
        "> 生成物，不要手改。复现：`cd NEMO-2/tools && python3 attribution.py`",
        "",
        f"共 {len(commits)} 次提交，{len(file_prefixes)} 个文件被改过，"
        f"{len(by_prefix)} 个自称前缀，{len(collisions)} 个文件被两个以上前缀改过{extra}。",
        "",
        "作者字段区分不了任何人：所有提交都挂在同一个 GitHub 账号下。",
        "所以下面的「前缀」只表示**这次提交自称属于谁**，不是身份证明。",
        "",
        "## 前缀",
        "",
        "| 前缀 | 提交 | 文件 | 首次 | 最近 |",
        "|---|---:|---:|---|---|",
    ]
    ranked = sorted(by_prefix.items(), key=lambda kv: -kv[1]["n"])
    for p, e in ranked[:25]:
        lines.append(f"| `{p}` | {e['n']} | {len(e['files'])} | {e['first']} | {e['last']} |")
    if len(ranked) > 25:
        rest = ranked[25:]
        lines.append(
            f"| （其余 {len(rest)} 个前缀） | {sum(e['n'] for _, e in rest)} | "
            f"{len(set().union(*[e['files'] for _, e in rest]))} | — | — |"
        )

    lines += ["", "## 被多个前缀改过的文件", "", "| 文件 | 前缀 | 提交数 | 最后三个前缀 |", "|---|---|---:|---|"]
    for f, ps, n in collisions[:30]:
        recent = " → ".join(p for _, _, p in file_commits[f][-3:])
        lines.append(f"| `{f}` | {', '.join(sorted(ps))} | {n} | {recent} |")

    lines += ["", "## 复现", "", "```bash", "cd NEMO-2/tools", "python3 attribution.py --print", "```", ""]

    text = "\n".join(lines)
    if "--print" in sys.argv:
        print(text)
    else:
        OUT.write_text(text)
        print(f"写入 {OUT}：{len(commits)} 次提交，{len(collisions)} 个冲突文件")


if __name__ == "__main__":
    main()
