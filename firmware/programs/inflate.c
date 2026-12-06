/* inflate.c - a small DEFLATE decoder (RFC 1951) for the lobby (docs/LOBBY.md): the build packs the
 * Pokemon icons with Python's zlib, in chunks, and the lobby unpacks a chunk when it needs an icon.
 * Written for the ARM7TDMI in Thumb: no division, no library. Huffman codes are decoded a bit at a time
 * from canonical code counts, which is small and quite fast enough for a few kilobytes at a time. */
typedef unsigned int u32;
typedef unsigned short u16;
typedef unsigned char u8;

struct huff {
    u16 count[16]; u16 symbol[320];
#ifdef INFLATE_FAST
    u16 fast[512];          /* the next 9 bits -> length << 9 | symbol, for codes of up to 9 bits (0: longer) */
#endif
};
struct state {
    const u8 *in; u32 bitbuf, bitcnt;
    u8 *out; u32 outlen, outmax;
    struct huff lencode, distcode;
};

static u32 bits(struct state *s, u32 need)
{
    u32 val = s->bitbuf;
    while (s->bitcnt < need) {
        val |= (u32)(*s->in++) << s->bitcnt;
        s->bitcnt += 8;
    }
    s->bitbuf = val >> need;
    s->bitcnt -= need;
    return val & ((1u << need) - 1);
}

static int decode(struct state *s, const struct huff *h)
{
#ifdef INFLATE_FAST
    /* (the unpacker that starts the lobby, lobby_unpack.c: a table for the common short codes; it may read
     * a byte or two ahead of the code, which is never past the packed program's padding) */
    while (s->bitcnt < 9) { s->bitbuf |= (u32)(*s->in++) << s->bitcnt; s->bitcnt += 8; }
    u32 e = h->fast[s->bitbuf & 511];
    if (e) { s->bitbuf >>= e >> 9; s->bitcnt -= e >> 9; return e & 511; }
#endif
    int code = 0, first = 0, index = 0;
    for (int len = 1; len < 16; len++) {
        code |= bits(s, 1);
        int count = h->count[len];
        if (code - count < first) return h->symbol[index + (code - first)];
        index += count;
        first += count;
        first <<= 1;
        code <<= 1;
    }
    return -1;
}

static void construct(struct huff *h, const u8 *length, int n)
{
    u16 offs[16];
    for (int len = 0; len < 16; len++) h->count[len] = 0;
    for (int sym = 0; sym < n; sym++) h->count[length[sym]]++;
    offs[1] = 0;
    for (int len = 1; len < 15; len++) offs[len + 1] = offs[len] + h->count[len];
    for (int sym = 0; sym < n; sym++)
        if (length[sym]) h->symbol[offs[length[sym]]++] = sym;
#ifdef INFLATE_FAST
    for (int i = 0; i < 512; i++) h->fast[i] = 0;
    int code = 0, index = 0;
    for (int len = 1; len <= 9; len++) {
        for (int k = 0; k < h->count[len]; k++, code++, index++) {
            u32 rev = 0;                                   /* the code's bits as they arrive: first bit lowest */
            for (int b = 0; b < len; b++) rev |= ((code >> b) & 1) << (len - 1 - b);
            for (u32 i = rev; i < 512; i += 1u << len) h->fast[i] = len << 9 | h->symbol[index];
        }
        code <<= 1;
    }
#endif
}

static const u16 LBASE[29] = { 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83,
                               99, 115, 131, 163, 195, 227, 258 };
static const u8 LEXT[29] = { 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0 };
static const u16 DBASE[30] = { 1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025,
                               1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577 };
static const u8 DEXT[30] = { 0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12,
                             13, 13 };

static int codes(struct state *s)
{
    for (;;) {
        int sym = decode(s, &s->lencode);
        if (sym < 0) return -1;
        if (sym < 256) {
            if (s->outlen >= s->outmax) return -2;
            s->out[s->outlen++] = sym;
        } else if (sym == 256) {
            return 0;
        } else {
            sym -= 257;
            if (sym >= 29) return -3;
            u32 len = LBASE[sym] + bits(s, LEXT[sym]);
            int ds = decode(s, &s->distcode);
            if (ds < 0 || ds >= 30) return -4;
            u32 dist = DBASE[ds] + bits(s, DEXT[ds]);
            if (dist > s->outlen || s->outlen + len > s->outmax) return -5;
            while (len--) { s->out[s->outlen] = s->out[s->outlen - dist]; s->outlen++; }
        }
    }
}

static u8 lengths[320];

static int fixed(struct state *s)
{
    int sym = 0;
    for (; sym < 144; sym++) lengths[sym] = 8;
    for (; sym < 256; sym++) lengths[sym] = 9;
    for (; sym < 280; sym++) lengths[sym] = 7;
    for (; sym < 288; sym++) lengths[sym] = 8;
    construct(&s->lencode, lengths, 288);
    for (sym = 0; sym < 30; sym++) lengths[sym] = 5;
    construct(&s->distcode, lengths, 30);
    return codes(s);
}

static int dynamic(struct state *s)
{
    static const u8 ORDER[19] = { 16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15 };
    int nlen = bits(s, 5) + 257, ndist = bits(s, 5) + 1, ncode = bits(s, 4) + 4, index;
    for (index = 0; index < ncode; index++) lengths[ORDER[index]] = bits(s, 3);
    for (; index < 19; index++) lengths[ORDER[index]] = 0;
    construct(&s->lencode, lengths, 19);
    index = 0;
    while (index < nlen + ndist) {
        int sym = decode(s, &s->lencode), len = 0, rep;
        if (sym < 0) return -6;
        if (sym < 16) { lengths[index++] = sym; continue; }
        if (sym == 16) { if (!index) return -7; len = lengths[index - 1]; rep = 3 + bits(s, 2); }
        else if (sym == 17) rep = 3 + bits(s, 3);
        else rep = 11 + bits(s, 7);
        if (index + rep > nlen + ndist) return -8;
        while (rep--) lengths[index++] = len;
    }
    construct(&s->lencode, lengths, nlen);
    construct(&s->distcode, lengths + nlen, ndist);
    return codes(s);
}

/* Raw DEFLATE (no zlib header) from src into dst; returns the bytes written, or 0 on an error. */
u32 inflate_raw(const u8 *src, u8 *dst, u32 dst_max)
{
#ifdef INFLATE_STATE_PERSIST
    static struct state s __attribute__((section(".persist")));   /* (the lobby: not among the link engines' variables
                                                                    * it puts back between visits, so stored once) */
#else
    static struct state s;
#endif
    s.in = src; s.bitbuf = 0; s.bitcnt = 0; s.out = dst; s.outlen = 0; s.outmax = dst_max;
    int last, err;
    do {
        last = bits(&s, 1);
        u32 type = bits(&s, 2);
        if (type == 0) {                                   /* stored */
            s.bitbuf = 0; s.bitcnt = 0;
            u32 len = s.in[0] | s.in[1] << 8;
            s.in += 4;
            if (s.outlen + len > s.outmax) return 0;
            while (len--) s.out[s.outlen++] = *s.in++;
            err = 0;
        } else if (type == 1) err = fixed(&s);
        else if (type == 2) err = dynamic(&s);
        else err = -9;
        if (err) return 0;
    } while (!last);
    return s.outlen;
}
