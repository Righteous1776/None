"""Regression: the validator must be able to read the repository it lives in.

`check_charter` was written against the heading `## 0. Article 0`. No charter
in this repository has ever used that format; `CHARTER.md` writes
`## 第 N 条 · 标题`. The unit tests built their fixture from the same wrong
assumption, so the suite stayed green while the check reported all eleven
articles missing on the real file. A fixture can only prove that code matches
the fixture.

This test loads the actual `CHARTER.md`, so parser and document cannot drift
apart again.
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import validate  # noqa: E402


class RealCharterTest(unittest.TestCase):
    def test_the_real_charter_passes_its_own_check(self):
        result = validate.check_charter(ROOT)
        self.assertTrue(result.ok, "%s: %s" % (result.name, result.detail))

    def test_the_real_charter_has_eleven_contiguous_articles(self):
        text = (ROOT / "CHARTER.md").read_text(encoding="utf-8")
        self.assertEqual(validate._article_numbers(text), list(range(11)))


if __name__ == "__main__":
    unittest.main()
