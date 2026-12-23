"""Probe public catalog references without credentials or publication."""
import json
import re
import sys
import urllib.request
import urllib.error
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

ALLOW = re.compile(r"https://github\.com/oromaskevic23-cmd/[A-Za-z0-9_.-]+(?:/blob/[A-Za-z0-9_.-]+/AUTHORS\.md)?$")
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def probe(url):
    row = {"url": url, "indexing": "UNKNOWN", "authorship": "UNKNOWN"}
    if not isinstance(url, str) or not ALLOW.fullmatch(url):
        return dict(row, status="UNKNOWN", reason="outside approved URL scope")
    try:
        opener = urllib.request.build_opener(NoRedirect())
        req = urllib.request.Request(url, headers={"User-Agent": "IMPERIAL-Public-Reference-Check/1.0"})
        with opener.open(req, timeout=10) as res:
            return dict(row, status="PASS" if res.status == 200 else "UNKNOWN", http=res.status)
    except urllib.error.HTTPError as exc:
        return dict(row, status="FAIL" if exc.code in (404, 410) else "UNKNOWN", http=exc.code)
    except (OSError, ValueError) as exc:
        return dict(row, status="UNKNOWN", reason=type(exc).__name__)

def main():
    html = Path(sys.argv[1]).read_text(encoding="utf-8")
    graph = json.loads(re.search(r'<script type="application/ld\+json">([\s\S]*?)</script>', html).group(1))["@graph"]
    works = [n for n in graph if n.get("@type") == "CreativeWork"]
    urls = sorted({u for w in works for u in (w.get("url"), w.get("citation", {}).get("url")) if isinstance(u, str)})
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(probe, urls))
    print(json.dumps({"checked_at": datetime.now(timezone.utc).isoformat(), "records": len(works), "references": len(urls), "results": results}, indent=2))
    return int(not works or not urls or any(r["status"] != "PASS" for r in results))

if __name__ == "__main__":
    raise SystemExit(main())
