import json
import tempfile
import unittest
from pathlib import Path
from analyze_public_visibility import summarize

class AtomicEvidenceTests(unittest.TestCase):
    def check(self, rows):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "catalog.json").write_text(json.dumps({"results": rows}))
            return summarize(root)
    def test_mixed_invalid(self):
        self.assertEqual(self.check([{"status":"PASS"}, None])["counts"], {"PASS":0,"FAIL":0,"UNKNOWN":4})
    def test_invalid_status(self):
        self.assertEqual(self.check([{"status":"PASS"}, {"status":"BOGUS"}])["counts"]["PASS"], 0)
    def test_valid(self):
        self.assertEqual(self.check([{"status":"PASS"}, {"status":"FAIL"}])["counts"], {"PASS":1,"FAIL":1,"UNKNOWN":3})
    def test_empty(self):
        self.assertEqual(self.check([])["counts"]["UNKNOWN"], 4)
    def test_multilingual_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "multilingual.json").write_text(json.dumps({"status":"FAIL"}))
            report = summarize(root)
            self.assertEqual(report["counts"]["FAIL"], 1)
            self.assertTrue(any(t["source"] == "multilingual" and t["approval_required"] for t in report["tasks"]))
    def test_no_mutation(self):
        self.assertFalse(self.check([{"status":"PASS"}])["automatic_mutation"])

if __name__ == "__main__":
    unittest.main()
