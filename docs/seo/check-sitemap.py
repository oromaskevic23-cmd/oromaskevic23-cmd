"""Check sitemap coverage and canonical/hreflang consistency. Run from any directory."""
from html.parser import HTMLParser
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
BASE = 'https://oromaskevic23-cmd.github.io/oromaskevic23-cmd/'
NS = {'sm': 'http://www.sitemaps.org/schemas/sitemap/0.9', 'x': 'http://www.w3.org/1999/xhtml'}


class HeadLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.canonicals = []
        self.alternates = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag != 'link':
            return
        if attrs.get('rel') == 'canonical':
            self.canonicals.append(attrs['href'])
        if attrs.get('rel') == 'alternate' and 'hreflang' in attrs:
            self.alternates.append((attrs['hreflang'], attrs['href']))


def require(condition, message):
    if not condition:
        raise SystemExit(message)


root = ET.parse(ROOT / 'sitemap.xml').getroot()
require(root.tag == '{' + NS['sm'] + '}urlset', 'Invalid sitemap root')
entries = root.findall('sm:url', NS)
urls = [entry.findtext('sm:loc', namespaces=NS) for entry in entries]
require(len(urls) == len(set(urls)), 'Duplicate XML sitemap URLs')
require(urls == (ROOT / 'sitemap.txt').read_text(encoding='utf-8').splitlines(), 'XML/TXT sitemap mismatch')
expected = {BASE + f.relative_to(ROOT).as_posix().removesuffix('index.html') for f in ROOT.rglob('index.html')}
require(set(urls) == expected, 'Sitemap does not match the HTML page inventory')
for url, entry in zip(urls, entries):
    html = HeadLinks()
    html.feed((ROOT / url.removeprefix(BASE) / 'index.html').read_text(encoding='utf-8'))
    require(html.canonicals == [url], f'Canonical mismatch for {url}')
    alternates = [(link.get('hreflang'), link.get('href')) for link in entry.findall('x:link', NS)]
    require(len({lang for lang, _ in alternates}) == len(alternates), f'Duplicate sitemap language for {url}')
    require(sorted(alternates) == sorted(html.alternates), f'HTML/XML hreflang mismatch for {url}')
    require(all(target in expected for _, target in alternates), f'Unknown alternate page for {url}')
print(f'PASS: {len(urls)} sitemap URLs agree across XML, TXT and HTML.')
