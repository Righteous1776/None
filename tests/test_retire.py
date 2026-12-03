#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""retire 的用例：四条，都能红。

前三条钉在真实仓库上——这套工具的存在理由就是这棵树真的退役过检查项，
用夹具测它等于测一个假想。
"""

from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import retire  # noqa: E402


class TestSlug(unittest.TestCase):
    def test_slug_is_filename_safe(self):
        self.assertEqual(retire.slug("only one charter is in force"), "only-one-charter-is-in-force")
        self.assertEqual(retire.slug("a  b!!c"), "a-b-c")
        self.assertEqual(retire.slug("!!!"), "unnamed")


class TestRealTree(unittest.TestCase):
    def test_retired_checks_are_not_current(self):
        retired = retire.retired_checks()
        alive = retire.current_checks()
        self.assertIn("only one charter is in force", retired)
        self.assertNotIn("only one charter is in force", alive)
        self.assertNotIn("every document is listed in the manifest", alive)

    def test_every_retired_check_has_a_stone(self):
        missing = set(retire.retired_checks()) - set(retire.registry())
        self.assertEqual(missing, set())

    def test_registry_stones_point_at_a_real_retirement(self):
        retired = retire.retired_checks()
        for name, fields in retire.registry().items():
            self.assertIn(name, retired, "碑上没有对应退役：%s" % name)
            self.assertTrue(fields.get("retired_in"), "碑缺 retired_in：%s" % name)


if __name__ == "__main__":
    unittest.main()
