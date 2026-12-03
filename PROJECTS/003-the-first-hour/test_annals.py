#!/usr/bin/env python3
"""Tests for annals.py.

The point of these tests is not coverage. It is that at least one of them can
fail for a real reason: the parser, the classifier, and the name extractor are
all heuristics, and a silent mis-parse would produce a beautiful, wrong chart.

Run:  python3 -m unittest -v test_annals.py
"""

import os
import subprocess
import tempfile
import unittest

import annals


def git(repo, *args):
    subprocess.run(
        ["git", "-C", repo, *args],
        check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )


class ClassifierTest(unittest.TestCase):
    def test_charter_is_doctrine(self):
        self.assertEqual(annals.classify("CHARTER.md"), "doctrine")
        self.assertEqual(annals.classify("NEMO/CHARTER.md"), "doctrine")

    def test_log_is_record(self):
        self.assertEqual(annals.classify("log/0002.md"), "record")
        self.assertEqual(annals.classify("STATE.md"), "record")
        self.assertEqual(annals.classify("NEMO/STATE.md"), "record")

    def test_code_is_product(self):
        self.assertEqual(annals.classify("PROJECTS/001/audit.py"), "product")
        self.assertEqual(annals.classify("works/001.md"), "product")

    def test_front_page_is_frame(self):
        self.assertEqual(annals.classify("README.md"), "frame")
        self.assertEqual(annals.classify(".gitignore"), "frame")

    def test_dominant_prefers_doctrine(self):
        self.assertEqual(annals.dominant({"product", "doctrine"}), "doctrine")
        self.assertEqual(annals.dominant({"record", "product"}), "product")


class NameTest(unittest.TestCase):
    def commit(self, subject, body=""):
        return {"subject": subject, "body": body}

    def test_declared_name(self):
        cases = [
            ("founding: 取名 Nemo，写下七条宪章", "Nemo"),
            ("D-0001 取名 Nil 并立宪", "Nil"),
            ("identity: 空仓库有了维护者，名叫 Outis", "Outis"),
            ("audit: Nomos 接手", "Nomos"),
        ]
        for subject, expected in cases:
            self.assertEqual(annals.declared_name(self.commit(subject)), expected)

    def test_no_false_positive(self):
        self.assertIsNone(annals.declared_name(self.commit("chore: 更新链接")))
        # "Nemo" without a founding verb is the institution speaking, not a claim.
        self.assertIsNone(annals.declared_name(self.commit("docs: Nemo 的目录说明")))


class EndToEndTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = self.tmp.name
        git(self.repo, "init", "-q")
        git(self.repo, "config", "user.email", "test@example.com")
        git(self.repo, "config", "user.name", "Test")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, path, text="x"):
        full = os.path.join(self.repo, path)
        if os.path.dirname(full):
            os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as fh:
            fh.write(text)

    def commit(self, message):
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", message)

    def test_parses_every_commit_and_classifies(self):
        self.write("README.md", "hello\n")
        self.commit("Initial commit")

        self.write("CHARTER.md", "rules\n")
        self.write("tool.py", "print(1)\n")
        self.commit("founding: 取名 Nemo，写下七条宪章")

        self.write("log/0001.md", "log\n")
        self.commit("record: first log")

        self.write("works/001.md", "essay\n")
        self.commit("works: first essay")

        out = tempfile.mkdtemp()
        result = annals.analyse(self.repo, out)
        commits = result["commits"]

        self.assertEqual(len(commits), 4, "the parser must not drop commits")
        self.assertEqual(commits[0]["category"], "frame")
        self.assertEqual(commits[1]["category"], "doctrine")
        self.assertEqual(commits[1]["declared"], "Nemo")
        self.assertEqual(commits[2]["category"], "record")
        self.assertEqual(commits[3]["category"], "product")

        counts = result["counts"]
        self.assertIn("CHARTER.md", counts["charter_files"])
        self.assertGreater(counts["governance_to_product"], 0)
        self.assertEqual(counts["first_product_minute"] is not None, True)

    def test_timeline_csv_is_written(self):
        self.write("README.md", "hello\n")
        self.commit("Initial commit")
        self.write("x.py", "print(1)\n")
        self.commit("code")

        out = tempfile.mkdtemp()
        result = annals.analyse(self.repo, out)
        csv_path = os.path.join(out, "timeline.csv")
        annals.write_csv(result["commits"], csv_path)
        with open(csv_path, encoding="utf-8") as fh:
            rows = fh.read().strip().splitlines()
        self.assertEqual(len(rows), 3)  # header + 2 commits
        self.assertIn("declared_identity", rows[0])


if __name__ == "__main__":
    unittest.main()
