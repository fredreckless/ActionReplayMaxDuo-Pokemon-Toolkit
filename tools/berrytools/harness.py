#!/usr/bin/env python3
"""Run the berry tools payload on a minimal emulated GBA (unicorn): the payload at 0x02010000, a cartridge
header, a 128 KB flash save (bank switching), the S-3511A clock on the GPIO port, VCOUNT ticking and
scripted keys; screenshots of mode 3. For development only.

    python harness.py payload.bin SAVE.sav [--mode 1|2] [--dt 'YYYY-MM-DD HH:MM'] [--keys R@20,R@40,...]
           [--shots 10,30,...] [--code AXVE] [--rev 2] [--rtc 'YYYY-MM-DD HH:MM:SS'] [--assets FILE]"""
import argparse, datetime, struct, sys
from unicorn import *
from unicorn.arm_const import *
from PIL import Image

KEYS = dict(A=1, B=2, SELECT=4, START=8, RIGHT=16, LEFT=32, UP=64, DOWN=128, R=256, L=512)


class Flash:
    def __init__(self, data): self.d = bytearray(data.ljust(0x20000, b"\xff")); self.bank = 0; self.seq = []; self.writes = 0; self.bankcmd = False
    def read(self, off): return self.d[self.bank * 0x10000 + off]
    def write(self, off, v):
        if self.bankcmd and off == 0:
            self.bank = v & 1; self.bankcmd = False; return
        if (off, v) in ((0x5555, 0xAA), (0x2AAA, 0x55)):
            return
        if (off, v) == (0x5555, 0xB0):
            self.bankcmd = True; return
        self.writes += 1                           # anything else would change the save: counted


class Rtc:
    def __init__(self, when, status=0x40):
        self.when, self.status = when, status
        self.pins = self.dir = 0; self.reset(); self.log = []
    def reset(self): self.bits = self.n = 0; self.cmd = None; self.out = []; self.wbuf = []
    def bcd(self, v): return (v // 10) << 4 | v % 10
    def payload(self, c):
        t = self.when
        if c == 2: return [self.bcd(t.year % 100), self.bcd(t.month), self.bcd(t.day), (t.weekday() + 1) % 7, self.bcd(t.hour), self.bcd(t.minute), self.bcd(t.second)]
        if c == 6: return [self.bcd(t.hour), self.bcd(t.minute), self.bcd(t.second)]
        if c == 4: return [self.status]
        return []
    def write(self, reg, v):
        if reg == 2: self.dir = v & 7; return
        if reg == 4: return
        old, self.pins = self.pins, v & 7
        if not self.pins & 4: self.reset(); return
        if not old & 4: self.reset()
        if not old & 1 and self.pins & 1:
            if self.dir & 2:
                self.bits |= (self.pins >> 1 & 1) << self.n; self.n += 1
                if self.n == 8:
                    b, self.bits, self.n = self.bits, 0, 0
                    if self.cmd is None:
                        if b & 15 == 6:
                            self.cmd, self.rd = b >> 4 & 7, b >> 7
                            self.log.append(f"cmd {self.cmd} {'read' if self.rd else 'write'}")
                            if self.rd: self.out = self.payload(self.cmd); self.obit = 0
                    else:
                        self.wbuf.append(b)
                        if self.cmd == 4: self.status = b
                        if self.cmd == 2 and len(self.wbuf) == 7:
                            u = lambda x: (x >> 4) * 10 + (x & 15); w = self.wbuf
                            self.when = datetime.datetime(2000 + u(w[0]), u(w[1]), u(w[2]), u(w[4] & 0x3F), u(w[5]), u(w[6]))
                            self.log.append(f"clock set to {self.when}")
            elif self.out:
                self.lat = self.out[0] >> self.obit & 1; self.obit += 1
                if self.obit == 8: self.out.pop(0); self.obit = 0
    def read_pins(self):
        sio = getattr(self, "lat", 1) if not self.dir & 2 else 1
        return (self.pins & ~2) | sio << 1


def render(vram):
    im = Image.new("RGB", (240, 160))
    px = []
    for i in range(240 * 160):
        c = vram[2 * i] | vram[2 * i + 1] << 8
        px.append(((c & 31) << 3, (c >> 5 & 31) << 3, (c >> 10 & 31) << 3))
    im.putdata(px)
    return im.resize((480, 320), Image.NEAREST)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("payload"); ap.add_argument("save")
    ap.add_argument("--mode", type=int, default=1); ap.add_argument("--dt", default="2026-11-23 20:30")
    ap.add_argument("--keys", default=""); ap.add_argument("--shots", default="5")
    ap.add_argument("--code", default="AXVE"); ap.add_argument("--rev", type=int, default=2)
    ap.add_argument("--rtc", default="2026-11-23 20:15:00"); ap.add_argument("--rtc-status", type=lambda x: int(x, 0), default=0x40)
    ap.add_argument("--frames", type=int, default=0); ap.add_argument("--out", default="shot")
    a = ap.parse_args()
    pay = bytearray(open(a.payload, "rb").read())
    struct.pack_into("<I", pay, 8, 1)                    # version
    struct.pack_into("<I", pay, 12, a.mode)
    dt = datetime.datetime.strptime(a.dt, "%Y-%m-%d %H:%M")
    b = lambda v: (v // 10) << 4 | v % 10
    pay[16:24] = bytes([b(dt.year % 100), b(dt.month), b(dt.day), (dt.weekday() + 1) % 7, b(dt.hour), b(dt.minute), 0, 0])
    mu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    for base, size in ((0x02000000, 0x40000), (0x03000000, 0x8000), (0x05000000, 0x400), (0x06000000, 0x18000), (0x07000000, 0x400)):
        mu.mem_map(base, size)
    mu.mem_write(0x02010000, bytes(pay))
    rom = bytearray(0x200); rom[0xAC:0xB0] = a.code.encode(); rom[0xBC] = a.rev
    mu.mem_map(0x08000000, 0x1000000)
    mu.mem_write(0x08000000, bytes(rom))
    rtc = Rtc(datetime.datetime.strptime(a.rtc, "%Y-%m-%d %H:%M:%S"), a.rtc_status)
    flash = Flash(open(a.save, "rb").read())
    st = dict(vcount=0, frame=0, keys=[], insn=0)
    for k in filter(None, a.keys.split(",")):
        n, f = k.split("@"); st["keys"].append((KEYS[n], int(f)))
    def io_read(uc, off, size, ud):
        if off == 6:
            st["insn"] += 1
            if st["insn"] % 40 == 0:
                st["vcount"] = (st["vcount"] + 1) % 228
                if st["vcount"] == 160: st["frame"] += 1
            return st["vcount"]
        if off == 0x130:
            k = 0x3FF
            for key, f in st["keys"]:
                if f <= st["frame"] < f + 3: k &= ~key
            return k
        return 0
    dma = {}
    def io_write(uc, off, size, v, ud):
        for k in range(size): dma[off + k] = v >> 8 * k & 0xFF
        if 0xDC <= off <= 0xDF and size >= 2 and (off + size - 1) >= 0xDF or (off == 0xDE and size == 2):
            g = lambda o: dma.get(o, 0) | dma.get(o + 1, 0) << 8 | dma.get(o + 2, 0) << 16 | dma.get(o + 3, 0) << 24
            src, dst, ctl = g(0xD4), g(0xD8), g(0xDC)
            n = ctl & 0xFFFF; w = 4 if ctl >> 26 & 1 else 2
            fixed_src = (ctl >> 23 & 3) == 2
            data = bytes(uc.mem_read(src, w))
            for i in range(n):
                if not fixed_src: data = bytes(uc.mem_read(src + i * w, w))
                uc.mem_write(dst + i * w, data)
    mu.mmio_map(0x04000000, 0x1000, io_read, None, io_write, None)
    def gpio_w(uc, acc, addr, size, v, ud):
        for k in range(size):
            o = addr + k - 0x080000C4
            if o in (0, 2, 4): rtc.write(o, v >> 8 * k & 0xFF)
    def gpio_r(uc, acc, addr, size, v, ud):
        uc.mem_write(0x080000C4, bytes([rtc.read_pins(), 0, rtc.dir, 0, 1, 0]))
    mu.hook_add(UC_HOOK_MEM_WRITE, gpio_w, begin=0x080000C4, end=0x080000C9)
    mu.hook_add(UC_HOOK_MEM_READ, gpio_r, begin=0x080000C4, end=0x080000C9)
    mu.mmio_map(0x0E000000, 0x10000, lambda uc, o, s, ud: flash.read(o), None, lambda uc, o, s, v, ud: flash.write(o, v & 0xFF), None)
    shots = sorted(int(x) for x in a.shots.split(","))
    last = max(shots + [a.frames])
    pc = 0x02010000
    taken = set()
    while st["frame"] <= last:
        try:
            mu.emu_start(pc, 0xFFFFFFFF, count=200000)
        except UcError as e:
            print("CPU stopped:", e, hex(mu.reg_read(UC_ARM_REG_PC))); break
        cpsr = mu.reg_read(UC_ARM_REG_CPSR)
        pc = mu.reg_read(UC_ARM_REG_PC) | (1 if cpsr & 0x20 else 0)
        for f in shots:
            if f <= st["frame"] and f not in taken:
                taken.add(f); render(bytes(mu.mem_read(0x06000000, 240 * 160 * 2))).save(f"{a.out}.{f:04d}.png")
    print("frames", st["frame"], "| rtc:", rtc.log[-6:], "| flash data writes:", flash.writes, "| shots:", sorted(taken))


if __name__ == "__main__":
    main()
