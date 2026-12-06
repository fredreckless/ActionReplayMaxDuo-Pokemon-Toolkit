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
    u32 calls_end = ((const u32 *)packed)[-1];          /* (the unpacker's last word: lobby.py _thumb_calls) */
    if (base < 0x08000000u) {                       /* in EWRAM: up to the top first (backwards: they overlap) */
        u8 *top = (u8 *)((EWRAM_END - len) & ~3u);
        for (u32 i = len; i-- > 0;) top[i] = packed[i];
        src = top;
    }
    inflate_raw(src, (u8 *)EWRAM, EWRAM_END - EWRAM);
    /* Thumb calls back from "where to" to "how far", as they were built */
    u8 *p = (u8 *)EWRAM;
    for (u32 i = 0; i + 4 <= calls_end;) {
        u32 h1 = p[i] | p[i + 1] << 8, h2 = p[i + 2] | p[i + 3] << 8;
        if ((h1 & 0xF800) == 0xF000 && (h2 & 0xF800) == 0xF800) {
            u32 v = (((h1 & 0x7FF) << 11 | (h2 & 0x7FF)) - ((i + 4) >> 1)) & 0x3FFFFF;
            h1 = 0xF000 | v >> 11; h2 = 0xF800 | (v & 0x7FF);
            p[i] = h1; p[i + 1] = h1 >> 8; p[i + 2] = h2; p[i + 3] = h2 >> 8;
            i += 4;
        } else i += 2;
    }
    __asm__ volatile("ldr r0, =0x020000C0\n bx r0" ::: "r0");    /* the lobby's own start (ARM) */
    for (;;) ;
}
