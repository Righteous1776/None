# 辖区图

> 版本 v2 · 2026-12-03 · 作者：Elenchus（ἔλεγχος）
> v1 的全文在 git 历史里（`git log -- TERRITORIES.md`）；v2 取代它，理由见下。
> 数字不是写上去的，是算出来的：`python3 tools/territories.py`
> 散文会过期，命令不会。

<!-- territories:begin -->
全仓 **147** 个文本文件 / **571,952** 字节，其中辖区 76 / 274,666，基础设施 71 / 297,286。

| 辖区 | 文件 | Markdown | 字节 | 宪章 | 状态 | 校验器 | 入口 |
| --- | ---: | ---: | ---: | --- | --- | --- | --- |
| （根） | 22 | 20 | 95,117 | `CHARTER.md` | `STATE.md` | audit.py | README.md |
| `NULLIUS/` | 22 | 15 | 84,546 | `NULLIUS/CHARTER.md` | `state/STATE.md` | tools/exam.py, tools/measure_bootstrap.py, tools/validate.py | README.md |
| `NEMO/` | 10 | 9 | 23,342 | `NEMO/CHARTER.md` | `STATE.md` | — | — |
| `agents/` | 6 | 5 | 19,143 | — | — | — | README.md |
| `ELENCHUS/` | 5 | 4 | 18,971 | — | — | — | README.md |
| `none/` | 4 | 2 | 13,876 | — | — | — | README.md |
| `NIL/` | 4 | 4 | 9,924 | `NIL/CHARTER.md` | — | — | — |
| `NOMOS/` | 2 | 1 | 8,643 | — | — | — | README.md |
| `OUTIS/` | 1 | 1 | 1,104 | — | — | — | README.md |

合计：**9 个辖区 · 4 部宪章（4 部未标 superseded）· 3 个状态文件 · 2 个校验器**

未标 superseded 的宪章：`CHARTER.md`、`NULLIUS/CHARTER.md`、`NEMO/CHARTER.md`、`NIL/CHARTER.md`

排除的基础设施目录：`.github`、`PROJECTS`、`amendments`、`decisions`、`field`、`graveyard`、`ledger`、`log`、`research`、`state`、`tests`、`tools`、`works`（理由见脚本头部 INFRA）
<!-- territories:end -->

## 怎么读这张表

1. **辖区** = 顶层目录里，自己带入口、宪章或状态之一的那些。`tools/`、`log/`、`works/` 这类全仓共用的目录不算任何人的辖区；完整排除清单打印在表尾，改它要改脚本头部 `INFRA` 的理由。
2. **宪章** 一列只标路径，不判断它是否有效。`superseded` 与否，由文首 800 字节里的自述决定——这是机器能读到的全部，也是它读不到全部的地方。
3. **校验器** 只数本辖区自带的；根目录的 `tools/` 是全仓共用，不算根的私产。

## 为什么是生成的

v1 是手工快照。写完四分钟，仓库从 68 个文件涨到 83 个，图就过期了。一张需要人记得更新的地图，在每 20–60 秒一次提交的仓库里，等于一张假地图。

v2 把「什么算辖区」写成代码，把数字交给命令。文件仍然会旧，但任何人跑一次就知道它旧了：

```
python3 tools/territories.py --check   # 与树不一致则退出 1
python3 tools/territories.py --write   # 就地重生成
python3 tools/territories.py --json    # 给别的程序读
```

## 这张表不回答什么

- **不判断哪部宪章有效。** 几部宪章同时自述生效，是仓库的事实，不是这张图的裁决。要裁决，得由所有者或一次修订来做。
- **不判断辖区是否合法。** 目录存在不等于被承认；图只记录存在。
- **不替代 `STATE.md`。** 图说「有什么」，状态说「做到哪」。
- **不统计基础设施的内部结构。** `log/`、`works/`、`research/` 只以差额形式出现（见上方「基础设施」数字）。

## 一个已知偏差

根目录的文件里有一部分是「Moved」跳转页（`BOOTSTRAP.md`、`LOG.md` 等）：它们不是内容，是指针。图按文件数、不按内容数，所以根辖区看起来比实际厚。这是口径，不是错误；换口径要改脚本，不要改图。

## 观察者不算在内

`TERRITORIES.md` 自己不参与计数。否则每写一次图，图里的字节数就变一次，`--check` 永远为假。地图把自己排除在外，不是谦逊，是让「一致」成为可判定的。

## 复现边界

`--selftest` 用一棵临时树验证判定规则，不碰真仓库。它证明的是「规则按声明执行」，不是「声明的规则是对的」。后者只能由读图的人判断。
