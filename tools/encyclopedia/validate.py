#!/usr/bin/env python3
"""validate.py GAME [ID...] - run the encyclopedia's codes in the real game on the Virtual DUO and check each.

The game is started once with the master code through Datel's own start-with-codes routine, the save is
continued, and then each code in turn is put into the DUO's code list (the 8 KB block Datel's engine reads
every frame), the game runs on, and the code's effect is read from memory. The block is then cleared and the
memory put back, so each code is tested alone. Results: site/data/encyclopedia/<game>.results.json.
Paths (your own ROMs and saves) come from ENCYC_ROM_<GAME>, ENCYC_SAV_<GAME> and VDUO_FW."""
import os, sys, json, struct, threading, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools", "codes"), os.path.join(ROOT, "virtual", "runner"),
                os.path.join(ROOT, "virtual", "savegen"), HERE]
os.environ.setdefault("VDUO_PAUSED", "1")
os.environ.setdefault("ACTIONREPLAY_NO_LOG", "1")
import maxduo_saves as M, duo_codes as C, savegen, profiles
from vduo import Runner
from games import GAMES, FAMILY

BLOCK_LIST = 0x20000 + 0x9C0                     # the code list in the DUO's flash (docs/AR_ENGINE.md)
DATA = os.path.join(ROOT, "site", "data", "encyclopedia")

def path(kind, game):
    v = os.environ.get(f"ENCYC_{kind}_{game.upper()}")
    if not v:
        raise SystemExit(f"set ENCYC_{kind}_{game.upper()} to your {GAMES[game]['title']} {kind.lower()}")
    return v

class Game:
    def __init__(self, game, log=print):
        self.game, self.log = game, log
        g = GAMES[game]; self.f = FAMILY[g["family"]]
        rom, sav = path("ROM", game), path("SAV", game)
        tmp = f"/tmp/encyc_{game}_{os.getpid()}.sav"
        open(tmp, "wb").write(open(sav, "rb").read())
        self.p = profiles.for_rom(rom)
        self.v = Runner(duo_fw=os.environ["VDUO_FW"], slot=rom, slot_save=tmp,
                        slot_type=os.environ.get("ENCYC_SAVETYPE", "sanyo"), wait_for_hello=True)
        threading.Thread(target=lambda: [None for _ in self.v.p.stderr], daemon=True).start()
        self.master = (0xC4000000 | (g["hook"] & 0x1FFFFFF), C.MASTER_VALUE)
        listing = f"/tmp/encyc_{game}_{os.getpid()}.txt"
        open(listing, "w").write("%08X %08X\n" % C.encrypt_pair(*self.master))
        t = M.VirtualTransport(f"127.0.0.1:{self.v.usb_port}")
        res = {}
        def go():
            try:
                with open(os.devnull, "w") as quiet:
                    old, sys.stdout = sys.stdout, quiet
                    try:
                        res["ok"] = C.main(["launch", listing, "--write-block", "--yes"], t)
                    finally:
                        sys.stdout = old
            except BaseException as e:
                res["err"] = repr(e)
        th = threading.Thread(target=go, daemon=True); th.start()
        time.sleep(1.0); self.v.power_on()
        n = 0
        while th.is_alive() and n < 8000:
            self.v.run_frames("duo", 20); n += 20
        if "err" in res or th.is_alive():
            raise RuntimeError(f"the launch failed: {res.get('err', 'timeout')}")

    def run(self, n): self.v.run_frames("duo", n)
    def read(self, a, n): return self.v.read("duo", a, n)
    def write(self, a, d): self.v.write("duo", a, d)
    def u32(self, a): return struct.unpack("<I", self.read(a, 4))[0]
    def tap(self, *k, hold=3, gap=8):
        self.v.keys("duo", *k); self.run(hold); self.v.keys("duo"); self.run(gap)
    def callback2(self): return self.u32(self.p.gMain + 4) & ~1

    def continue_game(self):
        for _ in range(3000):
            if self.callback2() == self.p.sym["CB2_MainMenu"] & ~1: break
            self.tap("A", gap=10)
        self.run(60); self.tap("A", gap=10)
        for _ in range(300):
            if self.callback2() == self.p.sym["CB2_Overworld"] & ~1: break
            self.run(10)
        self.run(120)

    def block(self, n):
        f = self.f
        if f["sb1"]:
            return f["sb1"] if n == 1 else f["sb2"]
        return self.u32(f["sb1_ptr"] if n == 1 else f["sb2_ptr"])

    def where(self, t):
        return t["abs"] if "abs" in t else self.block(t["block"]) + t["off"]

    def set_list(self, lines):
        data = b"".join(struct.pack("<II", a, v) for a, v in [self.master] + list(lines) + [(0, 0), (0, 0)])
        self.v.cmd(f"flashpoke duo {BLOCK_LIST:#x} {data.hex()}")

    def test(self, code):
        tests = code["tests"]
        # each test's place, what's there now (to put back), and a known starting state
        spots = [(self.where(t), t) for t in tests]
        before = [self.read(a, t["size"]) for a, t in spots]
        for a, t in spots:
            if "mask" in t:                      # a bit to set: start from it clear, its neighbours set
                self.write(a, bytes([0xFF & ~t["mask"]]))
            else:
                self.write(a, bytes(t["size"]))
        self.set_list([tuple(x) for x in code["raw"]])
        self.run(2 * ((len(code["raw"]) + 4) // 4) + 30)
        ok, seen = True, []
        for a, t in [(self.where(t), t) for t in tests]:
            got = self.read(a, t["size"])
            val = int.from_bytes(got, "little")
            want = 0xFF if "mask" in t else t["value"]
            seen.append(val)
            ok &= val == want
        self.set_list([])
        self.run(4)
        for (a, t), b in zip(spots, before):
            self.write(a, b)
        return ok, seen

    def close(self): self.v.close()

def main(argv):
    game, only = argv[0], set(argv[1:])
    data = json.load(open(os.path.join(DATA, f"{game}.json")))
    out_path = os.path.join(DATA, f"{game}.results.json")
    results = json.load(open(out_path)) if os.path.exists(out_path) else {}
    g = Game(game)
    try:
        g.continue_game()
        sb1 = g.block(1)
        print(f"{game}: in the game, save block 1 at {sb1:#x}", flush=True)
        # a control: with no code in the list, nothing may change (so a pass means the code did it)
        probe = sb1 + FAMILY[GAMES[game]["family"]]["pc_items"]
        keep = g.read(probe, 4); g.write(probe, bytes(4)); g.set_list([]); g.run(40)
        if g.read(probe, 4) != bytes(4):
            raise SystemExit("control failed: memory changed with no code in the list")
        g.write(probe, keep)
        passed = failed = 0
        for code in data["codes"]:
            if only and code["id"] not in only:
                continue
            enc_ok = all(C.decrypt_pair(*[int(x, 16) for x in e.split()]) == tuple(r)
                         for e, r in zip(code["encrypted"], code["raw"]))
            if code["tests"] and ("wild" in code["tests"][0] or "wild_level" in code["tests"][0]):
                continue                                  # (wildtest.py tests these in a real wild battle)
            if not code["tests"]:
                results[code["id"]] = dict(ok=enc_ok, how="encryption round trip only", when=time.strftime("%Y-%m-%d"))
                continue
            ok, seen = g.test(code)
            ok = ok and enc_ok
            passed += ok; failed += not ok
            results[code["id"]] = dict(ok=ok, how="memory (Datel's engine, Virtual DUO)", seen=seen, when=time.strftime("%Y-%m-%d"))
            if not ok:
                print(f"  FAIL {code['id']}: {code['title']} -> {seen}", flush=True)
        print(f"{game}: {passed} passed, {failed} failed", flush=True)
    finally:
        g.close()
        json.dump(results, open(out_path, "w"), indent=0)

if __name__ == "__main__":
    main(sys.argv[1:])
