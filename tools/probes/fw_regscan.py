#!/usr/bin/env python3
"""Which DUO hardware registers does Datel's firmware touch, and how? Offline, from your own copy.

    python tools/probes/fw_regscan.py [firmware/build/fw.bin] [--listing]

Finds every literal in Datel's 1.06 image that points into the DUO's control area
(0x09FE0000-0x09FFFFFF) or the Actel's header overlay (0x08000020-0x0800009F), every Thumb or ARM
instruction that loads it, and the loads and stores made through that register in the next few
instructions (width, offset, and the value when it is a constant). Prints a table of register,
access and the routines that make it. Nothing touches hardware; nothing of Datel's is written out
except addresses (--listing prints instructions for your own study; don't publish that).
"""
import os, re, struct, sys, collections
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_ARM

BASE = 0x08000000


def interesting(v):
    return 0x09FE0000 <= v < 0x0A000000 or 0x08000020 <= v < 0x080000A0


def scan(fw, listing=False):
    lits = {}
    for i in range(0, len(fw) - 3, 4):
        v = struct.unpack_from("<I", fw, i)[0]
        if interesting(v):
            lits[BASE + i] = v
    th, arm = Cs(CS_ARCH_ARM, CS_MODE_THUMB), Cs(CS_ARCH_ARM, CS_MODE_ARM)
    th.detail = arm.detail = True
    refs = []          # (insn address, mode, register, literal value)
    for a in range(0, len(fw) - 1, 2):                 # Thumb: ldr rd, [pc, #imm8*4]
        h = struct.unpack_from("<H", fw, a)[0]
        if h & 0xF800 == 0x4800:
            t = ((BASE + a + 4) & ~3) + (h & 0xFF) * 4
            if t in lits:
                refs.append((BASE + a, "thumb", (h >> 8) & 7, lits[t]))
    for a in range(0, len(fw) - 3, 4):                 # ARM: ldr rd, [pc, #+-imm12]
        w = struct.unpack_from("<I", fw, a)[0]
        if w & 0x0F7F0000 == 0x051F0000 and w >> 28 == 0xE:
            off = w & 0xFFF
            t = BASE + a + 8 + (off if w & (1 << 23) else -off)
            if t in lits:
                refs.append((BASE + a, "arm", (w >> 12) & 15, lits[t]))
    acc = collections.defaultdict(lambda: collections.defaultdict(set))   # reg -> kind -> {routine addrs}
    vals = collections.defaultdict(set)
    unused = set(lits.values())
    for addr, mode, rd, v in refs:
        md = th if mode == "thumb" else arm
        code = fw[addr - BASE: addr - BASE + 48]
        regs = {f"r{rd}": v}
        consts = {}
        lines = []
        for ins in list(md.disasm(code, addr))[1:14]:
            ops = ins.op_str
            lines.append(f"    {ins.address:08x}  {ins.mnemonic:8s} {ops}")
            m = re.match(r"(r\d+), #(-?0x[0-9a-f]+|-?\d+)$", ops)
            if ins.mnemonic.startswith("mov") and m:
                consts[m.group(1)] = int(m.group(2), 0)
                regs.pop(m.group(1), None)
                continue
            m = re.match(r"(r\d+), \[(r\d+)(?:, #(-?0x[0-9a-f]+|-?\d+))?\]", ops)
            if m and m.group(2) in regs and re.match(r"(ldr|str)(b|h|sh|sb)?$", ins.mnemonic):
                target = regs[m.group(2)] + (int(m.group(3), 0) if m.group(3) else 0)
                width = {"b": 8, "h": 16, "sh": 16, "sb": 8}.get(ins.mnemonic[3:], 32)
                kind = ("W" if ins.mnemonic.startswith("str") else "R") + str(width)
                acc[target][kind].add(addr)
                unused.discard(regs[m.group(2)])
                if kind[0] == "W" and m.group(1) in consts:
                    vals[(target, kind)].add(consts[m.group(1)])
                if kind[0] == "R":
                    regs.pop(m.group(1), None); consts.pop(m.group(1), None)
                continue
            m = re.match(r"(r\d+), (r\d+), #(-?0x[0-9a-f]+|-?\d+)$", ops)
            if ins.mnemonic.startswith("add") and m and m.group(2) in regs:
                regs[m.group(1)] = regs[m.group(2)] + int(m.group(3), 0)
                continue
            dst = ops.split(",")[0].strip()
            regs.pop(dst, None); consts.pop(dst, None)
            if ins.mnemonic in ("bx", "pop", "b") or ins.mnemonic.startswith("b"):
                break
        if listing:
            print(f"{addr:08x} {mode} ldr r{rd} = {v:#010x}")
            print("\n".join(lines))
    return lits, refs, acc, vals, unused


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = args[0] if args else os.path.join(os.path.dirname(__file__), "..", "..", "firmware", "build", "fw.bin")
    fw = open(path, "rb").read()
    lits, refs, acc, vals, unused = scan(fw, "--listing" in sys.argv)
    print(f"{len(lits)} register literals, {len(refs)} instructions load them\n")
    print(f"{'register':12s} {'access':24s} routines (instruction that loads the address)")
    for reg in sorted(acc):
        kinds = ", ".join(k + ("=" + "/".join(f"{x:#x}" for x in sorted(vals[(reg, k)])) if vals[(reg, k)] else "")
                          for k in sorted(acc[reg]))
        sites = sorted(set().union(*acc[reg].values()))
        print(f"{reg:#010x}   {kinds:24s} {' '.join(f'{s:08x}' for s in sites[:6])}{' ...' if len(sites) > 6 else ''}")
    tab = sorted(v for a, v in lits.items() if not any(r[3] == v for r in refs))
    if tab:
        print(f"\nLiterals never loaded by an instruction (tables or data): {len(tab)}")
        print("  " + " ".join(f"{v:#x}" for v in tab))


if __name__ == "__main__":
    main()
