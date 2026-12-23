#!/usr/bin/env python3
"""Read-only public portfolio consistency check. No network or credentials."""
import argparse
import json
from html.parser import HTMLParser
from pathlib import Path

class Catalog(HTMLParser):
    def __init__(self):
        super().__init__()
        self.capture = False
        self.blocks = []
        self.links = set()
        self.ids = set()
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script" and a.get("type") == "application/ld+json":
            self.capture = True
            self.blocks.append("")
        if tag == "a" and "href" in a:
            self.links.add(a["href"])
        if "id" in a:
            self.ids.add(a["id"])
    def handle_endtag(self, tag):
        if tag == "script":
            self.capture = False
    def handle_data(self, data):
        if self.capture:
            self.blocks[-1] += data

def main():
    p = argparse.ArgumentParser()
    p.add_argument("catalog", type=Path)
    args = p.parse_args()
    c = Catalog()
    c.feed(args.catalog.read_text(encoding="utf-8"))
    nodes = [n for b in c.blocks for n in json.loads(b).get("@graph", [])]
    works = [n for n in nodes if n.get("@type") == "CreativeWork"]
    lists = [n for n in nodes if n.get("@type") == "ItemList"]
    errors = []
    ids = [w.get("@id") for w in works]
    urls = [w.get("url") for w in works]
    if not works or len(lists) != 1:
        errors.append("Missing works or unique ItemList")
    if None in ids or len(set(ids)) != len(ids):
        errors.append("Missing or duplicate entity IDs")
    if None in urls or len(set(urls)) != len(urls):
        errors.append("Missing or duplicate source URLs")
    for w in works:
        if w.get("url") not in c.links:
            errors.append("Source not visible: " + str(w.get("name")))
        if str(w.get("@id")).split("#")[-1] not in c.ids:
            errors.append("Missing anchor: " + str(w.get("name")))
    if len(lists) == 1:
        items = lists[0].get("itemListElement", [])
        refs = [i.get("item", {}).get("@id") for i in items]
        if sorted(str(x) for x in refs) != sorted(str(x) for x in ids):
            errors.append("ItemList and entity records differ")
    print(json.dumps({"status": "FAIL" if errors else "PASS", "records": len(works), "errors": errors, "external_availability": "UNKNOWN", "authorship": "UNKNOWN"}, indent=2))
    return int(bool(errors))

if __name__ == "__main__":
    raise SystemExit(main())
