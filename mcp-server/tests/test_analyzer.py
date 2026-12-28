import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from terms_rights_mcp import analyzer  # noqa: E402
from terms_rights_mcp.laws import CATEGORIES, REFS, laws_markdown  # noqa: E402


def load(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return f.read()


class TestAnalyzer(unittest.TestCase):
    def test_split_korean_articles(self):
        cl = analyzer.split_clauses(load("sample_ko.txt"))
        nos = [c["no"] for c in cl]
        self.assertIn("제2조", nos)
        self.assertIn("제7조", nos)
        self.assertEqual(next(c for c in cl if c["no"] == "제4조")["heading"], "해지 및 환불")

    def test_flags_korean(self):
        res = analyzer.analyze(load("sample_ko.txt"), source="test")
        cats = res["categories_found"]
        for c in ["auto_renewal", "free_trial", "price_change", "deemed_consent", "refund_limit",
                  "third_party_sharing", "liability_exclusion", "dispute", "cancellation"]:
            self.assertIn(c, cats, c)

    def test_flags_english(self):
        res = analyzer.analyze(load("sample_en.txt"), source="test")
        cats = res["categories_found"]
        for c in ["auto_renewal", "price_change", "refund_limit", "cancellation", "dispute"]:
            self.assertIn(c, cats, c)

    def test_refs_consistent(self):
        ids = {r["id"] for r in REFS}
        for cid, (_, refs, _) in CATEGORIES.items():
            for rid in refs:
                self.assertIn(rid, ids, f"{cid}->{rid}")

    def test_markdown(self):
        md = analyzer.render_markdown(analyzer.analyze(load("sample_ko.txt"), source="test", app_name="가상앱"))
        self.assertIn("법률 자문이 아닙니다", md)
        self.assertIn("자동갱신", md)
        self.assertIn("약관규제법", laws_markdown())

    def test_html(self):
        t = analyzer.html_to_text("<html><script>x=1</script><p>제1조(목적)</p><p>본문&amp;끝</p></html>")
        self.assertNotIn("x=1", t)
        self.assertIn("본문&끝", t)

    def test_bad_url(self):
        self.assertFalse(analyzer.fetch_url("file:///etc/passwd")["ok"])


if __name__ == "__main__":
    unittest.main()
