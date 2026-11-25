#!/usr/bin/env python3
"""A virtual GameCube for Pokemon XD's trade program (maxcng), in the emulator: the GameCube's half of
XD's link with Ruby/Sapphire, recreated from what the GBA program does (docs/GAMECUBE_MULTIBOOT.md,
"The GameCube's side of XD's trade program"). Emulator only: it reads a save FILE and writes a NEW file;
no cartridge and no DUO are involved.

    python tools/gcdisc/virtual_gamecube.py read SAVE.sav [--rom ROM.gba]
    python tools/gcdisc/virtual_gamecube.py trade SAVE.sav --slot N --pk3 MON.pk3 --out NEW.sav [--rom ROM.gba]

The GBA program, as sent by XD's disc (extracted/xd_eur/maxcng_english.bin), and how the GameCube drives it
(JOY Bus; found 25 November by reading the program and driving it here):
  every exchange is one session: JOY reset, the GameCube reads the GBA's ID ("TEST"), writes the key
  "TEST" (0x54534554), then a command word (top byte):
    0xAA  status: the GBA answers 0xAA (with a status halfword above it, 0 = fine)
    0x99  read: the GBA answers 0x99, then streams 632 bytes, one word per read: a header word, the
          trainer's name (8 bytes, game text), 4 bytes, the trainer ID (4), then the party, 6 x 100 bytes
    0x55  write: the GameCube then writes the party slot (0-5), a word with the species (for the
          Pokedex), the 100-byte Pokemon as 25 words, then 12 bytes more
    0x44  continue: the GBA's main loop saves in two halves, posting a status word between them
          (0 = saved) and waiting for a 0x44 after each; it uses the game's own save routine
    0x60 / 0x61  the GBA ends the program (back to the cartridge)
  The GBA program must be past its "Link standby..." start (about 5 s) before a 0x55 counts."""
import argparse, os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import emu_client as E
from joy_master import JoyMaster

KEY = 0x54534554                                       # "TEST", the program's own header code
PROGRAM = os.path.join(ROOT, "extracted", "xd_eur", "maxcng_english.bin")
FLAGS = 0x0201F96C                                     # the program's link flags (bit 0 write begun,
                                                       # 1 Pokemon received, 2 continue, 3 continue read)


class VirtualGameCube:
    def __init__(self, rom, save, program=PROGRAM, bios=None, start_frames=300):
        bios = bios or open(os.path.join(ROOT, "bios", "gba_bios.bin"), "rb").read()
        self.g = E.GBA(open(program, "rb").read(), rom, bytes(save), 120000, [], bios=bios)
        self.g.run(start_frames)                       # through "Link standby..." to its main loop
        self.jm = JoyMaster(self.g)

    def session(self, cmd):
        jm = self.jm
        jm.reset(); jm.read(); jm.write(KEY); jm.write(cmd)
        return jm.read()

    def status(self):
        return self.session(0xAA000000)

    def read(self):
        if self.session(0x99000000) & 0xFF != 0x99:
            raise RuntimeError("the GBA program didn't accept the read")
        return b"".join(struct.pack("<I", self.jm.read()) for _ in range(632 // 4))

    def give(self, slot, mon, species):
        if self.session(0x55000000) & 0xFF != 0x55:
            raise RuntimeError("the GBA program didn't accept the write")
        jm = self.jm
        jm.write(slot & 7)
        jm.write(species & 0xFFFF)
        for i in range(25):
            jm.write(struct.unpack_from("<I", mon, 4 * i)[0])
        for _ in range(3):
            jm.write(0)
        steps = []
        for _ in range(6):                             # the two-part save, a 0x44 after each part
            self.g.run(self.g.frame + 60)
            steps.append(struct.unpack_from("<I", self.g.io, 0x154)[0])
            self.session(0x44000000)
        return steps, dict(self.g.flash.log), bytes(self.g.flash.d)


ORDER = ["GAEM", "GAME", "GEAM", "GEMA", "GMAE", "GMEA", "AGEM", "AGME", "AEGM", "AEMG", "AMGE", "AMEG",
         "EGAM", "EGMA", "EAGM", "EAMG", "EMGA", "EMAG", "MGAE", "MGEA", "MAGE", "MAEG", "MEGA", "MEAG"]


def species_of(mon):
    pid, otid = struct.unpack_from("<II", mon, 0)
    key = pid ^ otid
    g = ORDER[pid % 24].index("G") * 12
    return (struct.unpack_from("<I", mon, 32 + g)[0] ^ key) & 0xFFFF


def text(raw):
    sys.path.insert(0, ROOT)
    import duo_events
    return duo_events.gen3_text(raw)


def show(blob):
    print(f"  Trainer {text(blob[4:12])}, ID {struct.unpack_from('<I', blob, 16)[0] & 0xFFFF:05d}")
    for i in range(6):
        m = blob[20 + 100 * i:120 + 100 * i]
        if not any(m[:8]):
            continue
        print(f"  {i}: {text(m[8:18]):<10} species {species_of(m):3d}  Lv{m[84]:3d}  OT {text(m[20:27])}")


def main():
    ap = argparse.ArgumentParser(description="A virtual GameCube for XD's trade program (emulator only)")
    ap.add_argument("action", choices=["read", "trade"])
    ap.add_argument("save")
    ap.add_argument("--rom", default=os.path.join(ROOT, "Pokemon - Ruby Version (U) (V1.1).gba"))
    ap.add_argument("--slot", type=int, default=5)
    ap.add_argument("--pk3")
    ap.add_argument("--out")
    a = ap.parse_args()
    vgc = VirtualGameCube(open(a.rom, "rb").read(), open(a.save, "rb").read())
    print(f"XD's GBA program running on the emulated GBA; status {vgc.status():#010x}")
    blob = vgc.read()
    print("What XD reads from the cartridge:")
    show(blob)
    if a.action == "trade":
        if not (a.pk3 and a.out) or os.path.abspath(a.out) == os.path.abspath(a.save):
            sys.exit("trade needs --pk3 and a NEW --out file (the original save is never changed)")
        mon = open(a.pk3, "rb").read()[:100].ljust(100, b"\0")
        steps, flash, data = vgc.give(a.slot, mon, species_of(mon))
        open(a.out, "wb").write(data)
        print(f"Gave slot {a.slot} {text(mon[8:18])}; the GBA's status words {[hex(s) for s in steps]}; flash {flash}")
        print(f"Written: {a.out}")


if __name__ == "__main__":
    main()
