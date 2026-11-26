#!/usr/bin/env python3
"""Colosseum's battle program (colbtl) on the emulated GBA, driven by the virtual GameCube (26 November):
0x77 rules, 0x88 (1920 bytes) to open the party selection, keys pressed on the GBA, then the order it keeps
and the start of 0x55. Emulator only; a copy of a save; nothing written but screenshots.
Its watchdog sends the GBA back to the cartridge after 256 quiet frames, so a status (0xAA) goes out
between key presses.

    python tools/gcdisc/colbtl_probe.py SAVE.sav [--rules 01000003] [--keys A,A,RIGHT,A,A,DOWN,A,A,START,A]"""
import argparse, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import virtual_gamecube as V, emu_client as E

S2, J, ORDER = 0x02024800, 0x02025090, 0x02025080


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("save")
    ap.add_argument("--rom", default=os.path.join(ROOT, "Pokemon - Ruby Version (U) (V1.1).gba"))
    ap.add_argument("--program", default=os.path.join(ROOT, "extracted", "colosseum_usa", "colbtl.bin"))
    ap.add_argument("--rules", default="01000003")
    ap.add_argument("--keys", default="A,A,RIGHT,A,A,DOWN,A,A,START,A")
    ap.add_argument("--shots", default=os.path.join(ROOT, "extracted", "colosseum_usa", "shots"))
    a = ap.parse_args()
    os.makedirs(a.shots, exist_ok=True)
    v = V.VirtualGameCube(open(a.rom, "rb").read(), open(a.save, "rb").read(), program=a.program, start_frames=50)
    g = v.g
    rd = lambda addr, n: bytes(g.mu.mem_read(addr, n))
    v.status()
    v.session(0x77000000); v.jm.write(int(a.rules, 16)); g.run(g.frame + 20)
    print("rules (S2+0x858, +0x859):", rd(S2 + 0x858, 2).hex())
    v.session(0x88000000)
    for _ in range(480):
        v.jm.write(0)
    g.run(g.frame + 40); v.status()
    g.screenshot(os.path.join(a.shots, "colbtl_select.png"))
    for k in filter(None, a.keys.split(",")):
        g.keys.append((E.KEYS[k], g.frame + 2, 4)); g.run(g.frame + 30); v.status()
    g.run(g.frame + 40); v.status()
    g.screenshot(os.path.join(a.shots, "colbtl_after.png"))
    order = int.from_bytes(rd(ORDER, 2), "little")
    print("order chosen:", [order >> 4 * i & 0xF for i in range(4)], "(0x02025080)")
    print("0x55 ->", hex(v.session(0x55000000)))
    for _ in range(9):
        v.jm.write(0)
    g.run(g.frame + 30); v.status()
    print("after a 36-byte first part: next part", int.from_bytes(rd(J + 4, 4), "little"), "bytes; sub-state", rd(J + 0xA, 1)[0])
    print("watchdog reset:", g.soft_reset)


if __name__ == "__main__":
    main()
