#!/usr/bin/env python3
"""Live view, stage B (session 38): after Fred has started Ruby from Datel's own menu with one code,
read back the 8 KB block Datel wrote, read-only, and check the reconstruction (docs/AR_ENGINE.md).

    python tools/probes/stage_b.py write      # the lab script, queued in lab_job.json
    python tools/probes/stage_b.py report     # -> lab/sessions/session38/summary.md

Checks: the trampoline at +0x20 matches one of Datel's (and holds the game's two original halfwords),
the engine at +0x400 is Datel's (from your own image), the code list at +0x9C0 starts with a master code
(hook address, hook type), and whether the header overlay (0x08000020-0x9B, read with the DUO mapped)
now shows the block's +0x20. Nothing of Datel's or the game's goes into the summary except addresses
and yes/no answers.
"""
import glob, json, os, struct, sys, zlib
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, "lab", "sessions", "session38")
sys.path.insert(0, ROOT)
B = 0x08000000


def ops():
    return [("w16", 0x04000204, 0x0003), ("r16", 0x08020000, 0x2000), ("r16", 0x08000000, 0xC0),
            ("r16", 0x0808009C, 2)]


def write():
    import maxduo_saves as M
    o = ops(); M.lab_validate(o)
    os.makedirs(OUT, exist_ok=True)
    json.dump({"timeout_s": 300, "ops": [[x[0], hex(x[1]), hex(x[2])] for x in o]}, open(os.path.join(OUT, "s38_block.json"), "w"), indent=0)
    j = {"id": "session38 stage B", "jobs": [{"id": "session38 the AR block after a start with codes",
                                                "args": ["--lab", "script", "lab/sessions/session38/s38_block.json"]}]}
    json.dump(j, open(os.path.join(OUT, "lab_job.json"), "w"), indent=1)
    json.dump(j, open(os.path.join(ROOT, "lab_job.json"), "w"), indent=1)
    print("queued session 38 (stage B)")


def report():
    recs = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(ROOT, "lab_results", "lab *.json")))
            if "s38_block.json" in json.load(open(p)).get("note", "")]
    if not recs:
        raise SystemExit("no session 38 result yet")
    res = [bytes.fromhex(r["hex"]) for r in recs[-1]["results"]]
    blk, head = res[0], res[1]
    fw = open(os.path.join(ROOT, "firmware", "build", "fw.bin"), "rb").read()
    eng = fw[0x0802E510 - B:0x0802E510 - B + 0x5B4]
    L = ["# Session 38 (live view, stage B) - summary", ""]
    L.append(f"- block blank: {set(blk) <= {0xFF}}, zeros: {not any(blk)}")
    L.append(f"- engine at +0x400 is Datel's: {blk[0x400:0x400 + 0x5B4] == eng}")
    tramps = {t: fw[a - B:a - B + 0x2C] for t, a in ((0, 0x0800D168), (1, 0x0800D194), (2, 0x0800D1CC))}
    m = [t for t, x in tramps.items() if blk[0x20:0x20 + 0x18] == x[:0x18]]
    L.append(f"- trampoline at +0x20 matches Datel's routine(s): {m or 'none of the first three (compare by hand)'}")
    a, v = struct.unpack_from("<II", blk, 0x9C0)
    is_master = (a >> 27 & 7) == 0 and (a >> 30) == 3 and (a >> 25 & 3) == 2
    L.append(f"- first code at +0x9C0: {'a master code' if is_master else 'not a master code'}"
             + (f": hook address {0x08000000 | (a & 0x1FFFFFF):#010x}, hook type {v & 0xFF}, "
                f"codes per call {v >> 8 & 0x7F}, bit 15 {v >> 15 & 1}" if is_master else ""))
    n = 0
    while n < 200 and struct.unpack_from("<II", blk, 0x9C0 + 8 * n) != (0, 0):
        n += 1
    L.append(f"- codes in the list: {n}")
    L.append(f"- header overlay with the DUO mapped shows the block's +0x20: {head[0x20:0x9C] == blk[0x20:0x9C]}"
             f" (all zero: {not any(head[0x20:0x9C])}); 0x0808009C reads {res[2].hex(' ')}")
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "summary.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    {"write": write, "report": report}[sys.argv[1] if len(sys.argv) > 1 else "write"]()
