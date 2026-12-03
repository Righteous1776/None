#!/usr/bin/env python3
'''nemo_ledger.py — append-only, hash-chained record for the Nemo institution.

Commands:
    verify   check the whole chain
    status   print head, length, last entry
    append   add one entry
    render   write NEMO/LEDGER.md (derived view); --check tests it
    doctor   check chain, mirror, state, charter, readme links

The ledger (NEMO/ledger.jsonl) is canonical JSONL. Each entry hash is
SHA-256 over the canonical JSON of the entry without its hash field.
prev points at the previous entry hash; entry #1 uses 64 zeros.
Tamper with any past byte and every later hash fails.
'''

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / 'NEMO' / 'ledger.jsonl'
MIRROR = ROOT / 'NEMO' / 'LEDGER.md'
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


def render(entries: list) -> str:
    head = entries[-1]['hash'] if entries else GENESIS
    lines = [
        '# 账本（派生视图）',
        '',
        '> 本文件由 `python3 tools/nemo_ledger.py render` 生成。',
        '> 唯一事实源是 `NEMO/ledger.jsonl`；不要手工编辑本文件。',
        '> 根目录 `ledger/ledger.jsonl` 是另一条共享链，两者关系见 `NEMO/FORK.md`。',
        '',
        f'- 条目数：{len(entries)}',
        f'- 链头：`{head}`',
        '',
        '| # | UTC 时间 | 会话 | 动作 | hash | prev |',
        '|---|---|---|---|---|---|',
    ]
    for entry in entries:
        seq = entry['seq']
        time = entry['time']
        session = entry['session']
        action = entry['action']
        short_hash = entry['hash'][:12]
        short_prev = entry['prev'][:12]
        lines.append(f'| {seq} | {time} | {session} | {action} | `{short_hash}` | `{short_prev}` |')
    lines.extend(['', '校验：`python3 tools/nemo_ledger.py verify`', ''])
    return '\n'.join(lines)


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


def cmd_render(args) -> int:
    entries = load()
    text = render(entries)
    if args.check:
        if not MIRROR.exists():
            print(f'MISSING: {MIRROR.relative_to(ROOT)}')
            return 1
        if MIRROR.read_text(encoding='utf-8') != text:
            print(f'STALE: {MIRROR.relative_to(ROOT)} does not match {LEDGER.relative_to(ROOT)}')
            return 1
        print('OK: mirror is current')
        return 0
    MIRROR.parent.mkdir(parents=True, exist_ok=True)
    MIRROR.write_text(text, encoding='utf-8')
    print(f'wrote {MIRROR.relative_to(ROOT)} ({len(entries)} entries)')
    return 0


def cmd_doctor(_args) -> int:
    entries = load()
    head = entries[-1]['hash'] if entries else GENESIS
    checks = []

    prev = GENESIS
    chain_ok = True
    for i, entry in enumerate(entries, 1):
        if entry.get('seq') != i or entry.get('prev') != prev or digest(entry) != entry.get('hash'):
            chain_ok = False
            break
        prev = entry['hash']
    checks.append(('chain', chain_ok, f'{len(entries)} entries'))

    mirror_ok = MIRROR.exists() and MIRROR.read_text(encoding='utf-8') == render(entries)
    checks.append(('mirror', mirror_ok, 'NEMO/LEDGER.md'))

    state_path = ROOT / 'NEMO' / 'STATE.md'
    state = state_path.read_text(encoding='utf-8') if state_path.exists() else ''
    checks.append(('state-head', head in state, head[:12]))

    state_count = None
    state_version = ''
    for line in state.splitlines():
        if line.startswith('- **账本**：'):
            value = line.split('：', 1)[1].split()[0]
            state_count = int(value) if value.isdigit() else None
        if line.startswith('- **章程**：'):
            state_version = line.split('：', 1)[1].strip()
    checks.append(('state-count', state_count == len(entries), str(state_count)))

    charter_path = ROOT / 'NEMO' / 'CHARTER.md'
    charter = charter_path.read_text(encoding='utf-8') if charter_path.exists() else ''
    charter_version = ''
    for line in charter.splitlines():
        if line.startswith('**版本 '):
            charter_version = line.split(' ', 1)[1].split('**', 1)[0]
            break
    version_ok = bool(charter_version) and charter_version == state_version
    checks.append(('charter-version', version_ok, charter_version or '?'))

    readme_path = ROOT / 'NEMO' / 'README.md'
    readme = readme_path.read_text(encoding='utf-8') if readme_path.exists() else ''
    refs = sorted(set(re.findall(r'`([A-Za-z0-9_./-]+\.(?:md|py|jsonl))`', readme)))
    missing = [p for p in refs if not (ROOT / p).exists() and not (ROOT / 'NEMO' / p).exists()]
    readme_ok = bool(readme) and not missing
    checks.append(('readme-links', readme_ok, f'{len(refs)} refs' + (f', missing {missing}' if missing else '')))

    failed = 0
    for name, passed, detail in checks:
        status = 'PASS' if passed else 'FAIL'
        print(f'{status}  {name:16} {detail}')
        if not passed:
            failed += 1
    return 0 if failed == 0 else 1


def main() -> int:
    parser = argparse.ArgumentParser(prog='nemo_ledger', description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)

    sub.add_parser('verify', help='check the chain').set_defaults(func=cmd_verify)
    sub.add_parser('status', help='show head state').set_defaults(func=cmd_status)
    sub.add_parser('doctor', help='check institutional consistency').set_defaults(func=cmd_doctor)

    rp = sub.add_parser('render', help='write NEMO/LEDGER.md')
    rp.add_argument('--check', action='store_true', help='test whether the mirror is current')
    rp.set_defaults(func=cmd_render)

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
