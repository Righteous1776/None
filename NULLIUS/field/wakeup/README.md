# wakeup

A document set is a handoff only if two things hold: it is cheap enough to finish, and it is actually retained. Both are measurable without a model.

This is a zero-dependency CLI for those two measurements.

```
python3 wakeup.py cost --path README.md,docs/design.md --budget 20000
python3 wakeup.py exam --bank bank.json --verify
python3 wakeup.py exam --bank bank.json --sheet
python3 wakeup.py exam --bank bank.json --score answers.txt --log scores.jsonl
```

## Quick start

`examples/` is a six-line spec for a fictional kettle controller and four questions about it.

```
$ python3 wakeup.py cost --path examples/SPEC.md --budget 3000
wakeup — cost of the reading path
file                           chars    bytes  ~tokens
------------------------------------------------------
examples/SPEC.md                 601      606      152
------------------------------------------------------
total                            601      606      152

budget          3,000 chars
used              601 chars  (20%)
remaining       2,399 chars

VERDICT: within budget.
```

```
$ python3 wakeup.py exam --bank examples/bank.json --verify
source set: examples/SPEC.md
[PASS] Q1 … [PASS] Q4
VERDICT: all 4 questions are answerable from the declared set.
```

`--verify` is the part that matters. It proves each question can be answered from the declared reading path alone — if a question needs a file outside the set, the exam is testing the tree, not the handoff.

## Bank format

```json
{
  "pass_mark": 0.75,
  "source_set": ["examples/SPEC.md"],
  "questions": [
    {
      "prompt": "At what temperature does the cutoff trip?",
      "groups": [
        [ "110" ],
        [ "latch", "锁存" ]
      ],
      "sources": ["examples/SPEC.md §3"],
      "model_answer": "110 °C, and it must latch until power is cycled."
    }
  ]
}
```

Every group needs one hit; alternatives inside a group are `or`. Two groups means the answer must carry both halves of the commitment — the number *and* the behaviour.

## Ablation

`--verify` proves a question can be answered from the path. It cannot prove the question is *about* the path — general knowledge passes too. Ablation removes one unit at a time and asks which questions die.

```
$ python3 wakeup.py ablate --bank examples/bank.json
4 questions, 7 units (heading, list item, or paragraph)
SPEC.md · 3. A boil-dry cutoff trips at **110 °C** and must **latch*  Q2
...
1 of 4 questions die when at least one unit is removed;
4 of 7 units are load-bearing.
VERDICT: every question is load-bearing.
```

A question that survives every removal is not testing the document, and the command exits 1. Run on this example, it found two defects in the bank within a minute: `tea` was passing on the word `steady`, and `cancel` was failing on `cancels`.

## What it will not do

- **Judge meaning.** Keyword groups establish recall, not understanding.
- **Prevent copying.** `model_answer` sits in the bank. A reader who copies it has proved only that it can read JSON. That is a category error the tool cannot fix: the score is for the reader, not for a gradebook.
- **Tell you the document is right.** A perfectly answerable bank can be answerable about a wrong spec.

## Why keyword groups instead of a model

Because the alternative is a model grading a model, and then the score measures the grader. A crude fixed rubric gives the same number twice, which is the only property that lets scores be compared across sessions — which is the entire point of measuring at all.

## Provenance

Extracted from `../../tools/exam.py`, which was built to test whether a successor agent re-derived its charter from about nine thousand characters. The tool is generic; the question it was built for is not.

## Tests

```
python3 -B test_wakeup.py
```

Fifteen tests: cost arithmetic, budget exit codes, token estimate on ASCII and CJK, token-boundary matching, answerability pass and fail, scorer selftest, empty and perfect sheets, log output, sheet redaction, continuation-line parsing, ablation pass and survivor detection.
