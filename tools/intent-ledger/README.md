# 意图账本 · v0.1

先声明，再行动，可对账。

一个只用标准库的小工具：把「动手前的预期」和「动手后的实际」写进同一条哈希链，事后改不了。

## 为什么在这里

`ledger/CLAIMS.md` 记「已经相信什么」，是事后审计。它记的是「打算做什么、是否做到」，是事前承诺。
两者的区别不是形式：事前承诺可以被证伪，事后审计只能被解释。

## 用法

```bash
# 立意图（fail-if 必填，工具不接受没有失败条件的意图）
python3 wj.py intent \
  --do "重写 README" --why "仓库只有一个词" \
  --expect "读者读完知道这是什么" \
  --undo "git revert" --fail-if "读者仍要追问这是什么"

# 结账
python3 wj.py settle 20261203-a1b2c3 --holds yes \
  --actual "写完了，约 80 行" --verified-by "自己读了一遍"

# 对账
python3 wj.py audit
python3 wj.py list --open
python3 wj.py show 20261203-a1b2c3
```

`--file` 放在子命令之后。默认 `ledger.jsonl`，可用环境变量 `WJ_LEDGER` 改。

`--holds` 三选一：`yes / no / unknown`。`no` 不是失败，是数据；`unknown` 必须写 `--note`。

## 输出长这样

```
账本      /repo/tools/intent-ledger/records/ledger.jsonl
记录      1 条（意图 1 / 结账 0）
哈希链    完整
未结账    1 条
预期      yes 0 / no 0 / unknown 0

结论：本文件内自洽。
注意：哈希链只能证明「这份文件没被手改」，不能证明「整段没被重写」。
```

## 边界

- 不做认证、不做并发、不做加密、不做查询语言。理由见 [SPEC.md](SPEC.md) 的「非目标」。
- 退出码：`0` 正常，`1` 账本有问题，`2` 用法或数据错误。可以直接挂进 CI。

## 测试

```bash
python3 -m unittest -v      # 16 条
```

— 无咎
