#!/usr/bin/env python3
"""XD's battle program (maxbtl) on the emulated GBA, driven by the virtual GameCube (26 November):
the 0x77 rules word, the 0x88 block, then the party selection, with keys pressed on the GBA.
Emulator only; a copy of a save; nothing is written anywhere but a screenshot.

    python tools/gcdisc/maxbtl_probe.py SAVE.sav [--rules 01000003] [--keys A,A,RIGHT,A,A,DOWN,A,A,START,A]
           [--shot extracted/xd_eur/shots/maxbtl.png]

What it showed (docs/GAMECUBE_MULTIBOOT.md, "XD's battle program"): 0x77's word sets three rules bytes,
S2+0x888 = word >> 24 (1 single, 2 double battle), S2+0x889 = word & 0xFF (how many Pokemon to choose;
0 = no selection screen), S2+0x88A = word >> 8 & 0xFF (passed on to the selection screen); then 0x88
(1920 bytes into 0x0202AB40) opens "Please select a POKeMON". The order chosen is kept at 0x0202BB80 as
six 4-bit party slots (0xF = none), the same form as 0x66's first word."""
import argparse, os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import virtual_gamecube as V, emu_client as E

S2, ORDER = 0x0202B2D0, 0x0202BB80


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("save")
    ap.add_argument("--rom", default=os.path.join(ROOT, "Pokemon - Ruby Version (U) (V1.1).gba"))
    ap.add_argument("--program", default=os.path.join(ROOT, "extracted", "xd_eur", "maxbtl_english.bin"))
    ap.add_argument("--rules", default="01000003")
    ap.add_argument("--keys", default="A,A,RIGHT,A,A,DOWN,A,A,START,A")
    ap.add_argument("--shot", default=os.path.join(ROOT, "extracted", "xd_eur", "shots", "maxbtl.png"))
    a = ap.parse_args()
    v = V.VirtualGameCube(open(a.rom, "rb").read(), open(a.save, "rb").read(), program=a.program)
    g = v.g
    rd = lambda addr, n: bytes(g.mu.mem_read(addr, n))
    v.session(0x77000000); v.jm.write(int(a.rules, 16)); g.run(g.frame + 30)
    print("rules (S2+0x888..0x88A):", rd(S2 + 0x888, 3).hex())
    v.session(0x88000000)
    for _ in range(480):
        v.jm.write(0)
    g.run(g.frame + 60)
    for k in filter(None, a.keys.split(",")):
        g.keys.append((E.KEYS[k], g.frame + 2, 4)); g.run(g.frame + 30)
    g.run(g.frame + 30)
    os.makedirs(os.path.dirname(a.shot), exist_ok=True)
    g.screenshot(a.shot)
    order = int.from_bytes(rd(ORDER, 3), "little")
    print("order chosen:", [order >> 4 * i & 0xF for i in range(6)], "(0xF = none);", "screenshot:", a.shot)


if __name__ == "__main__":
    main()
