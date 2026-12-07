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
ap.add_argument("--base-check", nargs="*", default=[], help="(the Record Corner) the .sb3 files the lobby was built with: they must reach Ruby")
ap.add_argument("--room", choices=("trade", "record", "single", "double"), default="trade",
                help="the Trade Center (default), the Record Corner, or the Colosseum (a single or double battle)")
ap.add_argument("--as-multiboot", action="store_true",
                help="start the lobby as a multiboot send leaves it: copied to 0x02000000 and started at 0x020000C0 "
                     "(a few instructions at the end of the cartridge image do what the BIOS does), not from the slot")
ap.add_argument("--minutes", type=float, default=20, help="(the Colosseum) how long the battle may take")
ap.add_argument("--story", action="store_true", help="let the storm's story run (its messages wait for A)")
ap.add_argument("--sent", action="store_true",
                help="as on hardware: the lobby sent to a GBA with no cartridge by the DUO's multiboot (duo_events.py "
                     "multiboot, the DUO's firmware/programs/mbsend.c and both BIOS halves, virtual/mgba/multiboot_bios.c), "
                     "then Ruby started from the DUO's slot (the DUO's GBA, the cable's master end)")
args = ap.parse_args()
MB, ELF, ROUNDS, DUO_PLAYER, OUT = args.lobby, args.elf, args.rounds.split(","), args.duo_player, args.out
LOB, RUBY = ("partner", "duo") if args.sent else ("duo", "partner")    # (which GBA each runs on)
ROOM = args.room
SECRET_POWER_FLAG = 0x60          # pokeruby include/constants/flags.h FLAG_RECEIVED_SECRET_POWER
BASES = args.base_check
os.makedirs(OUT, exist_ok=True)
_nm = subprocess.run([os.environ.get("LLVM_NM", "llvm-nm"), ELF], capture_output=True, text=True).stdout.splitlines()
sym_all = [(p[2], int(p[0], 16)) for p in (l.split() for l in _nm) if len(p) == 3]
sym = {}
for _n, _a in sym_all: sym.setdefault(_n, _a)
sent = open(MB, "rb").read()
img = sent
if sent[0xDC:0xE0] == b"PACK":                 # packed for sending (lobby_unpack.s): the program inside, for its pack
    import zlib
    at, n = struct.unpack_from("<II", sent, 0xD4)
    img = zlib.decompressobj(-15).decompress(sent[at:at + n])
    print("packed for sending:", len(sent), "bytes; the program", len(img), flush=True)
cart = bytearray(sent)
if args.as_multiboot:
    # what the BIOS does after a multiboot transfer: the file to 0x02000000, then a jump to 0x020000C0
    import tempfile
    cart += bytes(-len(cart) % 4)
    launch_at = len(cart)
    with tempfile.TemporaryDirectory() as w:
        open(w + "/l.s", "w").write(".arm\nmov r0,#0x08000000\nmov r1,#0x02000000\nldr r2,[r0,#0xC8]\nadd r2,r1,r2\n"
                                     "1: ldr r3,[r0],#4\nstr r3,[r1],#4\ncmp r1,r2\nblo 1b\nmov r0,#0x02000000\n"
                                     "add r0,r0,#0xC0\nbx r0\n")
        subprocess.run(["clang", "--target=armv4t-none-eabi", "-c", w + "/l.s", "-o", w + "/l.o"], check=True)
        subprocess.run(["llvm-objcopy", "-O", "binary", "-j", ".text", w + "/l.o", w + "/l.bin"], check=True)
        cart += open(w + "/l.bin", "rb").read()
    struct.pack_into("<I", cart, 0, 0xEA000000 | ((launch_at - 8) >> 2))
if args.sent:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from ruby import Tool
    sav = os.path.join(OUT, "ruby_in_memory.sav"); open(sav, "wb").write(open(args.sav, "rb").read())
    os.environ["VDUO_GAME_SAVES"] = "1"       # (Ruby saves before every link: its Flash, through the DUO)
    v = vduo.Runner(duo_fw=args.duo_flash, slot=args.rom, slot_save=sav, slot_type="sanyo", partner="none",
                    duo_player=0, wait_for_hello=True)
    threading.Thread(target=lambda: [None for _ in v.p.stderr], daemon=True).start()
    p = profiles.for_rom(args.rom)
    tool = Tool(v, ["multiboot", os.path.abspath(MB), "--send", "--seconds", "900"], log=os.path.join(OUT, "send.log"), cwd=OUT)
    t0 = time.time()
    while tool.p.poll() is None and time.time() - t0 < 1500: v.run_frames(LOB, 30)
    print("\n".join(l for l in tool.lines if l.strip().startswith(("[", "Loaded", "Done", "The transfer", "Nothing"))), flush=True)
    if not tool.saw("Done: the program went across"):
        v.screenshot(LOB, f"{OUT}/not_sent.png"); raise SystemExit("FAIL: the multiboot send didn't finish")
    print("sent; the lobby running:", v.read(LOB, 0x02000000, 4).hex(), flush=True)
    # Ruby from the DUO's slot, as you'd start it from the DUO's menu: Datel's start-with-codes routine with
    # only the master code (codes/ruby_sapphire_novel.txt: hook 0x08000430, every English version)
    listing = os.path.join(OUT, "master_code.txt"); open(listing, "w").write("DE00AAFD 2EBD05D0\n")
    res = {}
    def go():
        with open(os.devnull, "w") as q:
            old, sys.stdout = sys.stdout, q
            try: res["ok"] = C.main(["launch", listing, "--write-block", "--yes"], M.VirtualTransport(f"127.0.0.1:{v.usb_port}"))
            except BaseException as e: res["err"] = repr(e)
            finally: sys.stdout = old
    th = threading.Thread(target=go, daemon=True); th.start()
    n = 0
    while th.is_alive() and n < 8000: v.run_frames(RUBY, 20); n += 20
    assert not th.is_alive() and "err" not in res, res
else:
    slot = os.path.join(OUT, "lobby_as_cartridge.gba"); open(slot, "wb").write(bytes(cart) + bytes(64))
    hook = 0x08000000 + len(cart) + 16                      # (padding the lobby never runs: Datel needs some hook)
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
    while th.is_alive() and n < 8000: v.run_frames(LOB, 20); n += 20
    assert not th.is_alive() and "err" not in res, res
k = [0]
def shot(tag):
    k[0] += 1
    v.screenshot(RUBY, f"{OUT}/{k[0]:02d}_{tag}_ruby.png"); v.screenshot(LOB, f"{OUT}/{k[0]:02d}_{tag}_lobby.png")
    if os.environ.get("LOBBY_DUMP") == tag:            # (both GBAs' video memory at that moment, to compare)
        for who, name in ((RUBY, "ruby"), (LOB, "lobby")):
            open(f"{OUT}/{tag}_{name}.vram", "wb").write(v.read(who, 0x04000000, 0x60) + v.read(who, 0x05000000, 0x400)
                                                        + v.read(who, 0x06000000, 0x18000) + v.read(who, 0x07000000, 0x400))
def run(n): v.run_frames(RUBY, n)
MIXSYM = {}
def lob(name, n=4, unit="lobby"):
    """A variable of the lobby's: its own (lobby.c and trade.c) or the Record Corner's (mix.c, linked after
    lobby.c: a second set of the same names, at the higher addresses)."""
    if unit in ("mix", "colo"):                 # (the Colosseum's, colosseum.c, linked last: the highest of all)
        if (unit, name) not in MIXSYM:
            have = sorted(a for nm, a in sym_all if nm == name)
            MIXSYM[(unit, name)] = have[-1] if unit == "colo" or len(have) < 3 else have[1]
        return int.from_bytes(v.read(LOB, MIXSYM[(unit, name)], n), "little")
    return int.from_bytes(v.read(LOB, sym[name], n), "little")
def lpress(key, then=14): v.keys(LOB, key); run(4); v.keys(LOB); run(then)
def until_waiting(most=20):                 # A through the attendant's words (the game's, in boxes) to "Please wait."
    for _ in range(most):
        if lob("lobby_phase"): return
        lpress("A", 40)
    shot("never_waiting"); raise SystemExit("the lobby never got to \"Please wait.\"")
# the way to the Trade Center's clerk: the lobby's own room (one map), or the real Pokemon Centre read from
# a ROM (two maps: round the gentleman, up the stairs, to the middle counter)
pk = sym["__image_end"] - 0x02000000
TWO_FLOORS = struct.unpack_from("<I", img, pk + 36)[0] > 1
COLO_ROOM = ROOM in ("single", "double")
ACROSS = 9 if ROOM == "record" else 3 if COLO_ROOM else 6   # (upstairs: the attendants at x 4 Colosseum, 7 Trade Center, 10 Record Corner)
UPSTAIRS = ["RIGHT"] * ACROSS + ["UP", "UP"]
if ROOM == "record":                        # (Mossdeep's visitor upstairs stands at (10, 6): round him)
    UPSTAIRS = ["RIGHT"] * (ACROSS - 1) + ["UP", "RIGHT", "UP"]
ROUTE = (["DOWN"] + ["LEFT"] * 6 + ["DOWN"] + ["DOWN"] + UPSTAIRS) if TWO_FLOORS else (["RIGHT"] * 5 + ["UP"] * 3)
def rpress(key, then=20, hold=6): v.keys(RUBY, key); run(hold); v.keys(RUBY); run(then)
class G:                                    # what savegen.point_continue wants, on the partner
    def read(self, a, n): return v.read(RUBY, a, n)
    def write(self, a, d): v.write(RUBY, a, d)
    def sb1(self): return p.gSaveBlock1 if hasattr(p, "gSaveBlock1") else 0x02025734
    def sb2(self): return p.gSaveBlock2 if hasattr(p, "gSaveBlock2") else 0x02024EA4
cb2 = lambda: struct.unpack("<I", v.read(RUBY, p.gMain + 4, 4))[0] & ~1
def ruby_pos():                             # Ruby's own player, as the game keeps it (SaveBlock1.pos), + 7
    x, y = struct.unpack("<hh", v.read(RUBY, G().sb1(), 4))
    return (x + 7, y + 7)
try:
    run(60); shot("start")
    print("lobby running:", v.read(LOB, 0x02000000, 4).hex(), "state", lob("state"), flush=True)
    if "story_done" in sym and not args.story:   # (the storm's turns hold for a key: a long rehearsal would walk
        v.write(LOB, sym["story_done"], struct.pack("<I", 0x80))   # into one, so they're held back unless --story)
    for _ in range(3000):
        if cb2() == p.sym["CB2_MainMenu"] & ~1: break
        rpress("A", 10, 3)
    run(60); savegen.point_continue(G(), (2, 3, 10 if ROOM == "record" else 4 if COLO_ROOM else 7, 4)); rpress("A", 10, 3)
    for _ in range(400):
        if cb2() == p.sym["CB2_Overworld"] & ~1: break
        run(10)
    run(200); rpress("UP", 30, 3)
    if COLO_ROOM:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import ruby as R; R.set_game(args.rom); R.GAME = RUBY
        lpress("A", 30); lpress("A", 30)                       # (the storm, then the CABLE CLUB)
        for key in ROUTE: lpress(key)
        lpress("A", 40)                                         # talk
        if not TWO_FLOORS: lpress("DOWN", 20); lpress("DOWN", 20); lpress("A", 40)   # (the own clerk: COLOSSEUM)
        shot("colo_clerk")
        until_waiting()
        shot("colo_waiting")
        # Ruby (cable_club.inc 1A3EBC): BATTLE / CANCEL / INFO; the save; then SINGLE / DOUBLE / MULTI. A
        # until each menu (Task_HandleMultichoiceInput among gTasks) is up: closed loop, whatever the timing
        GTASKS, MENU_TASK = 0x03004B20, p.sym["Task_HandleMultichoiceInput"] & ~1
        def menu_up():
            t = v.read(RUBY, GTASKS, 16 * 0x28)
            return any(t[i * 0x28 + 4] and struct.unpack_from("<I", t, i * 0x28)[0] & ~1 == MENU_TASK for i in range(16))
        for menu in range(2):
            for _ in range(200):
                if menu_up(): break
                rpress("A", 20)
            else:
                shot("no_menu"); raise SystemExit("Ruby's menu never came up")
            run(30)
            if menu == 1 and ROOM == "double": rpress("DOWN", 20)
            if menu == 0:
                rpress("A", 40)
                for _ in range(100):                            # (the first menu gone before looking again)
                    if not menu_up(): break
                    run(10)
        shot("colo_mode")
        for i in range(80):
            v.keys(RUBY, "A"); run(12); v.keys(RUBY); run(18)
            if lob("state", 4, "colo") >= 2:
                print("linked after", i + 1, "taps; the lobby is", "master" if lob("is_master", 4, "colo") else "slave", flush=True); break
        else:
            shot("nolink"); raise SystemExit("no link")
        for _ in range(200):                                    # (on into the Colosseum: in at its door)
            if ruby_pos() in ((13, 15), (14, 15)) and cb2() == p.sym["CB2_Overworld"] & ~1: break
            v.keys(RUBY, "A"); run(12); v.keys(RUBY); run(18)
        else:
            shot("not_in"); raise SystemExit("Ruby never came into the Colosseum")
        run(300); shot("colosseum")
        me = 1 if lob("is_master", 4, "colo") else 0
        spot = (3, 5) if me == 0 else (10, 5)                  # (a two-player double battle: the same room)
        spot = (spot[0] + 7, spot[1] + 7); door_y = 15
        def to(x, y):                                           # (by the game's own SaveBlock1.pos: closed loop)
            for _ in range(30):
                c = ruby_pos()
                if c == (x, y): return
                d = "LEFT" if c[0] > x else "RIGHT" if c[0] < x else "UP" if c[1] > y else "DOWN"
                v.keys(RUBY, d)
                for _ in range(30):
                    run(2)
                    if ruby_pos() != c: break
                v.keys(RUBY); run(20)
            shot("stuck"); raise SystemExit(f"stuck at {ruby_pos()} going to {(x, y)}")
        print("Ruby's player", me, "at", ruby_pos(), "going to", spot, flush=True)
        to(ruby_pos()[0], door_y - 1); to(spot[0], door_y - 1); to(*spot)
        shot("on_spot")
        end = time.monotonic() + args.minutes * 60
        presses = asks = 0
        while lob("colo_active"):
            if time.monotonic() > end:
                shot("timed_out"); raise SystemExit("the battle didn't end in time")
            asking = lob("colo_asking")
            if asking:                                          # the lobby's player: FIGHT, the first move
                asks += 1                                       # (the party pick starts on one that can go)
                if asks in (1, 2, 3, 8, 40, 120): shot(f"lobby_asks_{asks}")
                lpress("A", 20)
                continue
            if cb2() == p.sym["CB2_Overworld"] & ~1 and lob("colo_st") >= 10:
                rpress("A", 40)                                 # (Ruby back in the room: the lobby walks out)
            else:
                R.battle_press(v)
            presses += 1
            if presses % 150 == 0: shot("battle")
        run(100); shot("result")
        outcome, cmds, bad = lob("outcome", 4, "colo"), lob("commands", 4, "colo"), lob("bad_checksums", 4, "colo")
        print("lobby (Colosseum) state", lob("state", 4, "colo"), "; doubles", lob("doubles", 4, "colo"),
              "; commands", cmds, "; outcome", outcome, "; bad checksums", bad, "; lobby choices", asks, flush=True)
        lpress("A", 40); shot("after")
        ok = lob("state", 4, "colo") == 13 and outcome in (1, 2, 3) and bad == 0 and asks > 0
        print("PASS" if ok else "FAIL: the battle didn't play to the end and close", flush=True)
        v.close(); sys.exit(0 if ok else 1)
    if ROOM == "record":
        # Ruby files bases it receives only once it has Secret Power (pokeruby ReceiveSecretBasesData):
        # give this save, in memory only, the flag (FLAG_RECEIVED_SECRET_POWER), so our base can land
        if BASES:
            fl = 0x02025734 + 0x1220 + SECRET_POWER_FLAG // 8
            v.write(RUBY, fl, bytes([v.read(RUBY, fl, 1)[0] | 1 << (SECRET_POWER_FLAG % 8)]))
        lpress("A", 30); lpress("A", 30)                       # (the storm, then the CABLE CLUB)
        for key in ROUTE: lpress(key)
        lpress("A", 40)                                         # talk
        if not TWO_FLOORS: lpress("DOWN", 20); lpress("A", 40)  # (the lobby's own clerk: RECORD CORNER)
        shot("record_clerk"); until_waiting(); shot("record_waiting")
        for i in range(80):
            rpress("A", 18, 12)
            if lob("state", 4, "mix") >= 2:
                print("linked after", i + 1, "presses", flush=True); break
        else:
            shot("nolink"); raise SystemExit("no link")
        run(300); shot("corner")
        run(200)
        pos = ruby_pos
        def to(x, y):
            for _ in range(30):
                c = pos()
                if c == (x, y): return
                d = "LEFT" if c[0] > x else "RIGHT" if c[0] < x else "UP" if c[1] > y else "DOWN"
                v.keys(RUBY, d)
                for _ in range(30):
                    run(2)
                    if pos() != c: break
                v.keys(RUBY); run(20)
            raise SystemExit(f"stuck at {pos()} going to {(x, y)}")
        print("Ruby's player at", pos(), flush=True)
        seat = (13, 13) if not lob("is_master", 4, "mix") else (20, 13)      # (6,6) or (13,6), +7
        to(pos()[0], seat[1] + 1); to(seat[0], seat[1] + 1); to(*seat)
        shot("seated")
        for _ in range(200):
            if lob("state", 4, "mix") >= 12: break
            rpress("A", 54, 6)                                  # (only clears the odd message)
        run(200); shot("mixed")
        st = lob("state", 4, "mix")
        rec = v.read(LOB, sym["mix_blob_store"] + 48, 0xA0 * 20)
        got = sum(1 for k in range(20) if rec[0xA0 * k])
        blocks = (lob("game_blocks", 4, "mix"), lob("our_blocks", 4, "mix"), lob("bad_checksums", 4, "mix"))
        print("lobby (Record Corner) state", st, "; rounds (theirs, ours, bad checksums)", blocks, "; bases received", got, flush=True)
        lpress("A", 40); shot("summary"); lpress("A", 40)
        ok = st == 12 and blocks[0] >= 24 and blocks[1] >= 24 and blocks[2] == 0
        brought = v.read(LOB, sym["mix_blob_store"], 1)[0]
        if brought:                                             # our first base's owner, in Ruby's memory now?
            owner = bytes(v.read(LOB, sym["mix_blob_store"] + 48 + 2, 7)).split(b"\xff")[0] if False else None
            sb1 = 0x02025734
            bases_in_ruby = v.read(RUBY, sb1 + 0x1A08, 0xA0 * 20)
            names = [bytes(bases_in_ruby[0xA0 * k + 2:0xA0 * k + 9]).split(b"\xff")[0] for k in range(20) if bases_in_ruby[0xA0 * k]]
            mine = bytes(open(BASES[0], "rb").read()[2:9]).split(b"\xff")[0] if BASES else b""
            landed = mine in names
            print("bases in Ruby now:", len(names), "; ours among them:", landed, flush=True)
            ok &= landed
        print("PASS" if ok else "FAIL: the Record Corner didn't mix all 24 rounds and close", flush=True)
        v.close(); sys.exit(0 if ok else 1)
    for rnd, ANSWER in enumerate(ROUNDS):
        print('--- round', rnd + 1, 'answer', ANSWER, flush=True)
        if rnd > 0:
            def ppos():                                         # (the player outside a link room: local id 0xFF)
                t = v.read(RUBY, p.gObjectEvents, 16 * 0x24)
                for i in range(16):
                    if t[i*0x24] & 1 and t[i*0x24+8] == 0xFF: return struct.unpack_from("<hh", t, i*0x24+0x10)
            for _ in range(40):                                 # back to the Trade Center's attendant: (7,4) + 7
                c = ppos()
                if c is None: run(30); continue                 # (Ruby still warping out of the room: no player yet)
                if c == (14, 11): break
                d = "LEFT" if c[0] > 14 else "RIGHT" if c[0] < 14 else "UP" if c[1] > 11 else "DOWN"
                rpress(d, 20, 10)
            rpress("UP", 20, 3)
            print("Ruby's player back at", ppos(), flush=True)
        if rnd == 0:
            lpress("A", 30); lpress("A", 30)
            for key in ROUTE: lpress(key)
        lpress("A", 40)
        if not TWO_FLOORS: lpress("A", 40)                  # (the lobby's own clerk asks which room: TRADE CENTER)
        shot("clerk"); until_waiting(); shot("waiting")
        for i in range(80):
            rpress("A", 18, 12)
            if lob("state") >= 2:
                print("linked after", i + 1, "presses; the lobby is", "master" if lob("is_master") else "slave", flush=True); break
        else:
            shot("nolink"); raise SystemExit("no link")
        run(500); shot("room")
        me = 1 if lob("is_master") else 0                      # Ruby's link player number
        run(200)
        pos = ruby_pos
        def to(x, y):
            for _ in range(30):
                c = pos()
                if c == (x, y): return
                d = "LEFT" if c[0] > x else "RIGHT" if c[0] < x else "UP" if c[1] > y else "DOWN"
                v.keys(RUBY, d)
                for _ in range(30):
                    run(2)
                    if pos() != c: break
                v.keys(RUBY); run(20)
            raise SystemExit(f"stuck at {pos()} going to {(x, y)}")
        print("Ruby's player", me, "at", pos(), flush=True)
        t = v.read(RUBY, p.gObjectEvents, 16 * 0x24)
        print("objects", [(i, t[i*0x24+8], struct.unpack_from("<hh", t, i*0x24+0x10)) for i in range(16) if t[i*0x24] & 1],
              "avatar", v.read(RUBY, 0x0202E858, 8).hex(), flush=True)
        seat = (11, 12) if me == 0 else (14, 12)
        to(pos()[0], 13); to(seat[0], 13); to(*seat)
        for _ in range(60):
            if lob("state") >= 6: break
            run(30)
        run(700); shot("tradescreen")
        _c = cb2(); _n = [k for k, a in p.sym.items() if (a & ~1) == _c]
        print("lobby state", lob("state"), "transfers", lob("transfers"), "sessions", lob("sessions"), "hs_run", hex(lob("hs_run")), "send", lob("send_idx"), "recv", lob("recv_idx"), "ck", lob("checksum_ready"), hex(lob("checksum")), "close", lob("close_pending"), "ruby cb2", _n[:2], hex(_c), "frames", v.read(LOB, sym["frame"], 32).hex(), "lp", lob("game_lp_type"), "keys_seen", lob("room_keys_seen"), "pp", lob("player_pending"), flush=True)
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
    party = v.read(LOB, sym["blob_words"] + 16, 600)
    print("lobby team:", [bytes(party[100*i+8:100*i+18]).hex() for i in range(3)], flush=True)
    print("PASS" if lob("state") == 19 else "FAIL: the last visit didn't end with the link closed", flush=True)
finally:
    v.close()
