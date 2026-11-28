#!/usr/bin/env python3
"""Session 33: follow-ups to session 32, all automatic (no one at the console), all read-only.

    python tools/probes/session33.py write     # scripts + lab_job.json (queued for lab_runner)
    python tools/probes/session33.py report    # -> lab/sessions/session33/summary.md

  s33_reset      the Sanyo chip was left in ID mode by AA-55-F0: does F0 at 0x5555 bring it back?
  (cart report)  re-run after the reset: was "two identical 32 KB halves" just the stuck ID mode?
  s33_openbus    open bus at each width (8/16/32-bit) and odd addresses, DUO and game mapped
  s33_overlay    does the header overlay repeat in the flash's mirror at 0x08080000? (summary only)
  s33_idpersist  does ID mode survive remapping the cartridge out and back in?
  s33_waitrand   wait states with NON-sequential reads (session 32's sequential checksum couldn't see
                 the first-access fault): 64 scattered reads, DUO flash and game, 16 WAITCNT settings
  s33_ctrlwatch  the decoded control registers sampled over ~2 s: does anything move on its own?
  restart x3 + s33_garble   three restarts, each followed by 16 header reads
  s33_speed_ff   16 KB of nearly blank flash, timed, for the compressible half of the speed model
Writes only the mapping register (Datel's values), WAITCNT, and the save chip's ID/reset commands
at 0x5555/0x2AAA (no new save bytes are touched).
"""
import glob, json, os, struct, sys, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, "lab", "sessions", "session33")
sys.path.insert(0, ROOT)
MAP, WAITCNT, DUO, GAME = 0x0800009C, 0x04000204, 0x0120, 0x0101
WAITS = [0x0000, 0x0004, 0x0008, 0x000C, 0x0010, 0x0014, 0x0018, 0x001C,
         0x4000, 0x4004, 0x4008, 0x400C, 0x4010, 0x4014, 0x4018, 0x401C]
SCATTER = [0x100 + ((k * 0x5E7B) & 0x3FFFE) for k in range(32)]
REST = [("w16", MAP, DUO), ("delay", 0, 0x400)]
GAMEON = [("w16", MAP, GAME), ("delay", 0, 0x1000), ("r16", 0x08000000, 2)]


def s33_reset():
    return GAMEON + [("r8", 0x0E000000, 8), ("w8", 0x0E005555, 0xF0), ("delay", 0, 0x1000),
                     ("r8", 0x0E000000, 8), ("r8", 0x0E008000, 8)] + REST


def s33_openbus():
    ops = []
    for m in (DUO, GAME):
        ops += [("w16", MAP, m), ("delay", 0, 0x1000)]
        for a in (0x08100000, 0x09000000, 0x09F00002):
            ops += [("r8", a, 8), ("r8", a + 1, 7), ("r16", a, 8), ("r32", a, 16)]
    return ops + REST


def s33_overlay():
    return [("r8", 0x08000000, 0xC0), ("r8", 0x08080000, 0xC0), ("r16", 0x0808009C, 2)]


def s33_idpersist():
    enter = [("w8", 0x0E005555, 0xAA), ("w8", 0x0E002AAA, 0x55), ("w8", 0x0E005555, 0x90), ("delay", 0, 0x400)]
    return (GAMEON + enter + [("r8", 0x0E000000, 2), ("w16", MAP, DUO), ("delay", 0, 0x4000),
            ("w16", MAP, GAME), ("delay", 0, 0x1000), ("r8", 0x0E000000, 2), ("r16", 0x08000000, 2),
            ("r8", 0x0E000000, 2), ("w8", 0x0E005555, 0xF0), ("delay", 0, 0x1000), ("r8", 0x0E000000, 4)] + REST)


def _waitrand(m):
    ops = [("w16", MAP, m), ("delay", 0, 0x1000), ("r16", 0x08000000, 2)]
    for w in WAITS:
        ops += [("w16", WAITCNT, w)] + [("r16", 0x08000000 + o, 2) for o in SCATTER]
    return ops + [("w16", WAITCNT, 0x0003)] + REST


def s33_waitrand_duo():
    return _waitrand(DUO)


def s33_waitrand_game():
    return _waitrand(GAME)


def s33_ctrlwatch():
    return [("sample16", a, 64 | (40 << 16)) for a in (0x09FE0000, 0x09FE0080, 0x09FE0160, 0x09FE0180, 0x09FE01A0, 0x09FE01E0)]


def s33_garble():
    return [("r8", 0x08000000, 32) for _ in range(16)]


def s33_speed_ff():
    return [("r16", 0x0803C000, 0x4000)]


SCRIPTS = {"s33_reset": s33_reset, "s33_openbus": s33_openbus, "s33_overlay": s33_overlay,
           "s33_idpersist": s33_idpersist, "s33_waitrand_duo": s33_waitrand_duo, "s33_waitrand_game": s33_waitrand_game, "s33_ctrlwatch": s33_ctrlwatch,
           "s33_garble": s33_garble, "s33_speed_ff": s33_speed_ff}


def build(name):
    import maxduo_saves as M
    ops = [("w16", WAITCNT, 0x0003)] + SCRIPTS[name]()
    M.lab_validate(ops)
    return ops


def job(name, label):
    return {"id": f"session33 {name}: {label}", "args": ["--lab", "script", f"lab/sessions/session33/{name}.json"]}


def write():
    os.makedirs(OUT, exist_ok=True)
    for name in SCRIPTS:
        ops = build(name)
        json.dump({"timeout_s": 300, "ops": [[o[0], hex(o[1]), hex(o[2])] for o in ops]}, open(os.path.join(OUT, name + ".json"), "w"), indent=0)
    jobs = [job("s33_reset", "leave ID mode with F0 at 0x5555"),
            {"id": "session33 cartridge report after the reset", "args": ["--cart-report"]},
            job("s33_openbus", "open bus at each width"), job("s33_overlay", "overlay in the mirror"),
            job("s33_idpersist", "ID mode across remapping"), job("s33_waitrand_duo", "scattered DUO flash reads x 16 wait states"),
            job("s33_waitrand_game", "scattered game ROM reads x 16 wait states"),
            job("s33_ctrlwatch", "control registers over time")]
    for k in range(3):
        jobs += [{"id": f"session33 restart {k + 1}", "args": ["--restart"]}, job("s33_garble", f"header reads after restart {k + 1}")]
    jobs.append(job("s33_speed_ff", "16 KB nearly blank, timed"))
    j = {"id": "session33 automatic follow-ups", "jobs": jobs}
    json.dump(j, open(os.path.join(OUT, "lab_job.json"), "w"), indent=1)
    json.dump(j, open(os.path.join(ROOT, "lab_job.json"), "w"), indent=1)
    print(f"wrote {len(SCRIPTS)} scripts, {len(jobs)} jobs queued")


def records(name):
    out = []
    for p in sorted(glob.glob(os.path.join(ROOT, "lab_results", "lab *.json"))):
        r = json.load(open(p))
        if name + ".json" in r.get("note", ""):
            out.append([(x["op"], bytes.fromhex(x["hex"])) for x in r["results"]])
    return out


def report():
    L = ["# Session 33: automatic follow-ups - summary", ""]
    r = records("s33_reset")
    if r:
        d = [x for o, x in r[-1]]
        L += ["## Leaving ID mode with F0 at 0x5555", "", f"- before: {d[1].hex(' ')}", f"- after F0 at 0x5555: {d[2].hex(' ')} "
              f"(bank start) / {d[3].hex(' ')} (32 KB in)", "- verdict: " + ("**out of ID mode**" if d[2][:2] != d[1][:2] else "still in ID mode"), ""]
    r = records("s33_openbus")
    if r:
        L += ["## Open bus by width", ""]
        for k, (o, x) in enumerate(r[-1]):
            mapping = "DUO" if k < len(r[-1]) // 2 else "game"
            a = int(o[1], 0) if isinstance(o[1], str) else o[1]
            ob = bytes(((((a + i) & ~1) >> 1 & 0xFFFF) >> (8 * ((a + i) & 1))) & 0xFF for i in range(len(x)))
            shown = x.hex(" ") if x[:4] in (ob[:4],) or len(set(x)) == 1 or o[0] == "r32" and x[:2] == x[2:4] else "data (not shown)"
            L.append(f"- {mapping} mapped, {o[0]} at {a:#010x}: {shown}")
        L.append("")
    r = records("s33_overlay")
    if r:
        d = [x for o, x in r[-1]]
        a, b = d[0], d[1]
        L += ["## The overlay in the mirror", "", f"- 0x08000020-0x9F at +0: {'all zero' if not any(a[0x20:0x9C]) else 'not zero'}",
              f"- the same bytes at +512 KB: {'all zero (the overlay repeats)' if not any(b[0x20:0x9C]) else 'not zero (no overlay in the mirror)'}",
              f"- 0x0808009C reads {d[2].hex(' ')} (0x0800009C, the mapping register, reads f0 0f)",
              f"- the rest of the first 0xC0 bytes match: {a[:0x20] == b[:0x20] and a[0xA0:] == b[0xA0:]}", ""]
    r = records("s33_idpersist")
    if r:
        d = [x.hex(' ') for o, x in r[-1] if o[0] == "r8"]
        L += ["## ID mode across remapping", "", f"- in ID mode: {d[0]}", f"- after DUO mapped and game mapped again (no ROM read yet): {d[1]}",
              f"- after a ROM read: {d[2]}", f"- after F0 at 0x5555: {d[3]}", ""]
    for nm, label in (("s33_waitrand_duo", "DUO flash"), ("s33_waitrand_game", "game ROM")):
        r = records(nm)
        if not r:
            continue
        vals = [x for o, x in r[-1] if o[0] == "r16"][1:]
        per = len(SCATTER)
        blocks = [vals[k * per:(k + 1) * per] for k in range(len(WAITS))]
        ref = blocks[0]
        L += [f"## Scattered reads, {label}", "", ", ".join(
            f"{w:#06x} {'ok' if b == ref else str(sum(1 for x, y in zip(b, ref) if x != y)) + ' wrong'}" for w, b in zip(WAITS, blocks)), ""]
    r = records("s33_ctrlwatch")
    if r:
        L += ["## Control registers over time", ""]
        for o, x in r[-1]:
            v = sorted({struct.unpack_from("<H", x, i)[0] for i in range(0, len(x), 2)})
            L.append(f"- {o[1]}: {', '.join(hex(y) for y in v)}")
        L.append("")
    r = records("s33_garble")
    if r:
        L += ["## Header reads after three restarts", ""]
        for k, rec in enumerate(r[-3:]):
            reads = [x for o, x in rec]
            ref = max(set(reads), key=reads.count)
            L.append(f"- restart {k + 1}: {sum(1 for x in reads if x != ref)} of {len(reads)} reads differ")
        L.append("")
    path = os.path.join(OUT, "summary.md")
    open(path, "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    {"write": write, "report": report}[sys.argv[1] if len(sys.argv) > 1 else "write"]()
