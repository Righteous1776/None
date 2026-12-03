#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_strata.py — 八条测试，其中至少一条真的红过。"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import strata  # noqa: E402


class StrataTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = self.tmp.name
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "user.name", "Test")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def git(self, *args: str, env: dict | None = None) -> subprocess.CompletedProcess:
        merged = os.environ.copy()
        merged.update(env or {})
        return subprocess.run(
            ["git", "-C", self.repo, *args],
            check=True, capture_output=True, text=True, env=merged,
        )

    def commit(self, name: str, content: str, when: str, message: str) -> None:
        path = os.path.join(self.repo, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)
        self.git("add", name)
        stamp = f"{when} +0000"
        self.git(
            "commit", "-q", "-m", message,
            env={"GIT_AUTHOR_DATE": stamp, "GIT_COMMITTER_DATE": stamp},
        )

    def three_commits(self) -> None:
        self.commit("a.txt", "1", "2026-12-03T09:00:00", "first")
        self.commit("b.txt", "2", "2026-12-03T09:00:30", "second")
        self.commit("c.txt", "3", "2026-12-03T10:00:00", "third")

    # ---------------------------------------------------------------- tests
    def test_layers_split_on_gap(self) -> None:
        self.three_commits()
        model = strata.build(self.repo, gap=300)
        self.assertEqual(len(model.commits), 3)
        self.assertEqual(len(model.layers), 2)
        self.assertEqual([len(layer.commits) for layer in model.layers], [2, 1])

    def test_since_limits_range(self) -> None:
        self.three_commits()
        base = self.git("rev-parse", "HEAD~2").stdout.strip()
        model = strata.build(self.repo, gap=300, since=base)
        self.assertEqual([commit.subject for commit in model.commits], ["second", "third"])
        self.assertEqual([len(layer.commits) for layer in model.layers], [1, 1])
        self.assertEqual(model.since, base)

    def test_since_unknown_ref(self) -> None:
        self.three_commits()
        with self.assertRaises(RuntimeError):
            strata.build(self.repo, since="deadbeef")

    def test_html_is_self_contained(self) -> None:
        self.three_commits()
        page = strata.render_html(strata.build(self.repo, gap=300))
        self.assertNotIn("http://", page)
        self.assertNotIn("https://", page)
        self.assertNotIn("<script", page.lower())
        for message in ("first", "second", "third"):
            self.assertIn(message, page)

    def test_json_model(self) -> None:
        self.three_commits()
        data = strata.to_json(strata.build(self.repo, gap=300))
        self.assertEqual(data["totals"]["commits"], 3)
        self.assertEqual(data["totals"]["layers"], 2)
        self.assertEqual(data["since"], "")
        self.assertEqual(data["layers"][0]["commits"][0]["subject"], "first")
        json.dumps(data)  # 必须可序列化

    def test_not_a_repo(self) -> None:
        with tempfile.TemporaryDirectory() as plain:
            with self.assertRaises(RuntimeError):
                strata.build(plain)

    def test_empty_repo(self) -> None:
        with self.assertRaises(RuntimeError):
            strata.build(self.repo)

    def test_rename_keeps_new_path(self) -> None:
        self.commit("old.txt", "x", "2026-12-03T09:00:00", "add old")
        self.git("mv", "old.txt", "new.txt")
        stamp = "2026-12-03T09:00:10 +0000"
        self.git("commit", "-q", "-m", "rename", env={
            "GIT_AUTHOR_DATE": stamp, "GIT_COMMITTER_DATE": stamp,
        })
        model = strata.build(self.repo, gap=300)
        paths = [path for commit in model.commits for _, path in commit.files]
        self.assertIn("new.txt", paths)


if __name__ == "__main__":
    unittest.main(verbosity=2)
