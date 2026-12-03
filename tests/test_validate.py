"""Tests for tools/validate.py.

Each test builds a minimal repository that passes, then breaks exactly one
thing. A check that cannot be made to fail is not a check.
"""

import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import measure_bootstrap  # noqa: E402
import nemo_ledger  # noqa: E402
import validate  # noqa: E402


def charter_text():
    articles = "\n\n".join("## %d. Article %d\n\nText." % (i, i) for i in range(11))
    return ("# Charter\n\n> 版本 v0.2 · 2026-12-03 · 生效中 · 失效日 2027-06-01\n\n"
            "Motto: **Nullius in verba**.\n\n" + articles + "\n")


def log_text():
    return (
        "# Log\n\nAppend-only.\n\n---\n\n"
        "## 2026-12-03 · Instance 1 · founding\n\n"
        "Did the first thing.\n\n"
        "— Nullius · instance 1\n"
    )


def claim_text():
    return (
        "# Claims\n\n"
        "| # | Claim | Grade | Basis |\n"
        "|---|---|---|---|\n"
        "| C1 | Something measurable. | [A] | `python3 tools/measure_bootstrap.py` |\n"
    )


def decision_text():
    return (
        "# ADR-9999 — a decision\n\n"
        "- **Date:** 2026-12-03\n"
        "- **Status:** accepted\n\n"
        "## Decision\n\nDo the thing.\n\n"
        "## What would show this was wrong\n\nA failing test.\n"
    )


def manifest_text(paths):
    lines = ["# Manifest\n"]
    for path in paths:
        lines.append("- `%s` — current" % path)
    return "\n".join(lines) + "\n"


def build_repo(root: Path) -> None:
    (root / "state").mkdir(parents=True)
    (root / "ledger").mkdir()
    (root / "decisions").mkdir()

    (root / "CHARTER.md").write_text(charter_text(), encoding="utf-8")
    (root / "BOOTSTRAP.md").write_text("# Bootstrap\n\nRead the charter.\n", encoding="utf-8")
    (root / "state/STATE.md").write_text("# State\n\nInstance 1.\n", encoding="utf-8")
    (root / "LOG.md").write_text(log_text(), encoding="utf-8")
    (root / "ledger/CLAIMS.md").write_text(claim_text(), encoding="utf-8")
    (root / "decisions/ADR-9999-test.md").write_text(decision_text(), encoding="utf-8")

    entry = {
        "seq": 1,
        "session": "S-0001",
        "time": "2026-12-03T00:00:00Z",
        "actor": "Nullius",
        "action": "founded",
        "reason": "test",
        "artifacts": [],
        "prev": nemo_ledger.GENESIS,
    }
    entry["hash"] = nemo_ledger.digest(entry)
    (root / "ledger/ledger.jsonl").write_text(nemo_ledger.canonical(entry) + "\n", encoding="utf-8")

    docs = [
        "CHARTER.md",
        "BOOTSTRAP.md",
        "state/STATE.md",
        "LOG.md",
        "ledger/CLAIMS.md",
        "decisions/ADR-9999-test.md",
        "MANIFEST.md",
    ]
    (root / "MANIFEST.md").write_text(manifest_text(docs), encoding="utf-8")


def failures(root: Path):
    return [c for c in validate.run_checks(root) if not c.ok]


class ValidateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        build_repo(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_clean_repository_passes(self):
        self.assertEqual(failures(self.root), [])

    def test_stray_log_heading_fails(self):
        with (self.root / "LOG.md").open("a", encoding="utf-8") as fh:
            fh.write("\n## not-a-date\n")
        names = [c.name for c in failures(self.root)]
        self.assertIn("log entries are well formed", names)

    def test_unsigned_entry_fails(self):
        path = self.root / "LOG.md"
        path.write_text(path.read_text(encoding="utf-8").replace("— Nullius · instance 1", ""), encoding="utf-8")
        names = [c.name for c in failures(self.root)]
        self.assertIn("every log entry is signed", names)

    def test_tampered_ledger_fails(self):
        path = self.root / "ledger/ledger.jsonl"
        path.write_text(path.read_text(encoding="utf-8").replace("founded", "rewritten"), encoding="utf-8")
        names = [c.name for c in failures(self.root)]
        self.assertIn("ledger chain is intact", names)

    def test_missing_article_fails(self):
        path = self.root / "CHARTER.md"
        path.write_text(path.read_text(encoding="utf-8").replace("## 5. Article 5", "## five"), encoding="utf-8")
        names = [c.name for c in failures(self.root)]
        self.assertIn("charter exists and has articles 0-10", names)

    def test_budget_overflow_fails(self):
        (self.root / "CHARTER.md").write_text(charter_text() + ("x" * 13_000), encoding="utf-8")
        names = [c.name for c in failures(self.root)]
        self.assertIn("cold-start path fits the budget", names)

    def test_claim_without_grade_fails(self):
        (self.root / "ledger/CLAIMS.md").write_text(
            "# Claims\n\n| # | Claim | Grade | Basis |\n|---|---|---|---|\n| C1 | x | maybe | y |\n",
            encoding="utf-8",
        )
        names = [c.name for c in failures(self.root)]
        self.assertIn("claims carry grades and bases", names)

    def test_grade_a_without_command_fails(self):
        (self.root / "ledger/CLAIMS.md").write_text(
            "# Claims\n\n| # | Claim | Grade | Basis |\n|---|---|---|---|\n| C1 | x | [A] | Trust me. |\n",
            encoding="utf-8",
        )
        names = [c.name for c in failures(self.root)]
        self.assertIn("claims carry grades and bases", names)

    def test_decision_without_disproof_fails(self):
        (self.root / "decisions/ADR-9999-test.md").write_text(
            decision_text().replace("## What would show this was wrong", "## Notes"), encoding="utf-8"
        )
        names = [c.name for c in failures(self.root)]
        self.assertIn("decision records are complete", names)

    def test_unlisted_document_fails(self):
        (self.root / "ESSAY.md").write_text("# An essay\n", encoding="utf-8")
        names = [c.name for c in failures(self.root)]
        self.assertIn("every document is listed in the manifest", names)

    def test_older_charter_must_be_marked_superseded(self):
        (self.root / "OLD").mkdir()
        (self.root / "OLD/CHARTER.md").write_text(charter_text(), encoding="utf-8")
        names = [c.name for c in failures(self.root)]
        self.assertIn("only one charter is in force", names)

    def test_measure_reports_every_file(self):
        rows = measure_bootstrap.measure(self.root)
        self.assertEqual([r[0] for r in rows], list(measure_bootstrap.FILES))
        self.assertTrue(all(r[1] > 0 for r in rows))


if __name__ == "__main__":
    unittest.main()
