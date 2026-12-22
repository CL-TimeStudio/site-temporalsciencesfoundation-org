#!/usr/bin/env python3
"""check-site.py - the gate for the site. Standard library only.

    python gate/check-site.py            review mode: placeholders and the draft mark are listed, not failed
    python gate/check-site.py --strict   cutover mode: any placeholder or draft mark is a failure

Checks, on every file under docs/:
  G-1  no outside requests: nothing the page LOADS (script, stylesheet, font, image, icon, media, frame,
       CSS url()) comes from another host. Plain links a visitor clicks are allowed and listed.
  G-2  nothing stored on the visitor's device: no cookie, localStorage, sessionStorage or indexedDB in any script.
  G-3  every local file a page points at exists, and every #anchor exists on its target page.
  G-4  text files are LF, with no byte-order mark.
  G-5  placeholders (class "ph") and the draft mark (data-draft): listed; refused with --strict.
Exit code 0 = pass, 1 = fail.
"""
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
STRICT = "--strict" in sys.argv[1:]
TEXT_EXT = {".html", ".css", ".js", ".svg", ".txt", ".xml", ".md", ".py", ".json"}
LOAD_ATTRS = {
    "script": ["src"], "img": ["src", "srcset"], "source": ["src", "srcset"], "video": ["src", "poster"],
    "audio": ["src"], "iframe": ["src"], "embed": ["src"], "object": ["data"], "track": ["src"], "use": ["href"],
}
LINK_RELS_THAT_LOAD = {"stylesheet", "preload", "icon", "apple-touch-icon", "manifest", "modulepreload", "prefetch", "preconnect", "dns-prefetch"}
STORAGE = re.compile(r"\b(document\.cookie|localStorage|sessionStorage|indexedDB)\b")

fails, notes = [], []


def fail(msg):
    fails.append(msg)


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__(convert_charrefs=True)
        self.path = path
        self.loads, self.links, self.ids, self.placeholders = [], [], set(), []
        self.draft = False
        self._ph_depth = 0
        self._ph_text = []
        self._ph_line = 0
        self.inline_js = []
        self._in_script = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        line = self.getpos()[0]
        if "id" in a and a["id"]:
            self.ids.add(a["id"])
        if tag == "html" and "data-draft" in a:
            self.draft = True
        if tag == "link":
            rels = set((a.get("rel") or "").lower().split())
            if rels & LINK_RELS_THAT_LOAD and a.get("href"):
                self.loads.append((line, a["href"]))
        for attr in LOAD_ATTRS.get(tag, []):
            if a.get(attr):
                for part in a[attr].split(","):
                    self.loads.append((line, part.strip().split(" ")[0]))
        if a.get("style") and "url(" in a["style"]:
            for u in re.findall(r"url\(\s*['\"]?([^'\")]+)", a["style"]):
                self.loads.append((line, u))
        if tag == "a" and a.get("href"):
            self.links.append((line, a["href"]))
        if tag == "script":
            self._in_script = not a.get("src")
        if self._ph_depth:
            self._ph_depth += 1
        elif "ph" in (a.get("class") or "").split():
            self._ph_depth, self._ph_text, self._ph_line = 1, [], line

    def handle_endtag(self, tag):
        if tag == "script":
            self._in_script = False
        if self._ph_depth:
            self._ph_depth -= 1
            if self._ph_depth == 0:
                self.placeholders.append((self._ph_line, "".join(self._ph_text).strip()))

    def handle_data(self, data):
        if self._ph_depth:
            self._ph_text.append(data)
        if self._in_script:
            self.inline_js.append((self.getpos()[0], data))


def is_outside(url):
    u = url.strip()
    return u.startswith("//") or urlsplit(u).scheme in ("http", "https")


def rel(p):
    return p.relative_to(ROOT).as_posix()


if not DOCS.is_dir():
    print("FAIL: no docs/ folder at", ROOT)
    sys.exit(1)

pages = {}
for f in sorted(DOCS.rglob("*")):
    if not f.is_file():
        continue
    raw = f.read_bytes()
    if f.suffix.lower() in TEXT_EXT:
        if b"\r" in raw:
            fail(f"G-4 {rel(f)}: holds carriage returns (must be LF)")
        if raw.startswith(b"\xef\xbb\xbf"):
            fail(f"G-4 {rel(f)}: starts with a byte-order mark")
    text = raw.decode("utf-8", errors="replace") if f.suffix.lower() in TEXT_EXT else ""
    if f.suffix.lower() == ".html":
        p = Page(f)
        p.feed(text)
        pages[f] = p
        for line, js in p.inline_js:
            if STORAGE.search(js):
                fail(f"G-2 {rel(f)}:{line}: inline script touches device storage")
    elif f.suffix.lower() == ".js":
        for n, row in enumerate(text.splitlines(), 1):
            code = row.split("//")[0]
            if STORAGE.search(code):
                fail(f"G-2 {rel(f)}:{n}: script touches device storage")
            if re.search(r"\b(fetch|XMLHttpRequest|sendBeacon|WebSocket|EventSource)\b", code):
                notes.append(f"note {rel(f)}:{n}: script makes a network call - confirm it reaches only this site's own backend")
    elif f.suffix.lower() == ".css":
        for n, row in enumerate(text.splitlines(), 1):
            for u in re.findall(r"url\(\s*['\"]?([^'\")]+)", row):
                if is_outside(u):
                    fail(f"G-1 {rel(f)}:{n}: loads from outside: {u}")
                elif not u.startswith("data:") and not (f.parent / u.split("#")[0].split("?")[0]).resolve().is_file():
                    fail(f"G-3 {rel(f)}:{n}: missing file: {u}")
            if re.search(r"@import", row):
                fail(f"G-1 {rel(f)}:{n}: @import is not allowed")


def local_target(page_file, url):
    """Return (file, fragment) for a local url, or (None, None) when it is not a local file reference."""
    parts = urlsplit(url)
    if parts.scheme or url.startswith("//"):
        return None, None
    path = parts.path
    if path.startswith("/"):
        target = DOCS / path.lstrip("/")
    elif path in ("", "./"):
        target = page_file if path == "" else page_file.parent / "index.html"
    else:
        target = page_file.parent / path
    if target.is_dir():
        target = target / "index.html"
    return target.resolve(), parts.fragment


outbound, placeholders, drafts = [], [], []
for f, p in pages.items():
    for line, url in p.loads:
        if is_outside(url):
            fail(f"G-1 {rel(f)}:{line}: loads from outside: {url}")
            continue
        if url.startswith("data:"):
            continue
        target, _ = local_target(f, url)
        if target is not None and not target.is_file():
            fail(f"G-3 {rel(f)}:{line}: missing file: {url}")
    for line, url in p.links:
        scheme = urlsplit(url).scheme
        if scheme in ("http", "https") or url.startswith("//"):
            outbound.append(f"{rel(f)}:{line}: {url}")
            continue
        if scheme in ("mailto", "tel"):
            continue
        target, frag = local_target(f, url)
        if target is None:
            continue
        if not target.is_file():
            fail(f"G-3 {rel(f)}:{line}: link to a missing page: {url}")
        elif frag and target in pages and frag not in pages[target].ids:
            fail(f"G-3 {rel(f)}:{line}: no #{frag} on {rel(target)}")
    for line, text in p.placeholders:
        placeholders.append(f"{rel(f)}:{line}: {text}")
    if p.draft:
        drafts.append(rel(f))

print(f"check-site: {len(pages)} pages under docs/, mode = {'STRICT (cutover)' if STRICT else 'review'}")
print(f"  outbound links a visitor can click: {len(outbound)}")
for o in outbound:
    print("    " + o)
print(f"  placeholders: {len(placeholders)}")
for ph in placeholders:
    print("    " + ph)
print(f"  pages carrying the draft mark: {len(drafts)}" + (" (" + ", ".join(drafts) + ")" if drafts else ""))
for n in notes:
    print("  " + n)
if STRICT:
    if placeholders:
        fail(f"G-5 {len(placeholders)} placeholder(s) remain")
    if drafts:
        fail(f"G-5 the draft mark is still on: {', '.join(drafts)}")
if fails:
    print("FAIL")
    for x in fails:
        print("  " + x)
    sys.exit(1)
print("PASS")
