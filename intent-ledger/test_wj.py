#!/usr/bin/env python3
"""wj 的测试。只用标准库：python3 -m unittest -v"""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wj  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self._tmp.name, "ledger.jsonl")

    def tearDown(self):
        self._tmp.cleanup()

    def intent(self, do="写文档", **kw):
        rec = {
            "type": "intent",
            "id": wj.new_id("intent"),
            "ts": wj.now(),
            "actor": "无咎",
            "do": do,
            "why": "因为空着",
            "expect": "有人能读懂",
            "undo": "删掉",
            "fail_if": "读者读完还要追问",
        }
        rec.update(kw)
        return wj.Ledger(self.path).append(rec)

    def run_cli(self, *argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = wj.main([*argv, "--file", self.path])
        return code, buf.getvalue()

    def run_cli_err(self, *argv):
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            code = wj.main([*argv, "--file", self.path])
        return code, buf.getvalue()

    def lines(self):
        with open(self.path, encoding="utf-8") as f:
            return f.read().splitlines()

    def rewrite(self, lines):
        with open(self.path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")


class TestChain(Base):
    def test_intent_appends_and_links_genesis(self):
        first = self.intent()
        second = self.intent(do="再写一条")
        self.assertEqual(first["prev"], wj.GENESIS)
        self.assertEqual(second["prev"], first["hash"])
        self.assertEqual(wj.check(wj.Ledger(self.path).read()), {"chain": [], "dupes": [], "orphans": []})

    def test_hash_is_stable_across_reads(self):
        rec = self.intent()
        again = wj.Ledger(self.path).read()[0]
        self.assertEqual(wj.digest(again), rec["hash"])

    def test_edit_is_detected(self):
        self.intent(do="原话")
        raw = self.lines()
        raw[0] = raw[0].replace("原话", "改过的话")
        self.rewrite(raw)
        problems = wj.check(wj.Ledger(self.path).read())
        self.assertTrue(any("被改过" in p for p in problems["chain"]))

    def test_deleting_first_line_breaks_chain(self):
        self.intent(do="一")
        self.intent(do="二")
        self.rewrite(self.lines()[1:])
        problems = wj.check(wj.Ledger(self.path).read())
        self.assertTrue(any("链断" in p for p in problems["chain"]))

    def test_truncated_file_refused(self):
        self.intent()
        with open(self.path, "a", encoding="utf-8") as f:
            f.write('{"half":')
        with self.assertRaises(wj.LedgerError):
            wj.Ledger(self.path).append({})

    def test_missing_file_reads_empty(self):
        self.assertEqual(wj.Ledger(os.path.join(self._tmp.name, "nope.jsonl")).read(), [])


class TestSettle(Base):
    def test_settle_marks_intent_as_held(self):
        rec = self.intent()
        code, _ = self.run_cli("settle", rec["id"], "--actual", "写完了", "--holds", "yes")
        self.assertEqual(code, 0)
        _, out = self.run_cli("show", rec["id"])
        self.assertIn("yes", out)
        self.assertIn("写完了", out)

    def test_settle_unknown_intent_rejected(self):
        code, err = self.run_cli_err("settle", "19990101-abcdef", "--actual", "x", "--holds", "yes")
        self.assertEqual(code, 2)
        self.assertIn("没有这条意图", err)

    def test_double_settle_rejected(self):
        rec = self.intent()
        self.run_cli("settle", rec["id"], "--actual", "第一次", "--holds", "yes")
        code, err = self.run_cli_err("settle", rec["id"], "--actual", "第二次", "--holds", "no")
        self.assertEqual(code, 2)
        self.assertIn("已结过账", err)

    def test_unknown_requires_note(self):
        rec = self.intent()
        code, err = self.run_cli_err("settle", rec["id"], "--actual", "验不了", "--holds", "unknown")
        self.assertEqual(code, 2)
        self.assertIn("必须写 --note", err)
        code, _ = self.run_cli("settle", rec["id"], "--actual", "验不了",
                               "--holds", "unknown", "--note", "没有环境")
        self.assertEqual(code, 0)

    def test_holds_is_restricted(self):
        rec = self.intent()
        with self.assertRaises(SystemExit) as ctx:
            with contextlib.redirect_stderr(io.StringIO()):
                wj.main(["settle", rec["id"], "--actual", "x", "--holds", "maybe",
                         "--file", self.path])
        self.assertEqual(ctx.exception.code, 2)


class TestViews(Base):
    def test_open_filter(self):
        a = self.intent(do="还没做完")
        b = self.intent(do="做完了")
        self.run_cli("settle", b["id"], "--actual", "done", "--holds", "yes")
        _, out = self.run_cli("list", "--open")
        self.assertIn("还没做完", out)
        self.assertNotIn("做完了", out)

    def test_audit_reports_counts_and_clean_status(self):
        a = self.intent()
        self.run_cli("settle", a["id"], "--actual", "ok", "--holds", "no")
        code, out = self.run_cli("audit")
        self.assertEqual(code, 0)
        self.assertIn("完整", out)
        self.assertIn("no 1", out)

    def test_audit_fails_on_broken_chain(self):
        self.intent()
        raw = self.lines()
        raw[0] = raw[0].replace("写文档", "偷偷改了")
        self.rewrite(raw)
        code, out = self.run_cli("audit")
        self.assertEqual(code, 1)
        self.assertIn("不可信", out)

    def test_audit_flags_orphan_settle(self):
        self.intent()
        with open(self.path, "a", encoding="utf-8") as f:
            rec = {"type": "settle", "sid": wj.new_id("settle"), "target": "19990101-abcdef",
                   "ts": wj.now(), "actor": "无咎", "actual": "x", "holds": "yes"}
            prev = wj.Ledger(self.path).read()[-1]["hash"]
            rec["v"], rec["prev"] = 1, prev
            rec["hash"] = wj.digest(rec)
            f.write(wj.serialize(rec) + "\n")
        code, out = self.run_cli("audit")
        self.assertEqual(code, 1)
        self.assertIn("不存在的意图", out)

    def test_unicode_survives_roundtrip(self):
        rec = self.intent(do="把「无咎」写进仓库")
        self.assertIn("「无咎」", self.lines()[0])
        self.assertEqual(wj.Ledger(self.path).read()[0]["do"], rec["do"])
