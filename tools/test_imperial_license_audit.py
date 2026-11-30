"""Offline tests for read-only, fail-closed IP inventory classification."""
import importlib.util
import base64
from unittest.mock import patch
from urllib.error import HTTPError
import pathlib
import json
import subprocess
import sys
import tempfile
import unittest

spec = importlib.util.spec_from_file_location(
    "imperial_license_audit", pathlib.Path(__file__).with_name("imperial_license_audit.py"))
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)

RECORD = ("Founder: Alexander Nikolaevich Romaskevich (RomaskevicH).\n"
          "Git history and contributors are preserved and licenses are independently reviewed.")


def repo(name="IMPERIAL", fork=False):
    return {"name": name, "html_url": "https://github.com/oromaskevic23-cmd/" + name,
            "private": False, "fork": fork}


def files(*names):
    return [{"name": n, "type": "file"} for n in names]


class GuardTests(unittest.TestCase):
    def test_founder_present_unlicensed_is_not_approved(self):
        result = audit.audit_public_repo(repo(), files("AUTHORS.md", "README.md"), RECORD)
        self.assertEqual(result["license_status"], "NO_ROOT_LICENSE_GRANT")
        self.assertEqual(result["founder_record"], "FOUNDER_DECLARED_CONTRIBUTIONS_PRESERVED")
        self.assertFalse(result["release_authorized"])

    def test_license_present_does_not_certify_rights(self):
        result = audit.audit_public_repo(repo(), files("LICENSE", "AUTHORS.md"), RECORD)
        self.assertEqual(result["license_status"], "ROOT_LICENSE_PRESENT_THIRD_PARTY_RIGHTS_UNVERIFIED")
        self.assertFalse(result["release_authorized"])

    def test_notice_is_not_a_license(self):
        result = audit.audit_public_repo(repo(), files("NOTICE.md", "LICENSE_INVENTORY.md", "AUTHORS.md"), RECORD)
        self.assertEqual(result["license_files"], [])

    def test_missing_author_fail_closed(self):
        result = audit.audit_public_repo(repo(), files("README.md"), None)
        self.assertEqual(result["founder_record"], "MISSING")

    def test_incomplete_author_fail_closed(self):
        result = audit.audit_public_repo(repo(), files("AUTHORS.md"), "Invented founder")
        self.assertEqual(result["founder_record"], "INCOMPLETE")

    def test_forks_preserve_upstream_authority(self):
        result = audit.audit_public_repo(repo(fork=True), files("AUTHORS.md", "LICENSE"), RECORD)
        self.assertEqual(result["license_status"], "UPSTREAM_LICENSES_REQUIRE_REVIEW")
        self.assertFalse(result["release_authorized"])

    def test_noassertion_summary_even_when_license_present(self):
        result = audit.audit_public_repo(repo(), files("LICENSE", "AUTHORS.md"), RECORD)
        summary = audit.summarize([result])
        self.assertEqual(summary["releases_authorized"], 0)
        self.assertFalse(summary["complete_copyright_clearance"])
        self.assertFalse(summary["private_repositories_included"])

    def test_cli_founder_regression_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = pathlib.Path(folder)
            fixture = folder / "data.json"
            report = folder / "result.json"
            fixture.write_text(json.dumps([
                {"repo": repo("OK"), "contents": files("README.md", "AUTHORS.md"),
                 "author_record": RECORD},
                {"repo": repo("BROKEN"), "contents": files("README.md")}
            ]), encoding="utf-8")
            process = subprocess.run([
                sys.executable, str(pathlib.Path(__file__).with_name("imperial_license_audit.py")),
                "--offline-fixture", str(fixture), "--out", str(report)
            ], capture_output=True, text=True)
            self.assertEqual(process.returncode, 2)
            self.assertIn("FOUNDER_PROVENANCE_GUARD_FAILED_CLOSED", process.stderr)
            self.assertTrue(report.is_file())
            self.assertEqual(json.loads(report.read_text())["summary"]["founder_records_verified"], 1)

    def test_cli_clean_founder_inventory_passes_without_license_grant(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = pathlib.Path(folder)
            fixture = folder / "data.json"
            report = folder / "result.json"
            fixture.write_text(json.dumps([
                {"repo": repo("OK"), "contents": files("README.md", "AUTHORS.md"),
                 "author_record": RECORD}
            ]), encoding="utf-8")
            process = subprocess.run([
                sys.executable, str(pathlib.Path(__file__).with_name("imperial_license_audit.py")),
                "--offline-fixture", str(fixture), "--out", str(report)
            ], capture_output=True, text=True)
            self.assertEqual(process.returncode, 0)
            self.assertIn("NOT_A_LICENSE_GRANT_OR_A_LEGAL_CERTIFICATION", process.stdout)
            self.assertEqual(json.loads(report.read_text())["summary"]["releases_authorized"], 0)

    def test_scope_rejects_wrong_owner(self):
        with self.assertRaises(ValueError):
            audit.collect_public("another-owner")

    def test_unsafe_api_paths_blocked_before_network(self):
        for path in ("https://evil.example/", "/repos/../secrets", "/repos//test"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                audit.api_json(path)


OWNER = audit.OWNER
INVENTORY_RECORD = f'{audit.FOUNDER} ({audit.SIGNATURE}). Git history and contributor rights remain preserved.'

def inventory_repo(name, private=False, owner=OWNER):
    return {'name': name, 'html_url': f'https://github.com/{owner}/{name}', 'private':private, 'fork':False, 'owner':{'login':owner}}

def http_error(code):
    return HTTPError('https://api.github.com/',code,'test fixture',None,None)

class InventoryTests(unittest.TestCase):
    def collect(self, bad_code, author=False):
        def api(path, token=''):
            if path.startswith('/users/'):
                return [inventory_repo('bad'), inventory_repo('good'), inventory_repo('private',True), inventory_repo('foreign',owner='other')]
            if '/bad/' in path and (not author or path.endswith('AUTHORS.md')):
                raise http_error(bad_code)
            if path.endswith('AUTHORS.md'):
                return {'encoding':'base64','content':base64.b64encode(INVENTORY_RECORD.encode()).decode()}
            if '/good/' in path or '/bad/' in path:
                return [{'name':'AUTHORS.md','type':'file'}, {'name':'LICENSE','type':'file'}]
            raise AssertionError('Scope violation')
        with patch.object(audit,'api_json',side_effect=api):
            return audit.collect_public(OWNER)
    def test_missing_root_404(self):
        bad, good = self.collect(404)
        self.assertEqual(bad['license_status'],'ROOT_INVENTORY_UNAVAILABLE')
        self.assertEqual(bad['founder_record'],'UNREADABLE')
        self.assertFalse(bad['release_authorized'])
        self.assertEqual(good['founder_record'],'FOUNDER_DECLARED_CONTRIBUTIONS_PRESERVED')
        self.assertEqual(audit.summarize([bad,good])['root_inventory_unavailable'],1)
    def test_empty_root_409(self):
        bad, good = self.collect(409)
        self.assertEqual(bad['inventory_http_status'],409)
        self.assertEqual(len([bad,good]),2)
    def test_author_race_404(self):
        bad, good = self.collect(404,author=True)
        self.assertEqual(bad['founder_record'],'UNREADABLE')
        self.assertEqual(bad['license_status'],'ROOT_LICENSE_PRESENT_THIRD_PARTY_RIGHTS_UNVERIFIED')
    def test_rate_limit_aborts(self):
        for code in (401,403,429,500):
            with self.subTest(code=code), self.assertRaises(HTTPError):
                self.collect(code)
    def test_missing_root_cli_fails_closed(self):
        rows = self.collect(404)
        import tempfile, pathlib, json, sys
        with tempfile.TemporaryDirectory() as folder:
            target=pathlib.Path(folder)/'report.json'
            with patch.object(audit,'collect_public',return_value=rows), patch.object(sys,'argv',['audit','--out',str(target)]):
                with self.assertRaises(SystemExit) as cm:
                    audit.main()
            self.assertEqual(cm.exception.code,2)
            self.assertEqual(json.loads(target.read_text())['summary']['root_inventory_unavailable'],1)

if __name__ == "__main__":
    unittest.main()
