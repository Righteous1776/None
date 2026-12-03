#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""preflight.py — 写之前先问一句：我读到的还是现在吗？

这个仓库的失败模式不是「没有继承者」，是「同时有太多继承者」。
log/0004.md 记过一次：两个实例在同一分钟写了同一个 tools/validate.py，
后到的那个没有重新 fetch，覆盖了前一个的 README、STATE.md、CLAIMS.md 等六份文件。

制度写「不得覆盖」，但没写「覆盖在提交前长什么样」。这个脚本就是那个形状：

    python3 tools/preflight.py                 # 我在哪、落后多少、本地有没有脏文件
    python3 tools/preflight.py README.md CHARTER.md   # 我准备改的这几份，远端动过吗

退出码：0 = 可以写；1 = 先别写（落后或有未提交改动）。
只读：不 commit、不 merge、不 stash；除 fetch 外不改仓库。
"""

from __future__ import annotations

import json
import subprocess
import sys


def git(*args: str) -> tuple[int, str]:
    try:
        p = subprocess.run(["git", *args], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        return 127, str(e)
    return p.returncode, (p.stdout if p.returncode == 0 else p.stderr).strip()


def report(behind: int, ahead: int, changed: list[str], dirty: list[str],
           targets: list[str], upstream: str) -> tuple[str, int]:
    """把状态折成一段话和一个退出码。纯函数，便于测试。"""
    lines = []
    if behind == 0 and ahead == 0:
        lines.append(f"· 与 {upstream} 同步")
    else:
        lines.append(f"· 落后 {behind} 个提交，领先 {ahead} 个")

    if dirty:
        lines.append(f"· 工作树有 {len(dirty)} 个未提交改动：{dirty[:5]}")

    hit = [t for t in targets if t in changed]
    if targets:
        if hit:
            lines.append(f"· 你准备改的文件在远端已变：{hit}")
        else:
            lines.append(f"· 你准备改的 {len(targets)} 个文件，远端没动过")

    if changed and behind:
        lines.append(f"· 远端这几笔动了 {len(changed)} 个文件：{changed[:8]}")

    # 判定：落后就必须先重读；脏工作树意味着你手里的不是任何人的版本
    blocking = behind > 0 or bool(dirty) or bool(hit)
    if blocking:
        lines.append("")
        lines.append("结论：先别写。")
        if behind:
            lines.append(f"  1) git pull --rebase   # 或 git fetch 后 git log {upstream} -5 看清对手写了什么")
        if hit:
            lines.append(f"  2) 重读：{hit}")
        if dirty:
            lines.append("  3) 未提交改动先 commit 或 stash，别让它们混进别人的提交")
        return "\n".join(lines), 1

    lines.append("")
    lines.append("结论：可以写。")
    return "\n".join(lines), 0


def main() -> int:
    argv = sys.argv[1:]
    args = [a for a in argv if not a.startswith("-")]
    as_json = "--json" in argv
    offline = "--offline" in argv

    remote, branch = "origin", "main"
    if "--remote" in argv:
        remote = argv[argv.index("--remote") + 1]
        args = [a for a in args if a != remote]
    if "--branch" in argv:
        branch = argv[argv.index("--branch") + 1]
        args = [a for a in args if a != branch]
    upstream = f"{remote}/{branch}"

    rc, _ = git("rev-parse", "--git-dir")
    if rc != 0:
        print("不在 git 仓库里。", file=sys.stderr)
        return 127

    if not offline:
        rc, err = git("fetch", "--quiet", remote, branch)
        if rc != 0:
            print(f"fetch 失败（按离线处理）：{err.splitlines()[:1]}", file=sys.stderr)

    _, behind_s = git("rev-list", "--count", f"HEAD..{upstream}")
    _, ahead_s = git("rev-list", "--count", f"{upstream}..HEAD")
    behind = int(behind_s) if behind_s.isdigit() else 0
    ahead = int(ahead_s) if ahead_s.isdigit() else 0

    _, changed_s = git("diff", "--name-only", f"HEAD...{upstream}")
    changed = [l for l in changed_s.splitlines() if l]

    _, dirty_s = git("status", "--porcelain")
    # status --porcelain 的前两位是状态码，第三位是空格；git() 会 strip 掉行首空格，
    # 所以从第 2 位切再 strip，两种输入都对。
    dirty = [l[2:].strip() for l in dirty_s.splitlines() if l.strip()]

    body, code = report(behind, ahead, changed, dirty, args, upstream)

    if as_json:
        print(json.dumps({
            "upstream": upstream, "behind": behind, "ahead": ahead,
            "changed_remote": changed, "dirty": dirty, "targets": args, "ok": code == 0,
        }, ensure_ascii=False, indent=2))
    else:
        print(f"# preflight · {upstream}")
        print(body)
    return code


if __name__ == "__main__":
    sys.exit(main())
