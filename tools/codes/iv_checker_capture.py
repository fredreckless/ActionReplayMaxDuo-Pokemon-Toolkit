# Captures the three demo clips for iv_checker_video.py on the Virtual DUO (ROM, save and frames stay local).
import os, sys, threading, time, glob, struct
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [R, R + "/virtual/runner", R + "/tools/probes"]
os.environ.setdefault("VDUO", os.path.expanduser("~/vbuild/vduo"))
os.environ["ACTIONREPLAY_NO_LOG"] = "1"
from vduo import Runner
import maxduo_saves as M, duo_codes as C
ROM = glob.glob(R + "/*Ruby*V1.1*.gba")[0]
SAV = sys.argv[1] if len(sys.argv) > 1 else sorted(glob.glob(R + "/saves/AXVE POKEMON RUBY/*.sav"))[-1]   # a save standing in Birch's lab
OUT = os.path.expanduser("~/vbuild/runs/video")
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

    import ar_engine_sim as A, duo_events as W, shutil
    LEADS = [("TREECKO", None), ("MUDKIP", (283, [31] * 6, 0x4D2F1A87)), ("RALTS", (392, [7, 28, 14, 30, 25, 3], 0x91C3B6E5))]
    def approach():
        for attempt in range(8):
            ax, ay = aide(); px, py = pos()[:2]
            if (px, py) == (ax, ay + 1):
                v.press("duo", "UP", frames=3, then=6); return True
            tx, ty = ax, ay + 1
            if px != tx: walk("RIGHT" if tx > px else "LEFT", abs(tx - px))
            px, py = pos()[:2]
            if py != ty: walk("DOWN" if ty > py else "UP", abs(ty - py))
        return False
    for n, (name, mon) in enumerate(LEADS):
        if mon:
            sp, ivs, pid = mon
            otid = struct.unpack("<I", v.read("duo", 0x03004364, 4))[0]
            v.write("duo", 0x03004360, A.make_pk3(sp, ivs, exp=2000, pid=pid, otid=otid))
        f, _ = W.parse_pk3(v.read("duo", 0x03004360, 100))
        print("clip", n, f["name"], f["ivs"], flush=True)
        approach()
        d = f"{OUT}/clip{n}"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
        k = 0
        script = [("A", 1), (None, 150), ("A", 1), (None, 110), ("A", 1), (None, 110), ("A", 1), (None, 40)]
        for key, t in script:
            if key: v.keys("duo", key)
            for _ in range(max(1, t // 2) if not key else 2):
                v.run_frames("duo", 2); v.screenshot("duo", f"{d}/{k:05d}.png"); k += 1
            if key: v.keys("duo")
        open(f"{d}/info.txt", "w").write(f"{f['name']} {' '.join(map(str, f['ivs']))}\n")
        print("  frames", k, flush=True)
os._exit(0)
