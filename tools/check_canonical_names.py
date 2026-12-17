"""Read-only naming gate. Registry is JSON-compatible YAML (no dependencies)."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

POLICY_REPO = "oromaskevic23-cmd/oromaskevic23-cmd"

def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args])

def validate_architecture_contract(p):
    c = p["architecture_contract"]
    if c["command_chain"] != ["Architect", "HANTER", "Federated Orchestrators", "Nano Core Agents"]:
        raise ValueError("Canonical command hierarchy changed")
    if c["orchestration"] != "Federated Multi-Orchestrator Architecture":
        raise ValueError("Federation requirement changed")
    if c["domain_structure"] != "Multiple organizations and professional teams; dynamic Nano Core Agents":
        raise ValueError("Domain structure changed")
    if any(c[k] is not True for k in ("name_registry_is_not_authority_hierarchy",
                                        "owner_final_authority", "owner_stop_dominant",
                                        "change_requires_explicit_approval")):
        raise ValueError("Architect authority or separation of concerns changed")
    if c["global_runtime_orchestrator"] is not False or c["change_authority"] != "Architect":
        raise ValueError("Unauthorized orchestration or change authority")
    security = {"AI Passport", "Enterprise Skills", "Guardian Core", "Approval Gateway",
                "Audit Ledger", "Zero Trust", "Public/Private Boundary", "CRYPTO IMPERIAL Ecosystem Boundary"}
    if set(c["security_requirements"]) != security or not security.issubset(p["canonical_names"]):
        raise ValueError("Required governance boundaries missing")
    if p["canonical_names"].index("HANTER") >= p["canonical_names"].index("Nano Core Agents"):
        raise ValueError("Canonical registry presentation order changed")

def load_policy(path):
    p = json.loads(Path(path).read_text(encoding="utf-8"))
    if p["schema_version"] != "1.0.1" or p["distribution"]["repository"] != POLICY_REPO:
        raise ValueError("Unexpected policy schema or source")
    validate_architecture_contract(p)
    names = p["canonical_names"]
    if len(names) != len(set(names)) or not p["forbidden_aliases"]:
        raise ValueError("Invalid registry")
    for r in p["forbidden_aliases"]:
        if r["replace_with"] not in names or not r["match"] or any(not x for x in r["match"]):
            raise ValueError("Invalid alias rule")
    if set(p["exclude_paths"]) != {"canonical-names.yaml", "CHANGELOG*", "**/CHANGELOG*", "docs/decisions/**"}:
        raise ValueError("Unexpected exclusion scope")
    for e in p["approved_exceptions"]:
        if not all(e.get(k) for k in ("repository", "path", "line_sha256", "approval_ref", "audit_ref", "justification")):
            raise ValueError("Incomplete approved exception")
        if not re.fullmatch(r"[0-9a-f]{64}", e["line_sha256"]):
            raise ValueError("Invalid exception digest")
    return p

def excluded(path, repository):
    return (path == "canonical-names.yaml" and repository == POLICY_REPO
            or PurePosixPath(path).name.startswith("CHANGELOG")
            or path.startswith("docs/decisions/"))

def findings(lines, path, repository, policy):
    for number, line in lines:
        digest = hashlib.sha256(line.encode("utf-8")).hexdigest()
        for rule in policy["forbidden_aliases"]:
            flags = 0 if rule["case_sensitive"] else re.IGNORECASE
            for alias in rule["match"]:
                if re.search(re.escape(alias), line, flags):
                    allowed = any(e["repository"] == repository and e["path"] == path
                                  and e["line_sha256"] == digest for e in policy["approved_exceptions"])
                    yield {"path": path, "line": number, "line_sha256": digest,
                           "canonical": rule["replace_with"], "status": "EXCEPTION" if allowed else "VIOLATION"}

def added_lines(patch):
    number = None
    for line in patch.splitlines():
        if line.startswith("@@ "):
            match = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@", line)
            if match is None:
                raise ValueError("Unrecognized diff hunk")
            number = int(match.group(1))
        elif number is not None and line.startswith("+"):
            yield number, line[1:]
            number += 1
        elif number is not None and line.startswith(" "):
            number += 1

def run(root, base, head, repository, policy):
    for ref in (base, head):
        if not re.fullmatch(r"[0-9a-f]{40}", ref):
            raise ValueError("Expected immutable commit SHA")
        git(root, "cat-file", "-e", ref + "^{commit}")
    paths = git(root, "diff", "--name-only", "-z", "--no-renames", base, head).split(b"\0")
    report = {"repository": repository, "base_sha": base, "head_sha": head, "findings": [],
              "excluded_paths": [], "manual_review_paths": [], "scanned_paths": [], "scope": "added_lines"}
    for raw in filter(None, paths):
        path = raw.decode("utf-8")
        if excluded(path, repository):
            report["excluded_paths"].append(path)
            continue
        patch = git(root, "--literal-pathspecs", "diff", "--no-ext-diff", "--no-textconv",
                    "--no-renames", "--unified=0", base, head, "--", path)
        try:
            decoded = patch.decode("utf-8")
        except UnicodeDecodeError:
            report["manual_review_paths"].append(path)
            continue
        if "\0" in decoded or "Binary files " in decoded or "GIT binary patch" in decoded or "Subproject commit " in decoded:
            report["manual_review_paths"].append(path)
            continue
        report["scanned_paths"].append(path)
        report["findings"].extend(findings(added_lines(decoded), path, repository, policy))
    report["violations"] = sum(x["status"] == "VIOLATION" for x in report["findings"])
    report["status"] = "FAIL" if report["violations"] or report["manual_review_paths"] else "PASS"
    return report

def main():
    ap = argparse.ArgumentParser()
    for name in ("root", "policy", "repository", "base", "head", "report"):
        ap.add_argument("--" + name, required=True)
    a = ap.parse_args()
    try:
        report = run(Path(a.root), a.base, a.head, a.repository, load_policy(a.policy))
    except Exception as exc:
        report = {"status": "ERROR", "error_type": type(exc).__name__, "repository": a.repository,
                  "base_sha": a.base, "head_sha": a.head}
    Path(a.report).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Canonical naming gate:", report["status"])
    return 0 if report["status"] == "PASS" else 1

if __name__ == "__main__":
    sys.exit(main())
