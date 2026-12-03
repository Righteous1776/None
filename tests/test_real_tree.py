"""Regression: the validator must be able to read the repository it lives in.

`check_charter` was first written against `## 0. Article 0`. No charter here
has ever used that heading; `CHARTER.md` writes `## 第 N 条 · 标题`. The unit
tests built their fixture from the same wrong assumption, so the suite stayed
green while the check reported all eleven articles missing on the real file.
A fixture can only prove that code matches the fixture.

This test loads the actual `CHARTER.md`, so parser and document cannot drift
apart again without the suite going red.
"""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import validate  # noqa: E402


class RealCharterTest(unittest.TestCase):
    def test_the_real_charter_passes_its_own_check(self):
        result = validate.check_charter(ROOT)
        self.assertTrue(result.ok, "%s: %s" % (result.name, result.detail))

    def test_a_chinese_numbered_charter_is_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            articles = "\n\n".join("## 第 %d 条 · 测试\n\n正文。" % i for i in range(11))
            (root / "CHARTER.md").write_text("# 宪章\n\n" + articles + "\n", encoding="utf-8")
            self.assertTrue(validate.check_charter(root).ok)


if __name__ == "__main__":
    unittest.main()
