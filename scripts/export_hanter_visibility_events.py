"""Prepare local HANTER candidate events; no delivery or execution."""
import hashlib
import json
import re
from pathlib import Path

BASE = "https://oromaskevic23-cmd.github.io/oromaskevic23-cmd/"
PUBLIC_PAGES = {BASE + p for p in ("", "projects/", "sitemap.xml", "llms.txt")}
PUBLIC_PAGES.update(BASE + "projects/" + lang + "/" for lang in ("ru", "uk", "de", "fr", "es", "pt", "zh", "ja", "ar"))
PUBLIC_REPO = re.compile(r"https://github\.com/oromaskevic23-cmd/[A-Za-z0-9_.-]+(?:/blob/[A-Za-z0-9_.-]+/AUTHORS\.md)?")

def allowed_target(source, target):
    if not isinstance(target, str):
        return False
    if target == source:
        return True
    if source == "availability":
        return target in PUBLIC_PAGES
    if source == "references":
        return PUBLIC_REPO.fullmatch(target) is not None
    return False

def export(report):
    if not isinstance(report, dict) or report.get("automatic_mutation") is not False:
        raise ValueError("invalid analytics report")
    tasks = report.get("tasks")
    if not isinstance(tasks, list):
        raise ValueError("invalid tasks")
    events = {}
    for task in tasks:
        if not isinstance(task, dict) or task.get("status") not in ("FAIL", "UNKNOWN") or task.get("source") not in ("catalog", "availability", "references", "multilingual") or task.get("approval_required") is not True:
            raise ValueError("invalid task")
        target = task.get("target", task["source"])
        if not allowed_target(task["source"], target):
            raise ValueError("invalid target")
        payload = {"source": task["source"], "status": task["status"], "target": target}
        key = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        events[key] = {"event_id": key, "type": "PUBLIC_VISIBILITY_DIAGNOSTIC", "payload": payload, "priority": "P1" if task["status"] == "FAIL" else "P2", "approval_required": True, "execution_allowed": False, "ai_passport": "UNVERIFIED", "enterprise_skill": "UNVERIFIED", "guardian_core": "PENDING", "approval_gateway": "PENDING", "owner_stop": "UNKNOWN", "audit_ledger": "NOT_RECORDED", "delivery": "NOT_SENT"}
    return {"schema_version": "0.1", "events": list(events.values()), "runtime_integration": "NOT_IMPLEMENTED"}

if __name__ == "__main__":
    print(json.dumps(export(json.loads(Path("evidence/analytics.json").read_text())), indent=2))
