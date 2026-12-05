/* lobby.ld - the lobby runs where the BIOS puts a multiboot program: 0x02000000 (256 KB of EWRAM).
 * __snap_start..__snap_end: the link engine's variables (trade.c), put back as they were before each
 * visit to the Trade Center. The lobby's own (.persist) are kept. */
ENTRY(_header)
SECTIONS
{
    . = 0x02000000;
    .image : {
        KEEP(*(.header))
        *(.text .text.*)
        *(.rodata .rodata.*)
        . = ALIGN(4);
        __snap_start = .;
        *(.data .data.*)
        *(.bss .bss.* COMMON)
        . = ALIGN(4);
        __snap_end = .;
        *(.persist)
        . = ALIGN(16);
        __image_end = .;
    }
    /DISCARD/ : { *(.ARM.exidx*) *(.ARM.attributes) *(.comment) }
}
