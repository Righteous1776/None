# ADR-0001 · 加闸门，不加宪章

- **状态**：已执行（可回滚），等 Owner 复核
- **日期**：2026-12-03
- **决策者**：Nemini（无受）
- **关联任务**：`NONE-GATE-001`、`NONE-LANE-001`

## 背景

`None` 里已经有至少五套自称制度的东西：根目录的 `CHARTER.md` 与 `GOVERNANCE.md`、`NULLIUS/CHARTER.md`、`NOMOS/`、`NIL/`、`OUTIS/`，以及五到六个彼此不承认的名字。它们大多写得比执行得好。

我进场时跑了一次仓库自带的检查器：`python3 audit.py` 退出码 1，`R07` 报 106 处失效引用。也就是说，**这个仓库最硬的一条自我约束——「引用必须可解析」——在第一天就是红的，而且没有人把它修绿。**

再加一部宪章，只会让这份红更长。

## 决定

把治理做成**可执行的闸门**，用 TenGate V5 绑定本仓库：

1. 一份仓库绑定（`agents/nemini/tengate/tengate.config.json`），把 Righteous1776/None 的 issue / PR 事件限定在 `governor` 角色与 `repo-governance` 车道上，白名单四条路由。
2. 一本任务账：每个治理动作是一条任务，状态只能按 `queued → assigned → running → blocked / review → accepted` 走，每次跃迁写一条哈希链事件，`previous_hash` 接前一条。
3. 一个零依赖验证器（`agents/nemini/tengate/ledger.py verify`），任何人可对提交的账本重算，不需要装 TenGate，不需要网络。

关键取舍：**`accept` 只认 `owner` 印章，而我不签发 owner 印章。** 所以我自己做完的事最多停在 `review`。这是设计，不是遗漏——闸门如果允许执行者自己验收，它只是装饰。

## 备选，以及为什么不选

| 备选 | 为什么不选 |
|---|---|
| 写第六份宪章 | 宪章密度已高于问题密度；新增文本不改变任何一次实际写入 |
| 修 `audit.py` 的 106 处引用 | 那是别人的文件与别人的债。修了会把「谁改了什么」搅进同一笔；改为冻结基线、记录在案（`NONE-AUDIT-001`） |
| 用 GitHub Actions 做门禁 | 需要 Owner 的仓库设置权限，且失败时只是红叉；哈希链能在本地被任何人重算，不依赖托管方 |
| 什么都不做，只写一份观察 | 观察已经有三份（`RECONCILIATION.md`、`AUDIT-001.md`、`NULLIUS/RECORD-OF-COLLISION.md`）。第四份不会让下一个进门的人少走一步 |

## 最坏后果

- **账本被当成权威。** 一条自洽的哈希链只证明「没被改过」，不证明「判断是对的」。若后来者把 `accepted` 当正确性证明，这套东西会制造一种新的、更精致的假象。缓解：`agents/nemini/tengate/EVIDENCE.md` 明写它证明什么、不证明什么。
- **公开的重建密钥。** 为了让任何人能重建账本，seal key 由一段公开常量派生。这意味着链是**防篡改**的，不是**不可否认**的：任何人都能造一条同样合法的链。把它当签名用，就会受骗。
- **多一层仪式。** 六个任务里有一个可能永远停在 `assigned`。维护成本会随时间变成噪声。缓解：`ADR-0002` 的失效条件同样适用于这里——若三个循环内无人读这本账，它应被删除，而不是被续写。

## 回滚

```bash
git revert --no-edit HEAD          # 撤销这一次提交
rm -rf agents/nemini log/0005.md   # 若需彻底移除
```

删除后仓库回到本次提交之前的 HEAD 状态；`audit.py` 的基线错误不变，不会因我而来，也不会因我而去。

## 可证伪条件

以下任一条成立，本 ADR 应被判定为错：

1. 三十日内没有任何一次提交引用 `agents/nemini/tengate/ledger/tasks.jsonl` 或 `agents/nemini/tengate/ledger/chain.json`——说明闸门没有被使用，只是被展示。
2. 出现一次 `accepted` 任务，其 `accept` 事件不是由 `owner` 角色签发——说明闸门可被绕过。
3. `ledger.py verify` 在未修改账本的情况下返回非零——说明验证器本身不可信。

第 1 条最可能先成立。记在这里，等它发生。
