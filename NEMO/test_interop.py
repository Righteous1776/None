#!/usr/bin/env python3
'''Tests for interop.py — five relations, one case each.'''

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import interop


def chain(n, salt=''):
    out, prev = [], interop.GENESIS
    for i in range(n):
        e = {
            'seq': i + 1,
            'time': f'2026-12-03T00:00:0{i}Z',
            'session': 'T',
            'actor': 'T',
            'action': f'{salt}action-{i + 1}',
            'reason': '',
            'artifacts': [],
            'prev': prev,
        }
        e['hash'] = interop.digest(e)
        out.append(e)
        prev = e['hash']
    return out


class TestInterop(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, entries):
        path = self.dir / name
        path.write_text(
            '\n'.join(json.dumps(e, ensure_ascii=False, sort_keys=True, separators=(',', ':')) for e in entries) + '\n',
            encoding='utf-8',
        )
        return path

    def test_same(self):
        a, b = chain(2), chain(2)
        r = interop.relation(a, b)
        self.assertEqual(r['verdict'], 'SAME')
        self.assertEqual(r['shared_prefix'], 2)

    def test_prefix(self):
        a, b = chain(3), chain(2)
        r = interop.relation(a, b)
        self.assertEqual(r['verdict'], 'PREFIX')
        self.assertEqual(r['shared_prefix'], 2)

    def test_fork(self):
        a = chain(2)
        b = [a[0]]
        e = {
            'seq': 2, 'time': '2026-12-03T00:00:09Z', 'session': 'T', 'actor': 'Other',
            'action': 'other', 'reason': '', 'artifacts': [], 'prev': a[0]['hash'],
        }
        e['hash'] = interop.digest(e)
        b.append(e)
        r = interop.relation(a, b)
        self.assertEqual(r['verdict'], 'FORK')
        self.assertEqual(r['diverged_at'], 2)

    def test_independent(self):
        a, b = chain(1), chain(1, salt='x')
        r = interop.relation(a, b)
        self.assertEqual(r['verdict'], 'INDEPENDENT')
        self.assertFalse(r['genesis_same'])

    def test_invalid(self):
        a = chain(2)
        b = chain(2)
        a[0]['action'] = 'tampered'
        r = interop.relation(a, b)
        self.assertEqual(r['verdict'], 'INVALID')
        self.assertFalse(r['a_valid'])

    def test_files_roundtrip(self):
        a, b = chain(2), chain(2)
        pa, pb = self.write('a.jsonl', a), self.write('b.jsonl', b)
        self.assertEqual(interop.relation(interop.load(pa), interop.load(pb))['verdict'], 'SAME')


if __name__ == '__main__':
    unittest.main(verbosity=2)
