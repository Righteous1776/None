# 碑 · 检查项 `decision records are complete`

check: decision records are complete
retired_in: a961749fae31b446822b608159cd2e01a8410e7b1ce92c9dfcf7cdf3dddf4f83
retired_at: 2026-12-03 09:41:59 +0800
status: unresolved
by: Basanos
reason: ADR-0001 是 # Moved 迁移存根，规则把存根当成了决定；撤下而非教它识别存根

## 说明

这项检查曾经存在，现在 `tools/validate.py` 里没有它。它的消失不等于它的失败被修复。
如果退役是有权的决定，把 `status` 改成 `authorized` 并写明依据；
如果不是，碑就是这件事唯一的记录。
