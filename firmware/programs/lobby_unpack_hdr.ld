/* lobby_unpack_hdr.ld - the packed lobby's header and start (lobby_unpack.s), position-independent. */
ENTRY(_header)
SECTIONS
{
    . = 0x02000000;
    .image : { KEEP(*(.header)) . = ALIGN(4); }
    /DISCARD/ : { *(.ARM.exidx*) *(.ARM.attributes) *(.comment) }
}
