#!/usr/bin/env python3
"""Build the website: site/content/*.md -> site/*.html, with one template (sidebar, breadcrumbs,
previous/next, search index, light and dark themes). Plain files: open site/index.html from disk, or
publish site/ with GitHub Pages (.github/workflows/pages.yml).

    python site/build.py            (needs the `markdown` package: pip install markdown)

Each page starts with a small front matter:
    ---
    title: Save backup
    section: Features
    order: 10
    status: proven            (optional: proven | simulator | progress | planned)
    summary: One line for the catalogue and the search.
    ---
"""
import html, json, os, re, sys
import markdown

BASE = "https://fredreckless.github.io/ActionReplayMaxDuo-Pokemon-Toolkit/"
DEFAULT_DESC = ("A toolkit and research wiki for the Action Replay MAX DUO: Gen 3 Pokémon trades, battles, Mystery Gift, "
                "Mystery Event and Record Mixing from a PC, plus the DUO's registers, USB protocol and lab notebook.")
GH = "https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/"
HERE = os.path.dirname(os.path.abspath(__file__))
CONTENT = os.path.join(HERE, "content")
SECTIONS = ["Home", "Getting started", "Features", "Tutorials", "Workshop", "How it works", "Reference",
            "Gallery", "Evidence", "Library", "Lab notebook", "Help"]
STATUS = {"proven": ("Proven on hardware", "s-proven"), "simulator": ("Simulator", "s-sim"),
          "progress": ("In progress", "s-progress"), "planned": ("Planned", "s-planned")}


def read_page(path):
    raw = open(path, encoding="utf-8").read()
    meta, body = {}, raw
    m = re.match(r"---\n(.*?)\n---\n(.*)", raw, re.S)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
        body = m.group(2)
    meta.setdefault("title", os.path.splitext(os.path.basename(path))[0])
    meta.setdefault("section", "Home")
    meta["order"] = int(meta.get("order", 50))
    meta["slug"] = os.path.splitext(os.path.basename(path))[0]
    return meta, body


def badge(status):
    if status not in STATUS:
        return ""
    label, cls = STATUS[status]
    return f'<span class="badge {cls}">{label}</span>'


def expand(body, pages):
    """Site shortcodes: {{badge:proven}}, {{catalogue}}, {{matrix}}, {{photo-wanted:what}}."""
    body = re.sub(r"\{\{badge:(\w+)\}\}", lambda m: badge(m.group(1)), body)
    body = re.sub(r"\{\{gh:([^|}]+)\|([^}]+)\}\}", lambda m: f'<a href="{GH}{m.group(1)}">{html.escape(m.group(2))}</a>', body)
    body = re.sub(r"\{\{photo-wanted:([^}]*)\}\}",
                  lambda m: f'<div class="wanted"><strong>Photo wanted:</strong> {html.escape(m.group(1))}</div>', body)
    body = re.sub(r"\{\{video:([\w-]+)\|([^}]*)\}\}", lambda m: (
        f'<figure class="vid"><video controls preload="none" playsinline poster="media/virtual/{m.group(1)}.jpg">'
        f'<source src="media/virtual/{m.group(1)}.mp4" type="video/mp4"></video>'
        f'<figcaption>{html.escape(m.group(2))} <span class="muted">(Virtual DUO recording, emulated; game audio removed)</span></figcaption></figure>'), body)
    if "{{catalogue}}" in body:
        cards = []
        for p in sorted((p for p in pages if p["section"] == "Features"), key=lambda p: (p["order"], p["title"])):
            cards.append(f'<a class="card" href="{p["slug"]}.html"><span class="card-title">{html.escape(p["title"])}</span>'
                         f'{badge(p.get("status", ""))}<span class="card-sum">{html.escape(p.get("summary", ""))}</span></a>')
        body = body.replace("{{catalogue}}", '<div class="cards">' + "".join(cards) + "</div>")
    if "{{stats}}" in body:
        feats = [p for p in pages if p["section"] == "Features" and p.get("status")]
        n = {k: sum(1 for p in feats if p["status"] == k) for k in STATUS}
        tiles = "".join(f'<div class="stat {STATUS[k][1]}"><b>{n[k]}</b><span>{STATUS[k][0]}</span></div>' for k in STATUS if n[k])
        body = body.replace("{{stats}}", f'<div class="stats">{tiles}</div>')
    if "{{matrix}}" in body:
        body = body.replace("{{matrix}}", matrix())
    return body


def matrix():
    path = os.path.join(HERE, "data", "features.json")
    if not os.path.exists(path):
        return "<p>(compatibility data not written yet)</p>"
    data = json.load(open(path, encoding="utf-8"))
    games = data["games"]
    rows = []
    for f in data["features"]:
        cells = "".join(f'<td class="m-{f["games"].get(g, "na")}" title="{html.escape(g)}: '
                        f'{html.escape(data["legend"].get(f["games"].get(g, "na"), ""))}">'
                        f'<span class="dot d-{f["games"].get(g, "na")}" aria-label="{html.escape(data["legend"].get(f["games"].get(g, "na"), ""))}"></span></td>' for g in games)
        link = f'<a href="{f["page"]}.html">{html.escape(f["name"])}</a>' if f.get("page") else html.escape(f["name"])
        rows.append(f"<tr><th scope=\"row\">{link}</th>{cells}</tr>")
    head = "".join(f'<th scope="col"><span>{html.escape(g)}</span></th>' for g in games)
    legend = " ".join(f'<span class="lg"><span class="dot d-{k}"></span> {html.escape(v)}</span>' for k, v in data["legend"].items())
    return (f'<div class="matrix-wrap"><table class="matrix"><thead><tr><th></th>{head}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div><p class="legend">{legend}</p>')


def nav(pages, current):
    out = []
    for sec in SECTIONS:
        items = sorted((p for p in pages if p["section"] == sec and not p.get("hidden")), key=lambda p: (p["order"], p["title"]))
        if not items:
            continue
        cur = ' aria-current="page"'
        lis = "".join(f'<li><a href="{p["slug"]}.html"{cur if p["slug"] == current else ""}>'
                      f'{html.escape(p.get("nav", p["title"]))}</a></li>' for p in items)
        out.append(f'<details{" open" if any(p["slug"] == current for p in items) or sec == "Home" else ""}>'
                   f"<summary>{sec}</summary><ul>{lis}</ul></details>")
    return "".join(out)


def build():
    import gen_library
    gen_library.main()
    srcs = sorted(f for f in os.listdir(CONTENT) if f.endswith(".md"))
    pages, bodies = [], {}
    for f in srcs:
        meta, body = read_page(os.path.join(CONTENT, f))
        pages.append(meta)
        bodies[meta["slug"]] = body
    order = sorted((p for p in pages if not p.get("hidden")), key=lambda p: (SECTIONS.index(p["section"]) if p["section"] in SECTIONS else 99, p["order"], p["title"]))
    template = open(os.path.join(HERE, "assets", "template.html"), encoding="utf-8").read()
    index = []
    order += [p for p in pages if p.get("hidden")]
    for i, p in enumerate(order):
        md = markdown.Markdown(extensions=["tables", "fenced_code", "toc", "attr_list", "md_in_html"])
        body_html = md.convert(expand(bodies[p["slug"]], pages))
        prev_p, next_p = (order[i - 1] if i else None), (order[i + 1] if i + 1 < len(order) else None)
        if p.get("hidden"):
            prev_p = next_p = None
        if next_p is not None and next_p.get("hidden"):
            next_p = None
        pn = ""
        if prev_p:
            pn += f'<a class="prev" href="{prev_p["slug"]}.html">&larr; {html.escape(prev_p["title"])}</a>'
        if next_p:
            pn += f'<a class="next" href="{next_p["slug"]}.html">{html.escape(next_p["title"])} &rarr;</a>'
        crumbs = f'<a href="index.html">Home</a> / {html.escape(p["section"])}' if p["slug"] != "index" else "Home"
        out = (template.replace("{{title}}", html.escape(p["title"]))
               .replace("{{description}}", html.escape(p.get("summary", "") or DEFAULT_DESC))
               .replace("{{url}}", BASE + ("" if p["slug"] == "index" else p["slug"] + ".html"))
               .replace("{{base}}", BASE)
               .replace("{{nav}}", nav(pages, p["slug"]))
               .replace("{{crumbs}}", crumbs)
               .replace("{{status}}", badge(p.get("status", "")))
               .replace("{{toc}}", md.toc if md.toc.count("<li>") > 2 else "")
               .replace("{{body}}", body_html)
               .replace("{{prevnext}}", pn))
        open(os.path.join(HERE, p["slug"] + ".html"), "w", encoding="utf-8").write(out)
        text = re.sub(r"<[^>]+>", " ", body_html)
        index.append(dict(t=p["title"], u=p["slug"] + ".html", s=p["section"], d=p.get("summary", ""),
                          x=re.sub(r"\s+", " ", html.unescape(text))[:4000]))
    with open(os.path.join(HERE, "assets", "search.js"), "w", encoding="utf-8") as f:
        f.write("window.SITE_INDEX = " + json.dumps(index, ensure_ascii=False) + ";\n")
    workshop()
    seo([p for p in order if not p.get("hidden")])
    print(f"built {len(order)} pages")


def seo(pages):
    """sitemap.xml: every visible page, dated by its source file."""
    import datetime
    rows = []
    for p in pages:
        src = os.path.join(CONTENT, p["slug"] + ".md")
        day = datetime.date.fromtimestamp(os.path.getmtime(src)).isoformat()
        loc = BASE + ("" if p["slug"] == "index" else p["slug"] + ".html")
        rows.append(f"  <url><loc>{loc}</loc><lastmod>{day}</lastmod></url>")
    if os.path.exists(os.path.join(HERE, "workshop.html")):
        rows.append(f"  <url><loc>{BASE}workshop.html</loc></url>")
    with open(os.path.join(HERE, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                + "\n".join(rows) + "\n</urlset>\n")
    # No robots.txt: Google only reads one at the domain's root, which a project site doesn't own.
    # Submit the sitemap in Google Search Console instead.


def workshop():
    """The Record Workshop, live in the site: the repository's own secret_base_workshop.html, copied (with a
    small link back to the wiki) to site/workshop.html. The copy is made at build time and git-ignored, so
    there is only one workshop to keep up to date."""
    src = os.path.join(os.path.dirname(HERE), "secret_base_workshop.html")
    if not os.path.exists(src):
        return
    page = open(src, encoding="utf-8").read()
    link = ('<a href="index.html" style="position:fixed;right:10px;bottom:10px;z-index:9999;padding:6px 12px;'
            'border-radius:999px;background:#1f2328;color:#fff;font:13px system-ui,sans-serif;text-decoration:none;'
            'opacity:.85">&larr; Toolkit wiki</a>')
    page = re.sub(r"(<body[^>]*>)", lambda m: m.group(1) + link, page, count=1)
    open(os.path.join(HERE, "workshop.html"), "w", encoding="utf-8").write(page)


if __name__ == "__main__":
    build()
