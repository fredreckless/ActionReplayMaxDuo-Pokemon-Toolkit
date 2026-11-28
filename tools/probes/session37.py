#!/usr/bin/env python3
"""Session 37: ten follow-up questions, all automatic and read-only.

    python tools/probes/session37.py write | report

 1 s37_save8      16- and 32-bit reads of the save area: one byte repeated?
 2 s37_savemirror the save chip at 0x0E010000, 0x0E100000, 0x0E800000, 0x0F000000, 0x0FFF0000: mirror or not?
 3 s37_sleep      stay mapped and idle ~1, ~4 and ~8 s: does the save chip fall asleep without a remap?
 4 s37_faultrep   session 35's failing pages at 0x0018, five times each, and the bit pattern of one page
 5 s37_fullmirror the whole 512 KB flash against its copy at 0x08080000
 6 s37_ram        the GBA's RAM in 1 KB blocks after a save backup: zero or written (vs the simulator's map)
 7 --list         Datel's storage directory (summarised as counts and sizes only)
 8 20 x restart + s37_garble   the garbled-first-bytes rate
 9 s37_stream*    long streamed reads repeated (and pc_soak.py: 1,000 round trips)
10 pc_soak.py     restart timing, ten times
Writes: mapping register (Datel's values), WAITCNT, the save chip's reset command (a lone F0).
"""
import glob, json, os, re, struct, sys, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, "lab", "sessions", "session37")
sys.path.insert(0, ROOT)
MAP, WAITCNT, DUO, GAME = 0x0800009C, 0x04000204, 0x0120, 0x0101
REST = [("w16", MAP, DUO), ("delay", 0, 0x400)]
MIRRORS = [0x0E000000, 0x0E010000, 0x0E100000, 0x0E800000, 0x0F000000, 0x0FFF0000]
BADPAGES = [0x11, 0x12, 0x1B, 0x27, 0x29, 0x2B]
SLEEPS = [0x400000, 0x1000000, 0x2000000]           # ~1, ~4, ~8 s of delay loop


def gameon():
    return [("w16", MAP, GAME), ("delay", 0, 0x1000), ("r16", 0x08000000, 2), ("w8", 0x0E005555, 0xF0), ("delay", 0, 0x400)]


def s37_save8():
    return gameon() + [("r8", 0x0E000100, 16), ("r16", 0x0E000100, 16), ("r32", 0x0E000100, 16)] + REST


def s37_savemirror():
    return gameon() + [("r8", a + 0x100, 16) for a in MIRRORS] + REST


def s37_sleep():
    ops = gameon() + [("r8", 0x0E000100, 8)]
    for d in SLEEPS:
        ops += [("delay", 0, d), ("r8", 0x0E000100, 8)]
    return ops + REST


def s37_faultrep():
    ops = [("w16", MAP, GAME), ("delay", 0, 0x1000), ("r16", 0x08000000, 2), ("w16", WAITCNT, 0x4317)]
    ops += [("crct", 0x08000000 + p * 0x1000, 0x1000) for p in BADPAGES]
    ops += [("w16", WAITCNT, 0x0018)]
    for _ in range(5):
        ops += [("crct", 0x08000000 + p * 0x1000, 0x1000) for p in BADPAGES]
    ops += [("w16", WAITCNT, 0x4317), ("r16", 0x08029000, 0x1000), ("w16", WAITCNT, 0x0018),
            ("r16", 0x08029000, 0x1000), ("r16", 0x08029000, 0x1000)]
    return ops + [("w16", WAITCNT, 0x0003)] + REST


def s37_fullmirror():
    return [("crct", 0x08000000, 0x80000), ("crct", 0x08080000, 0x80000),
            ("crct", 0x080000A0, 0x80000 - 0xA0 - 0x60), ("crct", 0x080800A0, 0x80000 - 0xA0 - 0x60)]


def s37_ram():
    return [("crct", 0x02000000 + k * 0x400, 0x400) for k in range(256)] + \
           [("crct", 0x03000000 + k * 0x400, 0x400) for k in range(32)]


def s37b_savemirror():
    return gameon() + [("r8", a + 0x8000, 16) for a in MIRRORS] + [("r8", 0x0E018000, 16)] + REST


def s37b_mirrortail():
    return [("r16", 0x0800009C, 2), ("r16", 0x0808009C, 2), ("crct", 0x0807FFA0, 0x60), ("crct", 0x080FFFA0, 0x60),
            ("crct", 0x08000000, 0x9C), ("crct", 0x08080000, 0x9C)]


def s37_garble():
    return [("r8", 0x08000000, 32) for _ in range(8)]


def s37_stream_code():
    return [("r16", 0x08001000, 0x10000)]


def s37_stream_blank():
    return [("r16", 0x08030000, 0x1F000)]


SCRIPTS = {n: f for n, f in globals().items() if n.startswith(("s37_", "s37b_"))}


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
        json.dump({"timeout_s": 400, "ops": [[o[0], hex(o[1]), hex(o[2])] for o in ops]}, open(os.path.join(OUT, name + ".json"), "w"), indent=0)
    J = lambda n, note="": {"id": f"session37 {n}{note}", "args": ["--lab", "script", f"lab/sessions/session37/{n}.json"]}
    jobs = [J("s37_save8"), J("s37_savemirror"), J("s37_sleep"), J("s37_faultrep"), J("s37_fullmirror"),
            {"id": "session37 save backup (before the RAM map)", "args": ["--gba-save"]}, J("s37_ram"),
            {"id": "session37 Datel's storage directory", "args": ["--list"]}]
    for k in range(20):
        jobs += [{"id": f"session37 restart {k + 1}", "args": ["--restart"]}, J("s37_garble", f" after restart {k + 1}")]
    jobs += [J("s37_stream_code", " run 1"), J("s37_stream_code", " run 2"), J("s37_stream_blank", " run 1"), J("s37_stream_blank", " run 2")]
    j = {"id": "session37", "jobs": jobs}
    if "--b" in sys.argv:
        j = {"id": "session37b", "jobs": [J("s37b_savemirror"), J("s37b_mirrortail")]}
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
    L = ["# Session 37 - summary", ""]
    r = records("s37_save8")
    if r:
        b8, b16, b32 = [x for o, x in r[-1] if o[0] in ("r8", "r16", "r32")][1:4] if len(r[-1]) > 3 else [x for o, x in r[-1]][-3:]
        rep16 = all(b16[i] == b16[i + 1] for i in range(0, 16, 2))
        rep32 = all(len(set(b32[i:i + 4])) == 1 for i in range(0, 16, 4))
        L += ["## 1. The 8-bit save bus", "", f"- 16-bit reads give each byte twice: {rep16} (bytes at even addresses: {b16[::2] == b8[::2]})",
              f"- 32-bit reads give each byte four times: {rep32} (bytes at 4-aligned addresses: {b32[::4] == b8[::4]})", ""]
    r = records("s37_savemirror")
    if r:
        d = [x for o, x in r[-1] if o[0] == "r8"]
        L += ["## 2. Save-area mirrors (16 bytes at +0x100 of each)", "",
              "(Inconclusive if these bytes are all zero: see session 37b, which uses a place with data.)", ""]
        for a, x in zip(MIRRORS, d):
            same = x == d[0]
            L.append(f"- {a:#010x}: " + ("the same as 0x0E000000 (mirror)" if same else
                                          "ff (nothing)" if set(x) == {0xFF} else "different"))
        L.append("")
    r = records("s37_sleep")
    if r:
        d = [x for o, x in r[-1] if o[0] == "r8" and len(x) == 8]
        L += ["## 3. Asleep without a remap?", "", f"- awake at the start: {set(d[0]) != {0xFF}}"]
        L += [f"- after ~{s} s idle: {'asleep (ff)' if set(x) == {0xFF} else 'still awake'}" for s, x in zip((1, 4, 8), d[1:])]
        L.append("")
    r = records("s37_faultrep")
    if r:
        c = [x for o, x in r[-1] if o[0] == "crct"]
        ref, runs = c[:6], [c[6 + 6 * k: 12 + 6 * k] for k in range(5)]
        L += ["## 4. 0x0018 faults, five passes over session 35's pages", ""]
        for i, p in enumerate(BADPAGES):
            bad = [k + 1 for k in range(5) if runs[k][i] != ref[i]]
            distinct = len({runs[k][i] for k in range(5)} - {ref[i]})
            L.append(f"- page {p:#04x}: wrong in passes {bad or 'none'}; {distinct} different wrong checksum(s)")
        dumps = [x for o, x in r[-1] if o[0] == "r16" and len(x) == 0x1000]
        if len(dumps) == 3:
            good, f1, f2 = dumps
            diffs1 = [(i, good[i] ^ f1[i]) for i in range(0x1000) if good[i] != f1[i]]
            diffs2 = [(i, good[i] ^ f2[i]) for i in range(0x1000) if good[i] != f2[i]]
            L.append(f"- page 0x29 read twice at 0x0018: {len(diffs1)} and {len(diffs2)} wrong bytes; same places both times: "
                     f"{[i for i, _ in diffs1] == [i for i, _ in diffs2]}")
            L.append(f"  - offsets (first 12): {[hex(i) for i, _ in diffs1[:12]]}; bits flipped: "
                     f"{sorted({b for _, m in diffs1 + diffs2 for b in range(8) if m >> b & 1})}")
        L.append("")
    r = records("s37_fullmirror")
    if r:
        c = [x for o, x in r[-1] if o[0] == "crct"]
        L += ["## 5. The whole flash against its mirror", "", f"- 512 KB at 0x08000000 vs 0x08080000: {'identical' if c[0] == c[1] else 'different'}",
              f"- the same without the header area (0x00-0x9F) and the last 0x60 bytes: {'identical' if c[2] == c[3] else 'different'}", ""]
    r = records("s37_ram")
    if r:
        z = struct.pack("<I", zlib.crc32(bytes(0x400)))
        c = [x for o, x in r[-1] if o[0] == "crct"]
        ew = "".join("." if x == z else "#" for x in c[:256])
        iw = "".join("." if x == z else "#" for x in c[256:])
        L += ["## 6. The GBA's RAM after a save backup (`#` non-zero, `.` zero; 1 KB per character)", "", "```"]
        L += [f"EWRAM 0x{0x02000000 + k * 0x10000:08X}  {ew[k * 64:(k + 1) * 64]}" for k in range(4)]
        L += [f"IWRAM 0x03000000  {iw}", "```", "", f"EWRAM non-zero: {ew.count('#')} KB of 256; IWRAM: {iw.count('#')} KB of 32. "
              "(Non-zero means written since power-on, by anything, including the lab itself at 0x02038000-0x0203AFFF.)", ""]
    r = records("s37b_savemirror")
    if r:
        d = [x for o, x in r[-1] if o[0] == "r8"]
        L += ["## 2b. Save-area mirrors, at +0x8000 (a place with data)", "", f"- 0x0E008000 is {'all zero' if not any(d[0]) else 'data'}"]
        for a, x in zip(MIRRORS[1:] + [0x0E010000], d[1:]):
            L.append(f"- {a + 0x8000:#010x}: {'same (mirror)' if x == d[0] else 'ff' if set(x) == {0xFF} else 'different'}")
        L.append("")
    r = records("s37b_mirrortail")
    if r:
        d = [x for o, x in r[-1]]
        L += ["## 5b. Where the flash and its mirror differ", "", f"- mapping register: {d[0].hex(' ')} vs mirror {d[1].hex(' ')}",
              f"- last 0x60 bytes: {'same' if d[2] == d[3] else 'different'}; first 0x9C bytes: {'same' if d[4] == d[5] else 'different'}", ""]
    g = records("s37_garble")
    if g:
        tot = bad = 0
        for rec in g[-20:]:
            reads = [x for o, x in rec]
            ref = max(set(reads), key=reads.count)
            tot += len(reads); bad += sum(1 for x in reads if x != ref)
        L += ["## 8. Garbled first bytes", "", f"- {len(g[-20:])} restarts, {tot} header reads: {bad} garbled", ""]
    for nm in ("s37_stream_code", "s37_stream_blank"):
        s = records(nm)
        if s:
            crcs = [zlib.crc32(rec[0][1]) for rec in s[-2:]]
            L.append(f"## 9. {nm}: {len(s[-2:])} runs, {len(s[-1][0][1]):,} bytes each, identical: {len(set(crcs)) == 1}")
    log = os.path.join(ROOT, "lab_runner_log.txt")
    if os.path.exists(log):
        txt = open(log, encoding="utf-8", errors="replace").read()
        m = txt.rfind("=== job session37 Datel's storage directory")
        if m >= 0:
            chunk = txt[m:txt.find("=== job", m + 10)]
            n = len(re.findall(r"^\s+\[\s*\d+\]", chunk, re.M))
            types = sorted(set(re.findall(r"type (0x[0-9A-Fa-f]+)", chunk)))
            L += ["", "## 7. Datel's storage directory", "", f"- entries listed: {n}; file types: {', '.join(types) or 'see the log'} "
                  "(names and contents not reproduced here)"]
        times = [float(x) for x in re.findall(r"=== job session37 (?:s37_stream_code|s37_stream_blank)[^\n]*\n(?:.*\n)*?exit code 0, took ([\d.]+) s", txt)]
        if times:
            L.append(f"\nStream job times: {', '.join(f'{t:.1f} s' for t in times)}")
    pc = os.path.join(OUT, "pc_soak.txt")
    if os.path.exists(pc):
        L += ["", "## 9-10. PC-side soak", "", "```", open(pc, encoding="utf-8").read().strip(), "```"]
    open(os.path.join(OUT, "summary.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    {"write": write, "report": report}[sys.argv[1] if len(sys.argv) > 1 else "write"]()
