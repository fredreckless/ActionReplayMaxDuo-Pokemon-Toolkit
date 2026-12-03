#!/usr/bin/env python3
"""pages.py - write the codes pages and the plain code files from the code book and the proofs.

    python3 tools/codes/pages.py

  site/content/ruby-codes.md, site/content/emerald-codes.md   (the pages: a card per code, copy buttons)
  codes/ruby_sapphire/<code>.txt, codes/emerald/<code>.txt    (each cheat alone: just its code lines)
Proof screenshots: site/media/codes/<game>/<code>.png (proof.py); results: tools/codes/proofs_<game>.json.
"""
import html, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [ROOT, HERE]
import codebook as B
import duo_codes as C

SITE = "https://fredreckless.github.io/ActionReplayMaxDuo-Pokemon-Toolkit"
REPO = "https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit"
PAGES = {
    "ruby": dict(file="ruby-codes", folder="ruby_sapphire", name="Ruby and Sapphire", short="Ruby/Sapphire",
                 versions="every English Ruby and Sapphire (v1.0, v1.1 and v1.2)", other="emerald", order=30,
                 roamer="Latios (Latias in Sapphire)"),
    "emerald": dict(file="emerald-codes", folder="emerald", name="Emerald", short="Emerald",
                    versions="English Emerald (there's only one version)", other="ruby", order=31,
                    roamer="Latias or Latios (whichever is roaming)"),
}
# Codes that have also run on a real MAX DUO and cartridge (lab sessions), by page and code id
ON_HARDWARE = {
    ("ruby", "iv_checker"): "3 December 2026, Ruby USA rev 1 (lab session 42): the aide's IVs matched the live view's",
    ("ruby", "littleroot_healer"): "3 December 2026, Ruby USA rev 1 (lab session 42): he healed the party",
    ("ruby", "roaming_legendary"): "3 December 2026, Ruby USA rev 1 (lab session 42): Mew on the 5th battle on Route 101 (the code on its own)",
    ("ruby", "rematch_anytime"): "3 December 2026, Ruby USA rev 1 (lab session 42): a beaten youngster battled again with his Lv 28-30 rematch team",
}

CAPTIONS = {   # what the proof screenshot shows
    "iv_checker": "Birch's aide reading a test Mudkip's IVs ({detail_ivs}).",
    "new_day": "Today's ticket was already drawn, yet the clerk offers another draw: a new day has begun. Without the code she says \"Please come back tomorrow.\"",
    "instant_egg": "The Day-Care Man hands over the egg. Its personality says male, first ability{nat}, as the code asks.",
    "daycare_lv100": "The Day-Care lady: a Lv 5 Zigzagoon \"has grown by 95\" levels.",
    "roamer_route101": "A wild {roamer} on Route 101.",
    "mass_outbreak": "The first wild Pokémon on Route 101 with the Eevee code: an Eevee, with the moves the code gave it.",
    "caves_lit": "Granite Cave B1F, which is pitch black without Flash (95% of the screen; 0% with the code).",
    "day_and_night": "Littleroot Town at 22:00 by the game's clock. Without the code it looks the same as at noon.",
    "ev_hp_checker": "The youngster reading a test Ralts trained in HP and Speed. Next box: its Hidden Power, Grass, power 70, as the formula says.",
    "lottery_jackpot": "With the code made from TESTER's Trainer ID, the lottery clerk: all five digits matched, the jackpot.",
    "roaming_legendary": "The Mew code: a wild Mew, Lv 30 at full HP, on Route 101 in a brand-new game.",
    "feebas_fixed": "Tile 1, fished with the Old Rod from the bank. Without the code: nine bites there, all Magikarp and Tentacool.",
    "rematch_anytime": "Youngster Calvin on Route 102, already beaten, battles again with his second team. Without the code he just says you should have told him you were strong.",
    "littleroot_healer": "The boy has just healed a team whose lead was down to 1 HP: it's back to full.",
    "bike_run_indoors": "On the Mach Bike inside Professor Birch's lab. Without the code the game won't let you get on.",
}


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def code_files(game):
    """[(code id, variant label, file name, encrypted lines)] (personal codes have no file)"""
    out = []
    for c in B.CODES:
        if c.get("generator"):
            continue
        vs = c["games"][game]
        for label, raw in vs:
            name = c["id"] + (f"_{slug(label)}" if len(vs) > 1 else "")
            out.append((c["id"], label, name, B.encrypted(raw)))
    return out


def box(label, lines, path):
    n = len(lines)
    lab = f'<p class="label">{html.escape(label)}</p>' if label else '<p class="label">Code</p>'
    return (f'<div class="codebox">{lab}<button class="copy" type="button">Copy</button>'
            f'<pre class="codes">{chr(10).join(lines)}</pre>'
            f'<div class="count">{n} line{"s" if n > 1 else ""} · <a href="{REPO}/blob/main/codes/{path}">plain file</a></div></div>')


def generator(game, c):
    """A personal code: the raw line with the Trainer ID in its low half, encrypted in the page."""
    (a, v), = c["games"][game][0][1]
    base = v & 0xFFFF0000
    return (f'<div class="codebox gen" data-addr="{a:08X}" data-base="{base:08X}">'
            f'<label for="tid_{game}_{c["id"]}">Your Trainer ID</label><input id="tid_{game}_{c["id"]}" inputmode="numeric" maxlength="5" placeholder="e.g. 12345">'
            f'<p class="genmsg"></p><p class="label">Your code</p><button class="copy" type="button" style="top:auto;margin-top:-30px">Copy</button>'
            f'<pre class="codes">(type your Trainer ID above)</pre><div class="count">1 line, made in your browser</div></div>')


def card(game, c, proofs, featured=False):
    P = PAGES[game]
    files = {(cid, lab): name for cid, lab, name, _ in code_files(game)}
    if c.get("generator"):
        boxes = generator(game, c)
    else:
        boxes = "".join(box(lab, B.encrypted(raw), f"{P['folder']}/{files[(c['id'], lab)]}.txt") for lab, raw in c["games"][game])
    notes = "".join(f"<li>{html.escape(n)}</li>" for n in c.get("notes", []))
    res = proofs.get(c["id"], {})
    tested = '<span class="tested">tested</span>' if res.get("ok") else ""
    hw = ON_HARDWARE.get((game, c["id"]))
    if hw:
        tested += f'<span class="tested" title="{html.escape(hw)}">on real hardware</span>'
    img = f"media/codes/{game}/{c['id']}.png"
    cap = CAPTIONS.get(c["id"], "With the code on, in Littleroot Town.")
    m = re.search(r"IVs \[([^\]]+)\]", res.get("detail", ""))
    cap = cap.format(detail_ivs="IVs " + m.group(1).replace(", ", "/") if m else "", roamer=P["roamer"].split(" (")[0],
                     nat=", Adamant" if game == "emerald" else "")
    fig = (f'<figure><img src="{img}" alt="{html.escape(c["title"])}: the proof screenshot" width="480" height="320" loading="lazy">'
           f'<figcaption>{html.escape(cap)}</figcaption></figure>') if os.path.exists(os.path.join(ROOT, "site", img)) else "<div></div>"
    return (f'<div class="codecard{" featured" if featured else ""}" id="{c["id"]}"><div>'
            f'<h3>{html.escape(c["title"])}{tested}</h3><p class="sum">{html.escape(c["summary"])}</p>{boxes}'
            f'<ul>{notes}</ul><p class="how"><b>How it works:</b> {html.escape(c["how"])}</p>{c.get("extra", "").format(game=game)}</div>{fig}</div>\n')


def page(game):
    P, O = PAGES[game], PAGES[PAGES[game]["other"]]
    proofs = json.load(open(f"{HERE}/proofs_{game}.json")) if os.path.exists(f"{HERE}/proofs_{game}.json") else {}
    master = B.encrypted([B.MASTER[game]])
    feat = [c for c in B.CODES if c.get("featured")]
    rest = [c for c in B.CODES if not c.get("featured")]
    n = len(B.CODES)
    # the list of codes at the top: every card, by group, as links
    items, seen = ["[Master code](#master)"], set()
    for c in feat + rest:
        g = c.get("group")
        if g and g in seen:
            continue
        if g:
            seen.add(g)
            members = [x for x in rest if x.get("group") == g]
            items.append(f"[{g}](#{members[0]['id']}) ("
                         + ", ".join(f"[{x['title'].split(': ')[-1]}](#{x['id']})" for x in members) + ")")
        else:
            items.append(f"[{c['title']}](#{c['id']})")
    jump = ('<nav class="codelist" aria-label="All the codes"><p class="label">All the codes</p><ul>'
            + "".join("<li>" + re.sub(r"\[([^\]]+)\]\(#([^)]+)\)", r'<a href="#\2">\1</a>', i) + "</li>" for i in items)
            + "</ul></nav>")
    md = [f"""---
title: Action Replay codes for {P['name']}
section: Features
order: {P['order']}
nav: {P['short']} codes
summary: New Action Replay codes for Pokémon {P['name']}, each with a copy button and a screenshot of it working, including characters who tell you your Pokémon's hidden IVs, EVs and Hidden Power.
---
New Action Replay codes for **Pokémon {P['name']}**: ordinary AR MAX / AR V3 codes, made from what the decompilation of the game shows. They work on {P['versions']}. Every code has a copy button and a screenshot of it working in the game. **Playing {O['name']}?** [The {O['name']} codes are here]({O['file']}.html).

<div class="codes-intro">
<div class="step"><b>1. Add the master code</b>Make it its own cheat and keep it on. It's in the first box below.</div>
<div class="step"><b>2. Add the codes you want</b>Each code is one cheat. Press <i>Copy</i> and paste, or type the lines in.</div>
<div class="step"><b>3. Play</b>Each card says where to go to see it work.</div>
</div>

<p class="codes-duo"><b>Got a MAX DUO?</b> Put every code on it in one go: run <code>python tools/codes/codelist.py upload {game}</code> from the repository, with the DUO in USB server mode. They go into the Action Replay's own code list, named and switched off, so you tick the ones you want on the GBA: <i>ACTION REPLAY &gt; SELECT CODES &gt; CURRENT GAME</i>, then START. (Proven end to end on the Virtual DUO; Datel allows 200 lines switched on at once.)</p>

{jump}

<div class="codecard" id="master"><div><h3>Master code (must be on)</h3><p class="sum">Every other code on this page needs it. It hooks the game where it reads the buttons.</p>{box("", master, P['folder'] + "/master_code.txt")}</div><div></div></div>

## The checker characters

Characters who tell you what the game keeps hidden. Each is a long code: add it as one cheat, on its own, next to the master code.
""".replace("{jump}", jump)]
    md += [card(game, c, proofs, featured=True) for c in feat]
    if game == "ruby":
        md.append('<figure><video controls preload="none" poster="media/codes/iv_checker_poster.jpg" width="640"><source src="media/codes/iv_checker.mp4" type="video/mp4"></video><figcaption>The IV Checker in 30 seconds.</figcaption></figure>\n')
    md.append("\n## More codes\n")
    group = None
    for c in rest:
        if c.get("group") != group and c.get("group"):
            md.append(f"\n### {c['group']}\n")
        group = c.get("group")
        md.append(card(game, c, proofs))
    md.append(f"""
## How these were tested

Each code was run the way you'd run it, on the [Virtual DUO](virtual-duo.html): the real game in an emulated MAX DUO, started with the encrypted code through **Datel's own code engine**. The test save (trainer TESTER) is continued right where the code matters, and the test does what a player would: walk up, talk, choose, battle. It checks the game's memory, then keeps the screenshot you see. A code gets the *tested* badge only when that check passes. Where something could happen without the code, like a real new day, there's also a control run without it.

A code marked *on real hardware* has also run on a real MAX DUO with a real cartridge; hover over the badge for when and how. The rest are tested on the Virtual DUO only so far.

The tools are in the repository: `tools/codes/codebook.py` (every code), `proof.py` (the tests) and `pages.py` (this page). The plain code files are in [codes/{P['folder']}]({REPO}/tree/main/codes/{P['folder']}). With a MAX DUO, `python duo_codes.py launch FILE --write-block` starts the game with any of them from the PC.
""")
    return "".join(md)


def main():
    for game, P in PAGES.items():
        folder = os.path.join(ROOT, "codes", P["folder"])
        os.makedirs(folder, exist_ok=True)
        open(os.path.join(folder, "master_code.txt"), "w").write("\n".join(B.encrypted([B.MASTER[game]])) + "\n")
        for cid, label, name, lines in code_files(game):
            open(os.path.join(folder, name + ".txt"), "w").write("\n".join(lines) + "\n")
        open(os.path.join(ROOT, "site", "content", P["file"] + ".md"), "w").write(page(game))
        print(game, len(code_files(game)), "code files; page", P["file"])


if __name__ == "__main__":
    main()
