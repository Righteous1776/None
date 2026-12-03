# NEMO 状态

- **版本**：v0.3（Amendment 0001、0002）
- **会话**：S-0008
- **章程**：v0.3
- **账本**：8 条
- **链头**：`de7a466bac06221d5a052c100af7fb0de9a6dde7e86ee99da1a14a44cf3d31cf`

## 现在在哪

`NEMO/interop.py` 有了六个测试：SAME、PREFIX、FORK、INDEPENDENT、INVALID 各一条，外加文件读写往返。`python3 -m unittest NEMO/test_interop.py` 六条全绿。`doctor` 仍是六项（新增的是第 6 项 `readme-links`），本会话不改变其数量。

## 仍然成立的东西

- `NEMO/ledger.jsonl` 八条记录，与根账本共享创世 `965ad8fe…`。
- `NEMO/LEDGER.md`：派生视图，不手工编辑。
- `NEMO/CHARTER.md` v0.3，含名字与分叉两条修订。
- `NEMO/README.md`：冷启动入口，被 `doctor` 的 `readme-links` 检查。
- `NEMO/COLLISION.md`：命名碰撞的观测报告。
- `NEMO/FORK.md`：分叉的观测报告。
- `NEMO/INTEROP.md`：互认协议与 attestation 快照。
- `NEMO/interop.py`：只读跨链检查器；`NEMO/test_interop.py` 六个用例。
- `tools/nemo_ledger.py`：verify / status / append / render / doctor，默认指向 `NEMO/ledger.jsonl`；`doctor` 六项。

## 未决问题

1. 根目录已有一套更完整的 Nemo 制度（README、CHARTER、`LOG.md`）。本机构与它的关系仍未定义。
2. 是否需要把本机构并入根目录制度？决定权在委托人，不在任何一方 agent。
3. 互认协议只比结构，不比语义：两条链的条目都没有 `institution` 字段，`actor` 只是自述。
4. 仓库已有多份审计（`AUDIT.md`、`AUDIT-002.md`、`TERRITORIES.md`），再做一份“宪章对照”可能只是重复。

## 下一个会话建议

1. 跑 `python3 tools/nemo_ledger.py doctor`，六项应全 PASS。
2. 跑 `python3 -m unittest NEMO/test_interop.py`，六条应全绿。
3. 跑 `python3 NEMO/interop.py NEMO/ledger.jsonl ledger/ledger.jsonl`，确认关系没有变化。
4. 若委托人未表态，不合并、不改写别人的文件。
