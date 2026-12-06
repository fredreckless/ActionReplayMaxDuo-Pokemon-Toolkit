"""lobby.py - rehearsal: the Pokemon Centre lobby (lobby.py at the top of the toolkit) trades with English Ruby.

    python3 lobby.py --lobby lobby.mb --elf lobby.elf --rom RUBY.gba --sav RUBY.sav --duo-flash duo_flash.bin \
        [--rounds A,B,A] [--duo-player 0|1] [--out DIR]

Build the lobby first with `python lobby.py --pk3 ... --logo-from RUBY.gba --elf lobby.elf`. In the Virtual DUO
the lobby runs on the DUO's GBA, started from its slot as a cartridge would be (the image copies itself to
0x02000000, where a multiboot start puts it), and Ruby on the partner GBA, its save in memory only. Each
round: the lobby's player talks to the clerk and offers its first Pokemon; Ruby continues in front of Oldale's
Trade Center attendant, links, sits, offers its first Pokemon and says yes; the lobby's player answers (A: yes,
B: no); Ruby then cancels and both leave. Passes when every round ends with the link closed (state 19) and
the lobby holds what was traded. (The DUO's GBA's screenshots look washed out in the Virtual DUO; a GBA
started by multiboot, or the lobby as the partner, shows the colours as they are.)"""
import sys, os, struct, subprocess, threading, time
TK = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for p in ("", "/tools/encyclopedia", "/virtual/runner", "/virtual/savegen"): sys.path.insert(0, TK + p)
import argparse
import vduo, savegen, profiles, duo_codes as C, maxduo_saves as M
ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
for a in ("--lobby", "--elf", "--rom", "--sav", "--duo-flash"): ap.add_argument(a, required=True)
ap.add_argument("--rounds", default="A", help="the lobby player's answer each round: A (yes) or B (no)")
ap.add_argument("--duo-player", type=int, default=1, help="1: Ruby is the master (0: the lobby is)")
ap.add_argument("--out", default="lobby_rehearsal")
args = ap.parse_args()
MB, ELF, ROUNDS, DUO_PLAYER, OUT = args.lobby, args.elf, args.rounds.split(","), args.duo_player, args.out
os.makedirs(OUT, exist_ok=True)
sym = {p[2]: int(p[0], 16) for p in (l.split() for l in subprocess.run([os.environ.get("LLVM_NM", "llvm-nm"), ELF], capture_output=True, text=True).stdout.splitlines()) if len(p) == 3}
img = open(MB, "rb").read(); slot = os.path.join(OUT, "lobby_as_cartridge.gba"); open(slot, "wb").write(img + bytes(64))
hook = 0x08000000 + len(img) + 16                      # (padding the lobby never runs: Datel needs some hook)
sav = os.path.join(OUT, "ruby_in_memory.sav"); open(sav, "wb").write(open(args.sav, "rb").read())   # (a copy: vduo never writes it)
v = vduo.Runner(duo_fw=args.duo_flash, slot=slot, partner=args.rom,
                partner_save=sav, duo_player=DUO_PLAYER, wait_for_hello=True)
threading.Thread(target=lambda: [None for _ in v.p.stderr], daemon=True).start()
p = profiles.for_rom(args.rom)
listing = os.path.join(OUT, "master_code.txt"); open(listing, "w").write("%08X %08X\n" % C.encrypt_pair(0xC4000000 | (hook & 0x1FFFFFF), C.MASTER_VALUE))
res = {}
def go():
    with open(os.devnull, "w") as q:
        old, sys.stdout = sys.stdout, q
        try: res["ok"] = C.main(["launch", listing, "--write-block", "--yes"], M.VirtualTransport(f"127.0.0.1:{v.usb_port}"))
        except BaseException as e: res["err"] = repr(e)
        finally: sys.stdout = old
th = threading.Thread(target=go, daemon=True); th.start(); time.sleep(1.0); v.power_on()
n = 0
while th.is_alive() and n < 8000: v.run_frames("duo", 20); n += 20
assert not th.is_alive() and "err" not in res, res
k = [0]
def shot(tag):
    k[0] += 1
    v.screenshot("partner", f"{OUT}/{k[0]:02d}_{tag}_ruby.png"); v.screenshot("duo", f"{OUT}/{k[0]:02d}_{tag}_lobby.png")
def run(n): v.run_frames("partner", n)
def lob(name, n=4): return int.from_bytes(v.read("duo", sym[name], n), "little")
def lpress(key, then=14): v.keys("duo", key); run(4); v.keys("duo"); run(then)
# the way to the Trade Center's clerk: the lobby's own room (one map), or the real Pokemon Centre read from
# a ROM (two maps: round the gentleman, up the stairs, to the middle counter)
pk = sym["__image_end"] - 0x02000000
TWO_FLOORS = struct.unpack_from("<I", img, pk + 36)[0] > 1
ROUTE = (["DOWN"] + ["LEFT"] * 6 + ["DOWN"] + ["DOWN"] + ["RIGHT"] * 6 + ["UP", "UP"]) if TWO_FLOORS else (["RIGHT"] * 5 + ["UP"] * 3)
def rpress(key, then=20, hold=6): v.keys("partner", key); run(hold); v.keys("partner"); run(then)
class G:                                    # what savegen.point_continue wants, on the partner
    def read(self, a, n): return v.read("partner", a, n)
    def write(self, a, d): v.write("partner", a, d)
    def sb1(self): return p.gSaveBlock1 if hasattr(p, "gSaveBlock1") else 0x02025734
    def sb2(self): return p.gSaveBlock2 if hasattr(p, "gSaveBlock2") else 0x02024EA4
cb2 = lambda: struct.unpack("<I", v.read("partner", p.gMain + 4, 4))[0] & ~1
try:
    run(60); shot("start")
    print("lobby running:", v.read("duo", 0x02000000, 4).hex(), "state", lob("state"), flush=True)
    for _ in range(3000):
        if cb2() == p.sym["CB2_MainMenu"] & ~1: break
        rpress("A", 10, 3)
    run(60); savegen.point_continue(G(), (2, 3, 7, 4)); rpress("A", 10, 3)
    for _ in range(400):
        if cb2() == p.sym["CB2_Overworld"] & ~1: break
        run(10)
    run(200); rpress("UP", 30, 3)
    for rnd, ANSWER in enumerate(ROUNDS):
        print('--- round', rnd + 1, 'answer', ANSWER, flush=True)
        if rnd > 0:
            def ppos():                                         # (the player outside a link room: local id 0xFF)
                t = v.read("partner", p.gObjectEvents, 16 * 0x24)
                for i in range(16):
                    if t[i*0x24] & 1 and t[i*0x24+8] == 0xFF: return struct.unpack_from("<hh", t, i*0x24+0x10)
            for _ in range(20):                                 # back to the Trade Center's attendant: (7,4) + 7
                c = ppos()
                if c == (14, 11): break
                d = "LEFT" if c[0] > 14 else "RIGHT" if c[0] < 14 else "UP" if c[1] > 11 else "DOWN"
                rpress(d, 20, 10)
            rpress("UP", 20, 3)
            print("Ruby's player back at", ppos(), flush=True)
        if rnd == 0:
            lpress("A", 30)
            for key in ROUTE: lpress(key)
        lpress("A", 40); lpress("A", 40); shot("clerk")
        lpress("A", 40); shot("waiting")
        for i in range(80):
            rpress("A", 18, 12)
            if lob("state") >= 2:
                print("linked after", i + 1, "presses; the lobby is", "master" if lob("is_master") else "slave", flush=True); break
        else:
            shot("nolink"); raise SystemExit("no link")
        run(500); shot("room")
        me = 1 if lob("is_master") else 0                      # Ruby's link player number
        for _ in range(60):                                    # Ruby's own player: the one that comes in at the door
            t = v.read("partner", p.gObjectEvents, 16 * 0x24)
            at_door = [i for i in range(16) if t[i*0x24] & 1 and struct.unpack_from("<hh", t, i*0x24+0x10)[1] == 15]
            if at_door: break
            run(20)
        else:
            shot("no_door"); raise SystemExit("Ruby's player never came in at the door")
        mine = at_door[0]
        def pos():                                             # Ruby's own player: the one that came in at the door
            return struct.unpack_from("<hh", v.read("partner", p.gObjectEvents + mine * 0x24 + 0x10, 4))
        def to(x, y):
            for _ in range(30):
                c = pos()
                if c == (x, y): return
                d = "LEFT" if c[0] > x else "RIGHT" if c[0] < x else "UP" if c[1] > y else "DOWN"
                v.keys("partner", d)
                for _ in range(30):
                    run(2)
                    if pos() != c: break
                v.keys("partner"); run(20)
            raise SystemExit(f"stuck at {pos()} going to {(x, y)}")
        print("Ruby's player", me, "at", pos(), flush=True)
        t = v.read("partner", p.gObjectEvents, 16 * 0x24)
        print("objects", [(i, t[i*0x24+8], struct.unpack_from("<hh", t, i*0x24+0x10)) for i in range(16) if t[i*0x24] & 1],
              "avatar", v.read("partner", 0x0202E858, 8).hex(), flush=True)
        seat = (11, 12) if me == 0 else (14, 12)
        to(pos()[0], 13); to(seat[0], 13); to(*seat)
        for _ in range(60):
            if lob("state") >= 6: break
            run(30)
        run(700); shot("tradescreen")
        print("lobby state", lob("state"), flush=True)
        for key in ["A", "DOWN", "A"]: rpress(key, 60)          # Ruby offers its first Pokemon: A, TRADE
        run(200)
        rpress("A", 120)                                         # Ruby: "Is this trade okay?" YES
        for _ in range(80):                                      # the lobby asks its player
            run(20)
            if (not lob("is_master") and lob("have_partner_pick") & 0xFF) or lob("master_wait_yes"): break
        run(30); shot("asked")
        print("lobby state", lob("state"), "their pick", lob("partner_pick") & 0xFF, flush=True)
        lpress(ANSWER, 30); shot("answered")
        for _ in range(100):
            run(60)
            if lob("traded"): break
        run(300); shot("traded")
        print("lobby state", lob("state"), "traded", lob("traded"), flush=True)
        run(1500)
        if ANSWER == "B": rpress("A", 150)                  # (Ruby: "The trade has been canceled.")
        shot("menu_again")
        # CANCEL: from the first slot, down the left column past slot 5
        # CANCEL (pokeruby trade.c gTradeNextSelectedMonTable): from slot 1, RIGHT x3 to the partner's second,
        # then DOWN; then A, and A again for the messages
        for key, w in (("RIGHT", 30), ("RIGHT", 30), ("RIGHT", 30), ("DOWN", 30), ("A", 120), ("A", 300)): rpress(key, w)
        shot("cancel")
        run(600)
        for _ in range(10): rpress("A", 60)
        for _ in range(60):
            if lob("state") >= 19: break
            run(60)
        run(200); shot("after")
        lpress("A", 40)                                          # (the lobby's message after the visit)
        print("lobby state", lob("state"), "traded", lob("traded"), flush=True)
    lpress("START", 40); shot("team")
    party = v.read("duo", sym["blob_words"] + 16, 600)
    print("lobby team:", [bytes(party[100*i+8:100*i+18]).hex() for i in range(3)], flush=True)
    print("PASS" if lob("state") == 19 else "FAIL: the last visit didn't end with the link closed", flush=True)
finally:
    v.close()
