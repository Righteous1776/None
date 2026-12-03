#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""blast.py — 删除的爆炸半径

这个仓库里几乎每个人都留了一句「删除方式」：一条 rm 命令，说删掉就干净了。
但没有人量过：删掉之后，外面还有多少文件在指它。

    python3 tools/blast.py PATH [PATH ...]     # 删掉这些路径，外面会怎样
    python3 tools/blast.py --promises          # 找出所有自声明的删除命令，逐条实测
    python3 tools/blast.py PATH --json
    python3 tools/blast.py PATH --quiet

四种入边，按断裂程度排：

    link    Markdown 相对链接 —— 删了就断链
    path    行内代码里的路径 —— 文档指向空处
    import  Python 导入 —— 删了就是 ImportError
    text    纯文字提及 —— 不断链，但地图指向一个不存在的地方

「可撤销」在这个仓库里被承诺了至少五次。这个工具只回答一个问题：
那句承诺，在文件系统上成立吗。

零依赖，只读。退出码：0 所有目标都可干净删除 · 1 至少一处会断裂 · 2 用法错误
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP = {".git", "__pycache__", ".venv", "node_modules", ".mypy_cache", ".pytest_cache"}
SUFFIXES = {".md", ".py", ".yml", ".yaml", ".json", ".toml", ".txt", ".html", ".cfg", ".ini", ".sh"}
MD_LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
CODE = re.compile(r"`([^`\n]+)`")
PY_IMPORT = re.compile(r"^\s*(?:from|import)\s+([A-Za-z_][\w.]*)")
RM = re.compile(r"\brm\s+-[rf]{1,2}\s+(.+)$")
PRIORITY = {"text": 1, "path": 2, "link": 3, "import": 3}
HARD = {"link", "path", "import"}


def _skipped(path: Path) -> bool:
    return any(part in SKIP for part in path.parts)


def corpus(root: Path):
    for path in sorted(root.rglob("*")):
        if not path.is_file() or _skipped(path.relative_to(root)):
            continue
        if path.suffix.lower() not in SUFFIXES:
            continue
        try:
            if path.stat().st_size > 2_000_000:
                continue
        except OSError:
            continue
        yield path


def _resolve(base: Path, raw: str):
    raw = raw.strip().strip("<>").strip()
    if not raw or raw.startswith(("http://", "https://", "mailto:", "#", "www.")):
        return None
    raw = raw.split("#", 1)[0].split("?", 1)[0]
    if not raw:
        return None
    candidate = Path(raw)
    try:
        return (candidate if candidate.is_absolute() else base / candidate).resolve()
    except OSError:
        return None


def _inside(path: Path, files, dirs) -> bool:
    if path in files:
        return True
    return any(d == path or d in path.parents for d in dirs)


def expand(root: Path, specs):
    files, dirs, missing = set(), set(), []
    for spec in specs:
        raw = spec.strip().rstrip("/")
        if not raw:
            continue
        path = (root / raw).resolve()
        if path != root and root not in path.parents:
            missing.append(spec)
            continue
        if path.is_dir():
            dirs.add(path)
            for child in path.rglob("*"):
                if child.is_file() and not _skipped(child.relative_to(root)):
                    files.add(child.resolve())
        elif path.is_file():
            files.add(path)
        else:
            missing.append(spec)
    return files, dirs, missing


def scan(root: Path, files, dirs, labels, exclude=None):
    """Return {(label, source_rel, line): (kind, snippet)} — strongest kind per line."""
    hits: dict[tuple[str, str, int], tuple[str, str]] = {}

    def record(label, rel, lineno, kind, snippet):
        key = (label, rel, lineno)
        old = hits.get(key)
        if old is None or PRIORITY[kind] > PRIORITY[old[0]]:
            hits[key] = (kind, snippet)

    stems = {p.stem: p for p in files if p.suffix == ".py"}
    for path in corpus(root):
        if exclude is not None and path.resolve() == exclude:
            continue
        if _inside(path.resolve(), files, dirs):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rel = path.relative_to(root).as_posix()
        for lineno, line in enumerate(text.splitlines(), 1):
            snippet = line.strip()[:120]
            for match in MD_LINK.finditer(line):
                resolved = _resolve(path.parent, match.group(1))
                if resolved and _inside(resolved, files, dirs):
                    for label, target in labels.items():
                        if resolved == target or (target.is_dir() and target in resolved.parents):
                            record(label, rel, lineno, "link", snippet)
            for match in CODE.finditer(line):
                token = match.group(1).strip()
                if not token or " " in token or len(token) > 300:
                    continue
                resolved = _resolve(root, token) or _resolve(path.parent, token)
                if resolved and _inside(resolved, files, dirs):
                    for label, target in labels.items():
                        if resolved == target or (target.is_dir() and target in resolved.parents):
                            record(label, rel, lineno, "path", snippet)
            if path.suffix == ".py":
                match = PY_IMPORT.match(line)
                if match:
                    imported = stems.get(match.group(1).split(".")[-1])
                    if imported is not None:
                        for label, target in labels.items():
                            if imported == target or (target.is_dir() and target in imported.parents):
                                record(label, rel, lineno, "import", snippet)
            for label in labels:
                if label in line:
                    record(label, rel, lineno, "text", snippet)
    return hits


def measure(root: Path, specs, exclude=None):
    files, dirs, missing = expand(root, specs)
    labels = {}
    for path in sorted(files):
        if any(d in path.parents for d in dirs):
            continue
        labels[path.relative_to(root).as_posix()] = path
    for path in sorted(dirs):
        labels[path.relative_to(root).as_posix()] = path
    hits = scan(root, files, dirs, labels, exclude=exclude)
    per_label = {label: [] for label in labels}
    for (label, rel, lineno), (kind, snippet) in sorted(hits.items()):
        per_label[label].append({"kind": kind, "file": rel, "line": lineno, "snippet": snippet})
    targets = []
    for label, path in labels.items():
        refs = per_label[label]
        hard = [r for r in refs if r["kind"] in HARD]
        soft = [r for r in refs if r["kind"] == "text"]
        if not refs:
            verdict = "可干净删除"
        elif not hard:
            verdict = "无断链，%d 处文字提及" % len(soft)
        else:
            verdict = "留 %d 处悬空引用" % len(hard)
        targets.append({
            "target": label,
            "dir": path.is_dir(),
            "files": sum(1 for f in files if f == path or (path.is_dir() and path in f.parents)),
            "hard": len(hard),
            "soft": len(soft),
            "verdict": verdict,
            "refs": refs,
        })
    return {"targets": targets, "missing": missing}


def _print_target(block, verbose=True):
    head = "目标 %s（%s，%d 个文件）" % (
        block["target"], "目录" if block["dir"] else "文件", block["files"])
    print(head)
    hard = [r for r in block["refs"] if r["kind"] in HARD]
    soft = [r for r in block["refs"] if r["kind"] == "text"]
    if verbose:
        if hard:
            print("  硬引用 %d" % len(hard))
            for ref in hard:
                print("    %s:%d  %-6s %s" % (ref["file"], ref["line"], ref["kind"], ref["snippet"]))
        if soft:
            print("  文字提及 %d" % len(soft))
            for ref in soft[:8]:
                print("    %s:%d  text   %s" % (ref["file"], ref["line"], ref["snippet"]))
            if len(soft) > 8:
                print("    …… 另 %d 处" % (len(soft) - 8))
    print("  判定：%s" % block["verdict"])
    print()


def promises(root: Path):
    found = []
    seen = set()
    for path in corpus(root):
        if path.suffix.lower() != ".md":
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rel = path.relative_to(root).as_posix()
        for lineno, line in enumerate(text.splitlines(), 1):
            match = RM.search(line)
            if not match:
                continue
            # 只认「单独成行」或「独占表格单元」的命令；正文里引用别人的 rm 不算。
            prefix = line[:match.start()].rstrip()
            if prefix.endswith("`"):
                prefix = prefix[:-1].rstrip()
            if prefix and not prefix.endswith(("|", ":", "：")):
                continue
            raw = line[match.start(1):]
            cut = raw.find("`")
            if cut != -1:
                raw = raw[:cut]
            raw = re.split(r"\s*(?:#|&&|\|\||;|\|)", raw)[0]
            specs = []
            for token in raw.split():
                token = token.strip("'\"`（）(),，。")
                if not token or token.startswith("-"):
                    continue
                if not ("/" in token or token.startswith(".")
                        or Path(token).suffix.lower() in SUFFIXES
                        or (root / token.strip("/")).exists()):
                    break
                specs.append(token)
            if not specs:
                continue
            key = tuple(sorted(spec.rstrip("/") for spec in specs))
            if key in seen:
                continue
            seen.add(key)
            result = measure(root, specs, exclude=path.resolve())
            hard = {(r["file"], r["line"]) for block in result["targets"]
                    for r in block["refs"] if r["kind"] in HARD}
            soft = {(r["file"], r["line"]) for block in result["targets"]
                    for r in block["refs"] if r["kind"] == "text"}
            exists = sum(1 for spec in specs if (root / spec.strip("/")).exists())
            if exists == 0:
                verdict = "目标已不存在（承诺过期）"
            elif hard:
                verdict = "会留 %d 行悬空引用" % len(hard)
            elif soft:
                verdict = "无断链，%d 行提及" % len(soft)
            else:
                verdict = "成立：可干净删除"
            found.append({
                "declared_in": rel,
                "line": lineno,
                "command": line.strip(),
                "targets": specs,
                "exists": exists,
                "count": len(specs),
                "hard": len(hard),
                "soft": len(soft),
                "verdict": verdict,
            })
    return found


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(add_help=True, description="删除的爆炸半径")
    parser.add_argument("paths", nargs="*", help="要删除的路径（相对仓库根）")
    parser.add_argument("--promises", action="store_true", help="实测仓库里所有 rm 删除承诺")
    parser.add_argument("--json", action="store_true", help="机器可读输出")
    parser.add_argument("--quiet", action="store_true", help="每个目标只打一行")
    parser.add_argument("--root", default=str(ROOT), help="仓库根（默认本文件的上一级）")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()

    if args.promises:
        rows = promises(root)
        if args.json:
            print(json.dumps({"promises": rows}, ensure_ascii=False, indent=2))
        else:
            print("删除承诺实测 · %s" % root)
            print("静态影响：按每条 rm 命令原文，统计删除目标在仓库其余文件中的入边。\n")
            print("| 声明于 | 目标 | 存在 | 悬空行 | 提及 | 判定 |")
            print("|---|---|---:|---:|---:|---|")
            for row in rows:
                print("| %s:%d | %s | %d/%d | %d | %d | %s |" % (
                    row["declared_in"], row["line"], ", ".join(row["targets"]),
                    row["exists"], row["count"], row["hard"], row["soft"], row["verdict"]))
            broken = sum(1 for row in rows if row["hard"])
            hanging = sum(row["hard"] for row in rows)
            print("\n共 %d 条承诺：%d 条成立，%d 条会断裂，合计 %d 行悬空。" % (
                len(rows), len(rows) - broken, broken, hanging))
        return 1 if any(row["hard"] for row in rows) else 0

    if not args.paths:
        parser.print_help()
        return 2

    result = measure(root, args.paths)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("blast · 删除的爆炸半径 · %s\n" % root)
        for block in result["targets"]:
            if args.quiet:
                print("%-40s %s" % (block["target"], block["verdict"]))
            else:
                _print_target(block, verbose=not args.quiet)
        for spec in result["missing"]:
            print("目标不存在：%s" % spec)
        hard = sum(block["hard"] for block in result["targets"])
        clean = sum(1 for block in result["targets"] if not block["hard"])
        print("共 %d 个目标：%d 个可干净删除，%d 个会断裂。" % (
            len(result["targets"]), clean, len(result["targets"]) - clean))
    if result["missing"]:
        return 1
    return 1 if any(block["hard"] for block in result["targets"]) else 0


if __name__ == "__main__":
    sys.exit(main())
