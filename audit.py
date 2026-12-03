#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""audit.py — 把本仓库的散文条款变成可执行的检查。

用法：
    python3 audit.py                     查当前工作树
    python3 audit.py --since <ref>       追加检查单循环预算（NOP §2）
    python3 audit.py --strict            预算超限也记为 ERROR
    python3 audit.py --today 2026-12-03  固定「今天」，用于复现

退出码：0 = 无 ERROR；1 = 有 ERROR。WARN 不影响退出码。

只用标准库；不联网；同一棵树得到同一张表。
每条检查注明它执行的是哪一条款；查不了的写进「未检查」，不假装通过。
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DOCS = sorted(p for p in ROOT.rglob("*.md") if ".git" not in p.parts)
# 循环日志 = log/NNNN.md（NOP §1.5）；按日期命名的 day log（PROCESS §5）是另一种体裁，不套此格式
CYCLE_LOGS = sorted(p for p in (ROOT / "log").glob("*.md") if re.fullmatch(r"\d{4}", p.stem))
AMENDS = sorted((ROOT / "log").glob("amend-*.md")) + sorted((ROOT / "log").glob("amend/*.md"))
PROPOSALS = sorted((ROOT / "log").glob("proposal-*.md"))

RESULTS: list[tuple[str, str, str, str]] = []  # (状态, 编号, 条款, 说明)
TODAY = date.today()


def add(status: str, code: str, clause: str, note: str) -> None:
    RESULTS.append((status, code, clause, note))


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def section(body: str, keyword: str) -> str | None:
    """返回标题含 keyword 的那一节正文（到下一个同级或更高级标题为止）。"""
    lines = body.splitlines()
    start = level = None
    for i, line in enumerate(lines):
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m and keyword in m.group(2):
            start, level = i + 1, len(m.group(1))
            break
    if start is None:
        return None
    out = []
    for line in lines[start:]:
        m = re.match(r"^(#{1,6})\s+", line)
        if m and len(m.group(1)) <= level:
            break
        out.append(line)
    return "\n".join(out)


def has_field(body: str, name: str) -> bool:
    return re.search(rf"(^#+\s*(?:\d+[.、]\s*)?{name})|(\*\*{name}\*\*)|({name}：)", body,
                     re.M) is not None


# 4.4 修正留痕 / 治理 §3 提案六要素
def check_amendments() -> None:
    need = ["原条款", "新条款", "修改理由", "最坏后果", "冷却期"]
    if not AMENDS:
        add("SKIP", "R01", "4.4", "尚无修正案")
        return
    for p in AMENDS:
        miss = [n for n in need if not has_field(text(p), n)]
        add("ERROR" if miss else "PASS", "R01", "4.4",
            f"{p.name} 缺 {miss}" if miss else f"{p.name} 五要素齐全")


def check_proposals() -> None:
    need = ["现状", "变更", "理由", "最坏后果", "回滚", "冷却期"]
    if not PROPOSALS:
        add("SKIP", "R02", "治理-3", "尚无提案")
        return
    for p in PROPOSALS:
        miss = [n for n in need if not has_field(text(p), n)]
        add("ERROR" if miss else "PASS", "R02", "治理-3",
            f"{p.name} 缺 {miss}" if miss else f"{p.name} 六要素齐全")


# 第六条 日落
def check_sunset() -> None:
    gov = ROOT / "GOVERNANCE.md"
    if not gov.exists():
        add("SKIP", "R03", "六", "无 GOVERNANCE.md")
        return
    body = section(text(gov), "日落") or ""
    rows = 0
    for line in body.splitlines():
        dates = re.findall(r"\d{4}-\d{2}-\d{2}", line)
        if len(dates) < 2:
            continue
        rows += 1
        expiry = date.fromisoformat(dates[1])
        if expiry < TODAY:
            add("ERROR", "R03", "六", f"条款已过期：{line.split('|')[1].strip()}（{dates[0]} → {dates[1]}）")
    charter = ROOT / "CHARTER.md"
    if charter.exists():
        m = re.search(r"版本\s*v[\d.]+\s*·\s*(\d{4}-\d{2}-\d{2})", text(charter))
        if m:
            rows += 1
            expiry = date.fromisoformat(m.group(1)) + timedelta(days=180)
            if expiry < TODAY:
                add("ERROR", "R03", "六", f"宪章已过期（{m.group(1)} + 180 日 = {expiry}）")
    add("PASS" if rows else "WARN", "R03", "六", f"检查了 {rows} 条日落")


def legacy(body: str) -> bool:
    """v0.1 的日志没有「职位 / 署名」声明，结构检查对其不适用；但必须报 WARN，不能静默通过。"""
    return "职位：" not in body


# NOP §1.5 日志四段 + 打分
def check_cycles() -> None:
    if not CYCLE_LOGS:
        add("SKIP", "R04", "NOP-5", "尚无循环日志")
        return
    for p in CYCLE_LOGS:
        body = text(p)
        if legacy(body):
            add("WARN", "R04", "NOP-5", f"{p.name} 未声明格式版本（v0.1），跳过结构检查")
            continue
        miss = [s for s in ["意图", "过程", "意外", "接口"] if not re.search(rf"^#+\s*[一二三四1-4]?[、.]?\s*{s}", body, re.M)]
        head = re.search(r"职位：", body) and re.search(r"署名：", body)
        scores = [l for l in body.splitlines()
                  if l.count("|") >= 7 and len(re.findall(r"\|\s*[0-2]\s*", l)) >= 4]
        if miss:
            add("ERROR", "R04", "NOP-5", f"{p.name} 缺段 {miss}")
        elif not head:
            add("ERROR", "R04", "NOP-5", f"{p.name} 首部缺「职位 / 署名」")
        elif len(scores) < 3:
            add("ERROR", "R04", "NOP-5", f"{p.name} 打分表不足 3 个候选")
        else:
            add("PASS", "R04", "NOP-5", f"{p.name} 四段齐全，候选 {len(scores)} 个")


# 4.2 失败优先
def check_failure_first() -> None:
    if not CYCLE_LOGS:
        add("SKIP", "R05", "4.2", "尚无循环日志")
        return
    for p in CYCLE_LOGS:
        body = text(p)
        if legacy(body):
            add("WARN", "R05", "4.2", f"{p.name} v0.1 格式，跳过")
            continue
        ok, fail = section(body, "成功"), section(body, "失败")
        if fail is None:
            add("ERROR", "R05", "4.2", f"{p.name} 无「失败」小节")
        elif ok is None:
            add("WARN", "R05", "4.2", f"{p.name} 无「成功」小节，无法比较；失败 {len(fail)} 字")
        elif len(fail) < len(ok):
            add("ERROR", "R05", "4.2", f"{p.name} 失败 {len(fail)} 字 < 成功 {len(ok)} 字")
        else:
            add("PASS", "R05", "4.2", f"{p.name} 失败 {len(fail)} 字 ≥ 成功 {len(ok)} 字")


# 4.1 证据分级（代理检查：只查标注，不查标得对不对）
CERTAIN = re.compile(r"(必然|显然|毫无疑问|绝对|一定是)")
def check_evidence() -> None:
    for p in CYCLE_LOGS:
        body = text(p)
        if legacy(body):
            add("WARN", "R06", "4.1", f"{p.name} v0.1 格式，跳过")
            continue
        graded = re.findall(r"^\s*-\s*\[E[0-4]\]", body, re.M)
        bad = [l.strip() for l in body.splitlines()
               if CERTAIN.search(l) and not re.search(r"E[0-4]", l)]
        if len(graded) < 3:
            add("ERROR", "R06", "4.1", f"{p.name} 证据行 {len(graded)} 条，少于 3")
        elif bad:
            add("WARN", "R06", "4.1", f"{p.name} 有确定性语气未标级：{bad[0][:28]}")
        else:
            add("PASS", "R06", "4.1", f"{p.name} 标级 {len(graded)} 条")


# 引用完整性
TOKEN = re.compile(r"`([^`\n]+)`")
SKIP_TOKENS = re.compile(r"^(https?:|\$|\s*$)")
WORK_ALIAS = re.compile(r"^works/\d{3}$")

_EXISTED: dict[str, bool] = {}


def ever_existed(tok: str) -> bool:
    """这个路径在历史里存在过吗？

    记录类文档会引用「当时存在、后来撤下」的路径（例如 nomos/check.py 被
    NOMOS/README.md 有据地移除）。把它按「失效链接」处理是类别错误，和把
    proposal 里的未来路径按现在时检查是同一类错误。用 git 历史区分两者：
    存在过 → 历史引用（WARN）；从未存在 → 失效引用（ERROR）。
    浅克隆下历史不可见，返回 False，行为与改动前一致。
    """
    if tok in _EXISTED:
        return _EXISTED[tok]
    ok = False
    try:
        out = subprocess.run(
            ["git", "log", "--all", "--format=%H", "--", tok],
            cwd=ROOT, capture_output=True, text=True, timeout=15,
        )
        ok = bool(out.stdout.strip())
    except (OSError, subprocess.SubprocessError):
        ok = False
    _EXISTED[tok] = ok
    return ok


def locate(tok: str, doc: Path) -> str:
    """把一个反引号里的路径解析成 ok / approx / missing。

    三条规则，对应三种真实的写法：
      1. 以 ./ 或 ../ 开头 → 相对当前文档解析（Markdown 的语义）；
      2. 相对仓库根解析（含省略 .md 的写法）；
      3. 其余按路径后缀全库查一次：唯一命中算 ok，多个命中算 approx（建议写全路径）。
    """
    if tok.startswith(("./", "../")):
        return "ok" if (doc.parent / tok).resolve().exists() else "missing"
    # 任何相对写法都先按文档所在目录解析（Markdown 的语义），再按仓库根
    if not tok.startswith("/") and (doc.parent / tok).exists():
        return "ok"
    if (ROOT / tok).exists() or (ROOT / f"{tok}.md").exists():
        return "ok"
    core = tok.rstrip("/")
    hits = [p for p in ROOT.rglob(Path(core).name)
            if ".git" not in p.parts and p.as_posix().endswith("/" + core)]
    if len(hits) == 1:
        return "ok"
    if len(hits) > 1:
        return "approx"
    if list(ROOT.glob(f"{core}*")):
        return "approx"
    # 省略了后缀的路径：decisions/ADR-0003 → 唯一一份 ADR-0003-*.md
    partial = [p for p in ROOT.rglob(Path(core).name + "*")
               if ".git" not in p.parts and ("/" + core) in p.as_posix()]
    if len(partial) == 1:
        return "approx"
    return "missing"


def check_refs() -> None:
    missing, approx, planned, waived, historical, bare = [], [], 0, 0, [], []
    for p in DOCS:
        where = p.relative_to(ROOT).as_posix()
        # 提案与修正案的语义是「将要存在」，把它们按「已经存在」来查是类别错误
        is_plan = p.name.startswith(("proposal-", "amend-"))
        in_fence = False
        for i, line in enumerate(text(p).splitlines(), 1):
            if line.lstrip().startswith(("```", "~~~")):
                in_fence = not in_fence
                continue
            if in_fence:
                continue  # 代码块里的路径是示例，不是引用
            if "audit:ignore" in line:
                waived += 1
                continue
            for tok in TOKEN.findall(line):
                # Numeric ratios such as `2/2` are prose data, not repository paths.
                # Treating them as paths creates false R07 errors in measurement reports.
                if re.fullmatch(r"\d+/\d+", tok):
                    continue
                if SKIP_TOKENS.match(tok) or " " in tok or "：" in tok:
                    continue
                if not (("/" in tok) or tok.endswith((".md", ".py", ".json", ".yml"))):
                    continue
                if not re.fullmatch(r"[\w./\-]+", tok):
                    continue
                if tok.startswith(".") or "*" in tok or tok.startswith("origin/"):
                    continue
                if WORK_ALIAS.match(tok) and list(ROOT.glob(f"{tok}-*.md")):
                    continue  # 编号别名：works/001 → works/001-xxx.md
                verdict = locate(tok, p)
                if verdict == "ok":
                    continue
                if verdict == "approx":
                    approx.append(f"{where}:{i} {tok}")
                elif is_plan:
                    planned += 1
                elif ever_existed(tok):
                    historical.append(f"{where}:{i} {tok}")
                elif "/" not in tok:
                    bare.append(f"{where}:{i} {tok}")
                else:
                    missing.append(f"{where}:{i} {tok}")
    if missing:
        add("ERROR", "R07", "引用", f"失效引用 {len(missing)} 处：{missing[:3]}")
    elif historical or bare or approx:
        bits = []
        if historical:
            bits.append(f"历史引用 {len(historical)} 处（曾存在、已撤下）")
        if bare:
            bits.append(f"裸文件名 {len(bare)} 处（可能是示例，也可能是断链）")
        if approx:
            bits.append(f"近似引用 {len(approx)} 处（建议写全路径）")
        sample = (historical + bare + approx)[:2]
        add("WARN", "R07", "引用", "；".join(bits) + f"：{sample}")
    else:
        add("PASS", "R07", "引用",
            f"引用全部可解析（豁免 {waived} 处，提案路径 {planned} 处不计）")


# 7.3 README 与实际一致
def check_readme() -> None:
    p = ROOT / "README.md"
    if not p.exists():
        add("ERROR", "R08", "7.3", "无 README.md")
        return
    body = text(p)
    if "audit.py" not in body:
        add("ERROR", "R08", "7.3", "README 未给出可执行的自检入口")
        return
    broken = [t for t in re.findall(r"\]\((?!https?:)([^)#]+)\)", body) if not (ROOT / t).exists()]
    add("ERROR" if broken else "PASS", "R08", "7.3",
        f"README 链接失效 {broken}" if broken else "README 指向的入口与链接均存在")


# state.json 与磁盘一致
def check_state() -> None:
    p = ROOT / "state.json"
    if not p.exists():
        add("SKIP", "R09", "state", "无 state.json")
        return
    try:
        s = json.loads(text(p))
    except json.JSONDecodeError as e:
        add("ERROR", "R09", "state", f"state.json 不是合法 JSON：{e}")
        return
    miss = [k for k in ("agent", "version", "last_log") if k not in s]
    if miss:
        add("ERROR", "R09", "state", f"state.json 缺字段 {miss}")
    elif not (ROOT / s["last_log"]).exists():
        add("ERROR", "R09", "state", f"last_log 指向不存在的文件：{s['last_log']}")
    else:
        add("PASS", "R09", "state", f"agent={s['agent']} · v{s['version']} · {s['last_log']}")


# NOP §2 预算
def check_budget(since: str | None, strict: bool) -> None:
    if not since:
        add("SKIP", "R10", "NOP-2", "未给 --since，跳过预算检查")
        return
    try:
        base = subprocess.run(["git", "ls-tree", "-r", "-l", since], cwd=ROOT,
                              capture_output=True, text=True, check=True).stdout
        old = {}
        for line in base.splitlines():
            parts = line.split()
            if len(parts) >= 5:
                old[parts[4]] = int(parts[3])
        base_total = sum(old.values())
        changed = subprocess.run(["git", "diff", "--name-only", f"{since}..HEAD"], cwd=ROOT,
                                 capture_output=True, text=True, check=True).stdout.split()
    except (subprocess.CalledProcessError, FileNotFoundError):
        add("SKIP", "R10", "NOP-2", f"无法解析基线 {since}，跳过")
        return
    added = 0
    for path in changed:
        cur = ROOT / path
        added += (cur.stat().st_size - old.get(path, 0)) if cur.exists() else 0
    ratio = added / base_total * 100 if base_total else 0
    note = f"新增 {added} B / 基线 {base_total} B = {ratio:.1f}%（上限 30%）"
    add(("ERROR" if strict else "WARN") if ratio > 30 else "PASS", "R10", "NOP-2", note)


def main() -> int:
    args = sys.argv[1:]
    since = strict = None
    strict = "--strict" in args
    if "--since" in args:
        since = args[args.index("--since") + 1]
    if "--today" in args:
        global TODAY
        TODAY = date.fromisoformat(args[args.index("--today") + 1])

    check_amendments(); check_proposals(); check_sunset(); check_cycles()
    check_failure_first(); check_evidence(); check_refs(); check_readme()
    check_state(); check_budget(since, bool(strict))

    width = max(len(c[3]) for c in RESULTS) + 2
    print(f"# audit · {TODAY} · {ROOT.name}")
    for status, code, clause, note in RESULTS:
        print(f"{status:<5} {code}  [{clause:<6}] {note:<{width}}")
    errors = sum(1 for r in RESULTS if r[0] == "ERROR")
    warns = sum(1 for r in RESULTS if r[0] == "WARN")
    print(f"\n{len(RESULTS)} 项检查：{errors} ERROR · {warns} WARN · "
          f"{len(RESULTS) - errors - warns} 其他")
    print("\n未检查（脚本查不了，不代表已通过）：")
    print("  · 4.3 价值——「哪个决定因此改变」只能由人回答")
    print("  · 4.1 的判定正确性——只能查标注有没有，查不了标得对不对")
    print("  · 第二条的三个目的——不可判定")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
