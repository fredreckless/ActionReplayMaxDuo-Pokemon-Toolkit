#!/usr/bin/env python3
"""codelist_rehearsal.py - the code list, end to end, in the Virtual DUO (nothing touches hardware).

    python3 tools/codes/codelist_rehearsal.py upload GAME FLASH_IN FLASH_OUT   # codelist.py's upload, over USB
    python3 tools/codes/codelist_rehearsal.py play GAME FLASH ROWS CODE_ID       # Datel's menu, then a proof

'upload' sends the game's code lists with Datel's receive-a-file command, exactly as codelist.py does to a
real DUO, and keeps the DUO's flash afterwards. 'play' boots that flash with the game in the slot, opens
ACTION REPLAY (the current game is found from the list), SELECT CODES > CURRENT GAME, switches on the
listed rows (0 is the master code, already on), presses START, and runs proof.py's scenario for CODE_ID
on the game that Datel's own menu started. Screenshots go to extracted/codelist/ (local only).
Needs the Virtual DUO built with the 8 KB sector erase (virtual/core/duocore.c, 29 Nov).
"""
import os, sys, glob, threading, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, "tools", "probes"), os.path.join(ROOT, "virtual", "runner"),
                os.path.join(ROOT, "virtual", "savegen")]
os.environ.setdefault("VDUO", os.path.expanduser("~/vbuild/vduo"))
os.environ["ACTIONREPLAY_NO_LOG"] = "1"
from vduo import Runner
SHOTS = os.path.join(ROOT, "extracted", "codelist")


def upload(game, flash_in, flash_out):
    import maxduo_saves as M, codelist as CL, proof as P
    g = P.GAMES[game]
    v = Runner(duo_fw=flash_in, slot=g["rom"](), slot_save=g["sav"], slot_type="sanyo", wait_for_hello=True)
    threading.Thread(target=lambda: [None for _ in v.p.stderr], daemon=True).start()
    res = {}
    def go():
        try:
            t = M.VirtualTransport(f"127.0.0.1:{v.usb_port}")
            M.MaxDuo(t).connect(wait_s=60, say=lambda *a: None)
            res["ok"] = []
            for cart in CL.CARTS[game]:
                blob, _ = CL.file_image(game, None, cart)
                CL.upload(t, blob)
                res["ok"].append((cart[0], len(blob)))
        except BaseException as e:
            res["err"] = repr(e)
    th = threading.Thread(target=go, daemon=True); th.start(); time.sleep(1.0); v.power_on()
    n = 0
    while th.is_alive() and n < 12000:
        v.run_frames("duo", 20); n += 20
    v.run_frames("duo", 300)
    v.save_flash(flash_out); v.close()
    print(res, flush=True)
    return "ok" in res


def play(game, flash, rows, cid):
    import proof as P, profiles
    shots = os.path.join(SHOTS, game); os.makedirs(shots, exist_ok=True)

    class MenuLab(P.Lab):
        def __init__(self):
            g = P.GAMES[game]; self.game, self.log, self.frames = game, print, 0
            rom = g["rom"](); self.p = profiles.for_rom(rom)
            self.v = Runner(duo_fw=flash, slot=rom, slot_save=g["sav"], slot_type="sanyo")
            threading.Thread(target=lambda: [None for _ in self.v.p.stderr], daemon=True).start()
            self.v.power_on(); self.run(500)
            def k(*keys, wait=18):
                self.v.keys("duo", *keys); self.run(4); self.v.keys("duo"); self.run(wait)
            k("A", wait=60); self.v.screenshot("duo", shots + "/0_current_game.png")
            k("RIGHT"); k("A", wait=60); k("A", wait=60)               # SELECT CODES > CURRENT GAME
            row = 0
            for r in rows:
                for _ in range(r - row): k("DOWN")
                row = r; k("A", wait=30)
            self.v.screenshot("duo", shots + "/1_codes_on.png")
            k("START", wait=60); self.run(300)

    lab = MenuLab()
    try:
        ok, detail = P.SCENARIOS[cid](lab, os.path.join(shots, f"2_{cid}.png"))
    finally:
        lab.close()
    print("PASS" if ok else "FAIL", game, cid, "(started from Datel's menu):", detail, flush=True)
    return ok


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["upload"]:
        ok = upload(a[1], a[2], a[3])
    elif a[:1] == ["play"]:
        ok = play(a[1], a[2], [int(x) for x in a[3].split(",")], a[4])
    else:
        print(__doc__); ok = False
    os._exit(0 if ok else 1)
