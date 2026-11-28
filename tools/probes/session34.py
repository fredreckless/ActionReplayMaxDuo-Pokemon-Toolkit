#!/usr/bin/env python3
"""Session 34: mapping more of the DUO, automatically and read-only.

    python tools/probes/session34.py write     # scripts + lab_job.json
    python tools/probes/session34.py report    # -> lab/sessions/session34/summary.md

  s34_flashmap   the DUO's whole 512 KB flash in 4 KB pages: blank / zero / used (checksums only)
  s34_wait2      where the game ROM's 2-cycle first-access fault shows: 4 KB checksums at 64 places under
                 the games' timing and under 2-cycle timing, plus 32 single reads at page starts
  s34_wake       does the save chip answer straight after the wake read, with no delay?
  s34_banks      the Sanyo's bank switch (AA-55-B0, then 0 or 1 - what every save backup does): checksums
                 of each bank's first 4 KB, and whether the bank survives remapping
  s34_maps       LAST (could upset the link): under mappings 0x0101, 0x0007 and 0x0001, what the header
                 overlay, the mapping register, the control registers, LINK_IN and 0x09FE0400 read
Writes only the mapping register (Datel's values), WAITCNT and the save chip's ID/bank/reset commands.
"""
import glob, json, os, struct, sys, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, "lab", "sessions", "session34")
sys.path.insert(0, ROOT)
MAP, WAITCNT, DUO, GAME = 0x0800009C, 0x04000204, 0x0120, 0x0101
REST = [("w16", MAP, DUO), ("delay", 0, 0x400)]
PAGES_2C = [0x10000 * k for k in range(64)] + [0]           # 64 x 4 KB spread over the first 4 MB
CTRL = [0x09FE0000 + 0x20 * k for k in range(16)]


def gameon(m=GAME):
    return [("w16", MAP, m), ("delay", 0, 0x1000), ("r16", 0x08000000, 2)]


def s34_flashmap():
    return [("crct", 0x08000000 + p * 0x1000, 0x1000) for p in range(128)]


def s34_wait2():
    ops = gameon()
    for w in (0x4317, 0x0008):                                   # the games' own timing, then 2-cycle first access
        ops.append(("w16", WAITCNT, w))
        ops += [("crct", 0x08000000 + o, 0x1000) for o in PAGES_2C[:64]]
        ops += [("r16", 0x08000100 + 0x1000 * k, 2) for k in range(32)]
    return ops + [("w16", WAITCNT, 0x0003)] + REST


def s34_wake():
    return ([("w16", MAP, GAME), ("delay", 0, 0x1000), ("r8", 0x0E000000, 4),      # asleep
             ("r16", 0x08000000, 2), ("r8", 0x0E000000, 4),                         # straight after the wake read
             ("delay", 0, 0x1000), ("r8", 0x0E000000, 4)] + REST)                    # and after a pause


def _bank(n):
    return [("w8", 0x0E005555, 0xAA), ("w8", 0x0E002AAA, 0x55), ("w8", 0x0E005555, 0xB0), ("w8", 0x0E000000, n),
            ("delay", 0, 0x400)]


def s34_banks():
    ops = gameon() + [("w8", 0x0E005555, 0xF0), ("delay", 0, 0x400)]      # make sure it isn't in ID mode
    ops += [("crc", 0x0E000000, 0x1000)]                                     # whatever bank it's in
    ops += _bank(0) + [("crc", 0x0E000000, 0x1000)]
    ops += _bank(1) + [("crc", 0x0E000000, 0x1000)]
    ops += [("w16", MAP, DUO), ("delay", 0, 0x1000)] + gameon() + [("crc", 0x0E000000, 0x1000)]   # bank after remap?
    ops += _bank(0) + [("crc", 0x0E000000, 0x1000)]
    return ops + REST


def s34_maps():
    ops = []
    for m in (GAME, 0x0007, 0x0001):
        ops += gameon(m)
        ops += [("r16", 0x08000020, 8), ("r16", 0x0800009C, 2)]
        ops += [("r16", a, 2) for a in CTRL]
        ops += [("r16", 0x09FE0400, 16)]
        ops += REST
    return ops


SCRIPTS = {"s34_flashmap": s34_flashmap, "s34_wait2": s34_wait2, "s34_wake": s34_wake,
           "s34_banks": s34_banks, "s34_maps": s34_maps}


def build(name):
    import maxduo_saves as M
    ops = [("w16", WAITCNT, 0x0003)] + SCRIPTS[name]()
    M.lab_validate(ops)
    return ops


def write():
    import maxduo_saves as M
    os.makedirs(OUT, exist_ok=True)
    jobs = []
    for name in SCRIPTS:
        ops = build(name)
        assert len(M.lab_encode(ops)) <= M.MAX_PROGRAM
        json.dump({"timeout_s": 300, "ops": [[o[0], hex(o[1]), hex(o[2])] for o in ops]}, open(os.path.join(OUT, name + ".json"), "w"), indent=0)
        jobs.append({"id": f"session34 {name}", "args": ["--lab", "script", f"lab/sessions/session34/{name}.json"]})
    j = {"id": "session34 mapping the DUO", "jobs": jobs}
    json.dump(j, open(os.path.join(OUT, "lab_job.json"), "w"), indent=1)
    json.dump(j, open(os.path.join(ROOT, "lab_job.json"), "w"), indent=1)
    print(f"wrote {len(SCRIPTS)} scripts, {len(jobs)} jobs queued")


def records(name):
    out = []
    for p in sorted(glob.glob(os.path.join(ROOT, "lab_results", "lab *.json"))):
        r = json.load(open(p))
        if name + ".json" in r.get("note", ""):
            out.append([(x["op"], bytes.fromhex(x["hex"])) for x in r["results"]])
    return out[-1] if out else None


def h16(x):
    return [struct.unpack_from("<H", x, i)[0] for i in range(0, len(x) - 1, 2)]


def report():
    L = ["# Session 34: mapping the DUO - summary", ""]
    r = records("s34_flashmap")
    if r:
        ff, zero = struct.pack("<I", zlib.crc32(b"\xff" * 0x1000)), struct.pack("<I", zlib.crc32(bytes(0x1000)))
        cls = ["." if x == ff else "0" if x == zero else "#" for o, x in r]
        L += ["## The DUO's flash, 4 KB per character", "", "`#` used, `.` blank (FF), `0` zeros. One row = 64 KB.", "", "```"]
        L += [f"0x{0x08000000 + row * 0x10000:08X}  " + "".join(cls[row * 16:(row + 1) * 16]) for row in range(8)]
        L += ["```", "", f"{cls.count('#')} pages used, {cls.count('.')} blank, {cls.count('0')} zero.", ""]
    r = records("s34_wait2")
    if r:
        crcs = [x for o, x in r if o[0] == "crct"]
        reads = [x for o, x in r if o[0] == "r16" and len(x) == 2]
        a, b = crcs[:64], crcs[64:128]
        bad = [PAGES_2C[i] for i in range(64) if a[i] != b[i]]
        ra, rb = reads[1:33], reads[33:65]
        badr = [0x100 + 0x1000 * k for k in range(32) if ra[k] != rb[k]]
        L += ["## Game ROM at 2-cycle first access", "",
              f"- 4 KB checksums that differ from the games' timing: {len(bad)} of 64" + (": " + ", ".join(f"+{x:#x}" for x in bad[:20]) if bad else ""),
              f"- single reads at page start + 0x100 that differ: {len(badr)} of 32" + (": " + ", ".join(f"+{x:#x}" for x in badr[:20]) if badr else ""), ""]
    r = records("s34_wake")
    if r:
        d = [x.hex(" ") for o, x in r if o[0] == "r8"]
        L += ["## Waking the save chip", "", f"- before the wake read: {'ff ff ff ff (asleep)' if d[0] == 'ff ff ff ff' else 'awake'}",
              f"- straight after it: {'awake' if d[1] != 'ff ff ff ff' else 'still asleep'}",
              f"- after a pause: {'awake' if d[2] != 'ff ff ff ff' else 'asleep'}", ""]
    r = records("s34_banks")
    if r:
        c = [x.hex() for o, x in r if o[0] == "crc"]
        L += ["## Save-chip banks (checksums of each bank's first 4 KB)", "",
              f"- as found: {'bank 0' if c[0] == c[1] else 'bank 1' if c[0] == c[2] else '?'}",
              f"- bank 0 and bank 1 differ: {c[1] != c[2]}",
              f"- after remapping, the chip is in bank {'1 (the bank survives)' if c[3] == c[2] else '0 (reset to bank 0)' if c[3] == c[1] else '?'}",
              f"- switched back to bank 0: {c[4] == c[1]}", ""]
    r = records("s34_maps")
    if r:
        L += ["## Under the game mappings", ""]
        per = 2 + len(CTRL) + 1
        outs = [x for o, x in r if o[0] == "r16" and not (o[1] in ("0x8000000", 0x08000000) and len(x) == 2)]
        for k, m in enumerate((GAME, 0x0007, 0x0001)):
            blk = outs[k * per:(k + 1) * per]
            if len(blk) < per:
                break
            ov, mr, regs, win = blk[0], blk[1], blk[2:2 + len(CTRL)], blk[-1]
            ob = lambda a: ((a >> 1) & 0xFFFF)
            reg_desc = ", ".join(f"{CTRL[i] & 0xFFF:#05x}={'open bus' if h16(v)[0] == ob(CTRL[i]) else hex(h16(v)[0])}" for i, v in enumerate(regs))
            L += [f"### mapping {m:#06x}", "", f"- overlay 0x20-0x2F: {'zeros' if not any(ov) else 'not zero'}; 0x9C reads {mr.hex(' ')}",
                  f"- control area: {reg_desc}",
                  f"- 0x09FE0400: {'open bus' if h16(win)[0] == ob(0x09FE0400) else 'data'}", ""]
    open(os.path.join(OUT, "summary.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    {"write": write, "report": report}[sys.argv[1] if len(sys.argv) > 1 else "write"]()
