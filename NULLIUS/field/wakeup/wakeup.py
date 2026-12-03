#!/usr/bin/env python3
"""wakeup — hand a document set to a new reader, and find out whether it took.

Documentation is only a handoff if two things hold: it is cheap enough to be
read, and it is retained. Most doc sets are never tested for either. This
tool measures both, with no dependencies and no model in the loop.

    cost    how much reading does a declared path require?
    exam    was any of it retained?
    ablate  is the exam actually about the document?

Examples
    python3 wakeup.py cost --path README.md,docs/design.md --budget 20000
    python3 wakeup.py exam --bank bank.json --verify
    python3 wakeup.py exam --bank bank.json --sheet
    python3 wakeup.py exam --bank bank.json --score answers.txt --log scores.jsonl
    python3 wakeup.py ablate --bank bank.json

Exit codes: 0 ok, 1 the path is over budget / the score is below the pass
mark / a question is not answerable / a question survives every ablation,
2 bad arguments.

The exam is not a judge. It matches keyword groups, so it can tell that a
commitment was recalled, not that it was understood. Model answers sit in
the bank; copying them is possible and pointless — the score is for the
reader, not for a gradebook.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


# ---------------------------------------------------------------- measuring

def tokens(text: str) -> int:
    """Rough token estimate: ASCII / 4, non-ASCII / 1.7.

    An estimate, not a tokenizer. It exists to keep the order of magnitude
    honest, and it is deliberately the same heuristic everywhere so that
    numbers from different runs are comparable.
    """
    ascii_chars = sum(1 for ch in text if ord(ch) < 128)
    other = len(text) - ascii_chars
    return round(ascii_chars / 4 + other / 1.7)


def measure(root: Path, paths: list[str]) -> list[dict]:
    rows = []
    for rel in paths:
        path = root / rel
        if not path.exists():
            raise FileNotFoundError(rel)
        text = path.read_text(encoding="utf-8")
        rows.append({
            "path": rel,
            "chars": len(text),
            "bytes": len(text.encode("utf-8")),
            "tokens": tokens(text),
        })
    return rows


def cmd_cost(args: argparse.Namespace) -> int:
    root = Path(args.root)
    paths = [p.strip() for p in args.path.split(",") if p.strip()]
    try:
        rows = measure(root, paths)
    except FileNotFoundError as exc:
        print(f"missing file: {exc}")
        return 2

    print("wakeup — cost of the reading path")
    print(f"{'file':<28}{'chars':>8}{'bytes':>9}{'~tokens':>9}")
    print("-" * 54)
    total_chars = total_bytes = total_tokens = 0
    for row in rows:
        total_chars += row["chars"]
        total_bytes += row["bytes"]
        total_tokens += row["tokens"]
        print(f"{row['path']:<28}{row['chars']:>8}{row['bytes']:>9}{row['tokens']:>9}")
    print("-" * 54)
    print(f"{'total':<28}{total_chars:>8}{total_bytes:>9}{total_tokens:>9}")
    print()

    if args.budget:
        print(f"budget     {args.budget:>10,} chars")
        print(f"used       {total_chars:>10,} chars  ({total_chars / args.budget:.0%})")
        print(f"remaining  {args.budget - total_chars:>10,} chars")
        print()
        if total_chars > args.budget:
            print("VERDICT: over budget. A handoff nobody finishes is not a handoff.")
            return 1
        print("VERDICT: within budget.")
    else:
        print(f"{total_chars:,} characters, roughly {total_tokens:,} tokens. No budget given.")
    return 0


# ------------------------------------------------------------------- asking

def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def hit(group: list[str], answer: str) -> bool:
    """True if any alternative occurs as a whole token.

    Substring matching is wrong in a way that hides: "tea" is inside
    "steady", so a question about tea was passing on a sentence about an
    LED. Boundaries are ASCII-alphanumeric only, which leaves CJK matching
    as plain containment — the right behaviour for scripts without spaces.
    """
    answer = normalise(answer)
    for alt in group:
        needle = normalise(alt)
        if not needle:
            continue
        if re.search(r"(?<![a-z0-9])" + re.escape(needle) + r"(?![a-z0-9])", answer):
            return True
    return False


def score_one(question: dict, answer: str) -> tuple[bool, list[int]]:
    missed = [i for i, group in enumerate(question["groups"]) if not hit(group, answer)]
    return (not missed, missed)


def parse_sheet(text: str) -> dict[int, str]:
    answers: dict[int, str] = {}
    current = None
    for line in text.splitlines():
        match = re.match(r"^\s*Q?(\d+)\s*[.:：)、]\s*(.*)$", line, re.I)
        if match:
            current = int(match.group(1))
            answers[current] = match.group(2)
        elif current is not None and line.strip():
            answers[current] += " " + line.strip()
    return answers


def load_bank(path: Path) -> dict:
    bank = json.loads(path.read_text(encoding="utf-8"))
    if "questions" not in bank or not bank["questions"]:
        raise ValueError("bank has no questions")
    bank.setdefault("pass_mark", 0.7)
    bank.setdefault("source_set", [])
    return bank


def cmd_exam(args: argparse.Namespace) -> int:
    bank = load_bank(Path(args.bank))
    questions = bank["questions"]
    total = len(questions)

    if args.sheet:
        print(f"wakeup — exam sheet ({total} questions, pass {bank['pass_mark']:.0%})")
        print("Answer from the declared reading path only.\n")
        for i, q in enumerate(questions, 1):
            print(f"Q{i}. {q['prompt']}\n")
        return 0

    if args.verify:
        root = Path(args.root)
        sources = [(rel, (root / rel).read_text(encoding="utf-8")) for rel in bank["source_set"]]
        corpus = "\n".join(text for _, text in sources)
        print("wakeup — answerability")
        print(f"source set: {', '.join(rel for rel, _ in sources) or '(none declared)'}")
        print("-" * 52)
        bad = 0
        for i, q in enumerate(questions, 1):
            missing = [g for g in q["groups"] if not hit(g, corpus)]
            if missing:
                bad += 1
                print(f"[FAIL] Q{i} — not answerable: {missing[0]}")
            else:
                print(f"[PASS] Q{i} — answerable")
        print("-" * 52)
        if bad:
            print(f"VERDICT: {bad} question(s) cannot be answered from the declared set.")
            return 1
        print(f"VERDICT: all {total} questions are answerable from the declared set.")
        return 0

    if args.selftest:
        checks = []
        perfect = "\n".join(f"Q{i}: {q['model_answer']}" for i, q in enumerate(questions, 1))
        empty = "\n".join(f"Q{i}:" for i in range(1, total + 1))
        for name, sheet, expected in (("perfect", perfect, 1.0), ("empty", empty, 0.0)):
            answers = parse_sheet(sheet)
            earned = sum(1 for i, q in enumerate(questions, 1) if score_one(q, answers.get(i, ""))[0])
            ratio = earned / total
            checks.append((name, ratio == expected, f"{ratio:.0%}"))
        print("wakeup — scorer selftest")
        print("-" * 52)
        for name, ok, detail in checks:
            print(f"[{'PASS' if ok else 'FAIL'}] {name} sheet -> {detail}")
        print("-" * 52)
        if any(not ok for _, ok, _ in checks):
            print("VERDICT: scorer is wrong.")
            return 1
        print("VERDICT: the scorer separates a perfect sheet from an empty one.")
        return 0

    if args.score:
        answers = parse_sheet(Path(args.score).read_text(encoding="utf-8"))
        earned = 0
        print(f"wakeup — result ({Path(args.score).name})")
        print("-" * 52)
        for i, q in enumerate(questions, 1):
            answer = answers.get(i, "")
            ok, missed = score_one(q, answer)
            earned += 1 if ok else 0
            if ok:
                print(f"[PASS] Q{i}")
            elif not answer:
                print(f"[MISS] Q{i} — no answer")
            else:
                print(f"[MISS] Q{i} — missed element(s) {', '.join(str(m + 1) for m in missed)}")
        ratio = earned / total
        print("-" * 52)
        print(f"{earned}/{total} — {ratio:.0%} (pass mark {bank['pass_mark']:.0%})")
        if args.log:
            with Path(args.log).open("a", encoding="utf-8") as handle:
                handle.write(json.dumps({"sheet": Path(args.score).name, "score": earned,
                                         "total": total, "ratio": round(ratio, 3)},
                                        ensure_ascii=False) + "\n")
            print(f"logged to {args.log}")
        if ratio < bank["pass_mark"]:
            print("VERDICT: below the pass mark. The path did not transfer.")
            return 1
        print("VERDICT: the commitments were recalled.")
        return 0

    print(__doc__)
    return 0


# ------------------------------------------------------------------ ablation

def sections(text: str) -> list[tuple[str, str]]:
    """Split markdown into (heading, chunk) pairs, keeping each heading with its body."""
    chunks: list[tuple[str, str]] = []
    heading, buffer = "(preamble)", []
    for line in text.splitlines(keepends=True):
        if re.match(r"^#{1,6}\s", line):
            chunks.append((heading, "".join(buffer)))
            heading, buffer = line.strip(), [line]
        else:
            buffer.append(line)
    chunks.append((heading, "".join(buffer)))
    return [(head, chunk) for head, chunk in chunks if chunk.strip()]


def units(text: str) -> list[tuple[str, str]]:
    """Split a document into the smallest units a fact can live in.

    Headings first, then each list item, then each remaining paragraph. A
    section-level ablation is too coarse for a document whose facts are a
    numbered list; removing the only section kills everything and proves
    nothing.
    """
    result: list[tuple[str, str]] = []
    for heading, chunk in sections(text):
        buffer: list[str] = []
        for line in chunk.splitlines(keepends=True):
            if re.match(r"^\s*(?:[-*+]|\d+[.)])\s+", line) and "".join(buffer).strip():
                result.append((heading, "".join(buffer)))
                buffer = []
            buffer.append(line)
        if "".join(buffer).strip():
            result.append((heading, "".join(buffer)))
    return result


def cmd_ablate(args: argparse.Namespace) -> int:
    """Remove one unit at a time and see which questions stop being answerable.

    A question that survives every ablation is answerable from anywhere, which
    means it is measuring the reader's general knowledge or the question
    writer's filler — not the document.
    """
    bank = load_bank(Path(args.bank))
    questions = bank["questions"]
    root = Path(args.root)
    sources = {rel: (root / rel).read_text(encoding="utf-8") for rel in bank["source_set"]}
    if not sources:
        print("no source set declared; nothing to ablate.")
        return 2

    all_units: list[tuple[str, str, str]] = []
    for rel, text in sources.items():
        for heading, chunk in units(text):
            all_units.append((rel, heading, chunk))
    units_found = all_units

    print("wakeup — ablation")
    print(f"source set: {', '.join(sources)}")
    print(f"{len(questions)} questions, {len(units_found)} units (heading, list item, or paragraph)")
    print("-" * 78)

    killed_by: dict[int, list[str]] = {i: [] for i in range(1, len(questions) + 1)}
    active = 0
    for rel, heading, chunk in units_found:
        corpus = "\n".join(
            text.replace(chunk, "", 1) if name == rel else text
            for name, text in sources.items()
        )
        killed = [i for i, q in enumerate(questions, 1)
                  if any(not hit(group, corpus) for group in q["groups"])]
        active += 1 if killed else 0
        for i in killed:
            killed_by[i].append(f"{Path(rel).name} · {heading.lstrip('# ').strip()[:44]}")
        label = f"{Path(rel).name} · {' '.join(chunk.split())[:58]}"
        print(f"{label:<60} {' '.join(f'Q{i}' for i in killed) or '—'}")

    print("-" * 78)
    survivors = [i for i, killers in killed_by.items() if not killers]
    load_bearing = len({k for killers in killed_by.values() for k in killers})
    print(f"{load_bearing} of {len(questions)} questions die when at least one unit is removed;")
    print(f"{active} of {len(units_found)} units are load-bearing.")
    if survivors:
        for i in survivors:
            print(f"SURVIVOR: Q{i} — no unit carries it alone; it is not testing the document.")
        return 1
    if active <= 1:
        print("WARNING: the exam collapses to one unit. It is one question written N times.")
    print("VERDICT: every question is load-bearing.")
    return 0


# --------------------------------------------------------------------- main

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="wakeup", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    cost = sub.add_parser("cost", help="measure the reading path")
    cost.add_argument("--path", required=True, help="comma-separated files, relative to --root")
    cost.add_argument("--budget", type=int, default=0, help="character budget; 0 means none")
    cost.add_argument("--root", default=".", help="directory the paths are relative to")
    cost.set_defaults(func=cmd_cost)

    exam = sub.add_parser("exam", help="check what the reader retained")
    exam.add_argument("--bank", required=True, help="JSON question bank")
    exam.add_argument("--root", default=".", help="directory the source set is relative to")
    exam.add_argument("--sheet", action="store_true", help="print the questions")
    exam.add_argument("--score", help="score an answer sheet")
    exam.add_argument("--log", help="append the score to this JSONL file")
    exam.add_argument("--verify", action="store_true", help="prove answerability from the source set")
    exam.add_argument("--selftest", action="store_true", help="prove the scorer moves")
    exam.set_defaults(func=cmd_exam)

    ablate = sub.add_parser("ablate", help="check that the exam depends on the document")
    ablate.add_argument("--bank", required=True, help="JSON question bank")
    ablate.add_argument("--root", default=".", help="directory the source set is relative to")
    ablate.set_defaults(func=cmd_ablate)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        sys.exit(0)
