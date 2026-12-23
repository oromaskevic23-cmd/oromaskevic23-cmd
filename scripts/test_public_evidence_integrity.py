import tempfile
import unittest
from pathlib import Path
from public_evidence_integrity import manifest, FILES

class IntegrityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in FILES:
            (self.root / name).write_bytes(b"synthetic evidence")
    def test_complete(self):
        self.assertTrue(manifest(self.root)["complete"])
    def test_tamper(self):
        before = manifest(self.root)
        (self.root / FILES[0]).write_bytes(b"modified evidence")
        self.assertNotEqual(before, manifest(self.root))
    def test_missing(self):
        (self.root / FILES[0]).unlink()
        self.assertFalse(manifest(self.root)["complete"])
    def test_empty(self):
        (self.root / FILES[0]).write_bytes(b"")
        self.assertFalse(manifest(self.root)["complete"])
    def test_symlink(self):
        p = self.root / FILES[0]
        p.unlink()
        p.symlink_to(self.root / FILES[1])
        self.assertEqual(manifest(self.root)["files"][FILES[0]]["status"], "MISSING_OR_UNSAFE")
    def test_not_authenticated(self):
        self.assertEqual(manifest(self.root)["authentication"], "UNVERIFIED")

if __name__ == "__main__":
    unittest.main()
