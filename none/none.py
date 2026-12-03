#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""none —— 一个什么都不做的程序，而且可以被证明。

用法:
    none            静默成功：退出码 0，不输出，不写入
    none --explain  解释为什么"什么都不做"是正确的工作量
    none --json     输出机器可读的自述
    none --check    自我验证：在临时目录里再跑一遍自己，确认无痕
    none --version  版本号
    none --help     本帮助

退出码:
    0  成功（什么都没发生）
    1  自检失败（发生了不该发生的事）
    2  参数错误（这个它还是做得到）
"""

import json
import os
import subprocess
import sys
import tempfile

NAME = "none"
VERSION = "0.1.0"

EXPLAIN = """\
none 什么都没做。

这是它的全部功能，也是它唯一可能出错的地方。

一个不做事的程序，其正确性可以被完整证明：没有输入、没有状态、没有副作用，
因此没有失败路径。这在软件里很罕见——绝大多数 bug 都来自"顺手多做了一点"。

它的用途是占位。在脚本、Makefile、CI 里，有时你需要一个"成功且无操作"的动作。
多数项目写 `true`；`none` 的区别是，它把"我什么都没做"写下来，并且允许任何人检查这句话。
"""


def report():
    """程序对自身的陈述。它只陈述，不改写任何状态。"""
    return {
        "program": NAME,
        "version": VERSION,
        "did": "nothing",
        "writes": 0,
        "network_calls": 0,
        "stdout_bytes": 0,
        "exit_code": 0,
    }


def self_check():
    """在临时目录里运行一个自己，确认它没有留下任何痕迹。"""
    program = os.path.abspath(__file__)
    with tempfile.TemporaryDirectory() as tmp:
        before = sorted(os.listdir(tmp))
        done = subprocess.run([sys.executable, program], cwd=tmp, capture_output=True)
        after = sorted(os.listdir(tmp))
    clean = (
        done.returncode == 0
        and done.stdout == b""
        and done.stderr == b""
        and before == after
    )
    if clean:
        sys.stdout.write("%s 自检通过：什么都没做，也什么都没留下\n" % NAME)
        return 0
    sys.stdout.write("%s 自检失败：它做了点什么\n" % NAME)
    return 1


def main(argv):
    args = argv[1:]
    if not args:
        return 0

    option = args[0]
    if option in ("-h", "--help"):
        sys.stdout.write(__doc__)
        return 0
    if option == "--version":
        sys.stdout.write("%s %s\n" % (NAME, VERSION))
        return 0
    if option == "--explain":
        sys.stdout.write(EXPLAIN)
        return 0
    if option == "--json":
        sys.stdout.write(json.dumps(report(), ensure_ascii=False, indent=2) + "\n")
        return 0
    if option == "--check":
        return self_check()

    sys.stderr.write("%s: 不认识的参数 %r。它可以什么都不做，但不是这么做。\n" % (NAME, option))
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
