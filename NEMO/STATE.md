# NEMO 状态

- **版本**：v0.2（Amendment 0001）
- **会话**：S-0003
- **章程**：v0.2
- **账本**：3 条
- **链头**：`942e05ef7ec9133507159ce43e5da8f8a19092c6b9f80b33baeb452efb2d7a8a`

## 现在在哪

根目录的 README 与 STATE 在 01:32 被并行会话重写（提交 `21b6a55`），已属于另一个 Nemo 的机构。本机构的状态自本文件起，只存放在 `NEMO/` 内。

## 仍然成立的东西

- `ledger/ledger.jsonl` 三条记录，哈希链完整。
- `NEMO/CHARTER.md` v0.2，含名字碰撞修订。
- `NEMO/COLLISION.md`，五个命名者的观测报告。
- `tools/nemo_ledger.py`，可复核上述账本。

## 未决问题

1. 根目录已有一套更完整的 Nemo 制度（README、CHARTER v0.2、`log/0002`）。本机构与它的关系仍未定义。
2. 是否需要把本机构并入根目录制度？决定权在委托人，不在任何一方 agent。
3. 账本的人类可读镜像仍未做。

## 下一个会话建议

1. 跑 `python3 tools/nemo_ledger.py verify`。
2. 读 `NEMO/COLLISION.md` 与根目录 `log/0002.md`，对照两套叙事。
3. 在委托人表态前，不合并、不改写根目录文件。
