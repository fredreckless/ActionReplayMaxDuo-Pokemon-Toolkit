#!/usr/bin/env python3
"""The live-view launcher: a Reckless v4.2 program (run from RAM with command 0x23) that starts the game
with the Reckless live engine at its Action Replay hook, using Datel's own start-with-codes routine.

How (docs/AR_ENGINE.md): Datel's routine 0x0800C5F8 copies the engine from IWRAM 0x03002244 into the
8 KB block at DUO flash 0x08020000, writes the block with Datel's own flash routine, patches the hook and
starts the game. The launcher only (1) copies the live engine over that IWRAM copy and (2) calls the
routine with a code list holding just the game's master code. Nothing else in the DUO's flash is touched.

    image = build(master_address, master_value)       # the master code (decrypted) for the game

STAGE D - writes the DUO's flash (the block Datel itself rewrites on every start with codes): only with
Fred's yes, and after the block has been read and kept (lab read of 0x08020000-0x08021FFF).
"""
import os, struct, sys, zlib
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.join(ROOT, "firmware"), os.path.join(ROOT, "tests")]
from keystone import Ks, KS_ARCH_ARM, KS_MODE_THUMB

PROGRAM_AT = 0x02038010
RUN_MAGIC = struct.unpack("<I", b"RKR1")[0]
ENGINE_IWRAM, ENGINE_LEN = 0x03002244, 0x5B4
DATEL_START_WITH_CODES = 0x0800C5F8
CODES_LEN = 0x640


def master_code(hook, kind=1):
    """A master code as Datel's 0x0800C548 reads it: address word 0xC4000000 | hook (25 bits); value word:
    low byte = the hook type (to 0x0300223C; 1-4 install a hook, 0 none), bits 8-14 = codes per hook call
    (to 0x09FE01A0), bit 15 to 0x03002240."""
    return 0xC4000000 | (hook & 0x01FFFFFF), kind


def image(master_addr, master_val):
    """The full v4.2 program image: RKR1, length, CRC, entry (Thumb), code."""
    body = assemble_with_addresses(master_addr, master_val)
    return struct.pack("<IIII", RUN_MAGIC, len(body), zlib.crc32(body), 1) + body


def assemble_with_addresses(master_addr, master_val):
    import live_engine
    eng = live_engine.assemble()
    # two passes: first to learn where the engine and codes land, then with those addresses as literals
    head_len = 0
    for _ in range(2):
        engine_at = PROGRAM_AT + head_len
        codes_at = engine_at + ENGINE_LEN
        src = f"""
            push {{r4, lr}}
            ldr  r0, ={engine_at:#x}
            ldr  r1, ={ENGINE_IWRAM:#x}
            ldr  r2, ={ENGINE_LEN:#x}
        copy:
            ldrh r3, [r0]
            strh r3, [r1]
            adds r0, #2
            adds r1, #2
            subs r2, #2
            bne  copy
            ldr  r0, ={codes_at:#x}
            ldr  r3, ={DATEL_START_WITH_CODES | 1:#x}
            bl   via_r3
            movs r0, #0
            pop  {{r4}}
            pop  {{r1}}
            bx   r1
        via_r3:
            bx   r3
            .ltorg
        """
        head, _ = Ks(KS_ARCH_ARM, KS_MODE_THUMB).asm(src, PROGRAM_AT)
        head = bytes(head) + b"\0" * (-len(head) % 4)
        head_len = len(head)
    body = head + eng + bytes(ENGINE_LEN - len(eng)) + struct.pack("<II", master_addr, master_val) + bytes(CODES_LEN - 8)
    assert PROGRAM_AT + len(body) <= 0x0203AE00
    return body


if __name__ == "__main__":
    a, v = master_code(0x08000200)
    img = image(a, v)
    print(f"launcher image: {len(img)} bytes (code + engine + code list), CRC {zlib.crc32(img):08X}")
