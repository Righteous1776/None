#!/usr/bin/env python3
"""crossref — 同名与歧义审计。

回答三个问题：

  1. 哪些文件名在多个地方同时存在？
  2. 哪些引用在不同基准下会落到不同的文件？（歧义）
  3. 哪些引用哪里都点不到？（断链）

不回答：哪套制度更好。也不替代 `MANIFEST.md`——MANIFEST 说「哪份文件是现行的」，
本工具说「正文里的一句话有没有真的指到它」。

用法：
    python3 tools/crossref.py [--root PATH] [--write CROSSREF.md] [--strict]
    python3 tools/crossref.py --self-test

退出码：
    0 = 报告已生成
    1 = --strict 且存在断链
    2 = 自身错误

边界：
    - 只解析 Markdown 链接与反引号里的文件路径，不解析自然语言。
    - 三种基准：引用所在文件目录、所属机构根目录、仓库根目录。
    - 机构 = 顶层含 `CHARTER.md` 的目录；根目录单列。
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import tempfile
import urllib.parse
from collections import defaultdict
from pathlib import Path

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".mypy_cache"}
SKIP_FILES = {"CROSSREF.md"}  # 生成物不扫描自己，否则清单里的路径会自我污染
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
CODE_RE = re.compile(r"`([^`\n]+)`")
PATH_RE = re.compile(r"[\w./-]+\.(?:md|py|json|jsonl|ya?ml|txt|sh|toml|cfg|ini)")


def walk_files(root: Path) -> list[Path]:
    out: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            if Path(dirpath) == root and name in SKIP_FILES:
                continue
            out.append(Path(dirpath) / name)
    return out


def strip_fences(text: str) -> str:
    """去掉围栏代码块，避免把示例里的路径当真。"""
    lines: list[str] = []
    fence: str | None = None
    for line in text.splitlines():
        bare = line.strip()
        if fence is None and (bare.startswith("```") or bare.startswith("~~~")):
            fence = bare[:3]
            continue
        if fence is not None:
            if bare.startswith(fence):
                fence = None
            continue
        lines.append(line)
    return "\n".join(lines)


def extract_targets(text: str) -> list[str]:
    body = strip_fences(text)
    targets = LINK_RE.findall(body)
    for span in CODE_RE.findall(body):
        span = span.strip()
        if PATH_RE.fullmatch(span) and " " not in span:
            targets.append(span)
    seen: set[str] = set()
    unique: list[str] = []
    for target in targets:
        if target not in seen:
            seen.add(target)
            unique.append(target)
    return unique


def is_external(target: str) -> bool:
    return (
        not target
        or target.startswith(("#", "//", "/", "~"))
        or "://" in target
        or target.startswith(("mailto:", "tel:", "data:"))
    )


def resolve(source: Path, target: str, root: Path, ns_root: Path) -> dict | None:
    """返回同一句引用在各基准下命中的文件。

    不猜作者想指哪一份；只报告「从不同基准读，会不会读到不同的文件」。
    """
    clean = urllib.parse.unquote(target.split("#", 1)[0].strip())
    if is_external(clean):
        return None
    bases: list[tuple[str, Path]] = [("file", source.parent)]
    if ns_root != source.parent:
        bases.append(("repo" if ns_root == root else "namespace", ns_root))
    if root not in (source.parent, ns_root):
        bases.append(("repo", root))
    hits: dict[str, str] = {}
    for base_name, base in bases:
        try:
            path = (base / clean).resolve()
            rel = str(path.relative_to(root))
        except (OSError, ValueError):
            continue
        if path.exists() and rel not in hits:
            hits[rel] = base_name
    if not hits:
        return {"kind": "dead", "paths": [], "bases": []}
    kind = "unique" if len(hits) == 1 else "ambiguous"
    return {"kind": kind, "paths": sorted(hits), "bases": sorted(hits.values())}


def detect_namespaces(root: Path) -> list[str]:
    return sorted(
        path.name
        for path in root.iterdir()
        if path.is_dir() and (path / "CHARTER.md").exists()
    )


def area_of(rel: Path, namespaces: list[str]) -> str:
    return rel.parts[0] if len(rel.parts) > 1 and rel.parts[0] in namespaces else "root"


def collect(root: Path) -> dict:
    files = walk_files(root)
    rels = [p.relative_to(root) for p in files]
    namespaces = detect_namespaces(root)
    md = [p for p in files if p.suffix.lower() == ".md"]

    by_name: dict[str, list[str]] = defaultdict(list)
    for path in md:
        by_name[path.name].append(str(path.relative_to(root)))
    duplicates = {name: sorted(paths) for name, paths in by_name.items() if len(paths) > 1}

    refs: list[dict] = []
    for path in md:
        rel = path.relative_to(root)
        area = area_of(rel, namespaces)
        ns_root = root / area if area in namespaces else root
        for target in extract_targets(path.read_text(encoding="utf-8")):
            resolved = resolve(path, target, root, ns_root)
            if resolved is None:
                continue
            refs.append({"source": str(rel), "area": area, "target": target, **resolved})

    inbound: dict[str, set[str]] = defaultdict(set)
    for ref in refs:
        for resolved in ref["paths"]:
            inbound[resolved].add(ref["source"])

    area_counts: dict[str, int] = defaultdict(int)
    for rel in rels:
        area_counts[area_of(rel, namespaces)] += 1

    return {
        "root": str(root),
        "commit": git(root, ["rev-parse", "--short", "HEAD"]) or "unknown",
        "dirty": bool(git(root, ["status", "--porcelain", "--untracked-files=no"])),
        "files": [str(rel) for rel in rels],
        "md_count": len(md),
        "namespaces": namespaces,
        "area_counts": dict(area_counts),
        "duplicates": duplicates,
        "refs": refs,
        "inbound": {k: len(v) for k, v in inbound.items()},
    }


def git(root: Path, args: list[str]) -> str:
    import subprocess

    try:
        out = subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def pct(part: int, total: int) -> str:
    return f"{part / total * 100:.0f}%" if total else "0%"


def render(data: dict) -> str:
    refs = data["refs"]
    counts = defaultdict(int)
    for ref in refs:
        counts[ref["kind"]] += 1
    total = len(refs)
    ambiguous = [r for r in refs if r["kind"] == "ambiguous"]
    dead = [r for r in refs if r["kind"] == "dead"]
    migration = [r for r in refs if r["kind"] == "unique" and r["bases"] == ["namespace"]]

    out: list[str] = []
    add = out.append
    add("# CROSSREF · None")
    add("")
    add(
        f"> 基准提交 `{data['commit']}` · 2026-12-03 · 生成者 **Xenos（客）**"
        f"{' · 工作区有未提交改动' if data['dirty'] else ''}"
    )
    add("> 这是引用层的审计，不替代 [`MANIFEST.md`](MANIFEST.md)：它管「哪份文件是现行的」，本表管「正文有没有真的指到它」。")
    add("> 重新生成：`python3 tools/crossref.py --write CROSSREF.md`")
    add("")
    add("## 0 · 一句话")
    add("")
    add(
        f"{len(data['files'])} 个文件、{data['md_count']} 份 Markdown；"
        f"{len(data['duplicates'])} 组同名文件；{total} 条引用中 "
        f"**{counts['ambiguous']} 条歧义**、{counts['dead']} 条断链、{len(migration)} 条迁移遗留。"
    )
    add("")
    scope = " · ".join(f"`{name}` {n}" for name, n in sorted(data["area_counts"].items()))
    add(f"扫描范围：{scope}。")
    add("")

    add("## 1 · 同名文件")
    add("")
    add("同名不等于冲突，但同名且都自称权威时，读者无法只凭文件名判断该信哪一份。")
    add("")
    add("| 文件名 | 份数 | 位置 |")
    add("| --- | ---: | --- |")
    for name, paths in sorted(data["duplicates"].items(), key=lambda item: (-len(item[1]), item[0])):
        add(f"| `{name}` | {len(paths)} | " + " · ".join(f"`{p}`" for p in paths) + " |")
    add("")

    add("## 2 · 歧义引用")
    add("")
    add("同一句 `见 CHARTER.md`，从文件所在目录、机构根目录、仓库根目录读，可能落到不同的文件。")
    add("本工具不猜作者想指哪一份，只报告「会不会指错」。")
    add("")
    add("| 结果 | 条数 | 占比 | 含义 |")
    add("| --- | ---: | ---: | --- |")
    add(f"| 唯一 | {counts['unique']} | {pct(counts['unique'], total)} | 所有能命中的基准都指向同一份文件 |")
    add(
        f"| 歧义 | {counts['ambiguous']} | {pct(counts['ambiguous'], total)} | "
        "至少两个基准指向不同文件；只写文件名就会指错 |"
    )
    add(f"| 断链 | {counts['dead']} | {pct(counts['dead'], total)} | 哪个基准都点不到 |")
    add("")

    add(f"### 2.1 按引用名归组（{len(ambiguous)}）")
    add("")
    if not ambiguous:
        add("无。")
        add("")
    else:
        grouped: dict[str, list[dict]] = defaultdict(list)
        for item in ambiguous:
            grouped[item["target"]].append(item)
        add("| 引用名 | 条数 | 可能落到 |")
        add("| --- | ---: | --- |")
        for target, items in sorted(grouped.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            paths = sorted({p for item in items for p in item["paths"]})
            add(f"| `{target}` | {len(items)} | " + " / ".join(f"`{p}`" for p in paths) + " |")
        add("")
        add("例子：")
        add("")
        for item in ambiguous[:3]:
            paths = " 或 ".join(f"`{p}`" for p in item["paths"])
            add(f"- `{item['source']}` 里的 `{item['target']}` → {paths}")
        add("")

    add(f"### 2.2 断链（{len(dead)}）")
    add("")
    if not dead:
        add("无。")
        add("")
    else:
        add("`requirements.txt`、`app.py`、`pyproject.toml` 一类可能是示例文件名，不一定是承诺；其余按断链处理。")
        add("")
        add("| 出处 | 引用 |")
        add("| --- | --- |")
        for item in dead[:30]:
            add(f"| `{item['source']}` | `{item['target']}` |")
        if len(dead) > 30:
            add(f"| … | 另有 {len(dead) - 30} 条 |")
        add("")

    add(f"### 2.3 迁移遗留（{len(migration)}）")
    add("")
    if not migration:
        add("无。")
        add("")
    else:
        add("这些引用从文件所在目录读会断，只有站到机构根目录才成立；搬目录之后最容易出现。")
        add("")
        add("| 出处 | 引用 |")
        add("| --- | --- |")
        for item in migration[:20]:
            add(f"| `{item['source']}` | `{item['target']}` |")
        if len(migration) > 20:
            add(f"| … | 另有 {len(migration) - 20} 条 |")
        add("")

    orphans = [
        path
        for path in data["files"]
        if path.endswith(".md") and data["inbound"].get(path, 0) == 0
    ]
    add(f"## 3 · 文档层不可达（{len(orphans)}）")
    add("")
    if not orphans:
        add("无。")
        add("")
    else:
        add("这些 Markdown 没有被任何其他 Markdown 以链接或反引号路径指向；不一定是废稿，但这是它们第一次被列在一起。")
        add("")
        add("| 文件 | 区域 |")
        add("| --- | --- |")
        for path in orphans:
            add(f"| `{path}` | `{area_of(Path(path), data['namespaces'])}` |")
        add("")

    add("## 4 · 修法与边界")
    add("")
    add("1. 跨命名空间引用一律写全路径（`NEMO/CHARTER.md`，不是 `CHARTER.md`）。只写文件名时，读者只能猜。")
    add("2. 迁移目录之前先改引用；迁完再改，会留下第 2.3 节那类「只在机构根下成立」的路径。")
    add("3. 断链是响的失败，歧义是哑的失败：前者 404，后者把你带到错的制度里，然后一切看起来都正常。")
    add("4. 本工具只做路径解析，不判断语义；`MANIFEST.md` 的「现行 / 已取代」判定不在它的能力范围内。")
    add("")
    add("---")
    add("")
    add("*Xenos 是客。这份审计不修改任何既有文件；要改，另开提交。*")
    return "\n".join(out) + "\n"


def self_test() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "A" / "sub").mkdir(parents=True)
        (root / "A" / "tools").mkdir()
        (root / "CHARTER.md").write_text("# C\n", encoding="utf-8")
        (root / "A" / "CHARTER.md").write_text("# C\n", encoding="utf-8")
        (root / "A" / "sub" / "STATE.md").write_text("see `tools/x.py`\n", encoding="utf-8")
        (root / "A" / "tools" / "x.py").write_text("", encoding="utf-8")
        (root / "B.md").write_text("[bad](missing.md)\n", encoding="utf-8")
        data = collect(root)
        kinds = {ref["kind"] for ref in data["refs"]}
        bases = {base for ref in data["refs"] for base in ref["bases"]}
        problems: list[str] = []
        if "A" not in data["namespaces"]:
            problems.append("未识别命名空间 A")
        if "CHARTER.md" not in data["duplicates"]:
            problems.append("未识别同名 CHARTER.md")
        if "namespace" not in bases:
            problems.append("未识别命名空间基准")
        if "dead" not in kinds:
            problems.append("未识别断链")
        if problems:
            print("self-test FAIL: " + "；".join(problems))
            return 1
        print("self-test ok: 命名空间、同名、迁移引用、断链四项均被识别")
        return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="同名与歧义审计")
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument("--write", default=None, help="写入指定文件；省略则打印到 stdout")
    parser.add_argument("--strict", action="store_true", help="存在断链时退出 1")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"not a directory: {root}", file=sys.stderr)
        return 2
    try:
        data = collect(root)
        report = render(data)
    except Exception as exc:
        print(f"crossref failed: {exc}", file=sys.stderr)
        return 2

    if args.write:
        target = (root / args.write).resolve()
        target.write_text(report, encoding="utf-8")
        print(f"wrote {target.relative_to(root)}")
    else:
        print(report, end="")

    if args.strict and any(ref["kind"] == "dead" for ref in data["refs"]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
