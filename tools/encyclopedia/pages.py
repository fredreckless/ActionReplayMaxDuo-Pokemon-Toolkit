#!/usr/bin/env python3
"""pages.py - the code encyclopedia's pages: site/content/codes.md and codes-<game>.md, from
site/data/encyclopedia/<game>.json (build_codes.py), its .results.json (validate.py), and the hand-made
codes of tools/codes/codebook.py with their screenshot proofs."""
import os, sys, json, html, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools", "codes"), HERE]
import duo_codes as C
from games import GAMES, REVISIONS, TESTED_REV, VNAME
DATA = os.path.join(ROOT, "site", "data", "encyclopedia")
CONTENT = os.path.join(ROOT, "site", "content")

def handmade(game):
    """The code book's own codes for this game (Ruby's serve Sapphire: the same addresses)."""
    import codebook as B, pages as P
    book = "ruby" if game in ("ruby", "sapphire") else game if game == "emerald" else None
    if not book:
        return []
    proofs = json.load(open(os.path.join(ROOT, "tools", "codes", f"proofs_{book}.json")))
    out = []
    for c in B.CODES:
        if book not in c.get("games", {}) or c.get("generator"):
            continue
        res = proofs.get(c["id"], {})
        hw = P.ON_HARDWARE.get((book, c["id"]))
        for label, raw in c["games"][book]:
            status = "hardware" if hw else "screenshot" if res.get("ok") else "untested"
            how = hw or (res.get("detail", "") if res.get("ok") else "")
            if game == "sapphire" and status != "untested":
                how = f"Tested on Ruby, which shares Sapphire's addresses: {how}"
            out.append(dict(id=f"{c['id']}{'_' + label.lower().replace(' ', '_') if label else ''}",
                            title=c["title"] + (f": {label}" if label else ""), category="Special (hand-made)",
                            summary=c["summary"], notes=c.get("notes", []),
                            encrypted=["%08X %08X" % C.encrypt_pair(a, v) for a, v in raw],
                            status=status, how=how, group=c["id"] if label else None, opt=label or None, revs=[VNAME(1 if book == "ruby" else 0)] if status != "untested" else [],
                            page=f"{'ruby' if book == 'ruby' else 'emerald'}-codes.html#{c['id']}"))
    return out

def rev_results(game):
    """Each revision's test results: our own copy's, and the pret rebuilds' (<game>.rev<n>.results.json)."""
    out = {}
    for r in REVISIONS[game]:
        name = f"{game}.results.json" if r == TESTED_REV[game] else f"{game}.rev{r}.results.json"
        p = os.path.join(DATA, name)
        out[r] = json.load(open(p)) if os.path.exists(p) else {}
    return out

def entries(game):
    d = json.load(open(os.path.join(DATA, f"{game}.json")))
    byrev = rev_results(game)
    res = byrev[TESTED_REV[game]]
    memory_ok = {r: any(v.get("ok") and v.get("how", "").startswith("memory") for v in rr.values()) for r, rr in byrev.items()}
    wild_ok = {r: [v for k, v in rr.items() if k.startswith("wild_") and v.get("ok")] for r, rr in byrev.items()}
    out = []
    for c in d["codes"]:
        cid = c["id"]
        hook = C.master_hook(c["raw"][0][0]) if C.is_master(c["raw"][0][0]) else None
        r = res.get(cid, {})
        if cid == "master" or cid.startswith("master_rev"):
            revs = [v for v in REVISIONS[game] if REVISIONS[game][v]["hook"] == hook and memory_ok[v]]
            status, how = "master", ""
        elif cid == "wild_master" or cid.startswith("wild_master_rev"):
            revs = [v for v in REVISIONS[game] if REVISIONS[game][v]["wild"] == hook and wild_ok[v]]
            n = max((len(wild_ok[v]) for v in revs), default=0)
            status = "tested" if revs else "untested"
            how = f"every wild modifier test ran with it ({n} species and levels met)" if revs else ""
        else:
            revs = [v for v, rr in byrev.items() if rr.get(cid, {}).get("ok")]
            status = "tested" if r.get("ok") or revs else "untested"
            how = f"{r.get('how', '')}, {r.get('when', '')}" if r else ""
        out.append(dict(id=cid, title=c["title"], category=c["category"], summary=c["summary"],
                        notes=c["notes"], encrypted=c["encrypted"], status=status, how=how,
                        revs=[VNAME(v) for v in revs]))
    masters = [e for e in out if e["status"] == "master"]
    rest = [e for e in out if e["status"] != "master"]
    return masters + handmade(game) + community(game) + rest

def community(game):
    """Codes the community published, as published, with credit: only those that passed our test, with the
    versions they passed on."""
    hp = os.path.join(DATA, "harvested.json")
    byid = {}
    for k, h in (json.load(open(hp)) if os.path.exists(hp) else {}).items():
        if h["game"] == game:
            byid.setdefault(h["id"], []).append(h)
    out = []
    for cid, hs in byid.items():
        good = sorted((h for h in hs if h["ok"]), key=lambda h: h["rev"])
        if not good:
            continue
        h = good[0]
        bad = " and ".join(VNAME(x["rev"]) for x in sorted(hs, key=lambda x: x["rev"]) if not x["ok"])
        good_v = " and ".join(VNAME(x["rev"]) for x in good)
        master = any(C.is_master(C.decrypt_pair(*[int(w, 16) for w in l.split()])[0]) for l in h["lines"])
        notes = ([f"Not for {bad}: tested there too, and it didn't work. {bad} needs its own master code (at the top of the page)."
                  if master else f"Not for {bad}: tested there too, and it didn't work. It's written for {good_v}'s program."]
                 if bad else [])
        out.append(dict(id=f"community_{cid}", title=h["title"], category="Community codes (credited)",
                        summary=f"As published on {h['source']}, line for line.", notes=notes,
                        encrypted=h["lines"], status="tested", how=f"{h['how']}, {h['when']}",
                        revs=[VNAME(x["rev"]) for x in good], source=h["source"], url=h["url"]))
    return out

import re as _re
GROUPS = [   # (id pattern, group id, card title, what the drop-down chooses, option label from the code's title)
    (r"master(_rev\d)?$", "master", "Master code (must be on)", "Version", None),
    (r"wild_master(_rev\d)?$", "wild_master", "Wild Pokémon modifier: its own master code", "Version", None),
    (r"wtw(_rev\d)?$", "wtw", "Walk through walls", "Version", None),
    (r"pc_item_\d+$", "pc_item", "Any item ×999 in your PC", "Item", lambda t: t.replace(" ×999 in your PC", "")),
    (r"wild_\d+$", "wild_species", "Wild Pokémon: choose the species", "Species", lambda t: t.replace("Wild Pokémon: ", "")),
    (r"wild_level_\d+$", "wild_level", "Wild Pokémon: choose the level", "Level", lambda t: t.replace("Wild Pokémon at level ", "Level ")),
    (r"wild_iv_\d+$", "wild_iv", "Wild Pokémon: choose the IVs", "IVs", lambda t: t.replace("Wild Pokémon with every IV ", "All ")),
    (r"party_stats_\d$", "party_stats", "Party Pokémon: HP and stats 999", "Pokémon", lambda t: t.split(":")[0].replace("Party Pokémon", "Slot")),
    (r"badge(_\d|s_all)$", "badges", "Badges", "Badge", lambda t: t),
]
ALPHA = {"pc_item", "wild_species"}         # (long lists read best in alphabetical order)

def group(es):
    """One card per kind of code, with a drop-down for its variants (an item, a species, a level, a version)."""
    cards, where = [], {}
    from collections import Counter
    pref = Counter(e["title"].split(": ")[0] for e in es if e["category"].startswith("Special") and ": " in e["title"])
    for e in es:
        if not e.get("group") and e["category"].startswith("Special") and pref.get(e["title"].split(": ")[0], 0) > 1:
            e = dict(e, group=e["title"].split(": ")[0], opt=e["title"].split(": ", 1)[1].capitalize())
        key = label = None; title = e["title"]; choose = None
        for pat, gid, gtitle, gchoose, lab in GROUPS:
            if _re.match(pat, e["id"]) and not e["id"].startswith("community_"):
                key, title, choose = gid, gtitle, gchoose
                label = lab(e["title"]) if lab else ("For " + " and ".join(e.get("revs") or []) if e.get("revs") else e["title"])
                break
        if key is None and e.get("group"):
            key, label, title, choose = "hand_" + _re.sub(r"\W+", "_", e["group"]).lower(), e["opt"], e["title"].split(": ")[0], "Choose"
        if key is None:
            cards.append(dict(id=e["id"], title=title, category=e["category"], choose=None, opts=[dict(e, label=e["title"])]))
            continue
        if key not in where:
            where[key] = len(cards)
            cards.append(dict(id=key, title=title, category=e["category"], choose=choose, opts=[]))
        cards[where[key]]["opts"].append(dict(e, label=label))
    for c in cards:
        if c["id"] in ALPHA:
            c["opts"].sort(key=lambda o: o["label"].lower())
        if len(c["opts"]) == 1 and c["choose"] in ("Version",):
            c["choose"] = None
        c["master"] = all(o["status"] == "master" for o in c["opts"])
    return cards

PAGE_JS = r"""
<div class="encyc-tools">
<input id="encyc-q" type="search" placeholder="Search: an item, a Pokémon, a word…" aria-label="Search the codes">
<select id="encyc-cat" aria-label="Category"><option value="">Every category</option></select>
<select id="encyc-ver" aria-label="Your version"><option value="">Any version</option></select>
<span id="encyc-count"></span>
</div>
<div id="encyc-list"></div>
<script>
(function(){
var D = window.ENCYC, list = document.getElementById("encyc-list"), q = document.getElementById("encyc-q"),
    cat = document.getElementById("encyc-cat"), count = document.getElementById("encyc-count"),
    ver = document.getElementById("encyc-ver");
D.revs.forEach(function(v){ var o = document.createElement("option"); o.value = v; o.textContent = "My game is " + v; ver.appendChild(o); });
if (D.revs.length < 2) ver.style.display = "none";
var LABEL = {master: "", tested: "tested", screenshot: "tested · screenshot", hardware: "real hardware", untested: "not yet tested"};
function esc(s){ return String(s).replace(/[&<>"]/g, function(ch){ return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[ch]; }); }
var cats = [];
function opt(c){ return c.opts[c.sel || 0]; }
function body(c){
  var o = opt(c);
  var badge = o.status === "master" ? "" : '<span class="tested ' + (o.status === "untested" ? "untested" : "") + '"' +
      (o.how ? ' title="' + esc(o.how) + '"' : "") + ">" + LABEL[o.status] + "</span>";
  var notes = (o.notes || []).map(function(n){ return "<li>" + esc(n) + "</li>"; }).join("");
  var more = o.page ? ' <a href="' + o.page + '">More, with a screenshot</a>' : "";
  if (o.url) more += ' <a href="' + esc(o.url) + '" rel="noopener">Source: ' + esc(o.source) + "</a>";
  var vers = (o.revs && o.revs.length && D.revs.length > 1) ? '<p class="vers">Tested on ' + (o.revs.length === D.revs.length ? "every version: " : "") + o.revs.join(", ") + "</p>" : "";
  var pick = "";
  if (c.view.length > 1 || (c.choose && c.opts.length > 1)) {
    pick = '<label class="pick">' + esc(c.choose || "Choose") + ' <select data-card="' + esc(c.id) + '">' +
      c.view.map(function(i){ return '<option value="' + i + '"' + (i === (c.sel || 0) ? " selected" : "") + ">" + esc(c.opts[i].label) + "</option>"; }).join("") +
      "</select></label>" + (c.view.length < c.opts.length ? ' <span class="hint">' + c.view.length + " of " + c.opts.length + "</span>" : "");
  }
  return "<div><h3>" + esc(c.title) + badge + "</h3>" + pick +
    (o.summary ? '<p class="sum">' + esc(o.summary) + more + "</p>" : "") +
    '<div class="codebox"><p class="label">Code</p><button class="copy" type="button">Copy</button><pre class="codes">' +
    esc(o.encrypted.join("\n")) + '</pre><div class="count">' + o.encrypted.length + " line" + (o.encrypted.length > 1 ? "s" : "") +
    "</div></div>" + vers + (notes ? "<ul>" + notes + "</ul>" : "") + "</div>";
}
function card(c){ return '<div class="codecard" id="' + esc(c.id) + '">' + body(c) + "</div>"; }
var byId = {}; D.cards.forEach(function(c){ byId[c.id] = c; if (cats.indexOf(c.category) < 0) cats.push(c.category); });
cats.forEach(function(c){ var o = document.createElement("option"); o.value = o.textContent = c; cat.appendChild(o); });
function show(){
  var t = q.value.trim().toLowerCase(), k = cat.value, v = ver.value, n = 0, m = 0, shown = [];
  D.cards.forEach(function(c){
    if (k && c.category !== k && !c.master) return;
    var whole = !t || c.master || (c.title + " " + c.category).toLowerCase().indexOf(t) >= 0;
    c.view = [];
    c.opts.forEach(function(o, i){
      if (v && (o.revs || []).indexOf(v) < 0) return;
      if (!whole && (o.label + " " + o.title + " " + (o.summary || "")).toLowerCase().indexOf(t) < 0) return;
      c.view.push(i);
    });
    if (!c.view.length) return;
    if (c.view.indexOf(c.sel || 0) < 0) c.sel = c.view[0];
    if (!c.master) { n += 1; m += c.view.length; }
    if (shown.length < 150) shown.push(c);
  });
  list.innerHTML = shown.map(card).join("") + (n > 149 ? '<p class="hint">Showing the first 150 of ' + n + ': search or pick a category to narrow it.</p>' : "");
  count.textContent = n + " card" + (n === 1 ? "" : "s") + (m !== n ? " · " + m + " codes" : "");
}
list.addEventListener("change", function(e){
  var s = e.target.closest("select[data-card]"); if (!s) return;
  var c = byId[s.getAttribute("data-card")]; c.sel = +s.value;
  document.getElementById(c.id).innerHTML = body(c);
});
list.addEventListener("click", function(e){
  var b = e.target.closest("button.copy"); if (!b) return;
  var pre = b.parentNode.querySelector("pre.codes"), text = pre.textContent;
  function done(){ b.textContent = "Copied"; setTimeout(function(){ b.textContent = "Copy"; }, 1500); }
  if (navigator.clipboard) navigator.clipboard.writeText(text).then(done, function(){ b.textContent = "Select and copy"; });
  else { var r = document.createRange(); r.selectNodeContents(pre); var s = getSelection(); s.removeAllRanges(); s.addRange(r);
         try { document.execCommand("copy"); done(); } catch (x) { b.textContent = "Select and copy"; } }
});
q.addEventListener("input", show); cat.addEventListener("change", show); ver.addEventListener("change", show);
if (location.hash) { var id = location.hash.slice(1);
  D.cards.forEach(function(c){ c.opts.forEach(function(o, i){ if (o.id === id) { c.sel = i; q.value = c.opts.length > 1 ? o.label : c.title; } }); }); }
show();
})();
</script>
"""

def version_box(game):
    g = GAMES[game]; revs = list(REVISIONS[game])
    names = ", ".join(VNAME(r) for r in revs)
    check = ("**Which one have you got?** The label on the cartridge doesn't say. With the MAX DUO, put the cartridge "
             "in and run `python maxduo_saves.py --cart-report`: \"revision 0\" is v1.0, \"revision 1\" is v1.1"
             + (", \"revision 2\" is v1.2" if 2 in revs else "") + ". For a backup of your own cartridge, "
             "`python duo_codes.py hook yourgame.gba` says the same.")
    if len(revs) == 1:
        what = (f"English {g['title']} came out in one version ({VNAME(revs[0])}), so every code here is for your game.")
        check = ""
    elif len({r["hook"] for r in REVISIONS[game].values()}) == 1:
        what = (f"English {g['title']} came out in three versions ({names}). They keep everything our codes "
                f"touch in the same places, and they share one master code, so our codes are the same for all of them. "
                f"We tested on each: our own cartridge copy is {VNAME(g['rev'])}, and the others were rebuilt from "
                f"[pret](https://github.com/pret)'s source for the test. Each code says which versions it passed on "
                f"(a few community codes only work on one), and you can pick your version below.")
    else:
        what = (f"English {g['title']} came out in two versions ({names}). Our codes work on both, **but each "
                f"version has its own master code** (and its own master code for the wild Pokémon modifiers): v1.1's "
                f"program sits slightly later in the cartridge. Use the master code for your version, or nothing will "
                f"happen. Each code says which versions it passed on (a few community codes only work on one), and if you "
                f"pick your version below, the page shows only what was tested on it. Our own cartridge copy "
                f"is {VNAME(g['rev'])}; the other was rebuilt from [pret](https://github.com/pret)'s source for the test.")
    import re
    def h(t):              # (the page's markdown isn't read inside a block of HTML)
        t = html.escape(t, quote=False)
        t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
        t = re.sub(r"`(.+?)`", r"<code>\1</code>", t)
        return re.sub(r"\[(.+?)\]\((.+?)\)", r'<a href="\2">\1</a>', t)
    return f'<div class="versionbox"><p>{h(what)}</p>' + (f"<p>{h(check)}</p>" if check else "") + "</div>"

def game_page(game, order):
    g = GAMES[game]; es = entries(game)
    n = sum(e["status"] != "master" for e in es)
    tested = sum(e["status"] in ("tested", "screenshot", "hardware") for e in es)
    cats = {}
    for e in es:
        if e["status"] == "master": continue
        cats[e["category"]] = cats.get(e["category"], 0) + 1
    revs = [VNAME(r) for r in REVISIONS[game]]
    data = json.dumps(dict(game=game, cards=group(es), revs=revs), separators=(",", ":")).replace("</", "<\\/")
    body = f"""---
title: Code encyclopedia: {g['title']}
section: Features
order: {order}
nav: Codes: {g['title']}
summary: {n} Action Replay codes for Pokémon {g['title']} ({g['code']}, English), {tested} of them tested in the real game on the Virtual DUO.
---
**{n} Action Replay codes for Pokémon {g['title']}** (English, game code {g['code']}). Search them, copy them, and see how each was tested. ([All five games](codes.html).)

{version_box(game)}

<div class="codes-intro">
<div class="step"><b>1. The master code</b>Make it its own cheat and keep it on. It's at the top: if there's one for each version, take yours.</div>
<div class="step"><b>2. Find a code</b>Search, or pick a category. Many cards hold a family of codes: choose the item, Pokémon or level from its drop-down, then Copy.</div>
<div class="step"><b>3. Check the badge</b><i>tested</i>: run in the real game by Datel's own code engine, its effect checked. Hover for when.</div>
</div>

{" · ".join(f"{html.escape(k)} ({v})" for k, v in cats.items())}

<script>window.ENCYC = {data};</script>
{PAGE_JS}
"""
    open(os.path.join(CONTENT, f"codes-{game}.md"), "w").write(body)
    return n, tested, cats

def index_page(stats):
    rows = "\n".join(f"| [{GAMES[g]['title']}](codes-{g}.html) | {', '.join(VNAME(r) for r in REVISIONS[g])} | {n} | {t} |"
                     for g, (n, t, _) in stats.items())
    total, tested = sum(s[0] for s in stats.values()), sum(s[1] for s in stats.values())
    body = f"""---
title: Code encyclopedia
section: Features
order: 29
nav: Code encyclopedia
summary: {total} Action Replay codes for the five Gen 3 Pokémon games, {tested} of them tested in the real game by Datel's own code engine on the Virtual DUO.
---
**{total} Action Replay codes** for the five English Gen 3 Pokémon games, **{tested} of them tested** in the real game. Ordinary AR MAX / AR V3 codes: they work on any Action Replay for the GBA, not only the MAX DUO.

| Game | Versions tested | Codes | Tested |
|---|---|---|---|
{rows}

## Which version of the game?

Some games came out in more than one version: Ruby and Sapphire as v1.0, v1.1 and v1.2, FireRed and LeafGreen as v1.0 and v1.1 (Emerald only once, in English). The versions fix small bugs, and the fixes can move the game's program around in the cartridge. An Action Replay code that touches the program (every master code, and the codes that patch the game) is tied to where things are, so we checked each version.

To do it, we rebuilt every English version from [pret](https://github.com/pret)'s source: their builds of our own cartridges' versions match them byte for byte, which shows the rebuilds are faithful. Comparing them: **Ruby and Sapphire** keep everything in the same place in all three versions, so one set of codes, master code included, serves every version. **FireRed and LeafGreen** keep the game's memory in the same place in both versions, so every code works on both, but v1.1's program sits 0x14 bytes later, so **each version needs its own master code** (and its own wild-modifier master code). Each game page has both, and a version picker.

Then we tested: every generated code again on every other version, in the rebuilt game on the Virtual DUO, the same way as on our own copies. As a check of the test, v1.0's master code on FireRed v1.1 makes nothing happen, as it should. Each code says which versions it passed on. The rebuilt games are only used for testing and are never published.

## Wild Pokémon modifiers

Every species, in every game: choose what the wild Pokémon are. These follow a method the Action Replay community published in 2004-05 (on SuperCheats and similar sites, for Ruby, Emerald and FireRed): a master code of its own, hooked inside the routine where the game makes a Pokémon, and the species written to the place on the stack where that routine keeps it. Our Emerald, Ruby and FireRed codes come out identical to the community's. For FireRed and LeafGreen v1.1 the routine sits 0x14 bytes later, so their v1.1 master code is new. Each of the 1,930 codes was tested by walking in tall grass until a wild battle started and reading which Pokémon the game made. Because the hook is where the game makes *every* Pokémon, a trainer's or a gift Pokémon becomes that species too while the code is on.

The wild **level** modifiers (levels 1 to 100) work the same way, writing the level beside the species, as the community's 2005 Emerald level codes do. All 500 were tested in wild battles too, and they combine with a species code.

The wild **IV** modifiers (0 to 31, so 31 is perfect) set the game's own "fixed IVs" argument in the same routine, the one it uses for some gift Pokémon. Each was tested by reading the six IVs of the Pokémon met.

## Field, battle and Frontier codes

**Walk through walls** patches one instruction in the routine that asks "is this tile solid?", so the answer is always no. The instruction sits in a slightly different place in some versions (Ruby and Sapphire v1.0, FireRed and LeafGreen v1.1), so those get their own code; each was tested by standing the player under a wall, checking they can't step up without it, and that they walk through with it. **Battle codes** (infinite PP, opponents at 1 HP, your stats raised to the maximum) were tested in a wild battle by reading the battlers' data. **Fly to every town**, **Safari Zone**, **ash**, **Battle Points**, **party stats** and **every TM and HM** were tested in memory like the rest. Emerald has no "fly to every town" code: its town flags share a byte with the Champion flag, and a code that follows Emerald's moving save data can't set single bits, so it would make you Champion too.

## Community codes

Well-known codes from SuperCheats, PokemonCoders and similar sites, each tested on the Virtual DUO by what it should do: walking into a wall, walking through tall grass, meeting wild Pokémon, or reading the game's memory. A code is listed (as published, with a link to where it came from) only if it passed. Some well-known ones didn't pass on our copies of the games: Emerald's fixed-address "item in the PC" codes only hit the PC while the save data happens to sit at its starting place, which is why this encyclopedia uses pointer codes instead. Codes that patch the game's program are tied to one version: Ruby's Gen 1 and level ROM patches work on v1.0 only, FireRed's Walk Through Walls and No Wild Encounters on v1.0 only, and each says so.

## How the other codes are made

Most are generated from the games' own layout, as pret's decompilations show it: where each game keeps its PC items, its flags, its Pokédex and the rest. Ruby and Sapphire keep their save data at fixed addresses, so their codes are plain writes. Emerald, FireRed and LeafGreen move their save data around while you play, so their codes write through the game's own pointer to it (Datel's pointer codes), and work wherever it is. Money and coins in those three are encrypted with a key that changes for every save, which no code can know, so they aren't here.

## How they're tested

Each game is started with the master code through **Datel's own start-with-codes routine** on the [Virtual DUO](virtual-duo.html), the real game in an emulated MAX DUO running Datel's firmware. The test save is continued. Then each code in turn goes into the DUO's code list, the one Datel's engine reads every frame. The game runs on, and the code's effect is read from the game's memory. The place it should change is cleared first, so a pass means the code did it, and a control run with no code shows nothing changes by itself. The encrypted lines you copy are checked to decrypt to exactly the code that was run. The hand-made codes from the [Ruby/Sapphire](ruby-codes.html) and [Emerald](emerald-codes.html) pages were each played through in the game, with a screenshot, and a few on real hardware.

*Tested* means tested on the Virtual DUO. *Real hardware* means it has also run on a real MAX DUO with a real cartridge.

The tools are in the repository: `tools/encyclopedia/build_codes.py` (the codes), `validate.py` (the tests) and `pages.py` (these pages).
"""
    open(os.path.join(CONTENT, "codes.md"), "w").write(body)

def main():
    stats = {}
    for k, game in enumerate(GAMES):
        stats[game] = game_page(game, 30 + k)
        print(game, stats[game][:2])
    index_page(stats)

if __name__ == "__main__":
    main()
