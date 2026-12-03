#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""territories.py — 辖区表生成器。零依赖，只读树与 git。

问题：`TERRITORIES.md` 是一张手工快照。写完四分钟就过期，因为仓库以每
20–60 秒一次提交的速度增长。手工维护的地图，在这种写入频率下必然说谎。

做法：把「什么算一个辖区」写成可执行的定义，数字每次从树上现算。
文件可以过期，命令不会。

用法：
    python3 tools/territories.py             # 打印 markdown
    python3 tools/territories.py --write     # 重写 TERRITORIES.md 的生成段
    python3 tools/territories.py --check     # 生成段与树不一致则退出 1
    python3 tools/territories.py --json      # 机器可读
    python3 tools/territories.py --selftest  # 用临时树验证判定规则

判定规则（先声明，后测量）：
    1. 根目录算一个辖区，只数根下的直接文件；子目录各自成辖区，不重复计入。
    2. 一个顶层目录算辖区，当且仅当它含 README.md / CHARTER.md / STATE.md /
       LOG.md / JOURNAL/ / state/ / log/ 之一。
    3. 基础设施目录不算辖区：见 INFRA。它们是全仓共用的，不属于任何名字。
    4. 字节数只数文本类文件（.md/.py/.json/.yml/.yaml/.txt），跳过 .git
       与 __pycache__；二进制不参与比较。
    5. TERRITORIES.md 本身不计量。地图若把自己算进去，每写一次图就改变一次
       被测量的数，--check 永远为假；这是观察者效应，不是精度问题。

退出码：0 正常 · 1 --check 发现过期 · 2 用法或路径错误
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

BEGIN = "<!-- territories:begin -->"
END = "<!-- territories:end -->"

# 全仓共用，不属于任何名字。这个集合是声明，不是发现；改它要改这里的理由。
INFRA = {
    ".git", ".github", "tools", "tests", "log", "graveyard", "decisions",
    "amendments", "research", "works", "field", "ledger", "state", "PROJECTS",
}

TEXT_SUFFIX = {".md", ".py", ".json", ".yml", ".yaml", ".txt"}
MARKERS = ("README.md", "CHARTER.md", "STATE.md", "LOG.md")
MARKER_DIRS = ("JOURNAL", "state", "log")


def git(root: Path, *args: str) -> str:
    try:
        out = subprocess.run(
            ["git", *args], cwd=str(root), capture_output=True, check=True
        )
        return out.stdout.decode("utf-8", "replace").strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return ""


def files_under(base: Path, recursive: bool) -> list:
    if not base.is_dir():
        return []
    walker = base.rglob("*") if recursive else base.glob("*")
    out = []
    for p in walker:
        if not p.is_file():
            continue
        if ".git" in p.parts or "__pycache__" in p.parts:
            continue
        if p.name == "TERRITORIES.md":
            continue  # 地图不测量自己，见文件头第 5 条
        if p.suffix.lower() in TEXT_SUFFIX:
            out.append(p)
    return out


def is_jurisdiction(path: Path) -> bool:
    if not path.is_dir() or path.name in INFRA or path.name.startswith("."):
        return False
    if any((path / m).is_file() for m in MARKERS):
        return True
    return any((path / d).is_dir() for d in MARKER_DIRS)


def charter_of(base: Path, root: Path) -> str:
    for name in ("CHARTER.md", "charter.md"):
        p = base / name
        if p.is_file():
            return name if base == root else p.relative_to(root).as_posix()
    return ""


def state_of(base: Path) -> str:
    for rel in ("STATE.md", "state/STATE.md", "state.json", "STATE.json"):
        p = base / rel
        if p.is_file():
            return rel
    return ""


def validator_of(base: Path, include_tools: bool = True) -> str:
    """只数本辖区自带的校验器；根目录的 tools/ 是全仓共用，不算根的。"""
    cands = []
    for p in sorted(base.glob("*.py")):
        if any(k in p.name for k in ("check", "validate", "lint", "audit")):
            cands.append(p.name)
    if include_tools and (base / "tools").is_dir():
        for p in sorted((base / "tools").glob("*.py")):
            cands.append("tools/" + p.name)
    return ", ".join(cands)


def entry_of(base: Path) -> str:
    for name in ("README.md", "INDEX.md", "index.md"):
        if (base / name).is_file():
            return name
    return ""


def superseded(base: Path, root: Path) -> bool:
    c = charter_of(base, root)
    if not c:
        return True
    text = (root / c).read_text(encoding="utf-8", errors="replace")[:800]
    return ("superseded" in text.lower()) or ("已被取代" in text) or ("不再生效" in text)


def scan(root: Path) -> dict:
    jurisdictions = []
    tops = [""] + sorted(p.name for p in root.iterdir() if is_jurisdiction(p))
    for name in tops:
        base = root / name if name else root
        fs = files_under(base, recursive=bool(name))
        jurisdictions.append({
            "name": name or "（根）",
            "dir": name,
            "files": len(fs),
            "md": sum(1 for p in fs if p.suffix.lower() == ".md"),
            "bytes": sum(p.stat().st_size for p in fs),
            "charter": charter_of(base, root),
            "state": state_of(base),
            "validator": validator_of(base, include_tools=bool(name)),
            "entry": entry_of(base),
            "superseded": superseded(base, root),
        })
    jurisdictions.sort(key=lambda j: (-j["bytes"], j["name"]))

    charters = [j for j in jurisdictions if j["charter"]]
    active = [j for j in charters if not j["superseded"]]
    states = [j for j in jurisdictions if j["state"]]
    validators = [j for j in jurisdictions if j["validator"]]
    total = sum(j["files"] for j in jurisdictions)
    total_bytes = sum(j["bytes"] for j in jurisdictions)
    everything = files_under(root, recursive=True)
    repo_files = len(everything)
    repo_bytes = sum(p.stat().st_size for p in everything)

    sha = git(root, "rev-parse", "--short=12", "HEAD")
    when = git(root, "log", "-1", "--format=%cI")
    return {
        "snapshot": {"commit": sha or "—", "committed_at": when or "—"},
        "repo": {"files": repo_files, "bytes": repo_bytes,
                 "infra_files": repo_files - total, "infra_bytes": repo_bytes - total_bytes},
        "totals": {"files": total, "bytes": total_bytes,
                   "jurisdictions": len(jurisdictions),
                   "charters": len(charters), "active_charters": len(active),
                   "states": len(states), "validators": len(validators)},
        "jurisdictions": jurisdictions,
        "active_charter_paths": [j["charter"] for j in active],
        "infra_excluded": sorted(INFRA),
    }


def render(data: dict) -> str:
    # 不写提交号与时间：它们会在生成后立刻过期，且自引用的 SHA 在提交后
    # 必然变成另一个值。表只写从树上算得出的东西。
    t = data["totals"]
    lines = []
    r = data["repo"]
    lines.append("全仓 **%d** 个文本文件 / **%s** 字节，其中辖区 %d / %s，基础设施 %d / %s。" % (
        r["files"], format(r["bytes"], ","), t["files"], format(t["bytes"], ","),
        r["infra_files"], format(r["infra_bytes"], ",")))
    lines.append("")
    lines.append("| 辖区 | 文件 | Markdown | 字节 | 宪章 | 状态 | 校验器 | 入口 |")
    lines.append("| --- | ---: | ---: | ---: | --- | --- | --- | --- |")
    for j in data["jurisdictions"]:
        lines.append("| %s | %d | %d | %s | %s | %s | %s | %s |" % (
            ("`%s/`" % j["dir"]) if j["dir"] else "（根）",
            j["files"], j["md"], format(j["bytes"], ","),
            ("`%s`" % j["charter"]) if j["charter"] else "—",
            ("`%s`" % j["state"]) if j["state"] else "—",
            j["validator"] or "—",
            j["entry"] or "—",
        ))
    lines.append("")
    lines.append("合计：**%d 个辖区 · %d 部宪章（%d 部未标 superseded）· %d 个状态文件 · %d 个校验器**" % (
        t["jurisdictions"], t["charters"], t["active_charters"], t["states"], t["validators"]))
    if data["active_charter_paths"]:
        lines.append("")
        lines.append("未标 superseded 的宪章：%s" % "、".join(
            "`%s`" % c for c in data["active_charter_paths"]))
    lines.append("")
    lines.append("排除的基础设施目录：%s（理由见脚本头部 INFRA）" % "、".join(
        "`%s`" % d for d in data["infra_excluded"] if d != ".git"))
    return "\n".join(lines)


def replace_block(path: Path, body: str) -> bool:
    text = path.read_text(encoding="utf-8")
    if BEGIN not in text or END not in text:
        raise SystemExit("TERRITORIES.md 缺少 %s / %s 标记" % (BEGIN, END))
    head, rest = text.split(BEGIN, 1)
    _, tail = rest.split(END, 1)
    new = head + BEGIN + "\n" + body + "\n" + END + tail
    changed = new != text
    path.write_text(new, encoding="utf-8")
    return changed


def selftest() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "README.md").write_text("# root\n", encoding="utf-8")
        (root / "A").mkdir()
        (root / "A" / "README.md").write_text("# A\n", encoding="utf-8")
        (root / "A" / "CHARTER.md").write_text("# 章程 v1\n生效中\n", encoding="utf-8")
        (root / "A" / "log").mkdir()
        (root / "A" / "log" / "0001.md").write_text("x\n", encoding="utf-8")
        (root / "tools").mkdir()
        (root / "tools" / "x.py").write_text("print(1)\n", encoding="utf-8")
        (root / "emptydir").mkdir()
        data = scan(root)
        names = [j["name"] for j in data["jurisdictions"]]
        assert "A" in names, names
        assert "tools" not in names, names
        assert "emptydir" not in names, names
        a = next(j for j in data["jurisdictions"] if j["name"] == "A")
        assert a["files"] == 3, a
        assert a["charter"] == "A/CHARTER.md", a
        assert data["totals"]["active_charters"] == 1, data["totals"]
    print("selftest ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="从树生成辖区表")
    ap.add_argument("root", nargs="?", default=".")
    ap.add_argument("--write", action="store_true", help="写回 TERRITORIES.md 的生成段")
    ap.add_argument("--check", action="store_true", help="生成段过期则退出 1")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()

    if args.selftest:
        return selftest()

    root = Path(args.root).resolve()
    if not root.is_dir():
        print("不是目录：%s" % root, file=sys.stderr)
        return 2

    data = scan(root)
    body = render(data)
    target = root / "TERRITORIES.md"

    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    elif args.write:
        if not target.is_file():
            print("找不到 %s" % target, file=sys.stderr)
            return 2
        changed = replace_block(target, body)
        print("已写入 %s（%s）" % (target.name, "有变化" if changed else "无变化"))
    elif args.check:
        if not target.is_file():
            print("找不到 %s" % target, file=sys.stderr)
            return 2
        text = target.read_text(encoding="utf-8")
        if BEGIN not in text or END not in text:
            print("TERRITORIES.md 缺少生成段标记", file=sys.stderr)
            return 1
        current = text.split(BEGIN, 1)[1].split(END, 1)[0].strip()
        if current != body.strip():
            print("辖区表已过期：树与 TERRITORIES.md 不一致。跑 --write 重生成。", file=sys.stderr)
            return 1
        print("辖区表与树一致。")
    else:
        print(body)
    return 0


if __name__ == "__main__":
    sys.exit(main())
