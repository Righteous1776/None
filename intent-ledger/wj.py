#!/usr/bin/env python3
"""wj — 意图账本（intent ledger）。

先声明，再行动，可对账。

规则：
  1. 动手前立意图：做什么、为什么、预期什么、怎么撤、什么算失败。
  2. 动手后结账：实际发生了什么，预期成立没有。
  3. 全程哈希链：改一个字就对不上。

只用标准库。格式规范见 SPEC.md。
"""

from __future__ import annotations

import argparse
import contextlib
import datetime as _dt
import hashlib
import json
import os
import secrets
import sys

VERSION = 1
GENESIS = "0" * 64
DEFAULT_PATH = os.environ.get("WJ_LEDGER", "ledger.jsonl")

# 写盘时的字段顺序，只为好读；哈希按字典序算，与顺序无关。
ORDER = (
    "v", "type", "id", "sid", "target", "ts", "actor",
    "do", "why", "expect", "undo", "fail_if",
    "actual", "holds", "verified_by", "note",
    "prev", "hash",
)


class LedgerError(Exception):
    """账本被破坏，或操作不合法。"""


# ---------------------------------------------------------------- 基础

def now() -> str:
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")


def canon(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(rec: dict) -> str:
    body = {k: v for k, v in rec.items() if k != "hash"}
    return hashlib.sha256(canon(body).encode("utf-8")).hexdigest()


def serialize(rec: dict) -> str:
    ordered = {k: rec[k] for k in ORDER if k in rec}
    ordered.update({k: v for k, v in rec.items() if k not in ordered})
    return json.dumps(ordered, ensure_ascii=False)


def new_id(kind: str = "intent") -> str:
    stem = f"{_dt.date.today():%Y%m%d}-{secrets.token_hex(3)}"
    return stem if kind == "intent" else "s-" + stem


def age_days(ts: str):
    try:
        then = _dt.datetime.fromisoformat(ts)
    except (TypeError, ValueError):
        return None
    ref = _dt.datetime.now(then.tzinfo) if then.tzinfo else _dt.datetime.now()
    return max(0, (ref - then).days)


# ---------------------------------------------------------------- 账本

class Ledger:
    def __init__(self, path: str):
        self.path = path

    def read(self) -> list:
        if not os.path.exists(self.path):
            return []
        recs = []
        with open(self.path, encoding="utf-8") as f:
            for lineno, raw in enumerate(f, 1):
                raw = raw.strip()
                if not raw:
                    continue
                try:
                    rec = json.loads(raw)
                except json.JSONDecodeError as exc:
                    raise LedgerError(f"第 {lineno} 行不是合法 JSON：{exc}") from exc
                if not isinstance(rec, dict):
                    raise LedgerError(f"第 {lineno} 行不是 JSON 对象")
                recs.append(rec)
        return recs

    def ends_clean(self) -> bool:
        if not os.path.exists(self.path) or os.path.getsize(self.path) == 0:
            return True
        with open(self.path, "rb") as f:
            f.seek(-1, os.SEEK_END)
            return f.read(1) == b"\n"

    def append(self, rec: dict) -> dict:
        recs = self.read()
        if not self.ends_clean():
            raise LedgerError("账本末尾不是换行，可能被截断，拒绝追加")
        rec["v"] = VERSION
        rec["prev"] = recs[-1].get("hash", GENESIS) if recs else GENESIS
        rec["hash"] = digest(rec)
        parent = os.path.dirname(os.path.abspath(self.path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(serialize(rec) + "\n")
        return rec


def snapshot(recs: list):
    intents, settles = {}, {}
    for rec in recs:
        kind = rec.get("type")
        if kind == "intent" and rec.get("id"):
            intents[rec["id"]] = rec
        elif kind == "settle" and rec.get("target"):
            settles.setdefault(rec["target"], []).append(rec)
    return intents, settles


def check(recs: list) -> dict:
    """返回三类问题：链、重复 id、孤儿结账。"""
    chain, dupes, orphans = [], [], []
    prev = GENESIS
    seen = set()
    for i, rec in enumerate(recs, 1):
        if rec.get("hash") != digest(rec):
            chain.append(f"第 {i} 条：内容与 hash 不符（被改过）")
        if rec.get("prev") != prev:
            chain.append(f"第 {i} 条：prev 不接上一条（链断）")
        prev = rec.get("hash", "")
        key = rec.get("id") or rec.get("sid")
        if key:
            if key in seen:
                dupes.append(f"第 {i} 条：id 重复（{key}）")
            seen.add(key)
    intents, settles = snapshot(recs)
    for target in settles:
        if target not in intents:
            orphans.append(f"结账指向不存在的意图：{target}")
    return {"chain": chain, "dupes": dupes, "orphans": orphans}


# ---------------------------------------------------------------- 命令

def cmd_intent(args) -> int:
    rec = {
        "type": "intent",
        "id": new_id("intent"),
        "ts": now(),
        "actor": args.actor,
        "do": args.do,
        "why": args.why,
        "expect": args.expect,
        "undo": args.undo,
        "fail_if": args.fail_if,
    }
    out = Ledger(args.file).append(rec)
    print(f"已立意图 {out['id']}")
    print(f"失败信号：{out['fail_if']}")
    return 0


def cmd_settle(args) -> int:
    led = Ledger(args.file)
    recs = led.read()
    intents, settles = snapshot(recs)
    if args.id not in intents:
        raise LedgerError(f"没有这条意图：{args.id}")
    if args.id in settles:
        raise LedgerError(f"意图 {args.id} 已结过账，不重复结")
    if args.holds == "unknown" and not args.note:
        raise LedgerError("holds=unknown 时必须写 --note，说明为什么验不了")
    rec = {
        "type": "settle",
        "sid": new_id("settle"),
        "target": args.id,
        "ts": now(),
        "actor": args.actor,
        "actual": args.actual,
        "holds": args.holds,
        "verified_by": args.verified_by or "",
        "note": args.note or "",
    }
    out = led.append(rec)
    print(f"已结账 {out['sid']} → {args.id}（holds={args.holds}）")
    return 0


def cmd_list(args) -> int:
    recs = Ledger(args.file).read()
    intents, settles = snapshot(recs)
    rows = []
    for iid, rec in intents.items():
        settled = settles.get(iid)
        if args.open and settled:
            continue
        status = "settled" if settled else "open"
        holds = settled[-1].get("holds", "?") if settled else "-"
        rows.append((iid, status, holds, rec.get("do", "")))
    if not rows:
        print("账本里没有符合条件的意图。")
        return 0
    for iid, status, holds, what in rows:
        print(f"{iid}  {status:<9}{holds:<8}{what}")
    return 0


def cmd_show(args) -> int:
    recs = Ledger(args.file).read()
    intents, settles = snapshot(recs)
    rec = intents.get(args.id)
    if rec is None:
        raise LedgerError(f"没有这条意图：{args.id}")
    for key in ("id", "ts", "actor", "do", "why", "expect", "undo", "fail_if"):
        print(f"{key:<10}{rec.get(key, '')}")
    settled = settles.get(args.id, [])
    if not settled:
        print("\n状态：未结账")
    for s in settled:
        print(f"\n结账 {s.get('sid')}  {s.get('ts')}")
        print(f"{'holds':<10}{s.get('holds')}")
        print(f"{'actual':<10}{s.get('actual')}")
        if s.get("verified_by"):
            print(f"{'verified':<10}{s['verified_by']}")
        if s.get("note"):
            print(f"{'note':<10}{s['note']}")
    return 0


def cmd_audit(args) -> int:
    led = Ledger(args.file)
    recs = led.read()
    intents, settles = snapshot(recs)
    problems = check(recs)
    flat = problems["chain"] + problems["dupes"] + problems["orphans"]

    opens = [(iid, r) for iid, r in intents.items() if iid not in settles]
    counts = {"yes": 0, "no": 0, "unknown": 0}
    for lst in settles.values():
        h = lst[-1].get("holds")
        if h in counts:
            counts[h] += 1

    print(f"账本      {os.path.abspath(args.file)}")
    print(f"记录      {len(recs)} 条（意图 {len(intents)} / 结账 {sum(len(v) for v in settles.values())}）")
    print(f"哈希链    {'完整' if not problems['chain'] else '异常'}")
    print(f"未结账    {len(opens)} 条")
    print(f"预期      yes {counts['yes']} / no {counts['no']} / unknown {counts['unknown']}")

    stale = [(iid, r) for iid, r in opens
             if (age_days(r.get("ts", "")) or 0) > args.stale_days]
    if stale:
        print(f"过期      {len(stale)} 条超过 {args.stale_days} 天未结")
        for iid, r in stale:
            print(f"  {iid}  {age_days(r.get('ts', ''))} 天  {r.get('do', '')}")

    if flat:
        print("\n问题：")
        for p in flat:
            print(f"  - {p}")
        print("\n结论：账本不可信，先修。")
        return 1

    print("\n结论：本文件内自洽。")
    print("注意：哈希链只能证明「这份文件没被手改」，不能证明「整段没被重写」。")
    return 0


# ---------------------------------------------------------------- 入口

def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--file", default=DEFAULT_PATH, help=f"账本路径（默认 {DEFAULT_PATH}）")

    p = argparse.ArgumentParser(
        prog="wj",
        description="意图账本：先声明，再行动，可对账。--file 放在子命令之后。",
    )
    p.add_argument("--version", action="version", version=f"wj {VERSION}")
    sub = p.add_subparsers(dest="cmd", required=True)

    pi = sub.add_parser("intent", parents=[common], help="立一条意图")
    pi.add_argument("--do", required=True, help="要做什么（一个动词）")
    pi.add_argument("--why", required=True, help="为什么做")
    pi.add_argument("--expect", required=True, help="预期结果，要能被验证")
    pi.add_argument("--undo", required=True, help="怎么撤")
    pi.add_argument("--fail-if", required=True, help="什么情况算失败（必填，不许含糊）")
    pi.add_argument("--actor", default="无咎")
    pi.set_defaults(func=cmd_intent)

    ps = sub.add_parser("settle", parents=[common], help="结账")
    ps.add_argument("id", help="意图 id")
    ps.add_argument("--actual", required=True, help="实际发生了什么")
    ps.add_argument("--holds", required=True, choices=["yes", "no", "unknown"],
                    help="预期成立没有")
    ps.add_argument("--verified-by", default="", help="怎么验的：命令、测试、肉眼")
    ps.add_argument("--note", default="", help="补充；unknown 时必填")
    ps.add_argument("--actor", default="无咎")
    ps.set_defaults(func=cmd_settle)

    pl = sub.add_parser("list", parents=[common], help="列意图")
    pl.add_argument("--open", action="store_true", help="只看未结账的")
    pl.set_defaults(func=cmd_list)

    ph = sub.add_parser("show", parents=[common], help="看一条意图的全部内容")
    ph.add_argument("id", help="意图 id")
    ph.set_defaults(func=cmd_show)

    pa = sub.add_parser("audit", parents=[common], help="对账：链是否完整、有没有欠账")
    pa.add_argument("--stale-days", type=int, default=7, help="超过几天算过期（默认 7）")
    pa.set_defaults(func=cmd_audit)

    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except LedgerError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    with contextlib.suppress(BrokenPipeError):
        sys.exit(main())
