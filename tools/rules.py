#!/usr/bin/env python3
"""rules.py — 同一条规则，在这个仓库里被独立表述了几次？

duplication.py 量段落：结论是字面几乎不重复。
但段落不同，不等于规则不同——五份宪章可能用五种说法规定同一件事。

本工具把单位下沉到「规则」：
  1. 从治理类文档抽出规范性语句（列表项，或含必须/不得/must/may not 的句子）；
  2. 按字符 3-gram 包含度聚类，不做同义词表、不做主题预设；
  3. 报告跨文档的规则簇——即「被两份以上文档独立写了一遍的规则」。

刻意不用主题词表：第一版试过八个手选主题，结果 NIL/CHARTER.md 的 24 条规则
一条都没命中——那套词是我从自己章程里挑的，等于拿自己的字典量别人的制度。

零依赖。

用法:
    python3 tools/rules.py
    python3 tools/rules.py --threshold 0.40
    python3 tools/rules.py --json
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path

GOVERNANCE = re.compile(
    r"(^|/)(CHARTER|GOVERNANCE|METHOD|NOP|PRODUCTS|EFFECTS|BOOTSTRAP|CONSTITUTION)\.md$"
)
SKIP_DIRS = {".git", "__pycache__", ".venv", "node_modules", "build", "dist"}

MODAL = re.compile(
    r"必须|不得|不许|不准|禁止|严禁|一律|只能|应当|须|不允许|不可以|不做|不写|不加|永不|绝不"
    r"|must|shall|may not|never|only|cannot|prohibited|forbidden|required",
    re.I,
)
# ">" 是引用，不是规则列表项——第一版把它算进来，于是"版本 v0.2 · 日期"成了全仓最相似的一对。
BULLET = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
HEADING = re.compile(r"^\s*#")
METADATA = re.compile(r"^[\s\-—·|/]*(版本|version|生效|失效|日期|date|status|状态|提交|commit)[\s:：]", re.I)


def normalize(text: str) -> str:
    return re.sub(r"[`*_>#\[\]()（）|:：，。！？、；；“”\"'·—…\s]", "", text).lower()


def shingles(text: str, k: int = 3) -> set[str]:
    norm = normalize(text)
    return {norm[i:i + k] for i in range(max(0, len(norm) - k + 1))}


def extract_rules(text: str) -> list[str]:
    rules: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or HEADING.match(line) or line.startswith("```") or line.startswith(">"):
            continue
        if METADATA.match(line):
            continue
        is_bullet = bool(BULLET.match(line))
        line = BULLET.sub("", line)
        for sentence in re.split(r"[。；;!?！？]", line):
            sentence = sentence.strip()
            if len(normalize(sentence)) < 10:
                continue
            if is_bullet or MODAL.search(sentence):
                rules.append(sentence)
    return rules


def governance_files(root: Path, scan_all: bool) -> list[Path]:
    out = []
    for path in sorted(root.rglob("*.md")):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if scan_all or GOVERNANCE.search(str(path.relative_to(root))):
            out.append(path)
    return out


def _cluster(items: list[tuple[str, str]], threshold: float) -> list[dict]:
    clusters: list[dict] = []
    for doc, rule in items:
        grams = shingles(rule)
        best, score = None, 0.0
        for cluster in clusters:
            if not grams or not cluster["grams"]:
                continue
            overlap = len(grams & cluster["grams"]) / min(len(grams), len(cluster["grams"]))
            if overlap > score:
                best, score = cluster, overlap
        if best is not None and score >= threshold:
            best["members"].append({"doc": doc, "rule": rule})
        else:
            clusters.append({"grams": grams, "members": [{"doc": doc, "rule": rule}]})
    return clusters


def _cross_count(clusters: list[dict]) -> int:
    return sum(1 for c in clusters if len({m["doc"] for m in c["members"]}) >= 2)


def _null_counts(items: list[tuple[str, str]], threshold: float, rounds: int,
                 seed: int = 0) -> list[int]:
    """打乱文档标签，看随机配对能产生多少跨文档簇。

    规则短、共用词多，光凭 3-gram 总能撞上几次。这个分布回答的是：
    观测到的重复，是否多于「从不相干的规则里随机配对」能得到的数量。
    """
    docs = [d for d, _ in items]
    rules = [r for _, r in items]
    rng = random.Random(seed)
    counts = []
    for _ in range(rounds):
        rng.shuffle(docs)
        counts.append(_cross_count(_cluster(list(zip(docs, rules)), threshold)))
    return counts


def measure(root: Path, threshold: float = 0.45, scan_all: bool = False,
            null_rounds: int = 0, seed: int = 0) -> dict:
    items: list[tuple[str, str]] = []
    for path in governance_files(root, scan_all):
        rel = str(path.relative_to(root))
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        items.extend((rel, rule) for rule in extract_rules(text))

    clusters = _cluster(items, threshold)
    cross = [c for c in clusters if len({m["doc"] for m in c["members"]}) >= 2]
    cross.sort(key=lambda c: (-len(c["members"]), c["members"][0]["rule"]))
    result = {
        "documents": len({doc for doc, _ in items}),
        "rules": len(items),
        "clusters": len(clusters),
        "cross_document_clusters": len(cross),
        "threshold": threshold,
        "clusters_detail": [
            {"size": len(c["members"]), "members": c["members"]} for c in cross[:20]
        ],
    }
    if null_rounds > 0:
        observed = len(cross)
        counts = _null_counts(items, threshold, null_rounds, seed)
        result["null"] = {
            "rounds": null_rounds,
            "seed": seed,
            "mean": round(sum(counts) / len(counts), 2),
            "min": min(counts),
            "max": max(counts),
            "observed": observed,
            "p": round((sum(1 for c in counts if c >= observed) + 1) / (null_rounds + 1), 3),
        }
    return result


def render(data: dict) -> str:
    lines = [
        "Rule Report",
        f"documents: {data['documents']} · rules: {data['rules']} · "
        f"clusters: {data['clusters']} · threshold: {data['threshold']}",
        f"跨文档规则簇: {data['cross_document_clusters']}",
    ]
    if "null" in data:
        null = data["null"]
        lines.append(
            f"置换检验（{null['rounds']} 次）: 观测 {null['observed']} · "
            f"随机均值 {null['mean']}（{null['min']}–{null['max']}）· p={null['p']}"
        )
    lines.append("")
    if not data["clusters_detail"]:
        lines.append("没有任何一条规则在两份以上文档中被重复表述。")
        return "\n".join(lines)
    for i, cluster in enumerate(data["clusters_detail"], 1):
        lines.append(f"{i}. ×{cluster['size']}")
        for member in cluster["members"]:
            lines.append(f"   [{member['doc']}] {member['rule'][:80]}")
        lines.append("")
    return "\n".join(lines).rstrip()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="rules.py", description="跨文档规则重复检测")
    parser.add_argument("--root", default=".", help="仓库根目录")
    parser.add_argument("--threshold", type=float, default=0.45, help="3-gram 包含度阈值，默认 0.45")
    parser.add_argument("--all", action="store_true", help="扫描全部 Markdown，而不只是治理类文档")
    parser.add_argument("--null", dest="null_rounds", type=int, default=0,
                        help="置换检验轮数，0 关闭；建议 200")
    parser.add_argument("--seed", type=int, default=0, help="置换检验随机种子")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print(f"rules.py: 目录不存在: {root}", file=sys.stderr)
        return 2
    if not 0 < args.threshold <= 1:
        print("rules.py: --threshold 需在 (0, 1] 之间", file=sys.stderr)
        return 2

    data = measure(root, args.threshold, args.all, args.null_rounds, args.seed)
    print(json.dumps(data, ensure_ascii=False, indent=2) if args.json else render(data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
