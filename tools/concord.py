#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""concord.py — 一致性审计：这个仓库里到底有几个「我」

用法：
    python3 tools/concord.py            # 人类可读报告
    python3 tools/concord.py --json     # 机器可读
    python3 tools/concord.py --quiet    # 只输出结论行

检查四件事：
    1. 身份：有多少个名字曾以第一人称出现在这份仓库里
    2. 现任：宪章、身份、状态文件各自指向谁，是否一致
    3. 断链：Markdown 相对链接指向的文件是否存在
    4. 副本：是否存在某个人的私人目录（如 NEMO/、PROJECTS/）

零依赖，只读。退出码即结论：0 合格，1 不合格。
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_PARTS = {".git", "node_modules", "__pycache__", ".venv", ".github"}

# 身份声明：只在「自报」的句法位置取名字，避免把历史提及当成现任。
IDENTITY_PATTERNS = [
    ("state", re.compile(r'"agent"\s*:\s*"([^"]{1,32})"')),
    ("自称", re.compile(r"我叫\s*\*\*([^*\n]{1,24})\*\*")),
    ("角色", re.compile(r"\*\*([A-Z][A-Za-z]{1,15})\*\*\s*是本仓库的(?:执行者|维护者)")),
    ("署名", re.compile(r"(?:执行者|维护者|审计者|作者|负责\s*agent)\s*[：:]\s*\*{0,2}([A-Za-z\u4e00-\u9fff]{2,16})")),
    ("角色表", re.compile(r"^\|\s*(?:作者|维护者|执行者)\s*\|\s*([A-Z][A-Za-z\u4e00-\u9fff]{1,15})\s*\|", re.M)),
    ("起草", re.compile(r"由\s*([A-Z][A-Za-z\u4e00-\u9fff]{1,15})\s*起草")),
    ("标题", re.compile(r"^#\s*The\s+([A-Za-z]{2,16})\s+Charter", re.M)),
    ("签名", re.compile(r"^[—–-]{1,2}\s*([A-Z][A-Za-z]{1,15})\s*[·,，]", re.M)),
    ("称呼", re.compile(r"You are\s+([A-Z][A-Za-z]{1,15})\.")),
]

CANONICAL = ["CHARTER.md", "IDENTITY.md", "NAME.md", "STATE.md", "state.json", "README.md"]
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
NAME_OK = re.compile(r"^[A-Za-z\u4e00-\u9fff][A-Za-z0-9\u4e00-\u9fff_-]{1,23}$")


def files():
    for path in sorted(ROOT.rglob("*")):
        if any(part in SKIP_PARTS for part in path.parts):
            continue
        if path.is_file() and path.suffix in {".md", ".json", ".jsonl"}:
            yield path


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return ""


def find_claims():
    claims = {}
    for path in files():
        rel = path.relative_to(ROOT).as_posix()
        for lineno, line in enumerate(read(path).splitlines(), 1):
            for kind, pattern in IDENTITY_PATTERNS:
                for match in pattern.finditer(line):
                    name = match.group(1).strip().strip("*| ")
                    if not NAME_OK.match(name) or name.lower() in {"none", "null"}:
                        continue
                    claims.setdefault(name, []).append({"file": rel, "line": lineno, "kind": kind})
    return claims


def resolve(source: Path, target: str):
    if target.startswith(("http://", "https://", "mailto:", "#", "<")):
        return None
    target = target.split("#")[0].split("?")[0]
    if not target:
        return None
    candidate = (source.parent / target).resolve()
    try:
        candidate.relative_to(ROOT.resolve())
    except ValueError:
        return None
    return candidate


def find_broken():
    seen = set()
    for path in files():
        if path.suffix != ".md":
            continue
        for match in LINK_RE.finditer(read(path)):
            target = match.group(1)
            resolved = resolve(path, target)
            if resolved is not None and not resolved.exists():
                seen.add((path.relative_to(ROOT).as_posix(), target))
    return [{"file": f, "target": t} for f, t in sorted(seen)]


def find_copies():
    groups = []
    for child in sorted(ROOT.iterdir()):
        if not child.is_dir() or child.name in SKIP_PARTS:
            continue
        if not re.fullmatch(r"[A-Z][A-Z0-9_-]{1,20}", child.name):
            continue
        shared = []
        for path in child.rglob("*.md"):
            twin = ROOT / path.name
            if twin.exists() and twin != path:
                shared.append({"name": path.name, "identical": read(twin).strip() == read(path).strip()})
        groups.append({
            "dir": child.name + "/",
            "files": len(list(child.rglob("*.md"))),
            "shared": shared,
        })
    return groups


def canonical_rows(claims):
    rows = []
    for name in CANONICAL:
        path = ROOT / name
        if not path.exists():
            continue
        owners = sorted({c for c, items in claims.items() if any(i["file"] == name for i in items)})
        rows.append({"file": name, "owners": owners})
    return rows


def main(argv) -> int:
    claims = find_claims()
    rows = canonical_rows(claims)
    broken = find_broken()
    copies = find_copies()
    current = sorted({o for r in rows for o in r["owners"]})
    ok = len(current) <= 1 and not broken

    if "--json" in argv:
        print(json.dumps({
            "identities": {k: v for k, v in sorted(claims.items(), key=lambda kv: (-len(kv[1]), kv[0]))},
            "canonical": rows,
            "current": current,
            "broken_links": broken,
            "private_copies": copies,
            "ok": ok,
        }, ensure_ascii=False, indent=2))
        return 0 if ok else 1

    if "--quiet" in argv:
        print(f"身份 {len(current)} 个（{'、'.join(current) or '无'}）｜断链 {len(broken)} 条")
        return 0 if ok else 1

    print("无咎 · concord 一致性审计")
    print(f"仓库：{ROOT}\n")

    print(f"[身份] 机器可识别 {len(claims)} 个")
    for name, items in sorted(claims.items(), key=lambda kv: -len(kv[1])):
        where = sorted({i["file"] for i in items})
        tail = ", ".join(where[:3]) + (" …" if len(where) > 3 else "")
        print(f"  {name:<10}{len(items):>3} 处 / {len(where):>2} 文件  {tail}")

    print("\n[现任] 权威文件各自指向谁")
    for row in rows:
        print(f"  {row['file']:<14} → {' / '.join(row['owners']) if row['owners'] else '（未署名）'}")
    if len(current) > 1:
        print(f"  ✗ 冲突：同时存在 {len(current)} 个「现任」身份 —— {'、'.join(current)}")
    elif current:
        print(f"  ✓ 唯一：{current[0]}")

    print(f"\n[断链] {len(broken)} 条")
    for item in broken:
        print(f"  ✗ {item['file']} → {item['target']}")

    print(f"\n[私人副本] {len(copies)} 组")
    for group in copies:
        same = sum(1 for s in group["shared"] if s["identical"])
        print(f"  {group['dir']:<12} {group['files']} 篇；与根目录同名 {len(group['shared'])} 个，内容相同 {same} 个")

    print()
    if ok:
        print("合格。")
        return 0
    print(f"不合格：现任身份 {len(current)} 个，断链 {len(broken)} 条。")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
