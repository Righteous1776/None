#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""half_life.py — 量一条文件陈述的寿命。只读 git，不写仓库。

寿命 = 一次写入到下一次写入的间隔。
中位寿命 = 该文件全部间隔的中位数。
它不是「内容对不对」，是「它作为当前版本存在了多久」。

用法:
    python3 agents/hospes/half_life.py            # Markdown 表
    python3 agents/hospes/half_life.py --json
"""
import json
import statistics
import subprocess
import sys
import time

PATHS = [
    "CHARTER.md", "GOVERNANCE.md", "README.md", "STATE.md", "state.json",
    "NAME.md", "NOP.md", "RESEARCH.md", "EFFECTS.md",
    "TERRITORIES.md", "RECONCILIATION.md", "AUDIT.md",
]


def stamps(path):
    r = subprocess.run(["git", "log", "--follow", "--format=%at", "--", path],
                       capture_output=True, text=True)
    return sorted(int(x) for x in r.stdout.split())


def measure(path, now):
    ts = stamps(path)
    if not ts:
        return None
    gaps = [b - a for a, b in zip(ts, ts[1:])]
    return {
        "path": path,
        "versions": len(ts),
        "first": ts[0],
        "last": ts[-1],
        "median": statistics.median(gaps) if gaps else None,
        "max": max(gaps) if gaps else None,
        "min": min(gaps) if gaps else None,
        "age": now - ts[-1],
    }


def fmt(s):
    if s is None:
        return "—"
    if s < 90:
        return f"{s:.0f}s"
    return f"{s/60:.1f}m" if s < 5400 else f"{s/3600:.1f}h"


def main():
    now = int(time.time())
    rows = [r for r in (measure(p, now) for p in PATHS) if r]
    if "--json" in sys.argv:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0
    print("| 文件 | 版本数 | 中位寿命 | 最短 | 最长 | 当前已存活 |")
    print("|---|---|---|---|---|---|")
    for r in rows:
        print(f"| `{r['path']}` | {r['versions']} | {fmt(r['median'])} | {fmt(r['min'])} "
              f"| {fmt(r['max'])} | {fmt(r['age'])} |")
    meds = [r["median"] for r in rows if r["median"]]
    if meds:
        print(f"\n全表中位寿命的中位数：**{fmt(statistics.median(meds))}**（{len(meds)} 个文件）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
