#!/usr/bin/env python3
"""build_codes.py - generate the encyclopedia's codes for the five English Gen 3 games, from pret's data.

    python tools/encyclopedia/build_codes.py          (needs tools/pret.py's cache: run it first)

Writes site/data/encyclopedia/<game>.json: each code with its title, category, raw lines (address, value),
the encrypted lines as you'd type them, and what it should change in memory (the test). Every line is an
Action Replay V3 code as Datel's own engine runs it (docs/AR_ENGINE.md): plain writes for Ruby/Sapphire,
whose save blocks stay put; pointer writes through gSaveBlock1Ptr/gSaveBlock2Ptr for Emerald and
FireRed/LeafGreen, whose save blocks move."""
import os, re, sys, json, struct
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools", "codes"), HERE]
import duo_codes as C
from games import REVISIONS, VNAME, GAMES, FAMILY, DEX_BYTES

PRET = os.environ.get("PRET_DIR") or os.path.join(os.path.expanduser("~"), ".cache", "pret")
REPO = {"rs": "pokeruby", "e": "pokeemerald", "frlg": "pokefirered"}
OUT = os.path.join(ROOT, "site", "data", "encyclopedia")

def defines(path):
    out = {}
    text = open(path, encoding="utf-8", errors="replace").read()
    m = re.search(r"enum\s*\{(.*?)\}", text, re.S)          # (Emerald lists its items as an enum)
    if m:
        n = -1
        for entry in re.findall(r"(ITEM_\w+)\s*(?:=\s*(\w+))?\s*,", m.group(1)):
            n = int(entry[1], 0) if entry[1] and entry[1][0].isdigit() else n + 1
            out[entry[0]] = n
    for line in text.splitlines():
        m = re.match(r"#define\s+(ITEM_\w+)\s+(\w+)", line)
        if m:
            v = m.group(2)
            out[m.group(1)] = int(v, 0) if re.match(r"^(0x[0-9a-fA-F]+|\d+)$", v) else out.get(v)
    return out

def items(family):
    """(id, name, pocket) for every real item, as the game names it."""
    repo = os.path.join(PRET, REPO[family])
    ids = defines(os.path.join(repo, "include", "constants", "items.h"))
    found = []
    if family == "frlg":
        for it in json.load(open(os.path.join(repo, "src", "data", "items.json")))["items"]:
            found.append((ids.get(it["itemId"]), it["english"], it["pocket"]))
    else:
        src = open(os.path.join(repo, "src", "data", "items_en.h" if family == "rs" else "items.h"), encoding="utf-8").read()
        for blk in re.findall(r"\{[^{}]*?\.name\s*=\s*_\(\"([^\"]*)\"\)[^{}]*?\.itemId\s*=\s*(ITEM_\w+)[^{}]*?\.pocket\s*=\s*(POCKET_\w+)", src, re.S):
            found.append((ids.get(blk[1]), blk[0], blk[2]))
    return [(i, n, p) for i, n, p in found if i and n and "?" not in n]

# ---------------------------------------------------------------------------------------------- code lines
def plain(addr, size, value):
    return C.write_code(addr, size, value)

def ptr16(ptr, off, value):
    """Datel's 16-bit pointer write: [ptr] + off = value (offset in the value's upper half, halved)."""
    assert off % 2 == 0 and off < 0x20000
    return (1 << 30) | (1 << 25) | C.raw_address(ptr), ((off // 2) << 16) | (value & 0xFFFF)

def ptr8(ptr, off, value):
    assert off < 0x1000000
    return (1 << 30) | (0 << 25) | C.raw_address(ptr), (off << 8) | (value & 0xFF)

def if_and8(addr, mask):
    """Datel's 'if (byte & mask) != 0, run the next line' (type 7)."""
    return (7 << 27) | (0 << 25) | C.raw_address(addr), mask

def add8(addr, value):
    return (2 << 30) | (0 << 25) | C.raw_address(addr), value & 0xFF

def set_bit_plain(addr, mask):
    """Set one bit and leave the rest: if it's set, take it away; then add it (net: set). Fixed addresses only."""
    return [if_and8(addr, mask), add8(addr, 0x100 - mask), add8(addr, mask)]

class Writer:
    """Writes to a save block field, the right way for the game."""
    def __init__(self, fam):
        self.f = FAMILY[fam]
    def w16(self, block, off, v):
        f = self.f
        if f["sb1"]:
            return [plain((f["sb1"] if block == 1 else f["sb2"]) + off, 1, v)]
        return [ptr16(f["sb1_ptr"] if block == 1 else f["sb2_ptr"], off, v)]
    def w8(self, block, off, v):
        f = self.f
        if f["sb1"]:
            return [plain((f["sb1"] if block == 1 else f["sb2"]) + off, 0, v)]
        return [ptr8(f["sb1_ptr"] if block == 1 else f["sb2_ptr"], off, v)]
    def w32(self, block, off, v):
        f = self.f
        if f["sb1"]:
            return [plain((f["sb1"] if block == 1 else f["sb2"]) + off, 2, v)]
        return self.w16(block, off, v & 0xFFFF) + self.w16(block, off + 2, v >> 16)

def expect(block, off, size, value):
    return dict(block=block, off=off, size=size, value=value)

def build(game):
    g = GAMES[game]; fam = g["family"]; f = FAMILY[fam]; W = Writer(fam)
    codes = []
    def add(cid, title, category, lines, tests, summary="", notes=()):
        codes.append(dict(id=cid, title=title, category=category, summary=summary, notes=list(notes),
                          raw=[[a, v] for a, v in lines], tests=tests))
    hook = g["hook"]
    revs = REVISIONS[game]
    split = len({r["hook"] for r in revs.values()}) > 1       # (FireRed and LeafGreen: one master code per version)
    vs = [VNAME(r) for r in revs]
    allv = vs[0] if len(vs) == 1 else ", ".join(vs[:-1]) + " and " + vs[-1]
    add("master", f"Master code for {VNAME(g['rev'])} (must be on)" if split else "Master code (must be on)", "Master code",
        [(0xC4000000 | (hook & 0x1FFFFFF), C.MASTER_VALUE)], [],
        summary=(f"For {g['title']} {VNAME(g['rev'])}. Every other code needs your version's master code switched on with it."
                 if split else f"Every other code needs this one switched on with it. The same for every version ({allv})."))
    for r, h in revs.items():
        if split and r != g["rev"]:
            add(f"master_rev{r}", f"Master code for {VNAME(r)} (must be on)", "Master code",
                [(0xC4000000 | (h["hook"] & 0x1FFFFFF), C.MASTER_VALUE)], [],
                summary=f"For {g['title']} {VNAME(r)}. Every other code needs your version's master code switched on with it.")
    # every item, 999 of it, in the PC's first slot
    for iid, name, pocket in items(fam):
        lines = W.w32(1, f["pc_items"], iid | 999 << 16)
        add(f"pc_item_{iid}", f"{name} ×999 in your PC", "Items (in your PC)", lines,
            [expect(1, f["pc_items"], 2, iid), expect(1, f["pc_items"] + 2, 2, 999)],
            summary=f"The PC's first item slot holds 999 {name}. Withdraw them at any PC.",
            notes=["It replaces whatever is in the PC's first slot while it's on."])
    # the Pokedex: every species seen and caught (both copies of 'seen' in the first save block as well)
    lines, tests = [], []
    for block, off in [(2, f["dex"] + 0x10), (2, f["dex"] + 0x44)] + [(1, o) for o in f["seen_copies"]]:
        for i in range(0, DEX_BYTES, 2):
            lines += W.w16(block, off + i, 0xFFFF)
        tests += [expect(block, off, 2, 0xFFFF), expect(block, off + DEX_BYTES - 2, 2, 0xFFFF)]
    add("dex_complete", "Pokédex: every Pokémon seen and caught", "Pokédex", lines, tests,
        summary="Every entry in the Pokédex is marked seen and caught (all 386 in the National mode).",
        notes=["It's a long code: add it as one cheat.", "Turn it off and the Pokédex stays complete once you've saved."])
    # infinite repel
    add("repel_forever", "Repel that never runs out", "Field",
        W.w16(1, f["vars"] + 2 * (f["repel_var"] - 0x4000), 250), [expect(1, f["vars"] + 2 * (f["repel_var"] - 0x4000), 2, 250)],
        summary="Use one Repel and it lasts as long as the code is on: no weaker wild Pokémon.",
        notes=["Use a Repel first: the code keeps its step count topped up."])
    # wild Pokemon modifiers: their own master code, hooked where the game makes the wild Pokemon, and the
    # species written to the stack slot it reads (the community's method: see the page's credits)
    from wildtest import wild_for, species_list
    w = wild_for(game)
    wsplit = len({r["wild"] for r in revs.values()}) > 1
    for r, h in revs.items():
        if wsplit and r != g["rev"]:
            add(f"wild_master_rev{r}", f"Wild Pokémon modifier: its own master code, for {VNAME(r)}", "Wild Pokémon (modifier)",
                [(0xC4000000 | (h["wild"] & 0x1FFFFFF), C.MASTER_VALUE)], [],
                summary=f"For {g['title']} {VNAME(r)}: use it instead of the usual master code, with one species or level code.",
                notes=["Don't switch on the usual master code or other codes with it.",
                       "Trainers' Pokémon and gifts become that species too while it's on."])
    add("wild_master", f"Wild Pokémon modifier: its own master code{', for ' + VNAME(g['rev']) if wsplit else ''}", "Wild Pokémon (modifier)",
        [(0xC4000000 | (w["hook"] & 0x1FFFFFF), C.MASTER_VALUE)], [],
        summary="Use this master code instead of the usual one, with one species code below. Then walk in tall grass, "
                "surf or fish: every wild Pokémon is that species.",
        notes=["Don't switch on the usual master code or other codes with it.",
               "It works where the game makes every Pokémon, so while it's on, trainers' Pokémon and gifts become that species too. Switch it off when you've caught what you wanted.",
               "Credit: this method (a master code hooked inside the wild-encounter routine) was published by the "
               "Action Replay community in 2004-05, for example on SuperCheats; the codes here follow it for every species."])
    for sid, name in species_list():
        add(f"wild_{sid}", f"Wild Pokémon: {name.title()}", "Wild Pokémon (modifier)", [C.write_code(w["stack"], 1, sid)],
            [dict(wild=sid)], summary=f"Every wild Pokémon is {name.title()}, at the level the place gives.",
            notes=["Needs the wild Pokémon modifier's own master code (above), on its own."])
    for lv in range(1, 101):
        add(f"wild_level_{lv}", f"Wild Pokémon at level {lv}", "Wild Pokémon (level)", [C.write_code(w["stack"] + 2, 0, lv)],
            [dict(wild_level=lv)], summary=f"Every wild Pokémon is level {lv}. Use it with a species code, or alone.",
            notes=["Needs the wild Pokémon modifier's own master code, as the species codes do.",
                   "Credit: the community's Emerald level codes (2005) write the same place; these follow them for every level and game."])
    if not f["encrypted_money"]:
        add("money_max", "Money: ¥999,999", "Money and coins", W.w32(1, f["money"], 999999), [expect(1, f["money"], 4, 999999)])
        add("coins_max", "Coins: 9,999", "Money and coins", W.w16(1, f["coins"], 9999), [expect(1, f["coins"], 2, 9999)])
    if fam == "rs":                                  # fixed addresses: flags can be set one bit at a time
        names = ["Stone", "Knuckle", "Dynamo", "Heat", "Balance", "Feather", "Mind", "Rain"]
        allb = []
        for k, nm in enumerate(names):
            flag = f["badge1"] + k
            a, mask = f["sb1"] + f["flags"] + flag // 8, 1 << (flag % 8)
            lines = set_bit_plain(a, mask); allb += lines
            add(f"badge_{k + 1}", f"Badge {k + 1}: the {nm} Badge", "Badges", lines,
                [dict(abs=a, size=1, mask=mask)])
        add("badges_all", "All eight badges", "Badges", allb,
            [dict(abs=f["sb1"] + f["flags"] + (f["badge1"] + k) // 8, size=1, mask=1 << ((f["badge1"] + k) % 8)) for k in range(8)])
        n = f["national"]; nf = n["flag"]
        lines = (W.w8(2, f["dex"] + n["magic_off"], n["magic"]) + W.w16(1, f["vars"] + 2 * (n["var"] - 0x4000), n["var_value"])
                 + set_bit_plain(f["sb1"] + f["flags"] + nf // 8, 1 << (nf % 8)))
        add("national_dex", "National Pokédex", "Pokédex", lines,
            [expect(2, f["dex"] + n["magic_off"], 1, n["magic"]), expect(1, f["vars"] + 2 * (n["var"] - 0x4000), 2, n["var_value"]),
             dict(abs=f["sb1"] + f["flags"] + nf // 8, size=1, mask=1 << (nf % 8))],
            summary="Switches the Pokédex to National mode, as beating the Elite Four and meeting Professor Birch's request would.")
    for c in codes:
        c["encrypted"] = ["%08X %08X" % C.encrypt_pair(a, v) for a, v in c["raw"]]
    return codes

def main():
    os.makedirs(OUT, exist_ok=True)
    for game in GAMES:
        codes = build(game)
        json.dump(dict(game=game, **GAMES[game], codes=codes), open(os.path.join(OUT, f"{game}.json"), "w"), indent=0)
        print(f"{game}: {len(codes)} codes")

if __name__ == "__main__":
    main()
