import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wakeup  # noqa: E402


def run(argv):
    """Call the CLI, swallow stdout, return (exit code, output)."""
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = wakeup.main(argv)
    return code, buffer.getvalue()


class CostTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "a.md").write_text("abcd", encoding="utf-8")
        (self.root / "b.md").write_text("中文", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_character_and_byte_counts(self):
        rows = wakeup.measure(self.root, ["a.md", "b.md"])
        self.assertEqual(rows[0]["chars"], 4)
        self.assertEqual(rows[0]["bytes"], 4)
        self.assertEqual(rows[1]["chars"], 2)
        self.assertEqual(rows[1]["bytes"], 6)

    def test_token_estimate(self):
        self.assertEqual(wakeup.tokens("abcd"), 1)
        self.assertEqual(wakeup.tokens("中" * 10), 6)

    def test_over_budget_exits_one(self):
        code, out = run(["cost", "--path", "a.md,b.md", "--budget", "5", "--root", str(self.root)])
        self.assertEqual(code, 1)
        self.assertIn("over budget", out)

    def test_within_budget_exits_zero(self):
        code, out = run(["cost", "--path", "a.md", "--budget", "50", "--root", str(self.root)])
        self.assertEqual(code, 0)
        self.assertIn("within budget", out)

    def test_missing_file_is_an_argument_error(self):
        code, out = run(["cost", "--path", "nope.md", "--root", str(self.root)])
        self.assertEqual(code, 2)
        self.assertIn("missing file", out)


BANK = {
    "pass_mark": 0.5,
    "source_set": ["spec.md"],
    "questions": [
        {
            "prompt": "What is the target temperature?",
            "groups": [["92"]],
            "model_answer": "92 degrees.",
        },
        {
            "prompt": "What must the cutoff do?",
            "groups": [["latch"]],
            "model_answer": "It must latch.",
        },
    ],
}


class ExamTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "spec.md").write_text("The target is 92 degrees and the cutoff must latch.",
                                           encoding="utf-8")
        self.bank = self.root / "bank.json"
        self.bank.write_text(json.dumps(BANK), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def exam(self, *extra):
        return run(["exam", "--bank", str(self.bank), "--root", str(self.root), *extra])

    def test_verify_passes_when_answerable(self):
        code, out = self.exam("--verify")
        self.assertEqual(code, 0)
        self.assertIn("all 2 questions are answerable", out)

    def test_verify_fails_when_not_answerable(self):
        bank = json.loads(self.bank.read_text(encoding="utf-8"))
        bank["questions"][0]["groups"] = [["not-in-the-spec"]]
        self.bank.write_text(json.dumps(bank), encoding="utf-8")
        code, out = self.exam("--verify")
        self.assertEqual(code, 1)
        self.assertIn("cannot be answered", out)

    def test_selftest_passes(self):
        code, out = self.exam("--selftest")
        self.assertEqual(code, 0)
        self.assertIn("perfect sheet -> 100%", out)
        self.assertIn("empty sheet -> 0%", out)

    def test_empty_sheet_fails(self):
        sheet = self.root / "answers.txt"
        sheet.write_text("Q1:\nQ2:\n", encoding="utf-8")
        code, out = self.exam("--score", str(sheet))
        self.assertEqual(code, 1)
        self.assertIn("no answer", out)

    def test_perfect_sheet_passes_and_logs(self):
        sheet = self.root / "answers.txt"
        sheet.write_text("Q1: 92\nQ2: latch\n", encoding="utf-8")
        log = self.root / "scores.jsonl"
        code, out = self.exam("--score", str(sheet), "--log", str(log))
        self.assertEqual(code, 0)
        self.assertIn("100%", out)
        entry = json.loads(log.read_text(encoding="utf-8").strip())
        self.assertEqual(entry["score"], 2)

    def test_sheet_prints_questions_without_answers(self):
        code, out = self.exam("--sheet")
        self.assertEqual(code, 0)
        self.assertIn("target temperature", out)
        self.assertNotIn("92 degrees.", out)

    def test_matching_is_token_wise_not_substring(self):
        self.assertTrue(wakeup.hit(["tea"], "Tea, not pasta."))
        self.assertFalse(wakeup.hit(["tea"], "the LED is steady while holding"))
        self.assertTrue(wakeup.hit(["92"], "the limit is **92 °C**"))
        self.assertTrue(wakeup.hit(["锁存"], "必须锁存"))

    def test_parse_sheet_joins_continuation_lines(self):
        answers = wakeup.parse_sheet("Q1: 92 degrees\nand more\nQ2: latch")
        self.assertEqual(answers[1], "92 degrees and more")
        self.assertEqual(answers[2], "latch")



class AblationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "spec.md").write_text(
            "# Spec\n\n1. The limit is 92.\n2. The cutoff must latch.\n", encoding="utf-8")
        bank = {
            "pass_mark": 0.5,
            "source_set": ["spec.md"],
            "questions": [
                {"prompt": "limit?", "groups": [["92"]], "model_answer": "92."},
                {"prompt": "cutoff?", "groups": [["latch"]], "model_answer": "latch."},
            ],
        }
        self.bank = self.root / "bank.json"
        self.bank.write_text(json.dumps(bank), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def ablate(self):
        return run(["ablate", "--bank", str(self.bank), "--root", str(self.root)])

    def test_each_question_dies_with_its_unit(self):
        code, out = self.ablate()
        self.assertEqual(code, 0)
        self.assertIn("every question is load-bearing", out)
        self.assertNotIn("SURVIVOR", out)

    def test_survivor_fails_the_check(self):
        bank = json.loads(self.bank.read_text(encoding="utf-8"))
        bank["questions"].append(
            {"prompt": "always?", "groups": [["latch"]], "model_answer": "latch."})
        bank["questions"].append(
            {"prompt": "word in both units?", "groups": [["the"]], "model_answer": "the."})
        self.bank.write_text(json.dumps(bank), encoding="utf-8")
        code, out = self.ablate()
        self.assertEqual(code, 1)
        self.assertIn("SURVIVOR", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
