/* Berry tools: a save inspector (read only) and a clock setter for Pokemon Ruby, Sapphire, Emerald,
 * FireRed and LeafGreen, sent to a GBA by the Action Replay MAX DUO inside the owner's own Berry Fix program (whose loader answers the link
 * cable's handshake and then unpacks this). Our own code throughout; the facts it relies on (save layout,
 * flags, game stats, the RTC protocol) are from pret's decompilations (pokeruby, pokeemerald, pokefirered) and GBATEK.
 *
 * Read only in inspect mode: the save chip is only read (its bank-switch command is a command, not a
 * write to the save), and the clock chip is only read. Clock mode writes the clock chip, and only after
 * the player presses A on a screen that shows the old and the new time. */
#include "gba.h"

/* ------------------------------------------------------------------ small library */
static void *mset(void *d, int v, u32 n) { u8 *p = d; while (n--) *p++ = (u8)v; return d; }
static void mcpy(void *d, const void *s, u32 n) { u8 *a = d; const u8 *b = s; while (n--) *a++ = *b++; }
u32 __aeabi_uidiv(u32 n, u32 d) {
    u32 q = 0, bit = 1;
    if (!d) return 0;
    while (d < n && !(d & 0x80000000u)) { d <<= 1; bit <<= 1; }
    while (bit) { if (n >= d) { n -= d; q |= bit; } d >>= 1; bit >>= 1; }
    return q;
}
s32 __aeabi_idiv(s32 n, s32 d) {
    int neg = (n < 0) ^ (d < 0);
    u32 q = __aeabi_uidiv(n < 0 ? -n : n, d < 0 ? -d : d);
    return neg ? -(s32)q : (s32)q;
}
static u32 umod(u32 n, u32 d) { return n - __aeabi_uidiv(n, d) * d; }
void *memset(void *d, int v, u32 n) { return mset(d, v, n); }
void *memcpy(void *d, const void *s, u32 n) { mcpy(d, s, n); return d; }

static u32 rd16(const u8 *p) { return p[0] | p[1] << 8; }
static u32 rd32(const u8 *p) { return p[0] | p[1] << 8 | p[2] << 16 | (u32)p[3] << 24; }
static int popcount8(u8 v) { int n = 0; while (v) { n += v & 1; v >>= 1; } return n; }

/* ------------------------------------------------------------------ Gen 3 text */
/* the game's own character set (pokeruby charmap.txt), for our ASCII strings */
static u8 g3(char c) {
    if (c >= '0' && c <= '9') return 0xA1 + (c - '0');
    if (c >= 'A' && c <= 'Z') return 0xBB + (c - 'A');
    if (c >= 'a' && c <= 'z') return 0xD5 + (c - 'a');
    switch (c) {
    case ' ': return 0x00; case '!': return 0xAB; case '?': return 0xAC; case '.': return 0xAD;
    case '-': return 0xAE; case ',': return 0xB8; case '/': return 0xBA; case ':': return 0xF0;
    case '(': return 0x5C; case ')': return 0x5D; case '%': return 0x5B; case '&': return 0x2D;
    case '+': return 0x2E; case '=': return 0x35; case ';': return 0x36; case '\'': return 0xB4;
    case '"': return 0xB2; case '*': return 0xB9;    /* (x) */
    case '$': return 0xB7;                           /* the money sign */
    case '<': return 0x85; case '>': return 0x86;
    case '@': return 0xB5;                           /* male sign */
    case '^': return 0xB6;                           /* female sign */
    case '~': return 0x34;                           /* "Lv" */
    }
    return 0xAC;
}

/* ------------------------------------------------------------------ the font */
extern const u8 builtin_font[256 * 16];         /* font_builtin.c: generated, not Nintendo's */
static const u8 *font;
static u8 widths[256];

static void font_init(void) {
    font = params.font_ofs ? (const u8 *)(0x02010000 + params.font_ofs) : builtin_font;
    for (int c = 0; c < 256; c++) {             /* width = rightmost lit column + 2 (as the game spaces) */
        int w = 0;
        for (int r = 0; r < 16; r++) {
            u8 row = font[c * 16 + r];
            for (int x = 7; x >= 0; x--) if (row & (0x80 >> x)) { if (x + 1 > w) w = x + 1; break; }
        }
        widths[c] = w ? w + 1 : 4;
    }
    widths[0] = 4;                               /* space */
}

/* ------------------------------------------------------------------ drawing (mode 3, 240x160) */
static void px(int x, int y, u16 c) { if ((unsigned)x < 240 && (unsigned)y < 160) VRAM[y * 240 + x] = c; }
static volatile u32 fillword;
static void fill16(volatile u16 *dst, u16 c, u32 n) {         /* DMA3, fixed source, 16-bit units */
    fillword = c | (u32)c << 16;
    REG32(0x040000D4) = (u32)&fillword;
    REG32(0x040000D8) = (u32)dst;
    REG32(0x040000DC) = n | 0x81000000;                        /* enable, source fixed, 16-bit */
}
static void rect(int x, int y, int w, int h, u16 c) {
    if (x < 0) { w += x; x = 0; }
    if (y < 0) { h += y; y = 0; }
    if (x + w > 240) w = 240 - x;
    if (y + h > 160) h = 160 - y;
    if (w <= 0 || h <= 0) return;
    for (int j = 0; j < h; j++) fill16(VRAM + (y + j) * 240 + x, c, w);
}

#define C_TEXT   RGB(0x38, 0x38, 0x38)          /* the games' text colours */
#define C_SHADOW RGB(0xD8, 0xD8, 0xD0)
#define C_WHITE  RGB(0xF8, 0xF8, 0xF8)
#define C_BLUE   RGB(0x30, 0x50, 0xA8)
#define C_RED    RGB(0xD0, 0x38, 0x30)
#define C_GREEN  RGB(0x38, 0x98, 0x48)
#define C_GREY   RGB(0x90, 0x90, 0x98)
#define C_GOLD   RGB(0xE0, 0xB0, 0x20)

static u16 c_theme, c_theme_dark, c_theme_light;   /* Ruby red or Sapphire blue */

static int glyph(int x, int y, u8 c, u16 fg, u16 sh) {
    const u8 *g = font + c * 16;
    for (int pass = 0; pass < 2; pass++)
        for (int r = 0; r < 16; r++) {
            u8 row = g[r];
            for (int i = 0; i < 8; i++)
                if (row & (0x80 >> i)) {
                    if (pass == 0) { px(x + i + 1, y + r, sh); px(x + i, y + r + 1, sh); px(x + i + 1, y + r + 1, sh); }
                    else px(x + i, y + r, fg);
                }
        }
    return widths[c];
}
/* Gen 3 string (0xFF ends it), at most n characters */
static int text_g3(int x, int y, const u8 *s, int n, u16 fg, u16 sh) {
    for (int i = 0; i < n && s[i] != 0xFF; i++) x += glyph(x, y, s[i], fg, sh);
    return x;
}
static int text(int x, int y, const char *s, u16 fg) {
    while (*s) x += glyph(x, y, g3(*s++), fg, C_SHADOW);
    return x;
}
static int text_w(const char *s) { int w = 0; while (*s) w += widths[g3(*s++)]; return w; }
static void text_r(int xr, int y, const char *s, u16 fg) { text(xr - text_w(s), y, s, fg); }

/* number formatting */
static char nbuf[16];
static const char *num(u32 v) {
    char t[12]; int n = 0;
    do { t[n++] = '0' + umod(v, 10); v = __aeabi_uidiv(v, 10); } while (v);
    for (int i = 0; i < n; i++) nbuf[i] = t[n - 1 - i];
    nbuf[n] = 0;
    return nbuf;
}
static const char *num0(u32 v, int digits) {     /* zero padded */
    for (int i = digits - 1; i >= 0; i--) { nbuf[i] = '0' + umod(v, 10); v = __aeabi_uidiv(v, 10); }
    nbuf[digits] = 0;
    return nbuf;
}
static char lbuf[48];
static const char *cat(const char *a, const char *b) {       /* (small helper for "label value" pairs) */
    int n = 0;
    while (*a && n < 47) lbuf[n++] = *a++;
    while (*b && n < 47) lbuf[n++] = *b++;
    lbuf[n] = 0;
    return lbuf;
}

/* a window in the games' style: white, rounded, a coloured rim */
static void window(int x, int y, int w, int h) {
    rect(x + 2, y, w - 4, h, C_TEXT);
    rect(x, y + 2, w, h - 4, C_TEXT);
    rect(x + 1, y + 1, w - 2, h - 2, C_TEXT);
    rect(x + 2, y + 1, w - 4, h - 2, c_theme_light);
    rect(x + 1, y + 2, w - 2, h - 4, c_theme_light);
    rect(x + 3, y + 3, w - 6, h - 6, C_WHITE);
}
static void background(void) {
    for (int y = 0; y < 160; y++) {                           /* soft diagonal stripes, 8 px */
        volatile u16 *r = VRAM + y * 240;
        int phase = y & 15;
        for (int x0 = -16; x0 < 256; x0 += 16) {
            int a = x0 - phase;
            rect(a < 0 ? 0 : a, y, a < 0 ? 8 + a : 8, 1, RGB(0xF0, 0xF0, 0xE8));
            rect(a + 8 < 0 ? 0 : a + 8, y, a + 8 < 0 ? 16 + a : 8, 1, RGB(0xE4, 0xE4, 0xDC));
        }
        (void)r;
    }
}
static void titlebar(const char *title, int page, int pages) {
    rect(0, 0, 240, 18, c_theme);
    rect(0, 18, 240, 2, c_theme_dark);
    text(8, 1, title, C_WHITE);
    if (pages > 1) {
        for (int i = 0; i < pages; i++) rect(236 - (pages - i) * 8, 7, 5, 5, i == page ? C_WHITE : c_theme_dark);
    }
}
static void footer(const char *hint) {
    rect(0, 146, 240, 14, c_theme_dark);
    text(6, 145, hint, C_WHITE);
}

/* ------------------------------------------------------------------ keys and frames */
static void vsync(void) {
    while (VCOUNT >= 160) {}
    while (VCOUNT < 160) {}
}
static u16 keys_prev;
static u16 key_pressed(void) {
    u16 k = ~KEYINPUT & 0x3FF, n = k & ~keys_prev;
    keys_prev = k;
    return n;
}

/* ------------------------------------------------------------------ the cartridge's real-time clock */
/* Seiko S-3511A on the GPIO port (GBATEK "GBA Cart Real-Time Clock"): data 0x080000C4 (bit 0 SCK,
 * bit 1 SIO, bit 2 CS), direction 0x080000C6, read enable 0x080000C8. The command byte goes out most
 * significant bit first (0x65 = read date and time), data bytes least significant bit first. */
#define GPIO_DATA REG16(0x080000C4)
#define GPIO_DIR  REG16(0x080000C6)
#define GPIO_CTRL REG16(0x080000C8)
static void rtc_wait(void) { for (volatile int i = 0; i < 4; i++); }
static void rtc_begin(void) {
    GPIO_CTRL = 1;
    GPIO_DATA = 1; GPIO_DATA = 5;                /* SCK high, then CS high */
    GPIO_DIR = 7;
}
static void rtc_end(void) { GPIO_DATA = 1; GPIO_DATA = 1; }
static void rtc_cmd(u8 v) {
    for (int i = 0; i < 8; i++) {
        u16 b = (v >> (7 - i)) & 1;
        GPIO_DATA = (b << 1) | 4; GPIO_DATA = (b << 1) | 4; GPIO_DATA = (b << 1) | 4;
        GPIO_DATA = (b << 1) | 5;
    }
}
static void rtc_put(u8 v) {
    for (int i = 0; i < 8; i++) {
        u16 b = (v >> i) & 1;
        GPIO_DATA = (b << 1) | 4; GPIO_DATA = (b << 1) | 4; GPIO_DATA = (b << 1) | 4;
        GPIO_DATA = (b << 1) | 5;
    }
}
static u8 rtc_get(void) {
    u8 v = 0;
    for (int i = 0; i < 8; i++) {
        GPIO_DATA = 4; GPIO_DATA = 4; GPIO_DATA = 4; GPIO_DATA = 4; GPIO_DATA = 4;
        GPIO_DATA = 5;
        rtc_wait();
        v = (v >> 1) | (((GPIO_DATA >> 1) & 1) << 7);
    }
    return v;
}
static u8 rtc_status(void) {
    rtc_begin(); rtc_cmd(0x63); GPIO_DIR = 5;
    u8 s = rtc_get(); rtc_end();
    return s;
}
static void rtc_read(u8 dt[7]) {
    rtc_begin(); rtc_cmd(0x65); GPIO_DIR = 5;
    for (int i = 0; i < 7; i++) dt[i] = rtc_get();
    rtc_end();
}
static void rtc_write(const u8 dt[7]) {
    rtc_begin(); rtc_cmd(0x62); rtc_put(0x40); rtc_end();       /* status: 24-hour mode, flags cleared */
    rtc_begin(); rtc_cmd(0x64);
    for (int i = 0; i < 7; i++) rtc_put(dt[i]);
    rtc_end();
}
static int bcd(u8 v) { return (v >> 4) * 10 + (v & 15); }
/* The clock chip answering at all? With its battery flat the S-3511A on these cartridges doesn't run, and every
 * byte read back is the same (on hardware, 26 Nov: "2065-65-65 45:65:65", each byte 0x65 - the read command). */
static int rtc_dead(const u8 *dt) {
    for (int i = 1; i < 7; i++) if (dt[i] != dt[0]) return bcd(dt[1]) < 1 || bcd(dt[1]) > 12 || bcd(dt[2]) < 1 || bcd(dt[2]) > 31;
    return 1;
}


/* days since 1 January 2000 for a BCD date, as the games count (pokeruby RtcGetDayCount) */
static int day_count(int y, int m, int d) {
    static const u8 mdays[12] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
    int days = 0;
    for (int i = 0; i < y; i++) days += (i & 3) ? 365 : 366;
    for (int i = 0; i < m - 1 && i < 12; i++) days += mdays[i] + (i == 1 && !(y & 3));
    return days + d;
}

/* ------------------------------------------------------------------ string building */
static char sbuf[64]; static int sn;
static void s_reset(void) { sn = 0; sbuf[0] = 0; }
static void s_add(const char *s) { while (*s && sn < 63) sbuf[sn++] = *s++; sbuf[sn] = 0; }
static void s_ch(char c) { if (sn < 63) { sbuf[sn++] = c; sbuf[sn] = 0; } }
static void s_hex(u32 v, int digits) {
    for (int k = digits - 1; k >= 0; k--) { u32 h = (v >> (4 * k)) & 15; s_ch(h < 10 ? '0' + h : 'A' + h - 10); }
}

/* ------------------------------------------------------------------ the games' save layouts */
/* From pret's decompilations: pokeruby (R/S), pokeemerald (E), pokefirered (FR/LG) - include/global.h,
 * include/constants/flags.h and vars.h. Offsets are into SaveBlock1 unless they say SaveBlock2. */
enum { G_RS, G_E, G_FRLG };
struct Layout {
    u16 sb2size, sb1size;
    u16 party;                    /* party count; the 6 x 100-byte party follows 4 bytes on */
    u16 money, coins, pcitems;
    u16 pocket[5]; u8 npocket[5]; u8 npc;
    u16 flags, vars, stats;
    u16 key;                      /* SaveBlock2 offset of the encryption key (E, FR/LG), 0 = none */
    u16 sys;                      /* system flags base */
    u8 badge, dexget, champion, national, bdash;
    u16 berrytrees, daycare, roamer, feebas, outbreak, ext, daycare2;
    u8 dckind, rtc;
};
static const struct Layout layouts[3] = {
    /* Ruby / Sapphire */
    {0x890, 0x3AC0, 0x234, 0x490, 0x494, 0x498, {0x560, 0x5B0, 0x600, 0x640, 0x740}, {20, 20, 16, 64, 46}, 50,
     0x1220, 0x1340, 0x1540, 0, 0x800, 0x07, 0x01, 0x04, 0x36, 0x60,
     0x1608, 0x2F9C, 0x3144, 0x2DD6, 0x2AFC, 0x312F, 0, 0, 1},
    /* Emerald */
    {0xF2C, 0x3D88, 0x234, 0x490, 0x494, 0x498, {0x560, 0x5D8, 0x650, 0x690, 0x790}, {30, 30, 16, 64, 46}, 50,
     0x1270, 0x139C, 0x159C, 0xAC, 0x860, 0x07, 0x01, 0x04, 0x36, 0x60,
     0x169C, 0x3030, 0x31DC, 0x2E6A, 0x2B90, 0x31C7, 0, 1, 1},
    /* FireRed / LeafGreen */
    {0xF24, 0x3D68, 0x034, 0x290, 0x294, 0x298, {0x310, 0x3B8, 0x430, 0x464, 0x54C}, {42, 30, 13, 58, 43}, 30,
     0x0EE0, 0x1000, 0x1200, 0xF20, 0x800, 0x20, 0x29, 0x2C, 0x40, 0x2F,
     0, 0x2F80, 0x30D0, 0, 0, 0x30BB, 0x3C98, 1, 0},
};
static const struct Layout *L;
static int game;                   /* G_RS, G_E, G_FRLG */
static u8 gamecode[4], revision;
static const char *game_name;

/* ------------------------------------------------------------------ the save (read only) */
/* 128 KB flash, two copies of 14 sections of 4 KB (pokeemerald save.c); bank 1 holds sectors 16-31. Each
 * section: data, then at 0xFF4 its id (u16), checksum (u16), 0x08012025, save counter (u32). The checksum
 * covers the section's share of its block (SAVEBLOCK_CHUNK): 3968 bytes, less for each block's last. */
#define FLASH ((volatile u8 *)0x0E000000)
static void flash_bank(int b) {
    FLASH[0x5555] = 0xAA; FLASH[0x2AAA] = 0x55; FLASH[0x5555] = 0xB0; FLASH[0] = (u8)b;
}
#define SEC 0x1000
#define CHUNK 3968
/* Work RAM: 0x02000000 the Berry Fix loader (finished with), 0x02010000-0x0201FFFF this program and its
 * assets, then the save, block by block, and the bss at 0x02030000. */
static u32 save_counter, save_slot, sections_ok, save_found;
static const u8 *sb1, *sb2, *storage;
static u8 *const stbuf = (u8 *)0x02020000;        /* PokemonStorage: sections 5-13 back to back */
static u8 *const sb1buf = (u8 *)0x02029000;       /* SaveBlock1: sections 1-4 back to back */
static u8 *const sb2buf = (u8 *)0x0202D000;       /* SaveBlock2: section 0 */
static u8 *const tmpbuf = (u8 *)0x0202E000;       /* one sector */
static u32 key32;                                 /* 0 for R/S */

static void read_sector(int s, u8 *dst) {
    flash_bank(s >= 16);
    u32 base = (s & 15) * SEC;
    for (u32 i = 0; i < SEC; i++) dst[i] = FLASH[base + i];
}
static u32 section_size(int id) {
    if (id == 0) return L->sb2size;
    if (id == 4) return L->sb1size - 3 * CHUNK;
    if (id == 13) return 0x83D0 - 8 * CHUNK;
    return CHUNK;
}
static void save_load(void) {
    u32 best = 0; int best_slot = -1;
    for (int slot = 0; slot < 2; slot++) {          /* each copy's section 0 counter */
        for (int k = 0; k < 14; k++) {
            u8 tail[12];
            flash_bank(slot * 14 + k >= 16);
            u32 a = ((slot * 14 + k) & 15) * SEC + 0xFF4;
            for (int i = 0; i < 12; i++) tail[i] = FLASH[a + i];
            if (rd32(tail + 4) == 0x08012025 && rd16(tail) == 0) {
                u32 c = rd32(tail + 8);
                if (best_slot < 0 || c > best) { best = c; best_slot = slot; }
            }
        }
    }
    flash_bank(0);
    if (best_slot < 0) return;
    save_slot = best_slot; save_counter = best; save_found = 1;
    u8 *tmp = tmpbuf;
    mset(stbuf, 0, 9 * CHUNK); mset(sb1buf, 0, 4 * CHUNK); mset(sb2buf, 0, SEC);
    for (int k = 0; k < 14; k++) {
        read_sector(best_slot * 14 + k, tmp);
        u32 id = rd16(tmp + 0xFF4);
        if (id > 13 || rd32(tmp + 0xFF8) != 0x08012025) continue;
        u32 n = section_size(id), sum = 0;
        for (u32 i = 0; i < n; i += 4) sum += rd32(tmp + i);
        if ((((sum >> 16) + sum) & 0xFFFF) == rd16(tmp + 0xFF6)) sections_ok++;
        mcpy(id == 0 ? sb2buf : id <= 4 ? sb1buf + (id - 1) * CHUNK : stbuf + (id - 5) * CHUNK, tmp, CHUNK);
    }
    flash_bank(0);
    sb2 = sb2buf; sb1 = sb1buf; storage = stbuf;
    key32 = L->key ? rd32(sb2 + L->key) : 0;
}
static int flag(int id) { return (sb1[L->flags + (id >> 3)] >> (id & 7)) & 1; }
static int sysflag(int rel) { return flag(L->sys + rel); }
static u32 var(int id) { return rd16(sb1 + L->vars + 2 * (id - 0x4000)); }
static u32 stat(int n) { return rd32(sb1 + L->stats + 4 * n) ^ key32; }
static u32 party_count(void) { u32 n = sb1[L->party]; return n > 6 ? 6 : n; }
static const u8 *party_mon(int i) { return sb1 + L->party + 4 + 100 * i; }
static int national_dex(void) {
    return sysflag(L->national) || (game != G_FRLG && sb2[0x1A] == 0xDA);
}

/* ------------------------------------------------------------------ Pokemon */
struct Mon {
    u32 pid, otid, exp, ivs, ribbons;
    u16 species, item, moves[4], origins;
    u8 pp[4], evs[6], friendship, pokerus, met, egg, ability, valid;
    const u8 *nick, *ot;
    u8 level; u16 hp, maxhp, st[5];               /* party only */
};
static void decode(const u8 *p, struct Mon *m, int party) {
    static const char order[24][5] = {"GAEM", "GAME", "GEAM", "GEMA", "GMAE", "GMEA", "AGEM", "AGME",
        "AEGM", "AEMG", "AMGE", "AMEG", "EGAM", "EGMA", "EAGM", "EAMG", "EMGA", "EMAG", "MGAE", "MGEA",
        "MAGE", "MAEG", "MEGA", "MEAG"};
    u8 d[48];
    mset(m, 0, sizeof *m);
    m->pid = rd32(p); m->otid = rd32(p + 4);
    m->nick = p + 8; m->ot = p + 20;
    u32 key = m->pid ^ m->otid;
    for (int i = 0; i < 48; i += 4) {
        u32 w = rd32(p + 32 + i) ^ key;
        d[i] = w; d[i + 1] = w >> 8; d[i + 2] = w >> 16; d[i + 3] = w >> 24;
    }
    u16 sum = 0;
    for (int i = 0; i < 48; i += 2) sum += d[i] | d[i + 1] << 8;
    const char *o = order[umod(m->pid, 24)];
    const u8 *G = 0, *A = 0, *E = 0, *M = 0;
    for (int i = 0; i < 4; i++) {
        const u8 *b = d + 12 * i;
        if (o[i] == 'G') G = b; else if (o[i] == 'A') A = b; else if (o[i] == 'E') E = b; else M = b;
    }
    m->species = rd16(G); m->item = rd16(G + 2); m->exp = rd32(G + 4); m->friendship = G[9];
    for (int i = 0; i < 4; i++) { m->moves[i] = rd16(A + 2 * i); m->pp[i] = A[8 + i]; }
    for (int i = 0; i < 6; i++) m->evs[i] = E[i];
    m->pokerus = M[0]; m->met = M[1]; m->origins = rd16(M + 2); m->ivs = rd32(M + 4); m->ribbons = rd32(M + 8);
    m->egg = (m->ivs >> 30) & 1; m->ability = m->ivs >> 31;
    m->valid = m->species != 0 && sum == rd16(p + 28);
    if (party) {
        m->level = p[84]; m->hp = rd16(p + 86); m->maxhp = rd16(p + 88);
        for (int i = 0; i < 5; i++) m->st[i] = rd16(p + 90 + 2 * i);
    }
}
static int shiny_ids(u32 otid, u32 pid) {
    return ((otid & 0xFFFF) ^ (otid >> 16) ^ (pid & 0xFFFF) ^ (pid >> 16)) < 8;
}
static int shiny(const struct Mon *m) { return shiny_ids(m->otid, m->pid); }
static const char *const natures[25] = {"Hardy", "Lonely", "Brave", "Adamant", "Naughty", "Bold", "Docile",
    "Relaxed", "Impish", "Lax", "Timid", "Hasty", "Serious", "Jolly", "Naive", "Modest", "Mild", "Quiet",
    "Bashful", "Rash", "Calm", "Gentle", "Sassy", "Careful", "Quirky"};
static const char *const games[16] = {"?", "Sapphire", "Ruby", "Emerald", "FireRed", "LeafGreen", "?", "?",
    "?", "?", "?", "?", "?", "?", "?", "Colosseum/XD"};

static const u8 *species_name(u32 sp) {
    if (!params.species_ofs || sp >= params.nspecies) return 0;
    return (const u8 *)(0x02010000 + params.species_ofs + 11 * sp);
}
static const u8 *move_name(u32 mv) {
    if (!params.moves_ofs || mv >= params.nmoves) return 0;
    return (const u8 *)(0x02010000 + params.moves_ofs + 13 * mv);
}
static const u8 *item_name(u32 it) {
    if (!params.items_ofs || it >= params.nitems) return 0;
    return (const u8 *)(0x02010000 + params.items_ofs + params.items_stride * it);
}
static int name_or_num(int x, int y, const u8 *nm, int n, u32 v, const char *prefix, u16 fg) {
    if (nm) return text_g3(x, y, nm, n, fg, C_SHADOW);
    return text(x, y, cat(prefix, num(v)), fg);
}
static int g3_width(const u8 *s, int n) { int w = 0; for (int i = 0; i < n && s[i] != 0xFF; i++) w += widths[s[i]]; return w; }
static void name_or_num_r(int xr, int y, const u8 *nm, int n, u32 v, const char *prefix, u16 fg) {
    if (nm) text_g3(xr - g3_width(nm, n), y, nm, n, fg, C_SHADOW);
    else text_r(xr, y, cat(prefix, num(v)), fg);
}

/* growth rate and gender ratio, from the owner's ROM (base stats); experience curves as pokeemerald's
 * experience_tables.h computes them */
static int baseinfo(u32 sp, int k) {
    if (!params.baseinfo_ofs || sp >= params.nspecies) return -1;
    return ((const u8 *)(0x02010000 + params.baseinfo_ofs))[4 * sp + k];
}
static u32 natdex_of(u32 sp) {                       /* 0 = unknown */
    if (!params.baseinfo_ofs || sp >= params.nspecies) return 0;
    return rd16((const u8 *)(0x02010000 + params.baseinfo_ofs) + 4 * sp + 2);
}
static u32 species_of_natdex(u32 n) {
    for (u32 sp = 1; sp < params.nspecies; sp++) if (natdex_of(sp) == n) return sp;
    return 0;
}
static s32 exp_for(int g, s32 n) {
    s32 c = n * n * n;
    switch (g) {
    case 1: return n <= 50 ? (100 - n) * c / 50 : n <= 68 ? (150 - n) * c / 100 :
                   n <= 98 ? ((1911 - 10 * n) / 3) * c / 500 : (160 - n) * c / 100;
    case 2: return n <= 15 ? ((n + 1) / 3 + 24) * c / 50 : n <= 36 ? (n + 14) * c / 50 : ((n / 2) + 32) * c / 50;
    case 3: return 6 * c / 5 - 15 * n * n + 100 * n - 140;
    case 4: return 4 * c / 5;
    case 5: return 5 * c / 4;
    default: return c;
    }
}
static int level_of(const struct Mon *m) {         /* 0 = unknown (no base stats from a ROM) */
    int g = baseinfo(m->species, 0);
    if (g < 0 || g > 5) return 0;
    int lv = 1;
    for (int n = 2; n <= 100; n++) if ((s32)m->exp >= exp_for(g, n)) lv = n;
    return lv;
}
static int gender_of(const struct Mon *m) {        /* 0 male, 1 female, 2 none, -1 unknown */
    int r = baseinfo(m->species, 1);
    if (r < 0) return -1;
    if (r == 255) return 2;
    if (r == 254) return 1;
    if (r == 0) return 0;
    return (int)(m->pid & 0xFF) < r;
}
static int gender_mark(int x, int y, const struct Mon *m) {
    int g = m->egg ? 2 : gender_of(m);
    if (g == 0) return text(x, y, "@", C_BLUE);
    if (g == 1) return text(x, y, "^", C_RED);
    return x;
}

/* ------------------------------------------------------------------ pages */
enum { P_TRAINER, P_PARTY, P_POKEDEX, P_BAG, P_CLOCK, P_RECORDS, P_BOXES, P_DAYCARE, P_FEEBAS, P_BERRIES, P_BLOCKS, P_BASES, P_HOF, P_FRONTIER, P_EVENTS };
static u8 pages[15]; static int npages, cur;     /* the pages this game has, and which is showing */
static int rev_needs_fix(void);

static void row(int y, const char *label, const char *value, u16 c) {
    text(14, y, label, C_TEXT);
    text_r(226, y, value, c);
}
static void head(const char *title) { background(); titlebar(title, cur, npages); }
static void hint(const char *h) { footer(h); }

static void page_trainer(void) {
    head("TRAINER");
    window(4, 22, 232, 122);
    int y = 26;
    int x = text(14, y, "Name ", C_TEXT);
    x = text_g3(x + 2, y, sb2, 7, sb2[8] ? C_RED : C_BLUE, C_SHADOW);
    text(x + 2, y, sb2[8] ? "^" : "@", sb2[8] ? C_RED : C_BLUE);
    u32 tid = rd16(sb2 + 10), sid = rd16(sb2 + 12);
    text_r(226, y, cat("ID No. ", num0(tid, 5)), C_TEXT);
    y += 15;
    s_reset(); s_add(game_name); s_add("   Secret ID "); s_add(num0(sid, 5));
    row(y, "Game", sbuf, C_GREY); y += 15;
    s_reset(); s_add(num(rd16(sb2 + 14))); s_ch(':'); s_add(num0(sb2[16], 2)); s_ch(':'); s_add(num0(sb2[17], 2));
    row(y, "Play time", sbuf, C_TEXT); y += 15;
    s_reset(); s_add(cat("$", num(rd32(sb1 + L->money) ^ key32)));
    s_add("   Coins "); s_add(num((rd16(sb1 + L->coins) ^ key32) & 0xFFFF));
    row(y, "Money", sbuf, C_TEXT); y += 15;
    int owned = 0, seen = 0;
    for (int i = 0; i < 49; i++) { owned += popcount8(sb2[0x28 + i]); seen += popcount8(sb2[0x5C + i]); }
    s_reset(); s_add(num(seen)); s_add(" seen, "); s_add(num(owned)); s_add(" owned");
    row(y, national_dex() ? "National Pokedex" : "Pokedex", sysflag(L->dexget) ? sbuf : "not yet", C_TEXT);
    y += 15;
    text(14, y, "Badges", C_TEXT);
    for (int b = 0; b < 8; b++) {
        int bx = 226 - (8 - b) * 14, have = sysflag(L->badge + b);
        rect(bx + 2, y + 3, 9, 9, have ? C_GOLD : C_SHADOW);
        rect(bx + 3, y + 4, 7, 7, have ? RGB(0xF8, 0xD8, 0x50) : RGB(0xE8, 0xE8, 0xE0));
    }
    y += 15;
    row(y, "Hall of Fame", sysflag(L->champion) ? "Champion" : "not yet", sysflag(L->champion) ? C_GOLD : C_GREY);
    if (sections_ok < 14) { s_reset(); s_add("save damaged: "); s_add(num(sections_ok)); s_add("/14 sections ok"); hint(sbuf); return; }
    hint("L/R page   (reads only)");
}

static void page_party(int sel) {
    head("PARTY");
    u32 n = party_count();
    for (u32 i = 0; i < 6; i++) {
        int y = 22 + i * 20;
        window(4, y, 232, 19);
        if (i >= n) { text(14, y + 1, "-", C_GREY); continue; }
        struct Mon m; decode(party_mon(i), &m, 1);
        if ((int)i == sel) rect(7, y + 3, 3, 13, c_theme);
        int x = 14;
        if (!m.valid) { text(x, y + 1, "BAD EGG", C_RED); text_r(228, y + 1, "(data damaged)", C_GREY); continue; }
        if (m.egg) x = text(x, y + 1, "EGG", C_TEXT);
        else x = gender_mark(text_g3(x, y + 1, m.nick, 10, C_TEXT, C_SHADOW) + 1, y + 1, &m);
        if (shiny(&m)) text(x + 3, y + 1, "*", C_GOLD);
        if (!m.egg) {
            name_or_num(96, y + 1, species_name(m.species), 10, m.species, "No.", C_GREY);
            text(166, y + 1, cat("~", num(m.level)), C_TEXT);
            text_r(228, y + 1, cat(num(m.hp), "HP"), m.hp ? C_GREEN : C_RED);
        }
    }
    hint("L/R page   up/down + A details");
}

static void page_mon(const u8 *p, int party) {
    struct Mon m; decode(p, &m, party);
    head("POKEMON");
    window(4, 22, 232, 122);
    int y = 25;
    int x = text_g3(14, y, m.nick, 10, C_TEXT, C_SHADOW);
    x = gender_mark(x + 2, y, &m);
    if (!m.valid) text(x + 4, y, "BAD EGG (damaged)", C_RED);
    else if (shiny(&m)) text(x + 4, y, "* shiny", C_GOLD);
    name_or_num(140, y, species_name(m.species), 10, m.species, "No.", C_GREY);
    y += 14;
    if (!party) m.level = level_of(&m);
    if (m.level) text(14, y, cat("~", num(m.level)), C_TEXT);
    else text(14, y, "Box", C_GREY);
    text(50, y, natures[umod(m.pid, 25)], C_TEXT);
    text(120, y, cat("Ability ", m.ability ? "2" : "1"), C_TEXT);
    if (party) { s_reset(); s_add(num(m.hp)); s_ch('/'); s_add(num(m.maxhp)); s_add("HP"); }
    else { s_reset(); s_add(num(m.exp)); s_add(" exp"); }
    text_r(228, y, sbuf, C_TEXT);
    y += 14;
    for (int k = 0; k < 4; k++) {
        int mx = 14 + (k & 1) * 110, my = y + (k >> 1) * 13;
        if (!m.moves[k]) { text(mx, my, "-", C_GREY); continue; }
        int ex = name_or_num(mx, my, move_name(m.moves[k]), 12, m.moves[k], "move ", C_TEXT);
        text(ex + 3, my, num(m.pp[k]), C_GREY);
    }
    y += 28;
    static const char *const st[6] = {"HP", "Atk", "Def", "Spe", "SpA", "SpD"};
    text(14, y + 12, "IV", C_GREY); text(14, y + 24, "EV", C_GREY);
    for (int k = 0; k < 6; k++) {
        int sx = 40 + k * 31;
        text(sx, y, st[k], C_GREY);
        u32 iv = (m.ivs >> (5 * k)) & 31;
        text(sx, y + 12, num(iv), iv == 31 ? C_GREEN : C_TEXT);
        text(sx, y + 24, num(m.evs[k]), C_TEXT);
    }
    y += 40;
    x = text(14, y, "OT ", C_GREY);
    x = text_g3(x, y, m.ot, 7, (m.origins >> 15) ? C_RED : C_BLUE, C_SHADOW);
    text(x + 4, y, num0(m.otid & 0xFFFF, 5), C_TEXT);
    u32 g = (m.origins >> 7) & 15, lvl = m.origins & 127;
    s_reset(); s_add(games[g]);
    if (lvl) { s_add(" met Lv"); s_add(num(lvl)); } else s_add(" (hatched/gift)");
    text_r(228, y, sbuf, C_TEXT);
    hint(party ? "A more   up/down next   B party" : "A more   B back to the box");
}

static void page_mon2(const u8 *p, int party) {
    struct Mon m; decode(p, &m, party);
    static const char *const balls[13] = {"?", "Master Ball", "Ultra Ball", "Great Ball", "Poke Ball", "Safari Ball",
        "Net Ball", "Dive Ball", "Nest Ball", "Repeat Ball", "Timer Ball", "Luxury Ball", "Premier Ball"};
    static const char *const langs[8] = {"?", "Japanese", "English", "French", "Italian", "German", "?", "Spanish"};
    head("POKEMON");
    window(4, 22, 232, 122);
    int y = 25;
    text_g3(14, y, m.nick, 10, C_TEXT, C_SHADOW);
    s_reset(); s_add("PID "); s_hex(m.pid, 8);
    text_r(226, y, sbuf, C_GREY);
    y += 14;
    text(14, y, "Held item", C_TEXT);
    if (m.item) name_or_num_r(226, y, item_name(m.item), 14, m.item, "item ", C_TEXT);
    else text_r(226, y, "none", C_GREY);
    y += 14;
    row(y, "Friendship", num(m.friendship), m.friendship == 255 ? C_GREEN : C_TEXT); y += 14;
    row(y, "Experience", num(m.exp), C_TEXT); y += 14;
    u32 ball = (m.origins >> 11) & 15;
    row(y, "Caught in", ball < 13 ? balls[ball] : "?", C_TEXT); y += 14;
    int rib = 0; for (int k = 0; k < 27; k++) rib += (m.ribbons >> k) & 1;
    row(y, "Ribbons", num(rib), C_TEXT); y += 14;
    row(y, "Language", langs[rd16(p + 18) & 7], C_TEXT); y += 14;
    row(y, "Pokerus", m.pokerus ? ((m.pokerus & 15) ? "infected" : "cured (immune)") : "never", m.pokerus ? C_GREEN : C_GREY);
    hint(party ? "A back to the summary   B party" : "A back to the summary   B box");
}

/* the Pokedex, by National number: owned and seen bits in SaveBlock2 (pokedex.owned at 0x28, seen at 0x5C,
 * bit n-1 for number n) */
static int dex_top;
static void ball(int x, int y, int owned, int seen) {
    if (owned) {
        rect(x + 1, y, 6, 8, C_TEXT); rect(x, y + 1, 8, 6, C_TEXT);
        rect(x + 1, y + 1, 6, 3, C_RED); rect(x + 1, y + 4, 6, 3, C_WHITE); rect(x + 1, y + 4, 6, 1, C_TEXT);
        rect(x + 3, y + 3, 2, 2, C_WHITE);
    } else if (seen) {
        rect(x + 1, y, 6, 8, C_GREY); rect(x, y + 1, 8, 6, C_GREY); rect(x + 1, y + 1, 6, 6, C_WHITE);
    }
}
static void page_pokedex(void) {
    int max = national_dex() ? 386 : 386;
    int owned = 0, seen = 0;
    for (int n = 1; n <= max; n++) { owned += (sb2[0x28 + ((n - 1) >> 3)] >> ((n - 1) & 7)) & 1;
                                     seen += (sb2[0x5C + ((n - 1) >> 3)] >> ((n - 1) & 7)) & 1; }
    head(national_dex() ? "NATIONAL POKEDEX" : "POKEDEX");
    window(4, 22, 232, 122);
    s_reset(); s_add(num(seen)); s_add(" seen, "); s_add(num(owned)); s_add(" owned");
    text(14, 23, sbuf, C_TEXT);
    s_reset(); s_add("No."); s_add(num0(dex_top + 1, 3)); s_ch('-'); s_add(num0(dex_top + 18 > max ? max : dex_top + 18, 3));
    text_r(226, 23, sbuf, C_GREY);
    for (int i = 0; i < 18; i++) {
        int n = dex_top + 1 + i;
        if (n > max) break;
        int cx = 10 + (i / 9) * 112, cy = 37 + (i % 9) * 11;
        int o = (sb2[0x28 + ((n - 1) >> 3)] >> ((n - 1) & 7)) & 1, s = (sb2[0x5C + ((n - 1) >> 3)] >> ((n - 1) & 7)) & 1;
        ball(cx, cy + 5, o, s);
        text(cx + 10, cy, num0(n, 3), C_GREY);
        u32 sp = params.baseinfo_ofs ? species_of_natdex(n) : (n <= 251 ? (u32)n : 0);
        if (s || o) name_or_num(cx + 32, cy, species_name(sp), 10, n, "No.", C_TEXT);
        else text(cx + 32, cy, "-----", C_SHADOW);
    }
    hint("up/down scroll   A jump 90   L/R page");
}

/* the bag: one pocket at a time (up/down), A for the next screenful */
static int bag_pocket, bag_scroll;
static void page_bag(void) {
    static const char *const pn[6] = {"ITEMS", "KEY ITEMS", "POKE BALLS", "TMs & HMs", "BERRIES", "PC ITEMS"};
    head(cat("BAG - ", pn[bag_pocket]));
    window(4, 22, 232, 122);
    u16 ofs = bag_pocket < 5 ? L->pocket[bag_pocket] : L->pcitems;
    int n = bag_pocket < 5 ? L->npocket[bag_pocket] : L->npc;
    u32 qkey = bag_pocket < 5 ? (key32 & 0xFFFF) : 0;   /* (the PC's quantities are not encrypted) */
    int used = 0;
    for (int i = 0; i < n; i++) if (rd16(sb1 + ofs + 4 * i)) used++;
    if (bag_scroll * 16 >= used) bag_scroll = 0;
    int shown = 0, idx = 0;
    for (int i = 0; i < n && shown < 16; i++) {
        u32 it = rd16(sb1 + ofs + 4 * i);
        if (!it) continue;
        if (idx++ < bag_scroll * 16) continue;
        u32 q = (rd16(sb1 + ofs + 4 * i + 2) ^ qkey) & 0xFFFF;
        int cx = 12 + (shown & 1) * 112, cy = 25 + (shown >> 1) * 15;
        name_or_num(cx, cy, item_name(it), 14, it, "item ", C_TEXT);
        if (bag_pocket != 1) text_r(cx + 106, cy, cat("*", num(q)), C_GREY);
        shown++;
    }
    if (!used) text(14, 26, "(empty)", C_GREY);
    s_reset(); s_add("up/down pocket   ");
    s_add(num(used)); s_add(used == 1 ? " item" : " items");
    if (used > 16) { s_add("   A more ("); s_add(num(bag_scroll + 1)); s_ch('/'); s_add(num(__aeabi_uidiv(used + 15, 16))); s_ch(')'); }
    hint(sbuf);
}

static void page_clock(void) {
    head("CLOCK");
    window(4, 22, 232, 122);
    u8 st = rtc_status(), dt[7]; rtc_read(dt);
    int y = 26;
    int ok = !(st & 0x80) && bcd(dt[1]) >= 1 && bcd(dt[1]) <= 12;
    s_reset(); s_add("20"); s_add(num0(bcd(dt[0]), 2)); s_ch('-'); s_add(num0(bcd(dt[1]), 2)); s_ch('-');
    s_add(num0(bcd(dt[2]), 2)); s_ch(' '); s_add(num0(bcd(dt[4] & 0x3F), 2)); s_ch(':'); s_add(num0(bcd(dt[5]), 2));
    s_ch(':'); s_add(num0(bcd(dt[6]), 2));
    row(y, "Cartridge clock", sbuf, ok ? C_TEXT : C_RED); y += 15;
    row(y, "Clock chip", rtc_dead(dt) ? "not answering (battery flat?)" : (st & 0x80) ? "power was lost"
        : (st & 0x40) ? "running, 24-hour" : "running, 12-hour", (rtc_dead(dt) || (st & 0x80)) ? C_RED : C_GREEN); y += 15;
    int rtcdays = day_count(bcd(dt[0]), bcd(dt[1]), bcd(dt[2]));
    s16 offd = (s16)rd16(sb2 + 0x98); s8 offh = sb2[0x9A], offm = sb2[0x9B];
    int gd = rtcdays - offd, gh = bcd(dt[4] & 0x3F) - offh, gm = bcd(dt[5]) - offm;
    if (gm < 0) { gm += 60; gh--; }
    if (gh < 0) { gh += 24; gd--; }
    s_reset(); s_add("day "); s_add(num(gd < 0 ? 0 : gd)); s_add(", "); s_add(num0(gh, 2)); s_ch(':'); s_add(num0(gm, 2));
    row(y, "Game time", sbuf, C_TEXT); y += 15;
    s16 bd = (s16)rd16(sb2 + 0xA0);
    row(y, "Berries last grew", cat("game day ", num(bd < 0 ? 0 : bd)), C_TEXT); y += 15;
    if (game == G_RS) {
        int year = bcd(dt[0]);
        const char *berry = rev_needs_fix() ? (year == 0 ? "will strike in 2001" : year == 1 ? "active now (2001)" :
                             "passed") : "fixed in this version";
        row(y, "Berry glitch", berry, year == 1 && rev_needs_fix() ? C_RED : C_TEXT); y += 15;
    }
    /* Shoal Cave's tide follows the game's hour (pokeemerald time_events.c UpdateShoalTideFlag) */
    {
        static const u8 tide[24] = {1, 1, 1, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 1, 1, 1};
        row(y, "Shoal Cave tide", gh >= 0 && gh < 24 && tide[gh] ? "low (inner cave open)" : "high", C_TEXT); y += 15;
    }
    row(y, "Days counted (lottery etc.)", num(var(0x4040)), C_TEXT);
    hint("L/R page   A refresh");
}

static void page_records(void) {
    head("RECORDS");
    window(4, 22, 232, 122);
    static const struct { u8 n; const char *label; } s[] = {
        {5, "Steps taken"}, {7, "Battles (wild/trainer)"}, {11, "Pokemon caught"}, {13, "Eggs hatched"},
        {14, "Pokemon evolved"}, {21, "Trades"}, {10, "Hall of Fame entries"}, {38, "Shopping trips"},
    };
    int y = 25;
    for (unsigned i = 0; i < sizeof s / sizeof s[0]; i++) {
        s_reset(); s_add(num(stat(s[i].n)));
        if (s[i].n == 7) { s_add(" ("); s_add(num(stat(8))); s_ch('/'); s_add(num(stat(9))); s_ch(')'); }
        row(y, s[i].label, sbuf, C_TEXT); y += 13;
    }
    s_reset(); s_add(num(stat(23))); s_ch('/'); s_add(num(stat(24))); s_ch('/'); s_add(num(stat(25)));
    row(y, "Link battles W/L/D", sbuf, C_TEXT);
    hint("L/R page   (reads only)");
}

static int box_sel = -1;
static void page_boxes(void) {
    if (box_sel < 0) box_sel = storage[0] < 14 ? storage[0] : 0;
    head("PC BOXES");
    window(4, 22, 232, 122);
    int total = 0, shinies = 0, eggs = 0, per[14];
    for (int b = 0; b < 14; b++) {
        per[b] = 0;
        for (int s = 0; s < 30; s++) {
            const u8 *p = storage + 4 + (b * 30 + s) * 80;
            if (!rd32(p) && !rd32(p + 4)) continue;
            struct Mon m; decode(p, &m, 0);
            if (!m.species) continue;
            per[b]++; total++;
            if (m.egg) eggs++;
            else if (shiny(&m)) shinies++;
        }
    }
    int y = 25;
    s_reset(); s_add(num(total)); s_add(" stored, "); s_add(num(shinies)); s_add(" shiny");
    text(14, y, sbuf, C_TEXT);
    if (eggs) text_r(226, y, cat(num(eggs), " eggs"), C_TEXT);
    y += 16;
    const u8 *names = storage + 4 + 14 * 30 * 80;
    for (int b = 0; b < 14; b++) {
        int bx = 14 + (b & 1) * 114, by = y + (b >> 1) * 14;
        u16 c = b == storage[0] ? c_theme : C_TEXT;
        if (b == box_sel) rect(bx - 6, by + 3, 3, 11, c_theme);
        text_g3(bx, by, names + 9 * b, 8, c, C_SHADOW);
        text_r(bx + 98, by, num(per[b]), per[b] == 30 ? C_GREEN : C_GREY);
    }
    hint("up/down box   A open   (current in colour)");
}

/* the Day Care, the roaming legend, the mass outbreak and Mirage Island */
static int mon_line(int y, const u8 *box, u32 steps, int has_steps) {
    struct Mon m; decode(box, &m, 0);
    if (!m.species) { text(14, y, "(empty)", C_GREY); return 0; }
    int x = text_g3(14, y, m.nick, 10, C_TEXT, C_SHADOW);
    if (shiny(&m)) text(x + 3, y, "*", C_GOLD);
    name_or_num(90, y, species_name(m.species), 10, m.species, "No.", C_GREY);
    if (has_steps) { s_reset(); s_ch('+'); s_add(num(steps)); s_add(" steps"); text_r(226, y, sbuf, C_TEXT); }
    return 1;
}
static void page_daycare(void) {
    head("DAY CARE & WORLD");
    window(4, 22, 232, 122);
    int y = 24;
    text(14, y, game == G_FRLG ? "Four Island Day Care" : "Route 117 Day Care", C_GREY); y += 13;
    const u8 *dc = sb1 + L->daycare;
    u32 egg;
    for (int i = 0; i < 2; i++) {
        if (L->dckind == 0) mon_line(y, dc + 80 * i, rd32(dc + 272 + 4 * i), 1);
        else mon_line(y, dc + 140 * i, rd32(dc + 140 * i + 136), 1);
        y += 13;
    }
    /* the egg's personality: u16 in R/S (after the mail and steps) and FR/LG, u32 in Emerald */
    egg = L->dckind == 0 ? rd16(dc + 280) : game == G_FRLG ? rd16(dc + 280) : rd32(dc + 280);
    row(y, "Egg waiting", egg ? "yes - collect it" : "no", egg ? C_GREEN : C_GREY); y += 14;
    if (L->daycare2) {
        text(14, y, "Route 5:", C_GREY);
        const u8 *r5 = sb1 + L->daycare2;
        struct Mon m; decode(r5, &m, 0);
        if (m.species) { name_or_num(70, y, species_name(m.species), 10, m.species, "No.", C_TEXT);
                         s_reset(); s_ch('+'); s_add(num(rd32(r5 + 136))); s_add(" steps"); text_r(226, y, sbuf, C_TEXT); }
        else text(70, y, "(empty)", C_GREY);
        y += 14;
    }
    const u8 *ro = sb1 + L->roamer;
    if (ro[0x13]) {
        int x = text(14, y, "Roaming: ", C_TEXT);
        x = name_or_num(x, y, species_name(rd16(ro + 8)), 10, rd16(ro + 8), "No.", C_TEXT);
        if (shiny_ids(rd16(sb2 + 10) | rd16(sb2 + 12) << 16, rd32(ro + 4))) text(x + 3, y, "*", C_GOLD);
        s_reset(); s_add("Lv"); s_add(num(ro[0xC])); s_add("  "); s_add(num(rd16(ro + 0xA))); s_add("HP");
        text_r(226, y, sbuf, C_TEXT);
        y += 13;
        u32 iv = rd32(ro);
        s_reset(); s_add("IVs ");
        for (int k = 0; k < 6; k++) { s_add(num((iv >> (5 * k)) & 31)); if (k < 5) s_ch('/'); }
        s_add("   "); s_add(natures[umod(rd32(ro + 4), 25)]);
        text(28, y, sbuf, C_GREY); y += 14;
    } else { row(y, "Roaming legend", "none at large", C_GREY); y += 14; }
    if (L->outbreak) {
        u32 sp = rd16(sb1 + L->outbreak), days = rd16(sb1 + L->outbreak + 0x12);
        if (sp) {
            int x = text(14, y, "Outbreak: ", C_TEXT);
            name_or_num(x, y, species_name(sp), 10, sp, "No.", C_TEXT);
            s_reset(); s_add("Lv"); s_add(num(sb1[L->outbreak + 4])); s_add(", "); s_add(num(days)); s_add(" days left");
            text_r(226, y, sbuf, C_TEXT);
        } else row(y, "Mass outbreak", "none", C_GREY);
        y += 14;
    }
    if (game != G_FRLG && y < 132) {
        /* Mirage Island shows when a party Pokemon's personality (low half) matches VAR_MIRAGE_RND_H,
         * which changes every day (pokeemerald time_events.c) */
        u32 r = var(0x4024); int hit = 0;
        for (u32 i = 0; i < party_count(); i++) { struct Mon m; decode(party_mon(i), &m, 1); if (m.species && (m.pid & 0xFFFF) == r) hit = 1; }
        s_reset(); s_add(hit ? "visible today" : "not today"); s_add(" (key "); s_hex(r, 4); s_ch(')');
        row(y, "Mirage Island", sbuf, hit ? C_GREEN : C_GREY);
    }
    hint("L/R page   (reads only)");
}

/* Feebas: 6 of Route 119's 447 fishing spots, from the Dewford trend's random seed
 * (pokeemerald wild_encounter.c CheckFeebas / FeebasRandom; pokeruby the same). */
static void page_feebas(void) {
    head("FEEBAS (ROUTE 119)");
    window(4, 22, 232, 122);
    u32 seed = rd16(sb1 + L->feebas), rng = seed;
    u16 spot[6];
    for (int i = 0; i < 6;) {
        rng = 12345 + 0x41C64E6D * rng;
        u32 s = umod(rng >> 16, 447);
        if (s == 0) s = 447;
        if (s >= 4) spot[i++] = s;
    }
    for (int i = 0; i < 6; i++) for (int j = i + 1; j < 6; j++) if (spot[j] < spot[i]) { u16 t = spot[i]; spot[i] = spot[j]; spot[j] = t; }
    int y = 25;
    s_reset(); s_add("seed "); s_hex(seed, 4);
    row(y, "Feebas tiles this trend", sbuf, C_GREY); y += 16;
    for (int i = 0; i < 6; i++) {
        int cx = 14 + (i % 3) * 72, cy = y + (i / 3) * 16;
        rect(cx, cy + 2, 64, 13, c_theme_light); rect(cx + 1, cy + 3, 62, 11, C_WHITE);
        s_reset(); s_add("spot "); s_add(num(spot[i]));
        text(cx + 6, cy, sbuf, c_theme);
    }
    y += 36;
    if (params.route119_ofs) {
        /* the route drawn on its side, north to the left, each tile 1.5 px: spots numbered as the game
         * does, left to right and top to bottom within each of its three sections */
        const u8 *r = (const u8 *)(0x02010000 + params.route119_ofs);
        int w = r[0], h = r[1], bpr = (w + 3) >> 2, id = 0;
        static const u8 sec[3][2] = {{0, 45}, {46, 91}, {92, 139}};
        int fx[6], fy[6], nf = 0;
        for (int sct = 0; sct < 3; sct++)
            for (int my = sec[sct][0]; my <= sec[sct][1] && my < h; my++)
                for (int mx = 0; mx < w; mx++) {
                    int k = (r[2 + my * bpr + (mx >> 2)] >> (2 * (mx & 3))) & 3;
                    int sx = 15 + (my * 3 >> 1), sw = ((my + 1) * 3 >> 1) - (my * 3 >> 1);
                    int ry = w - 1 - mx, sy = 78 + (ry * 3 >> 1), shh = ((ry + 1) * 3 >> 1) - (ry * 3 >> 1);
                    rect(sx, sy, sw, shh, k == 1 ? RGB(0x58, 0x90, 0xE0) : k == 2 ? RGB(0xA8, 0xC8, 0xF8) : RGB(0xB0, 0xD8, 0x88));
                    if (k == 1) {
                        id++;
                        for (int i = 0; i < 6; i++) if (spot[i] == id && nf < 6) { fx[nf] = sx; fy[nf] = sy; nf++; }
                    }
                }
        for (int i = 0; i < nf; i++) { rect(fx[i] - 2, fy[i] - 2, 5, 5, C_TEXT); rect(fx[i] - 1, fy[i] - 1, 3, 3, C_GOLD); }
        hint("left: Fortree (north)   gold: Feebas");
        return;
    }
    text(14, y, "Spots number the fishable water", C_GREY); y += 12;
    text(14, y, "tiles row by row from the north:", C_GREY); y += 12;
    text(14, y, "1-131 top, 132-298 middle, 299-447", C_GREY); y += 12;
    text(14, y, "bottom. New trend, new tiles.", C_GREY);
    hint("L/R page   (reads only)");
}

/* berry trees: 8 bytes each (berry, stage, minutes to the next stage, yield, watering) */
static int berry_scroll;
static void page_berries(void) {
    static const char *const stages[7] = {"", "planted", "sprouted", "taller", "flowering", "berries!", "sparkling"};
    head("BERRY TREES");
    window(4, 22, 232, 122);
    const u8 *t = sb1 + L->berrytrees;
    int planted = 0, ripe = 0;
    for (int i = 0; i < 128; i++) if (t[8 * i] && (t[8 * i + 1] & 0x7F)) { planted++; if ((t[8 * i + 1] & 0x7F) == 5) ripe++; }
    s_reset(); s_add(num(planted)); s_add(" planted, "); s_add(num(ripe)); s_add(" ready to pick");
    text(14, 24, sbuf, C_TEXT);
    if (berry_scroll * 8 >= planted) berry_scroll = 0;
    int shown = 0, idx = 0, y = 38;
    for (int i = 0; i < 128 && shown < 8; i++) {
        const u8 *b = t + 8 * i;
        u32 stage = b[1] & 0x7F;
        if (!b[0] || !stage) continue;
        if (idx++ < berry_scroll * 8) continue;
        text(14, y, num(i), C_GREY);
        name_or_num(36, y, item_name(132 + b[0]), 14, b[0], "berry ", C_TEXT);
        s_reset(); s_add(stage < 7 ? stages[stage] : "?");
        if (stage == 5) { s_add(" *"); s_add(num(b[4])); }
        else { s_add(", "); s_add(num(__aeabi_uidiv(rd16(b + 2) + 59, 60))); s_add("h"); }
        text_r(226, y, sbuf, stage == 5 ? C_GREEN : C_TEXT);
        y += 13; shown++;
    }
    hint(planted > 8 ? "L/R page   A more trees" : "L/R page   (reads only)");
}

/* one box: its 30 places, three columns of ten */
static int box_cur;
static const u8 *box_slot(int b, int s) { return storage + 4 + (b * 30 + s) * 80; }
static void page_box(int b) {
    const u8 *names = storage + 4 + 14 * 30 * 80;
    background(); titlebar("", cur, npages);
    text_g3(8, 1, names + 9 * b, 8, C_WHITE, c_theme_dark);
    window(4, 22, 232, 122);
    for (int s = 0; s < 30; s++) {
        int cx = 12 + (s % 3) * 75, cy = 23 + (s / 3) * 12;
        const u8 *p = box_slot(b, s);
        if (s == box_cur) rect(cx - 5, cy + 3, 3, 10, c_theme);
        struct Mon m;
        if (!rd32(p) && !rd32(p + 4)) { text(cx, cy, "-", C_SHADOW); continue; }
        decode(p, &m, 0);
        if (!m.species) { text(cx, cy, "-", C_SHADOW); continue; }
        int x;
        if (!m.valid) x = text(cx, cy, "BAD EGG", C_RED);
        else if (m.egg) x = text(cx, cy, "EGG", C_GREY);
        else x = name_or_num(cx, cy, species_name(m.species), 10, m.species, "No.", m.valid ? C_TEXT : C_RED);
        if (!m.egg && shiny(&m)) text(x + 1, cy, "*", C_GOLD);
    }
    hint("L/R box   A details   B back");
}

/* Pokeblocks (R/S/E): 40 cases of 8 bytes (colour, spicy, dry, sweet, bitter, sour, feel), and the Berry
 * Blender's best speeds for 2, 3 and 4 players in hundredths of an RPM (pokeemerald pokeblock.h,
 * berry_blender.c). */
static void page_blocks(void) {
    static const char *const colours[15] = {"?", "Red", "Blue", "Pink", "Green", "Yellow", "Purple", "Indigo",
        "Brown", "LiteBlue", "Olive", "Gray", "Black", "White", "Gold"};
    const u8 *pb = sb1 + (game == G_RS ? 0x7F8 : 0x848);
    const u8 *rec = sb1 + (game == G_RS ? 0x96C : 0x9BC);
    head("POKEBLOCKS");
    window(4, 22, 232, 122);
    int n = 0;
    for (int i = 0; i < 40; i++) if (pb[8 * i]) n++;
    s_reset(); s_add(num(n)); s_add(" in the case (of 40)");
    text(14, 24, sbuf, C_TEXT);
    int shown = 0;
    for (int i = 0; i < 40 && shown < 14; i++) {
        const u8 *b = pb + 8 * i;
        if (!b[0]) continue;
        int lv = 0; for (int k = 1; k <= 5; k++) if (b[k] > lv) lv = b[k];
        int cx = 14 + (shown & 1) * 112, cy = 38 + (shown >> 1) * 13;
        text(cx, cy, b[0] < 15 ? colours[b[0]] : "?", b[0] == 14 ? C_GOLD : C_TEXT);
        s_reset(); s_add("Lv"); s_add(num(lv)); s_add(" F"); s_add(num(b[6]));
        text_r(cx + 104, cy, sbuf, C_GREY);
        shown++;
    }
    s_reset(); s_add("Blender records ");
    for (int k = 0; k < 3; k++) {
        u32 r = rd16(rec + 2 * k);
        s_add(num(__aeabi_uidiv(r, 100))); s_ch('.'); s_add(num0(umod(r, 100), 2)); if (k < 2) s_add("  ");
    }
    text(14, 125, sbuf, C_GREY);
    hint("Lv: strongest flavour  F: feel  RPM: 2/3/4p");
}

/* Secret Bases (R/S/E): 20 records of 0xA0 bytes, the player's own first, then those met by mixing
 * records (pokeemerald global.h struct SecretBase; constants/secret_bases.h: ids in tens per spot, four
 * spots per kind). */
static void page_bases(void) {
    static const char *const kinds[6] = {"Red cave", "Brown cave", "Blue cave", "Yellow cave", "Tree", "Shrub"};
    const u8 *b = sb1 + (game == G_RS ? 0x1A08 : 0x1A9C);
    head("SECRET BASES");
    window(4, 22, 232, 122);
    int y = 24;
    if (b[0]) {
        u32 kind = __aeabi_uidiv(b[0], 40);
        int dec = 0; for (int i = 0; i < 16; i++) if (b[0x12 + i]) dec++;
        s_reset(); s_add(kind < 6 ? kinds[kind] : "?"); s_add(" no. "); s_add(num(b[0]));
        s_add(", "); s_add(num(dec)); s_add(" decorations");
        row(y, "Yours", sbuf, C_TEXT);
    } else row(y, "Yours", "none made yet", C_GREY);
    y += 14;
    int others = 0;
    for (int i = 1; i < 20; i++) if (b[0xA0 * i]) others++;
    row(y, "Friends' bases (from mixing)", num(others), C_TEXT); y += 14;
    int shown = 0;
    for (int i = 1; i < 20 && shown < 12; i++) {
        const u8 *o = b + 0xA0 * i;
        if (!o[0]) continue;
        int cx = 14 + (shown & 1) * 112, cy = y + (shown >> 1) * 13;
        if ((o[1] >> 6) == 1) text(cx - 2, cy, "*", C_GOLD);        /* registered */
        int x = text_g3(cx + 8, cy, o + 2, 7, (o[1] >> 4) & 1 ? C_RED : C_BLUE, C_SHADOW);
        u32 kind = __aeabi_uidiv(o[0], 40);
        text(x + 4, cy, kind < 6 ? kinds[kind] : "?", C_GREY);
        shown++;
    }
    hint(others ? "L/R page   * registered" : "L/R page   (reads only)");
}

/* Hall of Fame: flash sectors 28-29, up to 50 teams of 6 x 20 bytes (tid, personality, species:9 lvl:7,
 * nickname[10]); a new team goes in the first free place, the oldest dropping off when full
 * (pokeemerald hall_of_fame.c, save.c SECTOR_ID_HOF_1/2). */
static u8 *const hofbuf = (u8 *)0x02031000;     /* (after the bss) */
static int hof_teams = -1, hof_sel;
static void hof_load(void) {
    hof_teams = 0;
    read_sector(28, hofbuf);
    int ok = rd32(hofbuf + 0xFF8) == 0x08012025;
    read_sector(29, hofbuf + CHUNK);
    flash_bank(0);
    if (!ok) return;
    for (int t = 0; t < 50; t++) {
        const u8 *m = hofbuf + 120 * t;
        if (!(rd16(m + 8) & 0x1FF)) break;
        hof_teams++;
    }
    hof_sel = hof_teams - 1;
}
static void page_hof(void) {
    if (hof_teams < 0) hof_load();
    head("HALL OF FAME");
    window(4, 22, 232, 122);
    if (!hof_teams) {
        text(14, 30, "No Hall of Fame entries yet.", C_GREY);
        hint("L/R page   (reads only)");
        return;
    }
    s_reset(); s_add("Entry "); s_add(num(hof_sel + 1)); s_add(" of "); s_add(num(hof_teams));
    if (hof_sel == hof_teams - 1) s_add(" (latest)");
    text(14, 24, sbuf, C_GREY);
    if (hof_teams >= 50) text_r(226, 24, "(oldest dropped)", C_GREY);
    for (int i = 0; i < 6; i++) {
        const u8 *m = hofbuf + 120 * hof_sel + 20 * i;
        u32 v = rd16(m + 8), sp = v & 0x1FF;
        int y = 40 + i * 17;
        if (!sp) { text(14, y, "-", C_SHADOW); continue; }
        int x = text_g3(14, y, m + 10, 10, C_TEXT, C_SHADOW);
        if (shiny_ids(rd32(m), rd32(m + 4))) text(x + 3, y, "*", C_GOLD);
        name_or_num(100, y, species_name(sp), 10, sp, "No.", C_GREY);
        text_r(226, y, cat("~", num(v >> 9)), C_TEXT);
    }
    hint(hof_teams > 1 ? "L/R page   up/down older/newer" : "L/R page   (reads only)");
}

/* Emerald's Battle Frontier: Battle Points, each facility's best streak (singles, Lv50 or Open, the
 * higher) and its Silver/Gold symbols (pokeemerald global.h struct BattleFrontier; flags.h). */
static void page_frontier(void) {
    static const struct { const char *name; u16 rec; } f[7] = {{"Battle Tower", 0xCF0}, {"Battle Dome", 0xD14},
        {"Battle Palace", 0xDD0}, {"Battle Arena", 0xDDE}, {"Battle Factory", 0xDEA}, {"Battle Pike", 0xE08},
        {"Battle Pyramid", 0xE1E}};
    head("BATTLE FRONTIER");
    window(4, 22, 232, 122);
    s_reset(); s_add(num(rd16(sb2 + 0xEB8))); s_add(" BP   ("); s_add(num(rd16(sb2 + 0xEBA))); s_add(" earned)");
    row(24, "Battle Points", sbuf, C_TEXT);
    text_r(160, 38, "best", C_GREY); text_r(226, 38, "symbols", C_GREY);
    for (int i = 0; i < 7; i++) {
        int y = 50 + i * 13;
        u32 a = rd16(sb2 + f[i].rec), b = rd16(sb2 + f[i].rec + 2);
        text(14, y, f[i].name, C_TEXT);
        text_r(160, y, num(a > b ? a : b), C_TEXT);
        for (int k = 0; k < 2; k++) {
            int have = sysflag(0x64 + 2 * i + k), bx = 196 + k * 16;
            rect(bx, y + 3, 11, 11, have ? (k ? C_GOLD : C_GREY) : C_SHADOW);
            rect(bx + 1, y + 4, 9, 9, have ? (k ? RGB(0xF8, 0xD8, 0x50) : RGB(0xD8, 0xD8, 0xE0)) : RGB(0xE8, 0xE8, 0xE0));
        }
    }
    hint("L/R page   (reads only)");
}

static void page_events(void) {
    head("EVENTS");
    window(4, 22, 232, 122);
    struct E { const char *label; s16 flag; };       /* flag: system-flag offset, or -1 Jirachi */
    static const struct E rs[] = {{"Champion", 0x04}, {"National Pokedex", 0x36}, {"GameCube Jirachi received", -1},
        {"Eon Ticket (Southern Island)", 0x53}, {"Mixed records", 0x34}, {"Running Shoes", 0x60}, {"Clock reset allowed", 0x62}, {0, 0}};
    static const struct E e[] = {{"Champion", 0x04}, {"National Pokedex", 0x36}, {"GameCube Jirachi received", -1},
        {"Frontier Pass", 0x72}, {"Ship: Southern Island", 0x53}, {"Ship: Birth Island", 0x75},
        {"Ship: Faraway Island", 0x76}, {"Ship: Navel Rock", 0x80}, {0, 0}};
    static const struct E fr[] = {{"Champion", 0x2C}, {"National Pokedex", 0x40}, {"Sevii Islands 1-3", 0x45},
        {"Sevii Islands 4-7", 0x46}, {"Tanoby Ruins unlocked", 0x49}, {"Ship: Navel Rock", 0x4A},
        {"Ship: Birth Island", 0x4B}, {"Running Shoes", 0x2F}, {0, 0}};
    const struct E *list = game == G_RS ? rs : game == G_E ? e : fr;
    int y = 24;
    for (int i = 0; list[i].label; i++) {
        int on = list[i].flag < 0 ? sb1[L->ext + 2] & 1 : sysflag(list[i].flag);
        if (list[i].flag == L->national) on = national_dex();
        text(14, y, list[i].label, C_TEXT);
        text_r(226, y, on ? "yes" : "no", on ? C_GREEN : C_GREY);
        y += 13;
    }
    s_reset(); s_ch((char)gamecode[0]); s_ch((char)gamecode[1]); s_ch((char)gamecode[2]); s_ch((char)gamecode[3]);
    s_add(" rev "); s_ch('0' + revision); s_add(", "); s_add(num(sections_ok)); s_add("/14 ok");
    row(y, cat("Save No. ", num(save_counter)), sbuf, sections_ok == 14 ? C_GREY : C_RED);
    hint("L/R page   (reads only)");
}

/* Berry glitch: English needs revision 2+, others 1+ (pret berry-fix main.c, sVersionData) */
static int rev_needs_fix(void) {
    int min = gamecode[3] == 'E' ? 2 : 1;
    return revision < min;
}

/* ------------------------------------------------------------------ clock mode */
static void show_dt(int x, int y, const u8 *dt, u16 c) {
    char t[24] = "20yy-mm-dd  hh:mm:ss"; const char *d;
    d = num0(bcd(dt[0]), 2); t[2] = d[0]; t[3] = d[1];
    d = num0(bcd(dt[1]), 2); t[5] = d[0]; t[6] = d[1];
    d = num0(bcd(dt[2]), 2); t[8] = d[0]; t[9] = d[1];
    d = num0(bcd(dt[4] & 0x3F), 2); t[12] = d[0]; t[13] = d[1];
    d = num0(bcd(dt[5]), 2); t[15] = d[0]; t[16] = d[1];
    d = num0(bcd(dt[6]), 2); t[18] = d[0]; t[19] = d[1];
    text(x, y, t, c);
}
/* seconds since 2000-01-01 00:00:00 <-> BCD date/time (with weekday, 0 = Sunday; 2000-01-01 was a Saturday) */
static u32 to_secs(const u8 *dt) {
    u32 days = day_count(bcd(dt[0]), bcd(dt[1]), bcd(dt[2])) - 1;
    return days * 86400 + bcd(dt[4] & 0x3F) * 3600 + bcd(dt[5]) * 60 + bcd(dt[6]);
}
static u8 tobcd(int v) { return (u8)((__aeabi_uidiv(v, 10) << 4) | umod(v, 10)); }
static void from_secs(u32 t, u8 *dt) {
    static const u8 mdays[12] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
    u32 days = __aeabi_uidiv(t, 86400), rem = t - days * 86400;
    dt[3] = umod(days + 6, 7);
    int y = 0;
    for (;;) { u32 yd = (y & 3) ? 365 : 366; if (days < yd) break; days -= yd; y++; }
    int m = 0;
    for (;;) { u32 md = mdays[m] + (m == 1 && !(y & 3)); if (days < md) break; days -= md; m++; }
    dt[0] = tobcd(y); dt[1] = tobcd(m + 1); dt[2] = tobcd(days + 1);
    dt[4] = tobcd(__aeabi_uidiv(rem, 3600)); rem = umod(rem, 3600);
    dt[5] = tobcd(__aeabi_uidiv(rem, 60)); dt[6] = tobcd(umod(rem, 60));
}

/* The new time ticks on from the PC's value (sent with an allowance for the transfer), counting frames
 * (59.73 a second) since this program started; the D-pad adjusts it before A sets it. */
static void clock_mode(void) {
    u8 now[7], want[7], back[7], st;
    s32 adjust = 0;
    u32 frames = 0, base = to_secs(params.dt);
    int done = 0, failed = 0, full = 1;
    for (;;) {
        st = rtc_status(); rtc_read(now);
        int dead = rtc_dead(now);
        from_secs(base + adjust + __aeabi_uidiv(frames * 100, 5973), want);
        if (full) {                                    /* the whole screen only when something changes: */
            background(); titlebar("SET THE CLOCK", 0, 1);   /* redrawing it all every refresh strobed */
            window(4, 22, 232, 62);
            text(14, 25, "Clock now", C_GREY);
            window(4, 86, 232, 58);
            text(14, 89, failed ? "Not kept" : done ? "Clock set" : "Set it to", C_GREY);
            if (!done) text(14, 122, "up/down 1 min, left/right 1 hour", C_GREY);
            else if (failed) text(14, 122, "The chip didn't keep it: battery flat?", C_RED);
            footer(done ? "Done. Switch off whenever you like." : "A set the clock   B leave it");
            full = 0;
        }
        rect(10, 38, 220, 34, C_WHITE);                /* only the changing lines from here on */
        show_dt(30, 40, now, (dead || (st & 0x80)) ? C_RED : C_TEXT);
        if (dead) text(14, 58, "(not answering: battery flat?)", C_RED);
        else if (st & 0x80) text(14, 58, "(the clock chip had lost power)", C_RED);
        else if (bcd(now[0]) < 2) text(14, 58, "(still in 2000/2001: the Berry glitch years)", C_GREY);
        rect(10, 102, 220, 16, C_WHITE);
        show_dt(30, 104, want, failed ? C_RED : done ? C_GREEN : c_theme);
        for (int i = 0; i < 20; i++) {                 /* about a third of a second between redraws */
            vsync(); frames++;
            u16 k = key_pressed();
            if (done || !k) continue;
            if (k & K_UP) adjust += 60;
            if (k & K_DOWN) adjust -= 60;
            if (k & K_RIGHT) adjust += 3600;
            if (k & K_LEFT) adjust -= 3600;
            if (k & K_B) {
                background(); titlebar("SET THE CLOCK", 0, 1); window(4, 50, 232, 40);
                text(14, 61, "Left as it was. Switch off.", C_TEXT);
                for (;;) vsync();
            }
            if (k & K_A) {
                from_secs(base + adjust + __aeabi_uidiv(frames * 100, 5973), want);
                rtc_write(want);
                rtc_read(back);                        /* did the chip take it? (minutes may tick over) */
                failed = rtc_dead(back) || back[0] != want[0] || back[1] != want[1] || back[2] != want[2];
                done = 1; full = 1;
            }
            break;
        }
        if (done) { base = to_secs(want); adjust = 0; frames = 0; }
    }
}


/* ------------------------------------------------------------------ main */
static void draw(int page, int sel, int detail) {
    if (detail == 3) { page_box(box_sel); return; }
    if (detail == 4) { page_mon(box_slot(box_sel, box_cur), 0); return; }
    if (detail == 5) { page_mon2(box_slot(box_sel, box_cur), 0); return; }
    if (detail == 1) { page_mon(party_mon(sel), 1); return; }
    if (detail == 2) { page_mon2(party_mon(sel), 1); return; }
    switch (page) {
    case P_TRAINER: page_trainer(); break;
    case P_PARTY: page_party(sel); break;
    case P_POKEDEX: page_pokedex(); break;
    case P_BAG: page_bag(); break;
    case P_CLOCK: page_clock(); break;
    case P_RECORDS: page_records(); break;
    case P_BOXES: page_boxes(); break;
    case P_DAYCARE: page_daycare(); break;
    case P_FEEBAS: page_feebas(); break;
    case P_BERRIES: page_berries(); break;
    case P_BLOCKS: page_blocks(); break;
    case P_BASES: page_bases(); break;
    case P_HOF: page_hof(); break;
    case P_FRONTIER: page_frontier(); break;
    default: page_events(); break;
    }
}

int main(void) {
    extern u8 __bss_start[], __bss_end[];
    mset(__bss_start, 0, __bss_end - __bss_start);
    IME = 0;
    DISPCNT = 3 | 0x400;                         /* mode 3, BG2 */
    mcpy(gamecode, (const void *)0x080000AC, 4);
    revision = *(volatile u8 *)0x080000BC;
    int known = 1;
    u8 g1 = gamecode[1], g2 = gamecode[2];
    if (gamecode[0] == 'A' && g1 == 'X' && g2 == 'V') { game = G_RS; game_name = "Ruby"; c_theme = C_RED;
        c_theme_dark = RGB(0x90, 0x20, 0x20); c_theme_light = RGB(0xF0, 0xA8, 0xA0); }
    else if (gamecode[0] == 'A' && g1 == 'X' && g2 == 'P') { game = G_RS; game_name = "Sapphire"; c_theme = C_BLUE;
        c_theme_dark = RGB(0x20, 0x30, 0x78); c_theme_light = RGB(0xA0, 0xB8, 0xF0); }
    else if (gamecode[0] == 'B' && g1 == 'P' && g2 == 'E') { game = G_E; game_name = "Emerald"; c_theme = RGB(0x20, 0x90, 0x70);
        c_theme_dark = RGB(0x10, 0x58, 0x40); c_theme_light = RGB(0x98, 0xD8, 0xC0); }
    else if (gamecode[0] == 'B' && g1 == 'P' && g2 == 'R') { game = G_FRLG; game_name = "FireRed"; c_theme = RGB(0xE0, 0x60, 0x28);
        c_theme_dark = RGB(0x98, 0x38, 0x10); c_theme_light = RGB(0xF8, 0xC0, 0x98); }
    else if (gamecode[0] == 'B' && g1 == 'P' && g2 == 'G') { game = G_FRLG; game_name = "LeafGreen"; c_theme = RGB(0x48, 0xA0, 0x38);
        c_theme_dark = RGB(0x28, 0x68, 0x20); c_theme_light = RGB(0xB0, 0xE0, 0x98); }
    else { known = 0; c_theme = C_BLUE; c_theme_dark = RGB(0x20, 0x30, 0x78); c_theme_light = RGB(0xA0, 0xB8, 0xF0); }
    if (gamecode[3] == 'J') known = 0;            /* (the Japanese games lay their saves out differently) */
    L = &layouts[game];
    font_init();
    if (params.mode == 2 && known && game == G_FRLG) {      /* (FireRed and LeafGreen have no clock chip) */
        npages = 1; head("SET THE CLOCK"); window(4, 40, 232, 46);
        text(14, 46, cat(game_name, " cartridges have no clock."), C_TEXT);
        text(14, 62, "Nothing was changed.", C_GREY);
        for (;;) vsync();
    }
    if (params.mode == 2) clock_mode();

    if (known) save_load();
    if (!known || !save_found) {
        npages = 1; head("SAVE INSPECTOR"); window(4, 40, 232, 72);
        text(14, 46, known ? "No save found on this cartridge." : "Not a Pokemon game this reads.", C_TEXT);
        text(14, 62, "It reads Ruby, Sapphire, Emerald,", C_GREY);
        text(14, 76, "FireRed and LeafGreen (English", C_GREY);
        text(14, 90, "and European versions).", C_GREY);
        for (;;) vsync();
    }
    npages = 0;
    pages[npages++] = P_TRAINER; pages[npages++] = P_PARTY; pages[npages++] = P_POKEDEX; pages[npages++] = P_BAG;
    if (L->rtc) pages[npages++] = P_CLOCK;
    pages[npages++] = P_RECORDS; pages[npages++] = P_BOXES; pages[npages++] = P_DAYCARE;
    if (L->feebas) pages[npages++] = P_FEEBAS;
    if (L->berrytrees) pages[npages++] = P_BERRIES;
    if (game != G_FRLG) { pages[npages++] = P_BLOCKS; pages[npages++] = P_BASES; }
    pages[npages++] = P_HOF;
    if (game == G_E) pages[npages++] = P_FRONTIER;
    pages[npages++] = P_EVENTS;
    int sel = 0, detail = 0, redraw = 1;
    cur = 0;
    for (;;) {
        int page = pages[cur];
        if (redraw) { draw(page, sel, detail); redraw = 0; }
        vsync();
        u16 k = key_pressed();
        if (!k) continue;
        int n = party_count();
        if (detail >= 4) {
            if (k & K_B) detail = 3;
            else if (k & K_A) detail = detail == 4 ? 5 : 4;
            redraw = 1;
            continue;
        }
        if (detail == 3) {
            redraw = 1;
            if (k & K_B) detail = 0;
            else if (k & K_R) box_sel = box_sel == 13 ? 0 : box_sel + 1;
            else if (k & K_L) box_sel = box_sel == 0 ? 13 : box_sel - 1;
            else if (k & K_RIGHT) box_cur = box_cur == 29 ? 0 : box_cur + 1;
            else if (k & K_LEFT) box_cur = box_cur == 0 ? 29 : box_cur - 1;
            else if (k & K_DOWN) box_cur = box_cur >= 27 ? box_cur - 27 : box_cur + 3;
            else if (k & K_UP) box_cur = box_cur < 3 ? box_cur + 27 : box_cur - 3;
            else if (k & K_A) {
                const u8 *p = box_slot(box_sel, box_cur);
                if (rd32(p) || rd32(p + 4)) { struct Mon mm; decode(p, &mm, 0); if (mm.species) detail = 4; else redraw = 0; }
                else redraw = 0;
            } else redraw = 0;
            continue;
        }
        if (detail) {
            if (k & K_B) { detail = 0; redraw = 1; }
            else if (k & K_A) { detail = detail == 1 ? 2 : 1; redraw = 1; }
            else if ((k & K_DOWN) && sel + 1 < n) { sel++; redraw = 1; }
            else if ((k & K_UP) && sel > 0) { sel--; redraw = 1; }
            continue;
        }
        if (k & (K_RIGHT | K_R)) { cur = cur == npages - 1 ? 0 : cur + 1; redraw = 1; continue; }
        if (k & (K_LEFT | K_L)) { cur = cur == 0 ? npages - 1 : cur - 1; redraw = 1; continue; }
        if (page == P_PARTY) {
            if ((k & K_DOWN) && sel + 1 < n) { sel++; redraw = 1; }
            if ((k & K_UP) && sel > 0) { sel--; redraw = 1; }
            if ((k & K_A) && n) { detail = 1; redraw = 1; }
        }
        if (page == P_BAG) {
            if (k & K_DOWN) { bag_pocket = bag_pocket == 5 ? 0 : bag_pocket + 1; bag_scroll = 0; redraw = 1; }
            if (k & K_UP) { bag_pocket = bag_pocket == 0 ? 5 : bag_pocket - 1; bag_scroll = 0; redraw = 1; }
            if (k & K_A) { bag_scroll++; redraw = 1; }
        }
        if (page == P_BERRIES && (k & K_A)) { berry_scroll++; redraw = 1; }
        if (page == P_POKEDEX) {
            if (k & K_DOWN) { dex_top = dex_top + 18 >= 386 ? 0 : dex_top + 18; redraw = 1; }
            if (k & K_UP) { dex_top = dex_top == 0 ? 378 : dex_top - 18; redraw = 1; }
            if (k & K_A) { dex_top = dex_top + 90 >= 386 ? 0 : dex_top + 90; redraw = 1; }
        }
        if (page == P_BOXES) {
            if (k & K_DOWN) { box_sel = box_sel == 13 ? 0 : box_sel + 1; redraw = 1; }
            if (k & K_UP) { box_sel = box_sel == 0 ? 13 : box_sel - 1; redraw = 1; }
            if (k & K_A) { detail = 3; redraw = 1; }
        }
        if (page == P_HOF && hof_teams > 1) {
            if (k & K_UP) { hof_sel = hof_sel == 0 ? hof_teams - 1 : hof_sel - 1; redraw = 1; }
            if (k & K_DOWN) { hof_sel = hof_sel == hof_teams - 1 ? 0 : hof_sel + 1; redraw = 1; }
        }
        if (page == P_CLOCK && (k & K_A)) redraw = 1;
    }
}
