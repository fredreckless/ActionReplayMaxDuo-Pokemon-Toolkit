#!/usr/bin/env python3
"""Run the Bonus Disc's client.bin (or a variant) on an emulated GBA - unicorn ARM7TDMI with a small
high-level BIOS - with a Ruby (USA) cartridge and its save in a Flash 1M model, and report how far it
gets: the JOY bus handshake, the gift, the result word and what was written to the save.

    python tools/gcdisc/emu_client.py IMAGE ROM SAVE [--frames 2400] [--out OUT.sav] [--keys A@600,...]

Reads IMAGE, ROM and SAVE only; the save after the run goes to --out (default: nowhere). Nothing here
touches hardware. Emulation limits (stated, not hidden): VBlank is raised every --chunk instructions
(no cycle timing); VCOUNT advances one line per read; DMA runs at once when started immediately
(VBlank/HBlank/sound DMA are ignored); timers count per read; graphics and sound are not drawn;
BIOS calls are high-level Python (GBATEK semantics) and any unknown one is listed.
"""
import argparse, ctypes, os, struct, sys, collections
from unicorn import *
from unicorn.arm_const import *

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lz10 import lz10

MAGIC = 0x00000100                      # IRQ handler return address (a 'b .' in the fake BIOS)
VBLANK_IRQ_HANDLER_PTR = 0x03007FFC
JOY_HANDSHAKE, GIFT, RESULT_WRITER = 0x020139DC, 0x020134B4, 0x02013B68
JIRACHI_INTERNAL = 409                  # (Gen 3 internal species index; national 385)


class FlashMX:
    """128 KB Flash 1M, Macronix MX29L010 ID (0x09C2, one the FLASH1M library knows): the
    AA/55 command sequences of GBATEK 'GBA Cart Backup Flash ROM'. Operations finish at once."""
    def __init__(self, data):
        self.d = bytearray(data)
        self.bank = 0; self.seq = 0; self.mode = None; self.id = False
        self.log = collections.Counter(); self.erased = set(); self.prog = set()

    def read(self, off):
        if self.id and off < 2:
            return (0xC2, 0x09)[off]
        return self.d[self.bank * 0x10000 + off]

    def write(self, off, v):
        if self.mode == "program":
            a = self.bank * 0x10000 + off
            self.d[a] &= v; self.prog.add(a >> 12); self.log["bytes programmed"] += 1; self.mode = None; return
        if self.mode == "bank":
            if off == 0:
                self.bank = v & 1
            self.mode = None; return
        if self.seq == 0 and off == 0x5555 and v == 0xAA:
            self.seq = 1; return
        if self.seq == 1 and off == 0x2AAA and v == 0x55:
            self.seq = 2; return
        if self.seq == 2:
            self.seq = 0
            if self.mode == "erase":
                self.mode = None
                if off == 0x5555 and v == 0x10:
                    self.d[:] = b"\xff" * len(self.d); self.log["chip erases"] += 1
                elif v == 0x30:
                    a = self.bank * 0x10000 + (off & 0xF000)
                    self.d[a:a + 0x1000] = b"\xff" * 0x1000; self.erased.add(a >> 12); self.log["sector erases"] += 1
                return
            if off == 0x5555:
                if v == 0x90: self.id = True
                elif v == 0xF0: self.id = False
                elif v == 0x80: self.mode = "erase"
                elif v == 0xA0: self.mode = "program"
                elif v == 0xB0: self.mode = "bank"
                else: self.log[f"unknown cmd {v:#x}"] += 1
                return
        if v == 0xF0:
            self.id = False; self.seq = 0; return
        self.seq = 0
        self.log["stray writes"] += 1


class RtcS3511:
    """The Ruby/Sapphire cartridge's real-time clock (Seiko S-3511A) on the GPIO port at 0x080000C4
    (data: bit 0 SCK, 1 SIO, 2 CS), 0x080000C6 (direction, 1 = output from the GBA) and 0x080000C8
    (bit 0: port readable). As GBATEK describes the chip and pokeruby's siirtc.c drives it: a command
    byte sent most significant bit first, read here into a byte whose low nibble must be 6 (bits 4-6 the
    command, bit 7 = read), then data bytes least significant bit first, one bit per rising SCK edge.
    Commands: 0 reset, 2 date and time (7 BCD bytes), 4 status (bit 6: 24-hour mode), 6 time (3 bytes)."""
    def __init__(self, when, status=0x40):
        import datetime
        self.when = when if isinstance(when, datetime.datetime) else datetime.datetime(2026, 11, 23, 12, 0, 0)
        self.status = status
        self.pins, self.dir, self.readable = 0, 0, 0
        self.reset_transfer()
        self.log = collections.Counter()

    def reset_transfer(self):
        self.bits = self.nbits = 0
        self.cmd = None
        self.out = []                                              # bytes the GBA will read
        self.wbuf = []

    @staticmethod
    def bcd(v):
        return (v // 10) << 4 | v % 10

    def payload(self, cmd):
        t = self.when
        if cmd == 2:
            return [self.bcd(t.year % 100), self.bcd(t.month), self.bcd(t.day), (t.weekday() + 1) % 7,
                    self.bcd(t.hour), self.bcd(t.minute), self.bcd(t.second)]
        if cmd == 6:
            return [self.bcd(t.hour), self.bcd(t.minute), self.bcd(t.second)]
        if cmd == 4:
            return [self.status]
        return []

    def write(self, reg, value):
        if reg == 2:
            self.dir = value & 7; return
        if reg == 4:
            self.readable = value & 1; return
        old, self.pins = self.pins, value & 7
        if not self.pins & 4:                                      # CS low: transfer over
            self.reset_transfer(); return
        if not old & 4:
            self.reset_transfer()
        if not old & 1 and self.pins & 1:                          # rising SCK edge
            if self.dir & 2:                                       # the GBA sends a bit
                self.bits |= (self.pins >> 1 & 1) << self.nbits
                self.nbits += 1
                if self.nbits == 8:
                    byte, self.bits, self.nbits = self.bits, 0, 0
                    if self.cmd is None:
                        rev = byte                                 # (bits arrive low first: 0x65 sent
                        if rev & 0x0F == 6:                        #  MSB first reads as 0xA6 here)
                            self.cmd, self.read = rev >> 4 & 7, rev >> 7
                            self.log[f"cmd {self.cmd} {'read' if self.read else 'write'}"] += 1
                            if self.read:
                                self.out = self.payload(self.cmd); self.obit = 0; self.latched = 1
                            elif self.cmd == 0:
                                self.status = 0
                        else:
                            self.log[f"bad command byte {byte:#x}"] += 1
                    else:
                        self.wbuf.append(byte)
                        if self.cmd == 4:
                            self.status = byte
                        elif self.cmd == 2 and len(self.wbuf) == 7:    # date and time set (the Berry Fix)
                            import datetime
                            u = lambda b: (b >> 4) * 10 + (b & 15)
                            w = self.wbuf
                            self.when = datetime.datetime(2000 + u(w[0]), u(w[1]), u(w[2]), u(w[4] & 0x3F),
                                                          u(w[5]), u(w[6]))
                            self.log[f"clock set to {self.when:%Y-%m-%d %H:%M:%S}"] += 1
            elif self.out:                                         # the chip puts its next bit out on the
                self.latched = self.out[0] >> self.obit & 1        # rising edge (the GBA reads it after)
                self.obit += 1
                if self.obit == 8:
                    self.out.pop(0); self.obit = 0

    def read_pins(self):
        sio = getattr(self, "latched", 1) if not self.dir & 2 else 1
        return (self.pins & ~2) | sio << 1


class GBA:
    def __init__(self, image, rom, save, chunk, keys, bios=None):
        mu = self.mu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        import ctypes
        self._iwram = ctypes.create_string_buffer(0x8000)          # IWRAM, also seen at 0x03FF8000 (mirror)
        mu.mem_map_ptr(0x03000000, 0x8000, UC_PROT_ALL, ctypes.addressof(self._iwram))
        mu.mem_map_ptr(0x03FF8000, 0x8000, UC_PROT_ALL, ctypes.addressof(self._iwram))
        self._ewram = ctypes.create_string_buffer(0x40000)         # EWRAM, mirrored every 256 KB (GBATEK);
        for m in range(4):                                         # 0x02000000-0x020FFFFF is mapped here
            mu.mem_map_ptr(0x02000000 + m * 0x40000, 0x40000, UC_PROT_ALL, ctypes.addressof(self._ewram))
        for base, size in ((0, 0x4000), (0x05000000, 0x1000),
                           (0x06000000, 0x20000), (0x07000000, 0x1000), (0x08000000, 0x2000000)):
            mu.mem_map(base, size)
        self.rom = rom
        self.cart_in = True
        mu.mem_write(0x08000000, rom[:0x2000000])
        self.header = image[:0xC0]
        self.shots, self.shots_taken = [], []
        self.hs = None                                             # link master (--link-master)
        self.bios = bios                                           # the real GBA BIOS, if given (--bios)
        if bios:
            assert len(bios) == 0x4000
            mu.mem_write(0, bios)
            self.halted = False
            def after_halt(uc, addr, size, _):
                if self.halted:
                    uc.emu_stop()
            for a in range(0, 0x4000, 4):                          # the instruction after each HALTCNT store
                w = int.from_bytes(bios[a:a + 4], "little")       # (ARM strb rX, [rY, #0x301])
                if w & 0x0FF00FFF == 0x05C00301:
                    mu.hook_add(UC_HOOK_CODE, after_halt, begin=a + 4, end=a + 4)
        else:
            mu.mem_write(MAGIC, struct.pack("<I", 0xEAFFFFFE))      # b .
        mu.mem_write(0x02000000, image)
        self.io = bytearray(0x1000)
        struct.pack_into("<H", self.io, 0x130, 0x03FF)              # KEYINPUT: nothing pressed
        mu.mmio_map(0x04000000, 0x1000, self.io_read, None, self.io_write, None)
        self.rtc = RtcS3511(None)
        def gpio_write(uc, access, addr, size, value, _):
            for k in range(size):
                a = addr + k - 0x080000C4
                if a in (0, 2, 4):
                    self.rtc.write(a, value >> 8 * k & 0xFF)
        def gpio_read(uc, access, addr, size, value, _):
            if self.rtc.readable and self.cart_in:
                uc.mem_write(0x080000C4, bytes([self.rtc.read_pins(), 0, self.rtc.dir, 0, self.rtc.readable, 0]))
        mu.hook_add(UC_HOOK_MEM_WRITE, gpio_write, begin=0x080000C4, end=0x080000C9)
        mu.hook_add(UC_HOOK_MEM_READ, gpio_read, begin=0x080000C4, end=0x080000C9)
        self.flash = FlashMX(save)
        mu.mmio_map(0x0E000000, 0x10000, lambda uc, o, s, u: self.flash.read(o) if self.cart_in else 0xFF, None,
                    lambda uc, o, s, v, u: self.flash.write(o, v & 0xFF), None)
        mu.hook_add(UC_HOOK_INTR, self.on_intr)
        mu.hook_add(UC_HOOK_MEM_UNMAPPED, self.on_unmapped)
        self.watch = collections.Counter()
        for a in (JOY_HANDSHAKE, GIFT, RESULT_WRITER):
            mu.hook_add(UC_HOOK_CODE, self.on_watch, begin=a, end=a)
        self.chunk, self.keys = chunk, keys
        self.line = 0; self.ticks = 0; self.frame = 0
        self.want_vblank = False; self.swis = collections.Counter(); self.unknown = collections.Counter()
        self.joy_writes = []; self.problems = []; self.dma_count = 0
        self.first = {}
        self.swi_log = []; self.soft_reset = None; self.blocks = {}
        if os.environ.get("EMU_BLOCKS"):
            mu.hook_add(UC_HOOK_BLOCK, lambda uc, a, sz, _: self.blocks.setdefault(a, (self.frame, len(self.blocks))))

    # ---------------------------------------------------------------- I/O
    def sio_master_step(self):
        """A link-cable master for the received program's last duty: the library's MultiBootHandShake
        (pret:pokeemerald/src/multiboot.c:375, as firmware/programs/mbsend.c runs it after the BIOS
        transfer), one transfer per call. The slave's word is what it loaded in SIOMLT_SEND."""
        h, m = self.header, self.hs
        s_prev = m.get("seen")
        p = m["probe"]
        if p == 0xE0:
            m.update(probe=0xE1, must=0, send=0x100000); return 0
        if p in (0xE7, 0xE8):
            if s_prev != m["must"]:
                m["failed"] = True; return None
            m["probe"] += 1
            if m["probe"] == 0xE9:
                m["done"] = True; return None
            m["send"] = m["must"] = h[0xAE] | h[0xAF] << 8
            return m["send"]
        if s_prev != m["must"]:
            m["restarts"] += 1
            m.update(probe=0xE1, must=0, send=0x100000); return 0
        m["probe"] += 1
        m["must"] = m["send"] & 0xFFFF
        if m["send"] == 0:
            m["must"] = h[0xAC] | h[0xAD] << 8
            m["send"] = m["must"] << 5
        m["send"] >>= 5
        return m["send"] & 0xFFFF

    def sio_poll(self):
        m = self.hs
        if m.get("done") or m.get("failed"):
            return
        m["reads"] += 1
        cnt = struct.unpack_from("<H", self.io, 0x128)[0]
        if m["phase"] == "idle" and m["reads"] >= 40:
            m["word"] = self.sio_master_step()
            if m["word"] is None:
                return
            m.update(phase="busy", reads=0)
            struct.pack_into("<H", self.io, 0x128, cnt | 0x80)
        elif m["phase"] == "busy" and m["reads"] >= 3:
            slave = struct.unpack_from("<H", self.io, 0x12A)[0]
            struct.pack_into("<HHHH", self.io, 0x120, m["word"], slave, 0xFFFF, 0xFFFF)
            struct.pack_into("<H", self.io, 0x128, cnt & ~0xC0)
            m.update(phase="idle", reads=0, seen=slave, transfers=m["transfers"] + 1)
            if m["probe"] == 0xE8:                       # (the library's next call checks it without a transfer)
                if slave == m["must"]:
                    m.update(probe=0xE9, done=True)
                else:
                    m["failed"] = True
            if cnt & 0x4000:
                self.raise_irq(0x80)

    def io_read(self, uc, off, size, _):
        if getattr(self, "hs", None) is not None and off <= 0x128 < off + size:
            self.sio_poll()
        if off in (0x04, 0x06):                                    # DISPSTAT / VCOUNT
            self.line = (self.line + 1) % 228
            st = struct.unpack_from("<H", self.io, 4)[0] & ~7
            st |= (1 if 160 <= self.line < 227 else 0) | (2 if self.ticks & 1 else 0)
            struct.pack_into("<HH", self.io, 4, st, self.line)
        elif 0x100 <= off < 0x110 and off % 4 == 0:                # timer counters move on each read
            self.ticks += 37
            struct.pack_into("<H", self.io, off, self.ticks & 0xFFFF)
        return int.from_bytes(self.io[off:off + size], "little")

    def io_write(self, uc, off, size, value, _):
        if off <= 0x301 < off + size:                              # HALTCNT: the real BIOS halts (IntrWait);
            self.want_vblank = True                                # the hook on the next instruction stops
            self.halted = True                                     # there and the VBlank IRQ is delivered
        if off == 0x202 or (off == 0x200 and size == 4):           # IF: writing 1 acknowledges
            if off == 0x200:
                self.io[0x200:0x202] = (value & 0xFFFF).to_bytes(2, "little")
                value >>= 16
            cur = struct.unpack_from("<H", self.io, 0x202)[0]
            struct.pack_into("<H", self.io, 0x202, cur & ~value & 0xFFFF)
            return
        if off in (0x154, 0x156, 0x158, 0x140):
            self.joy_writes.append((self.frame, 0x04000000 + off, size, value))
        if off == 0x140:                                           # JOYCNT bits 0-2: writing 1 acknowledges (GBATEK)
            cur = self.io[0x140]
            self.io[0x140] = (cur & ~value & 7) | (value & 0x40)
            return
        self.io[off:off + size] = (value & ((1 << 8 * size) - 1)).to_bytes(size, "little")
        for ch in range(4):                                        # DMA: CNT_H at 0xBA + 12*ch
            h = 0xBA + 12 * ch
            if off <= h < off + size:
                self.dma(ch)

    def dma(self, ch):
        base = 0xB0 + 12 * ch
        src, dst, cnt, ctl = struct.unpack_from("<IIHH", self.io, base)
        if not ctl & 0x8000:
            return
        timing = ctl >> 12 & 3
        if timing != 0:                                            # VBlank/HBlank/special: not run
            if not ctl & 0x0200:
                self.io[base + 10:base + 12] = (ctl & 0x7FFF).to_bytes(2, "little")
            return
        word = 4 if ctl & 0x400 else 2
        n = cnt or (0x10000 if ch == 3 else 0x4000)
        dinc = {0: word, 1: -word, 2: 0, 3: word}[ctl >> 5 & 3]
        sinc = {0: word, 1: -word, 2: 0, 3: 0}[ctl >> 7 & 3]
        mu = self.mu
        src &= ~(word - 1); dst &= ~(word - 1)
        try:
            if sinc == word and dinc == word and not (0x04000000 <= dst < 0x05000000) and not (0x04000000 <= src < 0x05000000):
                mu.mem_write(dst, bytes(mu.mem_read(src, n * word)))
            else:
                for i in range(n):
                    v = mu.mem_read(src + i * sinc, word)
                    mu.mem_write(dst + i * dinc, bytes(v))
        except UcError as e:
            self.problems.append(f"DMA{ch} {src:#x}->{dst:#x} x{n}: {e}")
        self.dma_count += 1
        self.io[base + 10:base + 12] = (ctl & 0x7FFF).to_bytes(2, "little")
        if ctl & 0x4000:
            self.raise_irq(1 << (8 + ch))

    def raise_irq(self, bit):
        cur = struct.unpack_from("<H", self.io, 0x202)[0]
        struct.pack_into("<H", self.io, 0x202, cur | bit)

    # ---------------------------------------------------------------- BIOS
    def on_intr(self, mu, intno, _):
        if intno != 2:
            self.problems.append(f"CPU exception {intno} at {mu.reg_read(UC_ARM_REG_PC):#x}")
            mu.emu_stop(); return
        pc = mu.reg_read(UC_ARM_REG_PC)
        thumb = mu.reg_read(UC_ARM_REG_CPSR) & 0x20
        num = mu.mem_read(pc - 2, 1)[0] if thumb else mu.mem_read(pc - 4, 4)[2]
        self.swis[num] += 1
        r = [mu.reg_read(UC_ARM_REG_R0 + i) for i in range(4)]
        rd = lambda a, n: bytes(mu.mem_read(a, n))
        self.swi_log.append((self.frame, num, pc))
        if num == 0x00:                                            # SoftReset: the program hands back
            flag = mu.mem_read(0x03007FFA, 1)[0]
            self.soft_reset = (self.frame, 0x02000000 if flag else 0x08000000)
            mu.emu_stop(); return
        if self.bios:                                              # the real BIOS: take the exception
            cpsr = mu.reg_read(UC_ARM_REG_CPSR)                    # (SVC mode, ARM, IRQs off; LR = next
            mu.reg_write(UC_ARM_REG_CPSR, (cpsr & ~0xFF) | 0x93 | (cpsr & 0x40))   # instruction; SPSR = CPSR)
            mu.reg_write(UC_ARM_REG_SPSR, cpsr)
            mu.reg_write(UC_ARM_REG_LR, pc)
            mu.reg_write(UC_ARM_REG_PC, 0x08)
            self.bios_entry = True
            mu.emu_stop(); return
        if num == 0x01:                                            # RegisterRamReset
            f = r[0]
            if f & 1: mu.mem_write(0x02000000, bytes(0x40000))
            if f & 2: mu.mem_write(0x03000000, bytes(0x7E00))
            if f & 4: mu.mem_write(0x05000000, bytes(0x400))
            if f & 8: mu.mem_write(0x06000000, bytes(0x18000))
            if f & 16: mu.mem_write(0x07000000, bytes(0x400))
            if f & 0x80:
                keep = {k: self.io[k:k + 2] for k in (0x120, 0x122, 0x124, 0x126, 0x128, 0x12A, 0x134, 0x140,
                                                       0x150, 0x152, 0x154, 0x156, 0x158, 0x130)}
                sound = bytes(self.io[0x60:0xB0])
                self.io[:] = bytes(0x1000)
                self.io[0x60:0xB0] = sound
                for k, v in keep.items(): self.io[k:k + 2] = v
        elif num in (0x02, 0x04, 0x05):                            # Halt / IntrWait / VBlankIntrWait
            self.io[0x208] = 1                                     # (the BIOS sets IME)
            self.want_vblank = True
            mu.emu_stop()
        elif num in (0x06, 0x07):                                  # Div / DivArm
            n, d = (r[0], r[1]) if num == 6 else (r[1], r[0])
            n = n - (1 << 32) if n & 0x80000000 else n
            d = d - (1 << 32) if d & 0x80000000 else d
            if d == 0:
                self.problems.append("division by zero"); q = 0; m = n
            else:
                q = abs(n) // abs(d) * (1 if (n < 0) == (d < 0) else -1); m = n - q * d
            mu.reg_write(UC_ARM_REG_R0, q & 0xFFFFFFFF); mu.reg_write(UC_ARM_REG_R1, m & 0xFFFFFFFF)
            mu.reg_write(UC_ARM_REG_R3, abs(q) & 0xFFFFFFFF)
        elif num == 0x08:                                          # Sqrt
            import math
            mu.reg_write(UC_ARM_REG_R0, math.isqrt(r[0]))
        elif num == 0x0B:                                          # CpuSet
            n = r[2] & 0x1FFFFF; w = 4 if r[2] & (1 << 26) else 2
            if r[2] & (1 << 24):
                mu.mem_write(r[1] & ~(w - 1), rd(r[0] & ~(w - 1), w) * n)
            else:
                mu.mem_write(r[1] & ~(w - 1), rd(r[0] & ~(w - 1), n * w))
        elif num == 0x0C:                                          # CpuFastSet
            n = (r[2] & 0x1FFFFF + 7) & ~7
            n = ((r[2] & 0x1FFFFF) + 7) & ~7
            if r[2] & (1 << 24):
                mu.mem_write(r[1] & ~3, rd(r[0] & ~3, 4) * n)
            else:
                mu.mem_write(r[1] & ~3, rd(r[0] & ~3, n * 4))
        elif num in (0x11, 0x12):                                  # LZ77UnCompWram / Vram
            size = struct.unpack("<I", rd(r[0], 4))[0] >> 8
            if rd(r[0], 1)[0] != 0x10:
                self.problems.append(f"SWI {num:#x}: source {r[0]:#x} is not LZ77 data (header {rd(r[0], 4).hex()}); nothing done")
                return
            data, _ = lz10(rd(r[0], min(size * 2 + 64, 0x0A000000 - r[0]) if r[0] >= 0x08000000 else
                              min(size * 2 + 64, (0x02040000 if r[0] < 0x03000000 else 0x03008000) - r[0])), 0)
            mu.mem_write(r[1], data)
        elif num in (0x14, 0x15):                                  # RLUnComp
            hdr = struct.unpack("<I", rd(r[0], 4))[0]; size = hdr >> 8; p = r[0] + 4; out = bytearray()
            while len(out) < size:
                f = rd(p, 1)[0]; p += 1
                if f & 0x80:
                    out += rd(p, 1) * ((f & 0x7F) + 3); p += 1
                else:
                    out += rd(p, (f & 0x7F) + 1); p += (f & 0x7F) + 1
            mu.mem_write(r[1], bytes(out[:size]))
        elif num in (0x0E, 0x0F, 0x10, 0x19, 0x1F, 0x0D, 0x03):    # graphics / sound helpers: not needed here
            self.unknown[f"SWI {num:#04x} (ignored: graphics/sound)"] += 1
        else:
            self.unknown[f"SWI {num:#04x} (not implemented)"] += 1

    def on_unmapped(self, mu, access, addr, size, value, _):
        self.problems.append(f"unmapped {'write' if access in (UC_MEM_WRITE_UNMAPPED,) else 'access'} "
                             f"{addr:#010x} at pc {mu.reg_read(UC_ARM_REG_PC):#x}")
        return False

    def on_watch(self, mu, addr, size, _):
        self.watch[addr] += 1
        self.first.setdefault(addr, self.frame)

    # ---------------------------------------------------------------- running
    def regs(self):
        return [self.mu.reg_read(UC_ARM_REG_R0 + i) for i in range(13)] + \
               [self.mu.reg_read(UC_ARM_REG_SP), self.mu.reg_read(UC_ARM_REG_LR), self.mu.reg_read(UC_ARM_REG_PC),
                self.mu.reg_read(UC_ARM_REG_CPSR)]

    def irq(self):
        """The BIOS's IRQ entry: IRQ mode, ARM, I set; handler at [0x03007FFC]; back at MAGIC.
        With the real BIOS: the CPU's own exception entry (LR = return + 4, SPSR = CPSR, PC = 0x18) and
        the BIOS's IRQ code does the rest, returning with SUBS PC, LR, #4."""
        mu = self.mu
        if self.bios:
            cpsr = mu.reg_read(UC_ARM_REG_CPSR)
            ret = mu.reg_read(UC_ARM_REG_PC)
            mu.reg_write(UC_ARM_REG_CPSR, (cpsr & ~0xFF) | 0x92 | (cpsr & 0x40))
            mu.reg_write(UC_ARM_REG_SPSR, cpsr)
            mu.reg_write(UC_ARM_REG_LR, ret + 4)
            return 0x18
        saved = self.regs()
        cpsr = saved[16]
        mu.reg_write(UC_ARM_REG_CPSR, (cpsr & ~0xFF) | 0x92)
        sp_irq = mu.reg_read(UC_ARM_REG_SP)
        mu.reg_write(UC_ARM_REG_LR, MAGIC)
        mu.reg_write(UC_ARM_REG_R0, 0x04000000)
        handler = struct.unpack("<I", mu.mem_read(VBLANK_IRQ_HANDLER_PTR, 4))[0]
        try:
            mu.emu_start(handler & ~1 | (handler & 1), MAGIC, count=2_000_000)
        except UcError as e:
            self.problems.append(f"in IRQ handler {handler:#x}: {e} at {mu.reg_read(UC_ARM_REG_PC):#x}")
        if mu.reg_read(UC_ARM_REG_PC) != MAGIC:
            self.problems.append(f"IRQ handler {handler:#x} did not return (pc {mu.reg_read(UC_ARM_REG_PC):#x})")
        mu.reg_write(UC_ARM_REG_SP, sp_irq)
        mu.reg_write(UC_ARM_REG_CPSR, cpsr)
        for i in range(13):
            mu.reg_write(UC_ARM_REG_R0 + i, saved[i])
        mu.reg_write(UC_ARM_REG_SP, saved[13]); mu.reg_write(UC_ARM_REG_LR, saved[14])
        return saved[15] | (1 if cpsr & 0x20 else 0)

    def remove_cart(self):
        """No cartridge: the cartridge bus reads back its own address (GBATEK, open bus: the low 16 bits
        of address/2 in each halfword); the save area reads 0xFF."""
        n = 0x1000000
        self.mu.mem_write(0x08000000, b"".join(struct.pack("<H", i & 0xFFFF) for i in range(n // 2)))
        self.cart_in = False

    def insert_cart(self):
        self.mu.mem_write(0x08000000, self.rom[:0x2000000])
        self.cart_in = True
        self.raise_irq(0x2000)                                     # Game Pak interrupt

    def screenshot(self, path):
        from gba_screen import render
        mu = self.mu
        render(bytes(mu.mem_read(0x06000000, 0x18000)), bytes(mu.mem_read(0x05000000, 0x400)),
               bytes(mu.mem_read(0x07000000, 0x400)), bytes(self.io)).save(path)
        self.shots_taken.append(path)

    def vblank(self):
        self.frame += 1; self.line = 160
        for f, path in getattr(self, "shots", []):
            if f == self.frame:
                self.screenshot(path)
        if not self.cart_in and getattr(self, "insert_at", None) is not None and self.frame >= self.insert_at:
            self.insert_cart()
        k = 0x03FF
        for key, start, length in self.keys:
            if start <= self.frame < start + length:
                k &= ~key
        struct.pack_into("<H", self.io, 0x130, k)
        st = struct.unpack_from("<H", self.io, 4)[0]
        if st & 8:
            self.raise_irq(1)
        ie, iff = struct.unpack_from("<HH", self.io, 0x200)
        ime = self.io[0x208] & 1
        return ime and (ie & iff)

    def run(self, frames, stop=lambda g: False):
        mu = self.mu
        if getattr(self, "_pc", None) is not None:                 # (resumed: run() may be called again)
            pc = self._pc
        elif getattr(self, "start_pc", None) == 0:                 # power-on: the BIOS's reset vector, SVC mode
            mu.reg_write(UC_ARM_REG_CPSR, 0xD3); pc = 0
            mu.mem_map_ptr(0x03008000, 0x8000, UC_PROT_ALL, ctypes.addressof(self._iwram))   # IWRAM mirror
            mu.mem_map(0x0A000000, 0x4000000)                      # the cartridge's wait-state mirrors (the BIOS
            mu.mem_write(0x0A000000, bytes(mu.mem_read(0x08000000, 0x2000000)))  # reads them at power-on)
            mu.mem_write(0x0C000000, bytes(mu.mem_read(0x08000000, 0x2000000)))
        else:
            mu.reg_write(UC_ARM_REG_CPSR, 0xD2); mu.reg_write(UC_ARM_REG_SP, 0x03007FA0)      # IRQ stack
            mu.reg_write(UC_ARM_REG_CPSR, 0xD3); mu.reg_write(UC_ARM_REG_SP, 0x03007FE0)      # SVC stack
            mu.reg_write(UC_ARM_REG_CPSR, 0x1F); mu.reg_write(UC_ARM_REG_SP, 0x03007F00)      # System
            pc = 0x020000C0
        pcs = collections.Counter()
        while self.frame < frames and not stop(self) and not self.soft_reset:
            self.want_vblank = False
            try:
                mu.emu_start(pc, 0xFFFFFFFF, count=self.chunk)
            except UcError as e:
                self.problems.append(f"{e} at pc {mu.reg_read(UC_ARM_REG_PC):#x}")
                break
            cpsr = mu.reg_read(UC_ARM_REG_CPSR)
            pc = mu.reg_read(UC_ARM_REG_PC) | (1 if cpsr & 0x20 else 0)
            pcs[pc & ~1] += 1
            if self.problems and any(p.startswith(("unmapped", "CPU")) for p in self.problems):
                break
            if self.soft_reset:
                break
            if getattr(self, "bios_entry", False):              # (a BIOS call just entered at 0x08)
                self.bios_entry = False
                pc = 0x08
                continue
            if self.bios and getattr(self, "halted", False):      # halted in IntrWait: the next VBlank wakes it
                self.halted = False
                self.vblank()
                ie, iff = struct.unpack_from("<HH", self.io, 0x200)
                if ie & iff:
                    pc = self.irq()
                continue
            pending = self.vblank()
            if pending and (self.want_vblank or not cpsr & 0x80):
                pc = self.irq()
            elif self.bios and self.want_vblank and pending == 0:
                pass                                               # (halted with nothing to wake it)
        self._pc = pc
        return pcs


# -------------------------------------------------------------------- the save, before and after
def g3_sections(save):
    best = None
    for slot in range(2):
        secs = {}
        for k in range(14):
            o = slot * 0xE000 + k * 0x1000
            blk = save[o:o + 0x1000]
            sid, ck, sig, idx = struct.unpack_from("<HHII", blk, 0xFF4)
            if sig != 0x08012025 or sid > 13:
                continue
            n = {0: 3884, 13: 2000}.get(sid, 3968)
            c = sum(struct.unpack_from(f"<{n // 4}I", blk, 0)) & 0xFFFFFFFF
            secs[sid] = (blk, idx, ((c >> 16) + c) & 0xFFFF == ck)
        if len(secs) == 14:
            idx = secs[0][1]
            if best is None or idx > best[0]:
                best = (idx, "AB"[slot], secs)
    return best


ORDERS = ["GAEM", "GAME", "GEAM", "GEMA", "GMAE", "GMEA", "AGEM", "AGME", "AEGM", "AEMG", "AMGE", "AMEG",
          "EGAM", "EGMA", "EAGM", "EAMG", "EMGA", "EMAG", "MGAE", "MGEA", "MAGE", "MAEG", "MEGA", "MEAG"]
G3 = {0xFF: "", 0x00: " "}
for i, c in enumerate("0123456789"): G3[0xA1 + i] = c
for i in range(26): G3[0xBB + i] = chr(65 + i); G3[0xD5 + i] = chr(97 + i)


def g3text(b):
    s = ""
    for x in b:
        if x == 0xFF: break
        s += G3.get(x, "?")
    return s


def party(sec1):
    """Ruby/Sapphire: party count at 0x234, party at 0x238 (100 bytes each)."""
    n = struct.unpack_from("<I", sec1, 0x234)[0]
    out = []
    for i in range(min(n, 6)):
        p = sec1[0x238 + 100 * i:0x238 + 100 * (i + 1)]
        pid, otid = struct.unpack_from("<II", p, 0)
        key = pid ^ otid
        enc = struct.unpack_from("<12I", p, 32)
        dec = b"".join(struct.pack("<I", w ^ key) for w in enc)
        order = ORDERS[pid % 24]
        g = dec[order.index("G") * 12:order.index("G") * 12 + 12]
        species = struct.unpack_from("<H", g, 0)[0]
        chk = sum(struct.unpack("<24H", dec)) & 0xFFFF
        out.append(dict(species=species, pid=pid, otid=otid, ot=g3text(p[20:27]), nick=g3text(p[8:18]),
                        level=p[84], checksum_ok=chk == struct.unpack_from("<H", p, 28)[0]))
    return n, out


def describe(save, label):
    b = g3_sections(save)
    if not b:
        print(f"  {label}: no complete valid save copy"); return None
    idx, slot, secs = b
    bad = [s for s, v in secs.items() if not v[2]]
    sec0 = secs[0][0]
    n, mons = party(secs[1][0])
    print(f"  {label}: newest copy slot {slot}, save #{idx}, trainer {g3text(sec0[0:7])} "
          f"ID {struct.unpack_from('<H', sec0, 0x0A)[0]:05d}, sections with bad checksum: {bad or 'none'}")
    for m in mons:
        tag = "  <- JIRACHI" if m["species"] == JIRACHI_INTERNAL else ""
        print(f"     party: species {m['species']:3d} {m['nick']!r:14} OT {m['ot']!r:9} Lv {m['level']:3d} "
              f"PID {m['pid']:08X} OTID {m['otid']:08X} data-checksum {'ok' if m['checksum_ok'] else 'BAD'}{tag}")
    return dict(save_no=idx, party=mons, bad=bad)


KEYS = dict(A=1, B=2, SELECT=4, START=8, RIGHT=16, LEFT=32, UP=64, DOWN=128, R=256, L=512)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image"); ap.add_argument("rom"); ap.add_argument("save")
    ap.add_argument("--frames", type=int, default=2400)
    ap.add_argument("--chunk", type=int, default=120_000)
    ap.add_argument("--keys", default="", help="e.g. A@600:5,A@900:5 (key@frame:length)")
    ap.add_argument("--out")
    ap.add_argument("--shots", metavar="F1,F2,...", help="save the screen as PNG at these frames (beside --out, or "
                    "in the current folder)")
    ap.add_argument("--insert-cart", type=int, metavar="FRAME", help="start with no cartridge (as after a multiboot "
                    "with the slot empty) and insert it at this frame")
    ap.add_argument("--link-master", action="store_true", help="play the sending GBA's last step after the BIOS "
                    "transfer: the library's MultiBootHandShake (as the DUO's mbsend does)")
    ap.add_argument("--bios", metavar="GBA_BIOS.bin", help="run the real GBA BIOS (your own copy: duo_events.py bios) "
                    "instead of the built-in stand-ins for BIOS calls and interrupts")
    ap.add_argument("--rtc", metavar="'YYYY-MM-DD HH:MM'", help="the cartridge clock's date and time "
                    "(default 2026-11-23 12:00); e.g. '2001-06-01 12:00' for a Ruby/Sapphire in the Berry glitch year")
    a = ap.parse_args()
    image = open(a.image, "rb").read(); rom = open(a.rom, "rb").read(); save = open(a.save, "rb").read()
    keys = []
    for k in filter(None, a.keys.split(",")):
        name, rest = k.split("@"); f, _, ln = rest.partition(":")
        keys.append((KEYS[name], int(f), int(ln or 5)))
    print(f"image {os.path.basename(a.image)}; cartridge {rom[0xA0:0xAC].decode(errors='replace')} "
          f"({rom[0xAC:0xB0].decode(errors='replace')}); save {os.path.basename(a.save)}")
    before = describe(save, "save before")
    g = GBA(image, rom, save, a.chunk, keys, bios=open(a.bios, "rb").read() if a.bios else None)
    if a.bios: print("  (real GBA BIOS from", a.bios + ")")
    if a.rtc:
        import datetime
        g.rtc.when = datetime.datetime.strptime(a.rtc, "%Y-%m-%d %H:%M"); print("  cartridge clock", a.rtc)
    if a.shots:
        stem = (a.out or os.path.basename(a.image)).rsplit(".", 1)[0]
        g.shots = [(int(f), f"{stem}.frame{int(f):05d}.png") for f in a.shots.split(",")]
    if a.insert_cart is not None:
        g.remove_cart(); g.insert_at = a.insert_cart
    if a.link_master:
        g.hs = dict(probe=0xE0, phase="idle", reads=0, transfers=0, restarts=0)
        struct.pack_into("<H", g.io, 0x128, 0x2003 | 0x04)             # MultiPlay, 115 kbit/s, SI high (slave)
    pcs = g.run(a.frames, stop=lambda g: g.watch[RESULT_WRITER] and g.frame > g.first[RESULT_WRITER] + 300)
    print(f"ran {g.frame} frames; BIOS calls {dict((hex(k), v) for k, v in sorted(g.swis.items()))}; immediate DMAs {g.dma_count}")
    for name, addr in (("JOY bus handshake 0x020139DC", JOY_HANDSHAKE), ("gift 0x020134B4", GIFT),
                       ("result writer 0x02013B68", RESULT_WRITER)):
        print(f"  {name}: entered {g.watch[addr]} times" + (f", first at frame {g.first[addr]}" if addr in g.first else ""))
    print("  JOY register writes (frame, reg, size, value):", [(f, hex(r), s, hex(v)) for f, r, s, v in g.joy_writes[:12]])
    print("  where the CPU spends its time (pc at chunk ends):", [(hex(p), n) for p, n in pcs.most_common(6)])
    print("  flash:", dict(g.flash.log), "sectors erased", sorted(g.flash.erased), "sectors programmed", sorted(g.flash.prog))
    if g.unknown: print("  BIOS calls not emulated:", dict(g.unknown))
    if g.shots_taken:
        print("  screenshots:", ", ".join(g.shots_taken))
    if g.rtc.log:
        print("  real-time clock commands:", dict(g.rtc.log), "status now", hex(g.rtc.status))
    if g.hs is not None:
        print("  link master (MultiBootHandShake):", {k: g.hs.get(k) for k in ("done", "failed", "transfers", "restarts", "probe")})
    if g.soft_reset:
        print(f"  SoftReset at frame {g.soft_reset[0]}: the program hands the GBA back to "
              f"{'the program in RAM (0x02000000)' if g.soft_reset[1] == 0x02000000 else 'the cartridge (0x08000000)'}; run ends")
    print("  BIOS call log (frame, SWI, pc) - first 12 and last 6:", [(f, hex(n), hex(p)) for f, n, p in g.swi_log[:12]],
          "...", [(f, hex(n), hex(p)) for f, n, p in g.swi_log[-6:]])
    if g.blocks:
        out = (a.out or "emu") + ".blocks.txt"
        with open(out, "w") as fh:
            for addr, (fr, k) in sorted(g.blocks.items(), key=lambda kv: kv[1][1]):
                fh.write(f"{k:6d} frame {fr:5d} {addr:#010x}\n")
        print("  basic blocks in first-visit order written to", out)
    if g.problems: print("  problems:", g.problems[:10])
    after = describe(bytes(g.flash.d), "save after")
    if a.out:
        open(a.out, "wb").write(bytes(g.flash.d)); print("  save after written to", a.out)


if __name__ == "__main__":
    main()
