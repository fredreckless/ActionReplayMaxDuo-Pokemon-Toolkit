/* biosdump.c - read the DUO's own GBA BIOS (16 KB) and hand it to the PC (22 November 2026;
 * docs/DUO_RESOURCES.md, docs/GAMECUBE_MULTIBOOT.md). Read only: nothing is written anywhere but this
 * program's buffer in EWRAM; no cartridge, save or flash is touched.
 *
 * The BIOS can only be read by code running inside it, so the program asks a BIOS routine to read for
 * it. GBATEK, SWI 1Fh MidiKey2Freq: "This function is particularly popular because it allows to read
 * from BIOS memory without copy protection range checks. The formula to read one byte (a) from address
 * (i, 0..3FFF) is: a = (MidiKey2Freq(i-(((i AND 3)+1)OR 3), 168, 0) * 2) SHR 24". (The routine reads the
 * 32-bit word at its argument + 4; an unaligned read is rotated so that the wanted byte is the top one.)
 *
 * PC side (duo_events.py bios): POLL 1 reads all 16 KB and answers the CRC-32; POLL 2 | (n << 8) answers
 * word n (0..0xFFF); POLL 0 answers 1 once read. STOP ends the program. The buffer is the EWRAM that
 * nothing else uses while a program runs (tools/duo_memory_map.py; the same as mbsend's). */
typedef unsigned int u32;
typedef unsigned char u8;

typedef struct {
    void (*send8)(const void *);
    void (*recv8)(void *);
    u32 (*avail)(void);
    void (*idle)(void);
    void (*log)(const char *);
    void (*log1)(const char *, u32);
    void (*reply)(u32 cmd, u32 value);
    u32 (*crc32)(const void *, u32);
} api_t;

#define BIOS_SIZE 0x4000
#define BUF_AT    0x02000400
#define BUF       ((u8 *)BUF_AT)
#define BUF_WORDS ((u32 *)BUF_AT)

static u32 stop_requested, dumped, crc;
static u8 pkt[8];

/* GBATEK: SWI 1Fh MidiKey2Freq, r0 = WaveData pointer, r1 = MIDI key, r2 = fine adjust; returns r0 */
__attribute__((noinline)) static u32 MidiKey2Freq(u32 wa, u32 mk, u32 fp)
{
    register u32 r0 asm("r0") = wa;
    register u32 r1 asm("r1") = mk;
    register u32 r2 asm("r2") = fp;
    asm volatile("svc 0x1F" : "+r"(r0), "+r"(r1), "+r"(r2) : : "r3", "r12", "lr", "memory", "cc");
    return r0;
}

static void read_bios(api_t *api)
{
    for (u32 i = 0; i < BIOS_SIZE; i++)
        BUF[i] = (u8)((MidiKey2Freq(i - (((i & 3) + 1) | 3), 168, 0) * 2) >> 24);
    crc = api->crc32(BUF, BIOS_SIZE);
    dumped = 1;
}

static void pc_service(api_t *api)
{
    if (!api->avail())
        return;
    api->recv8(pkt);
    u32 arg = pkt[4] | pkt[5] << 8 | pkt[6] << 16 | (u32)pkt[7] << 24, v;
    if (pkt[3] == 0x2B) {
        api->reply(0x2B, dumped);
        stop_requested = 1;
        return;
    }
    switch (arg & 0xFF) {
    case 0: v = dumped; break;
    case 1: read_bios(api); v = crc; break;
    case 2: { u32 n = arg >> 8; v = (dumped && n < BIOS_SIZE / 4) ? BUF_WORDS[n] : 0xFFFFFFFF; break; }
    default: v = 0xFFFFFFFF; break;
    }
    api->reply(0x2A, v);
}

__attribute__((section(".text.start")))
u32 start(api_t *api)
{
    api->log("Reading the GBA BIOS");
    while (!stop_requested)
        pc_service(api);
    return dumped;
}
