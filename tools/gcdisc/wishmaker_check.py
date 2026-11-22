#!/usr/bin/env python3
"""For each WISHMKR Jirachi in a Ruby/Sapphire save's party: is its PID+IVs what the GBA's
generator (GBA LCRNG, 'method 1': PID low, PID high, IVs, IVs) gives from a 16-bit starting seed?

    python tools/gcdisc/wishmaker_check.py SAVE [SAVE...]
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu_client as E


def nxt(s):
    return (s * 0x41C64E6D + 0x6073) & 0xFFFFFFFF


def method1(seed):
    out = []
    for _ in range(4):
        seed = nxt(seed); out.append(seed >> 16)
    pid = out[0] << 16 | out[1]                  # (WISHMKR: PID high half first - checked against both saves)
    a, b = out[2] & 0x7FFF, out[3] & 0x7FFF
    ivs = (a & 31, a >> 5 & 31, a >> 10 & 31, b & 31, b >> 5 & 31, b >> 10 & 31)   # HP Atk Def Spe SpA SpD
    return pid, ivs


TABLE = {}
for s in range(0x10000):
    TABLE.setdefault(method1(s), []).append(s)


def jirachis(save):
    b = E.g3_sections(save)
    if not b:
        return []
    sec1 = b[2][1][0]
    n = struct.unpack_from("<I", sec1, 0x234)[0]
    out = []
    for i in range(min(n, 6)):
        p = sec1[0x238 + 100 * i:0x238 + 100 * (i + 1)]
        pid, otid = struct.unpack_from("<II", p, 0)
        key = pid ^ otid
        dec = b"".join(struct.pack("<I", w ^ key) for w in struct.unpack_from("<12I", p, 32))
        order = E.ORDERS[pid % 24]
        g = dec[order.index("G") * 12:][:12]
        m = dec[order.index("M") * 12:][:12]
        if struct.unpack_from("<H", g, 0)[0] != E.JIRACHI_INTERNAL:
            continue
        w = struct.unpack_from("<I", m, 4)[0]
        ivs = (w & 31, w >> 5 & 31, w >> 10 & 31, w >> 15 & 31, w >> 20 & 31, w >> 25 & 31)
        out.append((i, pid, otid, ivs, TABLE.get((pid, ivs), [])))
    return out


if __name__ == "__main__":
    for f in sys.argv[1:]:
        print(os.path.basename(f))
        for i, pid, otid, ivs, seeds in jirachis(open(f, "rb").read()):
            print(f"  party slot {i + 1}: PID {pid:08X} OTID {otid:08X} IVs (HP/Atk/Def/Spe/SpA/SpD) {ivs} -> "
                  + (f"method 1 from 16-bit seed(s) {[hex(s) for s in seeds]}" if seeds else "NOT method 1 from any 16-bit seed"))
