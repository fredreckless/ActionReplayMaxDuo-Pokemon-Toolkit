#!/usr/bin/env python3
"""A GameCube (JOY bus master) for emu_client's emulated GBA, at the register level (GBATEK "JOY Bus
Communication"): the GameCube's reset, read (it takes JOY_TRANS) and write (it fills JOY_RECV). Each
sets the JOYCNT flag the GBA's program expects (bit 0 reset, bit 2 send done, bit 1 receive done) and
the serial interrupt if JOYCNT bit 6 enables it, then lets the GBA run a frame. Timing is not modelled:
it is for seeing what a program does with the commands, not for wire-level work.

    from joy_master import JoyMaster;  jm = JoyMaster(gba);  jm.reset(); jm.write(0xAA000000); jm.read()"""
import struct


class JoyMaster:
    def __init__(self, g, frames_per_op=1):
        self.g, self.n = g, frames_per_op
        self.log = []

    def _irq(self, bit):
        g = self.g
        g.io[0x140] |= bit
        if g.io[0x140] & 0x40:
            g.raise_irq(0x80)
        g.run(g.frame + self.n)

    def reset(self):
        self._irq(1); self.log.append(("reset",))

    def write(self, word):
        g = self.g
        struct.pack_into("<I", g.io, 0x150, word)
        g.io[0x158] |= 2                                       # JOYSTAT: receive flag (the GBA's to clear)
        self._irq(2); self.log.append(("write", word))

    def read(self):
        g = self.g
        word = struct.unpack_from("<I", g.io, 0x154)[0]
        g.io[0x158] &= ~8 & 0xFF                               # JOYSTAT: send flag cleared by the read
        self._irq(4); self.log.append(("read", word))
        return word
