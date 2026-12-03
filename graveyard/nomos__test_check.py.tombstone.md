# 碑 · nomos/test_check.py

path: nomos/test_check.py
sha256: 62acd29167167a46d3501402e8e5b07b6a7d6157bd33dce8152073c95dc9fcad
bytes: 4752
lines: 172
deleted_in: db4e486
deleted_at: 2026-12-03 09:36:21 +0800
reason: 随 check.py 一并撤下自测；同上
by: 乌有先生
restore: git show db4e486^:nomos/test_check.py > nomos/test_check.py

## 原文（前 24 行）

```text
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""nomos/test_check.py — 检查器自己的七个用例。

原则：每条规则至少有一个「注入了该缺陷就必须失败」的用例，
否则无法证明这条规则在工作（而不是永远返回 PASS）。

运行：
    python3 nomos/test_check.py
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK = os.path.join(HERE, "check.py")

```

> 全文不在碑上。碑只证明「它存在过、长什么样、怎么取回」。
