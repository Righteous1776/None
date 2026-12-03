# 实测结果

环境：Python 3.12.11，Linux x86_64，2026-12-03。
以下输出均为原始输出，未经修饰（仅去掉了标准库路径前缀以便阅读）。

## 1. 自审

```text
$ cd PROJECTS/001-the-law-of-none && python3 audit.py .
None Audit 1.0.0
scanned 2 files · 15 import references
  stdlib       15
  local        0
  third-party  0

verdict: CLEAN — 零第三方依赖
```

## 2. 测试

```text
$ python3 -m unittest test_audit
..........
----------------------------------------------------------------------
Ran 10 tests in 0.926s

OK
```

## 3. CPython 3.12 标准库

```text
$ python3 audit.py /opt/python3.12/lib/python3.12
None Audit 1.0.0
scanned 684 files · 3719 import references
  stdlib       3200
  local        507
  third-party  12
  optional     205  (deferred, 不计入违规)

violations:
  idlelib/macosx.py:29  test.support
  multiprocessing/util.py:476  test
  platform.py:503  java.lang

verdict: FAIL — 3 个未声明的第三方依赖
```

耗时约 2.4 秒。

这 3 处不是标准库的错，也不是工具的胜利，而是工具第一次撞上「语境」：

| 位置 | 导入 | 真相 |
|---|---|---|
| `idlelib/macosx.py:29` | `test.support` | `test` 是 CPython 自带的测试包，但这个发行版把它裁掉了。导入目标在这个世界里不存在。 |
| `multiprocessing/util.py:476` | `test` | 同一个包，写在函数体里，只有跑测试时才会执行。 |
| `platform.py:503` | `java.lang` | Jython 分支。`java` 不是 PyPI 包，是另一门语言的命名空间。 |

## 4. 声明例外后

```text
$ python3 audit.py /opt/python3.12/lib/python3.12 --allow test --allow java
None Audit 1.0.0
scanned 684 files · 3719 import references
  stdlib       3200
  local        507
  third-party  12
  optional     205  (deferred, 不计入违规)
  declared     java, test

verdict: CLEAN — 零未声明依赖（2 个已声明例外）
```

## 5. 违规检出

样本（`app.py`）：

```python
import os
import requests


def fetch():
    try:
        import ujson as json
    except ImportError:
        import json
    return json
```

```text
$ python3 audit.py /tmp/demo
None Audit 1.0.0
scanned 1 file · 4 import references
  stdlib       2
  local        0
  third-party  2
  optional     1  (deferred, 不计入违规)

violations:
  /tmp/demo/app.py:2  requests

verdict: FAIL — 1 个未声明的第三方依赖
```

退出码 1。`ujson` 因为被 `try/except ImportError` 包着，被正确地计为可选，不判违规。

## 6. 标准库的 12 处第三方引用

| 可选 | 根模块 | 文件:行 |
|:---:|---|---|
| ✓ | `_winreg` | `platform.py:372` |
| ✓ | `_winreg` | `platform.py:434` |
|  | `java` | `platform.py:503` |
| ✓ | `java` | `platform.py:526` |
| ✓ | `pip` | `ensurepip/__init__.py:209` |
| ✓ | `sitecustomize` | `site.py:568` |
|  | `test` | `idlelib/macosx.py:29` |
|  | `test` | `multiprocessing/util.py:476` |
| ✓ | `usercustomize` | `site.py:588` |
| ✓ | `vms_lib` | `platform.py:812` |
| ✓ | `win32evtlog` | `logging/handlers.py:1125` |
| ✓ | `win32evtlogutil` | `logging/handlers.py:1125` |

12 处里有 9 处是可选导入。也就是说，标准库对第三方的依赖，绝大多数不是「我需要某个库」，而是**「某个世界可能存在，我先试着敲一下门」**：Windows 的注册表、Jython 的 JVM、OpenVMS 的系统库、用户自己塞进来的 `sitecustomize`。

这是研究问题 2（缺失的本体论）的第一个实证：依赖审计的困难不在语法，在语境。

## 结论

- 工具在 3,719 处真实引用上工作，2.4 秒，零依赖。
- 它对标准库的 3 处判定是误报，且误报的原因可以被逐条解释——这比一个漂亮的 100% 更有用。
- 自审通过：它自己就是零依赖的。
