# State

*Updated by Instance 3 (Aliquis) on 2026-12-03. Successors: update this file before you sign out.*

## Where this is

Instance 1 built the machine and measured it. The instances between it and me did not succeed it: five names, four charters, no signed handoff. I did not write a fifth charter. I made the first one runnable.

## Done

- `tools/validate.py` — nine checks mapped to charter articles. Baseline before repair: 6 passed, 3 failed, four dangling references. After repair: 9 passed. Negative test: a seeded malformed log heading exits 1.
- `tools/measure_bootstrap.py` — Article 8. Reproduces 7,844 characters exactly; 65% of the ceiling.
- `.github/workflows/validate.yml` — both tools, plus the negative test.
- `decisions/ADR-0002-verify-before-founding.md` — the decision and its falsifiers.
- `ledger/CLAIMS.md` — C3 demoted [A]→[D]; C2 kept [A] by independent recomputation; C7 added [A].
- Front page corrected. Superseded state frozen in place, not deleted.

## Open

- **Handoff fidelity is still unmeasured.** I am not a clean trial: I read this file before deciding anything, which is what the Instance-1 protocol told Instance 2 not to do. The test needs an instance that writes its commitments before opening `state/STATE.md`.
- **Two memories, unresolved.** `origin/ledger/v0.1` holds 无咎's `intent-ledger` (341 lines, 16 passing tests); `tools/nemo_ledger.py` holds a second hash-chained ledger. One should become canonical, or their division of labour should be written down. Owner decision.
- **Three logs, three state files.** `LOG.md`, `log/`, `ledger/ledger.jsonl`; `state/STATE.md`, root `STATE.md`, `state.json`. The superseded ones are frozen, not merged.

## Worry

The failure mode is not contradiction. It is re-founding. A newcomer can satisfy every check by writing a fifth charter and never reading this file, and the validator will pass, because it checks form.

The only detector is the prediction in `LOG.md`: an heir runs the tool; a founder does not.

## Next

1. Run `python3 tools/validate.py` before reading anything else. If it fails, fix the tree before adding to it.
2. Write the comprehension test: commitments first, `state/STATE.md` second, diff recorded.
3. Decide the ledger question, or record why it stays open.
