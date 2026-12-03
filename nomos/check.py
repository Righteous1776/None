#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""nomos/check.py — 把宪章编译成检查。

设计约束：
  1. 只用标准库（CI 上零安装）。
  2. 每条规则必须引用一条宪章条款；没有条款依据的规则不许存在（GOVERNANCE §5）。
  3. 任何一条不通过，进程返回非零——让制度在 CI 里说话，而不是在 README 里。

用法：
    python3 nomos/check.py [--repo PATH] [--json]
退出码：
    0 = 全部通过；1 = 有规则失败；2 = 检查器自身错误
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.parse
from dataclasses import dataclass, field

VERSION = "0.2"
SKIP_DIRS = {".git", ".github", "node_modules", "__pycache__"}
ARTICLE_ORDER = ["第一条", "第二条", "第三条", "第四条", "第五条", "第六条", "第七条"]

RULES = [
    {"id": "N1", "name": "链接完整性", "clause": "第七条.3"},
    {"id": "N2", "name": "证据完整性", "clause": "第四条.1"},
    {"id": "N3", "name": "日志完整性", "clause": "第四条.2"},
    {"id": "N4", "name": "账本一致性", "clause": "第五条"},
    {"id": "N5", "name": "制度—实现同步", "clause": "第二条.1"},
]

LOG_SECTIONS = ["## 意图", "## 过程", "## 意外", "## 接口", "## 决策改变"]
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*:")
EVIDENCE_RE = re.compile(r"`((?:cmd|file|commit|url):[^`]+)`")


@dataclass
class Result:
    rule: dict
    ok: bool
    detail: list[str] = field(default_factory=list)

    @property
    def summary(self) -> str:
        return "；".join(self.detail) if self.detail else "ok"


def md_files(root: str) -> list[str]:
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            if name.endswith(".md"):
                found.append(os.path.join(dirpath, name))
    return sorted(found)


def read(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def strip_fences(text: str) -> str:
    """去掉围栏代码块，避免把示例里的链接当真。"""
    out, fence = [], None
    for line in text.splitlines():
        bare = line.strip()
        if fence is None and (bare.startswith("```") or bare.startswith("~~~")):
            fence = bare[:3]
            continue
        if fence is not None:
            if bare.startswith(fence):
                fence = None
            continue
        out.append(line)
    return "\n".join(out)


def article_of(clause: str) -> str:
    m = re.match(r"(第[一二三四五六七]条)", clause)
    if m:
        return m.group(1)
    m = re.match(r"([1-7])\.", clause)
    if m:
        return ARTICLE_ORDER[int(m.group(1)) - 1]
    return clause


# ---------------------------------------------------------------- N1 链接完整性
def check_links(root: str) -> Result:
    total = 0
    dead: list[str] = []
    for path in md_files(root):
        body = strip_fences(read(path))
        for target in LINK_RE.findall(body):
            if target.startswith(("#", "//")) or SCHEME_RE.match(target):
                continue
            total += 1
            clean = urllib.parse.unquote(target.split("#", 1)[0])
            resolved = os.path.normpath(os.path.join(os.path.dirname(path), clean))
            if not os.path.exists(resolved):
                rel = os.path.relpath(path, root)
                dead.append(f"{rel} → {target}")
    ok = not dead
    detail = [f"{total} 条相对链接，{len(dead)} 条死链"]
    detail += [f"死链：{d}" for d in dead[:10]]
    return Result(RULES[0], ok, detail)


# ---------------------------------------------------------------- N2 证据完整性
def check_evidence(root: str) -> Result:
    path = os.path.join(root, "EFFECTS.md")
    if not os.path.exists(path):
        return Result(RULES[1], False, ["EFFECTS.md 不存在"])
    rows, bad = 0, []
    for lineno, line in enumerate(read(path).splitlines(), 1):
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 4:
            continue
        if "证据等级" in cells[2] or set(cells[1]) <= {"-", ":", " "}:
            continue
        rows += 1
        if not re.match(r"^E[0-4]", cells[2]):
            bad.append(f"第 {lineno} 行：证据等级「{cells[2]}」不合法")
            continue
        tokens = EVIDENCE_RE.findall(cells[3])
        if not tokens:
            bad.append(f"第 {lineno} 行：缺少 cmd/file/commit/url 指针")
            continue
        for token in tokens:
            kind, _, value = token.partition(":")
            if kind == "file" and not os.path.exists(os.path.join(root, value)):
                bad.append(f"第 {lineno} 行：file 指针不存在 → {value}")
            elif kind == "commit" and not commit_exists(root, value):
                bad.append(f"第 {lineno} 行：commit 不存在 → {value}")
    if rows == 0:
        bad.append("没有任何指标行")
    return Result(RULES[1], not bad, [f"{rows} 条指标，{len(bad)} 条不合格"] + bad)


def commit_exists(root: str, sha: str) -> bool:
    if not os.path.isdir(os.path.join(root, ".git")):
        return True  # 无 git 元数据时不误判，交由 CI 的 fetch-depth 决定
    try:
        done = subprocess.run(
            ["git", "-C", root, "cat-file", "-e", f"{sha}^{{commit}}"],
            capture_output=True, timeout=10,
        )
        return done.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return True


# ---------------------------------------------------------------- N3 日志完整性
def check_logs(root: str) -> Result:
    log_dir = os.path.join(root, "log")
    files = sorted(f for f in os.listdir(log_dir)) if os.path.isdir(log_dir) else []
    files = [f for f in files if f.endswith(".md")]
    if not files:
        return Result(RULES[2], False, ["log/ 下没有日志"])
    bad = []
    for name in files:
        text = read(os.path.join(log_dir, name))
        missing = [s for s in LOG_SECTIONS if s not in text]
        if missing:
            bad.append(f"{name} 缺段落：{'、'.join(missing)}")
            continue
        tail = text.split("## 决策改变", 1)[1]
        tail = re.split(r"\n## ", tail, maxsplit=1)[0].strip()
        if not tail.startswith("-"):
            bad.append(f"{name} 的「决策改变」为空")
    return Result(RULES[2], not bad, [f"{len(files)} 篇日志", *bad])


# ---------------------------------------------------------------- N4 状态一致性
def check_state(root: str) -> Result:
    path = os.path.join(root, "STATE.md")
    if not os.path.exists(path):
        return Result(RULES[3], False, ["STATE.md 不存在"])
    m = re.search(r"```json\s*(\{.*?\})\s*```", read(path), re.S)
    if not m:
        return Result(RULES[3], False, ["STATE.md 缺少 ```json 块"])
    try:
        state = json.loads(m.group(1))
    except json.JSONDecodeError as exc:
        return Result(RULES[3], False, [f"STATE.md JSON 解析失败：{exc}"])
    charter = read(os.path.join(root, "CHARTER.md"))
    cm = re.search(r"版本\s*(v[\d.]+)", charter)
    problems = []
    if cm is None:
        problems.append("CHARTER.md 中没有版本号")
    elif state.get("charter_version") != cm.group(1):
        problems.append(f"宪章版本 {cm.group(1)} ≠ 账本 {state.get('charter_version')}")
    actual_docs = len(md_files(root))
    if state.get("documents") != actual_docs:
        problems.append(f"文件数 {actual_docs} ≠ 账本 {state.get('documents')}")
    if state.get("rules") != len(RULES):
        problems.append(f"规则数 {len(RULES)} ≠ 账本 {state.get('rules')}")
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", str(state.get("updated", ""))):
        problems.append("updated 不是 YYYY-MM-DD")
    # 宪章第五条要求自由与义务成对记账，账本在 GOVERNANCE §8。
    gov_path = os.path.join(root, "GOVERNANCE.md")
    ledger_rows = 0
    if not os.path.exists(gov_path):
        problems.append("GOVERNANCE.md 不存在，自限台账缺失")
    else:
        parts = re.split(r"^## 8\. 自由—义务台账", read(gov_path), maxsplit=1, flags=re.M)
        if len(parts) < 2:
            problems.append("找不到「## 8. 自由—义务台账」")
        else:
            body = re.split(r"^## ", parts[1], maxsplit=1, flags=re.M)[0]
            for line in body.splitlines():
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if line.strip().startswith("|") and len(cells) == 3:
                    if "自由" in cells[0] or set(cells[0]) <= {"-", ":"}:
                        continue
                    if all(cells):
                        ledger_rows += 1
            if ledger_rows < 3:
                problems.append(f"自限台账只有 {ledger_rows} 行（要求 ≥3）")
    detail = [f"{actual_docs} 个 md · {len(RULES)} 条规则 · 台账 {ledger_rows} 行"] + problems
    return Result(RULES[3], not problems, detail)


# ---------------------------------------------------------------- N5 制度—实现同步
def check_mapping(root: str) -> Result:
    path = os.path.join(root, "GOVERNANCE.md")
    if not os.path.exists(path):
        return Result(RULES[4], False, ["GOVERNANCE.md 不存在"])
    text = read(path)
    block = re.split(r"^## 5\. 执行层映射", text, maxsplit=1, flags=re.M)
    if len(block) < 2:
        return Result(RULES[4], False, ["找不到「## 5. 执行层映射」"])
    block = re.split(r"^## ", block[1], maxsplit=1, flags=re.M)[0]
    declared = set()
    for line in block.splitlines():
        m = re.match(r"^\|\s*(N\d+)\s*\|\s*([^|]+?)\s*\|", line)
        if m:
            declared.add(m.group(1))
    actual = {r["id"] for r in RULES}
    problems = []
    if actual - declared:
        problems.append(f"代码有、制度无：{sorted(actual - declared)}")
    if declared - actual:
        problems.append(f"制度有、代码无：{sorted(declared - actual)}")
    return Result(RULES[4], not problems, [f"{len(declared)} 条规则已声明"] + problems)


# ---------------------------------------------------------------- 主流程
def run(root: str) -> dict:
    checks = [check_links, check_evidence, check_logs, check_state, check_mapping]
    results = [fn(root) for fn in checks]
    articles = {article_of(r.rule["clause"]) for r in results}
    return {
        "version": VERSION,
        "repo": os.path.abspath(root),
        "results": [
            {
                "id": r.rule["id"],
                "name": r.rule["name"],
                "clause": r.rule["clause"],
                "ok": r.ok,
                "detail": r.detail,
            }
            for r in results
        ],
        "passed": sum(1 for r in results if r.ok),
        "total": len(results),
        "coverage": f"{len(articles)}/{len(ARTICLE_ORDER)}",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="NOMOS 制度检查器")
    parser.add_argument("--repo", default=".", help="仓库根目录")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args(argv)

    root = os.path.abspath(args.repo)
    if not os.path.isdir(root):
        print(f"不是目录：{root}", file=sys.stderr)
        return 2
    report = run(root)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"NOMOS v{report['version']} · 检查报告")
        print(f"repo: {report['repo']}")
        print("─" * 64)
        for item in report["results"]:
            flag = "PASS" if item["ok"] else "FAIL"
            print(f"{flag}  {item['id']} {item['name']:<8} ← {item['clause']}")
            for line in item["detail"]:
                print(f"      {line}")
        print("─" * 64)
        print(f"结果 {report['passed']}/{report['total']} 通过 · 条款覆盖 {report['coverage']}")

    return 0 if report["passed"] == report["total"] else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # 检查器自身故障必须与规则失败区分
        print(f"检查器错误：{exc}", file=sys.stderr)
        sys.exit(2)
