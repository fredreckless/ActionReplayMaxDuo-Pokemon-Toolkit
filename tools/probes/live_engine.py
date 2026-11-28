#!/usr/bin/env python3
"""The Reckless live engine: runs at the Action Replay's hook inside the game (0x09FE0400, mapping 0x0067)
and answers the PC over USB, one 8-byte packet per hook call. Stage C of docs/LIVE_VIEW_PLAN.md.

Protocol (the DUO's USB link, strict turns, 8-byte packets):
  PC -> DUO   "CBW" 0x4C addr(32-bit LE)        read 8 bytes at addr
  DUO -> PC   the 8 bytes
The engine never waits for the PC: if no packet is waiting when the game reaches the hook it returns at
once; while taking or giving a packet it gives up after a bounded number of polls (the game carries on).
Its only state is one control register, 0x09FE0180 (bit 15: started; bit 8: the GBA's strobe), which
Datel's own engine uses the same way. It never writes game memory.

    python tools/probes/live_engine.py      # assemble and show the size
"""
from keystone import Ks, KS_ARCH_ARM, KS_MODE_THUMB

BASE = 0x09FE0400
SRC = """
entry:
    push {r4, r5, r6, r7, lr}
    ldr  r4, =0x09FE01C0        @ LINK_IN
    ldr  r5, =0x09FE01E0        @ LINK_OUT
    ldr  r6, =0x09FE0180        @ our state
    ldrh r7, [r6]
    ldrh r0, [r4]
    movs r1, #0x80
    lsls r1, r1, #8             @ 0x8000: started
    tst  r7, r1
    bne  started
    movs r2, #1
    lsls r2, r2, #8             @ 0x0100
    ands r0, r2
    orrs r0, r1
    strh r0, [r6]               @ first call: our strobe = the chip's (idle)
    b    done
started:
    movs r2, #1
    lsls r2, r2, #8
    eors r0, r7
    tst  r0, r2                 @ strobes differ? a packet is waiting
    beq  done
    sub  sp, #8
    mov  r3, sp
    movs r1, #0                 @ i
take:
    bl   wait                   @ r0 = LINK_IN once strobes differ, or -1
    cmp  r0, #0
    blt  abort
    strb r0, [r3, r1]
    bl   answer                 @ copy the strobe to LINK_OUT (byte 0)
    adds r1, #1
    cmp  r1, #8
    blt  take
    ldrb r0, [r3, #3]
    cmp  r0, #0x4C
    bne  abort
    ldr  r2, [r3, #4]           @ address
    movs r1, #0
give:
    bl   wait
    cmp  r0, #0
    blt  abort
    ldrb r0, [r2, r1]
    bl   answer_byte
    adds r1, #1
    cmp  r1, #8
    blt  give
abort:
    add  sp, #8
done:
    pop  {r4, r5, r6, r7}
    pop  {r0}
    bx   r0

@ wait: until LINK_IN's strobe differs from ours (r7 bit 8); r0 = LINK_IN, or -1 after ~20000 polls
wait:
    push {r1, r2}
    ldr  r1, =20000
    movs r2, #1
    lsls r2, r2, #8
w1: ldrh r0, [r4]
    push {r0}
    eors r0, r7
    tst  r0, r2
    pop  {r0}
    bne  w2
    subs r1, #1
    bne  w1
    movs r0, #0
    mvns r0, r0
w2: pop  {r1, r2}
    bx   lr

@ answer: LINK_OUT = (chip's strobe) | 0; our strobe follows
answer:
    movs r0, #0
answer_byte:
    push {r1, r2}
    ldrh r1, [r4]
    movs r2, #1
    lsls r2, r2, #8
    ands r1, r2
    orrs r0, r1
    strh r0, [r5]
    movs r0, #0x80
    lsls r0, r0, #8
    orrs r1, r0
    mov  r7, r1
    strh r7, [r6]
    pop  {r1, r2}
    bx   lr
    .ltorg
"""


def assemble():
    code, _ = Ks(KS_ARCH_ARM, KS_MODE_THUMB).asm(SRC, BASE)
    return bytes(code)


if __name__ == "__main__":
    c = assemble()
    print(f"live engine: {len(c)} bytes at {BASE:#010x} (Datel's engine is 1,460)")
