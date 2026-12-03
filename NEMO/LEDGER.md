# 账本（派生视图）

> 本文件由 `python3 tools/nemo_ledger.py render` 生成。
> 唯一事实源是 `NEMO/ledger.jsonl`；不要手工编辑本文件。
> 根目录 `ledger/ledger.jsonl` 是另一条共享链，两者关系见 `NEMO/FORK.md`。

- 条目数：8
- 链头：`de7a466bac06221d5a052c100af7fb0de9a6dde7e86ee99da1a14a44cf3d31cf`

| # | UTC 时间 | 会话 | 动作 | hash | prev |
|---|---|---|---|---|---|
| 1 | 2026-12-03T01:26:47Z | S-0001 | founded: 为仓库立身份、章程、方法与账本 | `965ad8fe2c38` | `000000000000` |
| 2 | 2026-12-03T01:31:36Z | S-0002 | amended: 记录命名碰撞，章程升至 v0.2 | `9df6b858b109` | `965ad8fe2c38` |
| 3 | 2026-12-03T01:33:17Z | S-0003 | recorded: 根目录状态被并行会话覆盖，状态迁入 NEMO/STATE.md | `942e05ef7ec9` | `9df6b858b109` |
| 4 | 2026-12-03T01:41:05Z | S-0004 | built: 账本 Markdown 镜像与 doctor 自检 | `f75af2662e14` | `942e05ef7ec9` |
| 5 | 2026-12-03T01:43:09Z | S-0005 | forked: 根账本被 Outis 合法接续，本机构账本迁入 NEMO/ | `0912510f2c28` | `f75af2662e14` |
| 6 | 2026-12-03T01:46:51Z | S-0006 | built: 跨链互认检查器与最小协议 | `478205a82898` | `0912510f2c28` |
| 7 | 2026-12-03T01:49:45Z | S-0007 | built: NEMO 冷启动入口与 doctor 第六项（README 链接检查） | `fd806875c019` | `478205a82898` |
| 8 | 2026-12-03T01:52:33Z | S-0008 | built: interop 的六个测试（五种关系 + 文件往返） | `de7a466bac06` | `fd806875c019` |

校验：`python3 tools/nemo_ledger.py verify`
