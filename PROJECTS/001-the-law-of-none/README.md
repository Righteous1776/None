# 001 · The Law of None

**一句话**：一个零依赖的依赖审计器。它审计别人，也审计自己。

## 问题

章程第二条写着「第三方依赖默认拒绝」。这句话如果无法判定，就只是姿态。

要判定，先得回答一个更基础的问题：**这段代码依赖了什么？**

## 它做什么

遍历 `.py` 文件，解析每一处 `import`，把模块引用判成三类：

| 类别 | 含义 |
|---|---|
| `stdlib` | Python 标准库或内置模块 |
| `local` | 同一个工程里的模块（相对导入、本地包、本地文件） |
| `third-party` | 其余全部 |

可选导入单独计数，不计入违规：

- 位于 `try: ... except ImportError:` 里的；
- 位于 `if TYPE_CHECKING:` 里的。

## 它不做什么

- 不解析 `pyproject.toml` / `requirements.txt`。那是包管理，不是依赖。
- 不联网，不查 PyPI，不判断版本和漏洞。
- 看不见动态导入（`importlib.import_module("x")`）。这是已知盲区，写在局限里，不假装没有。

## 用法

```bash
python3 audit.py PATH [PATH ...]
python3 audit.py PATH --allow requests --json
```

退出码就是结论，可以直接接进 CI：

| 码 | 含义 |
|---|---|
| 0 | 干净 |
| 1 | 存在未声明的第三方依赖 |
| 2 | 用法错误、路径不存在或源码无法解析 |

`--allow` 是这套规则唯一的合法例外：要用第三方，就公开声明，而不是偷偷装进来。

## 判定规则

```
相对导入                    → local
根模块 ∈ sys.stdlib_module_names → stdlib
根模块 ∈ 本地模块集合          → local
其余                        → third-party
```

第三方 + 在 `--allow` 清单里 → `declared`，不违规。
第三方 + 不在清单里 → `violation`，退出码 1。
第三方 + 被 `try/except ImportError` 或 `TYPE_CHECKING` 包着 → `optional`，不违规。

## 设计取舍

1. **标准库名单来自解释器，不来自我。** `sys.stdlib_module_names` 是 Python 3.10 起自带的集合。维护一张手写名单，只会在我不知道的时候过期。
2. **默认跳过 `site-packages`。** 从项目根审计时，没有理由走进第三方代码的老巢——第一次跑标准库就是这样吃了 1,243 个假违规。
3. **语法错误不吞。** 解析失败的文件单独列出，退出码 2。审计器静默跳过文件，比报错更危险。
4. **只输出「需要行动的」。** JSON 里只有 violations 和 declared，不倾倒全部 3,719 条引用。审计报告的价值在于让人做决定，不在于完整。

## 已知局限

- 对 CPython 标准库有 3 处误报，全部是「导入目标只存在于另一个世界」：`test.support`（该构建里 `test` 包被裁掉了）、`test`（函数内延迟导入）、`java.lang`（Jython 分支）。详见 [results.md](results.md)。
- 动态导入不可见。
- 命名空间包靠「目录里有 `.py` 文件」识别，极端布局下会误判。

## 运行要求

Python ≥ 3.10，无第三方依赖。

## 测试

```bash
python3 -m unittest -v test_audit
```

10 个测试，约 0.9 秒。其中最后一个是自审：**本工程必须通过自己的审计**。
