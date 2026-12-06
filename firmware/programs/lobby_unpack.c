/* lobby_unpack.c - unpacks the lobby to 0x02000000 and starts it (lobby_unpack.s says how it's sent).
 * Runs from IWRAM, in ARM state (built -marm: four times quicker than Thumb from EWRAM). From a cartridge
 * the packed program is read where it is. After a multiboot send it's in EWRAM, below the place the
 * program unpacks to, so it's first moved to the top of EWRAM; the build checks that unpacking from
 * there never writes over packed bytes not yet read (lobby.py: pack_for_sending). */
typedef unsigned int u32;
typedef unsigned char u8;
u32 inflate_raw(const u8 *src, u8 *dst, u32 dst_max);

#define EWRAM 0x02000000u
#define EWRAM_END 0x02040000u

__attribute__((section(".entry"), noreturn)) void unpack(const u8 *packed, u32 len, u32 base)
{
    const u8 *src = packed;
    if (base < 0x08000000u) {                       /* in EWRAM: up to the top first (backwards: they overlap) */
        u8 *top = (u8 *)((EWRAM_END - len) & ~3u);
        for (u32 i = len; i-- > 0;) top[i] = packed[i];
        src = top;
    }
    inflate_raw(src, (u8 *)EWRAM, EWRAM_END - EWRAM);
    __asm__ volatile("ldr r0, =0x020000C0\n bx r0" ::: "r0");    /* the lobby's own start (ARM) */
    for (;;) ;
}
