"""Tests for tools/blast.py.

Rule of the house: a measurement that cannot come out red is not a measurement.
Each test builds a tiny repository, then makes exactly one thing depend on the
target — or nothing at all.
"""

import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import blast  # noqa: E402


class BlastTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "a.txt").write_text("target\n", encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def test_clean_deletion(self):
        self.write("b.md", "nothing points anywhere\n")
        result = blast.measure(self.root, ["a.txt"])
        block = result["targets"][0]
        self.assertEqual(block["hard"], 0)
        self.assertEqual(block["verdict"], "可干净删除")

    def test_markdown_link_is_hard(self):
        self.write("b.md", "see [a](a.txt)\n")
        block = blast.measure(self.root, ["a.txt"])["targets"][0]
        self.assertEqual([r["kind"] for r in block["refs"]], ["link"])
        self.assertEqual(block["verdict"], "留 1 处悬空引用")

    def test_code_span_path_is_hard(self):
        self.write("b.md", "run `a.txt` first\n")
        block = blast.measure(self.root, ["a.txt"])["targets"][0]
        self.assertEqual(block["hard"], 1)
        self.assertEqual(block["refs"][0]["kind"], "path")

    def test_plain_mention_is_soft(self):
        self.write("b.md", "the file a.txt exists\n")
        block = blast.measure(self.root, ["a.txt"])["targets"][0]
        self.assertEqual(block["hard"], 0)
        self.assertEqual(block["soft"], 1)
        self.assertEqual(block["verdict"], "无断链，1 处文字提及")

    def test_strongest_kind_wins_on_one_line(self):
        self.write("b.md", "see [a](a.txt) and also a.txt\n")
        block = blast.measure(self.root, ["a.txt"])["targets"][0]
        self.assertEqual(block["hard"], 1)
        self.assertEqual(block["soft"], 0)

    def test_directory_counts_inner_files(self):
        self.write("d/f.md", "inside\n")
        self.write("other.md", "[f](d/f.md)\n")
        block = blast.measure(self.root, ["d"])["targets"][0]
        self.assertTrue(block["dir"])
        self.assertEqual(block["hard"], 1)

    def test_promise_is_measured_and_prose_is_not_a_target(self):
        self.write("a.txt", "target\n")
        self.write("b.txt", "other\n")
        self.write("owner/IDENTITY.md", "删除方式：\n\nrm -rf a.txt\n")
        self.write("map.md", "[a](a.txt) and [b](b.txt)\n")
        self.write("ledger.md", "| `rm -rf b.txt` | 12 个月无引用即归档 |\n")
        rows = blast.promises(self.root)
        self.assertEqual(len(rows), 2)
        self.assertEqual(sorted(row["targets"][0] for row in rows), ["a.txt", "b.txt"])
        for row in rows:
            self.assertEqual(len(row["targets"]), 1)
            self.assertEqual(row["hard"], 1)
            self.assertEqual(row["verdict"], "会留 1 行悬空引用")

    def test_prose_quoting_a_command_is_not_a_promise(self):
        self.write("a.txt", "target\n")
        self.write("report.md", "4. 修复假数：表格里 `rm -rf a.txt` 后面的中文不是路径。\n")
        self.assertEqual(blast.promises(self.root), [])

    def test_promise_doc_does_not_count_as_its_own_reference(self):
        self.write("owner/IDENTITY.md", "rm -rf owner\n")
        row = blast.promises(self.root)[0]
        self.assertEqual(row["hard"], 0)
        self.assertEqual(row["verdict"], "成立：可干净删除")


if __name__ == "__main__":
    unittest.main()
