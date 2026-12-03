"""Tests for tools/overwrite.py.

A detector that never fires is indistinguishable from a detector that works.
Each test builds a real git repository in a temp directory, commits a known
mutation, and asserts what the scanner does with it.
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import overwrite  # noqa: E402

BASE_LINES = ["第 %02d 行：这是一段足够长的内容，用来让行数超过阈值。" % i for i in range(30)]


def git(root, *args):
    subprocess.run(
        ["git", "-C", str(root), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def commit(root, message):
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", message)


class OverwriteTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        git(self.root, "init", "-q")
        git(self.root, "config", "user.email", "test@example.com")
        git(self.root, "config", "user.name", "Test")

        (self.root / "doc.md").write_text("\n".join(BASE_LINES) + "\n", encoding="utf-8")
        (self.root / "tiny.md").write_text("a\nb\nc\n", encoding="utf-8")
        commit(self.root, "base")

    def tearDown(self):
        self.tmp.cleanup()

    def test_append_is_not_an_overwrite(self):
        with (self.root / "doc.md").open("a", encoding="utf-8") as fh:
            fh.write("末尾追加一行。\n")
        commit(self.root, "append")
        findings = overwrite.scan(self.root, "HEAD")
        self.assertEqual([f for f in findings if f["path"] == "doc.md"], [])

    def test_rewrite_is_flagged(self):
        (self.root / "doc.md").write_text(
            "\n".join("完全不同的第 %02d 行。" % i for i in range(30)) + "\n",
            encoding="utf-8",
        )
        commit(self.root, "rewrite")
        findings = overwrite.scan(self.root, "HEAD")
        paths = [f["path"] for f in findings]
        self.assertIn("doc.md", paths)
        item = next(f for f in findings if f["path"] == "doc.md")
        self.assertLess(item["similarity"], 0.5)
        self.assertEqual(item["before"], 30)

    def test_short_files_are_ignored(self):
        (self.root / "tiny.md").write_text("完全不同\n的三行\n内容\n", encoding="utf-8")
        commit(self.root, "rewrite tiny")
        findings = overwrite.scan(self.root, "HEAD")
        self.assertEqual([f for f in findings if f["path"] == "tiny.md"], [])

    def test_threshold_controls_sensitivity(self):
        # 改掉一半：相似度约 0.5，收紧阈值才应命中
        mixed = BASE_LINES[:15] + ["全新的第 %02d 行。" % i for i in range(15)]
        (self.root / "doc.md").write_text("\n".join(mixed) + "\n", encoding="utf-8")
        commit(self.root, "half")

        loose = overwrite.scan(self.root, "HEAD", threshold=0.2)
        tight = overwrite.scan(self.root, "HEAD", threshold=0.8)
        self.assertEqual([f for f in loose if f["path"] == "doc.md"], [])
        self.assertTrue([f for f in tight if f["path"] == "doc.md"])

    def test_move_stub_is_not_a_rewrite(self):
        stub = (
            "# Moved\n\n"
            "This file now lives at [`NIL/doc.md`](NIL/doc.md).\n\n"
            "It was relocated on 2026-12-03.\n"
        )
        (self.root / "doc.md").write_text(stub, encoding="utf-8")
        commit(self.root, "move")
        findings = overwrite.scan(self.root, "HEAD")
        item = next(f for f in findings if f["path"] == "doc.md")
        self.assertEqual(item["kind"], "move")
        self.assertEqual(overwrite.scan(self.root, "HEAD", kind="rewrite"), [])

    def test_record_shape(self):
        (self.root / "doc.md").write_text("\n".join("x%d" % i for i in range(30)) + "\n", encoding="utf-8")
        commit(self.root, "rewrite")
        findings = overwrite.scan(self.root, "HEAD")
        item = next(f for f in findings if f["path"] == "doc.md")
        for key in ("commit", "when", "who", "path", "kind", "before", "after", "similarity"):
            self.assertIn(key, item)
        self.assertEqual(len(item["commit"]), 7)

    def test_scope_limits_the_scan(self):
        (self.root / "doc.md").write_text("\n".join("y%d" % i for i in range(30)) + "\n", encoding="utf-8")
        commit(self.root, "rewrite one")
        (self.root / "other.md").write_text("\n".join("z%d" % i for i in range(30)) + "\n", encoding="utf-8")
        commit(self.root, "add other")
        (self.root / "other.md").write_text("\n".join("w%d" % i for i in range(30)) + "\n", encoding="utf-8")
        commit(self.root, "rewrite other")

        only_doc = overwrite.scan(self.root, "HEAD", path_filter="doc.md")
        self.assertTrue(all(f["path"] == "doc.md" for f in only_doc))


if __name__ == "__main__":
    unittest.main()
