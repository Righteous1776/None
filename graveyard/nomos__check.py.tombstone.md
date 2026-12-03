# 碑 · nomos/check.py

path: nomos/check.py
sha256: 4c7f4192e37f951cdbf04852733254e790dd6a8131568b32d9877df681770a16
bytes: 12536
lines: 317
deleted_in: d98f419
deleted_at: 2026-12-03 09:36:09 +0800
reason: 检查器失效，已由 tools/validate.py 接管；撤下理由与证据见 NOMOS/README.md
by: 乌有先生
restore: git show d98f419^:nomos/check.py > nomos/check.py

## 原文（前 24 行）

```text
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""nomos/check.py — 把宪章编译成检查。

设计约束：
  1. 只用标准库（CI 上零安装）。
  2. 每条规则必须引用一条宪章条款；没有条款依据的规则不许存在（GOVERNANCE §5）。
  3. 任何一条不通过，进程返回非零——让制度在 CI 里说话，而不是在 README 里。

用法：
    python3 nomos/check.py [--repo PATH] [--json]
退出码：
    0 = 全部通过；1 = 有规则失败；2 = 检查器自身错误
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.parse
```

> 全文不在碑上。碑只证明「它存在过、长什么样、怎么取回」。
