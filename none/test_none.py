#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""none 的测试。

测试的目标不是"它能工作"，而是"它什么都没干"。
其中四个用例在证明"不存在"，或证明"证明本身有效"。
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PROGRAM = os.path.join(HERE, "none.py")

# 在子进程里给目标程序装上审计钩子，记录一切写操作与网络行为。
# 必须以 -B 运行：解释器默认会把字节码写进 __pycache__，
# 那是解释器在写，不是程序在写——但审计钩子分不出来，所以两边都不许写。
AUDIT_RUNNER = r"""
import importlib.util, json, sys

sys.dont_write_bytecode = True
EVENTS = []
WRITE_CHARS = set("wax+")

def hook(event, args):
    if event == "open":
        path, mode, flags = args
        if mode and any(ch in str(mode) for ch in WRITE_CHARS):
            EVENTS.append(["open-for-write", str(path), str(mode)])
    elif event in {
        "os.remove", "os.rename", "os.mkdir", "os.rmdir",
        "os.link", "os.symlink", "os.truncate",
        "shutil.copyfile", "shutil.move",
        "socket.connect", "socket.bind", "socket.getaddrinfo",
        "subprocess.Popen", "os.system",
    }:
        EVENTS.append([event, str(args)])

sys.addaudithook(hook)

spec = importlib.util.spec_from_file_location("none_under_test", sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
code = module.main(["none"])
print(json.dumps({"exit_code": code, "events": EVENTS}))
"""


# 对照组：一个故意写文件的程序。用来证明上面的"0 次"不是钩子坏了。
CONTROL_SOURCE = """\
import sys
with open(sys.argv[1], "w", encoding="utf-8") as fh:
    fh.write("this should be caught")
"""

CONTROL_RUNNER = r"""
import json, runpy, sys

sys.dont_write_bytecode = True
EVENTS = []

def hook(event, args):
    if event == "open":
        path, mode, flags = args
        if mode and any(ch in str(mode) for ch in set("wax+")):
            EVENTS.append(["open-for-write", str(path), str(mode)])
    elif event in {
        "os.remove", "os.rename", "os.mkdir", "os.rmdir",
        "os.link", "os.symlink", "os.truncate",
        "shutil.copyfile", "shutil.move",
        "socket.connect", "socket.bind", "socket.getaddrinfo",
        "subprocess.Popen", "os.system",
    }:
        EVENTS.append([event, str(args)])

sys.addaudithook(hook)

target, out = sys.argv[1], sys.argv[2]
sys.argv = [target, out]
code = 0
try:
    runpy.run_path(target, run_name="__main__")
except SystemExit as exc:
    code = exc.code if isinstance(exc.code, int) else 0
print(json.dumps({"exit_code": code, "events": EVENTS}))
"""


def run(*args, cwd=None):
    return subprocess.run(
        [sys.executable, PROGRAM, *args], capture_output=True, text=True, cwd=cwd
    )


def snapshot(root):
    """目录的完整快照：路径、类型、大小、修改时间。"""
    seen = []
    for base, dirs, files in os.walk(root):
        for name in sorted(dirs) + sorted(files):
            full = os.path.join(base, name)
            stat = os.lstat(full)
            seen.append((os.path.relpath(full, root), stat.st_size, stat.st_mtime))
    return sorted(seen)


class TestSilence(unittest.TestCase):
    def test_exit_code_is_zero(self):
        self.assertEqual(run().returncode, 0)

    def test_stdout_is_empty(self):
        self.assertEqual(run().stdout, "")

    def test_stderr_is_empty(self):
        self.assertEqual(run().stderr, "")

    def test_leaves_no_files_behind(self):
        with tempfile.TemporaryDirectory() as tmp:
            before = snapshot(tmp)
            run(cwd=tmp)
            self.assertEqual(before, snapshot(tmp))

    def test_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            one = run(cwd=tmp)
            two = run(cwd=tmp)
        self.assertEqual(
            (one.returncode, one.stdout, one.stderr),
            (two.returncode, two.stdout, two.stderr),
        )


class TestSpeech(unittest.TestCase):
    def test_json_report(self):
        data = json.loads(run("--json").stdout)
        self.assertEqual(data["did"], "nothing")
        self.assertEqual(data["writes"], 0)
        self.assertEqual(data["network_calls"], 0)
        self.assertEqual(data["exit_code"], 0)

    def test_unknown_option_is_loud(self):
        done = run("--do-something")
        self.assertEqual(done.returncode, 2)
        self.assertEqual(done.stdout, "")
        self.assertIn("不认识", done.stderr)

    def test_self_check_passes(self):
        done = run("--check")
        self.assertEqual(done.returncode, 0)
        self.assertIn("通过", done.stdout)


class TestProvenNothing(unittest.TestCase):
    def test_no_writes_and_no_network_under_audit_hook(self):
        done = subprocess.run(
            [sys.executable, "-B", "-c", AUDIT_RUNNER, PROGRAM],
            capture_output=True,
            text=True,
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        data = json.loads(done.stdout.strip().splitlines()[-1])
        self.assertEqual(data["exit_code"], 0)
        self.assertEqual(data["events"], [], "它做了不该做的事：%s" % data["events"])

    def test_detector_catches_a_control(self):
        """对照组：故意写文件的程序必须被抓到，否则"0 次"只是钩子坏了。"""
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "control.py")
            output = os.path.join(tmp, "written.txt")
            with open(target, "w", encoding="utf-8") as fh:
                fh.write(CONTROL_SOURCE)
            done = subprocess.run(
                [sys.executable, "-B", "-c", CONTROL_RUNNER, target, output],
                capture_output=True,
                text=True,
            )
            self.assertEqual(done.returncode, 0, done.stderr)
            data = json.loads(done.stdout.strip().splitlines()[-1])
            self.assertNotEqual(
                data["events"], [], "检测器漏掉了一次真实写入：上面那条'0 次'的结论是假的"
            )
            self.assertTrue(os.path.exists(output))


if __name__ == "__main__":
    unittest.main(verbosity=2)
