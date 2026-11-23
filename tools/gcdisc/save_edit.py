#!/usr/bin/env python3
"""Make a test copy of a Gen 3 (Ruby/Sapphire/Emerald/FR/LG) save with one SaveBlock1 bit changed, for
the emulator's refusal screens (never used on a real cartridge; the original is not touched).

    python tools/gcdisc/save_edit.py IN.sav OUT.sav (set|clear) OFFSET BIT [OFFSET BIT ...]

OFFSET is into SaveBlock1, i.e. sections 1-4 of the newest copy laid end to end (3968 bytes each).
Examples (Ruby/Sapphire, pret pokeruby): flags start at SaveBlock1+0x1220, so FLAG_SYS_POKEDEX_GET
(0x801) is 0x1320 bit 1; the Bonus Disc's "already received" mark is 0x3131 bit 0.
Only the touched sections' checksums are recomputed (sum of 32-bit words, folded to 16 bits)."""
import struct, sys
sys.path.insert(0, __import__("os").path.dirname(__file__))
from emu_client import g3_sections

SEC = 3968


def edit(save, ops):
    save = bytearray(save)
    idx, slot, secs = g3_sections(bytes(save))
    base = "AB".index(slot) * 0xE000
    where = {}
    for k in range(14):
        o = base + k * 0x1000
        where[struct.unpack_from("<H", save, o + 0xFF4)[0]] = o
    touched = set()
    for op, off, bit in ops:
        sid, rel = 1 + off // SEC, off % SEC
        o = where[sid] + rel
        if op == "set": save[o] |= 1 << bit
        else: save[o] &= ~(1 << bit) & 0xFF
        touched.add(sid)
    for sid in touched:
        o = where[sid]
        c = sum(struct.unpack_from(f"<{SEC // 4}I", save, o)) & 0xFFFFFFFF
        struct.pack_into("<H", save, o + 0xFF6, ((c >> 16) + c) & 0xFFFF)
    return bytes(save)


if __name__ == "__main__":
    a = sys.argv
    op, rest = a[3], a[4:]
    ops = [(op, int(rest[i], 0), int(rest[i + 1], 0)) for i in range(0, len(rest), 2)]
    open(a[2], "wb").write(edit(open(a[1], "rb").read(), ops))
    print(f"wrote {a[2]} ({op} {', '.join(f'{o:#x} bit {b}' for _, o, b in ops)})")
