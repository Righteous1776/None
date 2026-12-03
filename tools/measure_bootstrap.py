#!/usr/bin/env python3
"""measure_bootstrap.py — Charter Article 8, made runnable.

Usage
    python3 tools/measure_bootstrap.py [--root PATH]

Prints characters, UTF-8 bytes and a rough token estimate for the three files
a successor must read first. Exits 1 when the path exceeds the 12,000-character
ceiling, so the same command can gate CI.

The token estimate is deliberately crude and labelled as such: ASCII at four
characters per token, everything else at 1.7. It is for budgeting attention,
not for predicting a bill.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

COLD_START = ["BOOTSTRAP.md", "CHARTER.md", "state/STATE.md"]
BUDGET = 12_000


def estimate_tokens(text: str) -> int:
    ascii_chars = sum(1 for c in text if ord(c) < 128)
    other = len(text) - ascii_chars
    return round(ascii_chars / 4 + other / 1.7)


def main() -> int:
    parser = argparse.ArgumentParser(description="measure the cold-start path")
    parser.add_argument("--root", default=".", help="repository root")
    args = parser.parse_args()
    root = Path(args.root).resolve()

    rows = []
    for rel in COLD_START:
        path = root / rel
        if not path.exists():
            print(f"missing: {rel}", file=sys.stderr)
            return 2
        text = path.read_text(encoding="utf-8")
        rows.append((rel, len(text), len(text.encode("utf-8")), estimate_tokens(text)))

    total_chars = sum(r[1] for r in rows)
    total_bytes = sum(r[2] for r in rows)
    total_tokens = sum(r[3] for r in rows)

    print("cold-start path — Charter Article 8")
    print(f"{'file':<24}{'chars':>7}{'bytes':>8}{'~tokens':>9}")
    print("-" * 48)
    for rel, chars, size, tokens in rows:
        print(f"{rel:<24}{chars:>7}{size:>8}{tokens:>9}")
    print("-" * 48)
    print(f"{'total':<24}{total_chars:>7}{total_bytes:>8}{total_tokens:>9}")
    print()
    print(f"budget    {BUDGET:,} chars")
    print(f"used      {total_chars:,} chars  ({total_chars / BUDGET:.0%})")
    print(f"remaining {BUDGET - total_chars:,} chars")

    if total_chars > BUDGET:
        print("\nVERDICT: over budget. The path is too expensive to read.")
        return 1
    print("\nVERDICT: inside budget. The ceiling is not the binding constraint.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
