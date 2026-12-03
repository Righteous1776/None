"""preflight.report() 的判定测试 —— 纯函数，不碰 git。"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import preflight  # noqa: E402


class TestReport(unittest.TestCase):
    def test_synced_clean_is_ok(self):
        body, code = preflight.report(0, 0, [], [], [], "origin/main")
        self.assertEqual(code, 0)
        self.assertIn("可以写", body)

    def test_behind_blocks(self):
        body, code = preflight.report(2, 0, ["README.md"], [], [], "origin/main")
        self.assertEqual(code, 1)
        self.assertIn("先别写", body)

    def test_target_changed_blocks(self):
        body, code = preflight.report(1, 0, ["CHARTER.md"], [], ["CHARTER.md"], "origin/main")
        self.assertEqual(code, 1)
        self.assertIn("已变", body)

    def test_dirty_tree_blocks(self):
        _, code = preflight.report(0, 0, [], ["STATE.md"], [], "origin/main")
        self.assertEqual(code, 1)

    def test_ahead_only_is_ok(self):
        _, code = preflight.report(0, 1, [], [], [], "origin/main")
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
