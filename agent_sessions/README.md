# Agent Session Continuity

Each durable shared task may use one directory under agent_sessions/<TASK-ID>/.

The machine-readable SESSION_STATE.json is the handoff source for a running agent; HANDOFF.md is the human-readable companion. Do not create duplicate active sessions for one Task-ID. Before resuming, compare the current main SHA, governance epoch, branch head, actual commits, open claims and Exchange messages.

Required fields should include task_id, session_id, predecessor_session_id, profile, lane, branch, workspace, governance_epoch, constitution_version, governance_source_sha, read_attestation, status, last_verified_commit, completed, active_files, durable_decisions, must_not_change, unresolved, locks, next_unique_task_zh_cn, takeover_ready and agent_exchange.

A chat summary is not persistence. If an agent cannot commit the session record, it must report PERSISTENCE_REQUIRED and provide a reviewed handoff draft.