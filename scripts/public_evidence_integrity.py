"""Generate and verify a local evidence integrity manifest, not a signature."""
import hashlib
import json
import sys
from pathlib import Path

FILES = ("multilingual.json", "catalog.json", "availability.json", "references.json", "analytics.json", "hanter-candidates.json", "provenance.txt")

def manifest(root):
    entries = {}
    for name in FILES:
        path = root / name
        if path.is_symlink() or not path.is_file():
            entries[name] = {"status": "MISSING_OR_UNSAFE"}
            continue
        data = path.read_bytes()
        entries[name] = {"status": "PRESENT" if data else "EMPTY", "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    return {"schema_version": "0.1", "files": entries, "authentication": "UNVERIFIED", "complete": all(v["status"] == "PRESENT" for v in entries.values())}

def main():
    root = Path("evidence")
    path = root / "integrity.json"
    current = manifest(root)
    if sys.argv[1:] == ["verify"]:
        return int(not current["complete"] or json.loads(path.read_text()) != current)
    if sys.argv[1:]:
        return 2
    path.write_text(json.dumps(current, indent=2) + "\n")
    return int(not current["complete"])

if __name__ == "__main__":
    raise SystemExit(main())
