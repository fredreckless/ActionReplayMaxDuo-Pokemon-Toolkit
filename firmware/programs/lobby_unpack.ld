/* lobby_unpack.ld - the unpacker runs from IWRAM (lobby_unpack.s copies it there). */
ENTRY(unpack)
SECTIONS
{
    . = 0x03000000;
    .iwram : {
        KEEP(*(.entry))
        *(.text .text.*)
        *(.rodata .rodata.*)
        *(.data .data.*)
        . = ALIGN(4);
        __unpack_end = .;
    }
    .bss (NOLOAD) : { *(.bss .bss.* COMMON) }
    /DISCARD/ : { *(.ARM.exidx*) *(.ARM.attributes) *(.comment) }
}
