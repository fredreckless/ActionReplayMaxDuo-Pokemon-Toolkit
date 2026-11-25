"""The virtual Pokemon Box (tools/gcdisc/virtual_box.py) against Box's own GBA program, in the emulator.
Needs the owner's files, which the repository never holds: Box's extracted agbbin.bin, a US Ruby ROM, the
GBA BIOS and a save; skipped without them.   python tests/test_virtual_box.py"""
import os, struct, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "gcdisc"))
NEED = [os.path.join(ROOT, p) for p in ("extracted/box_eur/gbarom/gbarom/agbbin.bin", "bios/gba_bios.bin",
                                        "Pokemon - Ruby Version (U) (V1.1).gba")]
SAVES = os.path.join(ROOT, "saves", "AXVE POKEMON RUBY")


def logical(save):
    """SaveBlock2 | SaveBlock1 | boxes from the newer half of a save file, and its save counter."""
    best = None
    for half in (0, 0xE000):
        secs = {struct.unpack_from("<H", save, half + i * 0x1000 + 0xFF4)[0]: save[half + i * 0x1000:][:0x1000]
                for i in range(14)}
        n = struct.unpack_from("<I", secs[0], 0xFFC)[0]
        if best is None or n > best[1]:
            best = (secs, n)
    secs, n = best
    full = b"".join(secs[i][:0xF80] for i in range(14))
    return full[:0x890] + full[0xF80:0xF80 + 0x3AC0] + full[0x4D80:0x4D80 + 0x83D0], n


def checksums_ok(save):
    sizes = [0x890, 0xF80, 0xF80, 0xF80, 0xC40] + [0xF80] * 8 + [0x7D0]
    for i in range(28):
        s = save[i * 0x1000:][:0x1000]
        sid = struct.unpack_from("<H", s, 0xFF4)[0]
        t = sum(struct.unpack_from("<%dI" % (sizes[sid] // 4), s)) & 0xFFFFFFFF
        if ((t >> 16) + t) & 0xFFFF != struct.unpack_from("<H", s, 0xFF6)[0] or s[0xFF8:0xFFC] != b"\x25\x20\x01\x08":
            return False
    return True


def main():
    missing = [p for p in NEED if not os.path.exists(p)]
    champion = [f for f in (os.listdir(SAVES) if os.path.isdir(SAVES) else []) if f.endswith("#2610.sav")]
    if missing or not champion:
        print("[SKIP] virtual Pokemon Box: needs", missing or "save #2610")
        return 0
    import virtual_box as V
    rom = open(NEED[2], "rb").read()
    save = open(os.path.join(SAVES, champion[0]), "rb").read()
    vb = V.VirtualBox(rom, save)
    ref, n = logical(save)
    assert vb.code == 0x45565841 and vb.st == n << 16, (hex(vb.code), hex(vb.st))    # "AXVE"; save counter, no flags
    space = vb.read()
    assert space == ref                                          # Box reads exactly the game's save
    pc = V.boxes(space)
    mon = space[V.SB2 + 0x238:][:80]                             # party slot 0, as a box Pokemon
    free = next(i for i in range(420) if (i // 30, i % 30) not in pc)
    result, flash, data = vb.deposit(free, mon)
    assert result == 0x11 and flash.get("sector erases") == 14, (hex(result), flash)
    new, n2 = logical(data)
    assert n2 == n + 1 and checksums_ok(data)
    assert new[V.SB2 + V.SB1 + 4 + 80 * free:][:80] == mon and new[:V.SB2 + V.SB1] == ref[:V.SB2 + V.SB1]
    vb2 = V.VirtualBox(rom, data)                                # and Box loads the new save cleanly
    assert vb2.st == n2 << 16 and len(V.boxes(vb2.read())) == len(pc) + 1, hex(vb2.st)
    print(f"[PASS] virtual Pokemon Box: Box reads all 14 boxes ({len(pc)} Pokemon); a deposit is saved by Box's program")
    return 0


if __name__ == "__main__":
    sys.exit(main())
