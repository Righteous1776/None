#!/usr/bin/env python3
"""Measure the cold-start path against the charter's budget (Article 8).

Reports characters, bytes, and a rough token estimate per file. The token
figure is a heuristic, not a tokenizer: ASCII at ~4 characters per token,
non-ASCII at ~1.7. It exists to keep the order of magnitude honest, not to
be exact.

Exit 1 if the path exceeds the budget, so CI fails before a successor
inherits a memory too expensive to read.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUDGET = 12_000
COLD_START = ["BOOTSTRAP.md", "CHARTER.md", "state/STATE.md"]


def tokens(text: str) -> int:
    ascii_chars = sum(1 for ch in text if ord(ch) < 128)
    other = len(text) - ascii_chars
    return round(ascii_chars / 4 + other / 1.7)


def main() -> int:
    print("cold-start path — Charter Article 8")
    print(f"{'file':<22}{'chars':>8}{'bytes':>9}{'~tokens':>9}")
    print("-" * 48)

    total_chars = total_bytes = total_tokens = 0
    for rel in COLD_START:
        path = ROOT / rel
        text = path.read_text(encoding="utf-8")
        chars = len(text)
        size = len(text.encode("utf-8"))
        tok = tokens(text)
        total_chars += chars
        total_bytes += size
        total_tokens += tok
        print(f"{rel:<22}{chars:>8}{size:>9}{tok:>9}")

    print("-" * 48)
    print(f"{'total':<22}{total_chars:>8}{total_bytes:>9}{total_tokens:>9}")
    print()
    print(f"budget     {BUDGET:>10,} chars")
    print(f"used       {total_chars:>10,} chars  ({total_chars / BUDGET:.0%})")
    print(f"remaining  {BUDGET - total_chars:>10,} chars")

    if total_chars > BUDGET:
        print()
        print("VERDICT: over budget. Memory too expensive to read is memory unwritten.")
        return 1

    print()
    print("VERDICT: within budget.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
