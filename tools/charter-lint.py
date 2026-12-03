#!/usr/bin/env python3
"""charter-lint — 把 CHARTER.md / NOP.md 里的部分条款变成可执行检查。

检查项
  C1 文档头    章程 2.2 条：顶层 *.md（README 除外）前 12 行须同时出现版本号与日期
  C2 日志四段  NOP 第 5 步：log/*.md 须含「意图 / 过程 / 意外 / 接口」
  C3 证据标签  章程 2.6 条：统计 E0–E4；列出含强断言却无任何证据标签的段落
  C4 反指标    EFFECTS 第 3 节：字符数、修饰词次数与密度

退出码
  1 = C1 或 C2 存在违规
  0 = 无硬性违规（C3/C4 仅报告）

用法
  python3 tools/charter-lint.py [repo_root]
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

VERSION_RE = re.compile(r"(版本\s*v?\d+\.\d+|v\d+\.\d+)")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
EVIDENCE_RE = re.compile(r"\bE[0-4]\b")
# v1 含「说明」，在 3 条样本上误报率 3/3（「说明理由」是解释动词，不是证据动词）。
# v2 移除歧义词，只保留难以作解释义使用的断言词。
STRONG_WORDS = ("证明", "表明", "显然", "必然", "一定是", "导致", "毫无疑问")
MODIFIERS = ("可能", "或许", "某种程度上", "值得注意的是", "众所周知")
LOG_SECTIONS = ("意图", "过程", "意外", "接口")


def md_files(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*.md") if ".git" not in p.parts)


def paragraphs(text: str) -> list[str]:
    out: list[str] = []
    block: list[str] = []
    in_code = False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_code = not in_code
            block = []
            continue
        if in_code:
            continue
        if not line.strip():
            if block:
                out.append("\n".join(block))
                block = []
            continue
        stripped = line.lstrip()
        if stripped.startswith(("#", "|", ">", "- ", "* ", "```")) or re.match(r"^\d+\.", stripped):
            if block:
                out.append("\n".join(block))
                block = []
            continue
        block.append(line.strip())
    if block:
        out.append("\n".join(block))
    return out


def check_header(path: Path, root: Path) -> list[str]:
    if path.parent != root or path.name == "README.md":
        return []
    head = "\n".join(path.read_text(encoding="utf-8").splitlines()[:12])
    problems = []
    if not VERSION_RE.search(head):
        problems.append(f"{path.name}: 前 12 行缺少版本号")
    if not DATE_RE.search(head):
        problems.append(f"{path.name}: 前 12 行缺少日期")
    return problems


def check_log(path: Path) -> list[str]:
    if path.parent.name != "log":
        return []
    text = path.read_text(encoding="utf-8")
    missing = [s for s in LOG_SECTIONS if s not in text]
    return [f"{path.name}: 缺少「{s}」段" for s in missing]


def claim_stats(path: Path) -> tuple[int, int, list[str]]:
    text = path.read_text(encoding="utf-8")
    tags = len(EVIDENCE_RE.findall(text))
    untagged = 0
    samples: list[str] = []
    for para in paragraphs(text):
        if EVIDENCE_RE.search(para):
            continue
        if any(w in para for w in STRONG_WORDS):
            untagged += 1
            if len(samples) < 2:
                samples.append(para.replace("\n", " ")[:38] + "…")
    return tags, untagged, samples


def metrics(path: Path) -> tuple[int, int, float]:
    text = path.read_text(encoding="utf-8")
    chars = len(re.sub(r"\s", "", text))
    hits = sum(text.count(m) for m in MODIFIERS)
    density = (hits / chars * 1000) if chars else 0.0
    return chars, hits, density


def main() -> int:
    root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    files = md_files(root)
    if not files:
        print(f"未找到 markdown：{root}")
        return 1

    hard: list[str] = []
    rows = []
    total_tags = 0
    total_untagged = 0

    for path in files:
        hard += check_header(path, root)
        hard += check_log(path)
        tags, untagged, samples = claim_stats(path)
        chars, hits, density = metrics(path)
        total_tags += tags
        total_untagged += untagged
        rows.append((path.relative_to(root).as_posix(), chars, tags, untagged, hits, density, samples))

    print("## charter-lint\n")
    print(f"仓库：`{root.name}` · 文件：{len(files)} · 证据标签：{total_tags} · 未标注强断言段：{total_untagged}\n")
    print("| 文件 | 字数 | 证据标签 | 未标注强断言 | 修饰词 | 密度(/千字) |")
    print("| --- | ---: | ---: | ---: | ---: | ---: |")
    for name, chars, tags, untagged, hits, density, _ in rows:
        print(f"| `{name}` | {chars} | {tags} | {untagged} | {hits} | {density:.2f} |")

    flagged = [(n, s) for n, _, _, u, _, _, s in rows if u > 0]
    if flagged:
        print("\n### 待复核（C3）\n")
        for name, samples in flagged:
            for s in samples:
                print(f"- `{name}`：{s}")

    if hard:
        print("\n### 违规（C1/C2）\n")
        for item in hard:
            print(f"- {item}")
        return 1

    print("\nC1/C2 通过。C3/C4 为报告项，不阻断。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
