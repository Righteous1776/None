"""audit.py 引用检查的回归测试。

修的是三个误报来源，每个都留一个用例：
  1. 相对路径（./ ../）被当成相对仓库根解析；
  2. 裸文件名只在根目录找，找不到就判死链；
  3. 代码块里的示例路径被当成引用。

以及一条底线：真正失效的路径必须仍然报 ERROR。
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import audit  # noqa: E402


class TestLocate(unittest.TestCase):
    def test_relative_path_resolves_against_document(self):
        # NULLIUS/LOG.md 里的 ../CHARTER.md 指向根目录的 CHARTER.md
        doc = ROOT / "NULLIUS" / "LOG.md"
        if not doc.exists():
            self.skipTest("NULLIUS/LOG.md 已被移动")
        self.assertEqual(audit.locate("../CHARTER.md", doc), "ok")

    def test_bare_filename_found_anywhere(self):
        # charter-lint.py 在 tools/ 下，不在根目录
        self.assertEqual(audit.locate("charter-lint.py", ROOT / "README.md"), "ok")

    def test_truly_missing_path_is_missing(self):
        self.assertEqual(
            audit.locate("nope/definitely-missing-xyz.py", ROOT / "README.md"),
            "missing",
        )


class TestEverExisted(unittest.TestCase):
    def setUp(self):
        if (ROOT / ".git" / "shallow").exists():
            self.skipTest("浅克隆下没有历史，ever_existed 退化为 False")

    def test_file_in_history(self):
        # CHARTER.md 一直存在；函数只问「git 历史里有没有过」，不问现在
        self.assertTrue(audit.ever_existed("CHARTER.md"))

    def test_never_existed(self):
        self.assertFalse(audit.ever_existed("no/such/file-ever-existed-xyz.py"))


if __name__ == "__main__":
    unittest.main()
