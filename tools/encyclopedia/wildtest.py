#!/usr/bin/env python3
"""wildtest.py GAME [SPECIES...] - test the wild Pokemon modifiers in the real game on the Virtual DUO.

The game is started with the modifier's own master code (hooked inside the routine that makes the wild
Pokemon) through Datel's start-with-codes routine, the save is continued in tall grass, and then for each
species its code goes into the DUO's code list; the player walks until a wild battle starts, the battle's
Pokemon is read, and the player runs away. Results go into site/data/encyclopedia/<game>.results.json."""
import os, sys, json, struct, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import validate as V
import duo_codes as C, duo_events as E, savegen
from games import GAMES, REVISIONS, results_name

WILD = {"rs": dict(hook=0x0803A82A, stack=0x03007D22, enemy=0x030045C0, grass=(0, 16, 5, 15)),
        "e": dict(hook=0x08067BDE, stack=0x03007CF6, enemy=0x02024744, grass=(0, 16, 5, 15)),
        "frlg": dict(hook=0x0803DAE6, stack=0x03007CEE, enemy=0x0202402C, grass=(3, 19, 12, 8))}

HOOK_OVERRIDE = {}          # (a hook to use instead of the revision's own: harvest.py's tests)

def wild_for(game):
    w = dict(WILD[GAMES[game]["family"]])
    w["hook"] = HOOK_OVERRIDE.get(game, REVISIONS[game][GAMES[game]["rev"]]["wild"])
    return w

class WildGame(V.Game):
    def __init__(self, game, **kw):
        self.w = wild_for(game)
        GAMES[game] = dict(GAMES[game], hook=self.w["hook"])     # (launch with the modifier's master code)
        super().__init__(game, **kw)

    def continue_in_grass(self):
        for _ in range(3000):
            if self.callback2() == self.p.sym["CB2_MainMenu"] & ~1: break
            self.tap("A", gap=10)
        self.run(60)
        savegen.point_continue(self, self.w["grass"])
        self.tap("A", gap=10)
        for _ in range(400):
            if self.callback2() == self.p.sym["CB2_Overworld"] & ~1: break
            self.run(10)
        self.run(200)

    # savegen.point_continue wants these
    def sb1(self): return self.block(1)
    def sb2(self): return self.block(2)

    def in_overworld(self): return self.callback2() == self.p.sym["CB2_Overworld"] & ~1

    def level_now(self):
        return self.read(self.w["enemy"] + 0x54, 1)[0]

    def encounter(self, steps=800):
        for i in range(steps):
            self.tap("UP" if i % 2 else "DOWN", hold=16, gap=2)
            if not self.in_overworld():
                break
        else:
            return None
        # read the battle's Pokemon once the game has finished making it
        name = None
        for _ in range(200):
            self.run(4)
            f, problems = E.parse_pk3(self.read(self.w["enemy"], 100))
            if not problems and f.get("species"):
                name = f["species"]
                self.run(30)
                f2, p2 = E.parse_pk3(self.read(self.w["enemy"], 100))
                if not p2 and f2.get("species") == name:
                    break
        return name

    def run_away(self):
        for k in range(25):                      # to the menu (B through the messages), then RUN
            if self.in_overworld():
                self.run(60); return True
            self.tap("B", gap=25); self.tap("B", gap=25)       # (B moves the messages on and backs out of menus)
            self.tap("RIGHT", gap=6); self.tap("DOWN", gap=6); self.tap("A", gap=40)
        for k in range(80):                      # it won't let us go (Arena Trap, Shadow Tag): fight, first move
            if self.in_overworld():
                self.run(60); return True
            self.tap("B", gap=25)
            self.tap("LEFT", gap=6); self.tap("UP", gap=6); self.tap("A", gap=30); self.tap("A", gap=60)
        return self.in_overworld()

def species_list():
    import duo_battle as B
    return [(i, B.species_name(i)) for i in range(1, 412) if B.species_name(i) not in ("?", "")]

def main(argv):
    if argv and argv[0] == "--levels":
        return levels(argv[1:])
    if argv and argv[0] == "--ivs":
        return ivs(argv[1:])
    game, only = argv[0], set(argv[1:])
    fam = GAMES[game]["family"]
    out_path = os.path.join(V.DATA, results_name(game))
    results = json.load(open(out_path)) if os.path.exists(out_path) else {}
    g = WildGame(game)
    w = g.w
    passed = failed = 0
    try:
        g.continue_in_grass()
        for sid, name in species_list():
            cid = f"wild_{sid}"
            if only and str(sid) not in only and name not in only:
                continue
            g.set_list([C.write_code(w["stack"], 1, sid)])
            got = g.encounter()
            ok = got == sid
            passed += ok; failed += not ok
            results[cid] = dict(ok=ok, how="wild battle (Datel's engine, Virtual DUO)", seen=[got], when=time.strftime("%Y-%m-%d"))
            if not ok:
                print(f"  FAIL {name} ({sid}): met {got}", flush=True)
            if got is not None and not g.run_away():
                g.v.screenshot("duo", f"/tmp/wild_stuck_{game}.png")
                print(f"  could not get back to the map after {name}", flush=True); break
        print(f"{game}: wild modifiers {passed} passed, {failed} failed", flush=True)
    finally:
        g.close()
        json.dump(results, open(out_path, "w"), indent=0)



def levels(argv):
    """The wild level modifiers: the level written next to the species (the same routine's next argument)."""
    game, only = argv[0], set(argv[1:])
    out_path = os.path.join(V.DATA, results_name(game))
    results = json.load(open(out_path)) if os.path.exists(out_path) else {}
    g = WildGame(game); w = g.w
    passed = failed = 0
    try:
        g.continue_in_grass()
        for lv in range(1, 101):
            if only and str(lv) not in only:
                continue
            g.set_list([C.write_code(w["stack"] + 2, 0, lv)])
            got = g.encounter()
            seen = g.level_now() if got is not None else None
            ok = seen == lv
            passed += ok; failed += not ok
            results[f"wild_level_{lv}"] = dict(ok=ok, how="wild battle (Datel's engine, Virtual DUO)", seen=[seen], when=time.strftime("%Y-%m-%d"))
            if not ok:
                print(f"  FAIL level {lv}: met level {seen}", flush=True)
            if got is not None and not g.run_away():
                print(f"  could not get back to the map after level {lv}", flush=True); break
        print(f"{game}: level modifiers {passed} passed, {failed} failed", flush=True)
    finally:
        g.close()
        json.dump(results, open(out_path, "w"), indent=0)


def ivs(argv):
    """The wild IV modifiers: CreateBoxMon's fixedIV argument (kept on the stack beside the level: 0-31 gives every
    IV that value, 32 or more random). A pass: the wild Pokemon's six IVs, read from its data, are all that value."""
    game, only = argv[0], set(argv[1:])
    out_path = os.path.join(V.DATA, results_name(game))
    results = json.load(open(out_path)) if os.path.exists(out_path) else {}
    g = WildGame(game); w = g.w
    passed = failed = 0
    try:
        g.continue_in_grass()
        for iv in range(32):
            if only and str(iv) not in only:
                continue
            g.set_list([C.write_code(w["stack"] + 3, 0, iv)])
            got = g.encounter()
            f, problems = E.parse_pk3(g.read(w["enemy"], 100)) if got is not None else ({}, ["no battle"])
            seen = f.get("ivs")
            ok = not problems and seen == [iv] * 6
            passed += ok; failed += not ok
            results[f"wild_iv_{iv}"] = dict(ok=ok, how="wild battle (Datel's engine, Virtual DUO)", seen=[seen], when=time.strftime("%Y-%m-%d"))
            if not ok:
                print(f"  FAIL IVs {iv}: met {seen} {problems}", flush=True)
            if got is not None and not g.run_away():
                print(f"  could not get back to the map after IVs {iv}", flush=True); break
        print(f"{game}: IV modifiers {passed} passed, {failed} failed", flush=True)
    finally:
        g.close()
        json.dump(results, open(out_path, "w"), indent=0)

if __name__ == "__main__":
    main(sys.argv[1:])
