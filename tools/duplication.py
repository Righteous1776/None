#!/usr/bin/env python3
"""duplication.py — 这个仓库有多重复。

EFFECTS.md 把「与上一版重复的段落比例」列为反指标，但从没有人算过它。
本工具只做两件事：

1. 段落级：长度 ≥ 40 字的段落，有多少同时出现在两个以上文件里。
2. 文档级：任意两份 Markdown 的字符 shingle 包含度，取最高的一批。

零依赖。代码块会被剔除——重复的代码通常是复用，重复的散文不是。

用法:
    python3 tools/duplication.py
    python3 tools/duplication.py --json
    python3 tools/duplication.py --max 0.30          # 超过阈值退出码 1
    python3 tools/duplication.py --exclude NULLIUS/  # 敏感性检验
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

SKIP_DIRS = {".git", "__pycache__", ".venv", "node_modules", "build", "dist"}
MIN_PARAGRAPH = 40
SHINGLE = 12
MIN_DOC_CHARS = 400
TOP_PAIRS = 12

STRIP = re.compile(r"[`*_>#\-\[\]()（）|:：，。！？、；；“”\"'·—…\s]")


def markdown_files(root: Path, exclude: tuple[str, ...] = ()) -> list[Path]:
    out = []
    for path in sorted(root.rglob("*.md")):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        rel = str(path.relative_to(root))
        if any(rel.startswith(prefix) for prefix in exclude):
            continue
        out.append(path)
    return out


def strip_code(text: str) -> str:
    """去掉围栏代码块与行内代码。"""
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    text = re.sub(r"`[^`\n]*`", "", text)
    return text


def normalize(text: str) -> str:
    return STRIP.sub("", text).lower()


def paragraphs(text: str) -> list[str]:
    text = strip_code(text)
    out = []
    for block in re.split(r"\n\s*\n", text):
        block = block.strip()
        if len(normalize(block)) >= MIN_PARAGRAPH:
            out.append(block)
    return out


def shingles(text: str, k: int = SHINGLE) -> set[str]:
    s = normalize(strip_code(text))
    if len(s) < k:
        return set()
    return {s[i:i + k] for i in range(len(s) - k + 1)}


def containment(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def measure(root: Path, exclude: tuple[str, ...] = ()) -> dict:
    files = markdown_files(root, exclude)
    seen: dict[str, set[str]] = defaultdict(set)   # 段落键 → 出现的文件
    display: dict[str, str] = {}
    total = 0

    docs: dict[str, set[str]] = {}
    for path in files:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rel = str(path.relative_to(root))
        for para in paragraphs(text):
            key = normalize(para)
            total += 1
            seen[key].add(rel)
            display.setdefault(key, para)
        if len(normalize(strip_code(text))) >= MIN_DOC_CHARS:
            docs[rel] = shingles(text)

    duplicated = {k: v for k, v in seen.items() if len(v) > 1}
    duplicated_instances = sum(len(v) for v in duplicated.values())
    ratio = duplicated_instances / total if total else 0.0

    pairs = []
    names = sorted(docs)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            score = containment(docs[a], docs[b])
            if score >= 0.20:
                pairs.append((score, a, b))
    pairs.sort(reverse=True)

    top_paragraphs = sorted(
        duplicated.items(), key=lambda kv: (-len(kv[1]), -len(kv[0]))
    )[:5]

    return {
        "documents": len(files),
        "compared": len(docs),
        "paragraphs": total,
        "duplicated_keys": len(duplicated),
        "duplicated_instances": duplicated_instances,
        "ratio": round(ratio, 4),
        "pairs": [
            {"score": round(s, 3), "a": a, "b": b} for s, a, b in pairs[:TOP_PAIRS]
        ],
        "top_paragraphs": [
            {
                "files": sorted(kv[1]),
                "chars": len(kv[0]),
                "excerpt": display[kv[0]][:60].replace("\n", " "),
            }
            for kv in top_paragraphs
        ],
    }


def render(data: dict) -> str:
    lines = [
        "Duplication Report",
        f"scanned {data['documents']} markdown files · "
        f"{data['paragraphs']} paragraphs (≥{MIN_PARAGRAPH} chars)",
        "",
        f"重复段落实例：{data['duplicated_instances']} 处，"
        f"占全部段落的 {data['ratio'] * 100:.1f}%",
        f"（去重后 {data['duplicated_keys']} 段母本）",
        "",
        "最相似的文档对（shingle 包含度）：",
    ]
    if not data["pairs"]:
        lines.append("  无。没有一对文档超过 0.20。")
    for p in data["pairs"]:
        lines.append(f"  {p['score']:.2f}  {p['a']} ↔ {p['b']}")

    lines += ["", "重复最多的段落："]
    if not data["top_paragraphs"]:
        lines.append("  无。")
    for item in data["top_paragraphs"]:
        lines.append(
            f"  ×{len(item['files'])}  {item['excerpt']}…"
        )
        lines.append(f"       {', '.join(item['files'])}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="duplication.py", description="测量仓库的重复率")
    parser.add_argument("--root", default=".", help="仓库根目录")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--max", type=float, default=None,
                        help="重复率上限；超过则退出码 1")
    parser.add_argument("--exclude", action="append", default=[], metavar="PREFIX",
                        help="排除以此开头的路径，可重复；用于敏感性检验")
    args = parser.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print(f"duplication.py: 目录不存在: {root}", file=sys.stderr)
        return 2

    data = measure(root, tuple(args.exclude))
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        print(render(data))

    if args.max is not None and data["ratio"] > args.max:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
