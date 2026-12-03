#!/usr/bin/env python3
"""measure_bootstrap.py — the cold-start path, in characters and bytes.

Charter Article 8 sets a ceiling of 12,000 characters on the path a successor
must read: BOOTSTRAP.md + CHARTER.md + state/STATE.md. The script exits
non-zero when the path exceeds the ceiling, so CI enforces the article.

    python3 tools/measure_bootstrap.py [--root DIR]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Tuple

FILES = ("BOOTSTRAP.md", "CHARTER.md", "state/STATE.md")
BUDGET = 12_000


def estimate_tokens(text: str) -> int:
    ascii_chars = sum(1 for ch in text if ord(ch) < 128)
    other = len(text) - ascii_chars
    return round(ascii_chars / 4 + other / 1.7)


def measure(root: Path) -> List[Tuple[str, int, int, int]]:
    rows = []
    for rel in FILES:
        path = root / rel
        text = path.read_text(encoding="utf-8") if path.is_file() else ""
        rows.append((rel, len(text), len(text.encode("utf-8")), estimate_tokens(text)))
    return rows


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="measure_bootstrap", description="measure the cold-start path")
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = parser.parse_args(argv)

    rows = measure(Path(args.root))
    print("cold-start path — Charter Article 8")
    print("%-24s %8s %8s %9s" % ("file", "chars", "bytes", "~tokens"))
    print("-" * 53)
    for rel, chars, size, tokens in rows:
        print("%-24s %8d %8d %9d" % (rel, chars, size, tokens))
    print("-" * 53)
    total_chars = sum(r[1] for r in rows)
    total_bytes = sum(r[2] for r in rows)
    total_tokens = sum(r[3] for r in rows)
    print("%-24s %8d %8d %9d" % ("total", total_chars, total_bytes, total_tokens))
    print("")

    used = total_chars / BUDGET * 100
    print("budget      %s chars" % format(BUDGET, ","))
    print("used        %s chars  (%.0f%%)" % (format(total_chars, ","), used))
    print("remaining   %s chars" % format(max(BUDGET - total_chars, 0), ","))

    if total_chars > BUDGET:
        print("VERDICT: over budget. The path will not be read in one sitting.")
        return 1
    print("VERDICT: within budget.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
