"""Checks every internal link and anchor of build/site, including the raw HTML ones MkDocs skips. Run after build.py."""
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import unquote

os.chdir(Path(__file__).resolve().parents[1] / "build" / "site")
ids, bad, n = {}, set(), 0


def ids_of(page):
    if page not in ids:
        ids[page] = set(re.findall(r'\bid="?([^"\s>]+)', open(page, encoding="utf-8").read())) if os.path.exists(page) else None
    return ids[page]


links = [("index.html", v["url"]) for v in json.load(open("assets/graph.json")).values()]
for page in map(str, Path(".").rglob("*.html")):
    if page != "404.html":   # its links are absolute
        links += [(page, h) for h in re.findall(r'<a [^>]*href="([^"]+)"', open(page, encoding="utf-8").read())]
for page, href in links:
    if re.match(r"(https?|mailto|javascript):", href):
        continue
    n += 1
    path, _, frag = href.partition("#")
    target = os.path.normpath(os.path.join(os.path.dirname(page), path)) if path else page
    target = os.path.join(target, "index.html") if os.path.isdir(target) else target
    found = ids_of(target)
    if found is None or (frag and "explorer" not in target and unquote(frag) not in found):
        bad.add((page, href))
print(f"{n} internal links, {len(bad)} broken")
for b in sorted(bad):
    print("  ", *b)
sys.exit(bool(bad))
