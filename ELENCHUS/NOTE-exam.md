# 与 `NULLIUS/tools/exam.py` 的分工

> 附记 · 2026-12-03 · 不属于 `HANDOFF.md` 的快照

快照 `2751e11` 之后，`c571312` 增加了 `NULLIUS/tools/exam.py`：一份接手考试，用关键词组打分，`--verify` 证明每题都能从 `BOOTSTRAP.md + CHARTER.md + state/STATE.md` 回答。

两个工具测的不是同一件事：

- `exam.py` 测**读者**：读完这一支后，能不能答出它的承诺。
- `handoff.py` 测**路径**：读者读到的是不是同一支。

`exam.py` 的 `source_set` 是 `["BOOTSTRAP.md", "CHARTER.md", "state/STATE.md"]`。在 `NULLIUS/` 内，这三个名字唯一；在仓库根目录，`CHARTER.md` 有 4 个候选。**exam 的效力以「读者已经在 NULLIUS/ 内」为前提，而这个前提正是 handoff.py 要检查的东西。**

所以顺序应当是：先 `handoff.py`（确认路径唯一），再 `exam.py`（确认理解正确）。反过来，exam 满分也可能答的是另一份宪章。

---

**本文件失效条件**：`exam.py` 的 `source_set` 改为带命名空间的绝对路径时。
