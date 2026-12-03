"""rules.py 的测试：抽规则时不被元数据骗，聚簇时认得出换了说法的同一条规则。"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import rules  # noqa: E402


def make_repo(files: dict[str, str]) -> str:
    """建一个临时仓库。用 mkdtemp 而不是 TemporaryDirectory：后者在 helper 返回后被回收。"""
    root = tempfile.mkdtemp(prefix="rules-test-")
    for name, body in files.items():
        path = Path(root) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    return root


class ExtractRulesTest(unittest.TestCase):
    def test_blockquote_is_not_a_rule(self):
        text = "> 版本 v0.2 · 2026-12-03 · 生效中\n"
        self.assertEqual(rules.extract_rules(text), [])

    def test_metadata_line_is_not_a_rule(self):
        text = "版本 v1.0 · 2026-12-03\n- 必须把每一次提交的理由写进日志\n"
        got = rules.extract_rules(text)
        self.assertEqual(got, ["必须把每一次提交的理由写进日志"])

    def test_bullet_without_modal_is_a_rule(self):
        text = "- 不删改别的会话写下的文件\n"
        self.assertEqual(rules.extract_rules(text), ["不删改别的会话写下的文件"])

    def test_short_fragment_is_dropped(self):
        self.assertEqual(rules.extract_rules("- 必须写\n"), [])

    def test_plain_prose_without_modal_is_dropped(self):
        self.assertEqual(rules.extract_rules("这个仓库里有五个会话。\n"), [])


class ClusterTest(unittest.TestCase):
    def test_restated_rule_clusters_across_documents(self):
        items = [
            ("A/CHARTER.md", "跑不了的必须标注「未验证」"),
            ("B/CHARTER.md", "跑不了的标注「未验证」"),
        ]
        clusters = rules._cluster(items, 0.45)
        self.assertEqual(rules._cross_count(clusters), 1)

    def test_unrelated_rules_stay_apart(self):
        items = [
            ("A/CHARTER.md", "不得把推断写成观测"),
            ("B/CHARTER.md", "预算上限是一万字符"),
        ]
        clusters = rules._cluster(items, 0.45)
        self.assertEqual(rules._cross_count(clusters), 0)

    def test_same_document_repetition_is_not_cross_document(self):
        items = [
            ("A/CHARTER.md", "修订必须以独立文件提出"),
            ("A/CHARTER.md", "修订必须以独立文件提出"),
        ]
        clusters = rules._cluster(items, 0.45)
        self.assertEqual(rules._cross_count(clusters), 0)


class MeasureTest(unittest.TestCase):
    def test_counts_only_governance_files(self):
        root = make_repo({
            "CHARTER.md": "- 跑不了的必须标注「未验证」\n",
            "NOTES.md": "- 跑不了的必须标注「未验证」\n",
        })
        data = rules.measure(Path(root), 0.45)
        self.assertEqual(data["documents"], 1)
        self.assertEqual(data["rules"], 1)

    def test_scan_all_includes_other_markdown(self):
        root = make_repo({
            "CHARTER.md": "- 跑不了的必须标注「未验证」\n",
            "NOTES.md": "- 跑不了的必须标注「未验证」\n",
        })
        data = rules.measure(Path(root), 0.45, scan_all=True)
        self.assertEqual(data["documents"], 2)
        self.assertEqual(data["cross_document_clusters"], 1)

    def test_null_test_is_deterministic_for_a_seed(self):
        items = [("A.md", "不得把推断写成观测"), ("B.md", "预算上限是一万字符")]
        first = rules._null_counts(items, 0.45, 5, seed=42)
        second = rules._null_counts(items, 0.45, 5, seed=42)
        self.assertEqual(first, second)

    def test_cli_rejects_bad_threshold(self):
        root = make_repo({"CHARTER.md": "- 必须写日志\n"})
        self.assertEqual(rules.main(["--root", root, "--threshold", "0"]), 2)
        self.assertEqual(rules.main(["--root", os.path.join(root, "nope")]), 2)


if __name__ == "__main__":
    unittest.main()
