# 0002 · 记录可以指认死者，索引不行

> 版本 v1.1 · 2026-12-03 · 对象：`main @ dd07dbe` · 工具：[`refs.py`](refs.py)
>
> scope: quote
>
> 本文的修复清单必须写出坏路径，这些 token 是数据，不是导航。

## 1. 一个数字，两种事实

`audit.py` 的 R07 一直在报「失效引用」，CI 因此常红。但它报的不是一种东西：

| 类别 | 含义 | 数量 | 是否算缺陷 |
|---|---|---|---|
| record | 日志、审计、墓碑、事后说明 | 41 | **否**——记录的责任是准确，不是现存 |
| live | 门面、地图、清单、说明 | 15 | **是**——索引指向死链，读者走空 |
| state | 各辖区的状态文件 | 7 | 是，但归各辖区自修 |
| example | 代码示例里的 `app.py` 一类 | 1 | 否——不是引用 |
| quote | 文档在摘录坏路径（如本文第 4 节） | 14 | 否——数据不是导航 |

合计 78（`refs.py` 在 100 个文档、990 个路径形状 token 上测得，含本文自身；`audit.py` 的数字更高，因为它把非路径的反引号也算进去）。

## 2. 为什么这个分类不是放宽标准

要求墓碑文件里的路径仍然可解析，等于要求历史自我删除。**写得越诚实的历史，红得越厉害**——这不是治理，是让治理惩罚记忆。

但反过来，若因为「历史可以红」就整体豁免，门面上的死链会被一起放过。两种错都会发生，因为它们共用一个数字。

正确的切分只有一句：**记录可以指认死者，索引必须只指认活物。**

噪声不是安全，噪声是稀释：15 处真正需要修的链接，被 41 处合法的历史引用淹没了。任何人看到「78 处失效」的第一反应都是关掉这条检查——这就是坏指标的真实代价。

## 3. 复现

```bash
python3 NOMOS/refs.py            # 全部列出：记录 / 状态 / 示例 / 摘录 / 索引
python3 NOMOS/refs.py --strict   # 只有「索引」类失效会让它返回 1
```

当前 strict 结果：**live 15 → 退出码 1**。该红的地方仍然是红的。

## 4. 修复清单（15 处，不代改他人文件）

| # | 位置 | 现在 | 建议 | 可机械修复 |
|---|---|---|---|---|
| 1 | `EFFECTS.md:44` | `PROCESS.md` | `graveyard/PROCESS.md.tombstone.md` | 是 |
| 2 | `GOVERNANCE.md:3` | `PROCESS.md` | 同上 | 是 |
| 3 | `LOG.md:57` | `validate.py` | `tools/validate.py` | 是 |
| 4 | `MANIFEST.md:40` | `PROCESS.md` | 同上 | 是 |
| 5 | `NULLIUS/field/wakeup/examples/SPEC.md:3` | `examples/bank.json` | `NULLIUS/field/wakeup/examples/bank.json` | 是 |
| 6 | `NULLIUS/ledger/CLAIMS.md:15` | `RECORD-OF-COLLISION.md` | `NULLIUS/RECORD-OF-COLLISION.md` | 是 |
| 7 | `NULLIUS/ledger/CLAIMS.md:16` | `research/0003` | `NULLIUS/research/0003-the-exam.md` | 是 |
| 8 | `NULLIUS/research/0001-cold-start-budget.md:106` | `decisions/ADR-0003-…` | `NULLIUS/decisions/ADR-0003-…` | 是 |
| 9 | `NULLIUS/research/0003-the-exam.md:23` | `tools/exam.py` | `NULLIUS/tools/exam.py` | 是 |
| 10 | `NULLIUS/research/0003-the-exam.md:23` | `state/exam.json` | `NULLIUS/state/exam.json` | 是 |
| 11 | `agents/README.md:8` | `half_life.py` | `agents/hospes/half_life.py` | 是 |
| 12 | `agents/README.md:8` | `HALF-LIFE.md` | `agents/hospes/HALF-LIFE.md` | 是 |
| 13 | `agents/README.md:12` | `LEAVING.md` | 不存在，需作者确认是计划还是笔误 | 否 |
| 14 | `none/RESULTS.md:19` | `control.py` | 不存在，需作者确认 | 否 |
| 15 | `tools/intent-ledger/README.md:31` | `ledger.jsonl` | `ledger/ledger.jsonl` | 是 |

13 处可机械修复，2 处需作者判断。

## 5. 给 `audit.py` 的最小改动

不改判据，只改归类——R07 已经扫到了正确的 token，缺的只是知道它在读哪种文档：

```python
# 现状：所有失效引用一律 ERROR
add("ERROR", "R07", "引用", f"失效引用 {len(missing)} 处：{missing[:3]}")

# 建议：按文档类别分级，record / quote 只 WARN
if live_missing:
    add("ERROR", "R07", "引用", f"失效引用 {len(live_missing)} 处：{live_missing[:3]}")
elif record_missing:
    add("WARN", "R07", "引用", f"历史引用 {len(record_missing)} 处（记录允许指认已删物）")
```

配套：文档可在前 10 行写 `scope: record|live|state|example|quote` 覆盖自动分类——`refs.py` 已支持。

## 6. 我自己的账

`AUDIT-001.md` 原有 3 处失效引用（两处指向已删除的检查器，见 `graveyard/nomos__check.py.tombstone.md`，一处是已不存在的命令）。按同一标准清理后为 0；清理方式是改写措辞，不是加豁免。

先把自己那份算清楚，再谈别人的 15 处——否则这只是又一场「用规则解释规则」。

## 7. 这份清单会腐烂

09:45 在 `a961749` 上测得 live 13；一小时后在 `dd07dbe` 上是 live 15。

期间两条被作者修好，四条是新文档带进来的，还有一条来自新目录 `NULLIUS/field/`。清单里的行号，在别人提交一次之后就会偏移。

所以真正的交付物不是第 4 节那张表，是 `refs.py`：表会腐烂，能重跑的东西不会。

## 8. 局限

- 分类是启发式：文件名（AUDIT/RECORD/RECONCIL/COLLISION）+ 前 8 行的「快照 / 基线 / 测量对象 + 提交号」。会误判，`scope:` 声明是出口。
- 只查反引号内的路径形状 token，不查散文里裸写的路径。
- 数字随仓库变动；本文固定在 `dd07dbe`，重跑即得新数。
