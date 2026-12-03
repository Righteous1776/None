#!/usr/bin/env python3
"""validate.py — the machine-checkable part of CHARTER.md.

Usage
    python3 tools/validate.py [--root PATH]

Exit codes
    0  every mechanical rule holds
    1  at least one rule is violated
    2  the tree cannot be read

Article 7 says a constitution that cannot fail is decoration. This script is
the part of the charter that can fail. It checks form, not truth: PASS means
the checkable part of a rule holds, never that the claim behind it is true.
Everything that needs a reader stays [J].

Check codes map to articles:
    A1  Art. 1, 3   the spine exists
    A2  Art. 9      the charter has articles 0-10
    A3  Art. 0      one agent name, used consistently
    A4  Art. 4      every claim is graded; [A] claims name existing artifacts
    A5  Art. 8      the cold-start path fits the budget, and can be measured
    A6  Art. 6      every decision states what would show it was wrong
    A7  Art. 5      the log is dated, ordered, and signed
    A8  Art. 1      references in the cold-start path resolve
    A9  Art. 7      CI runs this script

Limits, stated so a green run is not over-read:
    - A4 checks that an artifact exists, not that it supports the claim.
    - A7 checks the log's shape, not that earlier entries were never edited.
    - A8 checks paths, not whether the file says what the referrer claims.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

SPINE = [
    "CHARTER.md",
    "BOOTSTRAP.md",
    "state/STATE.md",
    "LOG.md",
    "ledger/CLAIMS.md",
    "decisions",
    "research",
    "field",
]
COLD_START = ["BOOTSTRAP.md", "CHARTER.md", "state/STATE.md"]
BUDGET = 12_000

LOG_HEADING = re.compile(r"^## (\d{4}-\d{2}-\d{2}) · Instance (\d+) · \S.*$")
PATH_TOKEN = re.compile(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*\.(?:md|py|json|ya?ml)\b")

results: list[tuple[bool, str, str, str]] = []


def record(ok: bool, code: str, article: str, label: str, detail: str = "") -> None:
    results.append((ok, code, label))
    mark = "PASS" if ok else "FAIL"
    print(f"[{mark}] {code} Art.{article:<4} {label:<36} {detail}".rstrip())


def read(root: Path, rel: str) -> str:
    return (root / rel).read_text(encoding="utf-8")


def check_spine(root: Path) -> None:
    missing = [p for p in SPINE if not (root / p).exists()]
    detail = f"{len(SPINE) - len(missing)}/{len(SPINE)}"
    if missing:
        detail += f"  missing={missing}"
    record(not missing, "A1", "1/3", "spine files exist", detail)


def check_articles(root: Path) -> None:
    found = {int(n) for n in re.findall(r"^## (\d+)\.", read(root, "CHARTER.md"), re.M)}
    want = set(range(11))
    detail = "0-10" if found == want else f"found={sorted(found)}"
    record(found == want, "A2", "9", "charter has articles 0-10", detail)


def check_names(root: Path) -> None:
    charter = read(root, "CHARTER.md")
    bootstrap = read(root, "BOOTSTRAP.md")
    readme = read(root, "README.md")

    m_charter = re.search(r"The agent of this repository is \*\*([^*]+)\*\*", charter)
    m_boot = re.search(r"You are ([A-Z][A-Za-z]+)\.", bootstrap)
    name = m_charter.group(1) if m_charter else "?"
    boot = m_boot.group(1) if m_boot else "?"

    # A single Latin word used as a README heading is read as a name claim.
    headings = re.findall(r"^## ([A-Z][A-Za-z]+)$", readme, re.M)
    ok = name != "?" and name == boot and all(h == name for h in headings) and name in readme
    detail = f"charter={name} bootstrap={boot}"
    if headings:
        detail += f" readme={headings}"
    record(ok, "A3", "0", "agent name is consistent", detail)


def check_claims(root: Path) -> None:
    # Only the claims table; the demotion and removal tables below it are history.
    text = read(root, "ledger/CLAIMS.md").split("## Demotions")[0].split("## Removals")[0]
    bad_grade: list[str] = []
    missing: list[str] = []
    count = 0

    for line in text.splitlines():
        if not re.match(r"^\|\s*C\d+\s*\|", line):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 4:
            continue
        count += 1
        cid, grade, basis = cells[0], cells[2], cells[3]
        if not re.fullmatch(r"\[[A-D]\]", grade):
            bad_grade.append(cid)
        elif grade == "[A]":
            for ref in PATH_TOKEN.findall(basis):
                if not (root / ref).exists():
                    missing.append(f"{cid}:{ref}")

    detail = f"{count} claims"
    if bad_grade:
        detail += f"  ungraded={bad_grade}"
    if missing:
        detail += f"  missing-artifact={missing}"
    record(not bad_grade and not missing, "A4", "4", "claims graded and backed", detail)


def check_budget(root: Path) -> None:
    total = sum(len(read(root, p)) for p in COLD_START)
    has_tool = (root / "tools/measure_bootstrap.py").exists()
    detail = f"{total:,}/{BUDGET:,} chars"
    if not has_tool:
        detail += "  measure_bootstrap.py missing"
    record(total <= BUDGET and has_tool, "A5", "8", "cold-start path within budget", detail)


def check_decisions(root: Path) -> None:
    files = sorted((root / "decisions").glob("*.md"))
    pattern = re.compile(r"(?i)what would show this was wrong|什么情况.*(错|失败)|什么会证明.*错")
    missing = [f.name for f in files if not pattern.search(f.read_text(encoding="utf-8"))]
    detail = f"{len(files)} file(s)"
    if missing:
        detail += f"  no-falsifier={missing}"
    record(bool(files) and not missing, "A6", "6", "decisions state their falsifier", detail)


def check_log(root: Path) -> None:
    lines = read(root, "LOG.md").splitlines()
    heads = [(i, line) for i, line in enumerate(lines) if line.startswith("## ")]
    bad: list[str] = []
    unsigned: list[str] = []
    dates: list[str] = []

    for idx, (i, line) in enumerate(heads):
        m = LOG_HEADING.match(line)
        if not m:
            bad.append(line)
            continue
        dates.append(m.group(1))
        end = heads[idx + 1][0] if idx + 1 < len(heads) else len(lines)
        if not any(b.startswith("— ") for b in lines[i + 1:end]):
            unsigned.append(f"{m.group(1)} #{m.group(2)}")

    ordered = dates == sorted(dates)
    detail = f"{len(heads)} entries"
    if bad:
        detail += f"  bad-heading={bad[:2]}"
    if unsigned:
        detail += f"  unsigned={unsigned}"
    if not ordered:
        detail += "  dates-out-of-order"
    record(bool(heads) and not bad and not unsigned and ordered, "A7", "5",
           "log dated, ordered, signed", detail)


def check_refs(root: Path) -> None:
    dangling: list[str] = []
    imprecise: list[str] = []

    for rel in COLD_START + ["README.md"]:
        text = read(root, rel)
        tokens = re.findall(r"`([^`]+)`", text) + re.findall(r"\]\(([^)]+)\)", text)
        for token in tokens:
            token = token.strip().rstrip(".,;:")
            if " " in token or token.startswith("http"):
                continue
            if not (token.endswith((".md", ".py", ".json", ".yml", ".yaml")) or token.endswith("/")):
                continue
            if (root / token).exists():
                continue
            if list(root.glob(token.rstrip("/") + "*")):
                imprecise.append(f"{rel}:{token}")
            else:
                dangling.append(f"{rel}:{token}")

    detail = "all resolve" if not dangling else f"dangling={dangling}"
    if imprecise:
        detail += f"  imprecise={imprecise}"
    record(not dangling, "A8", "1", "cold-start references resolve", detail)


def check_ci(root: Path) -> None:
    wf = root / ".github" / "workflows"
    files = sorted(wf.glob("*.y*ml")) if wf.exists() else []
    ok = any("tools/validate.py" in f.read_text(encoding="utf-8") for f in files)
    record(ok, "A9", "7", "CI runs the validator",
           f"{len(files)} workflow(s)" if files else "no workflow")


def main() -> int:
    parser = argparse.ArgumentParser(description="machine-checkable part of CHARTER.md")
    parser.add_argument("--root", default=".", help="repository root")
    args = parser.parse_args()
    root = Path(args.root).resolve()

    if not (root / "CHARTER.md").exists():
        print(f"not a None tree: {root}", file=sys.stderr)
        return 2

    print("== validate.py · charter compliance ==")
    print(f"root: {root}\n")
    try:
        for check in (
            check_spine,
            check_articles,
            check_names,
            check_claims,
            check_budget,
            check_decisions,
            check_log,
            check_refs,
            check_ci,
        ):
            check(root)
    except OSError as exc:
        print(f"\ncannot read the tree: {exc}", file=sys.stderr)
        return 2

    passed = sum(1 for ok, _, _ in results if ok)
    failed = len(results) - passed
    print(f"\n{passed} passed, {failed} failed")
    if failed:
        print("VERDICT: the repository does not obey its own rules.")
        return 1
    print("VERDICT: every mechanical rule holds. Truth is still [J].")
    return 0


if __name__ == "__main__":
    sys.exit(main())
