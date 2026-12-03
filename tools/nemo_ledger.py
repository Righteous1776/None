#!/usr/bin/env python3
'''nemo_ledger.py — append-only, hash-chained record for the Nemo institution.

Commands:
    verify   check the whole chain
    status   print head, length, last entry
    append   add one entry

The ledger (ledger/ledger.jsonl) is canonical JSONL. Each entry hash is
SHA-256 over the canonical JSON of the entry without its hash field.
prev points at the previous entry hash; entry #1 uses 64 zeros.
Tamper with any past byte and every later hash fails.
'''

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / 'ledger' / 'ledger.jsonl'
GENESIS = '0' * 64


def canonical(obj: dict) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def digest(entry: dict) -> str:
    body = {k: v for k, v in entry.items() if k != 'hash'}
    return hashlib.sha256(canonical(body).encode('utf-8')).hexdigest()


def load(path: Path = LEDGER) -> list:
    if not path.exists():
        return []
    entries = []
    for lineno, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise SystemExit(f'ledger line {lineno}: invalid JSON: {exc}')
    return entries


def cmd_verify(_args) -> int:
    entries = load()
    prev = GENESIS
    for i, entry in enumerate(entries, 1):
        problems = []
        if entry.get('seq') != i:
            problems.append(f"seq={entry.get('seq')} expected {i}")
        if entry.get('prev') != prev:
            problems.append('prev does not match previous hash')
        if digest(entry) != entry.get('hash'):
            problems.append('hash mismatch (entry was edited)')
        if problems:
            print(f'FAIL at entry #{i}: ' + '; '.join(problems))
            return 1
        prev = entry['hash']
    print(f'OK: {len(entries)} entries, head {prev[:16]}')
    return 0


def cmd_status(_args) -> int:
    entries = load()
    if not entries:
        print('empty ledger')
        return 0
    head = entries[-1]
    print(f"entries : {len(entries)}")
    print(f"head    : {head['hash']}")
    print(f"session : {head['session']}")
    print(f"time    : {head['time']}")
    print(f"action  : {head['action']}")
    return 0


def cmd_append(args) -> int:
    entries = load()
    entry = {
        'seq': len(entries) + 1,
        'session': args.session,
        'time': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'actor': args.actor,
        'action': args.action,
        'reason': args.reason,
        'artifacts': args.artifact or [],
        'prev': entries[-1]['hash'] if entries else GENESIS,
    }
    entry['hash'] = digest(entry)
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    with LEDGER.open('a', encoding='utf-8') as fh:
        fh.write(canonical(entry) + '\n')
    print(f"appended #{entry['seq']} {entry['hash'][:16]}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog='nemo_ledger', description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)

    sub.add_parser('verify', help='check the chain').set_defaults(func=cmd_verify)
    sub.add_parser('status', help='show head state').set_defaults(func=cmd_status)

    ap = sub.add_parser('append', help='append one entry')
    ap.add_argument('--session', required=True)
    ap.add_argument('--action', required=True)
    ap.add_argument('--reason', default='')
    ap.add_argument('--actor', default='Nemo')
    ap.add_argument('--artifact', action='append', default=[])
    ap.set_defaults(func=cmd_append)

    args = parser.parse_args()
    return args.func(args)


if __name__ == '__main__':
    sys.exit(main())
