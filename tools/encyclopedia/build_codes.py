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
    # walk through walls: a ROM patch (one per version where the program moved), MapGridGetCollisionAt
    # answering 'no collision' everywhere
    by_addr = {}
    for r, h in revs.items():
        by_addr.setdefault(h["wtw"], []).append(r)
    for addr, rs in by_addr.items():
        cid = "wtw" if g["rev"] in rs else f"wtw_rev{rs[0]}"
        add(cid, "Walk through walls", "Field",
            [(0, 0x18000000 | ((addr - 0x08000000) >> 1)), (0x2100, 0)], [dict(patch="wtw", addr=addr)],
            summary="Walk through walls, trees and buildings: the game finds nothing solid in your way."
                    + (f" For {' and '.join(VNAME(x) for x in rs)}." if len(by_addr) > 1 else ""),
            notes=["Turn it off before you save, and don't stop inside a wall or a building's edge when you do.",
                   "It patches the game's program, so it's tied to the version: pick yours.",
                   "Credit: the community's FireRed v1.0 Walk Through Walls patches the same instruction; these do it for every game and version."])
    # battles: gBattleMons, fixed in RAM (struct BattlePokemon: statStages 0x18, pp 0x24, hp 0x28; 0x58 each)
    bm = f["battle_mons"]
    add("battle_pp", "Infinite PP in battle", "Battle", [C.write_code(bm + 0x24, 2, 0x63636363)],
        [dict(battle=0x24, size=4, value=0x63636363)],
        summary="Your Pokémon's moves never run out of PP in battle (each shows 99).",
        notes=["It's for the Pokémon you have out (in a double battle, the left one). PP after the battle are as they were."])
    add("battle_foe_1hp", "Opponents have 1 HP", "Battle",
        [C.write_code(bm + 0x58 + 0x28, 1, 1), C.write_code(bm + 3 * 0x58 + 0x28, 1, 1)],
        [dict(battle=0x58 + 0x28, size=2, value=1)],
        summary="Every opposing Pokémon is down to 1 HP: any hit knocks it out. Handy for catching too, but use a move that can't faint it, like False Swipe, or a status move.",
        notes=["Both opponents in a double battle."])
    add("battle_max_stages", "Your stats raised to the maximum in battle", "Battle",
        [C.write_code(bm + 0x18, 2, 0x0C0C0C06), C.write_code(bm + 0x1C, 2, 0x0C0C0C0C)],
        [dict(battle=0x18, size=8, value=0x0C0C0C0C0C0C0C06)],
        summary="Your Pokémon's Attack, Defence, Speed, Sp. Atk, Sp. Def, accuracy and evasion are all raised six stages, as far as they go.",
        notes=["For the Pokémon you have out (in a double battle, the left one)."])
    # Safari Zone: balls and steps (in RAM while you're in the Safari Zone)
    if f.get("safari_balls"):
        sb = f["safari_balls"]
        add("safari_balls", "Safari Balls never run out", "Safari Zone", [C.write_code(sb, 0, 30)],
            [dict(abs=sb, size=1, value=30)], summary="In the Safari Zone you always have 30 Safari Balls.")
        add("safari_steps", "Safari Zone steps never run out", "Safari Zone", [C.write_code(sb + 2, 1, 500)],
            [dict(abs=sb + 2, size=2, value=500)], summary="In the Safari Zone you always have 500 steps left, so you can stay as long as you like.")
    if f.get("battle_points"):
        add("battle_points", "Battle Points: 9,999", "Battle Frontier", W.w16(2, f["battle_points"], 9999),
            [expect(2, f["battle_points"], 2, 9999)],
            summary="9,999 Battle Points, the most the Frontier allows: spend them at the Exchange Service Corner.",
            notes=["Turn it off once you've saved, or every purchase is topped up again."])
    # party Pokemon: battle stats at 999 (the party copy the game keeps; not encrypted)
    pt = f["party"]
    for n in range(6):
        base = pt + 100 * n
        add(f"party_stats_{n + 1}", f"Party Pokémon {n + 1}: HP and stats 999", "Party Pokémon",
            [C.write_code(base + o, 1, 999) for o in range(0x56, 0x64, 2)],
            [dict(abs=base + 0x58, size=2, value=999), dict(abs=base + 0x62, size=2, value=999)],
            summary=f"The {['first', 'second', 'third', 'fourth', 'fifth', 'sixth'][n]} Pokémon in your party has 999 HP, Attack, Defence, Speed, Sp. Atk and Sp. Def.",
            notes=["The game works the stats out again when the Pokémon levels up or goes into the PC: keep the code on to keep them."])
    # every TM and HM (Ruby and Sapphire: bag quantities aren't encrypted)
    if f.get("bag_tmhm"):
        lines = W.w32(1, f["bag_tmhm"], 289 | 99 << 16)[:0]
        for k, iid in enumerate(range(289, 347)):
            lines += W.w32(1, f["bag_tmhm"] + 4 * k, iid | (99 if iid < 339 else 1) << 16)
        add("tmhm_all", "Every TM and HM in your bag", "Items (in your bag)", lines,
            [expect(1, f["bag_tmhm"], 4, 289 | 99 << 16), expect(1, f["bag_tmhm"] + 4 * 57, 4, 346 | 1 << 16)],
            summary="All 50 TMs (99 of each) and all 8 HMs fill your bag's TM Case.",
            notes=["It's a long code (58 lines): add it as one cheat.", "It replaces what's in the TM Case while it's on; turn it off once you've saved."])
    # the Soot Sack's ash (Ruby, Sapphire, Emerald)
    if fam in ("rs", "e"):
        off = f["vars"] + 2 * (0x4048 - 0x4000)            # VAR_ASH_GATHER_COUNT
        add("ash_max", "Soot Sack: 9,999 ash", "Field", W.w16(1, off, 9999), [expect(1, off, 2, 9999)],
            summary="The Soot Sack is full: 9,999 steps' worth of ash, enough for every glass item at the Glass Workshop on Route 113.",
            notes=["You need the Soot Sack (from the Glass Workshop) for the game to show it."])
    # fly anywhere: every town's 'visited' flag (the Fly list)
    if fam == "frlg":                                     # FLAG_WORLD_MAP_PALLET_TOWN 0x890 to 0x8A7: all world-map flags
        add("fly_all", "Fly to every town (and every place on the Town Map)", "Field",
            W.w16(1, f["flags"] + 0x112, 0xFFFF) + W.w8(1, f["flags"] + 0x114, 0xFF),
            [expect(1, f["flags"] + 0x112, 2, 0xFFFF), expect(1, f["flags"] + 0x114, 1, 0xFF)],
            summary="Every town and island, Pallet to Seven Island, is on your Fly list, and the Town Map shows the places as visited.",
            notes=["You still need a Pokémon with Fly and the Thunder Badge to use it."])
    if fam == "rs":                                       # FLAG_VISITED_LITTLEROOT_TOWN 0x80F to EVER_GRANDE 0x81E
        base = f["sb1"] + f["flags"]
        lines, tests, masks = [plain(base + 0x102, 0, 0xFF)], [dict(abs=base + 0x102, size=1, value=0xFF)], {}
        for flag in [0x80F] + list(range(0x818, 0x81F)):
            a, mask = base + flag // 8, 1 << (flag % 8)
            lines += set_bit_plain(a, mask); masks[a] = masks.get(a, 0) | mask
        tests += [dict(abs=a, size=1, mask=m) for a, m in masks.items()]     # (each byte: its bits clear, the rest set)
        add("fly_all", "Fly to every town", "Field", lines, tests,
            summary="Every town and city in Hoenn, Littleroot to Ever Grande, is on your Fly list.",
            notes=["You still need a Pokémon with Fly and the Feather Badge to use it.", "Turn it off once you've saved: the towns stay."])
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
    for iv in range(32):
        add(f"wild_iv_{iv}", f"Wild Pokémon with every IV {iv}" + (" (perfect)" if iv == 31 else ""), "Wild Pokémon (IVs)",
            [C.write_code(w["stack"] + 3, 0, iv)], [dict(wild_iv=iv)],
            summary=f"Every wild Pokémon has all six IVs at {iv}" + (", the best there is" if iv == 31 else "") +
                    ". Use it with a species or level code, or alone.",
            notes=["Needs the wild Pokémon modifier's own master code, as the species codes do.",
                   "It sets the game's own 'fixed IVs' argument, the one it uses for some gift Pokémon."])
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
