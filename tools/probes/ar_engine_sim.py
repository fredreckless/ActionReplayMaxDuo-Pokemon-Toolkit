#!/usr/bin/env python3
"""Run Datel's real in-game code engine on a model of the DUO's game-time hardware (stage C of
docs/LIVE_VIEW_PLAN.md). Needs your own Datel 1.06 image (firmware/build/fw.bin).

    python tools/probes/ar_engine_sim.py [--count N] [--trace]

The model, from docs/AR_ENGINE.md:
  - the 8 KB block (DUO flash 0x08020000): trampoline at +0x20, Datel's engine at +0x400, codes at +0x9C0
  - mapping 0x0007: the game's ROM, with the header overlay 0x20-0x9B showing the block's +0x20
  - two ROM-patch slots turning the game's instruction at the hook into BL 0x08000020
  - mapping 0x0067: the same, plus the block at 0x09FE0000 (from 0x09FE0200 up)
  - control registers 0x09FE0000-0x01FF: the patch slots, 0x0180 (code index) and 0x01A0 (flags/count)
A tiny test game calls a routine in a loop (the hook site); the code list holds one 8-bit RAM write.
If Datel's engine runs, EWRAM 0x02000100 ends up holding the value. Nothing touches hardware.
"""
import os, struct, sys
from unicorn import *
from unicorn.arm_const import *
from keystone import Ks, KS_ARCH_ARM, KS_MODE_THUMB

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
B = 0x08000000
FW = open(os.path.join(ROOT, "firmware", "build", "fw.bin"), "rb").read()
TRAMP_SRC, TRAMP_LEN = 0x0800D168, 0x2C          # hook type 0's trampoline (to the next one at 0x0800D194)
ENGINE_SRC, ENGINE_LEN = 0x0802E510, 0x5B4
HOOK, FUNC, LOOP_END = 0x08000200, 0x08000300, 0x08000210
CTRL = 0x09FE0000


def bl(src, dst):
    """Datel's own BL encoder (0x0800C4F0), in Python."""
    off = dst - (src + 4)
    hi = 0xF000 | ((off >> 12) & 0x7FF)
    lo = 0xF800 | ((off >> 1) & 0x7FF)
    return hi, lo


def build_block(codes):
    blk = bytearray(0x2000)
    blk[0x20:0x20 + TRAMP_LEN] = FW[TRAMP_SRC - B:TRAMP_SRC - B + TRAMP_LEN]
    blk[0x400:0x400 + ENGINE_LEN] = FW[ENGINE_SRC - B:ENGINE_SRC - B + ENGINE_LEN]
    for i, (a, v) in enumerate(codes):
        struct.pack_into("<II", blk, 0x9C0 + 8 * i, a, v)
    return bytes(blk)


def game_rom():
    ks = Ks(KS_ARCH_ARM, KS_MODE_THUMB)
    rom = bytearray(b"\xff" * 0x10000)
    loop, _ = ks.asm(f"""
        loop: bl {FUNC:#x}
              adds r7, #1
              cmp r7, r6
              blt loop
              b .
    """, HOOK)
    rom[HOOK - B:HOOK - B + len(loop)] = bytes(loop)
    rom[FUNC - B:FUNC - B + 2] = bytes(ks.asm("bx lr", FUNC)[0])
    return bytes(rom)


class Machine:
    def __init__(self, codes, count_reg, trace=False):
        self.block = build_block(codes)
        self.rom = bytearray(game_rom())
        self.regs = {0x0180: 0, 0x01A0: count_reg}
        self.patch = {}
        self.mapping = 0x0007
        self.trace = trace
        self.maps_seen = []
        mu = self.mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        mu.ctl_set_cpu_model(UC_CPU_ARM_926)
        for base, size in ((0x02000000, 0x40000), (0x03000000, 0x8000), (0x04000000, 0x1000), (B, 0x10000), (CTRL, 0x2000)):
            mu.mem_map(base, size)
        self.render()
        mu.hook_add(UC_HOOK_MEM_WRITE, self.on_rom_write, begin=B, end=B + 0xFF)
        mu.hook_add(UC_HOOK_MEM_WRITE, self.on_ctrl_write, begin=CTRL, end=CTRL + 0x1FF)
        mu.hook_add(UC_HOOK_MEM_READ, self.on_ctrl_read, begin=CTRL, end=CTRL + 0x1FF)
        self.calls = 0
        mu.hook_add(UC_HOOK_CODE, self.on_engine, begin=CTRL + 0x400, end=CTRL + 0x401)

    # --- the model
    def program_hook(self):
        hi, lo = bl(HOOK, 0x08000020)
        self.patch = {HOOK >> 1: hi, (HOOK >> 1) + 1: lo}       # slot registers hold halfword addresses
        self.render()

    def render(self):
        rom = bytearray(self.rom)
        for ha, v in self.patch.items():
            struct.pack_into("<H", rom, (ha << 1) - B, v)
        rom[0x20:0x9C] = self.block[0x20:0x9C]                    # the overlay shows the block's +0x20
        rom[0x9C:0xA0] = b"\xf0\x0f\x00\x00"
        self.mu.mem_write(B, bytes(rom))
        win = bytearray(0x2000)
        if self.mapping == 0x0067:
            win[0x200:] = self.block[0x200:]
        else:                                                     # open bus
            for i in range(0x200, 0x2000, 2):
                struct.pack_into("<H", win, i, ((CTRL + i) >> 1) & 0xFFFF)
        self.mu.mem_write(CTRL, bytes(win))

    def on_rom_write(self, mu, access, addr, size, value, _):
        if addr & ~1 == 0x0800009C:
            self.mapping = value & 0xFFFF
            self.maps_seen.append(self.mapping)
            self.render()

    def on_ctrl_write(self, mu, access, addr, size, value, _):
        self.regs[addr - CTRL] = value & 0xFFFF
        if self.trace:
            print(f"  write {addr:#010x} = {value & 0xFFFF:#06x}")

    def on_ctrl_read(self, mu, access, addr, size, value, _):
        off = (addr - CTRL) & ~1
        mu.mem_write(CTRL + off, struct.pack("<H", self.regs.get(off, 0)))

    def on_engine(self, mu, addr, size, _):
        self.calls += 1

    def run(self, frames):
        mu = self.mu
        mu.reg_write(UC_ARM_REG_SP, 0x03007F00)
        mu.reg_write(UC_ARM_REG_R6, frames)
        mu.reg_write(UC_ARM_REG_R7, 0)
        mu.emu_start(HOOK | 1, LOOP_END, count=2_000_000)
        return mu.mem_read(0x02000100, 4)


def main():
    trace = "--trace" in sys.argv
    # an 8-bit write of 0x5A to 0x02000100: type 0, size 0 (bits 25-31 clear); address 0x02000100 is
    # encoded as (bits 20-23 = top nibble) | low 20 bits -> 0x00200100
    codes = [(0x00200100, 0x0000005A)]
    for count in (1, 0, 0x7F):
        m = Machine(codes, count, trace)
        m.program_hook()
        try:
            out = m.run(5)
            err = ""
        except UcError as e:
            out, err = b"", f" ({e} at {m.mu.reg_read(UC_ARM_REG_PC):#010x})"
        print(f"0x01A0={count:#04x}: engine entered {m.calls} times, mappings written "
              f"{[hex(x) for x in m.maps_seen[:6]]}, 0x02000100 = {bytes(out).hex() or '-'}{err}, "
              f"registers {dict((hex(k), hex(v)) for k, v in m.regs.items())}")


if __name__ == "__main__" and "--live" not in sys.argv:
    main()


# ---------------------------------------------------------------- the Reckless live engine
class LiveMachine(Machine):
    """The game with the Reckless live engine at the hook and duocore's USB chip behind LINK."""
    def __init__(self, header_code=b"AXVE"):
        sys.path[:0] = [os.path.join(ROOT, "virtual", "core"), os.path.join(ROOT, "tests")]
        import duocore, live_engine
        self.eng = live_engine.assemble()
        self.core = duocore.Core(FW, b"\xff" * 0x100, "none", b"")
        super().__init__([], 0)
        self.rom[0xAC:0xB0] = header_code
        blk = bytearray(self.block)
        blk[0x400:0x400 + ENGINE_LEN] = bytes(ENGINE_LEN)
        blk[0x400:0x400 + len(self.eng)] = self.eng
        self.block = bytes(blk)
        self.render()
        self.n, self.per_call = 0, []
        self.mu.hook_add(UC_HOOK_CODE, self.count, begin=CTRL + 0x400, end=CTRL + 0x400 + len(self.eng))
        self.mu.hook_add(UC_HOOK_CODE, self.frame, begin=HOOK + 4, end=HOOK + 5)
        self.program_hook()
        self.waiting, self.reply, self.pc = False, None, HOOK | 1
        self.mu.reg_write(UC_ARM_REG_SP, 0x03007F00)
        self.mu.reg_write(UC_ARM_REG_R6, 0x7FFFFFFF)
        self.mu.reg_write(UC_ARM_REG_R7, 0)
        self.frames = 0
        self.started = False
        # as the launcher will: the engine's state register says "started" and holds the strobe both
        # sides agree on now (the link is idle when the game starts)
        self.regs[0x0180] = 0x8000 | (self.core.link_in & 0x100)

    def count(self, mu, addr, size, _):
        self.n += 1

    def frame(self, mu, addr, size, _):
        self.per_call.append(self.n); self.n = 0
        self.frames += 1
        r = self.core.usb_take()
        if r is not None:
            self.reply = r
            mu.emu_stop()

    def on_ctrl_write(self, mu, access, addr, size, value, _):
        if addr & ~1 == 0x09FE01E0:
            self.core.write(addr & ~1, 2, value)
        else:
            super().on_ctrl_write(mu, access, addr, size, value, _)

    def on_ctrl_read(self, mu, access, addr, size, value, _):
        if addr & ~3 == 0x09FE01C0:
            v, _r = self.core.read(0x09FE01C0, 2)
            mu.mem_write(addr & ~1, struct.pack("<H", v))
        else:
            super().on_ctrl_read(mu, access, addr, size, value, _)

    def run_frames(self, limit):
        start = self.frames
        while self.frames - start < limit and self.reply is None:
            pc = (self.mu.reg_read(UC_ARM_REG_PC) | 1) if self.started else (HOOK | 1)
            self.started = True
            self.mu.emu_start(pc, LOOP_END, count=200_000)


class SimTransport:
    """What duo_live.py talks to: the PC's side of the USB chip, with the emulated game running between."""
    def __init__(self, machine):
        self.m = machine

    def write(self, pkt, timeout=None):
        self.m.reply = None
        self.m.core.usb_from_pc(bytes(pkt))

    def read(self, timeout=250):
        self.m.run_frames(max(2, timeout // 16))           # ~16 ms a frame
        if self.m.reply is None:
            raise TimeoutError("no answer")
        r, self.m.reply = self.m.reply, None
        return r


def make_pk3(species, ivs, exp=1000, pid=0x12345678, otid=0x87654321, nickname=None, evs=(4, 0, 0, 252, 0, 0)):
    """A Gen 3 Pokemon in the game's party form (synthetic), via the toolkit's own pk3 code. nickname: capital
    letters (default "ANEA", as the tests have always had)."""
    sys.path.insert(0, ROOT)
    import duo_events as W
    g = struct.pack("<HHIBBH", species, 0, exp, 0, 0, 0)
    a = struct.pack("<4H4B", 33, 45, 0, 0, 35, 25, 0, 0)
    e = bytes(evs) + bytes(6)                      # HP, Attack, Defense, Speed, Sp. Atk, Sp. Def; then condition
    iv = sum(v << (5 * i) for i, v in enumerate(ivs))
    m = struct.pack("<BBHII", 0, 0, 5 | (2 << 7) | (4 << 11), iv, 0)
    blocks = g + a + e + m
    nick = bytes([0xBB, 0xC8, 0xBF, 0xBB, 0xFF] + [0] * 5) if nickname is None else \
        (bytes(0xBB + ord(c) - 65 for c in nickname[:10]) + b"\xff" * 10)[:10]
    head = struct.pack("<II", pid, otid) + nick + bytes([2, 0]) \
        + bytes([0xC6, 0xBB, 0xFF, 0, 0, 0, 0]) + bytes(1)
    data = head + struct.pack("<H", sum(struct.unpack("<24H", blocks)) & 0xFFFF) + bytes(2) + blocks
    return W.pk3_party_form(data)


def live_party_test():
    """duo_live.py reads a (synthetic) Ruby party through the live engine and decodes it."""
    sys.path.insert(0, ROOT)
    import duo_live
    m = LiveMachine(b"AXVE")
    mons = [make_pk3(25, [31, 30, 29, 28, 27, 26]), make_pk3(280, [1, 2, 3, 4, 5, 6], pid=0x0BADF00D)]
    m.mu.mem_write(0x03004350, bytes([2]))
    m.mu.mem_write(0x03004360, b"".join(mons))
    got = duo_live.main(["party"], transport=SimTransport(m))
    ok = [(x["name"].lower(), x["ivs"]) for x in got] == [("pikachu", [31, 30, 29, 28, 27, 26]), ("torchic", [1, 2, 3, 4, 5, 6])]
    print(f"duo_live party through the live engine: {ok} ({m.frames} frames)")
    return ok


def live_test(frames=40):
    """A simulated PC reads 64 bytes of 'party' at 0x02000000 through the live engine."""
    m = LiveMachine()
    party = bytes((i * 37 + 11) & 0xFF for i in range(64))
    m.mu.mem_write(0x02000000, party)
    t = SimTransport(m)
    got = bytearray()
    for k in range(8):
        t.write(b"CBW\x4c" + struct.pack("<I", 0x02000000 + 8 * k))
        got += t.read()
    ok = bytes(got) == party
    busy = [c for c in m.per_call if c > 40]
    print(f"live engine ({len(m.eng)} bytes): read {len(got)} of 64 bytes, correct: {ok}; "
          f"instructions per hook call with a packet: up to {max(m.per_call)}; "
          f"frames used: {m.frames} (with a packet: {len(busy)})")
    return ok


if __name__ == "__main__" and "--live" in sys.argv:
    live_test()
    live_party_test()
