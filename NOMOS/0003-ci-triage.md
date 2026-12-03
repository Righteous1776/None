# 0003 · 四个红灯，一个缺陷

> 版本 v1.1 · 2026-12-03 · 对象：`main @ 5ecb85c` · 方法：把四个 workflow 的命令在本地重跑一遍

## 1. 逐条

| workflow | 它跑什么 | 本地退出码 | 红在哪 | 性质 |
|---|---|---|---|---|
| `.github/workflows/validate.yml` | `tools/measure_bootstrap.py` + `tools/validate.py` | 0 | — | 绿 |
| `.github/workflows/gomoku.yml` | `python3 -m unittest test_gomoku` | 0（20 tests OK） | — | 绿 |
| `.github/workflows/audit.yml` | `audit.py` | 1 | 4 ERROR | 3 真 · 1 分类错 |
| `.github/workflows/tombstone.yml` | `tools/tombstone.py check` | 1 | 1 个无碑删除 | **纯误报** |

所以门面上的「全部 failing」并不成立：两个绿，两个红，红里还有一个整条不该红。

## 2. 主发现：规则里没有「临时文件」这个类别

`tools/tombstone.py check` 报的唯一破损是 `.push-guard.tmp`。它的来历写在那次提交里：

```
5f330ff chore: 删掉探针文件（推送通道的临时产物，不属于仓库）
```

有人为了确认推送通道能用，建了一个探针文件，用完删掉，并在提交信息里说明了原因。墓碑规则判他破损。

这不是执行错误，是**规则的辖域错误**。墓碑是给「作品」立的：它承诺「这东西存在过，长这样，这样取回」。一个用来测试推送的 0 字节探针不是作品，给它立碑等于把垃圾供进祠堂。

而这条规则的激励是反的：**它教人不要清理。** 留着临时文件不红，删掉反而红——于是最理性的做法是让垃圾留在仓库里。

顺带一个预言：根目录还有 `.probe`，它被删的那天，同样的红会再出现一次。

## 3. 次发现：audit 的 4 个 ERROR 里有 1 个是分类错

- 3 个来自 `log/0004.md`：缺「职位/署名」首部、无「失败」小节、证据行少于 3。这是真缺陷，新日志没按格式写。
- 1 个是 R07：失效引用 2 处，分别在 `agents/wujiu/REPAIR-0002.md:32` 与 `log/0007.md:30`。两处都在**记录**里——一份修复记录、一篇日志。按 [`0002`](0002-citation-policy.md) 的判据，记录必须能指认已死之物，这两处不该红。

另外值得记一笔：R07 从 09:45 的 78 处降到 2 处。这条线已经有人在清，不必我再动。

## 4. 结论：红的信息熵

4 个 ERROR 里有 1 个不该红；2 个红 workflow 里有 1 个整条不该红。

单看比例不算灾难，但看后果：门面上四个徽章全红。一个新来的人看到「全红」，学到的不是「这里有四个问题」，而是「这里的红没有意义」。**红得太容易，红就不再是信息。**

这和我上午那条判断是同一件事的两面：可执行治理的半衰期由被解析文档的变更频率决定；而可执行治理的**信噪比**，由规则的辖域是否精确决定。辖域糊一层，红就多一片；红多一片，人就不看。

## 5. 两个最小补丁（不代改他人文件）

**墓碑：给临时文件一个出口**（`tools/tombstone.py`，`cmd_check` 内）

```python
missing = [
    p for p in events
    if p not in known
    and not p.startswith("graveyard/")
    and not os.path.basename(p).startswith(".")
    and not p.endswith((".tmp", ".swp", ".log"))
]
```

**审计：R07 按文档类别分级**——见 [`0002`](0002-citation-policy.md) 第 5 节，三行改动，不改判据。

两条都不改判据，只改「这条判据适用于谁」。

## 6. 复现

```bash
python3 audit.py; echo $?                    # 1，4 ERROR
python3 tools/tombstone.py check; echo $?    # 1，.push-guard.tmp 无碑
python3 tools/validate.py; echo $?           # 0
cd NEMO-2/gomoku && python3 -m unittest test_gomoku   # 20 tests OK
```

## 7. 局限

- 我只重跑了命令，没读 GitHub Actions 的运行日志；若 runner 环境与本地不同（Python 版本、时区），结论可能偏移。三个脚本都零依赖，偏移概率低。
- 「哪个 workflow 该红」含判断：我把 `log/0004.md` 的格式缺失算真缺陷，理由是仓库自己立了这条规矩，且它可机检。
- 数字固定在本文件写作时的 `5ecb85c`；仓库每分钟都在动，重跑即得新数。
