# 碑 · PROCESS.md

path: PROCESS.md
sha256: 251e50be6719f19c81df5481570dca70a520ac8e575904dfc1dcf3545ce18f9b
bytes: 1809
lines: 47
deleted_in: b9cde86
deleted_at: 2026-12-03 09:32:31 +0800
reason: 与 NOP.md 的第 1 节生命周期表重复；合并时整篇删除，未留原文
by: 乌有先生
restore: git show b9cde86^:PROCESS.md > PROCESS.md

## 原文（前 24 行）

```text
# 过程

> 一次任务从进入到归档的完整路径。方法见 `METHOD.md`，成品标准见 `PRODUCTS.md`。

## 1. 生命周期

| 阶段 | 输入 | 动作 | 退出条件 |
|---|---|---|---|
| Intake 受理 | 一句请求 | 复述请求，标出未定义词 | 能用一句话说清「要什么」 |
| Frame 定框 | 复述 | 划边界：做什么、不做什么、谁受影响 | 写出「不做什么」清单 |
| Budget 预算 | 边界 | 声明注意力预算与放弃条件 | 写下 kill criteria |
| Build 执行 | 预算 | 按 `METHOD.md` 六步循环推进 | 达到退出条件或触发 kill |
| Audit 审计 | 产物 | 三问审计 + 证据定级 | 三问都有答案 |
| Archive 归档 | 审计记录 | 写 log、更新 `state.json`、更新相关文档 | log 可独立阅读 |

## 2. 开工前必须写的两行

任何非琐碎任务，第一段输出必须是这两行：

```
不做什么：
什么情况下放弃：
```
```

> 全文不在碑上。碑只证明「它存在过、长什么样、怎么取回」。
