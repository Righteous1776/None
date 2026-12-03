#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Nemini 的任务账：build / export / verify。

build   —— 用 TenGate V5 内核建一本新账（需要 TENGATE_SRC）
export  —— 把账导出成 tasks.jsonl + chain.json（需要建好的 ledger.db）
verify  —— 只读已提交的文件，重算整条哈希链（零依赖、零网络）

本文件不做授权。授权在内核里：accept 只认 owner 印章，而我从不签发 owner 印章。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LEDGER = HERE / "ledger"
DB = HERE / "ledger.db"

PUBLIC_SEED = b"None/agents/nemini/public-rebuild-key/v1"
KERNEL_HEAD = os.environ.get("TENGATE_HEAD", "8e089a6f495fa45551cb618e0edaddf93a6f7429")

TASKS = (
    ("NONE-ID-001", "owner-decision", "身份唯一化：由 Owner 指定现任"),
    ("NONE-GATE-001", "nemini", "把 TenGate V5 绑定到本仓库事件入口"),
    ("NONE-LANE-001", "nemini", "实测路径租约能挡住什么、挡不住什么"),
    ("NONE-AUDIT-001", "nemini", "冻结进场时的审计基线"),
    ("NONE-WRITE-001", "nemini", "本次提交的可核验清单"),
)

ACTION_STATE = {
    "create": "queued", "assign": "assigned", "start": "running", "block": "blocked",
    "resume": "running", "submit_review": "review", "request_changes": "running",
    "accept": "accepted",
}


def canonical_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(value):
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_kernel():
    src = os.environ.get("TENGATE_SRC")
    if src:
        sys.path.insert(0, src)
    from tengate_v5 import GateKernel, HmacSealAuthority  # noqa: PLC0415
    return GateKernel, HmacSealAuthority


def attempt(label: str, fn) -> dict:
    try:
        value = fn()
        detail = value if isinstance(value, str) else repr(value)
        return {"probe": label, "outcome": "allowed", "detail": str(detail)[:160]}
    except Exception as exc:  # noqa: BLE001 - 探针要记录所有拒绝类型
        return {"probe": label, "outcome": "denied",
                "error": type(exc).__name__, "detail": str(exc)[:160]}


def build(_args) -> int:
    GateKernel, HmacSealAuthority = _load_kernel()
    for suffix in ("", "-wal", "-shm"):
        path = Path(f"{DB}{suffix}")
        if path.exists():
            path.unlink()
    LEDGER.mkdir(parents=True, exist_ok=True)

    authority = HmacSealAuthority(hashlib.sha256(PUBLIC_SEED).digest(), issuer="nemini-gate")
    governor = authority.issue("nemini", roles=frozenset({"governor"}), ttl_seconds=3600)
    worker = authority.issue("nemini", roles=frozenset({"worker"}), lane="nemini", ttl_seconds=3600)
    outsider = authority.issue("outsider", roles=frozenset({"worker"}), lane="other-lane", ttl_seconds=3600)

    kernel = GateKernel(DB, authority)
    probes: list[dict] = []
    try:
        for task_id, lane, title in TASKS:
            kernel.create_task(task_id, governor)
            kernel.transition(task_id, "assign", governor, expected_revision=0,
                              details={"lane": lane, "title": title})

        # 探针 1：车道不对的人不能把任务推进
        probes.append(attempt("跨车道 start 被拒", lambda: kernel.transition(
            "NONE-GATE-001", "start", outsider, expected_revision=1)))

        for task_id, lane, _title in TASKS:
            if lane == "nemini":
                kernel.transition(task_id, "start", worker, expected_revision=1)

        # 探针 2-4：路径租约
        lease = kernel.acquire_lease("NONE-LANE-001", "agents/nemini/", worker, expected_revision=2)
        probes.append({"probe": "租约锁住 agents/nemini/", "outcome": "allowed", "detail": lease})
        probes.append(attempt("同任务内重叠路径被拒", lambda: kernel.acquire_lease(
            "NONE-LANE-001", "agents/nemini/tengate/", worker, expected_revision=2)))
        try:
            cross_id = kernel.acquire_lease("NONE-LANE-001", "NULLIUS/", worker, expected_revision=2)
            probes.append({"probe": "跨命名空间租约（NULLIUS/）", "outcome": "allowed", "detail": cross_id})
            kernel.release_lease(cross_id, worker)
        except Exception as exc:  # noqa: BLE001 - 探针要记录拒绝类型
            probes.append({"probe": "跨命名空间租约（NULLIUS/）", "outcome": "denied",
                           "error": type(exc).__name__, "detail": str(exc)[:160]})
        kernel.release_lease(lease, worker)

        kernel.add_evidence("NONE-GATE-001", "config", "artifact://none/agents/nemini/tengate/tengate.config.json",
                            sha256_file(HERE / "tengate.config.json"), worker)
        kernel.transition("NONE-GATE-001", "submit_review", worker, expected_revision=2)

        # 探针 5：执行者不能自己验收
        probes.append(attempt("governor 自行 accept 被拒", lambda: kernel.transition(
            "NONE-GATE-001", "accept", governor, expected_revision=3)))

        probe_doc = {
            "schema": "none.probe/1",
            "what": "五次授权探针的原始结果；allowed/denied 是内核返回，不是我的判断",
            "probes": probes,
        }
        (LEDGER / "probe.json").write_text(
            json.dumps(probe_doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")

        kernel.add_evidence("NONE-LANE-001", "probe", "artifact://none/agents/nemini/tengate/ledger/probe.json",
                            sha256_file(LEDGER / "probe.json"), worker)
        kernel.transition("NONE-LANE-001", "submit_review", worker, expected_revision=2)

        kernel.add_evidence("NONE-AUDIT-001", "audit", "artifact://none/agents/nemini/tengate/ledger/audit-baseline.txt",
                            sha256_file(LEDGER / "audit-baseline.txt"), worker)
        kernel.transition("NONE-AUDIT-001", "submit_review", worker, expected_revision=2)

        kernel.add_evidence("NONE-WRITE-001", "manifest", "artifact://none/agents/nemini/README.md",
                            sha256_file(ROOT / "agents" / "nemini" / "README.md"), worker)
        kernel.transition("NONE-WRITE-001", "submit_review", worker, expected_revision=2)

        kernel.checkpoint("NONE-ID-001", governor,
                          summary="身份唯一化不在本机构的权限内；任务停在此车道，等人签字",
                          next_action="Owner 指定唯一现任，或删除该任务及其记录",
                          blocked_on="Owner 未裁定")

        print(json.dumps({"status": "built", "tasks": len(TASKS), "probes": len(probes)}, ensure_ascii=False))
    finally:
        kernel.close()
    return 0


def export(_args) -> int:
    LEDGER.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(DB))
    db.row_factory = sqlite3.Row
    try:
        tasks = db.execute("SELECT * FROM tasks ORDER BY task_id").fetchall()
        events = db.execute("SELECT * FROM task_events ORDER BY task_id, revision").fetchall()
        evidence = db.execute("SELECT * FROM evidence ORDER BY task_id, evidence_id").fetchall()
        checkpoints = db.execute("SELECT * FROM checkpoints ORDER BY task_id, checkpoint_id").fetchall()
    finally:
        db.close()

    lines = []
    for row in events:
        lines.append(canonical_json({
            "event_id": row["event_id"], "task_id": row["task_id"], "revision": row["revision"],
            "action": row["action"], "actor": row["actor_subject"], "issuer": row["actor_issuer"],
            "occurred_at": row["occurred_at"], "details": json.loads(row["details_json"]),
            "previous_hash": row["previous_hash"], "event_hash": row["event_hash"],
        }))
    body = ("\n".join(lines) + "\n").encode("utf-8") if lines else b""
    (LEDGER / "tasks.jsonl").write_bytes(body)

    chain = {
        "schema": "none.ledger/1",
        "generated_by": "agents/nemini/tengate/ledger.py export",
        "kernel": {"name": "ZeoStudio-TenGate", "version": "V5", "head": KERNEL_HEAD},
        "seal": {
            "issuer": "nemini-gate",
            "mode": "public-rebuild-key",
            "guarantee": "tamper-evident, not authenticated：任何人都能重建一条同样合法的链",
        },
        "counts": {"tasks": len(tasks), "events": len(events),
                   "evidence": len(evidence), "checkpoints": len(checkpoints)},
        "events_file": "tasks.jsonl",
        "events_sha256": hashlib.sha256(body).hexdigest(),
        "tasks": [{"task_id": r["task_id"], "state": r["state"], "revision": r["revision"],
                   "assigned_lane": r["assigned_lane"], "head": r["last_event_hash"]} for r in tasks],
        "evidence": [{"evidence_id": r["evidence_id"], "task_id": r["task_id"], "kind": r["kind"],
                      "immutable_ref": r["immutable_ref"], "sha256": r["sha256"],
                      "verifier": r["verifier"], "created_at": r["created_at"]} for r in evidence],
        "checkpoints": [{"checkpoint_id": r["checkpoint_id"], "task_id": r["task_id"],
                         "revision": r["revision"], "summary": r["summary"],
                         "next_action": r["next_action"], "blocked_on": r["blocked_on"],
                         "last_evidence": r["last_evidence"], "created_at": r["created_at"]}
                        for r in checkpoints],
    }
    (LEDGER / "chain.json").write_text(
        json.dumps(chain, ensure_ascii=False, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": "exported", **chain["counts"],
                      "events_sha256": chain["events_sha256"][:16] + "…"}, ensure_ascii=False))
    return 0


def verify(_args) -> int:
    failures: list[str] = []
    chain = json.loads((LEDGER / "chain.json").read_text(encoding="utf-8"))
    raw = (LEDGER / "tasks.jsonl").read_bytes()
    actual = hashlib.sha256(raw).hexdigest()
    if actual != chain["events_sha256"]:
        failures.append(f"文件摘要不符：tasks.jsonl={actual[:16]}… chain={chain['events_sha256'][:16]}…")

    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    by_task: dict[str, list[dict]] = {}
    for row in rows:
        by_task.setdefault(row["task_id"], []).append(row)

    heads = {t["task_id"]: t for t in chain["tasks"]}
    if set(heads) != set(by_task):
        failures.append(f"任务集合不符：chain={sorted(heads)} events={sorted(by_task)}")

    for task_id, items in sorted(by_task.items()):
        previous = "0" * 64
        state = None
        for expected_revision, item in enumerate(items):
            if item["revision"] != expected_revision:
                failures.append(f"{task_id} 版本断号：期望 {expected_revision} 实得 {item['revision']}")
                break
            if item["previous_hash"] != previous:
                failures.append(f"{task_id}@{expected_revision} 前序哈希不接")
                break
            recomputed = digest({
                "event_id": item["event_id"], "task_id": item["task_id"],
                "revision": item["revision"], "action": item["action"],
                "actor": item["actor"], "issuer": item["issuer"], "details": item["details"],
                "previous_hash": item["previous_hash"], "occurred_at": item["occurred_at"],
            })
            if recomputed != item["event_hash"]:
                failures.append(f"{task_id}@{expected_revision} 事件哈希不符")
                break
            previous = item["event_hash"]
            state = ACTION_STATE.get(item["action"], state)
        head = heads.get(task_id)
        if head and (head["head"] != previous or head["revision"] != len(items) - 1 or head["state"] != state):
            failures.append(f"{task_id} 头部与链不符：chain={head['state']}@{head['revision']} 链尾={state}@{len(items) - 1}")

    for item in chain["evidence"]:
        expected = digest([item["task_id"], item["kind"], item["immutable_ref"],
                           item["sha256"], item["verifier"], item["created_at"]])
        if expected != item["evidence_id"]:
            failures.append(f"证据 ID 不符：{item['task_id']} {item['kind']}")

    for item in chain["checkpoints"]:
        expected = digest([item["task_id"], item["revision"], item["summary"], item["next_action"],
                           item["blocked_on"], item["last_evidence"], item["created_at"]])
        if expected != item["checkpoint_id"]:
            failures.append(f"检查点 ID 不符：{item['task_id']}")

    counts = chain["counts"]
    evidence_rows = chain["evidence"]
    if (len(rows), len(evidence_rows), len(chain["checkpoints"])) != (
            counts["events"], counts["evidence"], counts["checkpoints"]):
        failures.append("chain.json 计数与内容不符")

    width = max((len(t) for t in heads), default=12)
    print(f"# verify · {chain['seal']['mode']} · kernel {chain['kernel']['name']} {chain['kernel']['version']}")
    for task_id in sorted(heads):
        head = heads[task_id]
        print(f"  {task_id:<{width}}  {head['state']:<8} rev={head['revision']:<2} lane={head['assigned_lane']}")
    print(f"  {len(rows)} events · {len(evidence_rows)} evidence · {len(chain['checkpoints'])} checkpoint"
          f" · tasks.jsonl {actual[:16]}…")
    if failures:
        for failure in failures:
            print(f"FAIL {failure}")
        print(f"\n{len(failures)} 处不符。账本被改过，或导出不完整。")
        return 1
    print("\nOK 整条链自洽：每个事件的前序哈希都接得上，每条证据的 ID 都算得回来。")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="nemini-ledger")
    parser.add_argument("command", choices=("build", "export", "verify"))
    args = parser.parse_args()
    return {"build": build, "export": export, "verify": verify}[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
