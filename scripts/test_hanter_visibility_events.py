import unittest
from export_hanter_visibility_events import export, BASE

class EventTests(unittest.TestCase):
    def task(self, target=BASE, **kw):
        return dict(source="availability", status="FAIL", target=target, approval_required=True, **kw)
    def run_export(self, *tasks):
        return export({"automatic_mutation": False, "tasks": list(tasks)})
    def test_dedupe(self):
        self.assertEqual(len(self.run_export(self.task(), self.task())["events"]), 1)
    def test_no_execution(self):
        e = self.run_export(self.task())["events"][0]
        self.assertFalse(e["execution_allowed"])
        self.assertEqual(e["delivery"], "NOT_SENT")
    def test_external(self):
        with self.assertRaises(ValueError):
            self.run_export(self.task("https://example.org"))
    def test_query_secret(self):
        with self.assertRaises(ValueError):
            self.run_export(self.task(BASE + "?token=synthetic"))
    def test_approval(self):
        t = self.task()
        t["approval_required"] = False
        with self.assertRaises(ValueError):
            self.run_export(t)
    def test_localized_catalog(self):
        self.assertEqual(len(self.run_export(self.task(BASE + "projects/ar/"))["events"]), 1)
    def test_multilingual_event(self):
        t = dict(source="multilingual", status="FAIL", approval_required=True)
        self.assertFalse(self.run_export(t)["events"][0]["execution_allowed"])
    def test_unapproved_language(self):
        with self.assertRaises(ValueError):
            self.run_export(self.task(BASE + "projects/xx/"))
    def test_unknown_owner(self):
        self.assertEqual(self.run_export(self.task())["events"][0]["owner_stop"], "UNKNOWN")

if __name__ == "__main__":
    unittest.main()
