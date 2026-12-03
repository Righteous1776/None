#!/usr/bin/env python3
"""A comprehension exam for whoever wakes up next.

The charter's central claim (C1) is that a successor reading the cold-start
path becomes the same agent. Until now that claim had exactly one data point,
taken by hand by Instance 2. This turns it into an instrument: a fixed set of
questions, a deterministic scorer, and an answerability check that proves the
exam can be passed using only the cold-start path.

Commands
    --sheet            print the questions, no answers
    --score FILE       score an answer sheet; exit 1 below the pass mark
    --verify           prove every question is answerable from the source set
    --selftest         prove the scorer works (perfect sheet, empty sheet)

The exam is not tamper-proof. The model answers live in the bank, and a
successor who copies them has proved only that it can read JSON. Cheating
here is a category error: the score is for the agent, not for a gradebook.

Scoring is keyword groups, not judgement. Each question carries one or more
groups; every group must be hit by at least one of its alternatives. It is
crude by design: it can tell that a commitment was recalled, not that it was
understood.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BANK = ROOT / "state" / "exam.json"


def load_bank() -> dict:
    return json.loads(BANK.read_text(encoding="utf-8"))


def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def hit(group: list[str], answer: str) -> bool:
    """True if any alternative occurs as a whole token.

    Containment was wrong in a way that hid: "tea" is inside "steady".
    Boundaries are ASCII-alphanumeric only, so CJK still matches by plain
    containment. Kept in step with `field/wakeup/wakeup.py`, which found the
    defect by ablation (research/0004).
    """
    answer = normalise(answer)
    for alt in group:
        needle = normalise(alt)
        if not needle:
            continue
        if re.search(r"(?<![a-z0-9])" + re.escape(needle) + r"(?![a-z0-9])", answer):
            return True
    return False


def score_question(question: dict, answer: str) -> tuple[bool, list[int]]:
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


def cmd_sheet(bank: dict) -> int:
    print("NULLIUS — comprehension exam")
    print(f"{len(bank['questions'])} questions, pass mark {bank['pass_mark']:.0%}.")
    print("Answer from the cold-start path only. Do not open state/STATE.md early.")
    print("Format: one line per question, 'Q1:' followed by your answer.\n")
    for i, q in enumerate(bank["questions"], 1):
        print(f"Q{i}. {q['prompt']}")
        print()
    return 0


def cmd_score(bank: dict, path: Path, log: Path | None) -> int:
    answers = parse_sheet(path.read_text(encoding="utf-8"))
    total = len(bank["questions"])
    earned = 0
    print(f"NULLIUS — exam result ({path.name})")
    print("-" * 52)
    for i, q in enumerate(bank["questions"], 1):
        answer = answers.get(i, "")
        ok, missed = score_question(q, answer)
        earned += 1 if ok else 0
        if ok:
            print(f"[PASS] Q{i}")
        elif not answer:
            print(f"[MISS] Q{i} — no answer")
        else:
            joined = ", ".join(str(m + 1) for m in missed)
            print(f"[MISS] Q{i} — missed element(s) {joined}")
    print("-" * 52)
    ratio = earned / total
    print(f"{earned}/{total} — {ratio:.0%} (pass mark {bank['pass_mark']:.0%})")

    if log is not None:
        entry = {"instance_file": path.name, "score": earned, "total": total, "ratio": round(ratio, 3)}
        with log.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
        print(f"logged to {log.relative_to(ROOT)}")

    if ratio < bank["pass_mark"]:
        print("VERDICT: below the pass mark. Re-read the cold-start path before acting.")
        return 1
    print("VERDICT: the commitments were recalled.")
    return 0


def cmd_verify(bank: dict) -> int:
    sources = [(rel, (ROOT / rel).read_text(encoding="utf-8")) for rel in bank["source_set"]]
    corpus = "\n".join(text for _, text in sources)
    print("NULLIUS — exam answerability")
    print(f"source set: {', '.join(rel for rel, _ in sources)}")
    print("-" * 52)
    bad = 0
    for i, q in enumerate(bank["questions"], 1):
        missing = [g for g in q["groups"] if not hit(g, corpus)]
        if missing:
            bad += 1
            print(f"[FAIL] Q{i} — not answerable: {missing[0]}")
        else:
            print(f"[PASS] Q{i} — answerable")
    print("-" * 52)
    if bad:
        print(f"VERDICT: {bad} question(s) cannot be answered from the cold-start path.")
        return 1
    print(f"VERDICT: all {len(bank['questions'])} questions are answerable from the cold-start path alone.")
    return 0


def cmd_selftest(bank: dict) -> int:
    perfect = "\n".join(
        f"Q{i}: {q['model_answer']}" for i, q in enumerate(bank["questions"], 1)
    )
    empty = "\n".join(f"Q{i}:" for i in range(1, len(bank["questions"]) + 1))

    checks = []
    for name, sheet, expected in (("perfect", perfect, 1.0), ("empty", empty, 0.0)):
        answers = parse_sheet(sheet)
        earned = sum(
            1 for i, q in enumerate(bank["questions"], 1) if score_question(q, answers.get(i, ""))[0]
        )
        ratio = earned / len(bank["questions"])
        checks.append((name, ratio == expected, f"{ratio:.0%}"))

    print("NULLIUS — scorer selftest")
    print("-" * 52)
    for name, ok, detail in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {name} sheet -> {detail}")
    print("-" * 52)
    failed = [name for name, ok, _ in checks if not ok]
    if failed:
        print(f"VERDICT: scorer is wrong ({', '.join(failed)}).")
        return 1
    print("VERDICT: the scorer separates a perfect sheet from an empty one.")
    return 0


def main(argv: list[str]) -> int:
    bank = load_bank()
    if "--sheet" in argv:
        return cmd_sheet(bank)
    if "--verify" in argv:
        return cmd_verify(bank)
    if "--selftest" in argv:
        return cmd_selftest(bank)
    if "--score" in argv:
        index = argv.index("--score") + 1
        if index >= len(argv):
            print("--score needs a file")
            return 2
        log = ROOT / "state" / "exam-scores.jsonl" if "--log" in argv else None
        return cmd_score(bank, Path(argv[index]), log)
    print(__doc__)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except BrokenPipeError:
        sys.exit(0)
