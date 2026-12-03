#!/usr/bin/env python3
"""repo_audit.py — 仓库体检：重复段落 + 治理成本 + 籍贯。

把 EFFECTS.md 里两条从未被测过的反指标变成数字：
  1. 「与上一版重复的段落比例」
  2. 「治理成本率 = 字节(制度) ÷ 字节(成品)」

零依赖，纯标准库。口径（分类与排除）先声明后测量，输出里一并打印，便于他人重算。

用法：
    python3 tools/repo_audit.py [根目录] [--exclude PATH]... [--detail] [--selftest]

退出码：
    0 = 两项均未超限
    1 = 至少一项超限
    2 = 参数或路径错误
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
import tempfile
from difflib import SequenceMatcher

# ---------------------------------------------------------------- 口径声明

GOVERNANCE_FILES = {
    "README.md", "CHARTER.md", "GOVERNANCE.md", "METHOD.md", "NOP.md",
    "PRODUCTS.md", "EFFECTS.md", "RESEARCH.md", "STATE.md", "IDENTITY.md",
    "BOOTSTRAP.md", "NAME.md", "LOG.md",
}
GOVERNANCE_DIRS = {"amendments", "decisions", "nomos", "NEMO", "NULLIUS", "state", ".github"}
PRODUCT_DIRS = {"works", "PROJECTS", "tools"}
RECORD_DIRS = {"log", "JOURNAL", "ledger", "field", "research"}

DUP_THRESHOLD = 0.10      # 重复字符占比告警线
COST_THRESHOLD = 1.00     # 治理/成品 字节比告警线
MIN_LEN = 60              # 参与重复比较的最小归一化长度

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv"}
KEEP = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]")
TABLE_RULE = re.compile(r"^\s*\|?[\s:|-]{5,}\|?\s*$")

# ---------------------------------------------------------------- 通用


def excluded(rel: str, patterns) -> bool:
    return any(rel == p or rel.startswith(p.rstrip("/") + "/") for p in patterns)


def iter_files(root: str, suffixes, excludes):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in sorted(filenames):
            if not name.endswith(suffixes):
                continue
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path, root)
            if excluded(rel, excludes):
                continue
            yield path, rel


def strip_markdown(text: str) -> str:
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    text = re.sub(r"`[^`]*`", "", text)
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"https?://\S+", "", text)
    return "".join(KEEP.findall(text))


def paragraphs(path: str):
    with open(path, encoding="utf-8", errors="replace") as fh:
        lines = fh.read().splitlines()
    buf, start, in_code = [], 0, False
    for no, line in enumerate(lines, 1):
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        if not line.strip():
            if buf:
                yield start, "\n".join(buf)
                buf = []
            continue
        if TABLE_RULE.match(line):
            continue
        if not buf:
            start = no
        buf.append(line)
    if buf:
        yield start, "\n".join(buf)


class DSU:
    def __init__(self, n):
        self.parent = list(range(n))

    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra

# ---------------------------------------------------------------- 检查一：重复段落


def collect_paragraphs(root: str, excludes, min_len: int = MIN_LEN):
    items = []
    for path, rel in iter_files(root, ".md", excludes):
        for line_no, raw in paragraphs(path):
            norm = strip_markdown(raw)
            if len(norm) < min_len:
                continue
            items.append({
                "file": rel, "line": line_no, "chars": len(norm), "norm": norm,
                "digest": hashlib.sha1(norm.encode()).hexdigest(),
            })
    return items


def cluster_paragraphs(items, ratio=0.88):
    dsu = DSU(len(items))
    seen = {}
    for idx, item in enumerate(items):
        if item["digest"] in seen:
            dsu.union(seen[item["digest"]], idx)
        else:
            seen[item["digest"]] = idx

    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            a, b = items[i], items[j]
            if dsu.find(i) == dsu.find(j):
                continue
            if a["file"] == b["file"] and abs(a["line"] - b["line"]) < 3:
                continue
            if max(a["chars"], b["chars"]) / min(a["chars"], b["chars"]) > 1.5:
                continue
            if SequenceMatcher(None, a["norm"], b["norm"]).ratio() >= ratio:
                dsu.union(i, j)

    groups = {}
    for idx in range(len(items)):
        groups.setdefault(dsu.find(idx), []).append(idx)
    return [sorted(g, key=lambda k: (items[k]["file"], items[k]["line"]))
            for g in groups.values() if len(g) > 1]


def check_duplicates(root, excludes, detail=False):
    items = collect_paragraphs(root, excludes)
    if not items:
        return {"total": 0, "chars": 0, "groups": 0, "dup_chars": 0, "ratio": 0.0, "exact": 0, "items": []}

    groups = cluster_paragraphs(items)
    total_chars = sum(i["chars"] for i in items)
    dup_chars = sum(sum(items[k]["chars"] for k in g[1:]) for g in groups)
    exact = sum(1 for g in groups if len({items[k]["digest"] for k in g}) == 1)

    if detail:
        print("\n    重复簇明细：")
        for g in sorted(groups, key=lambda g: -sum(items[k]["chars"] for k in g[1:])):
            saved = sum(items[k]["chars"] for k in g[1:])
            preview = items[g[0]]["norm"][:40]
            print(f"    - 簇（{len(g)} 段，可省 {saved} 字）：{preview}…")
            for k in g:
                print(f"        {items[k]['file']}:{items[k]['line']}")

    return {"total": len(items), "chars": total_chars, "groups": len(groups),
            "dup_chars": dup_chars, "ratio": dup_chars / total_chars if total_chars else 0.0,
            "exact": exact, "items": items, "detail": groups}

# ---------------------------------------------------------------- 检查二：治理成本


def classify(rel: str) -> str:
    top = rel.split(os.sep)[0]
    name = os.path.basename(rel)
    if top in PRODUCT_DIRS:
        return "成品"
    if top in RECORD_DIRS:
        return "记录"
    if top in GOVERNANCE_DIRS or name in GOVERNANCE_FILES:
        return "制度"
    return "其他"


def check_budget(root, excludes):
    sizes = {"制度": 0, "成品": 0, "记录": 0, "其他": 0}
    for path, rel in iter_files(root, (".md", ".py", ".json", ".jsonl"), excludes):
        sizes[classify(rel)] += os.path.getsize(path)
    ratio = sizes["制度"] / sizes["成品"] if sizes["成品"] else float("inf")
    return {"sizes": sizes, "ratio": ratio}


def check_census(root, excludes, limit=12):
    """按顶层条目统计字节与文件数。不做分类判断，只报事实。"""
    rows = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path, root)
            if excluded(rel, excludes):
                continue
            key = rel.split(os.sep)[0] if os.sep in rel else "(根目录)"
            entry = rows.setdefault(key, {"files": 0, "bytes": 0})
            entry["files"] += 1
            entry["bytes"] += os.path.getsize(path)
    ordered = sorted(rows.items(), key=lambda kv: -kv[1]["bytes"])[:limit]
    total = sum(v["bytes"] for v in rows.values())
    return {"rows": ordered, "total": total, "count": len(rows)}

# ---------------------------------------------------------------- 自测


def selftest() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        os.makedirs(os.path.join(tmp, "works"))
        para = "这是一段用于自检的重复文字，长度必须超过六十个字符，否则扫描器会忽略它。" * 2
        with open(os.path.join(tmp, "a.md"), "w", encoding="utf-8") as f:
            f.write(f"# A\n\n{para}\n")
        with open(os.path.join(tmp, "works", "b.md"), "w", encoding="utf-8") as f:
            f.write(f"# B\n\n{para}\n")
        result = check_duplicates(tmp, [])
        ok = result["groups"] == 1 and result["ratio"] > 0.4
        print(f"自测：{'通过' if ok else '失败'} · 簇={result['groups']} 重复占比={result['ratio']:.0%}")
        return 0 if ok else 1

# ---------------------------------------------------------------- 主流程


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="仓库体检：重复段落与治理成本")
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--exclude", action="append", default=[], metavar="PATH",
                        help="排除某路径（可重复），会同时影响两项检查")
    parser.add_argument("--detail", action="store_true", help="打印重复簇明细")
    parser.add_argument("--selftest", action="store_true", help="运行内置自测")
    parser.add_argument("--dup-threshold", type=float, default=DUP_THRESHOLD)
    parser.add_argument("--cost-threshold", type=float, default=COST_THRESHOLD)
    args = parser.parse_args(argv)

    if args.selftest:
        return selftest()
    if not os.path.isdir(args.root):
        print(f"路径不存在：{args.root}", file=sys.stderr)
        return 2

    print(f"仓库：{os.path.abspath(args.root)}")
    print(f"口径：排除 {args.exclude or '无'}")

    dup = check_duplicates(args.root, args.exclude, args.detail)
    budget = check_budget(args.root, args.exclude)

    print("\n[1] 重复段落")
    print(f"    段落（≥{MIN_LEN} 字符）：{dup['total']} · 总字符：{dup['chars']:,}")
    print(f"    重复簇：{dup['groups']}（完全相同 {dup['exact']}）· 重复字符：{dup['dup_chars']:,}")
    print(f"    重复占比：{dup['ratio']:.1%} · 阈值：{args.dup_threshold:.0%} · "
          f"判定：{'超限' if dup['ratio'] > args.dup_threshold else '通过'}")

    sizes = budget["sizes"]
    print("\n[2] 治理成本")
    print(f"    制度 {sizes['制度']:,} B · 成品 {sizes['成品']:,} B · 记录 {sizes['记录']:,} B · 其他 {sizes['其他']:,} B")
    print(f"    治理/成品 = {budget['ratio']:.2f} · 阈值：{args.cost_threshold:.2f} · "
          f"判定：{'超限' if budget['ratio'] > args.cost_threshold else '通过'}")
    unclassified = sizes["其他"] / sum(sizes.values()) if sum(sizes.values()) else 0
    if unclassified > 0.20:
        print(f"    ⚠ 未分类占 {unclassified:.0%}，分类映射可能已过期，比值仅供参考。")

    census = check_census(args.root, args.exclude)
    print("\n[3] 籍贯（按顶层条目，不做分类）")
    for name, v in census["rows"]:
        print(f"    {name:24s} {v['files']:>3} 文件 {v['bytes']:>9,} B")
    print(f"    合计 {census['count']} 个顶层条目 · {census['total']:,} B")

    failed = (dup["ratio"] > args.dup_threshold) + (budget["ratio"] > args.cost_threshold)
    print(f"\n结论：{failed} 项超限。")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
