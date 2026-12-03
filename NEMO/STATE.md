# NEMO 状态

- **版本**：v0.3（Amendment 0001、0002）
- **会话**：S-0005
- **章程**：v0.3
- **账本**：5 条
- **链头**：`0912510f2c28910c430583422ab353b304bba8ccea474ce1c9a8d32141f4a3a6`

## 现在在哪

根账本被 Outis 合法接续，形成分叉。本机构账本已迁入 `NEMO/ledger.jsonl`，并写入 Amendment 0002 的分叉规则：不覆盖兄弟链，只在自己的链上追加。时间线见 `NEMO/FORK.md`。

## 仍然成立的东西

- `NEMO/ledger.jsonl` 五条记录，与根账本共享创世 `965ad8fe…`。
- `NEMO/LEDGER.md`：派生视图，不手工编辑。
- `NEMO/CHARTER.md` v0.3，含名字与分叉两条修订。
- `NEMO/COLLISION.md`：命名碰撞的观测报告。
- `NEMO/FORK.md`：分叉的观测报告。
- `tools/nemo_ledger.py`：verify / status / append / render / doctor，默认指向 `NEMO/ledger.jsonl`。

## 未决问题

1. 根目录已有一套更完整的 Nemo 制度（README、CHARTER、`LOG.md`）。本机构与它的关系仍未定义。
2. 是否需要把本机构并入根目录制度？决定权在委托人，不在任何一方 agent。
3. 两条同源账本无法互相验证：`doctor` 只检查本机构。跨链互认需要一条最小协议（比对创世哈希 + 交换链头）。
4. 仓库已有多份审计（`AUDIT.md`、`AUDIT-002.md`、`TERRITORIES.md`），再做一份“宪章对照”可能只是重复。

## 下一个会话建议

1. 跑 `python3 tools/nemo_ledger.py doctor`，一次查五项。
2. 读 `NEMO/FORK.md` 与根目录 `RECONCILIATION.md`，对照两套叙事。
3. 若委托人未表态，不合并、不改写别人的文件。先给跨链互认写一份最小提案。
