"""Read-only HTTPS availability probe for approved public resources."""
import json
import urllib.request
import urllib.error
from datetime import datetime, timezone

BASE = "https://oromaskevic23-cmd.github.io/oromaskevic23-cmd/"
TARGETS = {"profile": ("", b"IMPERIAL Core"), "catalog": ("projects/", b"IMPERIAL Core"), "sitemap": ("sitemap.xml", b"<urlset"), "ai_discovery": ("llms.txt", b"IMPERIAL")}
for language in ("ru", "uk", "de", "fr", "es", "pt", "zh", "ja", "ar"):
    TARGETS["catalog_" + language] = ("projects/" + language + "/", b"IMPERIAL Core")

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def main():
    opener = urllib.request.build_opener(NoRedirect())
    results = []
    for name, (path, marker) in TARGETS.items():
        url = BASE + path
        row = {"resource": name, "url": url, "indexing": "UNKNOWN"}
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "IMPERIAL-Public-Availability/1.0"})
            with opener.open(request, timeout=15) as response:
                row.update(http=response.status, final_url=response.geturl())
                body = response.read(2_000_000)
                row["status"] = "PASS" if response.status == 200 and response.geturl() == url and marker in body else "FAIL"
        except urllib.error.HTTPError as exc:
            row.update(status="FAIL", http=exc.code)
        except (OSError, ValueError) as exc:
            row.update(status="UNKNOWN", error=type(exc).__name__)
        results.append(row)
    print(json.dumps({"checked_at": datetime.now(timezone.utc).isoformat(), "results": results}, indent=2))
    return int(any(row["status"] != "PASS" for row in results))

if __name__ == "__main__":
    raise SystemExit(main())
