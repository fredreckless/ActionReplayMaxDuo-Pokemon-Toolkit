@ Berry tools payload start-up (our own code). The Berry Fix's loader (from the owner's own ROM) unpacks this
@ to 0x02010000 and jumps here in ARM mode, after it has answered the DUO's MultiBootHandShake.
    .syntax unified
    .arm
    .section .text.start, "ax"
    .global _start
_start:
    b       init
    .global params
params:                         @ 0x02010004: filled in by the PC (tools/berrytools/berry_tools.py)
    .ascii  "BTPR"              @ magic
    .space  60
init:
    mov     r0, #0x12           @ IRQ mode, IRQs off
    msr     cpsr_c, r0
    ldr     sp, =0x03007FA0
    mov     r0, #0x1F           @ System mode
    msr     cpsr_c, r0
    ldr     sp, =0x03007E00
    ldr     r0, =main
    mov     lr, pc
    bx      r0
1:  b       1b
    .pool
