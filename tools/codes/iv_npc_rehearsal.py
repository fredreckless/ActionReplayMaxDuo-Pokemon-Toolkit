"""iv_npc_rehearsal.py - the IV Checker on the Virtual DUO: launch English Ruby 1.1 with the codes through
Datel's engine, walk up to Professor Birch's aide (found in the game's object table: he wanders), talk,
and screenshot the three messages; prints them for checking against the lead's IVs. Needs the ROM, a
save standing in Birch's lab, and a built vduo.
"""
import os, sys, threading, time, glob, struct
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [R, R + "/virtual/runner", R + "/tools/probes"]
os.environ.setdefault("VDUO", os.path.expanduser("~/vbuild/vduo"))
os.environ["ACTIONREPLAY_NO_LOG"] = "1"
from vduo import Runner
import maxduo_saves as M, duo_codes as C
ROM = glob.glob(R + "/*Ruby*V1.1*.gba")[0]
SAV = sys.argv[1] if len(sys.argv) > 1 else sorted(glob.glob(R + "/saves/AXVE POKEMON RUBY/*.sav"))[-1]
OUT = os.path.expanduser("~/vbuild/runs/ivnpc")
os.system(f"python3 {R}/tools/codes/iv_npc.py > {OUT}/codes.txt")
res = {}
PATH = [tuple(x.split(":")) for x in os.environ.get("IVPATH", "").split(",") if x]
PATH = [(d, int(n)) for d, n in PATH]
with Runner(duo_fw=R + "/firmware/build/duo_flash.bin", slot=ROM, slot_save=SAV, slot_type="sanyo", wait_for_hello=True) as v:
    threading.Thread(target=lambda: [None for l in v.p.stderr], daemon=True).start()
    t = M.VirtualTransport(f"127.0.0.1:{v.usb_port}")
    def go():
        try: res["img"] = C.main(["launch", OUT + "/codes.txt", "--game", "AXVE", "--rev", "1", "--write-block", "--yes"], t)
        except BaseException as e: res["err"] = repr(e)
    th = threading.Thread(target=go, daemon=True); th.start(); time.sleep(1.0); v.power_on()
    n = 0
    while th.is_alive() and n < 6000: v.run_frames("duo", 20); n += 20
    print("launch:", res.get("err", "ok"), flush=True)
    for i in range(40):
        v.run_frames("duo", 60)
        if i % 4 == 3: v.press("duo", "A", frames=4, then=4)
    pos = lambda: struct.unpack("<hh", v.read("duo", 0x02025734, 4)) + tuple(v.read("duo", 0x02025738, 2))
    print("in the lab at", pos(), "aide template:", v.read("duo", 0x02025734 + 0xC20, 0x18).hex(), flush=True)
    def walk(d, n):
        for _ in range(n): v.press("duo", d, frames=16, then=2)
        v.run_frames("duo", 20); print(d, n, "->", pos(), flush=True)
    def aide():
        for i in range(16):
            o = v.read("duo", 0x030048A0 + 0x24 * i, 0x24)
            if o[0] & 1 and o[8] == 1 and o[9] == 4 and o[10] == 1:
                x, y = struct.unpack_from("<hh", o, 0x10)
                return x - 7, y - 7
    for attempt in range(6):
        ax, ay = aide(); px, py = pos()[:2]
        print("aide at", (ax, ay), "player at", (px, py), flush=True)
        if (px, py) == (ax, ay + 1):
            v.press("duo", "UP", frames=3, then=6)        # face him (a tap turns without stepping)
            break
        tx, ty = ax, ay + 1
        if px != tx: walk("RIGHT" if tx > px else "LEFT", abs(tx - px))
        px, py = pos()[:2]
        if py != ty: walk("DOWN" if ty > py else "UP", abs(ty - py))
    v.screenshot("duo", OUT + "/near.png")
    v.screenshot("duo", OUT + "/facing.png")
    for name, base, size in (("ewram", 0x02000000, 0x40000), ("iwram", 0x03000000, 0x8000)):
        open(f"{OUT}/{name}.bin", "wb").write(b"".join(v.read("duo", base + o, 0x1000) for o in range(0, size, 0x1000)))
    v.keys("duo", "A"); v.run_frames("duo", 4); v.keys("duo")
    for k, wait in enumerate((10, 30, 60, 120)):
        v.run_frames("duo", wait); v.screenshot("duo", OUT + f"/step{k}.png"); print("regs", v.cmd("regs duo"), flush=True)
        ctx = v.read("duo", 0x030005B8, 0x74)
        print("after", wait, "ctx depth/mode", ctx[0], ctx[1], "scriptPtr", ctx[8:12][::-1].hex(), "stack0", ctx[12:16][::-1].hex(), "data0", ctx[0x64:0x68][::-1].hex(), "gStringVar4:", v.read("duo", 0x020234CC, 12).hex(), flush=True)
    v.screenshot("duo", OUT + "/talk1.png")
    v.press("duo", "A", frames=6, then=10); v.run_frames("duo", 240); v.screenshot("duo", OUT + "/talk2.png")
    v.press("duo", "A", frames=6, then=10); v.run_frames("duo", 240); v.screenshot("duo", OUT + "/talk3.png")
    party = v.read("duo", 0x03004360, 100)
    import duo_events as W
    f, _ = W.parse_pk3(party); print("lead:", f["name"], "IVs", f["ivs"], "total", sum(f["ivs"]), flush=True)
    o = v.read("duo", 0x0203FA00, 0xB0)
    sys.path.insert(0, R + "/tools/codes"); import iv_npc
    rev = {b: c for c, b in iv_npc.CHARS.items()}
    print("OUT:", "".join(rev.get(b, "|") for b in o).replace("\n", " / "), flush=True)
    script, table, text, code = iv_npc.program()
    for name, base, blob in (("script", 0x0203F800, script), ("table", 0x0203F810, table), ("text", 0x0203F830, text), ("code", 0x0203F900, code)):
        got = v.read("duo", base, len(blob))
        bad = [i for i in range(len(blob)) if got[i] != blob[i]]
        print(name, "len", len(blob), "mismatches", len(bad), [hex(base + i) for i in bad[:8]], flush=True)
    print("status", v.read("duo", 0x030005B0, 1).hex(), "script bytes", v.read("duo", 0x0203F800, 16).hex(), "ctx", v.read("duo", 0x030005B8, 0x74).hex(), flush=True)
    print("gMain vblank counters:", v.read("duo", 0x03001770 + 0x20, 8).hex(), flush=True)
    v.run_frames("duo", 60)
    print("gMain vblank counters +60:", v.read("duo", 0x03001770 + 0x20, 8).hex(), flush=True)
os._exit(0)
