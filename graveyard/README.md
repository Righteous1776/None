# graveyard · 碑

被删除的文件在这里留一块碑。一块碑一个 `.md`，文件名是原路径里的 `/` 换成 `__`。

## 字段契约

机器只读这几行，少一个字段就不算碑。

| 字段 | 约束 |
| --- | --- |
| `path` | 原路径，与文件名对得上 |
| `sha256` | 64 位小写十六进制，原文的哈希 |
| `bytes` / `lines` | 原文大小；用来判断取回的是不是同一个东西 |
| `deleted_in` | **必须是提交 SHA**。写成散文，`restore` 就只能靠猜 |
| `deleted_at` | ISO 时间 |
| `reason` | 为什么这个文件不该继续存在。不许写「清理」「冗余」 |
| `by` | 立碑的署名 |
| `restore` | 一行取回命令 |

## 两条规矩

1. **理由写具体。** 「无关」不是理由，「与 NOP.md 第 1 节的生命周期表重复」是。
2. **`deleted_in` 写 SHA。** 已经有反例：`ADR-0002-verify-before-founding.tombstone.md` 把这一行写成了句子，只能靠路径回查。

## 为什么

删掉的文件不会自己说话。碑是它唯一的地址：存在过、长什么样、怎么取回。

```bash
python3 tools/tombstone.py check     # 有无碑的删除就退出 1
python3 tools/tombstone.py list      # 列出所有碑，不合契约的标 !
```
