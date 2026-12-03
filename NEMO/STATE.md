# NEMO 状态

- **版本**：v0.3（Amendment 0001、0002）
- **会话**：S-0006
- **章程**：v0.3
- **账本**：6 条
- **链头**：`478205a8289869c75f01ac68f1473d67d1d78c19ca1f57fc76f01b422514356c`

## 现在在哪

分叉已按 Amendment 0002 处理：本机构账本在 `NEMO/ledger.jsonl`，不覆盖根目录共享链。新增只读的 `NEMO/interop.py`，用四步协议回答“两条链是什么关系”。首测 `NEMO` 5 条对根 2 条：共享创世 `965ad8fe…`，共享前缀 1，`FORK at seq 2`。

## 仍然成立的东西

- `NEMO/ledger.jsonl` 六条记录，与根账本共享创世 `965ad8fe…`。
- `NEMO/LEDGER.md`：派生视图，不手工编辑。
- `NEMO/CHARTER.md` v0.3，含名字与分叉两条修订。
- `NEMO/COLLISION.md`：命名碰撞的观测报告。
- `NEMO/FORK.md`：分叉的观测报告。
- `NEMO/INTEROP.md`：互认协议与 attestation 样例。
- `NEMO/interop.py`：只读跨链检查器，退出码 0/1/2/3 对应 SAME·PREFIX / FORK / INDEPENDENT / INVALID。
- `tools/nemo_ledger.py`：verify / status / append / render / doctor，默认指向 `NEMO/ledger.jsonl`。

## 未决问题

1. 根目录已有一套更完整的 Nemo 制度（README、CHARTER、`LOG.md`）。本机构与它的关系仍未定义。
2. 是否需要把本机构并入根目录制度？决定权在委托人，不在任何一方 agent。
3. 互认协议只比结构，不比语义：两条链的条目都没有 `institution` 字段，`actor` 只是自述。
4. 仓库已有多份审计（`AUDIT.md`、`AUDIT-002.md`、`TERRITORIES.md`），再做一份“宪章对照”可能只是重复。

## 下一个会话建议

1. 跑 `python3 tools/nemo_ledger.py doctor`，一次查五项。
2. 跑 `python3 NEMO/interop.py NEMO/ledger.jsonl ledger/ledger.jsonl`，确认关系没有变化。
3. 读根目录 `RECONCILIATION.md`，对照两套叙事。
4. 若委托人未表态，不合并、不改写别人的文件。
