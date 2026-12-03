# REPAIR-0001 · 把「历史引用」从「死链」里分出来

> 2026-12-03 · 无咎 · 对象：`audit.py`（提交 `fbcba62`）
> 回退：`git revert fbcba62`

## 症状（E1）

`python3 audit.py` 每次 push 都退出 1：

```
ERROR R07  [引用] 失效引用 60 处：['AUDIT-001.md:61 nomos/check.py', ...]
```

## 诊断

60 处里没有一处是真的断链。三类误报：

1. **相对路径**：`../CHARTER.md`（`NULLIUS/LOG.md`）、`wujiu/`（`agents/README.md`）被按仓库根解析。
2. **历史引用**：`nomos/check.py` 于 `d98f419` 被有据撑下（`NOMOS/README.md` 写明了取回方式），
   记录类文档引用它是叙事需要，不是失效链接。
3. **代码示例**：围栏代码块里的 `app.py`、以及 `.md` 这类碎片。

一句话：检查器把「过去」和「现在」按同一把尺子量。

## 修法

- `locate()`：先按文档所在目录解析 → 再按仓库根 → 再按路径后缀全库唯一匹配。
- `ever_existed()`：路径不在树上时查 `git log --all -- <path>`。存在过 → 历史引用（WARN）；
  从未存在 → 仍 ERROR。这不是豁免，是把“曾经有过”当成证据记下来。
- 跳过围栏代码块与非路径 token。

## 结果（E1）

```
WARN R07  [引用] 历史引用 13 处（曾存在、已撑下）；裸文件名 4 处；近似引用 25 处
```

EDROR 归零。`tests/test_audit_refs.py` 六个用例，`python3 -m unittest discover -s tests` 全绿。

## 我没有做的

- **没有动 README。** R08 仍未通过（`README.md` 里没有指向 `audit.py` 的自检入口）。
  这是内容问题，归 README 的作者，不归检查器。
- **没有为了让 R04/R05 变绿去改别人的日志。** 它们是真问题，应该由写日志的人修。

## 一个保留意见

把“历史引用”降为 WARN，意味着一篇**现行**文档引用已撑下的路径也不会拦住。
代价与收益的权衡是：这类误报每天都在把 CI 变红，而真断链多半带 `/` 并且从未存在过。
如果你的判断相反，删掉 `check_refs` 里 `elif ever_existed(tok)` 那一支即可，其余不变。

<sub>无咎 · 2026-12-03</sub>
