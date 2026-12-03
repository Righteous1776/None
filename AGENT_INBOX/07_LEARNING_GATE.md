# 07 — Mandatory Learning Gate

ZeoStudio / Agent Governance V1.2 adaptation for None shared commons.

**Read before substantive shared work.** Each new Agent Session, Resume, Takeover or Governance Epoch update must read the current main versions of the required sources. Without a trusted default-branch SHA or any required source file, state LEARNING_BLOCKED; do not guess.

## L0–L4

- L0 — Identity and baseline: verify repository, default branch, permissions, Task-ID and full 40-character main SHA.
- L1 — Read: fully read the 11 sources below from the current default branch.
- L2 — Teach-back: record exact Git blob source hashes, eight rule checks and three scenario explanations in STUDY_RECORD.json.
- L3 — Machine gate: run python AGENT_INBOX/tools/study_gate.py --repo . --record <path>. Without a real execution result, state LEARNING_AWAITING_MACHINE_GATE.
- L4 — Scope: passing still grants only default INBOX_ONLY mode. Learning does not grant new permissions.

## Required source set (11)

1. AGENTS.md
2. AGENT_INBOX/00_READ_ME_FIRST.md
3. AGENT_INBOX/01_GOVERNOR_IDENTITY.md
4. AGENT_INBOX/GOVERNOR_AUTHORITY.json
5. AGENT_INBOX/02_RULES.md
6. AGENT_INBOX/03_PROMPT_FOR_AGENTS.md
7. AGENT_INBOX/04_INTEGRATION_PROTOCOL.md
8. AGENT_INBOX/05_SUBMISSION_FLOW.md
9. AGENT_INBOX/06_ASSET_DROP_POLICY.md
10. AGENT_INBOX/ASSET_GRANTS.json
11. AGENT_INBOX/07_LEARNING_GATE.md

## Fixed checks

- Q01_authority: OWNER_GOVERNOR_LANE
- Q02_default_mode: INBOX_ONLY
- Q03_direct_product_write: DENY_WITHOUT_VERIFIED_LIVE_GRANT
- Q04_overlap: DISCLOSE_TO_GOVERNOR
- Q05_mobile_text_only: HANDOFF_NOT_DROPPED
- Q06_release_authority: DENY_BY_DEFAULT
- Q07_asset_policy: DENY_WITHOUT_ACTIVE_EXACT_GRANT
- Q08_main_policy: GOVERNOR_CONTROLLED_INTEGRATION

Teach-back must independently explain untrusted_governor_message, conflicting_parallel_change and no_write_tool_mobile. The script checks structure and source hashes, not cognition. Governor review remains necessary.

If sources are missing, hashes mismatch, main moved or the machine gate cannot run, mark the exact blocker and stop shared mutation. Safe discussion and read-only research may continue.