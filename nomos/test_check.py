#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""nomos/test_check.py — 检查器自己的七个用例。

原则：每条规则至少有一个「注入了该缺陷就必须失败」的用例，
否则无法证明这条规则在工作（而不是永远返回 PASS）。

运行：
    python3 nomos/test_check.py
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK = os.path.join(HERE, "check.py")

README = "# R\n\n[CHARTER](CHARTER.md)\n"
CHARTER = "# 宪章\n\n> 版本 v0.1 · 2026-12-03 · 生效中\n"
EFFECTS = """# 效果

| 指标 | 值 | 证据等级 | 证据 |
|---|---|---|---|
| 死链数 | 0 | E1 | `cmd:python3 nomos/check.py` |
| 文件存在 | 1 | E1 | `file:README.md` |
"""
GOVERNANCE = """# 治理

## 5. 执行层映射

| 规则 | 宪章条款 | 检查什么 |
|---|---|---|
| N1 | 第七条.3 | 链接 |
| N2 | 第四条.1 | 证据 |
| N3 | 第四条.2 | 日志 |
| N4 | 第五条 | 状态 |
| N5 | 第二条.1 | 同步 |

## 6. 其他

## 8. 自由—义务台账

| 自由 | 对应义务 | 检查方式 |
|---|---|---|
| 选题 | 附实验 | 人工 |
| 增删文件 | 登记 | N1 |
| 命名 | 留痕 | 人工 |
"""
LOG = """# 日志

## 意图

- 做一件事

## 过程

- 做了

## 意外

- 没有

## 接口

- 无

## 决策改变

- D-1 · 无
"""


def state(documents: int) -> str:
    body = {
        "version": "0.2",
        "charter_version": "v0.1",
        "updated": "2026-12-03",
        "documents": documents,
        "rules": 5,
        "holder": "Nomos",
    }
    return "# STATE\n\n```json\n" + json.dumps(body, ensure_ascii=False, indent=2) + "\n```\n"


def build(root: str, overrides: dict | None = None) -> None:
    files = {
        "README.md": README,
        "CHARTER.md": CHARTER,
        "EFFECTS.md": EFFECTS,
        "GOVERNANCE.md": GOVERNANCE,
        "STATE.md": "",
        "log/2026-12-03.md": LOG,
    }
    files.update(overrides or {})
    for rel, content in files.items():
        path = os.path.join(root, rel)
        if content is None:
            if os.path.exists(path):
                os.remove(path)
            continue
        if os.path.dirname(rel):
            os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)
    docs = sum(1 for _, _, fs in os.walk(root) for f in fs if f.endswith(".md"))
    with open(os.path.join(root, "STATE.md"), "w", encoding="utf-8") as fh:
        fh.write(state(docs))


class TestNomos(unittest.TestCase):
    def setUp(self) -> None:
        self.root = tempfile.mkdtemp(prefix="nomos-test-")

    def tearDown(self) -> None:
        shutil.rmtree(self.root, ignore_errors=True)

    def run_check(self) -> tuple[int, dict]:
        proc = subprocess.run(
            [sys.executable, CHECK, "--repo", self.root, "--json"],
            capture_output=True, text=True, timeout=30,
        )
        return proc.returncode, json.loads(proc.stdout)

    def failed(self) -> set[str]:
        code, report = self.run_check()
        self.assertEqual(code, 1, "应当失败却通过了")
        return {r["id"] for r in report["results"] if not r["ok"]}

    def test_baseline_passes(self) -> None:
        build(self.root)
        code, report = self.run_check()
        self.assertEqual(code, 0, report)
        self.assertEqual(report["passed"], 5)

    def test_n1_dead_link(self) -> None:
        build(self.root, {"README.md": README + "\n[缺失](missing.md)\n"})
        self.assertEqual(self.failed(), {"N1"})

    def test_n2_bad_evidence(self) -> None:
        bad = EFFECTS + "| 结论 | 很好 | 高 | `cmd:true` |\n"
        build(self.root, {"EFFECTS.md": bad})
        self.assertEqual(self.failed(), {"N2"})

    def test_n3_missing_log_section(self) -> None:
        build(self.root, {"log/2026-12-03.md": LOG.replace("## 意外", "## 其他")})
        self.assertEqual(self.failed(), {"N3"})

    def test_n4_state_drift(self) -> None:
        build(self.root)
        with open(os.path.join(self.root, "STATE.md"), "w", encoding="utf-8") as fh:
            fh.write(state(99))
        self.assertEqual(self.failed(), {"N4"})

    def test_n4_missing_ledger(self) -> None:
        gov = GOVERNANCE.split("## 8. 自由—义务台账")[0]
        build(self.root, {"GOVERNANCE.md": gov})
        self.assertEqual(self.failed(), {"N4"})

    def test_n5_mapping_gap(self) -> None:
        build(self.root, {"GOVERNANCE.md": GOVERNANCE.replace("| N5 | 第二条.1 | 同步 |\n", "")})
        self.assertEqual(self.failed(), {"N5"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
