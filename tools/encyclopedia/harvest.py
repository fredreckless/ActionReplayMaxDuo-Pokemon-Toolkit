#!/usr/bin/env python3
"""harvest.py [GAME] - well-known community codes, each with where it was published, tested on the
Virtual DUO the way its effect shows (memory, a wild battle, walking). Writes
site/data/encyclopedia/harvested.json (the codes, credits and results)."""
import os, sys, json, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import validate as V, wildtest as W
import duo_codes as C, savegen
from games import GAMES, FAMILY, REVISIONS, TESTED_REV, VNAME, results_name

ORIG_HOOK = {k: v["hook"] for k, v in GAMES.items()}     # (WildGame swaps in the wild modifier's hook)
SC, PC, RD = "SuperCheats", "PokemonCoders", "Retro Dodo"
HARVEST = [
 # game, id, title, lines as published, source, url, test
 ("emerald", "h_master", "Master code (with the ID line)", ["D8BAE4D9 4864DCE5", "A86CDBA5 19BA49B3"], SC,
  "https://www.supercheats.com/gameboyadvance/pokemon-emerald/13884/important-pokemon-emerald-game/", dict(same_as="master")),
 ("emerald", "h_rare_candy_pc", "Rare Candy in the PC (fixed address)", ["BFF956FA 2F9EC50D"], PC,
  "https://www.pokemoncoders.com/pokemon-emerald-cheats/", dict(pc_item=68)),
 ("emerald", "h_master_ball_pc", "Master Ball in the PC (fixed address)", ["128898B6 EDA43037"], PC,
  "https://www.pokemoncoders.com/pokemon-emerald-cheats/", dict(pc_item=1)),
 ("emerald", "h_gender_female", "Wild Pokémon are female", ["7F06853C D823D089", "0A694B5A 43A6964F"], PC,
  "https://www.pokemoncoders.com/pokemon-emerald-cheats/", dict(gender="F")),
 ("emerald", "h_gender_male", "Wild Pokémon are male", ["7F06853C D823D089", "7980105E FC3721D0"], PC,
  "https://www.pokemoncoders.com/pokemon-emerald-cheats/", dict(gender="M")),
 ("emerald", "h_wild_master", "Wild Pokémon modifier master code", ["B749822B CE9BFAC1", "A86CDBA5 19BA49B3"], SC,
  "https://www.supercheats.com/gameboyadvance/pokemon-emerald/13884/important-pokemon-emerald-game/", dict(same_as="wild_master")),
 ("emerald", "h_wild_ivysaur", "Wild Pokémon modifier: Ivysaur", ["AA167F67 3FA554EE"], SC,
  "https://www.supercheats.com/gameboyadvance/pokemon-emerald/13884/important-pokemon-emerald-game/", dict(same_as="wild_2")),
 ("emerald", "h_level_1", "Wild level modifier: level 1", ["65B97174 4A8FBA5C"], SC,
  "https://www.supercheats.com/gameboyadvance/pokemon-emerald/3211/ar-codes/the-forgotten-codes-of-encount/", dict(same_as="wild_level_1")),
 ("ruby", "h_master_enc", "Encounter master code", ["A2E564FE 0FB58A54", "530823D9 16558191"], SC,
  "https://www.supercheats.com/gameboyadvance/pokemon-ruby/4360/ar-codes/all-pokemon-codes/", dict(same_as="wild_master")),
 ("ruby", "h_mightyena", "Encounter: Mightyena", ["E97C5568 52CCE3BF"], SC,
  "https://www.supercheats.com/gameboyadvance/pokemon-ruby/4360/ar-codes/all-pokemon-codes/", dict(same_as="wild_286")),
 ("ruby", "h_no_random", "No random battles", ["3B0C8C5E 96FB832D"], PC,
  "https://www.pokemoncoders.com/pokemon-ruby-cheats/", dict(no_encounter=True)),
 ("ruby", "h_gen1_bulbasaur", "Gen 1 encounter: Bulbasaur (ROM patch)", ["39E924C4 4136A9DD", "AD86124F 2823D8DA"], SC,
  "https://www.supercheats.com/gameboyadvance/pokemon-ruby/13967/these-are-100-working-pokemon/", dict(species=1)),
 ("ruby", "h_level_master_1", "Wild level 1 (with its own ROM-patch master)", ["BB0C2FFA D24902D2", "8BB602F7 8CEB681A"], RD,
  "https://retrododo.com/pokemon-ruby-cheats/", dict(level=1)),
 ("firered", "h_master", "Master code", ["72BC6DFB E9CA5465", "A47FB2DC 1AF3CA86"], SC,
  "https://www.supercheats.com/gameboyadvance/pokemon-leafgreen/4270/ar-codes/pokemon-firered-leafgreen-ar/", dict(same_as="master")),
 ("firered", "h_wtw", "Walk through walls", ["509197D3 542975F4", "78DA95DF 44018CB4"], PC,
  "https://www.pokemoncoders.com/pokemon-firered-rocket-edition-cheats/", dict(wtw=(3, 0, 6, 2))),
 ("firered", "h_no_wild", "No wild encounters", ["D41DD0CA 33A629E5", "8E883EFF 92E9660D"], PC,
  "https://www.pokemoncoders.com/pokemon-firered-rocket-edition-cheats/", dict(no_encounter=True)),
 ("leafgreen", "h_master", "Master code (LeafGreen)", ["72BC6DFB E9CA5465", "56671F3A 6F4F4D6B"], SC,
  "https://www.supercheats.com/gameboyadvance/pokemon-leafgreen/4270/ar-codes/pokemon-firered-leafgreen-ar/", dict(master_works=True)),
]

def raw(lines):
    out = []
    for l in lines:
        a, v = [int(x, 16) for x in l.split()]
        ra, rv = C.decrypt_pair(a, v)
        out.append((ra, rv))
    return out

def body(lines):
    """The lines a code list gets: not master codes or ID lines (the test supplies its own master)."""
    return [(a, v) for a, v in raw(lines) if not C.is_master(a) and v != C.ID_VALUE]

class Std(W.WildGame):
    """A game launched through Datel's routine and continued; hook taken from a published master code if given."""
    def __init__(self, game, master_lines=None):
        old = W.HOOK_OVERRIDE.get(game)
        W.HOOK_OVERRIDE[game] = ORIG_HOOK[game]                 # the game's usual master code, as these codes expect
        if master_lines is not None:
            m = [l for l in raw(master_lines) if C.is_master(l[0])][0]
            W.HOOK_OVERRIDE[game] = (m[0] & 0x1FFFFFF) | 0x08000000
        try:
            super().__init__(game)
        finally:
            if old is None: W.HOOK_OVERRIDE.pop(game, None)
            else: W.HOOK_OVERRIDE[game] = old

def is_patch(lines):
    return any(a == 0 and (v >> 24) in (0x18, 0x1A, 0x1C, 0x1E) for a, v in raw(lines))

def put_on(g, lines):
    """Give the DUO the code. A ROM patch is set once into the DUO's patch slots and stays there, so the list is
    cleared afterwards (the Virtual DUO is very slow while a patch code sits in the running list)."""
    g.set_list(body(lines))
    if is_patch(lines):
        g.run(8); g.set_list([])
    g.run(10)

def test_one(game, cid, lines, t, ours):
    rev = GAMES[game]["rev"]
    if "same_as" in t and rev != TESTED_REV[game]:          # another revision: the same code, tested there?
        theirs = [x for x in raw(lines) if x[1] != C.ID_VALUE]
        if t["same_as"] in ("master", "wild_master"):
            want = REVISIONS[game][rev]["hook" if t["same_as"] == "master" else "wild"]
            ok = C.master_hook(theirs[0][0]) == want
            return ok, (f"its hook is {VNAME(rev)}'s" if ok else
                        f"it hooks {C.master_hook(theirs[0][0]):#x}; {VNAME(rev)} needs {want:#x}")
        mine = [tuple(x) for x in ours[t["same_as"]]["raw"]]
        res = json.load(open(os.path.join(V.DATA, results_name(game)))).get(t["same_as"], {})
        ok = theirs == mine and res.get("ok", False)
        return ok, (f"decodes to exactly our code '{t['same_as']}', which passed on {VNAME(rev)}" if ok else
                    f"our matching code hasn't passed on {VNAME(rev)}")
    if "same_as" in t:
        mine = [tuple(x) for x in ours[t["same_as"]]["raw"]]
        theirs = [x for x in raw(lines) if x[1] != C.ID_VALUE]
        return theirs == mine, f"decodes to exactly our tested code '{t['same_as']}'" if theirs == mine else f"differs from ours: {theirs}"
    if "pc_item" in t:
        GAMES[game] = dict(GAMES[game], hook=ORIG_HOOK[game])
        g = V.Game(game)
        try:
            g.continue_game()
            f = g.f; a = g.block(1) + f["pc_items"]
            keep = g.read(a, 4); g.write(a, bytes(4))
            g.set_list(body(lines)); g.run(60)
            got = int.from_bytes(g.read(a, 2), "little")
            wrote = ["%#010x" % C.code_address(x[0]) for x in body(lines)]
            g.set_list([]); g.write(a, keep)
            sb1 = g.block(1)
            ok = got == t["pc_item"]
            return ok, (f"the PC's first slot held item {got}" if ok else
                        f"the PC's first slot stayed empty: the code writes a fixed address, {wrote[0]}, which is the slot only "
                        f"while the save data sits at its starting place (here it was at {sb1:#x})")
        finally:
            g.close()
    g = Std(game, master_lines=lines if "master_works" in t else None)
    try:
        if "master_works" in t:
            g.continue_game()
            ours_repel = ours["repel_forever"]
            a = g.where(ours_repel["tests"][0]); g.write(a, bytes(2))
            g.set_list([tuple(x) for x in ours_repel["raw"]]); g.run(60)
            got = int.from_bytes(g.read(a, 2), "little")
            ok = got == 250
            return ok, ("with it as the master code, a test code ran" if ok else
                        f"with it as the master code, no code ran on {VNAME(GAMES[game]['rev'])}")
        if "wtw" in t:
            grp, num, x, y = t["wtw"]
            for _ in range(3000):
                if g.callback2() == g.p.sym["CB2_MainMenu"] & ~1: break
                g.tap("A", gap=10)
            g.run(60); savegen.point_continue(g, (grp, num, x, y)); g.tap("A", gap=10)
            for _ in range(400):
                if g.in_overworld(): break
                g.run(10)
            g.run(200)
            pos = lambda: tuple(g.read(g.p.gObjectEvents + 0x10, 4)[i] for i in (0, 2))
            before = g.read(g.p.gObjectEvents + 0x10, 4)
            g.tap("UP", hold=16, gap=10); g.tap("UP", hold=16, gap=10); g.run(30)
            control = g.read(g.p.gObjectEvents + 0x10, 4) == before
            put_on(g, lines)
            g.tap("UP", hold=16, gap=10); g.tap("UP", hold=16, gap=10); g.run(30)
            moved = g.read(g.p.gObjectEvents + 0x10, 4) != before
            return control and moved, f"against a wall: without the code the player stayed put ({control}); with it, walked through ({moved})"
        g.continue_in_grass()
        if "no_encounter" in t:                    # the control first: a ROM patch can't be taken off again
            control = g.encounter(steps=600)
            if control is not None: g.run_away()
            put_on(g, lines)
            met = g.encounter(steps=300)
            ok = met is None
            return ok and control is not None, (f"without it, a battle came in tall grass ({control is not None}); "
                                                f"with it, 300 steps brought {'no battle' if ok else 'a battle'}")
        put_on(g, lines)
        met = g.encounter()
        mon = g.read(g.w["enemy"], 100)
        if met is None:
            return False, "no wild battle came in 800 steps of tall grass with it on (without it, one comes within a few dozen)"
        if "species" in t:
            return met == t["species"], f"met species {met}"
        if "level" in t:
            lv = g.level_now()
            return lv == t["level"], f"met a level {lv} Pokémon"
        if "gender" in t:                              # four battles: (Route 101's Pokémon are all half and half)
            seen = []
            for k in range(4):
                if k: g.run_away(); met = g.encounter(); mon = g.read(g.w["enemy"], 100)
                pid = int.from_bytes(mon[:4], "little")
                seen.append("F" if (pid & 0xFF) < 127 else "M")
            return all(x == t["gender"] for x in seen), f"four wild battles, genders {''.join(seen)}"
    finally:
        g.close()

def main(argv):
    only = set(argv)
    out = os.path.join(V.DATA, "harvested.json")
    done = json.load(open(out)) if os.path.exists(out) else {}
    for game, cid, title, lines, src, url, t in HARVEST:
        if only and game not in only and f"{game}:{cid}" not in only:
            continue
        ours = {c["id"]: c for c in json.load(open(os.path.join(V.DATA, f"{game}.json")))["codes"]}
        try:
            ok, how = test_one(game, cid, lines, t, ours)
        except Exception as e:
            ok, how = False, f"test error: {e}"
        rev = GAMES[game]["rev"]
        key = f"{game}:{cid}" if rev == TESTED_REV[game] else f"{game}@{rev}:{cid}"
        done[key] = dict(game=game, rev=rev, id=cid, title=title, lines=lines, source=src, url=url, ok=ok, how=how,
                         when=time.strftime("%Y-%m-%d"))
        print(f"{'PASS' if ok else 'FAIL'} {game} {VNAME(rev)} {title}: {how}", flush=True)
        json.dump(done, open(out, "w"), indent=0)

if __name__ == "__main__":
    main(sys.argv[1:])
