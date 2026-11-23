#!/usr/bin/env python3
"""Send a multiboot program from the simulated DUO (firmware v4.2 in hwsim, the real mbsend program,
pret's multiboot.c) to an emulated GBA that runs Nintendo's **real BIOS** from power-on with no
cartridge, over a simulated MultiPlay link. Nothing goes to hardware. Needs your own BIOS dump
(bios/gba_bios.bin, `python duo_events.py bios`).

    python tools/gcdisc/realbios_mb.py PROGRAM.bin [--seconds 120] [--frames-after 300] [--shot OUT.png]

The receiving GBA's BIOS does its own part of the transfer (header, encrypted main block, CRC), so this
checks the master-side model in tests/multiboot_model.py (GBATEK-based, with two details GBATEK leaves
open: byte order of the pp/cc and hh/rr words, and which 16-bit half goes first) against the real
receiver, and shows what the BIOS does with the program: boots it (PC reaches 0x020000C0) or refuses.

The link: each master transfer puts (master word, this GBA's SIOMLT_SEND, FFFF, FFFF) in SIOMULTI0-3,
clears the busy bit and raises the serial interrupt (SIOCNT bit 14 enables it); the GBA then runs about
a transfer's time (STEP instructions) before its next SIOMLT_SEND is taken as its answer. A VBlank is
delivered every FRAME instructions."""
import argparse, os, struct, sys, tempfile, types
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(ROOT, "tests"))
import emu_client as E
from unicorn.arm_const import UC_ARM_REG_CPSR, UC_ARM_REG_PC
from unicorn import UC_HOOK_CODE

STEP, STEP_65, FRAME = int(os.environ.get("MB_STEP", 2500)), 120000, 120000


class RealBiosSlave:
    def __init__(self, bios, slot=1, rom=None, save=None, rtc=None):
        keys = [(E.KEYS["START"] | E.KEYS["SELECT"], 0, 600)] if rom else []    # held at power-on: multiboot
        self.g = g = E.GBA(b"\0" * 0xC0, rom or b"\xff" * 0x200, save or b"\xff" * 0x20000, FRAME, keys, bios=bios)
        if not rom:
            g.remove_cart()
        if rtc:
            import datetime
            g.rtc.when = datetime.datetime.strptime(rtc, "%Y-%m-%d %H:%M")
        g.start_pc = 0
        self.slot, self.insn, self.transfers = slot, 0, 0
        self.booted_at = None
        self.trace = []
        g.mu.hook_add(UC_HOOK_CODE, self._boot, begin=0x020000C0, end=0x020000C0)
        g.run(40)                                     # power on: the logo; the BIOS then tries the JOY bus and
        while g.frame < 400 and struct.unpack_from("<H", g.io, 0x128)[0] & 0x3000 != 0x2000:   # normal mode
            for _ in range(FRAME // STEP):            # before settling in MultiPlay (frame ~50 here)
                self.step(STEP)
        self.siocnt0 = struct.unpack_from("<H", g.io, 0x128)[0]

    def _boot(self, mu, addr, size, _):
        if self.booted_at is None:
            self.booted_at = (self.g.frame, self.transfers)

    def step(self, n):
        g, mu = self.g, self.g.mu
        pc = g._pc
        cpsr = mu.reg_read(UC_ARM_REG_CPSR)
        ie, iff = struct.unpack_from("<HH", g.io, 0x200)
        ime = struct.unpack_from("<H", g.io, 0x208)[0]
        if ie & iff and ime & 1 and not cpsr & 0x80:
            pc = g.irq()                              # (PC is where the last run stopped; writing it with
                                                      #  bit 0 clear would switch unicorn to ARM mode)
            g.halted = False
        elif getattr(g, "halted", False) and ie & iff:
            g.halted = False
        if not getattr(g, "halted", False):
            try:
                mu.emu_start(pc, 0xFFFFFFFF, count=n)
            except Exception as e:
                g.problems.append(f"{e} at {mu.reg_read(UC_ARM_REG_PC):#x}")
            cpsr = mu.reg_read(UC_ARM_REG_CPSR)
            pc = mu.reg_read(UC_ARM_REG_PC) | (1 if cpsr & 0x20 else 0)
            if getattr(g, "bios_entry", False):
                g.bios_entry = False; pc = 0x08
        g._pc = pc
        self.insn += n
        if self.insn >= FRAME:
            self.insn = 0
            g.vblank()

    def transfer(self, master_word):
        g = self.g
        reply = struct.unpack_from("<H", g.io, 0x12A)[0]
        cnt = struct.unpack_from("<H", g.io, 0x128)[0]
        if cnt & 0x3000 != 0x2000:                    # not in MultiPlay mode: nothing answers
            reply = 0xFFFF
        else:
            struct.pack_into("<H", g.io, 0x128, cnt | 0x80)     # busy while the bits are on the wire (a
            self.step(300)                                        #  program may wait to see it, as the Berry
            cnt = struct.unpack_from("<H", g.io, 0x128)[0]        #  Fix's handshake loop does)
            reply = struct.unpack_from("<H", g.io, 0x12A)[0]
            struct.pack_into("<HHHH", g.io, 0x120, master_word, reply, 0xFFFF, 0xFFFF)
            struct.pack_into("<H", g.io, 0x128, (cnt & ~0x80 & ~0x30) | self.slot << 4 | 0x04)
            if cnt & 0x4000:
                g.raise_irq(0x80)
        self.transfers += 1
        if master_word == 0x0066:
            self.after_66 = True                                  # (after the BIOS transfer the DUO's program
        n = STEP_65 if master_word == 0x0065 or getattr(self, "after_66", False) else STEP   # polls once a frame)
        n = n                                                     # (0065 polls are far apart: the receiving
        for _ in range(4):                                        #  BIOS decrypts and checks the block then)
            self.step(n // 4)
        if master_word == 0x0065 and os.environ.get("MB_DEBUG") and len(getattr(self, "dbg", [])) < 12:
            from unicorn.arm_const import UC_ARM_REG_CPSR as C
            self.dbg = getattr(self, "dbg", []) + [(hex(g._pc), hex(g.mu.reg_read(C)), struct.unpack_from("<HHHH", g.io, 0x200),
                                                     getattr(g, "halted", None), hex(struct.unpack_from("<H", g.io, 0x128)[0]), g.frame, struct.unpack_from("<H", g.io, 0x208)[0], hex(struct.unpack_from("<H", g.io, 4)[0]))]
        cnt = struct.unpack_from("<H", g.io, 0x128)[0]           # what it has loaded for the next transfer
        return struct.unpack_from("<H", g.io, 0x12A)[0] if cnt & 0x3000 == 0x2000 else 0xFFFF

    def generator(self):
        reply = 0xFFFF
        while True:
            words = yield ("mp_slave", reply, 10 ** 9)
            if words is None:
                continue
            reply = self.transfer(words[0])
            if os.environ.get("MB_TRACE") and len(self.trace) < 200000 and (self.trace or reply != 0xFFFF):
                self.trace.append((words[0], reply, struct.unpack_from("<H", self.g.io, 0x128)[0]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("program"); ap.add_argument("--seconds", type=int, default=120)
    ap.add_argument("--frames-after", type=int, default=300); ap.add_argument("--shot")
    ap.add_argument("--bios", default=os.path.join(ROOT, "bios", "gba_bios.bin"))
    ap.add_argument("--rom", help="a cartridge in the receiving GBA (START+SELECT held at power-on)")
    ap.add_argument("--save", help="its save (a copy is used; the file is never written)")
    ap.add_argument("--rtc", help="its clock, 'YYYY-MM-DD HH:MM'")
    ap.add_argument("--out", help="write the emulated save after the run here")
    a = ap.parse_args()
    image = open(a.program, "rb").read()
    slave = RealBiosSlave(open(a.bios, "rb").read(), rom=open(a.rom, "rb").read() if a.rom else None,
                          save=open(a.save, "rb").read() if a.save else None, rtc=a.rtc)
    if a.save:
        E.describe(open(a.save, "rb").read(), "save before")
    print(f"receiving GBA: real BIOS, {'cartridge in, START+SELECT held' if a.rom else 'no cartridge'}; after power-on SIOCNT={slave.siocnt0:#06x}, "
          f"IE={struct.unpack_from('<H', slave.g.io, 0x200)[0]:#06x}")
    import test_v4 as T
    W = T.W
    hw, duo = T.run42()
    hw.mb_bios = True
    hw.attach_mp_game(slave.generator(), game_master=False)
    path = os.path.join(tempfile.mkdtemp(), "program.mb"); open(path, "wb").write(image)
    stop = lambda: slave.booted_at is not None and slave.g.frame > slave.booted_at[0] + 600
    try:
        r, text = T.quiet(W.multiboot_session, duo, types.SimpleNamespace(file=path, seconds=a.seconds, send=True),
                          poll_s=0.2, stop_when=stop)
    except Exception as e:
        print("  the simulated DUO stopped answering:", e, "| hwsim problems:", getattr(hw, "bad", [])[:5],
              "| receiving GBA problems:", slave.g.problems[:3], "| transfers so far:", slave.transfers)
        raise SystemExit(1)
    hw.stop()
    g = slave.g
    got = bytes(g.mu.mem_read(0x02000000, len(image)))
    same_hdr = got[:0xC0] == image[:0xC0]
    same_body = got[0xC0:] == image[0xC0:]
    print("  transfers:", slave.transfers, "| BIOS SWI 25h on the DUO:", [(c["length"], c["ok"]) for c in getattr(hw, "mb_calls", [])])
    print("  in the receiving GBA's EWRAM: header", "identical" if same_hdr else "DIFFERENT",
          "| program", "identical" if same_body else "DIFFERENT")
    if not same_hdr:
        print("  header bytes different:", [(hex(i), got[i], image[i]) for i in range(0xC0) if got[i] != image[i]])
    if slave.booted_at is None:                       # (the BIOS may boot it only after its logo has finished)
        for _ in range(a.frames_after):
            for _ in range(FRAME // STEP):
                slave.step(STEP)
            if slave.booted_at:
                break
    if not same_body:
        diff = [i for i in range(0xC0, len(image)) if got[i] != image[i]]
        print(f"  program bytes different: {len(diff)} of {len(image) - 0xC0}; first at {diff[0]:#x}:",
              got[diff[0]:diff[0] + 8].hex(), "instead of", image[diff[0]:diff[0] + 8].hex())
        open(os.path.join(tempfile.gettempdir(), "realbios_ewram.bin"), "wb").write(bytes(g.mu.mem_read(0x02000000, 0x40000)))
    print("  real BIOS booted it:", f"yes (frame {slave.booted_at[0]}, after {slave.booted_at[1]} transfers)" if slave.booted_at else "no")
    if slave.booted_at:
        g.run(g.frame + a.frames_after) if False else None
        for _ in range(a.frames_after):
            for _ in range(FRAME // STEP):
                slave.step(STEP)
        print("  then ran", a.frames_after, "frames; pc", hex(g._pc), "| problems:", g.problems[:3])
        if a.shot:
            g.screenshot(a.shot); print("  screen:", a.shot)
    if a.rom:
        print("  real-time clock:", dict(g.rtc.log), "| flash:", dict(g.flash.log))
        after = bytes(g.flash.d)
        if after and a.save:
            E.describe(after, "save after")
            if a.out:
                open(a.out, "wb").write(after); print("  emulated save written to", a.out)
    print("  mbsend report:", {k: r.get(k) for k in ("sent", "state", "last_error", "errors", "boot_calls")})
    if getattr(slave, "dbg", None):
        print("  during 0065:", slave.dbg[:2], "problems:", slave.g.problems[:4], len(slave.g.problems))
    if slave.trace and os.environ.get("MB_TRACE") == "save":
        import pickle; pickle.dump(dict(trace=slave.trace, calls=getattr(hw, "mb_calls", [])),
                                   open(os.path.join(tempfile.gettempdir(), "realbios_trace.pkl"), "wb"))
    if slave.trace:
        print("  trace (master word -> this GBA's answer, SIOCNT):", " ".join(f"{m:04x}>{r:04x}" for m, r, c in slave.trace[:160]))
    for line in text.strip().splitlines()[-4:]:
        print("   |", line)


if __name__ == "__main__":
    main()
