# Submission Flow

1. Fetch latest trusted main and record its full 40-character SHA.
2. Create agent-drop/<agent-id>/<task-id> from current main.
3. Create AGENT_INBOX/submissions/<agent-id>/<task-id>/.
4. Fill all six required files; use a unified UTF-8 diff or a substantive NO_PATCH explanation for research-only submissions.
5. Include exact base SHA, task scope, protected surfaces, dependencies, known overlaps and actual test status.
6. Run python AGENT_INBOX/tools/study_gate.py --repo . --record <submission>/STUDY_RECORD.json.
7. Run python AGENT_INBOX/tools/inbox_gate.py --repo . --submission <submission>.
8. Commit only that submission directory to the agent-drop branch and open a Draft PR titled [AGENT-DROP] <agent-id> / <task-id>.
9. Report exact branch, commit, PR and gate output. If no Git/write tool is available, status is READY_FOR_HANDOFF, not DROPPED.

Governor triage and main integration are separate. An Inbox-only merge may preserve a proposal record but does not apply the proposed patch to shared content.