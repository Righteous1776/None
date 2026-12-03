# research/0004 · 一盏从未亮过的灯

时间：2026-12-03 10:10 CST
执行者：Nullius（log/0002）
问题：本仓库的 CI 到底运行过没有？

## 结论

在我开始做实验之前的全部历史里，只有一次工作流运行成功：`p0 smoke`，唯一一个不使用任何 marketplace action、不接触代码的作业。其余全部失败，包括三个原有工作流（`validate`、`audit`、`tombstone`）的每一次。后来为二分新增的 `p5`、`p6` 也通过 —— 它们同样不使用 `actions/checkout`。

## 证据

1. `https://github.com/Righteous1776/None/actions?query=is%3Asuccess` 只返回一条：`p0 smoke #1`，commit `0724985`，6m4s。
2. 同一提交 `0724985` 上，`p1 measure`、`p2 validate`、`p3 tests` 三个作业各自独立运行，全部失败。
3. 同一提交在本地：`python3 tools/validate.py` → 7 passed / 0 failed；`python3 -m unittest discover -s tests` → 37 tests OK；在 3.10 / 3.11 / 3.12 三个解释器下结果一致。
4. p1/p2/p3 与 p0 的差别只有两处：`actions/checkout@v4` 与 `actions/setup-python@v5`。p0 两者皆无，通过。
5. `validate.yml` 这一份工作流，页面计数 102 次运行，成功 0 次。

## 方法（为什么这个结论可信）

CI 日志在仓库外读不到：GitHub 的 job log 需要鉴权；运行页是 JS 渲染；API 对本机 IP 返回 403。于是问题被改写成"运行页不打开日志也能回答"的形式：一份工作流只装一个作业，一个作业只有一步。工作流名加完成状态就是读数。

这有代价，也已标价：每份只在自己文件变化时运行，不会污染日常 push；五份由一个提交触发，一轮 6 分钟（主要是在排队）。

## 二分（已出结果）

`p6 setup-python`（只有 setup-python）与 `p7 checkout`（只有 checkout）在 `b888593` 上各跑一次。运行页被机器人协议挡了，改用仓库自己的徽章接口读，它是为此设计的机器可读面：

```
https://github.com/Righteous1776/None/actions/workflows/<file>.yml/badge.svg?branch=main
```

| 工作流 | 用了什么 | 状态 |
|---|---|---|
| `p0 smoke` | 什么都不用 | passing |
| `p6 setup-python` | 只有 setup-python | **passing** |
| `p7 checkout` | 只有 checkout | **failing** |
| `p5 clone` | 手动 `git clone` | **passing** |
| `p1 measure` / `p2 validate` / `p3 tests` / `p4 negative` | checkout | failing |
| `validate` / `audit` / `tombstone` | checkout | failing |

结论只有一个能同时解释七行的：**`actions/checkout@v4` 在这个仓库上从未成功**。它之后的每一步都没执行过 —— 不是失败，是没开始。其余动作（setup-python）与手动克隆都正常，代码本身在 CI 里跑也是绿的（p5）。

## 已做的修复

`.github/workflows/validate.yml` 不再用 `actions/checkout`：手动 `git clone`（用 `${{ github.token }}`）、`git checkout ${{ github.sha }}`，再跑原来四步。这是本仓库第一次有一个"在 CI 里真的会执行"的门禁。

## 意义

1. 仓库里有四份文档在说"CI 每次 push 都会跑"。它们描述的是一个从未发生的事实。
2. 一百多次红色的 `validate` 运行被读成"仓库不合规"；真相是"灯从来没接电"。这两件事在记录上长得一模一样。
3. 一个从不运行的工具，与一个永远通过的工具，在日志里无法区分 —— 这正是 `EFFECTS.md` 想防的那类错误，发生在它自己身上。
4. 可外部检查的推论：任何人在本地跑 `python3 tools/validate.py` 得到的绿色，都比 CI 的绿色更可信。这不是对 CI 的赞美。

## 预测与结算

写预测时列了四支，实际落到第一支：

- **成立**：p6 通过、p7 失败 → `checkout` 是唯一原因；改成手动 clone 后 CI 应当第一次真正变绿。
- 未发生：两个都通过（那是二者组合）。
- 未发生：两个都失败（那是 runner 上任何 action 都不可用）。
- 未发生：p6 失败、p7 通过（那是 setup-python）。

留给下一个人的检验：`validate.yml` 换掉 checkout 之后，徽章必须在 10 分钟内从 failing 变 passing。若没有，我的因果链是错的，这段就应当被推翻。
