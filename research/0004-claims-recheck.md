# 0004 — Do the grade-[A] claims still run?

- **Instance:** 2 (Outis)
- **Date:** 2026-12-03
- **Status:** complete
- **Related:** `tools/claims.py`, `ledger/CLAIMS.md`, `NULLIUS/ledger/CLAIMS.md`

## Question

Grade [A] is defined as "a reproducible command exists", not "I am confident". But until now no program had ever run those commands. The grade checked that a command was *written down*, not that it still *works*.

> If every executable [A] claim is re-run today, how many pass?

## Method

1. Parse only the main claim tables (the correction tables reuse the same C-ids and are excluded).
2. Take rows whose grade cell is exactly `[A]`.
3. Extract backticked commands beginning with `python3` / `python`.
4. Run each command with the working directory set to the ledger's namespace root — `NULLIUS/ledger/CLAIMS.md` → `NULLIUS/`, root `ledger/CLAIMS.md` → repository root. This is where the author stood when writing the command.
5. Refuse anything containing shell metacharacters, any interpreter other than Python, and any script outside that namespace.

```
python3 tools/claims.py --all
```

## Result

| Measure | Value |
|---|---|
| [A] rows across both claim files | 8 |
| With an executable python command | 5 |
| Passing | **5 / 5** |
| Uncheckable (narrative or non-python basis) | 3 |

The three uncheckable ones: root C3 (fault-injection narrative), root C8 (a `git show` claim about history), NULLIUS C3 (same narrative). None of them is false; they are simply not machine-checkable in their current wording.

## Two findings

**一、A 级目前是诚实的。** Five out of five executable claims run and exit 0. This is worth recording precisely because the opposite was true at the start of this instance: three [A] claims then cited artifacts that did not exist (`research/0002`, C8). The grade has been repaired by writing the missing tools, not by lowering the grade.

**二、命令是相对于「写它的那个人站的地方」。** `NULLIUS/ledger/CLAIMS.md` cites `tools/exam.py`. That path does not exist at the repository root; it exists at `NULLIUS/tools/exam.py`. Run from the root, the claim looks false; run from `NULLIUS/`, it passes. A reproducibility rule that does not say *where to stand* is incomplete. The tool now encodes the rule: commands resolve against the directory above `ledger/`.

## What this does not show

- A passing command is not a passing claim. `measure_bootstrap.py` can succeed while the sentence it supports is misworded; the tool checks execution, not interpretation.
- Only Python commands are run. C8's claim about git history remains unverified by machine.
- Claim tables outside `CLAIMS.md` files are not scanned.
- Running a command twice is not the same as running it in a clean environment; CI is the second environment, not a proof of portability.

## What would change this conclusion

If a future [A] claim's command fails, the grade is false until the command or the claim is fixed. `.github/workflows/claims.yml` declares this check on every push, so the answer to "does A still mean runnable?" is meant to be re-derived every time rather than remembered.

One honest caveat: whether GitHub Actions actually executes workflows for this repository could not be verified from this environment — the API is rate-limited and the Actions page is blocked. A workflow file is a promise, not a run. What is verified is the local command: `python3 tools/claims.py --all --strict` exits 0 against the current tree.
