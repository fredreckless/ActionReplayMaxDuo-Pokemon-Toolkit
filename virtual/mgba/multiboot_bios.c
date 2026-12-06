/* multiboot_bios.c - the GBA BIOS's two halves of a multiboot, for the Virtual DUO (docs/MULTIBOOT.md).
 *
 * mGBA's built-in BIOS has no MultiBoot (SWI 25h is a stub) and no "waiting for a program" screen, so a
 * multiboot send can't be rehearsed with it. apply_multiboot.py puts this code into that built-in BIOS at
 * 0x3000, where it runs on the emulated CPUs and talks over the emulated link cable like any game:
 *
 *   mb_master   SWI 25h, the sending GBA's side (the DUO's own BIOS on hardware): the length, the program
 *               encrypted in 16-bit halves, 0065 until every slave says 0075, 0066, and the CRC exchange.
 *   mb_reset    the BIOS's start on a GBA switched on: with a cartridge, the cartridge; without one, wait
 *               for a program over the cable (MultiPlay, 115 kbit/s), as player 1 to 3, answer the
 *               sending library's handshake and the BIOS transfer, check the CRC and start the program
 *               at 0x020000C0, as the real BIOS does.
 *
 * Both follow GBATEK's "BIOS Multi Boot" table and pseudo-code, and they're the same protocol as
 * tests/multiboot_model.py (checked word for word against Nintendo's library, firmware/programs/mbsend.c,
 * in hwsim): the two details GBATEK leaves open (the byte order inside dword(pp,cc,cc,cc), and which
 * 16-bit half goes first) are chosen the same way here on both sides. On hardware both ends are the real
 * BIOS, so none of this goes near the cable from our code. Not simulated: the BIOS's own logo and sound,
 * and its check of the header's Nintendo logo (the lobby's header is copied from the owner's own ROM).
 *
 * It runs from the BIOS's ROM: no globals, only locals. */
typedef unsigned int u32;
typedef unsigned short u16;
typedef unsigned char u8;

#define R8(a)  (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define SIOMULTI(n) R16(0x04000120 + 2 * (n))
#define SIOCNT      R16(0x04000128)
#define SIOMLT_SEND R16(0x0400012A)
#define RCNT        R16(0x04000134)
#define REG_IF      R16(0x04000202)
#define REG_IME     R16(0x04000208)
#define VCOUNT      R16(0x04000006)

#define C_INIT 0xFFF8u                  /* GBATEK: MultiPlay c, x, k, and m's multiplier */
#define X_KEY  0xA517u
#define K_KEY  0x6465646Fu
#define M_MUL  0x6F646573u

void mb_reset(void);

__attribute__((naked, section(".start"))) void _entries(void)
{
    __asm__ volatile("b mb_master_c\n"          /* 0x3000: SWI 25h (swiTable[0x25]) */
                     "b mb_reset\n");           /* 0x3004: the reset vector */
}

static u32 crc_step(u32 c, u32 data)            /* GBATEK: c ^= data; 32 times: c = c >> 1, ^ x if a 1 fell out */
{
    c ^= data;
    for (int i = 0; i < 32; i++) c = (c & 1) ? (c >> 1) ^ X_KEY : c >> 1;
    return c;
}

static void pause(u32 n) { while (n--) __asm__ volatile(""); }

__attribute__((noreturn)) static void go(u32 at)
{
    __asm__ volatile("bx %0" :: "r"(at));
    __builtin_unreachable();
}

/* ---------------------------------------------------------------- the sender: SWI 25h, MultiBoot */

static void xfer(u32 word, u16 *seen)           /* one MultiPlay transfer: what each slave had loaded before it */
{
    pause(150);                                 /* (the BIOS's gap, ~36 us: the slaves load their next word) */
    SIOMLT_SEND = (u16)word;
    SIOCNT |= 0x80;
    while (SIOCNT & 0x80) ;
    for (int k = 1; k <= 3; k++) seen[k] = SIOMULTI(k);
}

/* r0: the library's MultiBootParam (pret:pokeemerald/include/gba/multiboot.h), r1: the mode (1, MultiPlay).
 * Returns 0 if every slave's CRC matched. */
__attribute__((used)) u32 mb_master_c(const u8 *p, u32 mode)
{
    u32 hh = p[0x14], pp = p[0x1C], client = p[0x1E] & 0x0E;
    const u8 *src = *(const u8 *const *)(p + 0x20), *end = *(const u8 *const *)(p + 0x24);
    u32 len = (u32)(end - src), ok = 0, cpsr;
    u16 seen[4];
    if (mode != 1 || !client || (len & 15) || len < 0x100 || len > 0x3FF40) return 1;
    __asm__ volatile("mrs %0, cpsr\n orr r12, %0, #0x80\n msr cpsr_c, r12" : "=r"(cpsr) :: "r12");   /* (no interrupts) */
    pause(260000);                              /* 1/16 second */
    xfer(len / 4 - 0x34, seen);                 /* llll: the slaves answer 73rr, their random byte */
    u32 rr[4] = { 0, 0xFF, 0xFF, 0xFF };
    for (int k = 1; k <= 3; k++) {
        if (!(client & 1 << k)) continue;
        if (seen[k] >> 8 != 0x73) goto out;
        rr[k] = seen[k] & 0xFF;
    }
    u32 m = pp | p[0x19] << 8 | p[0x1A] << 16 | p[0x1B] << 24;
    u32 f = hh | rr[1] << 8 | rr[2] << 16 | rr[3] << 24;
    u32 c = C_INIT;
    for (u32 off = 0; off < len; off += 4) {    /* the program after its header, encrypted */
        u32 data = src[off] | src[off + 1] << 8 | src[off + 2] << 16 | (u32)src[off + 3] << 24;
        c = crc_step(c, data);
        m = M_MUL * m + 1;
        u32 enc = data ^ (0u - 0x2000000u - (0xC0 + off)) ^ m ^ K_KEY;
        xfer(enc & 0xFFFF, seen);
        xfer(enc >> 16, seen);
    }
    c = crc_step(c, f) & 0xFFFF;
    for (int i = 0;; i++) {                     /* 0065 until every slave says 0075 */
        if (i == 64) goto out;
        xfer(0x0065, seen);
        int all = 1;
        for (int k = 1; k <= 3; k++) if ((client & 1 << k) && seen[k] != 0x0075) all = 0;
        if (all) break;
    }
    xfer(0x0066, seen);
    xfer(c, seen);                              /* the CRCs, both ways */
    ok = 1;
    for (int k = 1; k <= 3; k++) if ((client & 1 << k) && seen[k] != c) ok = 0;
out:
    __asm__ volatile("msr cpsr_c, %0" :: "r"(cpsr));
    return ok ? 0 : 1;
}

/* ---------------------------------------------------------------- the receiver: a GBA with no cartridge */

__attribute__((noreturn, used)) static void receive(void)
{
    for (;;) {
        u32 phase = 0, hdr_n = 0, length = 0, n = 0, k = 0, cc_sent = 0, pp = 0, hh = 0, lo = 0;
        u32 seed = 0x1234 + VCOUNT, m = 0, f = 0, c = 0, crc = 0, bit = 2, slot = 1;
        u32 cc = (seed * 0x41C64E6D + 0x3039) >> 16 & 0xFF, rr = (seed * 0x6C078965 + 1) >> 16 & 0xFF;
        RCNT = 0;
        SIOCNT = 0x2003;                        /* MultiPlay, 115 kbit/s */
        SIOCNT = 0x6003;                        /* (and its interrupt flag on each transfer: polled, not taken) */
        SIOMLT_SEND = 0x0000;
        REG_IF = 0x80;
        for (;;) {
            while (!(REG_IF & 0x80)) ;
            REG_IF = 0x80;
            u32 w = SIOMULTI(0), reply = SIOMLT_SEND;
            slot = SIOCNT >> 4 & 3;
            if (!slot) slot = 1;
            bit = 1u << slot;
            switch (phase) {
            case 0: {                           /* the library's handshake (GBATEK's rows; each answer is
                                                 * seen by the sender one transfer later) */
                u32 hi = w >> 8;
                if (hi == 0x62) reply = 0x7200 | bit;
                else if (hi == 0x61) { reply = 0x6000 | bit; phase = 1; hdr_n = 0; }
                else if (hi == 0x63) {          /* 63pp: 73cc the first time, then anything */
                    pp = w & 0xFF;
                    reply = 0x7300 | (cc_sent ? (VCOUNT & 0xFF) : cc);
                    cc_sent = 1;
                } else if (hi == 0x64) {        /* 64hh: 73rr, the random byte for the encryption */
                    hh = w & 0xFF;
                    reply = 0x7300 | rr;
                    phase = 3;
                } else reply = 0x7200 | bit;
                break; }
            case 1:                             /* the header, 0x60 half-words, to 0x02000000 */
                R16(0x02000000 + 2 * hdr_n) = (u16)w;
                hdr_n++;
                reply = (0x60 - hdr_n) << 8 | bit;
                if (hdr_n == 0x60) phase = 2;
                break;
            case 2:                             /* (the 6200 after it) */
                reply = 0x7200 | bit;
                phase = 0;
                break;
            case 3: {                           /* the BIOS: llll, the length */
                length = (w + 0x34) * 4;
                reply = 0x00C0;
                n = 0;
                u32 ccs = 0xFFFFFF & ~(0xFFu << 8 * (slot - 1)) | cc << 8 * (slot - 1);
                u32 rrs = 0xFFFFFF & ~(0xFFu << 8 * (slot - 1)) | rr << 8 * (slot - 1);
                m = pp | ccs << 8;
                f = hh | rrs << 8;
                c = C_INIT;
                phase = length >= 0x100 && length <= 0x3FF40 ? 4 : 0;
                break; }
            case 4:                             /* the program, decrypted to 0x020000C0 as it comes */
                if (!(n & 1)) lo = w;
                else {
                    u32 ptr = 0xC0 + 2 * (n - 1);
                    u32 enc = lo | w << 16;
                    m = M_MUL * m + 1;
                    u32 data = enc ^ (0u - 0x2000000u - ptr) ^ m ^ K_KEY;
                    c = crc_step(c, data);
                    R32(0x02000000 + ptr) = data;
                }
                n++;
                reply = (0xC0 + 2 * n) & 0xFFFF;
                if (n == length / 2) { phase = 5; k = 0; }
                break;
            case 5:                             /* 0065 -> 0074, 0075; 0066 -> our CRC */
                if (w == 0x0065) reply = ++k < 2 ? 0x0074 : 0x0075;
                else if (w == 0x0066) { crc = crc_step(c, f) & 0xFFFF; reply = crc; phase = 6; }
                break;
            case 6:                             /* the sender's CRC: the same, or start again */
                SIOMLT_SEND = 0xFFFF;
                if (w == crc) {
                    R8(0x020000C4) = 3;         /* (GBATEK: the boot mode, MultiPlay, and the slave's number) */
                    R8(0x020000C5) = slot;
                    go(0x020000C0);
                }
                goto again;
            }
            SIOMLT_SEND = (u16)reply;
        }
    again: ;
    }
}

__attribute__((noreturn, used)) static void boot(void)
{
    if (R8(0x080000B2) == 0x96) go(0x08000000);         /* a cartridge (its header's fixed byte): start it */
    if (R32(0x020000C0)) go(0x020000C0);                /* a program mGBA put in EWRAM itself */
    REG_IME = 0;
    receive();
}

__attribute__((naked)) void mb_reset(void)
{
    __asm__ volatile("mov r0, #0xD3\n msr cpsr_c, r0\n ldr sp, =0x03007FE0\n"    /* SVC */
                     "mov r0, #0xD2\n msr cpsr_c, r0\n ldr sp, =0x03007FA0\n"    /* IRQ */
                     "mov r0, #0xDF\n msr cpsr_c, r0\n ldr sp, =0x03007F00\n"    /* system, as games expect */
                     "b boot\n .ltorg");
}
