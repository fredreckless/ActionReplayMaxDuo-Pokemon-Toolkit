/* gcscan.c - look inside one GameCube file for GBA multiboot programs (read only).
 *
 *   gcscan FILE [DUMP_PREFIX]
 *
 * A GBA multiboot image always starts with a cartridge header carrying the 156-byte Nintendo logo
 * (the cartridge's libgcnmultiboot compares it, and the GameCube sends the header in clear). So the
 * logo is searched for in:
 *   - the file as it is ("raw");
 *   - the file unpacked, if it is Yaz0 (Nintendo's own LZ format: 'Yaz0', u32 BE size, data at 0x10);
 *   - every 'LZSS' blob inside it (Colosseum/XD .fsys archives: 'LZSS', u32 BE unpacked size,
 *     u32 BE packed size, u32, data at 0x10; Okumura LZSS, 4 KB ring starting at 0xFEE, filled with 0,
 *     flag bits LSB first, 1 = literal, else 12-bit ring position + 4-bit length + 3).
 * Also images with a blank logo (an ARM b 0xC0, 96h at 0xB2, the SDK crt0 at 0xC0): Colosseum's
 * coupon.bin is one, its logo filled in by the GameCube when sending. And vpk0 blobs (e-Reader apps).
 * Each hit prints "HIT <where> <offset> <title> <code>"; with DUMP_PREFIX, an unpacked blob that
 * contains a hit is written to DUMP_PREFIX_<where>.bin. Unpacking errors print "BAD ...".
 * Logo bytes are not stored here: the first 16 are the search key and the full 156 are checked by
 * CRC-32 (0xD0BEB55E, the same constant duo_events.py uses). */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static const uint8_t KEY[16] = {0x24,0xFF,0xAE,0x51,0x69,0x9A,0xA2,0x21,0x3D,0x84,0x82,0x0A,0x84,0xE4,0x09,0xAD};
static uint32_t crc_table[256];
static void crc_init(void) {
    for (uint32_t i = 0; i < 256; i++) { uint32_t c = i; for (int k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320u ^ (c >> 1) : c >> 1; crc_table[i] = c; }
}
static uint32_t crc32(const uint8_t *p, size_t n) {
    uint32_t c = 0xFFFFFFFFu; while (n--) c = crc_table[(c ^ *p++) & 0xFF] ^ (c >> 8); return c ^ 0xFFFFFFFFu;
}
static uint32_t be32(const uint8_t *p) { return (uint32_t)p[0] << 24 | p[1] << 16 | p[2] << 8 | p[3]; }

static int scan(const uint8_t *b, size_t n, const char *where, const char *dump, int dump_whole) {
    int hits = 0;
    /* (22 Nov) Also images whose logo is blank, as Colosseum's coupon.bin is (the GameCube fills it in
     * when sending): an ARM "b 0xC0" (2E 00 00 EA) at the start, 96h at 0xB2 and the SDK crt0's first
     * instruction "mov r0, #0x12" (12 00 A0 E3) at 0xC0, with a blank logo. */
    for (size_t i = 0; i + 0xC4 <= n; i++) {
        if (b[i] != 0x2E || b[i + 1] || b[i + 2] || b[i + 3] != 0xEA || b[i + 0xB2] != 0x96) continue;
        if (b[i + 0xC0] != 0x12 || b[i + 0xC1] || b[i + 0xC2] != 0xA0 || b[i + 0xC3] != 0xE3) continue;
        int blank = 1;
        for (int k = 4; k < 0xA0; k++) if (b[i + k]) { blank = 0; break; }
        if (!blank) continue;                                   /* (a full logo is reported below) */
        printf("HIT %s %zx blank-logo code=%c%c%c%c size_after=%zu\n", where, i,
               b[i + 0xAC] >= 32 && b[i + 0xAC] < 127 ? b[i + 0xAC] : '.', b[i + 0xAD] >= 32 && b[i + 0xAD] < 127 ? b[i + 0xAD] : '.',
               b[i + 0xAE] >= 32 && b[i + 0xAE] < 127 ? b[i + 0xAE] : '.', b[i + 0xAF] >= 32 && b[i + 0xAF] < 127 ? b[i + 0xAF] : '.', n - i);
        hits++;
    }
    /* (23 Nov) e-Reader applications: Nintendo's vpk0 compression ('vpk0', u32 BE size, method 0/1).
     * Emerald and FR/LG carry one each, and Colosseum/XD three (bg0-2thumbcode.bin); they are sent to an
     * e-Reader over the link cable, not booted by the GBA BIOS, so they have no logo. vpk0.py unpacks. */
    for (size_t i = 0; i + 9 <= n; i++) {
        if (b[i] != 'v' || memcmp(b + i, "vpk0", 4) || b[i + 8] > 1) continue;
        printf("HIT %s %zx vpk0 size=%u method=%u\n", where, i, be32(b + i + 4), b[i + 8]);
        hits++;
    }
    for (size_t i = 4; i + 156 + 0x40 <= n; i++) {
        if (b[i] != 0x24 || memcmp(b + i, KEY, 16)) continue;
        if (crc32(b + i, 156) != 0xD0BEB55Eu) continue;
        const uint8_t *h = b + i - 4;
        char title[13], code[5];
        for (int k = 0; k < 12; k++) title[k] = h[0xA0 + k] >= 32 && h[0xA0 + k] < 127 ? h[0xA0 + k] : '.';
        for (int k = 0; k < 4; k++) code[k] = h[0xAC + k] >= 32 && h[0xAC + k] < 127 ? h[0xAC + k] : '.';
        title[12] = code[4] = 0;
        printf("HIT %s %zx title=%s code=%s first=%02x%02x%02x%02x size_after=%zu\n", where, i - 4, title, code,
               h[0], h[1], h[2], h[3], n - (i - 4));
        hits++;
    }
    if (hits && dump && dump_whole) {
        char name[1024]; snprintf(name, sizeof name, "%s_%s.bin", dump, where);
        FILE *f = fopen(name, "wb"); if (f) { fwrite(b, 1, n, f); fclose(f); printf("DUMP %s\n", name); }
    }
    return hits;
}

static uint8_t *yaz0(const uint8_t *b, size_t n, size_t *outn) {
    uint32_t size = be32(b + 4);
    if (size > (256u << 20)) return NULL;
    uint8_t *o = malloc(size ? size : 1); size_t p = 16, q = 0;
    while (q < size) {
        if (p >= n) { free(o); return NULL; }
        uint8_t code = b[p++];
        for (int bit = 0; bit < 8 && q < size; bit++, code <<= 1) {
            if (code & 0x80) { if (p >= n) { free(o); return NULL; } o[q++] = b[p++]; }
            else {
                if (p + 1 >= n) { free(o); return NULL; }
                uint32_t b1 = b[p], b2 = b[p + 1]; p += 2;
                uint32_t dist = ((b1 & 0x0F) << 8 | b2) + 1, len = b1 >> 4;
                if (len == 0) { if (p >= n) { free(o); return NULL; } len = b[p++] + 0x12; } else len += 2;
                if (dist > q) { free(o); return NULL; }
                while (len-- && q < size) { o[q] = o[q - dist]; q++; }
            }
        }
    }
    *outn = size; return o;
}

static uint8_t *lzss(const uint8_t *b, size_t avail, uint32_t size, size_t *outn) {
    uint8_t ring[4096]; memset(ring, 0, sizeof ring);
    uint32_t r = 4096 - 18; size_t p = 0, q = 0;
    uint8_t *o = malloc(size ? size : 1);
    uint32_t flags = 0;
    while (q < size) {
        if (!((flags >>= 1) & 0x100)) { if (p >= avail) break; flags = b[p++] | 0xFF00; }
        if (flags & 1) { if (p >= avail) break; uint8_t c = b[p++]; o[q++] = c; ring[r++] = c; r &= 4095; }
        else {
            if (p + 1 >= avail) break;
            uint32_t i = b[p] | (b[p + 1] & 0xF0) << 4, j = (b[p + 1] & 0x0F) + 2; p += 2;
            for (uint32_t k = 0; k <= j && q < size; k++) { uint8_t c = ring[(i + k) & 4095]; o[q++] = c; ring[r++] = c; r &= 4095; }
        }
    }
    if (q != size) { free(o); return NULL; }
    *outn = size; return o;
}

int main(int argc, char **argv) {
    if (argc < 2) { fprintf(stderr, "usage: gcscan FILE [DUMP_PREFIX]\n"); return 2; }
    crc_init();
    FILE *f = fopen(argv[1], "rb"); if (!f) { perror(argv[1]); return 1; }
    fseek(f, 0, SEEK_END); size_t n = ftell(f); fseek(f, 0, SEEK_SET);
    uint8_t *b = malloc(n ? n : 1); if (fread(b, 1, n, f) != n) { fclose(f); return 1; } fclose(f);
    const char *dump = argc > 2 ? argv[2] : NULL;
    int hits = scan(b, n, "raw", NULL, 0), blobs = 0, bad = 0;
    if (n > 16 && !memcmp(b, "Yaz0", 4)) {
        size_t on; uint8_t *o = yaz0(b, n, &on);
        if (o) { hits += scan(o, on, "yaz0", dump, 1); free(o); } else { printf("BAD yaz0\n"); bad++; }
    }
    for (size_t i = 0; i + 16 <= n; i++) {
        if (b[i] != 'L' || memcmp(b + i, "LZSS", 4)) continue;
        uint32_t size = be32(b + i + 4), csize = be32(b + i + 8);
        if (size == 0 || size > (64u << 20) || csize < 16 || i + csize > n + 16) continue;
        size_t on; uint8_t *o = lzss(b + i + 16, n - i - 16, size, &on);
        char where[64]; snprintf(where, sizeof where, "lzss@%zx", i);
        blobs++;
        if (o) { hits += scan(o, on, where, dump, 1); free(o); } else { printf("BAD %s size=%u\n", where, size); bad++; }
    }
    printf("DONE bytes=%zu lzss_blobs=%d bad=%d hits=%d\n", n, blobs, bad, hits);
    free(b); return 0;
}
