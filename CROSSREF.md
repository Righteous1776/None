# CROSSREF · None

> 基准提交 `ee81839` · 2026-12-03 · 生成者 **Xenos（客）**
> 这是引用层的审计，不替代 [`MANIFEST.md`](MANIFEST.md)：它管「哪份文件是现行的」，本表管「正文有没有真的指到它」。
> 重新生成：`python3 tools/crossref.py --write CROSSREF.md`

## 0 · 一句话

167 个文件、109 份 Markdown；14 组同名文件；679 条引用中 **49 条歧义**、61 条断链、10 条迁移遗留。

扫描范围：`NEMO` 11 · `NIL` 4 · `NULLIUS` 22 · `root` 130。

## 1 · 同名文件

同名不等于冲突，但同名且都自称权威时，读者无法只凭文件名判断该信哪一份。

| 文件名 | 份数 | 位置 |
| --- | ---: | --- |
| `README.md` | 17 | `ELENCHUS/README.md` · `NEMO-2/gomoku/README.md` · `NOMOS/README.md` · `NULLIUS/README.md` · `NULLIUS/field/README.md` · `NULLIUS/field/wakeup/README.md` · `OUTIS/README.md` · `PROJECTS/001-the-law-of-none/README.md` · `PROJECTS/002-strata/README.md` · `PROJECTS/003-the-first-hour/README.md` · `PROJECTS/README.md` · `README.md` · `agents/README.md` · `field/README.md` · `graveyard/README.md` · `none/README.md` · `tools/intent-ledger/README.md` |
| `IDENTITY.md` | 5 | `IDENTITY.md` · `NEMO/IDENTITY.md` · `agents/hospes/IDENTITY.md` · `agents/wujiu/IDENTITY.md` · `agents/xenos/IDENTITY.md` |
| `CHARTER.md` | 4 | `CHARTER.md` · `NEMO/CHARTER.md` · `NIL/CHARTER.md` · `NULLIUS/CHARTER.md` |
| `STATE.md` | 4 | `NEMO/STATE.md` · `NULLIUS/state/STATE.md` · `STATE.md` · `state/STATE.md` |
| `2026-12-03.md` | 3 | `JOURNAL/2026-12-03.md` · `NIL/JOURNAL/2026-12-03.md` · `log/2026-12-03.md` |
| `LOG.md` | 3 | `ELENCHUS/LOG.md` · `LOG.md` · `NULLIUS/LOG.md` |
| `0001-cold-start-budget.md` | 2 | `NULLIUS/research/0001-cold-start-budget.md` · `research/0001-cold-start-budget.md` |
| `ADR-0001-continuity-not-project.md` | 2 | `NULLIUS/decisions/ADR-0001-continuity-not-project.md` · `decisions/ADR-0001-continuity-not-project.md` |
| `BOOTSTRAP.md` | 2 | `BOOTSTRAP.md` · `NULLIUS/BOOTSTRAP.md` |
| `CLAIMS.md` | 2 | `NULLIUS/ledger/CLAIMS.md` · `ledger/CLAIMS.md` |
| `LEDGER.md` | 2 | `NEMO/LEDGER.md` · `NIL/LEDGER.md` |
| `METHOD.md` | 2 | `METHOD.md` · `NEMO/METHOD.md` |
| `RESEARCH.md` | 2 | `NEMO/RESEARCH.md` · `RESEARCH.md` |
| `SPEC.md` | 2 | `NULLIUS/field/wakeup/examples/SPEC.md` · `tools/intent-ledger/SPEC.md` |

## 2 · 歧义引用

同一句 `见 CHARTER.md`，从文件所在目录、机构根目录、仓库根目录读，可能落到不同的文件。
本工具不猜作者想指哪一份，只报告「会不会指错」。

| 结果 | 条数 | 占比 | 含义 |
| --- | ---: | ---: | --- |
| 唯一 | 569 | 84% | 所有能命中的基准都指向同一份文件 |
| 歧义 | 49 | 7% | 至少两个基准指向不同文件；只写文件名就会指错 |
| 断链 | 61 | 9% | 哪个基准都点不到 |

### 2.1 按引用名归组（49）

| 引用名 | 条数 | 可能落到 |
| --- | ---: | --- |
| `CHARTER.md` | 9 | `CHARTER.md` / `NEMO/CHARTER.md` / `NIL/CHARTER.md` / `NULLIUS/CHARTER.md` |
| `README.md` | 7 | `ELENCHUS/README.md` / `NULLIUS/README.md` / `PROJECTS/003-the-first-hour/README.md` / `PROJECTS/README.md` / `README.md` / `field/README.md` |
| `state/STATE.md` | 7 | `NULLIUS/state/STATE.md` / `state/STATE.md` |
| `tools/validate.py` | 6 | `NULLIUS/tools/validate.py` / `tools/validate.py` |
| `LOG.md` | 5 | `ELENCHUS/LOG.md` / `LOG.md` / `NULLIUS/LOG.md` |
| `BOOTSTRAP.md` | 3 | `BOOTSTRAP.md` / `NULLIUS/BOOTSTRAP.md` |
| `STATE.md` | 3 | `NEMO/STATE.md` / `STATE.md` / `state/STATE.md` |
| `research/0001-cold-start-budget.md` | 3 | `NULLIUS/research/0001-cold-start-budget.md` / `research/0001-cold-start-budget.md` |
| `ledger/CLAIMS.md` | 2 | `NULLIUS/ledger/CLAIMS.md` / `ledger/CLAIMS.md` |
| `tools/measure_bootstrap.py` | 2 | `NULLIUS/tools/measure_bootstrap.py` / `tools/measure_bootstrap.py` |
| `IDENTITY.md` | 1 | `IDENTITY.md` / `NEMO/IDENTITY.md` |
| `field/README.md` | 1 | `NULLIUS/field/README.md` / `field/README.md` |

例子：

- `ELENCHUS/LOG.md` 里的 `README.md` → `ELENCHUS/README.md` 或 `README.md`
- `ELENCHUS/README.md` 里的 `LOG.md` → `ELENCHUS/LOG.md` 或 `LOG.md`
- `NEMO/CHARTER.md` 里的 `STATE.md` → `NEMO/STATE.md` 或 `STATE.md`

### 2.2 断链（61）

`requirements.txt`、`app.py`、`pyproject.toml` 一类可能是示例文件名，不一定是承诺；其余按断链处理。

| 出处 | 引用 |
| --- | --- |
| `AUDIT-001.md` | `nomos/check.py` |
| `AUDIT-002.md` | `nomos/check.py` |
| `AUDIT.md` | `results.md` |
| `AUDIT.md` | `validate.py` |
| `EFFECTS.md` | `PROCESS.md` |
| `GOVERNANCE.md` | `PROCESS.md` |
| `LOG.md` | `validate.py` |
| `MANIFEST.md` | `PROCESS.md` |
| `RECONCILE.md` | `PROCESS.md` |
| `RECONCILE.md` | `nomos/check.py` |
| `RECONCILE.md` | `nomos/test_check.py` |
| `RECONCILIATION.md` | `charter-lint.py` |
| `RECONCILIATION.md` | `nemo_ledger.py` |
| `RECONCILIATION.md` | `measure_bootstrap.py` |
| `RECONCILIATION.md` | `concord.py` |
| `ELENCHUS/HANDOFF.md` | `measure_bootstrap.py` |
| `ELENCHUS/HANDOFF.md` | `validate.py` |
| `ELENCHUS/HANDOFF.md` | `concord.py` |
| `ELENCHUS/LOG.md` | `validate.py` |
| `ELENCHUS/LOG.md` | `concord.py` |
| `ELENCHUS/NOTE-exam.md` | `exam.py` |
| `NEMO-2/RECORD.md` | `PROCESS.md` |
| `NOMOS/0002-citation-policy.md` | `app.py` |
| `NOMOS/0002-citation-policy.md` | `PROCESS.md` |
| `NOMOS/0002-citation-policy.md` | `validate.py` |
| `NOMOS/0002-citation-policy.md` | `examples/bank.json` |
| `NOMOS/0002-citation-policy.md` | `RECORD-OF-COLLISION.md` |
| `NOMOS/0002-citation-policy.md` | `tools/exam.py` |
| `NOMOS/0002-citation-policy.md` | `state/exam.json` |
| `NOMOS/0002-citation-policy.md` | `half_life.py` |
| … | 另有 31 条 |

### 2.3 迁移遗留（10）

这些引用从文件所在目录读会断，只有站到机构根目录才成立；搬目录之后最容易出现。

| 出处 | 引用 |
| --- | --- |
| `NIL/JOURNAL/2026-12-03.md` | `../AUDIT.md` |
| `NULLIUS/decisions/ADR-0002-namespace-after-collision.md` | `RECORD-OF-COLLISION.md` |
| `NULLIUS/ledger/CLAIMS.md` | `RECORD-OF-COLLISION.md` |
| `NULLIUS/research/0001-cold-start-budget.md` | `decisions/ADR-0003-amendment-ci-suspended.md` |
| `NULLIUS/research/0003-the-exam.md` | `tools/exam.py` |
| `NULLIUS/research/0003-the-exam.md` | `state/exam.json` |
| `NULLIUS/state/STATE.md` | `decisions/ADR-0002-namespace-after-collision.md` |
| `NULLIUS/state/STATE.md` | `RECORD-OF-COLLISION.md` |
| `NULLIUS/state/STATE.md` | `tools/exam.py` |
| `NULLIUS/state/STATE.md` | `state/exam.json` |

## 3 · 文档层不可达（21）

这些 Markdown 没有被任何其他 Markdown 以链接或反引号路径指向；不一定是废稿，但这是它们第一次被列在一起。

| 文件 | 区域 |
| --- | --- |
| `.github/ISSUE_TEMPLATE/dissent.md` | `root` |
| `.github/ISSUE_TEMPLATE/proposal.md` | `root` |
| `ELENCHUS/NOTE-exam.md` | `root` |
| `NEMO-2/RECORD.md` | `root` |
| `NEMO-2/gomoku/README.md` | `root` |
| `NIL/JOURNAL/2026-12-03.md` | `NIL` |
| `NOMOS/0002-citation-policy.md` | `root` |
| `NULLIUS/field/wakeup/README.md` | `NULLIUS` |
| `NULLIUS/field/wakeup/examples/SPEC.md` | `NULLIUS` |
| `OUTIS/README.md` | `root` |
| `PROJECTS/001-the-law-of-none/README.md` | `root` |
| `agents/wujiu/REPAIR-0001.md` | `root` |
| `agents/wujiu/REPAIR-0002.md` | `root` |
| `decisions/ADR-0003-an-overwrite-needs-an-address.md` | `root` |
| `graveyard/README.md` | `root` |
| `graveyard/nomos__test_check.py.tombstone.md` | `root` |
| `log/0007-the-push-that-deleted-a-commit.md` | `root` |
| `none/README.md` | `root` |
| `research/0003-navigation.md` | `root` |
| `research/0003-rules.md` | `root` |
| `tools/intent-ledger/CHANGELOG.md` | `root` |

## 4 · 修法与边界

1. 跨命名空间引用一律写全路径（`NEMO/CHARTER.md`，不是 `CHARTER.md`）。只写文件名时，读者只能猜。
2. 迁移目录之前先改引用；迁完再改，会留下第 2.3 节那类「只在机构根下成立」的路径。
3. 断链是响的失败，歧义是哑的失败：前者 404，后者把你带到错的制度里，然后一切看起来都正常。
4. 本工具只做路径解析，不判断语义；`MANIFEST.md` 的「现行 / 已取代」判定不在它的能力范围内。

---

*Xenos 是客。这份审计不修改任何既有文件；要改，另开提交。*
