"""Offline verification of multilingual public catalog discovery."""
import json
import sys
from pathlib import Path
from html.parser import HTMLParser
from xml.etree import ElementTree as ET

BASE = "https://oromaskevic23-cmd.github.io/oromaskevic23-cmd/projects/"
LANGS = ("en", "ru", "uk", "de", "fr", "es", "pt", "zh", "ja", "ar")
def url(lang):
    return BASE if lang in ("en", "x-default") else BASE + lang + "/"

class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.anchors = []
        self.lang = None
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "link":
            self.links.append(a)
        if tag == "a":
            self.anchors.append(a)
        if tag == "html":
            self.lang = a.get("lang")

def check(root):
    errors = []
    for lang in LANGS:
        path = root / "projects" / ("" if lang == "en" else lang) / "index.html"
        try:
            p = Page()
            p.feed(path.read_text(encoding="utf-8"))
            if p.lang != lang:
                errors.append(lang + ": html language")
            if [a.get("href") for a in p.links if a.get("rel") == "canonical"] != [url(lang)]:
                errors.append(lang + ": canonical")
            actual = sorted((a.get("hreflang",""), a.get("href","")) for a in p.links if a.get("rel") == "alternate" and "hreflang" in a)
            expected = sorted((l,url(l)) for l in (*LANGS,"x-default"))
            if actual != expected:
                errors.append(lang + ": hreflang")
            if not all(any(a.get("href") == url(l) and a.get("hreflang") == l for a in p.anchors) for l in LANGS):
                errors.append(lang + ": navigation")
        except (OSError, ValueError) as exc:
            errors.append(lang + ": " + type(exc).__name__)
    try:
        locations = [e.text for e in ET.parse(root / "sitemap.xml").getroot().iter() if e.tag.split("}")[-1] == "loc"]
        llms = (root / "llms.txt").read_text(encoding="utf-8")
        for lang in LANGS:
            if locations.count(url(lang)) != 1:
                errors.append(lang + ": sitemap")
            if "(" + url(lang) + ")" not in llms:
                errors.append(lang + ": llms")
    except (OSError, ValueError, ET.ParseError) as exc:
        errors.append("discovery files: " + type(exc).__name__)
    return {"status":"FAIL" if errors else "PASS","languages":len(LANGS),"errors":errors,"indexing":"UNKNOWN"}

if __name__ == "__main__":
    result = check(Path(sys.argv[1]))
    print(json.dumps(result, indent=2))
    raise SystemExit(int(result["status"] != "PASS"))
