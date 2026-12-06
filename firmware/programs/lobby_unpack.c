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

#define R16(a) (*(volatile unsigned short *)(a))

/* After a multiboot send, the sending library (Nintendo's, pret:pokeemerald/src/multiboot.c
 * MultiBootHandShake; the DUO's firmware/programs/mbsend.c) checks that the program it sent is running:
 * the program echoes each word one transfer later, and after 0001, 0000 answers with its game code
 * (header bytes 0xAC-0xAF) in two halves. This is the received program's part, not the BIOS's (GBATEK),
 * so the lobby does it here, first thing; without it the sender reports a failed send although the
 * lobby started (as the Virtual DUO showed). No sender (a cartridge, an emulator): gives up after about
 * half a second. The answers are tests/multiboot_model.py's, which hwsim checks against that library. */
static void answer_sender(const u8 *header)
{
    u32 gc_lo = header[0xAC] | header[0xAD] << 8, gc_hi = header[0xAE] | header[0xAF] << 8;
    u32 last2 = 0xFFFFFFFFu, stage = 0, idle = 0;
    R16(0x04000128) |= 0x4000;                  /* SIOCNT: the serial flag on each transfer (polled) */
    R16(0x04000202) = 0x80;
    for (;;) {
        if (!(R16(0x04000202) & 0x80)) {
            if (++idle > 1500000) return;       /* (no sender, or it has finished) */
            continue;
        }
        R16(0x04000202) = 0x80;
        idle = 0;
        u32 w = R16(0x04000120), reply;
        if (stage == 2) { R16(0x0400012A) = 0; return; }   /* (it has seen the game code's second half) */
        if (stage == 1) { reply = gc_hi; stage = 2; }
        else {
            last2 = last2 << 16 | w;
            if (last2 == 0x00010000u) { reply = gc_lo; stage = 1; }
            else reply = w;
        }
        R16(0x0400012A) = reply;
    }
}

__attribute__((section(".entry"), noreturn)) void unpack(const u8 *packed, u32 len, u32 base)
{
    const u8 *src = packed;
    if (base < 0x08000000u) answer_sender((const u8 *)base);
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
