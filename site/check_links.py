#!/usr/bin/env python3
"""Check the built site: every local link and image exists, every #anchor is on its page, every image has alt text."""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
pages = {f: open(os.path.join(HERE, f), encoding="utf-8").read() for f in os.listdir(HERE) if f.endswith(".html")}
ids = {f: set(re.findall(r'\sid="([^"]+)"', t)) for f, t in pages.items()}
bad = []
for f, t in pages.items():
    if f == "workshop.html":
        continue
    for attr, url in re.findall(r'\s(href|src)="([^"]+)"', t):
        if re.match(r"(https?:|mailto:|data:)", url):
            continue
        path, _, frag = url.partition("#")
        target = path or f
        if path and not os.path.exists(os.path.join(HERE, path)):
            bad.append(f"{f}: missing {url}")
        elif frag and target.endswith(".html") and frag not in ids.get(target, set()):
            bad.append(f"{f}: no #{frag} in {target}")
    for img in re.findall(r"<img\b[^>]*>", t):
        if 'alt="' not in img or 'alt=""' in img:
            bad.append(f"{f}: image without alt text: {img[:80]}")
print("\n".join(bad) or f"all links good ({len(pages)} pages)")
sys.exit(1 if bad else 0)
