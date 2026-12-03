"""Tests for tools/claims.py.

The instrument's whole point is that a grade [A] claim either runs or does not.
Each test builds a small repository with a CLAIMS table and a script whose exit
code is known in advance.
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import claims  # noqa: E402


OK_SCRIPT = "import sys\nsys.exit(0)\n"
FAIL_SCRIPT = "import sys\nsys.exit(3)\n"


class ClaimsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "tools").mkdir()
        (self.root / "tools" / "ok.py").write_text(OK_SCRIPT, encoding="utf-8")
        (self.root / "tools" / "fail.py").write_text(FAIL_SCRIPT, encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def write_claims(self, body):
        (self.root / "CLAIMS.md").write_text(body, encoding="utf-8")

    def test_parses_only_the_main_table(self):
        self.write_claims(
            "# Claims\n\n"
            "| # | Claim | Grade | Basis |\n"
            "|---|---|---|---|\n"
            "| C1 | Something true. | [A] | `python3 tools/ok.py` |\n"
            "| C2 | Something believed. | [D] | no basis |\n"
            "\n"
            "## Corrections\n\n"
            "| # | Then | Now | Evidence |\n"
            "|---|---|---|---|\n"
            "| C1 | [A] | [A] restored | rerun |\n"
        )
        rows = claims.parse_claims((self.root / "CLAIMS.md").read_text(encoding="utf-8"))
        self.assertEqual([row["id"] for row in rows], ["C1"])

    def test_passing_command_is_reported(self):
        self.write_claims(
            "| # | Claim | Grade | Basis |\n|---|---|---|---|\n"
            "| C1 | Runs. | [A] | `python3 tools/ok.py` |\n"
        )
        results = claims.check_file(self.root, self.root / "CLAIMS.md", timeout=30)
        self.assertEqual(results[0]["status"], "pass")

    def test_failing_command_is_reported(self):
        self.write_claims(
            "| # | Claim | Grade | Basis |\n|---|---|---|---|\n"
            "| C2 | Does not run. | [A] | `python3 tools/fail.py` |\n"
        )
        results = claims.check_file(self.root, self.root / "CLAIMS.md", timeout=30)
        self.assertEqual(results[0]["status"], "fail")
        self.assertIn("3", results[0]["detail"])

    def test_missing_script_is_reported(self):
        self.write_claims(
            "| # | Claim | Grade | Basis |\n|---|---|---|---|\n"
            "| C3 | Cited but absent. | [A] | `python3 tools/ghost.py` |\n"
        )
        results = claims.check_file(self.root, self.root / "CLAIMS.md", timeout=30)
        self.assertEqual(results[0]["status"], "missing")

    def test_shell_metacharacters_are_refused(self):
        self.write_claims(
            "| # | Claim | Grade | Basis |\n|---|---|---|---|\n"
            "| C4 | Dangerous. | [A] | `python3 tools/ok.py; rm -rf /` |\n"
        )
        results = claims.check_file(self.root, self.root / "CLAIMS.md", timeout=30)
        self.assertEqual(results[0]["status"], "unsafe")

    def test_script_outside_the_repository_is_refused(self):
        outside = Path(self.tmp.name).parent / "outside_claims_test.py"
        outside.write_text(OK_SCRIPT, encoding="utf-8")
        try:
            self.write_claims(
                "| # | Claim | Grade | Basis |\n|---|---|---|---|\n"
                "| C5 | Escapes. | [A] | `python3 ../outside_claims_test.py` |\n"
            )
            results = claims.check_file(self.root, self.root / "CLAIMS.md", timeout=30)
            self.assertEqual(results[0]["status"], "unsafe")
        finally:
            outside.unlink()

    def test_interpreter_flags_are_supported(self):
        self.write_claims(
            "| # | Claim | Grade | Basis |\n|---|---|---|---|\n"
            "| C6 | Bytecode off. | [A] | `python3 -B tools/ok.py` |\n"
        )
        results = claims.check_file(self.root, self.root / "CLAIMS.md", timeout=30)
        self.assertEqual(results[0]["status"], "pass")

    def test_believed_claims_are_not_run(self):
        self.write_claims(
            "| # | Claim | Grade | Basis |\n|---|---|---|---|\n"
            "| C7 | A guess. | [D] | `python3 tools/fail.py` |\n"
        )
        results = claims.check_file(self.root, self.root / "CLAIMS.md", timeout=30)
        self.assertEqual(results, [])

    def test_strict_exit_code(self):
        self.write_claims(
            "| # | Claim | Grade | Basis |\n|---|---|---|---|\n"
            "| C8 | Broken. | [A] | `python3 tools/fail.py` |\n"
        )
        code = claims.main(["--root", str(self.root), "--file", "CLAIMS.md", "--strict"])
        self.assertEqual(code, 1)
        code = claims.main(["--root", str(self.root), "--file", "CLAIMS.md"])
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
