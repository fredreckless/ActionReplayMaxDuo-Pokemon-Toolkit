#!/usr/bin/env python3
"""A virtual GameCube for Pokemon Box Ruby & Sapphire, in the emulator: the GameCube's half of Box's link
with a Ruby/Sapphire cartridge, recreated from Box's own GBA program (agbbin.bin, extracted from the disc)
by reading it and driving it here (25 November). Emulator only: it reads a save FILE and writes a NEW file;
no cartridge and no DUO are involved.

    python tools/gcdisc/virtual_box.py boxes SAVE.sav [--rom ROM.gba]
    python tools/gcdisc/virtual_box.py deposit SAVE.sav --party N --out NEW.sav [--rom ROM.gba]

How the GameCube drives the program (JOY Bus; docs/GAMECUBE_MULTIBOOT.md, "Pokemon Box"):
  connect   once the program has enabled JOY (about frame 9): one JOY reset, a read (the game code,
            "AXVE"/"AXPE"...), then the key (the word at 0x0201DA90, 0 here). The program then loads the
            cartridge's save into RAM in the gaps between exchanges (it needs idle frames).
  commands  low byte, written when the program is idle:
    0xAA  status: a read gives 0xAA while busy, then the status word: the save counter in the top half,
          the load result below (0 fine, 1 one half of the flash damaged, 2-4 other results); every read
          after that streams the save, one big-endian word each, from offset 0 of a single address
          space: SaveBlock2 (0x890 bytes) | SaveBlock1 (0x3AC0) | the PC boxes (0x83D0)
    0xCC  write: then (start << 16 | end) and the words for start..end in the same address space,
          big-endian, straight into the loaded save (a word 0 instead starts a 12-byte parameter block)
    0xEE  save: the program writes the whole loaded save into the other half of the flash with the game's
          layout (14 sectors), all but one byte; reads give 0x22 while busy, 0x11 when written, 0xFF on
          failure. Then 0x99 commits: the last sector's signature byte (0x25 of 0x08012025) is written,
          the game's two-phase link save, so the new save only counts once the GameCube says so; 0x44
          instead abandons it (the game then still loads the old save)
    0x88 / 0x77 / 0x55   further reads (a parameter block; the cartridge header at 0x08000100)
  A read during a write ends the connection; the GameCube connects again (reset, read, key) and the
  loaded save stays as it was."""
import argparse, os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import emu_client as E
from joy_master import JoyMaster

PROGRAM = os.path.join(ROOT, "extracted", "box_eur", "gbarom", "gbarom", "agbbin.bin")
STATE = 0x0201DA80                                     # the link state (connected, command state, key)
SB2, SB1, BOXES = 0x890, 0x3AC0, 0x83D0                # the address space the commands use
SIZE = SB2 + SB1 + BOXES


class VirtualBox:
    def __init__(self, rom, save, program=PROGRAM, bios=None):
        bios = bios or open(os.path.join(ROOT, "bios", "gba_bios.bin"), "rb").read()
        self.g = g = E.GBA(open(program, "rb").read(), rom, bytes(save), 200000, [], bios=bios)
        while not g.io[0x140] & 0x40 and g.frame < 60:  # until the program enables JOY
            g.run(g.frame + 1)
        self.jm = JoyMaster(g)
        self.code = self.connect()
        self.st = self.status()

    def _rd(self, a, n=4):
        return bytes(self.g.mu.mem_read(a, n))

    def connect(self):
        jm = self.jm
        jm.reset()
        code = jm.read()
        jm.write(struct.unpack("<I", self._rd(STATE + 0x10))[0])
        if self._rd(STATE, 1)[0] != 1:
            raise RuntimeError("Box's GBA program didn't accept the connection")
        return code

    def status(self, tries=40):
        """0xAA until the save is loaded; leaves the program streaming from offset 0."""
        for _ in range(tries):
            self.g.run(self.g.frame + 4)               # (idle frames: the program loads the save between)
            self.jm.write(0xAA)
            w = self.jm.read()
            if w not in (0xAA, getattr(self, "code", None)):    # (not busy, not the connect's answer)
                return w
        raise RuntimeError("Box's GBA program never finished loading the save")

    def read(self):
        """The whole address space as Box reads it (SaveBlock2 | SaveBlock1 | boxes)."""
        return b"".join(self.jm.read().to_bytes(4, "big") for _ in range(SIZE // 4))

    def write(self, start, data):
        jm = self.jm
        if self._rd(STATE + 4, 1)[0]:                  # (streaming: one write first returns it to idle)
            jm.write(0)
        jm.write(0xCC)
        jm.write(start << 16 | (start + len(data)))
        for i in range(0, len(data), 4):
            jm.write(int.from_bytes(data[i:i + 4], "big"))

    def save(self, polls=200):
        self.jm.read()                                 # (ends the write: the GameCube connects again)
        self.connect()
        self.jm.write(0xEE)
        for _ in range(polls):
            self.g.run(self.g.frame + 3)
            w = self.jm.read()
            if w == 0xFF:
                return w, dict(self.g.flash.log), bytes(self.g.flash.d)
            if w == 0x11:                              # written, but not yet valid: 0x99 commits it
                self.jm.write(0x99)                    # (0x44 would abandon it: the old save stays)
                for _ in range(20):
                    self.g.run(self.g.frame + 3)
                    if self.jm.read() == 0xAA:
                        return w, dict(self.g.flash.log), bytes(self.g.flash.d)
                break
        raise RuntimeError("Box's GBA program never finished saving")

    def deposit(self, index, mon):
        """Put an 80-byte Pokemon into PC slot `index` (box * 30 + slot) and save."""
        self.write(SB2 + SB1 + 4 + 80 * index, bytes(mon[:80]))
        return self.save()


ORDER = ["GAEM", "GAME", "GEAM", "GEMA", "GMAE", "GMEA", "AGEM", "AGME", "AEGM", "AEMG", "AMGE", "AMEG",
         "EGAM", "EGMA", "EAGM", "EAMG", "EMGA", "EMAG", "MGAE", "MGEA", "MAGE", "MAEG", "MEGA", "MEAG"]


def species_of(mon):
    pid, otid = struct.unpack_from("<II", mon, 0)
    g = ORDER[pid % 24].index("G") * 12
    return (struct.unpack_from("<I", mon, 32 + g)[0] ^ pid ^ otid) & 0xFFFF


def boxes(space):
    """{(box, slot): species} for the occupied PC slots."""
    pc = space[SB2 + SB1:]
    out = {}
    for i in range(420):
        m = pc[4 + 80 * i:84 + 80 * i]
        if any(m[:8]):
            out[(i // 30, i % 30)] = species_of(m)
    return out


def text(raw):
    sys.path.insert(0, ROOT)
    import duo_events
    return duo_events.gen3_text(raw)


def main():
    ap = argparse.ArgumentParser(description="A virtual GameCube for Pokemon Box's GBA program (emulator only)")
    ap.add_argument("action", choices=["boxes", "deposit"])
    ap.add_argument("save")
    ap.add_argument("--rom", default=os.path.join(ROOT, "Pokemon - Ruby Version (U) (V1.1).gba"))
    ap.add_argument("--party", type=int, default=0)
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.action == "deposit" and (not a.out or os.path.abspath(a.out) == os.path.abspath(a.save) or os.path.exists(a.out)):
        sys.exit("deposit needs a NEW --out file (the original save is never changed)")
    vb = VirtualBox(open(a.rom, "rb").read(), open(a.save, "rb").read())
    print(f"Box's GBA program connected (game {vb.code.to_bytes(4, 'little').decode('latin-1')}), status {vb.st:#010x}")
    space = vb.read()
    print(f"Trainer {text(space[:8])}; PC: {len(boxes(space))} Pokemon")
    for (b, s), sp in sorted(boxes(space).items()):
        print(f"  box {b + 1:2d} slot {s + 1:2d}: species {sp}")
    if a.action == "deposit":
        party = space[SB2 + 0x238 + 100 * a.party:][:80]
        free = next(i for i in range(420) if (i // 30, i % 30) not in boxes(space))
        result, flash, data = vb.deposit(free, party)
        open(a.out, "wb").write(data)
        print(f"Deposited party {a.party} (species {species_of(party)}) into box {free // 30 + 1} slot {free % 30 + 1}: "
              f"{'saved' if result == 0x11 else 'FAILED'}; flash {flash}")
        print(f"Written: {a.out}")


if __name__ == "__main__":
    main()
