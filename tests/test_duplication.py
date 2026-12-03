"""Tests for tools/duplication.py.

Each test builds a tiny corpus that differs in exactly one property.
A metric that cannot be made to move is not a metric.
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import duplication  # noqa: E402

PARA = "这是一个足够长的段落，用来测试重复检测是否会把同一段文字算作重复内容。" * 2
OTHER = "这是一段完全不同的文字，它在另一份文件里出现，但内容和上一段没有任何关系。" * 2


def corpus(files: dict[str, str]) -> Path:
    root = Path(tempfile.mkdtemp(prefix="duplication-test-"))
    for name, text in files.items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    return root


class ParagraphTest(unittest.TestCase):
    def test_shared_paragraph_is_counted(self):
        root = corpus({"a.md": PARA, "b.md": PARA})
        data = duplication.measure(root)
        self.assertEqual(data["duplicated_keys"], 1)
        self.assertGreater(data["ratio"], 0)

    def test_distinct_paragraphs_score_zero(self):
        root = corpus({"a.md": PARA, "b.md": OTHER})
        data = duplication.measure(root)
        self.assertEqual(data["duplicated_instances"], 0)
        self.assertEqual(data["ratio"], 0.0)

    def test_short_paragraphs_are_ignored(self):
        root = corpus({"a.md": "太短。", "b.md": "太短。"})
        data = duplication.measure(root)
        self.assertEqual(data["paragraphs"], 0)

    def test_exclude_prefix_removes_files(self):
        root = corpus({"a.md": PARA, "sub/b.md": PARA})
        self.assertEqual(duplication.measure(root)["duplicated_keys"], 1)
        self.assertEqual(duplication.measure(root, ("sub/",))["duplicated_keys"], 0)

    def test_code_blocks_are_stripped(self):
        code = "```python\n" + "x = 1\n" * 40 + "```"
        root = corpus({"a.md": code, "b.md": code})
        data = duplication.measure(root)
        self.assertEqual(data["paragraphs"], 0)


class PairTest(unittest.TestCase):
    def test_near_copy_scores_high(self):
        root = corpus({"a.md": PARA * 8, "b.md": PARA * 8 + OTHER})
        data = duplication.measure(root)
        self.assertTrue(data["pairs"], "两份近乎相同的文档应当出现在相似对里")
        self.assertGreater(data["pairs"][0]["score"], 0.9)

    def test_unrelated_docs_not_reported(self):
        root = corpus({"a.md": PARA * 8, "b.md": OTHER * 8})
        data = duplication.measure(root)
        self.assertEqual(data["pairs"], [])


class CliTest(unittest.TestCase):
    def test_max_threshold_exits_one(self):
        root = corpus({"a.md": PARA, "b.md": PARA})
        proc = subprocess.run(
            [sys.executable, str(TOOLS / "duplication.py"),
             "--root", str(root), "--max", "0.01", "--json"],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 1)
        data = json.loads(proc.stdout)
        self.assertGreater(data["ratio"], 0.01)

    def test_clean_corpus_exits_zero(self):
        root = corpus({"a.md": PARA, "b.md": OTHER})
        proc = subprocess.run(
            [sys.executable, str(TOOLS / "duplication.py"),
             "--root", str(root), "--max", "0.01", "--json"],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
