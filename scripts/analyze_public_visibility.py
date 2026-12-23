"""Summarize public visibility evidence without claiming search indexing."""
import json
from pathlib import Path

def summarize(root):
    tasks = []
    counts = {"PASS": 0, "FAIL": 0, "UNKNOWN": 0}
    for name in ("catalog", "availability", "references", "multilingual"):
        try:
            report = json.loads((root / (name + ".json")).read_text())
            rows = report.get("results", [report])
            if not isinstance(rows, list) or not rows:
                raise ValueError("empty report")
            if any(not isinstance(row, dict) or not isinstance(row.get("status"), str) or row["status"] not in counts for row in rows):
                raise ValueError("invalid evidence row")
            for row in rows:
                status = row["status"]
                counts[status] += 1
                if status != "PASS":
                    tasks.append({"source": name, "target": row.get("url", name), "status": status, "priority": "P1" if status == "FAIL" else "P2", "action": "VERIFY_AND_PROPOSE_REPAIR", "approval_required": True})
        except (OSError, ValueError, TypeError, AttributeError):
            counts["UNKNOWN"] += 1
            tasks.append({"source": name, "status": "UNKNOWN", "priority": "P1", "action": "RECOVER_EVIDENCE", "approval_required": True})
    return {"counts": counts, "tasks": tasks, "indexing": "UNKNOWN", "hanter_delivery": "NOT_IMPLEMENTED", "automatic_mutation": False}

if __name__ == "__main__":
    print(json.dumps(summarize(Path("evidence")), indent=2))
