"""The virtual GameCube (tools/gcdisc/virtual_gamecube.py) against XD's own trade program, in the emulator.
Needs the owner's files, which the repository never holds: XD's extracted maxcng_english.bin, a US/EU Ruby
ROM, the GBA BIOS and a save; skipped without them.   python tests/test_virtual_gamecube.py"""
import os, struct, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "gcdisc"))
NEED = [os.path.join(ROOT, p) for p in ("extracted/xd_eur/maxcng_english.bin", "bios/gba_bios.bin",
                                        "Pokemon - Ruby Version (U) (V1.1).gba")]
SAVES = os.path.join(ROOT, "saves", "AXVE POKEMON RUBY")


def main():
    missing = [p for p in NEED if not os.path.exists(p)]
    champion = [f for f in (os.listdir(SAVES) if os.path.isdir(SAVES) else []) if f.endswith("#2610.sav")]
    if missing or not champion:
        print("[SKIP] virtual GameCube: needs", missing or "save #2610")
        return 0
    import virtual_gamecube as V
    rom = open(NEED[2], "rb").read()
    save = open(os.path.join(SAVES, champion[0]), "rb").read()
    v = V.VirtualGameCube(rom, save)
    assert v.status() & 0xFF == 0xAA
    blob = v.read()
    assert len(blob) == 632 and V.species_of(blob[20 + 100:120 + 100]) == 397    # slot 1 Salamence
    mon = blob[20:120]                                                            # give back slot 0's own data
    steps, flash, data = v.give(5, mon, V.species_of(mon))
    assert steps[1] == 0 and flash.get("sector erases") == 14, (steps, flash)
    counter = lambda d: max(struct.unpack_from("<I", d, s * 0xE000 + 0xFFC)[0] for s in range(2))
    assert counter(data) == counter(save) + 1
    print("[PASS] virtual GameCube: XD reads the champion's party; a trade into slot 5 is saved by the game")
    return 0


if __name__ == "__main__":
    sys.exit(main())
