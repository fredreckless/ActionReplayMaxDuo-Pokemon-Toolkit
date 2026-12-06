@ lobby_crt0.s - the lobby's multiboot header and start (docs/LOBBY.md).
@ The BIOS receives the image at 0x02000000 and, for a multiboot program, starts it at 0x020000C0
@ (GBATEK, "Multiboot Transfer"). The 156-byte logo is left as zeros here: the build fills it from the
@ owner's own cartridge or ROM file, as every header needs Nintendo's logo and none is kept here.
    .section .header, "ax"
    .arm
    .global _header
_header:
    b       _start_arm                  @ 0x00: the cartridge entry (unused)
    .space  156, 0                      @ 0x04: the logo, filled at build time
    .ascii  "POKE LOBBY  "              @ 0xA0: title (12)
    .ascii  "LBBE"                      @ 0xAC: game code
    .ascii  "RK"                        @ 0xB0: maker code
    .byte   0x96                        @ 0xB2: fixed
    .byte   0, 0                        @ 0xB3: unit, device
    .space  7, 0                        @ 0xB5: reserved
    .byte   0                           @ 0xBC: version
    .byte   0                           @ 0xBD: header checksum, filled at build time
    .byte   0, 0                        @ 0xBE: reserved
    b       _start_arm                  @ 0xC0: the multiboot entry
    .byte   0, 0, 0, 0                  @ 0xC4: boot mode, slave number (the BIOS writes them)
    .word   0                           @ 0xC8: the whole program's length, with its pack (the build)
    .space  20, 0
    b       _start_arm                  @ 0xE0: the JOY bus entry (unused)

_start_arm:
    mov     r0, #0x1F                   @ system mode, interrupts off
    msr     cpsr_c, r0
    ldr     sp, =0x03007F00
    @ started from a cartridge (an emulator or flash cart given the .mb file): copy the image to
    @ 0x02000000 first, where it was linked to run (a multiboot start already has it there)
    adr     r0, _header
    ldr     r1, =_header
    cmp     r0, r1
    beq     1f
    ldr     r2, [r0, #0xC8]
    add     r2, r1, r2
2:  ldr     r3, [r0], #4
    str     r3, [r1], #4
    cmp     r1, r2
    blo     2b
1:
    ldr     r0, =lobby_main             @ (a Thumb function: the linker sets bit 0)
    bx      r0                          @ (Thumb from here)
    .ltorg

@ The interrupt handler the BIOS calls (in ARM state, on its small IRQ stack, r0-r3 and r12 saved): to
@ system mode and its stack, interrupts still off, then lobby_irq (Thumb C), and back.
    .global lobby_irq_stub
lobby_irq_stub:
    mrs     r3, spsr
    stmfd   sp!, {r3, lr}
    mrs     r3, cpsr
    bic     r3, r3, #0xDF
    orr     r3, r3, #0x9F               @ system mode, IRQ disabled
    msr     cpsr_c, r3
    stmfd   sp!, {lr}
    ldr     r0, =lobby_irq
    mov     lr, pc
    bx      r0
    ldmfd   sp!, {lr}
    mrs     r3, cpsr
    bic     r3, r3, #0xDF
    orr     r3, r3, #0x92               @ IRQ mode, IRQ disabled
    msr     cpsr_c, r3
    ldmfd   sp!, {r3, lr}
    msr     spsr_c, r3
    bx      lr
    .ltorg
@ (end)
