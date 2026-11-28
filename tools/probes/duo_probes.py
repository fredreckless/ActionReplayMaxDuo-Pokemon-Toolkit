#!/usr/bin/env python3
"""Session 32: read-only probes of the MAX DUO's hardware, planned from Datel's own register use.

    python tools/probes/duo_probes.py plan            # what each probe asks, and why it is safe
    python tools/probes/duo_probes.py write [--queue] # the lab scripts -> lab/sessions/session32/
                                                      #   (--queue also writes lab_job.json for lab_runner)
    python tools/probes/duo_probes.py usb             # PC side only: descriptors and packet timing
    python tools/probes/duo_probes.py report          # analyse lab_results/ -> session32/summary.md

Every hardware probe is an ordinary lab script (see lab/README.md): reads, samples and delays,
plus the only writes the lab allows - the mapping register (Datel's own values 0x0120, 0x0101,
0x0007, 0x0001) and WAITCNT. The PC validates each script and the GBA-side interpreter enforces
the same rules again. The summary keeps only addresses, values of registers, checksums and
blank/used counts: no bytes of Datel's firmware or stored data leave lab_results/ (git-ignored).

Nothing here runs by itself: Fred runs `lab_runner.py` once he has said yes.
"""
import glob, json, os, struct, sys, time, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, "lab", "sessions", "session32")
sys.path.insert(0, ROOT)

MAP, WAITCNT = 0x0800009C, 0x04000204
DUO_MAP, GAME_MAP = 0x0120, 0x0101
CTRL = 0x09FE0000
LINK_IN, LINK_OUT = 0x09FE01C0, 0x09FE01E0

# Every control register Datel's 1.06 firmware loads (tools/probes/fw_regscan.py), with what its
# code does there. "W" registers are written only; reading them back is the question.
DATEL_REGS = [   # (register, how Datel's code uses it, what that code appears to do - interpretation)
    (0x09FE0000, "W", "an address in halfwords, low half (routine 0x0800C750 and others)"),
    (0x09FE0020, "W", "the same address, high half (base + 0x20)"),
    (0x09FE0040, "W", "a 16-bit value written with it"),
    (0x09FE0060, "W", "slot A value (the 4-way routine at 0x0802E700)"),
    (0x09FE0080, "W", "a second address, low half"),
    (0x09FE00A0, "W", "the second address, high half (base + 0x20)"),
    (0x09FE00C0, "W", "written after it"),
    (0x09FE00E0, "W", "slot B value"),
    (0x09FE0100, "W", "slot A address, low half"),
    (0x09FE0120, "W", "slot A address, high half"),
    (0x09FE0160, "R", "variant: 0 on this DUO; chooses how the AT switch is read"),
    (0x09FE0180, "RW", "read, and cleared to 0, by the same routines"),
    (0x09FE01A0, "RW", "read and written by the same routines"),
    (0x09FE01C0, "R", "LINK_IN: USB byte, strobe bit 8; AT switch bits 9/13/14; inputs bits 10 and 12"),
    (0x09FE01E0, "W", "LINK_OUT: GBA byte, strobe bit 8; bit-banged serial on bits 10-12"),
    (0x09FE0200, "W", "slot B address, low half"),
    (0x09FE0220, "W", "slot B address, high half"),
    (0x09FE0240, "W", "slot C value"),
    (0x09FE0260, "W", "slot D value"),
    (0x09FE0280, "W", "slot C address, low half"),
    (0x09FE02A0, "W", "slot C address, high half"),
    (0x09FE02C0, "W", "slot D address, low half"),
    (0x09FE02E0, "W", "slot D address, high half"),
    (0x09FFE140, "W", "written 0x0FF0 with the DUO mapping; reads 0xF0A0 (22 Oct)"),
]


def _restore():
    return [("w16", MAP, DUO_MAP), ("delay", 0, 0x400)]


def p_regs():
    """A. One read of every register Datel uses, twice, then LINK_IN sampled 64 times."""
    ops = []
    for _ in range(2):
        ops += [("r16", a, 2) for a, _, _ in DATEL_REGS]
    ops.append(("sample16", LINK_IN, 64 | (1 << 16)))
    return ops


def p_decode():
    """B. How the Actel decodes the control area: every 0x20 bytes over its first 4 KB, then the
    known registers repeated at higher address bits (are 0x09FE01C0 + 0x1000/0x10000 ... mirrors?)."""
    ops = [("r16", CTRL + o, 2) for o in range(0, 0x1000, 0x20)]
    for base in (LINK_IN, 0x09FE0160):
        ops += [("r16", base + k, 2) for k in (0x2, 0x400, 0x800, 0x1000, 0x2000, 0x4000, 0x8000, 0x10000, 0x18000)]
    ops += [("r16", 0x09FFE140 + k, 2) for k in (-0x10000, -0x8000, -0x1000, -0x100, -0x40, 0x2, 0x20, 0x100, 0x1000)]
    ops += [("r16", 0x09FF0000 + o, 2) for o in range(0, 0x10000, 0x1000)]
    return ops


def p_window():
    """C. The window Datel jumps into (Thumb code at 0x09FE0400, entered with mapping 0x67, which
    the lab does not allow): what reads there with the DUO's own mapping. Summarised, not kept."""
    return [("r16", 0x09FE0400, 0x400)]


def p_flash():
    """D. The two stretches of the DUO's flash nobody has described: after the firmware image and
    after Datel's storage. Summarised (blank or not, checksum), not kept."""
    return [("r16", 0x0802EAC4, 0x08030000 - 0x0802EAC4), ("r16", 0x0803C000, 0x4000)]


def p_busmap():
    """E. The whole cartridge space at 1 MB steps, with the DUO mapped and with the game mapped:
    is there any other window (the DS slot?) besides the flash, the game and the control area?"""
    ops = []
    for m in (DUO_MAP, GAME_MAP):
        ops += [("w16", MAP, m), ("delay", 0, 0x1000)]
        ops += [("r16", 0x08000000 + mb * 0x100000 + 0x1000, 4) for mb in range(32) if mb != 31]
        ops += [("r16", a, 4) for a in (0x09F00000, 0x09FC0000, 0x09FD0000, 0x09FDFFF0)]
        ops += _restore()
    return ops


def p_switch():
    """F. LINK_IN for about 20 s (2,000 samples): flip the AT switch OFF and ON, and insert or remove
    a DS card if you have one, while it runs. Which bits move?"""
    return [("sample16", LINK_IN, 2000 | (66 << 16))]   # ~20 s (the scope formula)


PROBES = {
    "p_regs": (p_regs, "Can Datel's write-only registers be read back? What do they hold at rest?"),
    "p_decode": (p_decode, "Which address bits does the Actel decode? Are there registers Datel never touches?"),
    "p_window": (p_window, "Is anything visible at 0x09FE0400, the code window, under the DUO's mapping?"),
    "p_flash": (p_flash, "Are 0x0802EAC4-0x0802FFFF and 0x0803C000-0x0803FFFF blank?"),
    "p_busmap": (p_busmap, "Is anything else mapped in the cartridge space?"),
    "p_switch": (p_switch, "Which LINK_IN bits follow the AT switch and a DS card? (needs you at the console)"),
}


def build(name):
    import maxduo_saves as M
    ops = [("w16", WAITCNT, 0x0003)] + PROBES[name][0]() + _restore()
    M.lab_validate(ops)
    return ops


def cmd_plan():
    print(__doc__.split("\n\n")[0])
    for name, (fn, q) in PROBES.items():
        ops = build(name)
        reads = sum(1 for o in ops if o[0].startswith(("r", "sample")))
        print(f"\n{name}: {q}\n  {fn.__doc__.strip().splitlines()[0]}\n  {len(ops)} operations, {reads} reads; "
              f"writes: {sorted({hex(o[2]) for o in ops if o[0] == 'w16' and o[1] == MAP}) or 'none'} to the mapping register")
    print("\nusb: descriptors (standard GET_DESCRIPTOR requests) and 200 HELLO round trips, timed on the PC.")


def cmd_write(queue):
    os.makedirs(OUT, exist_ok=True)
    jobs = []
    for name in PROBES:
        ops = build(name)
        path = os.path.join(OUT, name + ".json")
        spec = {"timeout_s": 120 if name != "p_switch" else 240, "ops": [[o[0], hex(o[1]), hex(o[2])] for o in ops]}
        json.dump(spec, open(path, "w"), indent=0)
        jobs.append({"id": f"{name}: {PROBES[name][1]}", "args": ["--lab", "script", f"lab/sessions/session32/{name}.json"]})
    job = {"id": "session32 read-only hardware probes", "jobs": jobs}
    json.dump(job, open(os.path.join(OUT, "lab_job.json"), "w"), indent=1)
    if queue:
        json.dump(job, open(os.path.join(ROOT, "lab_job.json"), "w"), indent=1)
    print(f"wrote {len(jobs)} scripts to lab/sessions/session32/" + (" and queued them in lab_job.json" if queue else ""))


def cmd_usb():
    import maxduo_saves as M
    t = M.UsbTransport()
    d = t.dev
    print(f"device: USB {d.bcdUSB:#06x}, class {d.bDeviceClass}, max packet 0 = {d.bMaxPacketSize0}, "
          f"VID:PID {d.idVendor:04X}:{d.idProduct:04X}, release {d.bcdDevice:#06x}")
    for name in ("iManufacturer", "iProduct", "iSerialNumber"):
        idx = getattr(d, name)
        try:
            s = t.usb.util.get_string(d, idx) if idx else None
        except Exception as e:
            s = f"(unreadable: {e})"
        print(f"  {name}: {idx} {s!r}")
    for cfg in d:
        print(f"config {cfg.bConfigurationValue}: attributes {cfg.bmAttributes:#04x}, max power {cfg.bMaxPower * 2} mA")
        for intf in cfg:
            print(f"  interface {intf.bInterfaceNumber}: class {intf.bInterfaceClass}/{intf.bInterfaceSubClass}/{intf.bInterfaceProtocol}")
            for ep in intf:
                print(f"    endpoint {ep.bEndpointAddress:#04x}: attributes {ep.bmAttributes:#04x}, "
                      f"max packet {ep.wMaxPacketSize}, interval {ep.bInterval} ms")
    duo = M.MaxDuo(t)
    times = []
    for _ in range(200):
        t0 = time.perf_counter()
        duo.hello()
        times.append((time.perf_counter() - t0) * 1000)
    times.sort()
    print(f"HELLO round trip over 200: min {times[0]:.2f} ms, median {times[100]:.2f} ms, "
          f"90% {times[180]:.2f} ms, max {times[-1]:.2f} ms")
    hist = {}
    for x in times:
        hist[round(x)] = hist.get(round(x), 0) + 1
    print("  ms: count  " + "  ".join(f"{k}:{v}" for k, v in sorted(hist.items())))
    t.close()


def _latest(name):
    found = []
    for path in glob.glob(os.path.join(ROOT, "lab_results", "lab *.json")):
        rec = json.load(open(path))
        if name + ".json" in rec.get("note", ""):
            found.append(path)
    return json.load(open(sorted(found)[-1])) if found else None


def _vals(hexstr):
    b = bytes.fromhex(hexstr)
    return [struct.unpack_from("<H", b, i)[0] for i in range(0, len(b) - 1, 2)]


def summarise(name, rec):
    res = [(r["op"], bytes.fromhex(r["hex"])) for r in rec["results"]]
    out = []
    if name == "p_regs":
        n = len(DATEL_REGS)
        out.append("| Register | Datel | 1st read | 2nd read | Note |\n|---|---|---|---|---|")
        for i, (a, kind, note) in enumerate(DATEL_REGS):
            v1, v2 = _vals(res[i][1].hex())[0], _vals(res[n + i][1].hex())[0]
            out.append(f"| {a:#010x} | {kind} | {v1:#06x} | {v2:#06x} | {note} |")
        s = _vals(res[2 * n][1].hex())
        out.append(f"\nLINK_IN over 64 samples: {sorted(set(hex(x) for x in s))}")
    elif name == "p_decode":
        vals = [(int(o[1], 0) if isinstance(o[1], str) else o[1], _vals(d.hex())[0]) for o, d in res]
        common = max(set(v for _, v in vals), key=[v for _, v in vals].count)
        out.append(f"Most common value (background): {common:#06x}. Addresses that differ:")
        out += [f"- {a:#010x}: {v:#06x}" for a, v in vals if v != common]
    elif name in ("p_window", "p_flash"):
        for o, d in res:
            a = int(o[1], 0) if isinstance(o[1], str) else o[1]
            ff = d.count(0xFF) * 100 // max(len(d), 1)
            zero = d.count(0) * 100 // max(len(d), 1)
            out.append(f"- {a:#010x} + {len(d):#x}: {ff}% 0xFF, {zero}% 0x00, {len(set(d))} distinct byte values, "
                       f"crc {zlib.crc32(d):08X}" + (" - BLANK" if ff == 100 else ""))
    elif name == "p_busmap":
        for o, d in res:
            a = int(o[1], 0) if isinstance(o[1], str) else o[1]
            if o[0] == "r16":
                v = _vals(d.hex())
                out.append(f"- {a:#010x}: {' '.join(f'{x:04x}' for x in v)}" +
                           ("  (open bus: address bits)" if v[0] == (a >> 1) & 0xFFFF else ""))
    elif name == "p_switch":
        s = _vals(res[0][1].hex())
        runs, last = [], None
        for i, v in enumerate(s):
            if v != last:
                runs.append((i, v)); last = v
        moved = 0
        for x in s:
            moved |= x ^ s[0]
        out.append(f"{len(runs)} runs; bits that changed: {moved:#06x} -> "
                   f"{[b for b in range(16) if moved >> b & 1]}")
        out += [f"- from sample {i}: {v:#06x}" for i, v in runs[:40]]
    return "\n".join(out)


def cmd_report():
    lines = ["# Session 32: read-only hardware probes - summary", "",
             "Made by `tools/probes/duo_probes.py report` from lab_results/ (raw data stays there).", ""]
    for name, (fn, q) in PROBES.items():
        rec = _latest(name)
        lines += [f"## {name}: {q}", ""]
        lines.append(summarise(name, rec) if rec else "_not run yet_")
        lines.append("")
    path = os.path.join(OUT, "summary.md")
    os.makedirs(OUT, exist_ok=True)
    open(path, "w", encoding="utf-8").write("\n".join(lines))
    print("\n".join(lines))
    print(f"\n-> {os.path.relpath(path, ROOT)}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "plan"
    {"plan": cmd_plan, "write": lambda: cmd_write("--queue" in sys.argv), "usb": cmd_usb, "report": cmd_report}[cmd]()
