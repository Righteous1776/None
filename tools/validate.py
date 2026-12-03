#!/usr/bin/env python3
"""validate.py — check this repository against its own charter.

Only what a program can check. Articles that rest on judgment are listed at
the end of a run, so that a green result is never mistaken for a good
repository (Charter Article 7).

    python3 tools/validate.py [--root DIR]

Exit code 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import List

sys.path.insert(0, str(Path(__file__).resolve().parent))

import nemo_ledger  # noqa: E402

BUDGET_BYTES = 12_000
LOG_HEADING = re.compile(r"^## (\d{4}-\d{2}-\d{2}) · .+$")
GRADES = ("[A]", "[B]", "[C]", "[D]")
DOC_DIRS = ("", "decisions", "research", "ledger", "state", "amendments", "field", "works", "log", "NEMO")


@dataclass
class Check:
    name: str
    ok: bool
    detail: str = ""


def read(root: Path, rel: str) -> str:
    path = root / rel
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8")


ARTICLE_CN = re.compile(r"^##\s*第\s*(\d+)\s*条", re.M)
ARTICLE_EN = re.compile(r"^##\s*(\d+)\.\s", re.M)


def _article_numbers(text: str) -> List[int]:
    """Read the article numbering actually used by a charter.

    The first version of this function looked for `## 0. Article 0` — a format
    no charter in this repository has ever used. Every unit test built its
    fixture from the same wrong assumption, so the suite stayed green while the
    check failed on the real `CHARTER.md`. Accept both forms; tests/test_real_tree.py
    pins the real one.
    """
    numbers = [int(n) for n in ARTICLE_CN.findall(text)]
    if not numbers:
        numbers = [int(n) for n in ARTICLE_EN.findall(text)]
    return numbers


def check_charter(root: Path) -> Check:
    text = read(root, "CHARTER.md")
    if not text:
        return Check("charter exists and has articles 0-10", False, "CHARTER.md missing")
    numbers = _article_numbers(text)
    if not numbers:
        return Check("charter exists and has articles 0-10", False,
                     "no article headings found (expected `## 第 N 条`)")
    missing = [str(i) for i in range(max(numbers) + 1) if i not in numbers]
    if missing:
        return Check("charter exists and has articles 0-10", False,
                     "missing articles: " + ", ".join(missing))
    if max(numbers) < 10:
        return Check("charter exists and has articles 0-10", False,
                     "articles stop at %d, expected 0-10" % max(numbers))
    # 第 8 条 requires every article to carry an expiry date. That requirement is
    # traceable to the charter; the old `Nullius in verba` motto check was not.
    if not re.search(r"失效日\s*\d{4}-\d{2}-\d{2}", text):
        return Check("charter exists and has articles 0-10", False,
                     "no sunset date (Article 8)")
    return Check("charter exists and has articles 0-10", True,
                 "%d articles, 0-%d, sunset dated" % (len(numbers), max(numbers)))


def check_spine(root: Path) -> Check:
    charters = [p for p in root.rglob("CHARTER.md") if ".git" not in p.parts]
    others = [p for p in charters if p.parent != root]
    if not others:
        return Check("only one charter is in force", True, "root CHARTER.md only")
    manifest = read(root, "MANIFEST.md")
    unmarked = []
    for path in others:
        rel = path.relative_to(root).as_posix()
        line = next((l for l in manifest.splitlines() if ("`%s`" % rel) in l), "")
        if "superseded" not in line.lower():
            unmarked.append(rel)
    if unmarked:
        return Check("only one charter is in force", False, "not marked superseded: " + ", ".join(unmarked))
    return Check("only one charter is in force", True, "%d older charter marked superseded" % len(others))


def check_budget(root: Path) -> Check:
    total = 0
    parts = []
    for rel in ("BOOTSTRAP.md", "CHARTER.md", "state/STATE.md"):
        text = read(root, rel)
        if not text:
            return Check("cold-start path fits the budget", False, "%s missing" % rel)
        size = len(text.encode("utf-8"))
        total += size
        parts.append("%s=%s" % (rel, format(size, ",")))
    ok = total <= BUDGET_BYTES
    detail = "%s / %s bytes (%s)" % (format(total, ","), format(BUDGET_BYTES, ","), ", ".join(parts))
    return Check("cold-start path fits the budget", ok, detail)


def check_log_format(root: Path) -> Check:
    text = read(root, "LOG.md")
    if not text:
        return Check("log entries are well formed", False, "LOG.md missing")
    headings = [line for line in text.splitlines() if line.startswith("## ")]
    if not headings:
        return Check("log entries are well formed", False, "no entries")
    strays = [h for h in headings if not LOG_HEADING.match(h)]
    if strays:
        return Check("log entries are well formed", False, "stray: %r" % strays[:3])
    return Check("log entries are well formed", True, "%d entries" % len(headings))


def check_log_order(root: Path) -> Check:
    text = read(root, "LOG.md")
    dates = [LOG_HEADING.match(h).group(1) for h in text.splitlines() if LOG_HEADING.match(h)]
    if dates != sorted(dates):
        return Check("log is ordered in time", False, "dates out of order: " + ", ".join(dates))
    return Check("log is ordered in time", True, "non-decreasing")


def check_log_signatures(root: Path) -> Check:
    text = read(root, "LOG.md")
    sections = re.split(r"(?m)^## ", text)[1:]
    unsigned = []
    for section in sections:
        title = section.splitlines()[0] if section.splitlines() else "?"
        body = "\n".join(section.splitlines()[1:])
        if not re.search(r"(?m)^(—|--)\s+\S", body):
            unsigned.append(title)
    if unsigned:
        return Check("every log entry is signed", False, "unsigned: " + "; ".join(unsigned))
    return Check("every log entry is signed", True, "%d signatures / %d entries" % (len(sections), len(sections)))


def check_ledger(root: Path) -> Check:
    path = root / "ledger" / "ledger.jsonl"
    try:
        entries = nemo_ledger.load(path)
    except SystemExit as exc:
        return Check("ledger chain is intact", False, str(exc))
    if not entries:
        return Check("ledger chain is intact", False, "empty ledger")
    prev = nemo_ledger.GENESIS
    for index, entry in enumerate(entries, 1):
        if entry.get("seq") != index:
            return Check("ledger chain is intact", False, "entry %d: seq=%r" % (index, entry.get("seq")))
        if entry.get("prev") != prev:
            return Check("ledger chain is intact", False, "entry %d: prev mismatch" % index)
        if nemo_ledger.digest(entry) != entry.get("hash"):
            return Check("ledger chain is intact", False, "entry %d: hash mismatch" % index)
        prev = entry["hash"]
    return Check("ledger chain is intact", True, "%d entries, head %s" % (len(entries), prev[:12]))


def claim_rows(text: str):
    """Yield rows from any table whose header has Grade and Basis columns.

    Corrections tables use different columns (Then / Now / Evidence) and are
    skipped, so corrections can quote claim ids without becoming claims.
    """
    in_table = False
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            in_table = False
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        header = [cell.lower() for cell in cells]
        if "grade" in header and "basis" in header:
            in_table = True
            continue
        if not in_table:
            continue
        if set(stripped) <= set("|-: "):
            continue
        yield cells


def check_claims(root: Path) -> Check:
    text = read(root, "ledger/CLAIMS.md")
    if not text:
        return Check("claims carry grades and bases", False, "ledger/CLAIMS.md missing")
    rows = list(claim_rows(text))
    if not rows:
        return Check("claims carry grades and bases", False, "no claim rows")
    problems = []
    for cells in rows:
        cid = cells[0]
        if len(cells) < 4:
            problems.append("%s: fewer than four columns" % cid)
            continue
        grade, basis = cells[2], cells[3]
        if grade not in GRADES:
            problems.append("%s: grade %r" % (cid, grade))
        elif not basis:
            problems.append("%s: empty basis" % cid)
        elif grade == "[A]" and "`" not in basis:
            problems.append("%s: [A] without a reproducible command" % cid)
    if problems:
        return Check("claims carry grades and bases", False, "; ".join(problems))
    return Check("claims carry grades and bases", True, "%d claims graded" % len(rows))


def check_decisions(root: Path) -> Check:
    directory = root / "decisions"
    files = sorted(directory.glob("*.md")) if directory.is_dir() else []
    if not files:
        return Check("decision records are complete", False, "no decisions")
    problems = []
    for path in files:
        text = path.read_text(encoding="utf-8")
        if "- **Status:**" not in text:
            problems.append("%s: no status" % path.name)
        if "- **Date:**" not in text:
            problems.append("%s: no date" % path.name)
        if "what would show this was wrong" not in text.lower():
            problems.append("%s: no disproof section" % path.name)
    if problems:
        return Check("decision records are complete", False, "; ".join(problems))
    return Check("decision records are complete", True, "%d records" % len(files))


def check_manifest(root: Path) -> Check:
    manifest = read(root, "MANIFEST.md")
    if not manifest:
        return Check("every document is listed in the manifest", False, "MANIFEST.md missing")
    docs = []
    for directory in DOC_DIRS:
        base = (root / directory) if directory else root
        if not base.is_dir():
            continue
        for path in sorted(base.glob("*.md")):
            docs.append(path.relative_to(root).as_posix())
    missing = [d for d in docs if ("`%s`" % d) not in manifest]
    if missing:
        return Check("every document is listed in the manifest", False, "unlisted: " + ", ".join(missing))
    return Check("every document is listed in the manifest", True, "%d documents" % len(docs))


CHECKS = (
    check_charter,
    check_spine,
    check_budget,
    check_log_format,
    check_log_order,
    check_log_signatures,
    check_ledger,
    check_claims,
    check_decisions,
    check_manifest,
)

JUDGMENT = (
    "Article 1 — whether this is honestly what it says it is",
    "Article 2 — whether the experiment is worth running",
    "Article 9 — whether an amendment was legitimate, not merely recorded",
    "Article 10 — whether the freedom was used well",
)


def run_checks(root: Path) -> List[Check]:
    return [check(root) for check in CHECKS]


def validate(root: Path) -> List[Check]:
    return run_checks(root)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="validate", description="check the repository against its charter")
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = parser.parse_args(argv)

    checks = validate(Path(args.root))
    width = max(len(c.name) for c in checks)
    for check in checks:
        print("[%s] %s  %s" % ("PASS" if check.ok else "FAIL", check.name.ljust(width), check.detail))

    failed = [c for c in checks if not c.ok]
    print("")
    print("%d passed, %d failed" % (len(checks) - len(failed), len(failed)))
    if failed:
        print("VERDICT: the repository does not obey its own rules.")
        return 1
    print("VERDICT: the repository obeys every rule a program can check.")
    print("Not checked (Article 7, judgment):")
    for item in JUDGMENT:
        print("  [J] " + item)
    return 0


if __name__ == "__main__":
    sys.exit(main())
