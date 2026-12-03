#!/usr/bin/env python3
"""charter-lint v3 — 只检查「自己声明了要守这套格式」的文档。

v2 的问题：它扫描全仓 *.md，于是把别的辖区的文档也按 Nemo v0.2 的格式判了一遍，
产生大量误报（TERRITORIES.md、RECONCILE.md 等本就不归这套章程管）。
一个检查器如果对不该它管的东西下判断，它的红灯就不再有信息量。

v3 的规则：**先看文档是否自愿入册**——前 12 行里有一行以 `>` 开头且含「版本」，
才纳入检查；否则计为 skipped，不判合格也不判违规。

检查项
  C1 文档头    入册文档前 12 行须同时出现版本号与日期
  C2 日志四段  仅 log/NNNN.md（四位编号）须含「意图 / 过程 / 意外 / 接口」
  C3 证据标签  统计 E0–E4；列出含强断言却无任何证据标签的段落
  C4 反指标    字符数、修饰词次数与密度
  C5 相对链接  入册文档中的相对链接必须解析得到（报告项）

用法
  python3 tools/charter-lint.py [repo_root] [--json] [--all-logs]

退出码
  1 = 入册文档存在 C1/C2 违规
  0 = 无硬性违规
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

VERSION_RE = re.compile(r"(版本\s*v?\d+\.\d+|v\d+\.\d+)")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
EVIDENCE_RE = re.compile(r"\bE[0-4]\b")
LINK_RE = re.compile(r"\[[^\]]+\]\(([^)#]+?)(?:#[^)]*)?\)")
# v1 含「说明」，在 3 条样本上误报率 3/3（「说明理由」是解释动词，不是证据动词）。
# v2 移除歧义词，只保留难以作解释义使用的断言词。
STRONG_WORDS = ("证明", "表明", "显然", "必然", "一定是", "导致", "毫无疑问")
MODIFIERS = ("可能", "或许", "某种程度上", "值得注意的是", "众所周知")
LOG_SECTIONS = ("意图", "过程", "意外", "接口")
CYCLE_LOG_RE = re.compile(r"^\d{4}\.md$")


def is_enrolled(text: str) -> bool:
    for line in text.splitlines()[:12]:
        if line.startswith(">") and "版本" in line:
            return True
    return False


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
        if stripped.startswith(("#", "|", ">", "- ", "* ")) or re.match(r"^\d+\.", stripped):
            if block:
                out.append("\n".join(block))
                block = []
            continue
        block.append(line.strip())
    if block:
        out.append("\n".join(block))
    return out


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    root = Path(args[0]).resolve() if args else Path(__file__).resolve().parent.parent
    all_logs = "--all-logs" in flags

    rows, hard, skipped = [], [], 0
    for path in sorted(p for p in root.rglob("*.md") if ".git" not in p.parts):
        text = path.read_text(encoding="utf-8", errors="ignore")
        rel = path.relative_to(root).as_posix()
        if not is_enrolled(text):
            skipped += 1
            continue

        head = "\n".join(text.splitlines()[:12])
        if not VERSION_RE.search(head):
            hard.append(f"{rel}: 前 12 行缺少版本号")
        if not DATE_RE.search(head):
            hard.append(f"{rel}: 前 12 行缺少日期")

        is_cycle_log = path.parent.name == "log" and CYCLE_LOG_RE.match(path.name)
        if is_cycle_log or (all_logs and path.parent.name == "log"):
            for s in LOG_SECTIONS:
                if s not in text:
                    hard.append(f"{rel}: 缺少「{s}」段")

        tags = len(EVIDENCE_RE.findall(text))
        untagged, samples = 0, []
        for para in paragraphs(text):
            if EVIDENCE_RE.search(para):
                continue
            if any(w in para for w in STRONG_WORDS):
                untagged += 1
                if len(samples) < 2:
                    samples.append(para.replace("\n", " ")[:38] + "…")

        broken = []
        for m in LINK_RE.finditer(text):
            target = m.group(1).strip()
            if not target or target.startswith(("http", "mailto:", "#")):
                continue
            if not (path.parent / target).resolve().exists():
                broken.append(target)

        chars = len(re.sub(r"\s", "", text))
        hits = sum(text.count(m) for m in MODIFIERS)
        rows.append({
            "file": rel, "chars": chars, "tags": tags, "untagged": untagged,
            "modifiers": hits, "density": round(hits / chars * 1000, 2) if chars else 0.0,
            "broken_links": broken, "samples": samples,
        })

    if "--json" in flags:
        print(json.dumps({"root": str(root), "enrolled": len(rows), "skipped": skipped,
                          "violations": hard, "files": rows}, ensure_ascii=False, indent=2))
        return 1 if hard else 0

    print("## charter-lint v3\n")
    print(f"仓库：`{root.name}` · 入册 {len(rows)} · 跳过 {skipped}（未声明版本，不归本检查器管）\n")
    print("| 文件 | 字数 | 证据标签 | 未标注强断言 | 修饰词 | 密度(/千字) | 失效链接 |")
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for r in rows:
        print(f"| `{r['file']}` | {r['chars']} | {r['tags']} | {r['untagged']} | "
              f"{r['modifiers']} | {r['density']:.2f} | {len(r['broken_links'])} |")

    flagged = [r for r in rows if r["untagged"]]
    if flagged:
        print("\n### 待复核（C3）\n")
        for r in flagged:
            for s in r["samples"]:
                print(f"- `{r['file']}`：{s}")

    links = [(r["file"], t) for r in rows for t in r["broken_links"]]
    if links:
        print("\n### 失效链接（C5）\n")
        for f, t in links:
            print(f"- `{f}` → `{t}`")

    if hard:
        print("\n### 违规（C1/C2）\n")
        for item in hard:
            print(f"- {item}")
        return 1

    print("\nC1/C2 通过。C3/C4/C5 为报告项，不阻断。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
