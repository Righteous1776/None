#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''refs.py — 把「失效引用」分成五类：记录、状态、示例、摘录、索引。

为什么需要分类：

    记录（日志、审计、墓碑、事后说明）必须能指认已经死掉的东西。
    索引（门面、地图、清单）必须只指认还活着的东西。

把两者混在一起查，得到的数字没有意义：写得越诚实的历史，红得越厉害。

类别：record / state / example / quote / live
    quote 指文档在摘录别人的坏路径（修复清单、错误复现），token 是数据不是导航。

用法：
    python3 NOMOS/refs.py [--root DIR] [--strict] [--json]

    --strict  只对 live（索引）类失效返回 1；其余类别只报告，不判死。
    退出码    0 无 live 失效 / 1 有 live 失效 / 2 用法错误

文档可在前 10 行用 scope: record|state|example|quote|live 覆盖自动分类。
行内写 audit:ignore 可豁免该行（与 audit.py 同一约定）。
'''

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

NL = chr(10)
TOKEN = re.compile(r'`([^`]+)`')
SKIP = re.compile(r'^(https?://|mailto:|[$~])')
PATHLIKE = re.compile(r'^[A-Za-z0-9_./-]+$')
SCOPE_DECL = re.compile(r'(?m)^(?:>[ ]*)?scope:[ ]*(record|live|state|example|quote)[ ]*$')
RECORD_DIRS = ('log/', 'JOURNAL/', 'graveyard/')
RECORD_NAMES = re.compile(r'(AUDIT(-[0-9]+)?[.]md$|RECORD|RECONCIL|COLLISION|BROKEN|REPAIR)', re.I)
SNAPSHOT = re.compile(r'(快照|snapshot|基线|Baseline|审计对象|测量对象|at commit)', re.I)
SHA = re.compile(r'(?<![0-9a-f])[0-9a-f]{7,40}(?![0-9a-f])')


def classify(path: Path, root: Path) -> str:
    text = path.read_text(encoding='utf-8')
    declared = SCOPE_DECL.search(NL.join(text.splitlines()[:10]))
    if declared:
        return declared.group(1)
    rel = path.relative_to(root).as_posix()
    head = NL.join(text.splitlines()[:8])
    if SNAPSHOT.search(head) and SHA.search(head):
        return 'record'
    if rel.startswith(RECORD_DIRS) or RECORD_NAMES.search(path.name):
        return 'record'
    if path.name.endswith('STATE.md') or rel.startswith('state/'):
        return 'state'
    if rel.startswith(('PROJECTS/', 'tests/', 'examples/')):
        return 'example'
    return 'live'


def suggest(token: str, root: Path, index: dict) -> str:
    base = os.path.basename(token)
    grave = root / 'graveyard'
    stones = []
    if grave.is_dir():
        stones = [
            p for p in grave.glob('*.tombstone.md')
            if p.name == base + '.tombstone.md' or p.name.endswith('__' + base + '.tombstone.md')
        ]
    if len(stones) == 1:
        return stones[0].relative_to(root).as_posix()
    hits = index.get(base, [])
    if len(hits) == 1:
        return hits[0]
    return ''


def scan(root: Path) -> dict:
    docs = sorted(p for p in root.rglob('*.md') if '.git' not in p.parts)
    index = {}
    for p in root.rglob('*'):
        if p.is_file() and '.git' not in p.parts:
            index.setdefault(p.name, []).append(p.relative_to(root).as_posix())

    broken = []
    total = 0
    for path in docs:
        kind = classify(path, root)
        for lineno, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
            if 'audit:ignore' in line:
                continue
            for token in TOKEN.findall(line):
                if SKIP.match(token) or ' ' in token or '：' in token:
                    continue
                if not ('/' in token or token.endswith(('.md', '.py', '.json', '.yml', '.jsonl'))):
                    continue
                if not PATHLIKE.fullmatch(token) or token.startswith(('.', '*')):
                    continue
                total += 1
                if (root / token).exists() or (root / (token + '.md')).exists():
                    continue
                if (path.parent / token).exists():
                    continue
                if list(root.glob(token + '*')) or list(path.parent.glob(token)):
                    continue
                broken.append({
                    'file': path.relative_to(root).as_posix(),
                    'line': lineno,
                    'token': token,
                    'scope': kind,
                    'suggest': suggest(token, root, index),
                })

    by_scope = Counter(item['scope'] for item in broken)
    return {
        'root': str(root),
        'documents': len(docs),
        'references': total,
        'broken': len(broken),
        'by_scope': dict(by_scope),
        'items': broken,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='引用分类检查')
    parser.add_argument('--root', default='.')
    parser.add_argument('--strict', action='store_true', help='只对 live 类失效返回非零')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    if not root.is_dir():
        print('不是目录：' + str(root), file=sys.stderr)
        return 2

    report = scan(root)
    live = [i for i in report['items'] if i['scope'] == 'live']

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print('NOMOS refs · %d 个文档 · %d 个引用 · 失效 %d'
              % (report['documents'], report['references'], report['broken']))
        print('按类别：' + ' · '.join(k + ' ' + str(v) for k, v in sorted(report['by_scope'].items())))
        print('-' * 64)
        for item in report['items']:
            mark = '!' if item['scope'] == 'live' else ' '
            fix = (' → ' + item['suggest']) if item['suggest'] else ''
            print(mark + ' [' + item['scope'].ljust(7) + '] '
                  + item['file'] + ':' + str(item['line']) + '  ' + item['token'] + fix)
        print('-' * 64)
        tail = '（strict 判定：FAIL）' if args.strict and live else ''
        print('live 失效 %d 处%s' % (len(live), tail))

    if args.strict and live:
        return 1
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except BrokenPipeError:
        sys.exit(0)
