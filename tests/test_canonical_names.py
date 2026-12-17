import hashlib
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("naming", ROOT / "tools/check_canonical_names.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class NamingTests(unittest.TestCase):
    def setUp(self):
        self.p = m.load_policy(ROOT / "canonical-names.yaml")
        self.alias, self.cyrillic = self.p["forbidden_aliases"][0]["match"]
    def test_canonical(self):
        self.assertEqual(list(m.findings([(1,"VELION")], "README.md", "owner/repo", self.p)), [])
    def test_case_insensitive(self):
        self.assertEqual(len(list(m.findings([(1,self.alias.lower()), (2,self.cyrillic.lower())], "README.md", "owner/repo", self.p))), 2)
    def test_exclusions(self):
        self.assertTrue(m.excluded("canonical-names.yaml", m.POLICY_REPO))
        self.assertFalse(m.excluded("canonical-names.yaml", "owner/repo"))
        self.assertTrue(m.excluded("docs/decisions/ADR.md", "owner/repo"))
        self.assertTrue(m.excluded("nested/CHANGELOG.md", "owner/repo"))
        self.assertFalse(m.excluded("docs/decisions-other/a.md", "owner/repo"))
    def test_diff(self):
        patch = "--- a/x\n+++ b/x\n@@ -1 +1,2 @@\n-" + self.alias + "\n+VELION\n+" + self.alias + "\n"
        self.assertEqual(list(m.added_lines(patch)), [(1,"VELION"),(2,self.alias)])
    def test_exact_exception(self):
        line = self.alias + " legacy ID"
        self.p["approved_exceptions"] = [{"repository":"owner/repo","path":"a.md","line_sha256":hashlib.sha256(line.encode()).hexdigest(),"approval_ref":"test","audit_ref":"test","justification":"test"}]
        self.assertEqual(next(m.findings([(1,line)],"a.md","owner/repo",self.p))["status"],"EXCEPTION")
        self.assertEqual(next(m.findings([(1,line+"!")],"a.md","owner/repo",self.p))["status"],"VIOLATION")
    def test_real_git(self):
        with tempfile.TemporaryDirectory() as d:
            def g(*args):
                return subprocess.check_output(["git","-C",d,*args]).decode().strip()
            g("init","-q"); g("config","user.name","Test"); g("config","user.email","test@example.invalid")
            f=Path(d)/"README.md"; f.write_text(self.alias+"\n",encoding="utf-8")
            g("add","."); g("commit","-qm","base"); base=g("rev-parse","HEAD")
            f.write_text("VELION\n"+self.cyrillic+"\n",encoding="utf-8")
            g("add","."); g("commit","-qm","head"); head=g("rev-parse","HEAD")
            r=m.run(Path(d),base,head,"owner/repo",self.p)
            self.assertEqual(r["violations"],1); self.assertEqual(r["status"],"FAIL")
    def test_architecture_contract(self):
        m.validate_architecture_contract(self.p)
    def test_reject_inverted_command_hierarchy(self):
        self.p["architecture_contract"]["command_chain"] = ["Architect", "Nano Core Agents", "HANTER", "Federated Orchestrators"]
        with self.assertRaises(ValueError):
            m.validate_architecture_contract(self.p)
    def test_reject_global_orchestrator(self):
        self.p["architecture_contract"]["global_runtime_orchestrator"] = True
        with self.assertRaises(ValueError):
            m.validate_architecture_contract(self.p)
    def test_reject_owner_stop_removal(self):
        self.p["architecture_contract"]["owner_stop_dominant"] = False
        with self.assertRaises(ValueError):
            m.validate_architecture_contract(self.p)
    def test_reject_boundary_removal(self):
        self.p["architecture_contract"]["security_requirements"].remove("Public/Private Boundary")
        with self.assertRaises(ValueError):
            m.validate_architecture_contract(self.p)
    def test_reject_registry_reordering(self):
        names = self.p["canonical_names"]
        h, n = names.index("HANTER"), names.index("Nano Core Agents")
        names[h], names[n] = names[n], names[h]
        with self.assertRaises(ValueError):
            m.validate_architecture_contract(self.p)
    def test_bad_sha(self):
        with self.assertRaises(ValueError):
            m.run(ROOT,"main","0"*40,"owner/repo",self.p)

if __name__ == "__main__":
    unittest.main()
