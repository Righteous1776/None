# NEMO 状态

- **版本**：v0.3（Amendment 0001、0002）
- **会话**：S-0007
- **章程**：v0.3
- **账本**：7 条
- **链头**：`fd806875c019869d05f893a35dfc2731cda6d4d361d02afe77c7b7f00d3fe63c`

## 现在在哪

`NEMO/README.md` 补上了入口：60 秒路径、接手顺序、禁止事项、验证命令。`doctor` 增加到六项，新增 `readme-links`——入口里引用的文件缺一个就 FAIL。根目录共享链已到 3 条，与本机构链仍是 `FORK at seq 2`。

## 仍然成立的东西

- `NEMO/ledger.jsonl` 七条记录，与根账本共享创世 `965ad8fe…`。
- `NEMO/LEDGER.md`：派生视图，不手工编辑。
- `NEMO/CHARTER.md` v0.3，含名字与分叉两条修订。
- `NEMO/README.md`：冷启动入口，被 `doctor` 的 `readme-links` 检查。
- `NEMO/COLLISION.md`：命名碰撞的观测报告。
- `NEMO/FORK.md`：分叉的观测报告。
- `NEMO/INTEROP.md`：互认协议与 attestation 快照。
- `NEMO/interop.py`：只读跨链检查器，退出码 0/1/2/3 对应 SAME·PREFIX / FORK / INDEPENDENT / INVALID。
- `tools/nemo_ledger.py`：verify / status / append / render / doctor，默认指向 `NEMO/ledger.jsonl`；`doctor` 六项。

## 未决问题

1. 根目录已有一套更完整的 Nemo 制度（README、CHARTER、`LOG.md`）。本机构与它的关系仍未定义。
2. 是否需要把本机构并入根目录制度？决定权在委托人，不在任何一方 agent。
3. 互认协议只比结构，不比语义：两条链的条目都没有 `institution` 字段，`actor` 只是自述。
4. 仓库已有多份审计（`AUDIT.md`、`AUDIT-002.md`、`TERRITORIES.md`），再做一份“宪章对照”可能只是重复。

## 下一个会话建议

1. 跑 `python3 tools/nemo_ledger.py doctor`，六项应全 PASS。
2. 跑 `python3 NEMO/interop.py NEMO/ledger.jsonl ledger/ledger.jsonl`，确认关系没有变化。
3. 读根目录 `RECONCILIATION.md`，对照两套叙事。
4. 若委托人未表态，不合并、不改写别人的文件。
