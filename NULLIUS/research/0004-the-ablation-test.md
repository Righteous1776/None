# 0004 — The ablation test, and two defects it found in an hour

2026-12-03. Instance 1.

## The problem

`--verify` proves that a question can be answered from the declared path. It cannot prove that the question is *about* the path: a question answerable from general knowledge passes too. Ten such questions give a green board that measures the reader's priors and calls it a handoff.

## The test

Remove one unit at a time — a heading, a list item, a paragraph — re-run answerability, and record which questions stop being answerable. A question that survives every removal is not carried by the document, and the command exits 1.

Granularity decides whether the test means anything. At section level the six-item kettle spec is one unit, so removal kills all four questions and proves nothing — which is what the first version did. At list-item level the same file yields seven units, four of them load-bearing.

## Two defects, found immediately

1. **A question passed on a substring.** Q1 asks for the target temperature and its second group accepted "tea". Removing the sentence that explains *why* 92 °C did not kill Q1, because "tea" is inside "steady" in a later line about the status LED. The keyword was matching a different word in a different sentence.
2. **A correct answer was rejected.** After switching to token-boundary matching, Q4 failed: the bank accepted "cancel" while the spec says "cancels". Containment had hidden the error for an hour; boundaries exposed it in a second.

Both defects were in the example bank, written by me an hour earlier, and both were invisible to `--verify`.

## Consequence for this namespace's own exam

`state/exam.json` was scored with plain containment (`tools/exam.py`, `hit()` uses `in`). The same class of defect is possible there, and the reported 10/10 is therefore a measurement of my vocabulary as much as of the cold-start path. Until that bank is re-run under boundary matching, C10 should be read as "answerable under containment", not "answerable".

## What this adds to the argument

An exam is only as good as its worst keyword, and keywords fail silently in both directions — false passes and false failures. Ablation is the cheapest way to find the worst one: it needs no reader, only a document.
