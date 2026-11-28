#!/usr/bin/env python3
"""Session 35: timing faults, chip state across restarts, LINK_IN at speed, the cartridge's layout.

    python tools/probes/session35.py write | report

  s35_waitfast   4 KB checksums over the game's first 256 KB (64 pages) under the games' timing (0x4317)
                 and five faster settings, incl. the cart report's 0x401B: which setting, which pages?
  s35_bank1      select save bank 1 ... then a DUO restart ... s35_bankread: which bank after a restart?
  s35_idon       enter ID mode ... restart ... s35_idread: still in ID mode after a restart?
  s35_clean      lone F0 and bank 0: the chip left as a game expects it
  s35_linkfast   LINK_IN sampled 4,000 times as fast as the interpreter can: does anything flicker?
  s35_layout     the game ROM from 4 MB to 16 MB in 64 KB steps (checksums of 4 KB): ff / zero / data
Writes: mapping register (Datel's values), WAITCNT, the save chip's ID/bank/reset commands.
"""
import glob, json, os, struct, sys, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, "lab", "sessions", "session35")
sys.path.insert(0, ROOT)
MAP, WAITCNT, DUO, GAME = 0x0800009C, 0x04000204, 0x0120, 0x0101
REST = [("w16", MAP, DUO), ("delay", 0, 0x400)]
FAST = [0x4317, 0x401B, 0x4018, 0x0018, 0x4008, 0x0008]
LAYOUT = [0x400000 + 0x10000 * k for k in range(192)]


def gameon():
    return [("w16", MAP, GAME), ("delay", 0, 0x1000), ("r16", 0x08000000, 2)]


def bank(n):
    return [("w8", 0x0E005555, 0xAA), ("w8", 0x0E002AAA, 0x55), ("w8", 0x0E005555, 0xB0), ("w8", 0x0E000000, n), ("delay", 0, 0x400)]


def s35_waitfast():
    ops = gameon()
    for w in FAST:
        ops += [("w16", WAITCNT, w)] + [("crct", 0x08000000 + 0x1000 * p, 0x1000) for p in range(64)]
    return ops + [("w16", WAITCNT, 0x0003)] + REST


def s35_bank1():
    return gameon() + [("w8", 0x0E005555, 0xF0), ("delay", 0, 0x400)] + bank(0) + [("crc", 0x0E000000, 0x1000)] + \
        bank(1) + [("crc", 0x0E000000, 0x1000)] + REST


def s35_bankread():
    return gameon() + [("crc", 0x0E000000, 0x1000)] + REST


def s35_idon():
    return gameon() + [("w8", 0x0E005555, 0xAA), ("w8", 0x0E002AAA, 0x55), ("w8", 0x0E005555, 0x90), ("delay", 0, 0x400),
                       ("r8", 0x0E000000, 4)] + REST


def s35_idread():
    return gameon() + [("r8", 0x0E000000, 4)] + REST


def s35_clean():
    return gameon() + [("w8", 0x0E005555, 0xF0), ("delay", 0, 0x1000)] + bank(0) + [("w8", 0x0E005555, 0xF0),
                                                                                    ("delay", 0, 0x1000), ("r8", 0x0E000000, 4)] + REST


def s35_linkfast():
    return [("sample16", 0x09FE01C0, 4000 | (0 << 16))]


def s35_layout():
    return gameon() + [("crct", 0x08000000 + a, 0x1000) for a in LAYOUT] + REST


SCRIPTS = {"s35_waitfast": s35_waitfast, "s35_bank1": s35_bank1, "s35_bankread": s35_bankread, "s35_idon": s35_idon,
           "s35_idread": s35_idread, "s35_clean": s35_clean, "s35_linkfast": s35_linkfast, "s35_layout": s35_layout}


def build(name):
    import maxduo_saves as M
    ops = [("w16", WAITCNT, 0x0003)] + SCRIPTS[name]()
    M.lab_validate(ops)
    assert len(M.lab_encode(ops)) <= M.MAX_PROGRAM, name
    return ops


def write():
    os.makedirs(OUT, exist_ok=True)
    for name in SCRIPTS:
        ops = build(name)
        json.dump({"timeout_s": 300, "ops": [[o[0], hex(o[1]), hex(o[2])] for o in ops]}, open(os.path.join(OUT, name + ".json"), "w"), indent=0)
    J = lambda n: {"id": f"session35 {n}", "args": ["--lab", "script", f"lab/sessions/session35/{n}.json"]}
    R = lambda: {"id": "session35 restart", "args": ["--restart"]}
    jobs = [J("s35_waitfast"), J("s35_bank1"), R(), J("s35_bankread"), J("s35_idon"), R(), J("s35_idread"),
            J("s35_clean"), J("s35_linkfast"), J("s35_layout"), J("s35_clean")]
    j = {"id": "session35", "jobs": jobs}
    json.dump(j, open(os.path.join(OUT, "lab_job.json"), "w"), indent=1)
    json.dump(j, open(os.path.join(ROOT, "lab_job.json"), "w"), indent=1)
    print(f"wrote {len(SCRIPTS)} scripts, {len(jobs)} jobs")


def records(name):
    out = []
    for p in sorted(glob.glob(os.path.join(ROOT, "lab_results", "lab *.json"))):
        r = json.load(open(p))
        if name + ".json" in r.get("note", ""):
            out.append([(x["op"], bytes.fromhex(x["hex"])) for x in r["results"]])
    return out


def report():
    L = ["# Session 35 - summary", ""]
    r = records("s35_waitfast")
    if r:
        c = [x for o, x in r[-1] if o[0] == "crct"]
        ref = c[:64]
        L += ["## Game ROM, first 256 KB in 4 KB pages, per wait-state setting", ""]
        for k, w in enumerate(FAST):
            blk = c[64 * k:64 * (k + 1)]
            bad = [p for p in range(64) if blk[p] != ref[p]]
            L.append(f"- {w:#06x}: {len(bad)} of 64 pages differ" + (": pages " + " ".join(f"{p:02x}" for p in bad) if bad else ""))
        L.append("")
    b1, br = records("s35_bank1"), records("s35_bankread")
    if b1 and br:
        c0, c1 = [x for o, x in b1[-1] if o[0] == "crc"]
        after = [x for o, x in br[-1] if o[0] == "crc"][0]
        L += ["## Save bank across a DUO restart", "", f"- bank 1 selected before the restart; after it the chip reads "
              + ("bank 1 (the bank survives a restart)" if after == c1 else "bank 0 (reset)" if after == c0 else "neither?"), ""]
    i1, ir = records("s35_idon"), records("s35_idread")
    if i1 and ir:
        before = [x for o, x in i1[-1] if o[0] == "r8"][0]
        after = [x for o, x in ir[-1] if o[0] == "r8"][0]
        L += ["## ID mode across a DUO restart", "", f"- before: {before.hex(' ')}; after the restart: {after.hex(' ')} "
              + ("(still in ID mode)" if after == before else "(back to the save)"), ""]
    c = records("s35_clean")
    if c:
        L += ["## Left clean", "", f"- after a lone F0 and bank 0: {c[-1][-1][1].hex(' ')}", ""]
    r = records("s35_linkfast")
    if r:
        d = r[-1][0][1]
        v = [struct.unpack_from("<H", d, i)[0] for i in range(0, len(d), 2)]
        moved = 0
        for x in v:
            moved |= x ^ v[0]
        L += ["## LINK_IN at full speed", "", f"- {len(v)} samples; values {sorted(set(hex(x) for x in v))[:8]}; "
              f"bits that moved: {[b for b in range(16) if moved >> b & 1] or 'none'}", ""]
    r = records("s35_layout")
    if r:
        ff, zero = struct.pack("<I", zlib.crc32(b"\xff" * 0x1000)), struct.pack("<I", zlib.crc32(bytes(0x1000)))
        cls = ["." if x == ff else "0" if x == zero else "#" for o, x in r[-1] if o[0] == "crct"]
        L += ["## The game ROM from 4 MB to 16 MB (first 4 KB of every 64 KB)", "", "`#` data, `.` FF, `0` zeros; one row = 1 MB.", "", "```"]
        L += [f"{4 + k} MB  " + "".join(cls[16 * k:16 * (k + 1)]) for k in range(12)]
        L += ["```", ""]
    open(os.path.join(OUT, "summary.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    {"write": write, "report": report}[sys.argv[1] if len(sys.argv) > 1 else "write"]()
