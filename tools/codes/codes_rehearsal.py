"""codes_rehearsal.py - the five Ruby codes (docs/RUBY_CODES.md) through Datel's real engine on the Virtual DUO.

    VDUO=path/to/vduo python3 tools/codes/codes_rehearsal.py [RUBY_1.1.gba] [SAVE.sav] [OUT]

Builds the encrypted codes, launches English Ruby 1.1 in the DUO's slot with them (duo_codes.py over
virtual USB: Datel's own start-with-codes routine writes the block and patches the hook), plays 40 s,
checks every target address holds its code's value, walks out of the lab and screenshots the snow,
and keeps a RAM snapshot for validate_ruby_codes.py. The ROM, save and snapshot stay local.
"""
import os, sys, threading, time, glob, struct
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [R, R + "/virtual/runner", R + "/tools/probes"]
os.environ.setdefault("VDUO", os.path.expanduser("~/vbuild/vduo"))
os.environ["ACTIONREPLAY_NO_LOG"] = "1"
from vduo import Runner
import maxduo_saves as M, duo_codes as C
ROM = sys.argv[1] if len(sys.argv) > 1 else glob.glob(R + "/*Ruby*V1.1*.gba")[0]
SAV = sys.argv[2] if len(sys.argv) > 2 else sorted(glob.glob(R + "/saves/AXVE POKEMON RUBY/*.sav"))[-1]
OUT = sys.argv[3] if len(sys.argv) > 3 else os.path.expanduser("~/vbuild/runs/codes"); os.makedirs(OUT, exist_ok=True)
CODES = [("weather snow", 0x0202FEB9, 0, 0x04), ("new day", 0x02026AF4, 1, 0),
         ("egg male", 0x020287E8, 1, 0x01FE), ("daycare steps 1", 0x020287E0, 2, 1640000),
         ("daycare steps 2", 0x020287E4, 2, 1640000), ("roamer route 101", 0x02039302, 1, 0x1000)]
lines = ["Master code", "%08X %08X" % C.encrypt_pair(0xC4000430, C.MASTER_VALUE)]
for name, a, sz, val in CODES:
    lines += [name, "%08X %08X" % C.encrypt_pair(*C.write_code(a, sz, val))]
open(OUT + "/codes.txt", "w").write("\n".join(lines) + "\n")
res = {}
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
    def rd(a, sz): return int.from_bytes(v.read("duo", a, (1, 2, 4)[sz]), "little")
    for i in range(40):
        v.run_frames("duo", 60)
        if i % 4 == 3: v.press("duo", "A", frames=4, then=4)
    print("after 2400 frames:", [(name, hex(rd(a, sz)), "OK" if rd(a, sz) == val else "NOT APPLIED") for name, a, sz, val in CODES], flush=True)
    print("currWeather:", rd(0x0202F7E8 + 0x6D0, 0), flush=True)
    v.screenshot("duo", OUT + "/inside.png")
    # walk out of the lab
    for k in range(12):
        v.press("duo", "DOWN", frames=16, then=2)
    v.run_frames("duo", 240)
    v.screenshot("duo", OUT + "/outside.png")
    print("currWeather:", rd(0x0202F7E8 + 0x6D0, 0), "status", v.status()["bad"], flush=True)
    for name, base, size in (("ewram", 0x02000000, 0x40000), ("iwram", 0x03000000, 0x8000)):
        data = b"".join(v.read("duo", base + o, 0x1000) for o in range(0, size, 0x1000))
        open(f"{OUT}/{name}.bin", "wb").write(data)
    print("snapshot kept", flush=True)
os._exit(0)
