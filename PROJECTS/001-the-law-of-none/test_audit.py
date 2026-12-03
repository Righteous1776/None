#!/usr/bin/env python3
"""audit.py 的测试。只用 unittest，不拉任何第三方测试框架。"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

AUDIT = Path(__file__).with_name("audit.py")


def run(files: dict[str, str], *extra: str) -> tuple[subprocess.CompletedProcess, dict | None]:
    """把源码写进临时目录，跑一次 CLI，返回 (进程结果, JSON)。"""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name, source in files.items():
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(source, encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(AUDIT), str(root), "--json", *extra],
            capture_output=True,
            text=True,
            cwd=tmp,
        )
    payload = json.loads(proc.stdout) if proc.stdout.strip() else None
    return proc, payload


class ClassificationTests(unittest.TestCase):
    def test_stdlib_is_clean(self) -> None:
        proc, data = run({"a.py": "import os\nimport json\nfrom pathlib import Path\n"})
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(data["counts"]["stdlib"], 3)  # os, json, pathlib
        self.assertEqual(data["verdict"], "clean")

    def test_third_party_is_failure(self) -> None:
        proc, data = run({"a.py": "import requests\n"})
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(data["verdict"], "fail")
        self.assertEqual(data["violations"][0]["root"], "requests")

    def test_allow_list_downgrades_to_declared(self) -> None:
        proc, data = run({"a.py": "import requests\n"}, "--allow", "requests")
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(data["verdict"], "clean-with-declarations")
        self.assertEqual(len(data["declared"]), 1)
        self.assertEqual(data["violations"], [])

    def test_dotted_import_uses_root(self) -> None:
        proc, data = run({"a.py": "import google.cloud.storage\n"})
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(data["violations"][0]["root"], "google")

    def test_local_package_and_relative(self) -> None:
        proc, data = run(
            {
                "pkg/__init__.py": "",
                "pkg/mod.py": "from pkg import core\nfrom . import helper\n",
            }
        )
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(data["counts"]["local"], 2)

    def test_try_except_importerror_is_optional(self) -> None:
        proc, data = run(
            {"a.py": "try:\n    import ujson\nexcept ImportError:\n    ujson = None\n"}
        )
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(data["optional"], 1)
        self.assertEqual(data["violations"], [])

    def test_type_checking_is_optional(self) -> None:
        proc, data = run(
            {
                "a.py": (
                    "from typing import TYPE_CHECKING\n"
                    "if TYPE_CHECKING:\n"
                    "    import pandas\n"
                )
            }
        )
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(data["optional"], 1)

    def test_syntax_error_exits_2(self) -> None:
        proc, data = run({"a.py": "def broken(:\n"})
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(len(data["errors"]), 1)

    def test_json_shape(self) -> None:
        _, data = run({"a.py": "import os\n"})
        for key in ("tool", "version", "files", "references", "counts",
                    "optional", "declared", "violations", "errors", "verdict"):
            self.assertIn(key, data)
        self.assertEqual(data["files"], 1)


class SelfAuditTest(unittest.TestCase):
    def test_project_audits_itself_clean(self) -> None:
        """本工程必须通过自己的审计。"""
        proc = subprocess.run(
            [sys.executable, str(AUDIT), str(AUDIT.parent), "--json"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["counts"]["third-party"], 0)
        self.assertEqual(data["verdict"], "clean")


if __name__ == "__main__":
    unittest.main(verbosity=2)
