#!/usr/bin/env python3
"""fieldtest.py GAME - the codes that patch the game's program (walk through walls), tested by what they do
in the field, on the revision being tested (ENCYC_REV_<GAME>): each one for that revision's program. The test
stands the player below a wall: without the code they can't step up; with it, they do."""
import os, sys, json, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import validate as V, harvest as H
from games import GAMES, REVISIONS, WALL, results_name

def main(argv):
    game = argv[0]
    rev = GAMES[game]["rev"]
    data = json.load(open(os.path.join(V.DATA, f"{game}.json")))
    ours = {c["id"]: c for c in data["codes"]}
    out = os.path.join(V.DATA, results_name(game))
    results = json.load(open(out)) if os.path.exists(out) else {}
    for c in data["codes"]:
        t = c["tests"][0] if c["tests"] else {}
        if t.get("patch") != "wtw":
            continue
        if t["addr"] != REVISIONS[game][rev]["wtw"]:
            continue                                 # (another version's patch)
        ok, how = H.test_one(game, c["id"], c["encrypted"], dict(wtw=WALL[GAMES[game]["family"]]), ours)
        results[c["id"]] = dict(ok=ok, how=f"in the field: {how} (Datel's engine, Virtual DUO)", when=time.strftime("%Y-%m-%d"))
        print(f"{'PASS' if ok else 'FAIL'} {game} v1.{rev} {c['id']}: {how}", flush=True)
    battles(game, data, results)
    json.dump(results, open(out, "w"), indent=0)

def battles(game, data, results):
    """Battle codes: in a wild battle (the game's usual master code), the battler's data in gBattleMons."""
    todo = [c for c in data["codes"] if c["tests"] and "battle" in c["tests"][0]]
    if not todo:
        return
    bm = V.FAMILY[GAMES[game]["family"]]["battle_mons"]
    g = H.Std(game)
    try:
        g.continue_in_grass()
        for c in todo:
            t = c["tests"][0]
            g.set_list([tuple(x) for x in c["raw"]]); g.run(10)
            met = g.encounter()
            g.run(300)                                    # (into the battle, past its opening)
            got = int.from_bytes(g.read(bm + t["battle"], t["size"]), "little") if met is not None else None
            ok = got == t["value"]
            results[c["id"]] = dict(ok=ok, how="in a wild battle, the battler's data (Datel's engine, Virtual DUO)",
                                    seen=[got], when=time.strftime("%Y-%m-%d"))
            print(f"{'PASS' if ok else 'FAIL'} {game} {c['id']}: {got if got is None else hex(got)}", flush=True)
            g.set_list([])
            if met is not None and not g.run_away():
                print("  could not get back to the map", flush=True); break
    finally:
        g.close()

if __name__ == "__main__":
    main(sys.argv[1:])
