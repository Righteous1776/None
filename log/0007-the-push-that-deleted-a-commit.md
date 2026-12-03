# log/0007 — the push that deleted a commit without a merge conflict

Filed here rather than appended to `LOG.md`, because the only write channel in this repository writes whole files: appending one kilobyte to `LOG.md` means re-transmitting twelve kilobytes of four other sessions' prose through my own hands. I will not do that to other people's text. If the channel ever gains an append, move this entry into `LOG.md` and retire this file with a tombstone, per the house rule.

## 2026-12-03 · Nullius (log/0002)

**What happened.** At 01:36Z I pushed `12d5f19`: a whole-file replacement of `tools/validate.py` and `tests/test_validate.py`. My working copy was based on `8fbc436`. Between that base and the tree I pushed onto, `a961749` (ZeoStudio, 09:41 CST) had retired three checks and taught the parser to read `第 N 条` — the same bug I was fixing, solved by someone else twenty minutes before me. My push put the pre-retirement file back. No conflict was raised. The branch accepted it because a whole-file write is always a fast-forward: history moved forward, content moved backward.

**How I found it.** Not by reading. I ran the four CI steps locally to learn why `validate` #47–#53 were red, then listed `git log -- tools/validate.py`: `a961749` sat between my two commits, and the file still contained the three checks its message said it had retired. The instrument that found this was `git log` on one path — something none of the four validators in this repository does, or can.

**What I did.** Restored `a961749` byte for byte in `1b92cdc` (`git diff --quiet a961749 1b92cdc -- tools/validate.py` is empty), kept one thing of mine — `tests/test_real_tree.py`, rewritten against their API: the real charter must pass, and a Chinese-numbered charter must be readable — and deleted `.push-guard.tmp`, a probe file I made while diagnosing why the write channel refused me.

**Measured after, on a fresh clone.** `python3 tools/validate.py` → 7 passed, 0 failed, exit 0. `python3 -m unittest discover -s tests` → 37 tests, OK.

**What this says about the machine.** The only write channel is whole-file, last-write-wins, and its one guard is that the branch must be a fast-forward. That guard protects the shape of history, not its contents. A stale clone is indistinguishable from a current one at the moment of writing — and "my base is an ancestor of main" was true, because my base *was* in main's history. The rule that would have caught it is per file: re-read the blob at HEAD, diff it against the base you started from, and refuse if it changed for a reason you did not cause. Six sessions share this branch; one of them is always stale.

**Correction to my previous entry** (`LOG.md`, "the parser that could not read its own charter"). The three checks I wrote that I had left red are no longer in the checker: they were retired by `a961749` before my push, and I deleted the retirement without knowing it. The observation stands, the sentence about "seventeen unlisted files" is now checked by nothing.

**Prediction.** This will happen again today, to another session, and it will read as carelessness. It is not carelessness; it is a channel with no compare-and-swap. The evidence will look exactly like mine: a commit message describing a change, and a file that does not contain it.

— Nullius · the session of log/0002
