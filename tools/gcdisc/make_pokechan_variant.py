#!/usr/bin/env python3
"""Prepare (never send) a standalone variant of Pokemon Channel's pokechan.bin that carries one Jirachi
made by Channel's own code, so the GBA program can run with no GameCube.

    python tools/gcdisc/make_pokechan_variant.py POKECHAN.bin CHANNEL.main.dol JIRACHI.pk3 OUT.bin [--lang 0]

What the GameCube normally does (read from the disc: Findings "09:54" and "10:46" in
docs/CISO_MULTIBOOT_PROGRESS.md), and what the stub does instead, in the same order:
  GameCube                                      stub (Thumb, at STUB_AT, called where main called the
                                                JOY bus set-up 0x02004FB0)
  0xAA: GBA checks cartridge/save/party          calls the program's own check 0x02004A10 (state 0) and
        and answers an error byte                reads the answer it left in JOY_TRANS; any error byte
                                                 -> the program's own exit (0x020073B4: back to the game)
  flags word 0x00000001 -> S+0x34                S+0x34 = 1   (no language warning, no A/B prompt)
  0x1C00 bytes of pictures -> S+0xE38            copies the language's whole 0x2A00 block from the DOL's
        (S+0x2AA0 = 1)                           table 0x801CCF28 + language*0x2A00 to S+0x38: the text
                                                 box (0xE00) and the pictures (0x1C00); S+0x2AA0 = 1
  0x99 + 0x68 bytes -> S+0x2A38 (S+0x2AA1 = 1)   copies header 99 01 00 00 + the 100-byte Jirachi; S+0x2AA1 = 1
  0x88 -> S+0x2AA2 = 1                            S+0x2AA2 = 1
Also: the VBlank watchdog (installed at 0x020003EC) is not installed, since no JOY traffic will come;
and the header checksum (0xBD) is corrected so the DUO tool accepts the file (nothing in the program
reads 0xBD). Everything else - the save checks, writing the party and the Pokedex, both saves, the
pictures and the final A/B wait - is Nintendo's code, unchanged.
The stub and its data sit just above the BSS (STUB_AT), in memory nothing writes before the stub has run
(measured in emu_client.py); the image is padded to reach it and stays under the DUO sender's 131,024 bytes.
"""
import argparse, struct, sys
from keystone import Ks, KS_ARCH_ARM, KS_MODE_ARM, KS_MODE_THUMB

BASE, STUB_AT, TEXT_AT = 0x02000000, 0x0201A800, 0x0202AC00          # (above BSS 0x0201A7DC; measured: nothing writes 0x0201A7DC-0x0201E46F before the stub runs; image must stay under mbsend's 131,024-byte buffer)
S = 0x02017CF0
CALL_JOYINIT, CALL_WATCHDOG = 0x020003E6, 0x020003EC
PIC_TABLE, PIC_SIZE = 0x801CCF28, 0x1C00


def dol_bytes(path, addr, n):
    sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
    from dol import Dol
    d = Dol(path)
    o = d.a2o(addr)
    return d.data[o:o + n]


def thumb_bl(at, target):
    off = (target - (at + 4)) >> 1
    hi, lo = (off >> 11) & 0x7FF, off & 0x7FF
    return struct.pack("<HH", 0xF000 | hi, 0xF800 | lo)


def build(pokechan, dol, pk3, lang):
    img = bytearray(pokechan)
    assert img[CALL_JOYINIT - BASE:CALL_JOYINIT - BASE + 4] == thumb_bl(CALL_JOYINIT, 0x02004FB0), "not the expected pokechan.bin"
    assert img[CALL_WATCHDOG - BASE:CALL_WATCHDOG - BASE + 4] == thumb_bl(CALL_WATCHDOG, 0x02000794)
    assert len(pk3) == 100
    data_at = STUB_AT + 0x100
    pics_at = TEXT_AT
    asm = f"""
        push {{r4, lr}}
        movs r0, #0
        bl {0x02004A10:#x}
        ldr r0, =0x04000154
        ldr r0, [r0]
        lsrs r0, r0, #24
        cmp r0, #0
        bne fail
        ldr r4, ={S:#x}
        movs r0, #1
        str r0, [r4, #0x34]
        ldr r0, ={pics_at:#x}
        ldr r1, ={S + 0x38:#x}
        ldr r2, ={0x2A00:#x}
        bl copy
        ldr r0, ={data_at:#x}
        ldr r1, ={S + 0x2A38:#x}
        movs r2, #0x68
        bl copy
        ldr r1, ={S + 0x2AA0:#x}
        movs r0, #1
        strb r0, [r1]
        strb r0, [r1, #1]
        strb r0, [r1, #2]
        pop {{r4}}
        pop {{r0}}
        bx r0
    fail:
        movs r0, #0
        bl {0x020073B4:#x}
    copy:
        ldrb r3, [r0]
        strb r3, [r1]
        adds r0, #1
        adds r1, #1
        subs r2, #1
        bne copy
        bx lr
    """
    code, _ = Ks(KS_ARCH_ARM, KS_MODE_THUMB).asm(asm, STUB_AT)
    code = bytes(code)
    assert len(code) <= 0x100, len(code)
    img[CALL_JOYINIT - BASE:CALL_JOYINIT - BASE + 4] = thumb_bl(CALL_JOYINIT, STUB_AT)
    img[CALL_WATCHDOG - BASE:CALL_WATCHDOG - BASE + 4] = bytes.fromhex("C046C046")      # two Thumb NOPs
    # (23 Nov, found on hardware: a garbled text box) each language's 0x2A00 block is the text box's
    # 0xE00 bytes (S+0x38: the message, drawn as sprites) and then the 0x1C00 bytes of pictures (S+0xE38).
    # The first variant copied only the pictures; now the whole block goes to S+0x38.
    pics = dol_bytes(dol, PIC_TABLE + lang * 0x2A00, 0x2A00)
    img = img.ljust(STUB_AT - BASE, b"\0")
    img += code.ljust(0x100, b"\0") + bytes.fromhex("99010000") + pk3
    # (23 Nov) The three messages go at TEXT_AT, above all the memory the program uses. Measured with the
    # real BIOS: at frame 20 a BIOS unpack writes 0x0201A9A8-0x0201E466, and from frame 11 the program uses
    # 0x0201E470-0x0202ABA3; nothing above that is written through to the Jirachi's save and the reset.
    # The first variant kept them right after the Pokemon, where that unpack overwrote them: hence the
    # garbled text box Fred saw. The Pokemon itself (below 0x0201A9A8) was never touched.
    img = img.ljust(TEXT_AT - BASE, b"\0") + pics
    # (23 Nov) The link-cable BIOS writes the boot mode and slave number into 0xC4/0xC5 before it jumps to
    # 0xC0 (seen with the real BIOS: 03 01). pokechan.bin was made for the GameCube's loader, which doesn't,
    # so its crt0 starts right at 0xC0 and 0xC4 is an instruction (msr cpsr_fc, r0) that the BIOS would
    # break. So 0xC0 becomes a branch to this ARM entry, which puts the first two words back and jumps there.
    img = img.ljust((len(img) + 3) & ~3, b"\0")
    entry_at = BASE + len(img)
    w0, w1 = struct.unpack_from("<II", img, 0xC0)
    ent, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(f"""
        ldr r0, ={BASE + 0xC0:#x}
        ldr r1, ={w0:#x}
        str r1, [r0]
        ldr r1, ={w1:#x}
        str r1, [r0, #4]
        bx r0
    """, entry_at)
    img += bytes(ent)
    struct.pack_into("<I", img, 0xC0, 0xEA000000 | ((entry_at - (BASE + 0xC0) - 8) >> 2 & 0xFFFFFF))
    img = img.ljust((len(img) + 15) & ~15, b"\0")
    img[0xBD] = -(sum(img[0xA0:0xBD]) + 0x19) & 0xFF
    return bytes(img), code


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pokechan"); ap.add_argument("dol"); ap.add_argument("pk3"); ap.add_argument("out")
    ap.add_argument("--lang", type=int, default=0, help="pictures' language: 0 EN, 1 DE, 2 FR, 3 ES, 4 IT")
    a = ap.parse_args()
    img, code = build(open(a.pokechan, "rb").read(), a.dol, open(a.pk3, "rb").read(), a.lang)
    open(a.out, "wb").write(img)
    import hashlib
    print(f"{a.out}: {len(img)} bytes, md5 {hashlib.md5(img).hexdigest()}; stub {len(code)} bytes at {STUB_AT:#x}")


if __name__ == "__main__":
    main()
