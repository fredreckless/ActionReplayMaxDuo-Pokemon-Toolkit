#!/usr/bin/env python3
"""An atlas of Datel's MAX DUO firmware, built offline from your own copy. Addresses only.

    python tools/probes/fw_map.py [firmware/build/fw.bin] [--compare firmware/build/fw_v42.bin]

1. The USB command table (0x080074A8, commands 0x02-0x27): each command's handler, which handlers
   are shared, and which slots are Datel's "unknown command".
2. The screen table (0x0802AD80): each screen's enter/update/leave routines.
3. Who calls the hardware: every BL caller of the routines that touch the DUO's registers
   (tools/probes/fw_regscan.py finds those), so each register can be tied to a feature.
4. The image's shape: blank stretches, the padding Reckless uses, and an ARM/Thumb estimate.
5. With --compare: every 4-byte word that differs, grouped into runs, to show a Reckless build
   changes only the padding, command-table slots and a few pointers.
Nothing touches hardware, and nothing of Datel's is printed except addresses and counts.
"""
import collections, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
BASE = 0x08000000
JUMPTABLE, FIRST_CMD, LAST_CMD = 0x080074A8, 0x02, 0x27
SCREENS = 0x0802AD80
UNKNOWN = 0x08007572
PAD = (0x0801E7C2, 0x0801FD90)
HW_ROUTINES = {          # from fw_regscan and REGISTERS.md
    0x0800BA80: "map the DUO back", 0x0800BAF0: "read AR switch", 0x0800BB2C: "read AR button",
    0x0800BB3C: "read variant", 0x0800BB54: "SPI select", 0x0800BB8C: "SPI clock",
    0x0800BBC4: "SPI data out", 0x0800BBFC: "SPI data in", 0x0800BC0C: "SPI byte out",
    0x0800BC3C: "SPI byte in", 0x0800C1DC: "packet waiting?", 0x0800C1FC: "receive packet",
    0x0800C29C: "send packet", 0x0800D10C: "read from game", 0x0802E700: "patch slot A-D",
}


def word(fw, a):
    return struct.unpack_from("<I", fw, a - BASE)[0]


def is_code_ptr(fw, v):
    return BASE <= (v & ~1) < BASE + len(fw)


def bl_targets(fw):
    """Every Thumb BL pair: caller address -> target."""
    out = []
    for a in range(0, len(fw) - 3, 2):
        h1, h2 = struct.unpack_from("<HH", fw, a)
        if h1 & 0xF800 == 0xF000 and h2 & 0xF800 == 0xF800:
            off = ((h1 & 0x7FF) << 12) | ((h2 & 0x7FF) << 1)
            if off & 0x400000:
                off -= 0x800000
            t = BASE + a + 4 + off
            if BASE <= t < BASE + len(fw):
                out.append((BASE + a, t))
    return out


def enclosing(starts, addr):
    """The nearest routine start (a 'push {.., lr}') at or below addr."""
    lo, hi = 0, len(starts) - 1
    best = None
    while lo <= hi:
        mid = (lo + hi) // 2
        if starts[mid] <= addr:
            best = starts[mid]; lo = mid + 1
        else:
            hi = mid - 1
    return best


def routine_starts(fw):
    s = []
    for a in range(0, len(fw) - 1, 2):
        h = struct.unpack_from("<H", fw, a)[0]
        if h & 0xFF00 == 0xB500:          # push {..., lr}
            s.append(BASE + a)
    return s


def main():
    argv = sys.argv[1:]
    cmp_path = None
    if "--compare" in argv:
        i = argv.index("--compare"); cmp_path = argv[i + 1]; del argv[i:i + 2]
    args = [a for a in argv if not a.startswith("--")]
    path = args[0] if args else os.path.join(HERE, "..", "..", "firmware", "build", "fw.bin")
    fw = open(path, "rb").read()
    print(f"{os.path.basename(path)}: {len(fw):,} bytes (0x{BASE:08X}-0x{BASE + len(fw) - 1:08X})\n")

    print("1. USB command table at 0x080074A8")
    handlers = collections.defaultdict(list)
    for cmd in range(FIRST_CMD, LAST_CMD + 1):
        handlers[word(fw, JUMPTABLE + (cmd - FIRST_CMD) * 4)].append(cmd)
    for h, cmds in sorted(handlers.items(), key=lambda kv: kv[1][0]):
        label = "unknown command" if h == UNKNOWN else ""
        print(f"   {' '.join(f'{c:02X}' for c in cmds):40s} -> {h:#010x} {label}")
    free = handlers.get(UNKNOWN, [])
    print(f"   {len(free)} slots answer 'unknown command': {' '.join(f'{c:02X}' for c in free)}\n")

    print("2. Screen table at 0x0802AD80 (enter, update, leave)")
    n = 0
    while n < 64:
        e = [word(fw, SCREENS + n * 12 + k * 4) for k in range(3)]
        if not all(is_code_ptr(fw, v) or v == 0 for v in e) or not any(e):
            break
        print(f"   screen {n:2d}: " + "  ".join(f"{v:#010x}" if v else "-" * 10 for v in e))
        n += 1
    print(f"   {n} screens\n")

    print("3. Who calls the hardware routines")
    starts = routine_starts(fw)
    calls = collections.defaultdict(set)
    for site, t in bl_targets(fw):
        if t in HW_ROUTINES:
            calls[t].add(enclosing(starts, site) or site)
    for t, name in HW_ROUTINES.items():
        c = sorted(calls.get(t, ()))
        print(f"   {t:#010x} {name:18s} called from {len(c):2d} routine(s): "
              + " ".join(f"{x:08x}" for x in c[:8]) + (" ..." if len(c) > 8 else ""))
    print()

    print("4. Shape of the image")
    run, blanks = 0, []
    for i, b in enumerate(fw + b"\0"):
        if b == 0xFF:
            run += 1
        else:
            if run >= 256:
                blanks.append((BASE + i - run, run))
            run = 0
    for a, n in blanks:
        tag = "  <- the padding Reckless uses" if a <= PAD[0] < a + n or PAD[0] <= a < PAD[1] else ""
        print(f"   blank (0xFF) {a:#010x}-{a + n - 1:#010x} ({n:,} bytes){tag}")
    arm = sum(1 for i in range(0, len(fw) - 3, 4) if fw[i + 3] in (0xE5, 0xE3, 0xE1, 0xE2, 0xEA, 0xEB, 0xE8, 0xE9))
    print(f"   words that look like unconditional ARM instructions: {arm:,} of {len(fw) // 4:,} "
          f"(the rest is Thumb code and data)")
    print(f"   routine starts (push {{.., lr}}): {len(starts):,}; BL calls: {len(bl_targets(fw)):,}\n")

    if cmp_path:
        other = open(cmp_path, "rb").read()
        print(f"5. Words that differ in {os.path.basename(cmp_path)}")
        n = min(len(fw), len(other))
        diffs = [BASE + i for i in range(0, n - 3, 4) if fw[i:i + 4] != other[i:i + 4]]
        runs = []
        for a in diffs:
            if runs and a - runs[-1][1] <= 8:
                runs[-1][1] = a
            else:
                runs.append([a, a])
        inside = sum(1 for a in diffs if PAD[0] <= a < PAD[1])
        for lo, hi in runs:
            where = ("padding" if PAD[0] <= lo < PAD[1] else
                     "command table" if JUMPTABLE <= lo < JUMPTABLE + 0x98 else "elsewhere")
            print(f"   {lo:#010x}-{hi + 3:#010x} ({hi + 4 - lo:5d} bytes) {where}")
        print(f"   {len(diffs)} words differ; {inside} in the padding, {len(diffs) - inside} outside it"
              + (f"; lengths {len(fw):,} vs {len(other):,}" if len(fw) != len(other) else ""))


if __name__ == "__main__":
    main()
