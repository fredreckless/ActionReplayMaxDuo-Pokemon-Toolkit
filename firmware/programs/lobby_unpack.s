@ lobby_unpack.s - the front of the lobby as it's sent (docs/LOBBY.md, "Sent packed").
@ The lobby goes over the cable DEFLATE-packed, at about half its size. This header and start come
@ first; then the unpacker (lobby_unpack.c, built to run from IWRAM at 0x03000000); then the packed
@ program. The start copies the unpacker to IWRAM and runs it: it unpacks the program to 0x02000000,
@ byte for byte as it was built, and starts it there. The header (logo, title, checksum) is the
@ program's own, copied by the build, so the BIOS sees the same header either way.
    .section .header, "ax"
    .arm
    .global _header
_header:
    b       _start                      @ 0x00: the cartridge entry (a flash cart or emulator)
    .space  156, 0                      @ 0x04: the logo (the build copies the program's header here)
    .space  32, 0                       @ 0xA0: title, codes, checksum (likewise)
    b       _start                      @ 0xC0: the multiboot entry
    .byte   0, 0, 0, 0                  @ 0xC4: boot mode, slave number (the BIOS writes them)
    .word   0                           @ 0xC8: this file's length (the build)
    .word   0                           @ 0xCC: where the unpacker starts in this file
    .word   0                           @ 0xD0: its length
    .word   0                           @ 0xD4: where the packed program starts
    .word   0                           @ 0xD8: its length
    .ascii  "PACK"                      @ 0xDC: (marks a packed lobby)
    b       _start                      @ 0xE0: the JOY bus entry (unused)

_start:
    mov     r0, #0x9F                   @ system mode, interrupts off
    msr     cpsr_c, r0
    ldr     sp, =0x03007F00
    adr     r4, _header                 @ where this file is: 0x08000000 (a cartridge) or 0x02000000 (multiboot)
    cmp     r4, #0x08000000             @ after a multiboot send: 0000 to the sender's first handshake word at once
    ldrlo   r0, =0x04000100             @ (lobby_unpack.c answers the rest)
    movlo   r1, #0
    strhlo  r1, [r0, #0x2A]             @ SIOMLT_SEND
    ldr     r1, [r4, #0xCC]
    add     r1, r4, r1
    ldr     r2, [r4, #0xD0]
    mov     r3, #0x03000000
1:  ldr     r5, [r1], #4                @ the unpacker to IWRAM
    str     r5, [r3], #4
    subs    r2, r2, #4
    bgt     1b
    ldr     r0, [r4, #0xD4]
    add     r0, r4, r0                  @ r0: the packed program
    ldr     r1, [r4, #0xD8]             @ r1: its length
    mov     r2, r4                      @ r2: where this file is
    mov     r3, #0x03000000
    bx      r3                          @ (lobby_unpack.c's unpack(), ARM)
    .ltorg
