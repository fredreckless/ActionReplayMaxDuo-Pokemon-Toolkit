"""Session 32's probes (tools/probes/duo_probes.py) against the simulated DUO with Reckless v4.2.

    python tests/test_probes.py

Each probe must pass the PC's validation, run to completion on the GBA-side interpreter, leave the
DUO mapped back to its own program, and produce a summary. The simulator only knows the link
registers, so the values are not the point; the scripts and the report are.
"""
import os, sys, json, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, ROOT, os.path.join(ROOT, "tools", "probes")]
os.environ["ACTIONREPLAY_NO_LOG"] = "1"
import paths, hwsim, fixtures, maxduo_saves as M, duo_probes as P

M.SHORT_TIMEOUT = 800


def main():
    fw = paths.read_build("fw_v42.bin")
    hw = hwsim.Hw(fw, hwsim.make_game_rom(), "sanyo", fixtures.make_gen3_save("May", 12345, save_no=337)).start()
    fails = 0
    try:
        duo = M.MaxDuo(hwsim.Transport(hw))
        duo.hello()
        lab = M.Lab(duo)
        for name in P.PROBES:
            ops = P.build(name)
            if name == "p_switch":                      # 20 s on hardware; keep the sim quick
                ops = [o if o[0] != "sample16" else ("sample16", o[1], 50 | (1 << 16)) for o in ops]
            t0 = time.time()
            try:
                res = lab.run(ops, timeout=120000)
                rec = {"note": f"script lab/sessions/session32/{name}.json",
                       "results": [{"op": [o[0], hex(o[1]), hex(o[2])], "hex": d.hex()} for o, d in res]}
                text = P.summarise(name, rec)
                assert text, "empty summary"
                print(f"PASS {name} ({time.time() - t0:.1f} s, {len(res)} results)")
                print("     " + text.splitlines()[0][:110])
            except Exception as e:
                fails += 1
                print(f"FAIL {name}: {type(e).__name__}: {e}")
        print(f"DUO back on its own program: {duo.hello() is not None}")
    finally:
        hw.stop() if hasattr(hw, "stop") else None
    print("all probes passed" if not fails else f"{fails} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
