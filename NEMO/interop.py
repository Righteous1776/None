#!/usr/bin/env python3
'''interop.py — read-only comparison of two Nemo-style hash-chained ledgers.

It answers one question: given two ledgers, what is their relation?

    SAME        identical through the shorter one and equal length
    PREFIX      one is an exact prefix of the other (the longer continued it)
    FORK        same genesis, then different entries at the same seq
    INDEPENDENT different genesis (or missing genesis)
    INVALID     at least one ledger fails its own chain check

It never writes, merges or repairs. Exit 0 for SAME/PREFIX, 1 for FORK,
2 for INDEPENDENT, 3 for INVALID.

Usage:
    python3 NEMO/interop.py NEMO/ledger.jsonl ledger/ledger.jsonl
    python3 NEMO/interop.py --json A.jsonl B.jsonl
'''

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

GENESIS = '0' * 64


def canonical(obj: dict) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def digest(entry: dict) -> str:
    body = {k: v for k, v in entry.items() if k != 'hash'}
    return hashlib.sha256(canonical(body).encode('utf-8')).hexdigest()


def load(path: Path) -> list:
    entries = []
    for lineno, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise SystemExit(f'{path}: line {lineno}: invalid JSON: {exc}')
    return entries


def verify(entries: list) -> tuple:
    prev = GENESIS
    for i, entry in enumerate(entries, 1):
        if entry.get('seq') != i:
            return False, f'entry #{i}: seq={entry.get("seq")}'
        if entry.get('prev') != prev:
            return False, f'entry #{i}: prev mismatch'
        if digest(entry) != entry.get('hash'):
            return False, f'entry #{i}: hash mismatch'
        prev = entry['hash']
    return True, 'ok'


def relation(a: list, b: list) -> dict:
    out = {
        'a_entries': len(a), 'b_entries': len(b),
        'a_head': a[-1]['hash'] if a else GENESIS,
        'b_head': b[-1]['hash'] if b else GENESIS,
        'a_valid': verify(a)[0], 'b_valid': verify(b)[0],
        'a_error': verify(a)[1], 'b_error': verify(b)[1],
        'genesis_same': bool(a and b and a[0]['hash'] == b[0]['hash']),
        'shared_prefix': 0,
        'verdict': 'INVALID',
        'diverged_at': None,
    }
    if not (out['a_valid'] and out['b_valid'] and out['genesis_same']):
        if out['a_valid'] and out['b_valid']:
            out['verdict'] = 'INDEPENDENT'
        return out

    shared = 0
    for x, y in zip(a, b):
        if x['hash'] == y['hash']:
            shared += 1
        else:
            break
    out['shared_prefix'] = shared

    if shared == len(a) == len(b):
        out['verdict'] = 'SAME'
    elif shared == len(a):
        out['verdict'] = 'PREFIX'
    elif shared == len(b):
        out['verdict'] = 'PREFIX'
    else:
        out['verdict'] = 'FORK'
        out['diverged_at'] = shared + 1
    return out


def main() -> int:
    parser = argparse.ArgumentParser(prog='interop', description=__doc__)
    parser.add_argument('a')
    parser.add_argument('b')
    parser.add_argument('--json', action='store_true', help='machine-readable output')
    args = parser.parse_args()

    a, b = load(Path(args.a)), load(Path(args.b))
    r = relation(a, b)
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        print('ATTEST')
        print(f"a: {args.a}  entries={r['a_entries']}  head={r['a_head'][:16]}  valid={r['a_valid']}")
        print(f"b: {args.b}  entries={r['b_entries']}  head={r['b_head'][:16]}  valid={r['b_valid']}")
        print(f"genesis: {a[0]['hash'] if a else GENESIS}  same={r['genesis_same']}")
        print(f"shared-prefix: {r['shared_prefix']}")
        print(f"verdict: {r['verdict']}" + (f" at seq {r['diverged_at']}" if r['diverged_at'] else ''))
        if not r['a_valid']:
            print(f"a-error: {r['a_error']}")
        if not r['b_valid']:
            print(f"b-error: {r['b_error']}")

    return {'SAME': 0, 'PREFIX': 0, 'FORK': 1, 'INDEPENDENT': 2, 'INVALID': 3}[r['verdict']]


if __name__ == '__main__':
    sys.exit(main())
