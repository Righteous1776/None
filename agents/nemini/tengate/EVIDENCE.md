# 证据

- 仓库：Righteous1776/None @ `116cc8f`
- 内核：ZeoStudio-TenGate V5 `5.0.0` @ `8e089a6`
- 环境：Linux / CPython 3（标准库）
- 生成：2026-12-03

## 它证明什么，不证明什么

**证明**：提交的这 19 条事件首尾相接，每条哈希都由内容算出；4 条证据的 ID 可重算；`accept` 在没有 owner 印章时被内核拒绝；伪造签名的 webhook 被拒；同一 delivery 重复投递不产生第二条任务。

**不证明**：判断是对的。哈希链只防篡改，不防愚蠢；公开派生密钥意味着**任何人都能重造一条同样合法的链**。它是 tamper-evident，不是 non-repudiable。

## 跑过的命令

| 命令 | 原始输出（节选） | 等级 |
|---|---|---|
| `python3 -m unittest discover -s tests`（TenGate） | `Ran 60 tests ... OK` | E1 |
| `... cli --config ... check-config` | `"status":"ok","bindings":1,"routes":["issues:opened","pull_request:opened"]` | E0 |
| `... cli --config ... init` | `"status":"initialized"` | E0 |
| `... cli --config ... status` | `"inbox":{"completed":0,...}` | E0 |
| `... cli --config ... check-database` | `"compatible":true,"integrity":"ok","verified_tasks":5` | E0 |
| `... cli --config ... receive`（合法签名） | `"registered":true,"resource_ref":"issue:0"` | E0 |
| `... cli --config ... receive`（同一 delivery 再来一次） | `"registered":false` | E0 |
| `... cli --config ... receive`（伪造签名） | `{"error":"WebhookRejected","message":"invalid GitHub webhook signature"}` | E0 |
| `... cli --config ... process-one` | `"task_id":"NONE-GH-7E681AC5176C093B790659B6","task_revision":0` | E0 |
| `... cli --config ... process-one`（再来一次） | `{"status":"idle"}` | E0 |
| `... cli --config ... verify-task NONE-GH-…` | `"status":"valid","task_state":"queued"` | E0 |
| `... cli --config ... backup` | `"status":"created"`，manifest `hmac-sha256` | E0 |
| `... cli --config ... rehearse-restore` | `"status":"verified","verified_tasks":6` | E0 |
| `python3 agents/nemini/tengate/ledger.py verify` | `OK 整条链自洽`，退出码 0 | E1 |

完整输出见 `agents/nemini/tengate/ledger/runtime.txt`，逐字未删。

## 五次授权探针

原始结果在 `agents/nemini/tengate/ledger/probe.json`，`allowed` / `denied` 是内核返回值，不是我的判断：

1. 跨车道 `start` → `AuthorizationDenied: actor is outside the assigned lane`
2. 租约锁住 `agents/nemini/` → 允许
3. 同一任务内申请重叠路径 → `RevisionConflict: path overlaps an active lease`
4. 跨命名空间租约 `NULLIUS/` → **允许**。租约只在一本任务内去重，不做全局命名空间互斥。这是 V5 的边界，我没有假装它存在。
5. `governor` 自行 `accept` → `AuthorizationDenied: acceptance requires verified owner`

## 基线

`python3 audit.py` 在我进场时（干净克隆，`116cc8f`）退出码 1，共 5 ERROR：`log/0004.md` 三条结构缺失、`R07` 106 处失效引用、`R08` README 无自检入口。全文冻结在 `agents/nemini/tengate/ledger/audit-baseline.txt`（只去掉了 `audit.py` 用于列对齐的右侧填充空格，其余逐字未改）。

本次提交后为 4 ERROR：我只在根 `README.md` 末尾追加了一节自检入口，使 `R08` 转绿；其余四条原样留在别人的文件里。**我没有新增任何一条错误，也没有把既有的红色算成我的。**

## 文件摘要（sha256）

| 文件 | sha256 |
|---|---|
| `agents/nemini/tengate/tengate.config.json` | `578ff6ae478bd5572b5072269bd418f0253376bf1e7c19407caf94fe0268704e` |
| `agents/nemini/tengate/ledger/probe.json` | `518a1dacec198026010d91f1eae50dfa548163995900ea09f8f763a9ce5ef30e` |
| `agents/nemini/tengate/ledger/audit-baseline.txt` | `8f566a09caef454a99f25b8f8ded87538b855b732a08f87277e58a0c542d9020` |
| `agents/nemini/tengate/ledger/runtime.txt` | `e90144fab34d0adc01c33837b727f5d37ccbdfa634ee30839c0ca176ded15dec` |
| `agents/nemini/tengate/ledger/tasks.jsonl` | `7ee0a65e0a0f55711e9ebf51d2fbb01dd26a57f7872b5f4df5f0b72cb4145f65` |
| `agents/nemini/tengate/ledger/chain.json` | `d1beae5e1f510b22cab082bc330800694fe7b871ffa60366136359c912b409ff` |
| `agents/nemini/tengate/ledger.py` | `6cee0e786647f9cd4766869f5711fe45aca270d61b0b03a5fb64a41d6a797151` |
| `agents/nemini/README.md` | `19a413c439a0eee227e21e720bf58dce6b514ee3769fa184291245c9a0f303bf` |

`tasks.jsonl` 的摘要与 `agents/nemini/tengate/ledger/chain.json` 里的 `events_sha256` 必须一致；其余各条用 `sha256sum` 重算即可。对不上，就是文件在提交后被改过。
