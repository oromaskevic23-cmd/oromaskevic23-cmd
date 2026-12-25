#!/usr/bin/env python3
"""Verify two GitHub Pages publication branches for search-engine eligibility.

Validates published source trees, not Google indexing or Search Console ownership.
Uses only Python stdlib. Never modifies content or collects personal data.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime
import json
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse, unquote

FOUNDER = "https://oromaskevic23-cmd.github.io/oromaskevic23-cmd/"
ECOSYSTEM = "https://oromaskevic23-cmd.github.io/Capital-Core-Public/"
SHOWCASE = FOUNDER + "imperial-core-preview/"
PORTRAIT = FOUNDER + "assets/alexander-romaskevich-founder-portrait.jpg"
SHOWCASE_LANGS = {"en", "en-US", "uk", "ru", "de-CH", "fr", "es", "pt", "ja", "zh", "ar", "it", "pl", "tr", "ko"}
GITHUB_PROFILE = "https://github.com/oromaskevic23-cmd"
LOCALES = {"en", "uk", "ru", "de", "fr", "es", "pt", "ja", "zh", "ar"}
NS = {
    "s": "http://www.sitemaps.org/schemas/sitemap/0.9",
    "xhtml": "http://www.w3.org/1999/xhtml",
}


class SEOError(RuntimeError):
    pass


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_head = False
        self.title_open = False
        self.script_open = False
        self.title = []
        self.script_data = []
        self.scripts = []
        self.head_links = []
        self.head_meta = []
        self.headings = 0
        self.lang = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang")
        if tag == "head":
            self.in_head = True
        if tag == "title" and self.in_head:
            self.title_open = True
        if tag == "meta" and self.in_head:
            self.head_meta.append(a)
        if tag == "link" and self.in_head:
            self.head_links.append(a)
        if tag == "script" and a.get("type") == "application/ld+json":
            self.script_open = True
            self.script_data = []
        if tag == "h1":
            self.headings += 1

    def handle_endtag(self, tag):
        if tag == "head":
            self.in_head = False
        if tag == "title":
            self.title_open = False
        if tag == "script" and self.script_open:
            self.scripts.append("".join(self.script_data))
            self.script_open = False

    def handle_data(self, text):
        if self.title_open:
            self.title.append(text)
        if self.script_open:
            self.script_data.append(text)


def demand(condition, message):
    if not condition:
        raise SEOError(message)


def local_page(site: Path, prefix: str, url: str) -> Path:
    demand(url.startswith(prefix) and "#" not in url and "?" not in url,
           "Unexpected or non-canonical sitemap URL: " + url)
    suffix = unquote(url[len(prefix):])
    demand("\\" not in suffix and not suffix.startswith("/") and
           all(p not in (".", "..") for p in suffix.split("/") if p),
           "Unsafe site-relative URL " + url)
    name = (suffix + "index.html") if suffix.endswith("/") or not suffix else suffix
    file = (site / name).resolve()
    demand(file.is_relative_to(site.resolve()), "Page escapes site root")
    demand(file.is_file(), "Sitemap URL lacks a published HTML file: " + url)
    return file


def validate_profile_page_dates(graphs, url):
    """Reject date-only timestamps Google flags on ProfilePage rich results."""
    for graph in graphs:
        if not isinstance(graph, dict) or graph.get("@type") != "ProfilePage":
            continue
        for name in ("dateCreated", "dateModified"):
            value = graph.get(name)
            if value is None:
                continue
            demand(isinstance(value, str) and "T" in value,
                   f"Invalid ProfilePage {name}: expected date and time on {url}")
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            except ValueError as exc:
                raise SEOError(f"Invalid ProfilePage {name} on {url}") from exc
            demand(parsed.tzinfo is not None and parsed.utcoffset() is not None,
                   f"Invalid ProfilePage {name}: timezone missing on {url}")


def validate_google_observation(status):
    """Allow only dated Search Console observations; do not infer indexing."""
    demand(isinstance(status, dict), "Missing Google evidence record")
    demand(status.get("google_indexed") in ("UNVERIFIED", "NOT_INDEXED_AT_INSPECTION"),
           "Unsubstantiated Google indexing claim")
    demand(status.get("google_search_console_verified") in ("UNVERIFIED", "VERIFIED"),
           "Unknown Search Console ownership status")
    demand(status.get("sitemap_submitted") in ("UNVERIFIED", "SUBMITTED"),
           "Unknown sitemap submission status")
    demand(status.get("evidence_is_not_independently_ranked") is True,
           "Google evidence must not imply a ranking")
    observed = (status.get("google_indexed") == "NOT_INDEXED_AT_INSPECTION" or
                status.get("google_search_console_verified") == "VERIFIED" or
                status.get("sitemap_submitted") == "SUBMITTED")
    if observed:
        demand(status.get("property") == FOUNDER and
               status.get("evidence_source") == "OWNER_SEARCH_CONSOLE_UI",
               "Google evidence must identify its verified property and source")
        recorded_at = status.get("recorded_at_utc")
        observation_date = status.get("observation_date_utc")
        demand(isinstance(recorded_at, str) and "T" in recorded_at and recorded_at.endswith("Z") and
               isinstance(observation_date, str),
               "Google observation requires its date and a recorded UTC timestamp")
        try:
            timestamp = datetime.fromisoformat(recorded_at.replace("Z", "+00:00"))
            observed_date = date.fromisoformat(observation_date)
        except ValueError as exc:
            raise SEOError("Invalid Google observation date or recorded timestamp") from exc
        demand(timestamp.tzinfo is not None and timestamp.utcoffset() is not None and
               observed_date <= timestamp.date(),
               "Google observation cannot be later than its recorded timestamp")
        demand(status.get("sitemap_url") == FOUNDER + "sitemap.xml",
               "Unexpected sitemap in Google observation")
        demand(status.get("sitemap_report_status") in
               ("COULD_NOT_FETCH", "PENDING", "SUCCESS"),
               "Google sitemap processing status must remain explicit")
        demand(status.get("indexing_request") in ("SUBMITTED", "NOT_SUBMITTED"),
               "Google indexing request status must remain explicit")
        if status.get("indexing_request") == "SUBMITTED":
            demand(status.get("founder_url_live_test") == "INDEXABLE",
                   "Indexing request requires an indexable live inspection")


def validate_page(site: Path, prefix: str, url: str):
    source = local_page(site, prefix, url).read_text(encoding="utf-8")
    demand(len(source) <= 2_000_000, "Oversize indexable page " + url)
    parser = Page()
    parser.feed(source)
    title = "".join(parser.title).strip()
    demand(10 <= len(title) < 135, "Bad title " + url)
    demand(parser.headings == 1, "Expected exactly one H1 " + url)
    demand(isinstance(parser.lang, str) and
           parser.lang.split("-", 1)[0].lower() in (LOCALES | SHOWCASE_LANGS),
           "Unexpected document language " + url)
    descriptions = [m.get("content", "") for m in parser.head_meta
                    if m.get("name", "").lower() == "description"]
    # CJK prose conveys more information per character; require meaningful text.
    description_min = 20 if parser.lang in ("zh", "ja") else 40
    demand(len(descriptions) == 1 and len(descriptions[0]) >= description_min,
           "Missing unique meaningful meta description " + url)
    directives = ",".join(m.get("content", "") for m in parser.head_meta
                         if m.get("name", "").lower() in ("robots", "googlebot")).lower()
    demand("noindex" not in directives and "nofollow" not in directives,
           "Search bot blocked in metadata " + url)
    canon = [l.get("href") for l in parser.head_links if l.get("rel") == "canonical"]
    demand(canon == [url], "Missing or conflicting self canonical " + url)
    alt = {l.get("hreflang") for l in parser.head_links
           if l.get("rel") == "alternate"}
    # New project details and portfolio directories are published in English
    # only. Do not falsely advertise translated URL alternatives for them.
    english_only = url in {
        FOUNDER + "projects/",
        FOUNDER + "engineering/",
        ECOSYSTEM + "reference/projects/",
        ECOSYSTEM + "reference/velion/",
    }
    localized_catalog = url in {FOUNDER+"projects/"+l+"/" for l in LOCALES-{"en"}}
    single_language = url in {FOUNDER+x+"/" for x in
                               ("romaskevich-authorship","imperium","ndb","dubai-2027")}
    required = set() if single_language else {"x-default", "en"} if english_only else {"x-default", "en", "ru", "uk"}
    if single_language:
        demand(parser.lang == "en" and not alt, "Unexpected translation declaration for English-only page "+url)
    if localized_catalog:
        expected = {**{l:FOUNDER+"projects/"+("" if l=="en" else l+"/") for l in LOCALES},
                    "x-default":FOUNDER+"projects/"}
        actual = {l.get("hreflang"):l.get("href") for l in parser.head_links if l.get("rel")=="alternate"}
        demand(actual==expected, "Incomplete catalog language alternatives "+url)
    demand(required.issubset(alt),
           "Missing declared language alternatives " + url)
    demand(parser.scripts, "No JSON-LD " + url)
    graphs = []
    for text in parser.scripts:
        try:
            data = json.loads(text)
        except ValueError as e:
            raise SEOError("Invalid JSON-LD on " + url) from e
        graphs.extend(data.get("@graph", [data]) if isinstance(data, dict) else data)
    validate_profile_page_dates(graphs, url)
    people = [g for g in graphs if isinstance(g, dict) and g.get("@type") == "Person"]
    if localized_catalog:
        collections=[g for g in graphs if isinstance(g,dict) and g.get("@type")=="CollectionPage"]
        demand(len(collections)==1 and collections[0].get("url")==url and
               collections[0].get("inLanguage")==parser.lang and
               collections[0].get("about",{}).get("@id")==SHOWCASE+"#organization",
               "Missing canonical localized collection identity "+url)
        demand(not people, "Unexpected duplicate founder identity on localized catalog "+url)
        validate_project_portfolio(site, url[len(prefix):]+"index.html", localized=True)
        return parser.lang
    if url == FOUNDER+"dubai-2027/":
        # Existing single-language product page uses Organization + SoftwareApplication,
        # not a founder profile. This validates read-only metadata, not contest eligibility.
        organizations=[g for g in graphs if isinstance(g,dict) and g.get("@type")=="Organization"]
        apps=[g for g in graphs if isinstance(g,dict) and (g.get("@type")=="SoftwareApplication" or
                (isinstance(g.get("@type"),list) and "SoftwareApplication" in g["@type"]))]
        demand(len(organizations)==1 and organizations[0].get("name")=="IMPERIAL Core" and
               organizations[0].get("url")==SHOWCASE and len(apps)==1 and not people,
               "Unexpected product schema identity "+url)
        return parser.lang
    demand(len(people) == 1, "Missing or duplicate Person entity " + url)
    person = people[0]
    demand(person.get("name") == "Alexander Romaskevich",
           "Identity name drift " + url)
    demand("RomaskevicH" in person.get("alternateName", []) and
           "Александр Николаевич Ромаскевич" in person.get("alternateName", []),
           "Official alias missing " + url)
    demand(GITHUB_PROFILE in person.get("sameAs", []),
           "Missing verified GitHub identity " + url)
    if url.startswith(SHOWCASE):
        demand(showcase_urls().get(parser.lang) == url, "Mismatched showcase locale for " + url)
        demand(person.get("image") == PORTRAIT,
               "Canonical founder portrait missing from showcase identity " + url)
        organizations = [g for g in graphs if g.get("@type") == "Organization"]
        demand(len(organizations) == 1 and organizations[0].get("url") == SHOWCASE
               and organizations[0].get("name") == "IMPERIAL Core",
               "Unexpected organization in the showcase " + url)
        alternates = {
            l.get("hreflang"): l.get("href") for l in parser.head_links
            if l.get("rel") == "alternate"
        }
        demand(alternates == {**showcase_urls(), "x-default": SHOWCASE},
               "Missing or invalid showcase language alternatives " + url)
    demand(not any(k in person for k in
                   ("homeLocation", "address", "birthPlace", "nationality",
                    "streetAddress", "telephone", "email")),
           "Sensitive location or identity fields should not be published " + url)
    return parser.lang


def validate_evidence_index(site: Path):
    """Ensure developer portfolio claims remain traceable and not self-awarded."""
    path = site / "engineering" / "evidence.json"
    demand(path.is_file(), "Machine-readable engineering evidence missing")
    try:
        evidence = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise SEOError("Malformed engineering evidence JSON") from exc
    demand(evidence.get("document_type", "").startswith("Public engineering evidence"),
           "Engineering record identity missing")
    subject = evidence.get("subject", {})
    demand(isinstance(subject, dict) and
           subject.get("official_profile") == GITHUB_PROFILE and
           subject.get("canonical_author_page") == FOUNDER,
           "Engineering evidence author identity conflict")
    runs = evidence.get("verified_examples", [])
    demand(isinstance(runs, list) and len(runs) >= 4,
           "Expected four source-backed engineering examples")
    for item in runs:
        demand(isinstance(item, dict) and item.get("result") == "SUCCESS" and
               str(item.get("artifact", "")).startswith(GITHUB_PROFILE + "/") and
               str(item.get("run", "")).startswith(GITHUB_PROFILE + "/") and
               "/actions/runs/" in str(item.get("run", "")) and
               len(str(item.get("limits", ""))) >= 20,
               "Unsupported CI evidence or missing limitations")
    validate_google_observation(evidence.get("indexing", {}))
    page = (site / "engineering" / "index.html").read_text(encoding="utf-8")
    demand("engineering/evidence.json" in page,
           "Machine-readable source evidence not linked from HTML")



REFERENCE_PROJECTS = {
    "VELION-LLM-Public", "CONSTRUCTOR-AI", "HANTER-Public",
    "Nano-Core-Agents-Public", "Legion-Public", "ORION-Public",
    "CYBER-HAK-Public", "IMPERIAL-Plugins", "IMPERIAL-n8n-Automation",
    "IMPERIAL-IPU", "Jem", "IMPERIAL-Venture-Factory",
    "Capital-Core-Public", "CRYPTO-IMPERIAL-Ecosystem-Public",
    "IMPERIUM", "N.D.B", "Lisa-", "IMPERIAL-AGI", "AGY",
    "Codex-Enterprise-IMPERIAL-Skills",
    "IMPERIAL-CRM-Autopilot", "IMPERIAL-Skill", "Supabase",
}

PUBLIC_PROJECTS = REFERENCE_PROJECTS | {
    "GUARDIAN-CORE","APPROVAL-GATEWAY","AUDIT-LEDGER","ZERO-TRUST","IMPERIAL-AUTOPILOT",
    "IMPERIAL-DUBAI-2027-Public","IMPERIAL-CORE-INVESTOR-RELATIONS",
    "IMPERIAL-Core-US-HoldCo-Founder-Control-Blueprint","NZT-","IMPERIAL-ART","MONARCH",
    "IMPERIAL-CORE-CLOUD-PUBLIC","Memori-",
}

PRIVATE_REPOSITORIES = {
    "IMPERIAL-Core-Private", "Codex--PRIVATE-", "HANTER-Private",
    "Nano-Core-Agents-Private", "Enterprise-IMPERIAL-Skills",
    "IMPERIAL-Engineering-Intelligence-", "Repository-name-IMPERIAL-Core",
}


def validate_project_portfolio(site: Path, location: str, localized: bool=False) -> None:
    """Ensure structured metadata and visible HTML catalog the same public sources.

    The published pages are manually maintained. This gate catches drift but
    does not infer future private/public GitHub visibility changes.
    """
    import re

    page = site / location
    demand(page.is_file(), "Missing public project catalog: " + location)
    body = page.read_text(encoding="utf-8")
    parser = Page()
    parser.feed(body)
    graphs = []
    for script in parser.scripts:
        obj = json.loads(script)
        graphs.extend(obj.get("@graph", [obj]) if isinstance(obj, dict) else obj)
    itemlists = [obj for obj in graphs if isinstance(obj, dict)
                 and obj.get("@type") == "ItemList"]
    if localized:
        itemlists = [obj["mainEntity"] for obj in graphs if isinstance(obj,dict)
                     and obj.get("@type")=="CollectionPage" and isinstance(obj.get("mainEntity"),dict)
                     and obj["mainEntity"].get("@type")=="ItemList"]
    expected_projects = REFERENCE_PROJECTS if location == "reference/projects/index.html" else PUBLIC_PROJECTS
    demand(len(itemlists) == 1, "Expected one project ItemList: " + location)
    items = itemlists[0].get("itemListElement", [])
    demand(itemlists[0].get("numberOfItems",len(items) if localized else None) == len(expected_projects)
           and len(items) == len(expected_projects),
           "Public project count drift: " + location)
    expected_links = {GITHUB_PROFILE + "/" + name for name in expected_projects}
    actual = [it.get("item",{}).get("url","") if localized else it.get("url", "") for it in items]
    demand(set(actual) == expected_links and len(actual) == len(set(actual)),
           "Project metadata missing/duplicate/foreign entry: " + location)
    demand([it.get("position") for it in items] ==
           list(range(1, len(items) + 1)),
           "Project list positions are inconsistent: " + location)
    displayed = {url for url in re.findall(
        r'<a[^>]+href="(https://github[.]com/oromaskevic23-cmd/[A-Za-z0-9_.-]+)"',
        body,
    )}
    demand(expected_links == displayed,
           "Visible project links do not match the exact approved inventory: " + location)
    demand(not any(GITHUB_PROFILE + "/" + private in body
                   for private in PRIVATE_REPOSITORIES),
           "Private repository leaked into crawlable catalog: " + location)
    demand("20-project" not in body and "Twenty public" not in body,
           "Stale portfolio count: " + location)


def showcase_urls():
    return {lang: SHOWCASE + ("" if lang == "en" else lang + "/")
            for lang in SHOWCASE_LANGS}


def audit(site: Path, prefix: str, expected_minimum: int):
    sitemap = site / "sitemap.xml"
    demand(sitemap.is_file(), "Missing sitemap.xml")
    try:
        tree = ET.parse(sitemap)
    except ET.ParseError as e:
        raise SEOError("Invalid sitemap XML " + prefix) from e
    locs = [u.text for u in tree.findall("s:url/s:loc", NS)]
    demand(len(locs) >= expected_minimum, "Sitemap has fewer indexable pages than expected")
    demand(len(locs) == len(set(locs)), "Duplicate sitemap loc")
    if prefix == FOUNDER:
        expected_languages = {**showcase_urls(), "x-default": SHOWCASE}
        localized_urls = set(showcase_urls().values())
        demand(localized_urls.issubset(locs), "Showcase languages missing from sitemap")
        for entry in tree.findall("s:url", NS):
            url = entry.findtext("s:loc", namespaces=NS)
            if url in localized_urls:
                alternates = {link.get("hreflang"): link.get("href")
                              for link in entry.findall("xhtml:link", NS)
                              if link.get("rel") == "alternate"}
                demand(alternates == expected_languages, "Incomplete sitemap language cluster for " + url)
        demand(FOUNDER + "projects/" in locs, "Founder project catalog missing from sitemap")
        demand(FOUNDER + "engineering/" in locs, "Evidence-based engineer page missing from sitemap")
        validate_evidence_index(site)
        validate_project_portfolio(site, "projects/index.html")
        # The founder landing page is a separate SEO entrypoint, not the project
        # catalog itself. It must not advertise outdated counts or dead repo aliases.
        home_html = (site / "index.html").read_text(encoding="utf-8")
        demand(f"{len(PUBLIC_PROJECTS)} public projects and references" in home_html
               and not any(f"{n} public projects and references" in home_html for n in (20,23,35)),
               "Founder homepage portfolio count does not match current registry")
        for obsolete in (
            "https://github.com/oromaskevic23-cmd/IMPERIAL-Core-Public",
            "https://github.com/oromaskevic23-cmd/HANTER\\\"",
            "https://github.com/oromaskevic23-cmd/AGY---PUBLIC-",
        ):
            demand(obsolete not in home_html, "Obsolete public project link on founder homepage")
    if prefix == ECOSYSTEM:
        validate_project_portfolio(site, "reference/projects/index.html")
        for suffix in ("reference/projects/", "reference/velion/"):
            demand(ECOSYSTEM + suffix in locs, "Project architecture page missing: " + suffix)
        reference_sitemap = site / "reference" / "sitemap.xml"
        demand(reference_sitemap.is_file(), "Primary reference sitemap missing")
        reference_urls = [u.text for u in ET.parse(reference_sitemap).findall("s:url/s:loc", NS)]
        demand(len(reference_urls) >= 5, "Expected the existing reference routes")
        demand(set(reference_urls).issubset(set(locs)),
               "One or more primary reference URLs missing from root sitemap")
        for lang in LOCALES:
            suffix = "" if lang == "en" else ("de-CH/" if lang == "de" else lang + "/")
            target = SHOWCASE + suffix
            redirect = (site / "reference" / suffix / "index.html").read_text(encoding="utf-8")
            parser = Page()
            parser.feed(redirect)
            demand(any(m.get("http-equiv") == "refresh" and m.get("content") == "0; url=" + target
                       for m in parser.head_meta), "Legacy showcase redirect missing: " + suffix)
            demand(prefix + "reference/" + suffix not in locs,
                   "A moved showcase page remains in the legacy sitemap: " + suffix)
        demand(prefix + "reference/constructor-ai/" in reference_urls,
               "CONSTRUCTOR AI reference route missing")
    langs = set()
    for url in locs:
        langs.add(validate_page(site, prefix, url).split("-", 1)[0].lower())
    demand(LOCALES.issubset(langs), "Missing one or more languages from sitemap")
    robots = (site / "robots.txt").read_text(encoding="utf-8").lower()
    demand("disallow: /" not in robots and
           ("sitemap: " + prefix.lower() + "sitemap.xml") in robots,
           "Unexpected project sitemap or robots directives")
    demand((site / "index.html").is_file(), "Missing home page")
    return len(locs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--founder-tree", type=Path, required=True)
    parser.add_argument("--ecosystem-tree", type=Path, required=True)
    args = parser.parse_args()
    n1 = audit(args.founder_tree, FOUNDER, 10)
    n2 = audit(args.ecosystem_tree, ECOSYSTEM, 10)
    print(f"PASS: {n1} founder site URLs + {n2} ecosystem site URLs, "
          "canonicals, language clusters, structured identity and privacy.")
    print("BOUNDARY: verified GitHub Pages published source trees, NOT Google crawl,"
          " indexing, rankings, Search Console ownership or sitemap submission.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (SEOError, OSError) as exc:
        print("FAIL:", exc, file=sys.stderr)
        sys.exit(1)
