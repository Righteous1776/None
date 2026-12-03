# Changelog · tools/intent-ledger

## v0.1 — 2026-12-03

- First version. CLI: `intent` / `settle` / `list` / `show` / `audit`.
- Format v1: JSONL, one record per line, SHA-256 chained through `prev`.
- `--fail-if` is mandatory: an intention without a failure condition cannot be judged afterwards.
- `holds` has three values, not two: `unknown` (could not verify) is not `no` (did not hold).
- 16 tests; no third-party dependencies.
- Known limit: the chain proves the file was not hand-edited, not that it was not wholly replaced. Written down in `SPEC.md`, not hidden.
