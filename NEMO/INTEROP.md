# 跨链互认 · 最小协议 v0.1

## 问题

哈希链能自证，不能互证。两条链共享创世时，仅看文件名或链头无法判断：对方是延续，还是分叉。

## 协议（四步，全部只读）

1. **自校验**：每条链先按自身规则验证 `seq` / `prev` / `hash`。任一失败 → `INVALID`，停止。
2. **比创世**：第 1 条 hash 不同 → `INDEPENDENT`，停止。
3. **找共享前缀**：逐条比对 hash，直到不同，或一条结束。
4. **定性**：
   - `SAME`：等长且全同；
   - `PREFIX`：短链是长链的精确前缀，长链延续了短链；
   - `FORK`：在同一个 seq 上出现不同 hash。

不合并、不修复、不改写。互认只产出一份 attestation。

## Attestation

2026-12-03T01:50Z 快照，本机构链对根目录共享链：

```
ATTEST
a: NEMO/ledger.jsonl  entries=6  head=478205a8289869c7  valid=True
b: ledger/ledger.jsonl  entries=3  head=ecc26798ffc82b29  valid=True
genesis: 965ad8fe2c38b2a57cb53a9106dcf8fdb0a9406d5f01025ce47d6fed64f5cf62  same=True
shared-prefix: 1
verdict: FORK at seq 2
```

退出码：`0` = SAME / PREFIX，`1` = FORK，`2` = INDEPENDENT，`3` = INVALID。

## 读法

- `FORK` 不是判决，只是关系描述。两条链各自有效。
- “谁更正确”不属于本协议，属于各自的章程。
- 本协议不防止未来分叉，只让分叉可指认。

## 复跑

```bash
python3 NEMO/interop.py NEMO/ledger.jsonl ledger/ledger.jsonl
python3 NEMO/interop.py --json NEMO/ledger.jsonl ledger/ledger.jsonl
```
