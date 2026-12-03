#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_check_index.py — 八条测试：通过一条，每个检查各红一次，CLI 一次。"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_index  # noqa: E402


class CheckIndexTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def project(self, name: str, readme: bool = True) -> None:
        folder = self.root / name
        folder.mkdir()
        if readme:
            (folder / "README.md").write_text("# project\n", encoding="utf-8")

    def index(self, rows: list[tuple[str, str]]) -> None:
        lines = [
            "# 工程索引",
            "",
            "| 编号 | 名称 | 一句话 | 状态 |",
            "|---|---|---|---|",
        ]
        for number, name in rows:
            lines.append(f"| {number} | [{name}]({name}/) | x | 可用 |")
        (self.root / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def codes(self, problems) -> set[str]:
        return {problem.check for problem in problems}

    def test_pass(self) -> None:
        self.project("001-alpha")
        self.project("002-beta")
        self.index([("001", "001-alpha"), ("002", "002-beta")])
        dirs, entries, problems = check_index.audit(self.root)
        self.assertEqual(dirs, ["001-alpha", "002-beta"])
        self.assertEqual(len(entries), 2)
        self.assertEqual(problems, [])

    def test_missing_from_index(self) -> None:
        self.project("001-alpha")
        self.project("002-beta")
        self.index([("001", "001-alpha")])
        _, _, problems = check_index.audit(self.root)
        self.assertIn("C1", self.codes(problems))
        self.assertTrue(any("002-beta" in problem.detail for problem in problems))

    def test_index_points_nowhere(self) -> None:
        self.project("001-alpha")
        self.index([("001", "001-alpha"), ("003", "003-ghost")])
        _, _, problems = check_index.audit(self.root)
        self.assertIn("C2", self.codes(problems))
        self.assertTrue(any("003-ghost" in problem.detail for problem in problems))

    def test_duplicate_number(self) -> None:
        self.project("002-alpha")
        self.project("002-beta")
        self.index([("002", "002-alpha"), ("002", "002-beta")])
        _, _, problems = check_index.audit(self.root)
        self.assertIn("C3", self.codes(problems))
        self.assertTrue(any("002" in problem.detail for problem in problems))

    def test_missing_readme(self) -> None:
        self.project("001-alpha", readme=False)
        self.index([("001", "001-alpha")])
        _, _, problems = check_index.audit(self.root)
        self.assertIn("C4", self.codes(problems))

    def test_bad_dirname(self) -> None:
        self.project("01-short")
        self.index([("001", "01-short")])
        _, _, problems = check_index.audit(self.root)
        self.assertIn("C5", self.codes(problems))

    def test_no_index(self) -> None:
        _, _, problems = check_index.audit(self.root)
        self.assertEqual(self.codes(problems), {"C0"})

    def test_cli_json(self) -> None:
        self.project("001-alpha")
        self.index([])
        done = subprocess.run(
            [sys.executable, str(Path(check_index.__file__)), "--root", str(self.root), "--json"],
            capture_output=True, text=True,
        )
        self.assertEqual(done.returncode, 1)
        data = json.loads(done.stdout)
        self.assertEqual(data["problems"][0]["check"], "C1")


if __name__ == "__main__":
    unittest.main(verbosity=2)
