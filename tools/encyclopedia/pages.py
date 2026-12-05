#!/usr/bin/env python3
"""pages.py - the code encyclopedia's pages: site/content/codes.md and codes-<game>.md, from
site/data/encyclopedia/<game>.json (build_codes.py), its .results.json (validate.py), and the hand-made
codes of tools/codes/codebook.py with their screenshot proofs."""
import os, sys, json, html, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools", "codes"), HERE]
import duo_codes as C
from games import GAMES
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
                            status=status, how=how, page=f"{'ruby' if book == 'ruby' else 'emerald'}-codes.html#{c['id']}"))
    return out

def entries(game):
    d = json.load(open(os.path.join(DATA, f"{game}.json")))
    rp = os.path.join(DATA, f"{game}.results.json")
    res = json.load(open(rp)) if os.path.exists(rp) else {}
    out = []
    for c in d["codes"]:
        r = res.get(c["id"], {})
        status = "tested" if r.get("ok") else "untested"
        if c["id"] == "master":
            status = "master"
        if c["id"] == "wild_master":                 # (every wild modifier test ran with it)
            wins = [v for k, v in res.items() if k.startswith("wild_") and v.get("ok")]
            if wins:
                status, r = "tested", dict(how=f"every wild modifier test ran with it ({len(wins)} species met)", when=wins[0]["when"])
        out.append(dict(id=c["id"], title=c["title"], category=c["category"], summary=c["summary"],
                        notes=c["notes"], encrypted=c["encrypted"], status=status,
                        how=f"{r.get('how', '')}, {r.get('when', '')}" if r else ""))
    master = out[0]
    return [master] + handmade(game) + community(game) + out[1:]

def community(game):
    """Codes the community published, as published, with credit: only those that passed our test."""
    hp = os.path.join(DATA, "harvested.json")
    out = []
    for k, h in (json.load(open(hp)) if os.path.exists(hp) else {}).items():
        if h["game"] != game or not h["ok"]:
            continue
        out.append(dict(id=h["id"], title=h["title"], category="Community codes (credited)",
                        summary=f"As published on {h['source']}, line for line.", notes=[],
                        encrypted=h["lines"], status="tested", how=f"{h['how']}, {h['when']}",
                        source=h["source"], url=h["url"]))
    return out

PAGE_JS = r"""
<div class="encyc-tools">
<input id="encyc-q" type="search" placeholder="Search: an item, a Pokémon, a word…" aria-label="Search the codes">
<select id="encyc-cat" aria-label="Category"><option value="">Every category</option></select>
<span id="encyc-count"></span>
</div>
<div id="encyc-list"></div>
<script>
(function(){
var D = window.ENCYC, list = document.getElementById("encyc-list"), q = document.getElementById("encyc-q"),
    cat = document.getElementById("encyc-cat"), count = document.getElementById("encyc-count");
var LABEL = {master: "", tested: "tested", screenshot: "tested · screenshot", hardware: "real hardware", untested: "not yet tested"};
var cats = []; D.codes.forEach(function(c){ if (cats.indexOf(c.category) < 0) cats.push(c.category); });
cats.forEach(function(c){ var o = document.createElement("option"); o.value = o.textContent = c; cat.appendChild(o); });
function esc(s){ return String(s).replace(/[&<>"]/g, function(ch){ return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[ch]; }); }
function card(c){
  var badge = c.status === "master" ? "" : '<span class="tested ' + (c.status === "untested" ? "untested" : "") + '"' +
      (c.how ? ' title="' + esc(c.how) + '"' : "") + ">" + LABEL[c.status] + "</span>";
  var notes = (c.notes || []).map(function(n){ return "<li>" + esc(n) + "</li>"; }).join("");
  var more = c.page ? ' <a href="' + c.page + '">More, with a screenshot</a>' : "";
  if (c.url) more += ' <a href="' + esc(c.url) + '" rel="noopener">Source: ' + esc(c.source) + "</a>";
  return '<div class="codecard" id="' + esc(c.id) + '"><div><h3>' + esc(c.title) + badge + "</h3>" +
    (c.summary ? '<p class="sum">' + esc(c.summary) + more + "</p>" : "") +
    '<div class="codebox"><p class="label">Code</p><button class="copy" type="button">Copy</button><pre class="codes">' +
    esc(c.encrypted.join("\n")) + '</pre><div class="count">' + c.encrypted.length + " line" + (c.encrypted.length > 1 ? "s" : "") +
    "</div></div>" + (notes ? "<ul>" + notes + "</ul>" : "") + "</div></div>";
}
function show(){
  var t = q.value.trim().toLowerCase(), k = cat.value, n = 0, shown = [];
  D.codes.forEach(function(c){
    if (k && c.category !== k && c.status !== "master") return;
    if (t && (c.title + " " + c.summary + " " + c.category).toLowerCase().indexOf(t) < 0 && c.status !== "master") return;
    n += c.status === "master" ? 0 : 1;
    if (shown.length < 150) shown.push(c);
  });
  list.innerHTML = shown.map(card).join("") + (n > 149 ? '<p class="hint">Showing the first 150 of ' + n + ': search or pick a category to narrow it.</p>' : "");
  count.textContent = n + " code" + (n === 1 ? "" : "s");
}
list.addEventListener("click", function(e){
  var b = e.target.closest("button.copy"); if (!b) return;
  var pre = b.parentNode.querySelector("pre.codes"), text = pre.textContent;
  function done(){ b.textContent = "Copied"; setTimeout(function(){ b.textContent = "Copy"; }, 1500); }
  if (navigator.clipboard) navigator.clipboard.writeText(text).then(done, function(){ b.textContent = "Select and copy"; });
  else { var r = document.createRange(); r.selectNodeContents(pre); var s = getSelection(); s.removeAllRanges(); s.addRange(r);
         try { document.execCommand("copy"); done(); } catch (x) { b.textContent = "Select and copy"; } }
});
q.addEventListener("input", show); cat.addEventListener("change", show);
if (location.hash) { var id = location.hash.slice(1); D.codes.forEach(function(c){ if (c.id === id) q.value = c.title; }); }
show();
})();
</script>
"""

def game_page(game, order):
    g = GAMES[game]; es = entries(game)
    n = len(es) - 1
    tested = sum(e["status"] in ("tested", "screenshot", "hardware") for e in es)
    cats = {}
    for e in es[1:]:
        cats[e["category"]] = cats.get(e["category"], 0) + 1
    data = json.dumps(dict(game=game, codes=es), separators=(",", ":")).replace("</", "<\\/")
    body = f"""---
title: Code encyclopedia: {g['title']}
section: Features
order: {order}
nav: Codes: {g['title']}
summary: {n} Action Replay codes for Pokémon {g['title']} ({g['code']}, English), {tested} of them tested in the real game on the Virtual DUO.
---
**{n} Action Replay codes for Pokémon {g['title']}** (English, game code {g['code']}, revision {g['rev']}). Search them, copy them, and see how each was tested. ([All five games](codes.html).)

<div class="codes-intro">
<div class="step"><b>1. The master code</b>Make it its own cheat and keep it on. It's the first card below.</div>
<div class="step"><b>2. Find a code</b>Search, or pick a category. Each code is one cheat: Copy and paste it.</div>
<div class="step"><b>3. Check the badge</b><i>tested</i>: run in the real game by Datel's own code engine, its effect checked. Hover for when.</div>
</div>

{" · ".join(f"{html.escape(k)} ({v})" for k, v in cats.items())}

<script>window.ENCYC = {data};</script>
{PAGE_JS}
"""
    open(os.path.join(CONTENT, f"codes-{game}.md"), "w").write(body)
    return n, tested, cats

def index_page(stats):
    rows = "\n".join(f"| [{GAMES[g]['title']}](codes-{g}.html) | {GAMES[g]['code']} rev {GAMES[g]['rev']} | {n} | {t} |"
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

| Game | Version | Codes | Tested |
|---|---|---|---|
{rows}

## Wild Pokémon modifiers

Every species, in every game: choose what the wild Pokémon are. These follow a method the Action Replay community published in 2004-05 (on SuperCheats and similar sites, for Ruby, Emerald and FireRed): a master code of its own, hooked inside the routine where the game makes a Pokémon, and the species written to the place on the stack where that routine keeps it. Our Emerald, Ruby and FireRed codes come out identical to the community's. For LeafGreen v1.1 the routine sits 0x14 bytes later than in FireRed, so its master code is new. Each of the 1,930 codes was tested by walking in tall grass until a wild battle started and reading which Pokémon the game made. Because the hook is where the game makes *every* Pokémon, a trainer's or a gift Pokémon becomes that species too while the code is on.

The wild **level** modifiers (levels 1 to 100) work the same way, writing the level beside the species, as the community's 2005 Emerald level codes do. All 500 were tested in wild battles too, and they combine with a species code.

## Community codes

Well-known codes from SuperCheats, PokemonCoders and similar sites, each tested on the Virtual DUO by what it should do: walking into a wall, walking through tall grass, meeting wild Pokémon, or reading the game's memory. A code is listed (as published, with a link to where it came from) only if it passed. Some well-known ones didn't pass on our copies of the games: Emerald's fixed-address "item in the PC" codes only hit the PC while the save data happens to sit at its starting place, which is why this encyclopedia uses pointer codes instead, and a few ROM-patch codes seem to be written for a different revision of the game.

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
