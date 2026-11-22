#!/usr/bin/env python3
"""Run Pokemon Channel's own Jirachi maker (from the disc's main.dol, PowerPC) in an emulator and show
the 100-byte Gen 3 party Pokemon it would send to pokechan.bin with JOY command 0x99.

    python tools/gcdisc/channel_jirachi.py extracted/Channel.main.dol [--seed 0x1234ABCD] [--lang 0..5]
           [--out jirachi.pk3]

Nothing is reimplemented: the function at 0x8008EC50 (called by the script command JirachiStart,
0x8008F4EC) runs as it is on the GameCube, with unicorn's PowerPC core. Only its inputs are ours:
  - the RNG state word, read through the pointer at r13-0x5B90. Channel's random(n) (0x8010E2D8) is
    state = state*0x343FD + 0x269EC3; return n*(state>>16) >> 16 (the Colosseum/XD LCRNG);
  - the language variable at r13-0x5928 (0x8033DAF8), which picks the word at offset 0x10.
The DOL is only read. The result is decoded (decrypted) to show species, OT, IDs, IVs and checksums.
"""
import argparse, os, struct, sys
from unicorn import *
from unicorn.ppc_const import *

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from dol import Dol, sda_bases

MAKE, MAGIC = 0x8008EC50, 0x80001000
RNG_PTR_OFF, LANG_OFF = -0x5B90, -0x5928
STATE_AT, BUF_AT, STACK = 0x81000000, 0x81000100, 0x81100000


def make(dol, seed, lang):
    r13, r2 = sda_bases(dol)
    mu = Uc(UC_ARCH_PPC, UC_MODE_PPC32 | UC_MODE_BIG_ENDIAN)
    mu.mem_map(0x80000000, 0x01800000)
    for kind, idx, off, addr, size in dol.secs:
        mu.mem_write(addr, dol.data[off:off + size])
    mu.mem_write(MAGIC, struct.pack(">I", 0x48000000))            # b . (return target)
    mu.mem_write(r13 + RNG_PTR_OFF, struct.pack(">I", STATE_AT))
    mu.mem_write(STATE_AT, struct.pack(">I", seed))
    mu.mem_write(r13 + LANG_OFF, struct.pack(">I", lang))
    mu.mem_write(BUF_AT, bytes(0x80))
    mu.reg_write(UC_PPC_REG_1, STACK); mu.reg_write(UC_PPC_REG_2, r2); mu.reg_write(UC_PPC_REG_13, r13)
    mu.reg_write(UC_PPC_REG_3, BUF_AT); mu.reg_write(UC_PPC_REG_LR, MAGIC)
    mu.emu_start(MAKE, MAGIC, count=200000)
    if mu.reg_read(UC_PPC_REG_PC) != MAGIC:
        raise RuntimeError(f"did not return (pc {mu.reg_read(UC_PPC_REG_PC):#x})")
    state = struct.unpack(">I", mu.mem_read(STATE_AT, 4))[0]
    return bytes(mu.mem_read(BUF_AT, 100)), state


ORDERS = ["GAEM", "GAME", "GEAM", "GEMA", "GMAE", "GMEA", "AGEM", "AGME", "AEGM", "AEMG", "AMGE", "AMEG",
          "EGAM", "EGMA", "EAGM", "EAMG", "EMGA", "EMAG", "MGAE", "MGEA", "MAGE", "MAEG", "MEGA", "MEAG"]
CH = {0xFF: "", 0x00: " "}
for i, c in enumerate("0123456789"): CH[0xA1 + i] = c
for i in range(26): CH[0xBB + i] = chr(65 + i); CH[0xD5 + i] = chr(97 + i)


def text(b):
    out = ""
    for x in b:
        if x == 0xFF: break
        out += CH.get(x, f"<{x:02X}>")
    return out


def decode(pk):
    pid, otid = struct.unpack_from("<II", pk, 0)
    key = pid ^ otid
    dec = b"".join(struct.pack("<I", w ^ key) for w in struct.unpack_from("<12I", pk, 32))
    o = ORDERS[pid % 24]
    sub = {c: dec[o.index(c) * 12:o.index(c) * 12 + 12] for c in "GAEM"}
    species, item = struct.unpack_from("<HH", sub["G"], 0)
    exp = struct.unpack_from("<I", sub["G"], 4)[0]
    moves = struct.unpack_from("<4H", sub["A"], 0)
    origins = struct.unpack_from("<H", sub["M"], 2)[0]
    ivw, ribbons = struct.unpack_from("<II", sub["M"], 4)
    ivs = tuple(ivw >> (5 * k) & 31 for k in range(6))            # HP Atk Def Spe SpA SpD
    chk = sum(struct.unpack("<24H", dec)) & 0xFFFF
    tid, sid = otid & 0xFFFF, otid >> 16
    shiny = (tid ^ sid ^ (pid >> 16) ^ (pid & 0xFFFF)) < 8
    return dict(pid=pid, tid=tid, sid=sid, nick=text(pk[8:18]), lang=pk[18], ot=text(pk[20:27]),
                species=species, item=item, exp=exp, moves=moves, met_level=origins & 0x7F,
                game=origins >> 7 & 15, ball=origins >> 11 & 15, ot_female=origins >> 15,
                ivs=ivs, egg=ivw >> 30 & 1, ability=ivw >> 31, ribbons=ribbons, fateful=ribbons >> 31,
                level=pk[84], checksum_ok=chk == struct.unpack_from("<H", pk, 28)[0], shiny=shiny,
                marks=pk[27])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dol")
    ap.add_argument("--seed", type=lambda x: int(x, 0), default=0)
    ap.add_argument("--lang", type=int, default=1)
    ap.add_argument("--out")
    a = ap.parse_args()
    dol = Dol(a.dol)
    pk, state = make(dol, a.seed, a.lang)
    d = decode(pk)
    print(f"seed {a.seed:08X} -> state after {state:08X}; language variable {a.lang}")
    print("  100 bytes:", pk.hex())
    for k, v in d.items():
        print(f"  {k:12} {v if not isinstance(v, int) or k in ('egg', 'ability', 'fateful', 'ot_female', 'lang', 'level', 'met_level', 'game', 'ball', 'marks') else f'{v} ({v:#x})'}")
    if a.out:
        open(a.out, "wb").write(pk)
        print("  written to", a.out)


if __name__ == "__main__":
    main()
