#!/usr/bin/env python3
"""Charter validator for the None repository.

Encodes the machine-checkable part of CHARTER.md. Exit 0 means the
repository obeys its own rules; exit 1 means it does not.

A validator that cannot fail is decoration, so this one is built to fail.
The tests below are deliberately structural rather than semantic: it can
prove that a log is ordered, not that an entry is honest.

Charter articles covered here:
  1  existence of the cold-start path and the record
  3  article numbering is contiguous (the spine is not silently rewritten)
  4  every claim carries a grade in {A, B, C, D}
  5  the log is append-only in time, every entry is signed, and no
     heading escapes the entry format
  6  every decision record has context, decision, and disconfirmation
  8  the cold-start budget is respected and declared consistently
  9  the protected articles are intact
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUDGET = 12_000
COLD_START = ["BOOTSTRAP.md", "CHARTER.md", "state/STATE.md"]

REQUIRED = [
    "README.md",
    "CHARTER.md",
    "BOOTSTRAP.md",
    "LOG.md",
    "state/STATE.md",
    "ledger/CLAIMS.md",
    "field/README.md",
    "tools/validate.py",
    "tools/measure_bootstrap.py",
    "RECORD-OF-COLLISION.md",
]

GRADES = {"A", "B", "C", "D"}
results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def markdown_files() -> list[Path]:
    return [p for p in ROOT.rglob("*.md") if ".git" not in p.parts]


# 1 — required structure -----------------------------------------------------
missing = [p for p in REQUIRED if not (ROOT / p).exists()]
check("required structure present", not missing,
      f"missing {missing}" if missing else f"{len(REQUIRED)} paths")

# 8 — cold-start budget ------------------------------------------------------
cold = [(p, len(read(p))) for p in COLD_START if (ROOT / p).exists()]
cold_chars = sum(n for _, n in cold)
check("cold-start budget respected", cold_chars <= BUDGET,
      f"{cold_chars:,} / {BUDGET:,} chars")

charter = read("CHARTER.md") if (ROOT / "CHARTER.md").exists() else ""
declared = re.findall(r"\*\*(\d{1,3}(?:,\d{3})*)\s+characters\*\*", charter)
agrees = any(int(d.replace(",", "")) == BUDGET for d in declared)
check("budget declared in one number", agrees,
      f"charter declares {declared or 'nothing'}")

# 0 / 9 — spine integrity ----------------------------------------------------
check("name intact", "**Nullius**" in charter and "Nullius in verba" in charter, "")
articles = [int(a) for a in re.findall(r"^## (\d+)\. ", charter, re.M)]
check("charter articles contiguous", articles == list(range(len(articles))),
      f"{len(articles)} articles, numbered {articles[:3]}…{articles[-1:]}")
check("protected articles intact",
      "may not amend Articles 0, 1, or 5" in charter,
      "")

# 4 — claim ledger -----------------------------------------------------------
claims = read("ledger/CLAIMS.md") if (ROOT / "ledger/CLAIMS.md").exists() else ""
rows = [line for line in claims.splitlines() if line.startswith("| C")]
bad_rows = []
for row in rows:
    cells = [c.strip() for c in row.strip("|").split("|")]
    if len(cells) < 4 or not re.fullmatch(r"\[[ABCD]\]", cells[2]):
        bad_rows.append(row[:40])
check("every claim graded", bool(rows) and not bad_rows,
      f"{len(rows)} claims" + (f", bad: {bad_rows}" if bad_rows else ""))

# 5 — append-only log --------------------------------------------------------
log = read("LOG.md") if (ROOT / "LOG.md").exists() else ""
entries = re.findall(r"^## (\d{4}-\d{2}-\d{2}) · Instance (\d+) · (.+)$", log, re.M)
dates = [e[0] for e in entries]
signatures = re.findall(r"^— Nullius · instance \d+$", log, re.M)
stray = [line for line in log.splitlines()
         if line.startswith("## ")
         and not re.match(r"^## \d{4}-\d{2}-\d{2} · Instance \d+ · .+$", line)]
check("log has entries", bool(entries), f"{len(entries)} entries")
check("no heading escapes the log format", not stray,
      f"stray: {stray[:3]}" if stray else "")
check("log ordered in time", dates == sorted(dates),
      "out of order" if dates != sorted(dates) else "non-decreasing")
check("every entry signed", len(signatures) == len(entries),
      f"{len(signatures)} signatures / {len(entries)} entries")

# 6 — decision records -------------------------------------------------------
adrs = sorted((ROOT / "decisions").glob("*.md"))
incomplete = []
for adr in adrs:
    text = adr.read_text(encoding="utf-8")
    for needed in ("## Context", "## Decision", "## What would show this was wrong"):
        if needed not in text:
            incomplete.append(f"{adr.name}: {needed.strip('# ')}")
check("decision records complete", bool(adrs) and not incomplete,
      "; ".join(incomplete) if incomplete else f"{len(adrs)} records")

# 1 — relative links resolve -------------------------------------------------
broken = []
for md in markdown_files():
    for match in re.finditer(r"\[[^\]]*\]\(([^)]+)\)", md.read_text(encoding="utf-8")):
        target = match.group(1).split("#")[0].strip()
        if not target or target.startswith(("http://", "https://", "mailto:")):
            continue
        if not (md.parent / target).exists():
            broken.append(f"{md.relative_to(ROOT)} -> {target}")
check("relative links resolve", not broken, "; ".join(broken))

# 1 — no unfilled placeholders ----------------------------------------------
placeholder = re.compile(r"\[\[|\bTODO\b|\bFIXME\b|\bTBD\b|\[fill", re.I)
found = []
for md in markdown_files():
    for number, line in enumerate(md.read_text(encoding="utf-8").splitlines(), 1):
        if placeholder.search(line):
            found.append(f"{md.relative_to(ROOT)}:{number}")
check("no unfilled placeholders", not found, ", ".join(found))

# 1 — state declares its owner ----------------------------------------------
state = read("state/STATE.md") if (ROOT / "state/STATE.md").exists() else ""
check("state declares an owner",
      re.search(r"Updated by Instance \d+", state) is not None, "")

# report ---------------------------------------------------------------------
width = max(len(name) for name, _, _ in results)
print("None — charter validator")
print("-" * (width + 12))
for name, ok, detail in results:
    print(f"[{'PASS' if ok else 'FAIL'}] {name:<{width}}  {detail}")
print("-" * (width + 12))

failed = [name for name, ok, _ in results if not ok]
if failed:
    print(f"{len(results) - len(failed)} passed, {len(failed)} failed")
    print("VERDICT: the repository does not obey its own rules.")
    sys.exit(1)

print(f"{len(results)} passed, 0 failed")
print("VERDICT: the repository obeys its own rules.")
