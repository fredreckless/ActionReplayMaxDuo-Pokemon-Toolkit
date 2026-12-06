/* lobby.c - "the Pokemon Centre lobby": a multiboot program for a GBA with no cartridge (docs/LOBBY.md).
 *
 * You stand in a Pokemon Centre with no way out: the doors are sealed. The nurse heals your team, the PC
 * shows it, and the Cable Club's clerk takes you to the Trade Center, where you trade with English Ruby
 * or Sapphire on another GBA over an ordinary link cable. The team is baked in when the program is built
 * (python lobby.py --pk3 ...); a Pokemon traded in stays for as long as the GBA is on.
 *
 * The link is trade.c's engine, unchanged in what it says on the wire (built here with -DLOBBY: no PC,
 * one trade a visit, and the player's own yes or no). The rooms and people come from the pack the build
 * appends after the program (lobby_pack.py): this project's own drawings, or the real Pokemon Centre read
 * from the owner's own ROM. Nothing here touches a cartridge: there isn't one. */
#define LOBBY 1
#include "trade.c"

#define REG32(a) (*(volatile u32 *)(a))
#define DISPCNT  REG16(0x04000000)
#define BG0CNT   REG16(0x04000008)
#define BG1CNT   REG16(0x0400000A)
#define KEYINPUT REG16(0x04000130)
#define PAL_BG_MEM ((volatile u16 *)0x05000000)
#define PAL_OB_MEM ((volatile u16 *)0x05000200)
#define VRAM16(a) ((volatile u16 *)(0x06000000 + (a)))
#define OAM16 ((volatile u16 *)0x07000000)

#define K_A 0x001
#define K_B 0x002
#define K_SELECT 0x004
#define K_START 0x008
#define K_RIGHT 0x010
#define K_LEFT 0x020
#define K_UP 0x040
#define K_DOWN 0x080

#define BG2CNT   REG16(0x0400000C)
#define BG3CNT   REG16(0x0400000E)
#define BGHOFS(n) REG16(0x04000010 + 4 * (n))
#define BGVOFS(n) REG16(0x04000012 + 4 * (n))
/* VRAM: the rooms' tiles in character blocks 0-1 (1024 tiles, as the games have them); the text's in
 * block 2; screen blocks 28-30 the rooms' top, middle and bottom layers, 31 the text */
#define TEXT_SB  31
#define TEXT_CB  2
#define TEXT_PAL 15
#define TXT(t) ((t) | TEXT_PAL << 12)

/* the pack (lobby_pack.py), right after the program */
extern u8 __image_end[];
struct pack { u32 magic, bgpal, tiles, ntiles, objpal, objtiles, nobjtiles, nsprites, sprites, nmaps, maps;
              u8 start_map, start_x, start_y, start_face; };
struct sprite { u16 first; u8 pal, frames, w, h, pad[2]; };
struct map { u8 w, h, pad[2]; u32 layers, cells, npeople, people, nwarps, warps, zero; };
struct person { u8 x, y, sprite, role; };
struct warp { u8 x, y, to_map, to_x, to_y, face, pad[2]; };
#define PK ((const struct pack *)__image_end)
#define AT(off) ((const u8 *)__image_end + (off))
#define SPRITE(i) ((const struct sprite *)AT(PK->sprites) + (i))
#define MAP(i) ((const struct map *)AT(PK->maps) + (i))
enum { SOLID = 1, COUNTER = 2, DOOR = 4, PCELL = 8 };
enum { ROLE_NONE, ROLE_NURSE, ROLE_TRADE, ROLE_CLERK, ROLE_CHAT, ROLE_RECORD, ROLE_CLUB, ROLE_COLO };
/* the Record Corner: mix.c built with -DLOBBY, its own object file */
extern u32 mix_lobby_run(u32 (*pressed)(void), void (*status)(u32));
extern const u8 *mix_received(void);

enum { FACE_DOWN, FACE_UP, FACE_LEFT, FACE_RIGHT };

/* the lobby's own state: kept when the link engine's is put back between visits */
#define PERSIST __attribute__((section(".persist")))
static PERSIST u32 px, py, face, held_prev, frame_no, cur_map, ox, oy;
static PERSIST u8 party_keep[600], box[30 * 100];
static PERSIST u32 box_count, party_count_keep;
extern u8 __snap_start[], __snap_end[];
/* RAM above the program and its pack: the link engines' variables as built (SNAP), then a buffer for an
 * unpacked chunk of icons (ICONBUF, 8 KB). The program's whole length is in its header (0xC8). */
#define FREE_RAM (0x02000000 + ((*(volatile u32 *)0x020000C8 + 15) & ~15u))
#define SNAP ((u8 *)FREE_RAM)
#define ICONBUF ((u8 *)((FREE_RAM + (u32)(__snap_end - __snap_start) + 15) & ~15u))

static u32 rd16(const u8 *p) { return p[0] | p[1] << 8; }
static u32 rd32(const u8 *p) { return rd16(p) | rd16(p + 2) << 16; }
#define PKF(off) rd32(AT(off))              /* a field of the pack's header */

static void copy16(volatile u16 *d, const void *s, u32 bytes)
{
    const u8 *p = s;
    for (u32 i = 0; i < bytes; i += 2) d[i >> 1] = p[i] | p[i + 1] << 8;
}

static PERSIST void (*idle_fn)(void);       /* the Colosseum's link work, while a menu waits for a key */
static void wait_vblank(void)
{
    if (idle_fn) {
        while ((VCOUNT & 0xFF) >= 160) idle_fn();
        while ((VCOUNT & 0xFF) < 160) idle_fn();
    } else {
        while ((VCOUNT & 0xFF) >= 160) ;
        while ((VCOUNT & 0xFF) < 160) ;
    }
    frame_no++;
}

static u32 keys_now(void) { return ~KEYINPUT & 0x3FF; }

static u32 pressed(void)             /* keys pressed since the last call */
{
    u32 k = keys_now(), p = k & ~held_prev;
    held_prev = k;
    return p;
}

/* ---------------------------------------------------------------- text
 * As the game does it: a canvas of tiles (one per cell of the text layer) that glyphs are drawn into,
 * 8 x 16 pixels each, as wide as the font says; the pack's font is the game's own (from the owner's ROM)
 * or the lobby's. Strings are ASCII with: '\n' a new line, '\t' the next column, '@' an e with an accent,
 * and "\x01" followed by one of the game's own character codes (nicknames). */
#define CANVAS 1                            /* canvas tiles: 1 + y * 30 + x */
#define FRAME9 (CANVAS + 600)               /* a menu's frame (9 tiles), then the dialogue frame (14) */
#define DLG14  (FRAME9 + 9)
#define INK 1                               /* the text palette's colours (the game's gFontDefaultPalette) */
#define SHADOW 8
#define PAPER 15
#define TEXTMAP VRAM16(TEXT_SB * 0x800)
#define CANVAS_PX(t) ((volatile u16 *)(0x06000000 + TEXT_CB * 0x4000 + 32 * (t)))

static void text_off(void) { for (u32 i = 0; i < 32 * 20; i++) TEXTMAP[i] = 0; }
#define clear_text text_off

static void paper_cell(u32 x, u32 y)        /* a cell of the canvas, blank paper */
{
    volatile u16 *t = CANVAS_PX(CANVAS + y * 30 + x);
    for (u32 i = 0; i < 16; i++) t[i] = PAPER * 0x1111;
    TEXTMAP[y * 32 + x] = (CANVAS + y * 30 + x) | 15 << 12;
}

static void frame_std(u32 x0, u32 y0, u32 x1, u32 y1)
{
    for (u32 y = y0; y <= y1; y++)
        for (u32 x = x0; x <= x1; x++) {
            u32 r = y == y0 ? 0 : y == y1 ? 2 : 1, c = x == x0 ? 0 : x == x1 ? 2 : 1;
            if (r == 1 && c == 1) paper_cell(x, y);
            else TEXTMAP[y * 32 + x] = (FRAME9 + 3 * r + c) | 14 << 12;
        }
}

/* the field's dialogue frame (text_window.c's layout: 26 x 4 cells of text at (2, 15)) */
static const u16 DLG_MAP[5][7] = {
    { 1, 3, 4, 4, 5, 6, 9 }, { 11, 9, 9, 9, 9, 0x040B, 9 }, { 7, 9, 9, 9, 9, 10, 9 },
    { 0x080B, 9, 9, 9, 9, 0x0C0B, 9 }, { 0x0801, 0x0803, 0x0804, 0x0804, 0x0805, 0x0806, 9 },
};
static void frame_dlg(void)
{
    if (!(PKF(64) & 1)) { frame_std(0, 14, 29, 19); return; }
    for (u32 y = 0; y < 6; y++)
        for (u32 x = 0; x < 30; x++) {
            if (x >= 2 && x < 28 && y >= 1 && y <= 4) { paper_cell(x, 14 + y); continue; }
            u32 ty = y >= 4 ? y - 4 + 3 : y > 1 ? 2 : y, tx = x >= 28 ? x - 28 + 4 : x > 2 ? 3 : x;
            u16 e = (tx < 7 && ty < 5) ? DLG_MAP[ty][tx] : 9;
            TEXTMAP[(14 + y) * 32 + x] = (DLG14 + (e & 0x3FF)) | (e & 0xC00) | 15 << 12;
        }
}

static u32 code_of(char c)                  /* ASCII to the game's character codes */
{
    if (c >= 'A' && c <= 'Z') return 0xBB + (c - 'A');
    if (c >= 'a' && c <= 'z') return 0xD5 + (c - 'a');
    if (c >= '0' && c <= '9') return 0xA1 + (c - '0');
    switch (c) {
    case '!': return 0xAB; case '?': return 0xAC; case '.': return 0xAD; case '-': return 0xAE;
    case '\'': return 0xB4; case ',': return 0xB8; case '/': return 0xBA; case ':': return 0xF0;
    case '(': return 0x5C; case ')': return 0x5D; case '&': return 0x2D; case '+': return 0x2E;
    case '%': return 0x5B; case '=': return 0x35; case '@': return 0x1B; case '>': return 0xEF;
    }
    return 0x00;                            /* (a space) */
}

static void glyph(u32 x, u32 y, u32 code)   /* draw one glyph with its top left at pixel (x, y) */
{
    const u8 *g = AT(PKF(48)) + 32 * code;
    for (u32 row = 0; row < 16; row++) {
        u32 bits = g[2 * row] | g[2 * row + 1] << 8, py = y + row;
        if (!bits) continue;
        for (u32 col = 0; col < 8; col++) {
            u32 v = bits >> (2 * col) & 3, px = x + col;
            if (!v || px >= 240 || py >= 160) continue;
            volatile u16 *t = CANVAS_PX(CANVAS + (py >> 3) * 30 + (px >> 3)) + (py & 7) * 2 + ((px & 7) >> 2);
            u32 sh = (px & 3) * 4;
            *t = (*t & ~(15 << sh)) | (v == 1 ? INK : SHADOW) << sh;
        }
    }
}

static u32 width_of(u32 code) { return AT(PKF(52))[code]; }

static void draw_str(u32 x0, u32 y, const char *s)
{
    u32 x = x0;
    for (; *s; s++) {
        u32 c;
        if (*s == '\n') { x = x0; y += 16; continue; }
        if (*s == '\t') { u32 t = 48; while (x0 + t <= x) t += 48; x = x0 + t; continue; }   /* (no divide) */
        if (*s == '\x01') { c = (u8)*++s; if (!*s) break; }
        else c = code_of(*s);
        glyph(x, y, c);
        x += width_of(c);
    }
}

static void say_lines(const char *s) { frame_dlg(); draw_str(18, 120, s); }

static void wait_a(void)
{
    for (;;) { wait_vblank(); u32 p = pressed(); if (p & (K_A | K_B)) break; }
}

static void say(const char *s) { say_lines(s); wait_a(); text_off(); }

/* number to text (no division: the ARM7 has none) */
static char *num(char *out, u32 v)
{
    static const u32 tens[] = { 100000, 10000, 1000, 100, 10, 1 };
    int started = 0;
    for (u32 i = 0; i < 6; i++) {
        u32 d = 0;
        while (v >= tens[i]) { v -= tens[i]; d++; }
        if (d || started || i == 5) { *out++ = '0' + d; started = 1; }
    }
    *out = 0;
    return out;
}

static char *cat(char *out, const char *s) { while (*s) *out++ = *s++; *out = 0; return out; }

static char *mon_name(char *out, const u8 *mon)
{
    for (u32 i = 0; i < 10 && mon[8 + i] != 0xFF; i++) {
        if (!mon[8 + i]) { *out++ = ' '; continue; }                /* (the game's space) */
        *out++ = '\x01'; *out++ = mon[8 + i];
    }
    *out = 0;
    return out;
}


/* ---------------------------------------------------------------- the rooms and the people */
static const struct map *M(void) { return MAP(cur_map); }
static u32 cell(u32 x, u32 y) { const struct map *m = M(); return (x < m->w && y < m->h) ? AT(m->cells)[y * m->w + x] : SOLID; }
static const struct person *people(void) { return (const struct person *)AT(M()->people); }

static const struct person *person_at(u32 x, u32 y)
{
    for (u32 i = 0; i < M()->npeople; i++)
        if (people()[i].x == x && people()[i].y == y) return &people()[i];
    return 0;
}

/* one sprite in OAM: feet on the tile at pixel (x, y) of the screen */
static void put_obj(u32 slot, u32 spr, u32 frame, u32 flip, int x, int y)
{
    const struct sprite *s = SPRITE(spr);
    u32 tiles = (s->w >> 3) * (s->h >> 3);
    u32 shape = s->h > s->w ? 2 : s->w > s->h ? 1 : 0;
    u32 size = (s->w == 16 && s->h == 32) || (s->w == 32 && s->h == 16) ? 2 : s->w == 32 ? 2 : 1;
    if (frame >= s->frames) frame = 0;
    y -= s->h - 16;                                              /* (tall people stand on their tile) */
    OAM16[slot * 4 + 0] = (y & 0xFF) | shape << 14;
    OAM16[slot * 4 + 1] = (x & 0x1FF) | size << 14 | flip;
    OAM16[slot * 4 + 2] = (s->first + frame * tiles) | 2 << 10 | s->pal << 12;
}

static u32 player_frame(u32 walking)                             /* down, up, left (right: flipped) */
{
    u32 f = face == FACE_UP ? 1 : face == FACE_DOWN ? 0 : 2;
    if (walking && SPRITE(0)->frames >= 9) f = 3 + f * 2 + (walking - 1);
    return f;
}

static void draw_people_at(int pxl, int pyl, u32 walking)
{
    put_obj(0, 0, player_frame(walking), face == FACE_RIGHT ? 0x1000 : 0, pxl + ox, pyl + oy);
    u32 n = M()->npeople, i;
    for (i = 0; i < n && i < 30; i++)
        put_obj(1 + i, people()[i].sprite, 0, 0, people()[i].x * 16 + ox, people()[i].y * 16 + oy);
    for (i = 1 + i; i < 128; i++) OAM16[i * 4] = 0x200;                  /* the rest hidden */
}

static void draw_people(void) { draw_people_at(px * 16, py * 16, 0); }

static void step_draw(u32 fx, u32 fy, u32 tx, u32 ty)          /* 8 frames from one tile to the next */
{
    int sx = ((int)tx - (int)fx) * 2, sy = ((int)ty - (int)fy) * 2;       /* 2 pixels a frame */
    for (u32 f = 1; f <= 8; f++) {
        wait_vblank();
        draw_people_at(fx * 16 + sx * (int)f, fy * 16 + sy * (int)f, f < 5 ? 1 : 2);
    }
}

static void show_map(u32 n)
{
    cur_map = n;
    const struct map *m = M();
    DISPCNT |= 0x0080;
    for (u32 layer = 0; layer < 3; layer++) {
        volatile u16 *sb = VRAM16((28 + layer) * 0x800);
        const u8 *src = AT(m->layers) + layer * (4 * m->w * m->h) * 2;
        for (u32 y = 0; y < 32; y++)
            for (u32 x = 0; x < 32; x++)
                sb[y * 32 + x] = (x < 2u * m->w && y < 2u * m->h) ? rd16(src + 2 * (y * 2 * m->w + x)) : 0;
    }
    ox = (240 - 16 * m->w) >> 1; oy = (160 - 16 * m->h) >> 1;    /* the room in the middle of the screen */
    for (u32 b = 1; b <= 3; b++) { BGHOFS(b) = (u16)(0 - ox); BGVOFS(b) = (u16)(0 - oy); }
    draw_people();
    DISPCNT &= ~0x0080;
}

static int blocked(u32 x, u32 y) { return (cell(x, y) & SOLID) || person_at(x, y); }

static void setup_screen(void)
{
    DISPCNT = 0x0080;                                            /* (forced blank while loading) */
    for (u32 a = 0x04000008; a < 0x04000056; a += 2) REG16(a) = 0;   /* no scroll, window, blend or fade
                                                                    * left from whatever ran before */
    copy16(PAL_BG_MEM, AT(PK->bgpal), 512);
    copy16(PAL_BG_MEM + 16 * 14, AT(PKF(60)), 64);   /* the text's palettes: 14, 15 */
    copy16(PAL_OB_MEM, AT(PK->objpal), 512);
    copy16(VRAM16(0), AT(PK->tiles), PK->ntiles * 32);
    copy16(VRAM16(TEXT_CB * 0x4000 + 0x20 * FRAME9), AT(PKF(56)), 23 * 32);
    copy16(VRAM16(0x10000), AT(PK->objtiles), PK->nobjtiles * 32);
    clear_text();
    BG0CNT = TEXT_CB << 2 | TEXT_SB << 8 | 0;                    /* the text: priority 0 */
    BG1CNT = 0 << 2 | 28 << 8 | 1;                               /* the rooms' top layer: above people */
    BG2CNT = 0 << 2 | 29 << 8 | 2;                               /* middle: below them (as in the games) */
    BG3CNT = 0 << 2 | 30 << 8 | 3;                               /* bottom */
    px = PK->start_x; py = PK->start_y; face = PK->start_face;
    show_map(PK->start_map);
    DISPCNT = 0x0100 | 0x0200 | 0x0400 | 0x0800 | 0x1000 | 0x0040; /* mode 0, BG0-3, OBJ, 1D */
}

/* ---------------------------------------------------------------- menus */
/* a list of up to 6 lines in a box from the top; returns the choice, or -1 for B */
static u32 menu_row;                            /* where choose() puts its window: rows down (0: the top) */
static int choose(const char *title, const char lines[][48], u32 n)
{
    u32 sel = 0, r = menu_row, bottom = 2 * n + 4 + r, top = 8 * r;
    frame_std(0, r, 29, bottom);
    draw_str(16, 8 + top, title);
    for (u32 i = 0; i < n; i++) draw_str(24, 24 + 16 * i + top, lines[i]);
    for (;;) {
        for (u32 i = 0; i < n; i++) {                  /* the cursor: a column of its own */
            paper_cell(1, 3 + 2 * i + r); paper_cell(1, 4 + 2 * i + r); paper_cell(2, 3 + 2 * i + r); paper_cell(2, 4 + 2 * i + r);
            if (i == sel) glyph(10, 24 + 16 * i + top, code_of('>'));
        }
        wait_vblank();
        u32 p = 0;
        while (!(p = pressed() & (K_UP | K_DOWN | K_A | K_B))) wait_vblank();
        if (p & K_UP) sel = sel ? sel - 1 : n - 1;
        if (p & K_DOWN) sel = sel + 1 < n ? sel + 1 : 0;
        if (p & K_A) { text_off(); return sel; }
        if (p & K_B) { text_off(); return -1; }
    }
}

static void party_lines(char lines[][48])
{
    for (u32 i = 0; i < PARTY_COUNT; i++) {
        const u8 *m = PARTY + 100 * i;
        char *o = lines[i];
        o = mon_name(o, m);
        o = cat(o, "\t\tLv"); o = num(o, m[0x54]);
        o = cat(o, "\tHP "); o = num(o, rd16(m + 0x56)); o = cat(o, "/"); num(o, rd16(m + 0x58));
    }
}

/* ---------------------------------------------------------------- a Pokemon's data
 * The party form's first 80 bytes are the box form: 32 plain, then four 12-byte parts XOR'd with
 * (personality ^ trainer ID), in an order set by personality % 24 (Bulbapedia, "Pokemon data substructures
 * in Generation III"); the last 20 are the party's own plain stats. */
struct mon { u32 species, item, exp, moves[4], pp[4], ppup, ivs_word, nature, alt_ability, shiny; };

static u32 umod(u32 a, u32 b)               /* a % b, by shifting (the ARM7 has no divide) */
{
    u32 r = 0;
    for (int i = 31; i >= 0; i--) { r = (r << 1) | ((a >> i) & 1); if (r >= b) r -= b; }
    return r;
}

static const u8 ORDER24[24][4] = {           /* where growth, attacks, EVs, misc sit (G A E M) */
    {0,1,2,3},{0,1,3,2},{0,2,1,3},{0,3,1,2},{0,2,3,1},{0,3,2,1},{1,0,2,3},{1,0,3,2},{2,0,1,3},{3,0,1,2},
    {2,0,3,1},{3,0,2,1},{1,2,0,3},{1,3,0,2},{2,1,0,3},{3,1,0,2},{2,3,0,1},{3,2,0,1},{1,2,3,0},{1,3,2,0},
    {2,1,3,0},{3,1,2,0},{2,3,1,0},{3,2,1,0},
};

static void mon_read(const u8 *m, struct mon *o)
{
    u32 pid = rd32(m), otid = rd32(m + 4), key = pid ^ otid, part[4][3];
    const u8 *ord = ORDER24[umod(pid, 24)];
    for (u32 k = 0; k < 4; k++)
        for (u32 w = 0; w < 3; w++) part[k][w] = rd32(m + 32 + 12 * ord[k] + 4 * w) ^ key;
    o->species = part[0][0] & 0xFFFF; o->item = part[0][0] >> 16; o->exp = part[0][1]; o->ppup = part[0][2] & 0xFF;
    for (u32 i = 0; i < 4; i++) o->moves[i] = (part[1][i >> 1] >> (16 * (i & 1))) & 0xFFFF;
    for (u32 i = 0; i < 4; i++) o->pp[i] = (part[1][2] >> (8 * i)) & 0xFF;
    o->ivs_word = part[3][1];
    o->alt_ability = part[3][1] >> 31;
    o->nature = umod(pid, 25);
    u32 x = (otid >> 16) ^ (otid & 0xFFFF) ^ (pid >> 16) ^ (pid & 0xFFFF);
    o->shiny = x < 8;
}

static int have_data(void) { return PKF(64) & 2; }

static char *gname(char *out, const u8 *src, u32 n)  /* one of the game's own strings (its characters) */
{
    for (u32 i = 0; i < n && src[i] != 0xFF; i++) {
        if (!src[i]) { *out++ = ' '; continue; }
        *out++ = '\x01'; *out++ = src[i];
    }
    *out = 0;
    return out;
}

static char *species_name(char *o, u32 sp) { return have_data() && sp < 412 ? gname(o, AT(PKF(68)) + 11 * sp, 10) : num(cat(o, "#"), sp); }
static char *move_name(char *o, u32 mv) { return have_data() && mv < 355 ? gname(o, AT(PKF(72)) + 13 * mv, 12) : num(cat(o, "Move "), mv); }
static char *item_name(char *o, u32 it) { return it == 0 ? cat(o, "None") : have_data() && it < 349 ? gname(o, AT(PKF(76)) + 14 * it, 14) : num(cat(o, "Item "), it); }

/* ---------------------------------------------------------------- pictures: icons and the summary's */
#define OBJ_ICON_TILE 512                   /* OBJ tiles: people from 0, icons from 512 (16 each), a picture at 704 */
#define OBJ_PIC_TILE  704
static PERSIST int icon_chunk_loaded = -1;

static void hide_menu_objs(void) { for (u32 i = 100; i < 128; i++) OAM16[i * 4] = 0x200; }
static void hide_people(void) { for (u32 i = 0; i < 100; i++) OAM16[i * 4] = 0x200; }   /* (under a whole-screen menu) */

static void show_icon(u32 slot, u32 species, int x, int y)   /* an icon (OAM 100 + slot), above the text */
{
    if (!have_data() || species == 0 || species >= 412) return;
    u32 chunk = (species - 1) >> 4;
    if ((int)chunk != icon_chunk_loaded) {
        extern u32 inflate_raw(const u8 *, u8 *, u32);
        if (!inflate_raw(AT(rd32(AT(PKF(96)) + 4 * chunk)), ICONBUF, 16 * 512)) return;
        icon_chunk_loaded = chunk;
    }
    copy16(VRAM16(0x10000 + 32 * (OBJ_ICON_TILE + 16 * slot)), ICONBUF + 512 * ((species - 1) & 15), 512);
    u32 pal = 12 + AT(PKF(100))[species];
    OAM16[(100 + slot) * 4 + 0] = (y & 0xFF);                               /* square */
    OAM16[(100 + slot) * 4 + 1] = (x & 0x1FF) | 2 << 14;                    /* 32 x 32 */
    OAM16[(100 + slot) * 4 + 2] = (OBJ_ICON_TILE + 16 * slot) | 0 << 10 | pal << 12;
}

static int show_picture(u32 species, u32 shiny, int x, int y)  /* the front picture, if the build brought it */
{
    if (!have_data()) return 0;
    const u8 *t = AT(PKF(108));
    for (u32 i = 0, n = rd32(t); i < n; i++) {
        const u8 *e = t + 4 + 12 * i;
        if (rd16(e) != species || e[2] != shiny) continue;
        /* the BIOS unpacks the game's LZ77 (SWI 0x11) into a buffer; then to the OBJ tiles */
        register const u8 *src asm("r0") = AT(rd32(e + 4));
        register u8 *dst asm("r1") = ICONBUF;
        asm volatile("swi 0x11" : "+r"(src), "+r"(dst) : : "r2", "r3", "memory");
        icon_chunk_loaded = -1;
        copy16(VRAM16(0x10000 + 32 * OBJ_PIC_TILE), ICONBUF, 2048);
        copy16(PAL_OB_MEM + 16 * 15, AT(rd32(e + 8)), 32);
        OAM16[99 * 4 + 0] = (y & 0xFF);
        OAM16[99 * 4 + 1] = (x & 0x1FF) | 3 << 14;                          /* 64 x 64 */
        OAM16[99 * 4 + 2] = OBJ_PIC_TILE | 0 << 10 | 15 << 12;
        return 1;
    }
    return 0;
}

static void load_icon_palettes(void) { if (have_data()) copy16(PAL_OB_MEM + 16 * 12, AT(PKF(104)), 96); }

/* ---------------------------------------------------------------- the summary */
static void summary(const u8 *m)
{
    static const char *const STAT[6] = { "HP", "ATTACK", "DEFENSE", "SP. ATK", "SP. DEF", "SPEED" };
    static const u8 STAT_AT[6] = { 0x58, 0x5A, 0x5C, 0x60, 0x62, 0x5E };     /* (max HP; HP itself is 0x56) */
    struct mon d; mon_read(m, &d);
    u32 page = 0;
    for (;;) {
        char line[64], *o;
        hide_menu_objs(); hide_people();
        frame_std(0, 0, 29, 19);
        o = mon_name(line, m); o = cat(o, "  /  "); species_name(o, d.species);
        draw_str(16, 8, line);
        o = cat(line, "Lv"); num(o, m[0x54]);
        draw_str(16, 24, line);
        draw_str(120, 24, page == 0 ? "INFO" : page == 1 ? "SKILLS" : "MOVES");
        draw_str(184, 24, "< >");
        if (page == 0) {
            if (!show_picture(d.species, d.shiny, 24, 56)) show_icon(0, d.species, 40, 72);
            o = cat(line, "OT/"); o = gname(o, m + 0x14, 7); o = cat(o, "  IDNo"); num(o, rd16(m + 4));
            draw_str(104, 56, line);
            o = cat(line, "Item: "); item_name(o, d.item); draw_str(104, 72, line);
            o = cat(line, "Nature: "); if (have_data()) gname(o, AT(PKF(92)) + 8 * d.nature, 8); else num(o, d.nature);
            draw_str(104, 88, line);
            if (have_data() && d.species < 412) {
                u32 ab = AT(PKF(84))[2 * d.species + (d.alt_ability && AT(PKF(84))[2 * d.species + 1] ? 1 : 0)];
                o = cat(line, "Ability: "); gname(o, AT(PKF(80)) + 13 * ab, 12); draw_str(104, 104, line);
            }
            if (d.shiny) draw_str(104, 120, "A shiny POK@MON!");
        } else if (page == 1) {
            o = cat(line, "HP\t\t"); o = num(o, rd16(m + 0x56)); o = cat(o, "/"); num(o, rd16(m + 0x58));
            draw_str(16, 44, line);
            for (u32 i = 1; i < 6; i++) { o = cat(line, STAT[i]); o = cat(o, "\t\t"); num(o, rd16(m + STAT_AT[i])); draw_str(16, 44 + 15 * i, line); }
            o = cat(line, "EXP. POINTS\t\t"); num(o, d.exp); draw_str(16, 134, line);
        } else {
            for (u32 i = 0; i < 4; i++) {
                if (!d.moves[i]) { draw_str(16, 48 + 24 * i, "-"); continue; }
                o = move_name(line, d.moves[i]);
                o = cat(o, "\t\t\tPP "); o = num(o, d.pp[i]);
                if (have_data() && d.moves[i] < 355) {
                    u32 base = AT(PKF(88))[d.moves[i]], up = (d.ppup >> (2 * i)) & 3, mx = base;
                    u32 fifth = (base * 205) >> 10;              /* (base / 5 for every base up to 255, without a divide) */
                    mx += fifth * up;
                    o = cat(o, "/"); num(o, mx);
                }
                draw_str(16, 48 + 24 * i, line);
            }
        }
        u32 p;
        do { wait_vblank(); p = pressed(); } while (!(p & (K_LEFT | K_RIGHT | K_A | K_B)));
        if (p & K_B) break;
        if (p & (K_RIGHT | K_A)) page = page == 2 ? 0 : page + 1;
        if (p & K_LEFT) page = page ? page - 1 : 2;
    }
    hide_menu_objs(); OAM16[99 * 4] = 0x200;
    text_off();
}

/* ---------------------------------------------------------------- the party screen */
static void party_row(const u8 *m, u32 y)
{
    char line[48], *o;
    mon_name(line, m); draw_str(54, y, line);
    o = cat(line, "Lv"); num(o, m[0x54]); draw_str(140, y, line);
    o = num(line, rd16(m + 0x56)); o = cat(o, "/"); num(o, rd16(m + 0x58)); draw_str(180, y, line);
}

static void draw_mon_list(const char *title, const u8 *mons, u32 n, u32 top)
{
    hide_menu_objs(); hide_people();
    frame_std(0, 0, 29, 19);
    draw_str(16, 8, title);
    if (n > 6) draw_str(168, 8, top ? "more above" : "more below");
    for (u32 i = top; i < n && i < top + 6; i++) party_row(mons + 100 * i, 32 + 20 * (i - top));
    /* the icons, a chunk at a time: each chunk unpacked once, however many of its icons are shown */
    u32 sp[6], left = 0;
    for (u32 i = top; i < n && i < top + 6; i++) { struct mon d; mon_read(mons + 100 * i, &d); sp[i - top] = d.species; if (d.species) left |= 1 << (i - top); }
    while (left) {
        int chunk = icon_chunk_loaded;
        u32 any = 0;
        for (u32 k = 0; k < 6; k++) if ((left >> k & 1) && (int)((sp[k] - 1) >> 4) == chunk) any = 1;
        for (u32 k = 0; k < 6; k++) {
            if (!(left >> k & 1)) continue;
            if (any && (int)((sp[k] - 1) >> 4) != chunk) continue;   /* (this chunk's icons first) */
            show_icon(k, sp[k], 18, 32 + 20 * k - 10);
            left &= ~(1u << k);
            if (!any) break;                                        /* (a new chunk: then its others) */
        }
    }
}

/* a list of Pokemon (100 bytes each) with icons; returns the one chosen, or -1 */
static int choose_mon(const char *title, const u8 *mons, u32 n, u32 sel)
{
    if (!n) return -1;
    load_icon_palettes();
    u32 top = sel >= 6 ? sel - 5 : 0, drawn_top = 0xFF;
    for (;;) {
        if (sel < top) top = sel;
        if (sel >= top + 6) top = sel - 5;
        if (top != drawn_top) { draw_mon_list(title, mons, n, top); drawn_top = top; }
        glyph(9, 32 + 20 * (sel - top), code_of('>'));
        u32 p;
        do { wait_vblank(); p = pressed(); } while (!(p & (K_UP | K_DOWN | K_A | K_B)));
        { u32 y = 32 + 20 * (sel - top);                 /* rub the cursor out */
          for (u32 cy = y >> 3; cy <= (y + 15) >> 3; cy++) { paper_cell(1, cy); paper_cell(2, cy); } }
        if (p & K_UP) sel = sel ? sel - 1 : n - 1;
        if (p & K_DOWN) sel = sel + 1 < n ? sel + 1 : 0;
        if (p & (K_A | K_B)) { hide_menu_objs(); text_off(); return (p & K_A) ? (int)sel : -1; }
    }
}

static void swap_mons(u8 *a, u8 *b) { for (u32 i = 0; i < 100; i++) { u8 t = a[i]; a[i] = b[i]; b[i] = t; } }

static void party_menu(void)
{
    u32 sel = 0;
    for (;;) {
        int i = choose_mon("Your POK@MON", PARTY, PARTY_COUNT, sel);
        if (i < 0) return;
        sel = i;
        static const char opts[3][48] = { "SUMMARY", "SWITCH", "CANCEL" };
        int c = choose("What will you do?", opts, 3);
        if (c == 0) summary(PARTY + 100 * i);
        else if (c == 1) {
            int j = choose_mon("Switch with which?", PARTY, PARTY_COUNT, i);
            if (j >= 0 && j != i) swap_mons(PARTY + 100 * i, PARTY + 100 * j);
        }
    }
}


/* ---------------------------------------------------------------- the PC (in memory: the build fills it) */
static void use_pc(void)
{
    say("You booted up the PC.\nThe POK@MON STORAGE SYSTEM opened.");
    for (;;) {
        static const char opts[3][48] = { "WITHDRAW POK@MON", "DEPOSIT POK@MON", "SEE YA!" };
        int c = choose("What would you like to do?", opts, 3);
        if (c == 0) {
            if (!box_count) { say("There are no POK@MON in the box."); continue; }
            if (PARTY_COUNT >= 6) { say("Your party is full!"); continue; }
            int i = choose_mon("Withdraw which POK@MON?", box, box_count, 0);
            if (i < 0) continue;
            memcpy(PARTY + 100 * PARTY_COUNT, box + 100 * i, 100); PARTY_COUNT++;
            for (u32 k = i; k + 1 < box_count; k++) memcpy(box + 100 * k, box + 100 * (k + 1), 100);
            box_count--;
        } else if (c == 1) {
            if (PARTY_COUNT <= 1) { say("That's your last POK@MON!"); continue; }
            if (box_count >= 30) { say("The box is full."); continue; }
            int i = choose_mon("Deposit which POK@MON?", PARTY, PARTY_COUNT, 0);
            if (i < 0) continue;
            memcpy(box + 100 * box_count, PARTY + 100 * i, 100); box_count++;
            for (u32 k = i; k + 1 < PARTY_COUNT; k++) memcpy(PARTY + 100 * k, PARTY + 100 * (k + 1), 100);
            PARTY_COUNT--;
        } else return;
    }
}

/* ---------------------------------------------------------------- the START menu */
static void start_menu(void)
{
    static const char opts[3][48] = { "POK@MON", "PC BOX", "EXIT" };
    for (;;) {
        int c = choose("Menu", opts, 3);
        if (c == 0) party_menu();
        else if (c == 1) {
            if (!box_count) say("There are no POK@MON in the box.\nThe PC downstairs is where to swap.");
            else choose_mon("In the PC", box, box_count, 0);
        }
        else return;
    }
}

static void heal(void)
{
    for (u32 i = 0; i < PARTY_COUNT; i++) {
        u8 *m = PARTY + 100 * i;
        m[0x56] = m[0x58]; m[0x57] = m[0x59];                    /* HP back to full */
        m[0x50] = m[0x51] = m[0x52] = m[0x53] = 0;              /* no status */
    }
    say("Your POK@MON are rested and ready.\nGood luck in the CABLE CLUB!");
}

/* ---------------------------------------------------------------- the Trade Center */
static u32 shown_state = 0xFF;

static void link_status(void)
{
    static const char *const words[] = {
        "Waiting for the other GBA...", "Shaking hands...", "Linked!", "Meeting the other player",
        "Walking to the table", "Seated", "Swapping teams", "Choosing",
        "Offered", "Trading", "Trading...", "The other game is saving",
        "Traded!", "Leaving the table", "No trade", "Back in the room",
        "In the room", "Walking out", "Leaving", "Link closed",
    };
    if (state == shown_state) return;
    shown_state = state;
    for (u32 x = 2; x < 28; x++) { paper_cell(x, 17); paper_cell(x, 18); }
    if (state < sizeof words / sizeof words[0]) draw_str(18, 136, words[state]);
}

static void ask_trade(void)        /* their Pokemon is known: show it, and ask the player */
{
    char a[48], b[48], *o;
    const u8 *theirs = game_party + 100 * partner_pick, *ours = PARTY + 100 * OUR_PICK;
    o = cat(a, "Theirs: "); o = mon_name(o, theirs); o = cat(o, " Lv"); num(o, theirs[0x54]);
    o = cat(b, "Yours:  "); o = mon_name(o, ours); o = cat(o, " Lv"); num(o, ours[0x54]);
    frame_std(0, 0, 29, 7);
    draw_str(16, 8, a); draw_str(16, 24, b); draw_str(16, 40, "Trade?  A: yes     B: no");
}

/* The link's transfers are answered in the serial interrupt (trade.c answers them in a loop; here the loop
 * also draws text, which takes longer than the gap between two transfers). The loop does the rest of
 * trade.c's work with interrupts off, so the two never meet halfway through. */
#define REG_IME REG16(0x04000208)
extern void lobby_irq_stub(void);
static volatile u32 l_in_flight, l_last_done, l_next_cycle, l_started_at;

extern void colo_irq(void); extern void colo_tick(void);
static PERSIST u32 colo_active;
#define IF_TIMER3 0x0040
#define TM3CNT_L REG16(0x0400010C)
#define TM3CNT_H REG16(0x0400010E)
void lobby_irq(void)
{
    u16 f = REG_IF & REG_IE;
    if ((f & IF_TIMER3) && colo_active) { REG_IF = IF_TIMER3; colo_tick(); }
    if ((f & IF_SERIAL) && colo_active) { REG_IF = IF_SERIAL; colo_irq(); }
    else if (f & IF_SERIAL) {
        int was = state >= ST_CONNECTED && hs_run != 0xFFFF;
        REG_IF = IF_SERIAL;
        l_in_flight = 0;
        on_transfer();
        l_last_done = now();
        if (!was && state >= ST_CONNECTED && hs_run != 0xFFFF)
            l_next_cycle = l_last_done + LINK_UP_WAIT;
    }
    if (f & ~IF_SERIAL) REG_IF = f & ~IF_SERIAL;
}

static void link_run(void)          /* trade.c's start(), with the player instead of the PC */
{
    u16 saved_ie = REG_IE;
    REG_IME = 0;
    RCNT = 0;
    SIOCNT = MULTI_MODE | BAUD_115200 | CNT_IRQ;
    REG_IF = IF_SERIAL;
    loaded = SLAVE_HS;
    SIOMLT_SEND = loaded;
    blob_ready = 1;
    last_vcount = VCOUNT & 0xFF;
    l_last_done = now(); l_next_cycle = l_last_done; l_in_flight = 0; l_started_at = 0;
    u32 asked = 0;
    *(volatile u32 *)0x03007FFC = (u32)lobby_irq_stub;
    REG_IE = IF_SERIAL;
    REG_IME = 1;
    held_prev = keys_now();
    while (state != ST_DONE) {
        REG_IME = 0;                                        /* -- trade.c's work, uninterrupted -- */
        now();                                              /* (keeps its clock going) */
        if (!role_known) {
            si_low_run = SIOCNT & CNT_SI ? 0 : si_low_run < SI_LOW_NEEDED ? si_low_run + 1 : si_low_run;
            is_master = si_low_run >= SI_LOW_NEEDED;
        }
        int linked = state >= ST_CONNECTED && hs_run != 0xFFFF;
        if (l_in_flight && now() - l_started_at > 2 * LINES_PER_FRAME) {
            l_in_flight = 0;
        } else if (is_master && !l_in_flight && !(SIOCNT & CNT_START) && now() - l_last_done >= GAP_AFTER_DONE) {
            int cycle_start = !linked || send_idx == 0;
            if (!cycle_start || (int)(now() - l_next_cycle) >= 0) {
                if (cycle_start)
                    l_next_cycle = now() + LINES_PER_FRAME;
                l_in_flight = 1; l_started_at = now();
                SIOCNT = MULTI_MODE | BAUD_115200 | CNT_IRQ | CNT_START;
            }
        }
        if (rw_need && send_idx == 0 && recv_idx == 0 && !l_in_flight) {
            rw_give_way = is_master;
            rw_plan_run(is_master ? 0 : 1);
        }
        if (close_pending && !qcount && !tx_on && state != ST_DONE) {
            if (!close_at) close_at = now() | 1;
            else if (now() - close_at > 10 * LINES_PER_FRAME) state = ST_DONE;
        }
        u32 p = pressed();
        int stop = state < ST_CONNECTED && (p & K_B);
        int want = (!is_master && have_partner_pick && !sent_yes && state == ST_CHOSEN) || master_wait_yes;
        int answered = 0;
        if (asked && !lobby_answer) {
            if (p & K_A) lobby_answer = 1;
            if (p & K_B) lobby_answer = 2;
            answered = lobby_answer != 0;
        }
        u32 show = state;
        REG_IME = 1;                                        /* -- the player's screen, interruptible -- */
        if (stop) break;
        if (show != shown_state) link_status();
        if (want && !asked && !lobby_answer) { ask_trade(); asked = 1; }
        if (answered) { frame_std(0, 0, 29, 3); draw_str(16, 8, lobby_answer == 1 ? "Trading!" : "Not this time."); }
    }
    REG_IME = 0;
    SIOCNT = 0;
    REG_IF = IF_SERIAL;
    REG_IE = saved_ie;
}

static void fresh_link_engines(void)   /* both link engines' variables as built; the team as it is now */
{
    memcpy(party_keep, PARTY, 600); party_count_keep = PARTY_COUNT;
    for (u32 i = 0; i < (u32)(__snap_end - __snap_start); i++) __snap_start[i] = SNAP[i];
    memcpy(PARTY, party_keep, 600); PARTY_COUNT = party_count_keep;
}

static const char *const MIX_WORDS[] = {
    "Waiting for the other GBA...", "Shaking hands...", "Linked!", "", "", "", "", "",
    "", "Back in the room", "", "", "Link closed",
};
static u32 mix_shown;
static void mix_status(u32 st)
{
    if (st == mix_shown) return;
    mix_shown = st;
    for (u32 x = 2; x < 28; x++) { paper_cell(x, 17); paper_cell(x, 18); }
    if (st < sizeof MIX_WORDS / sizeof MIX_WORDS[0]) draw_str(18, 136, MIX_WORDS[st]);
}

static void record_corner(void)
{
    say("This is the RECORD CORNER. Mix your\nrecords with a friend's RUBY or SAPPHIRE.");
    static const char opts[2][48] = { "Mix records", "Not now" };
    if (choose("Shall we mix records?", opts, 2) != 0) { say("Come back any time."); return; }
    fresh_link_engines();
    mix_shown = 0xFF;
    say_lines("On the other GBA, choose the RECORD\nCORNER.");
    u32 st = mix_lobby_run(pressed, mix_status);
    text_off();
    if (st < 2) { say("The link was never made.\nCome back any time."); return; }
    const u8 *r = mix_received();
    u32 bases = 0, first = 0xFF;
    for (u32 i = 0; i < 20; i++)
        if (r[0xA0 * i]) { if (first == 0xFF) first = i; bases++; }
    char msg[96], *o = cat(msg, "Records mixed! ");
    if (bases) {
        o = cat(o, "You saw ");
        for (u32 k = 0; k < 7 && r[0xA0 * first + 2 + k] != 0xFF; k++) { *o++ = '\x01'; *o++ = r[0xA0 * first + 2 + k]; }
        o = cat(o, "'s\nSECRET BASE and "); o = num(o, bases - 1); cat(o, bases == 2 ? " other." : " others.");
    } else cat(o, "\nThe other player had no SECRET BASES.");
    say(msg);
}

static void cable_club(void)
{
    say("Welcome to the CABLE CLUB! Trade with\na friend's RUBY or SAPPHIRE here.");
    char lines[6][48];
    party_lines(lines);
    int pick = choose("Which POK@MON will you offer?", lines, PARTY_COUNT);
    if (pick < 0) { say("Come back any time."); return; }
    fresh_link_engines();
    cur_pick = pick;
    shown_state = 0xFF;
    say_lines("On the other GBA, choose the TRADE CENTER.");
    link_run();
    clear_text();
    char msg[90], *o;
    if (traded) {
        o = cat(msg, "You received ");
        o = mon_name(o, PARTY + 100 * cur_pick);
        cat(o, "!\nTake good care of it.");
        say(msg);
    } else if (state < ST_CONNECTED) {
        say("The link was never made.\nCome back any time.");
    } else {
        say("No trade this time.\nCome back any time.");
    }
}

/* ---------------------------------------------------------------- the Colosseum
 * colosseum.c (built -DLOBBY, its own object) plays the battle's link; the game on the other GBA runs the
 * battle itself (it's always the battle's master: docs/BATTLE.md). The lobby shows it - the active
 * Pokemon, HP, the game's battle messages - and the player makes our side's choices. */
extern void colo_begin(void); extern u32 colo_step(void); extern void colo_end(void);
extern u32 colo_info(u32); extern const u8 *colo_game_player(void); extern u32 colo_choose(u32, u32, u32);
extern void (*colo_hook)(const u8 *, u32, u32); extern u32 colo_blob_store[];
#define COLO ((u8 *)colo_blob_store)
#define EVQ 48
static u8 evq[EVQ][88];
static volatile u32 ev_head, ev_tail;
static u8 foe_party[600];
static u32 field[4] = { 0xFF, 0xFF, 0xFF, 0xFF };   /* each battler's party slot */
static int mon_hp[2][6];                            /* [0] the game's side, [1] ours */
static u32 battle_dirty, msg_frames;
volatile u32 colo_asking, colo_st;       /* (read from outside too: the rehearsal watches them) */
static char msg_now[160];

static void colo_hook_fn(const u8 *b, u32 len, u32 kind)     /* (in the serial interrupt: copy, no more) */
{
    if (kind >= 1 && kind <= 3) { memcpy(foe_party + 200 * (kind - 1), b, len < 200 ? len : 200); return; }
    if (len < 9) return;
    u32 cmd = b[8];
    if (cmd != 5 && cmd != 6 && cmd != 10 && cmd != 16 && cmd != 24 && cmd != 55) return;
    u32 next = ev_head + 1 == EVQ ? 0 : ev_head + 1;
    if (next == ev_tail) return;                            /* (full: dropped) */
    memcpy(evq[ev_head], b, len < 88 ? len : 88);
    ev_head = next;
}

static void battle_idle(void) { REG_IME = 0; colo_step(); REG_IME = 1; }

static const u8 *bmon(u32 battler)                   /* the Pokemon a battler has out */
{
    u32 slot = field[battler];
    if (slot >= 6) return 0;
    return (battler & 1) ? COLO + 48 + 100 * slot : foe_party + 100 * slot;
}

static char *bname(char *o, u32 battler, int prefix)   /* a battler's nickname ("Foe ..." for theirs) */
{
    const u8 *m = bmon(battler);
    if (prefix && !(battler & 1)) o = cat(o, "Foe ");
    return m ? mon_name(o, m) : cat(o, "?");
}

/* the game's battle text: its strings, with their placeholders (the ones a link battle uses) */
static const u8 *bstring(u32 id)
{
    if (!have_data() || id < 12) return 0;
    const u8 *t = AT(PKF(116));
    u32 n = rd32(t), k = id - 12;
    if (k >= n) return 0;
    u32 off = rd32(t + 4 + 4 * k);
    return off ? AT(off) : 0;
}

static char *expand(char *o, char *end, const u8 *s, const u8 *hdr, const u8 *info, int depth);

static char *expand_buff(char *o, char *end, const u8 *b, const u8 *hdr, const u8 *info, int depth)
{
    for (u32 i = 0; i < 16 && b[i] != 0xFF && o < end - 24; i++) {
        if (b[i] != 0xFD) { if (!b[i]) *o++ = ' '; else { *o++ = '\x01'; *o++ = b[i]; } continue; }
        u32 t = b[++i];
        switch (t) {
        case 0: { const u8 *str = bstring(b[i + 1] | b[i + 2] << 8); if (str && depth < 2) o = expand(o, end, str, hdr, info, depth + 1); i += 2; break; }
        case 1: { u32 sz = b[i + 1], v = 0; for (u32 k = 0; k < sz && k < 4; k++) v |= b[i + 3 + k] << (8 * k); o = num(o, v); i += 2 + sz; break; }
        case 2: o = move_name(o, b[i + 1] | b[i + 2] << 8); i += 2; break;
        case 3: if (have_data()) o = gname(o, AT(PKF(120)) + 7 * b[i + 1], 7); i += 1; break;
        case 4: case 7: { u32 battler = b[i + 1], slot = b[i + 2];
            const u8 *m = (battler & 1) ? COLO + 48 + 100 * slot : foe_party + 100 * slot;
            if (t == 4 && !(battler & 1)) o = cat(o, "Foe ");
            if (slot < 6) o = mon_name(o, m); i += 2; break; }
        case 5: { const u8 *t2 = AT(PKF(116)); u32 n = rd32(t2); if (have_data() && b[i + 1] < 8) o = gname(o, AT(rd32(t2 + 4 + 4 * n + 4 * b[i + 1])), 12); i += 1; break; }
        case 6: o = species_name(o, b[i + 1] | b[i + 2] << 8); i += 2; break;
        case 9: if (have_data()) o = gname(o, AT(PKF(80)) + 13 * b[i + 1], 12); i += 1; break;
        case 10: o = item_name(o, b[i + 1] | b[i + 2] << 8); i += 2; break;
        default: i += 1;
        }
    }
    *o = 0;
    return o;
}

static char *expand(char *o, char *end, const u8 *s, const u8 *hdr, const u8 *info, int depth)
{
    u32 atk = hdr[2], def = hdr[3], active = hdr[1], eff = hdr[7], scr = info[7];
    for (; *s != 0xFF && o < end - 24; s++) {
        u32 c = *s;
        if (c == 0xFE || c == 0xFA || c == 0xFB) { *o++ = '\n'; continue; }
        if (c == 0xFC) { u32 code = *++s; if (code == 4) s += 3; else if (code >= 1 && code <= 8) s++; continue; }
        if (c != 0xFD) { if (!c) *o++ = ' '; else { *o++ = '\x01'; *o++ = c; } continue; }
        u32 t = *++s;
        switch (t) {
        case 0x00: o = expand_buff(o, end, info + 16, hdr, info, depth); break;
        case 0x01: o = expand_buff(o, end, info + 32, hdr, info, depth); break;
        case 0x2A: o = expand_buff(o, end, info + 48, hdr, info, depth); break;
        case 0x02: case 0x06: o = bname(o, 1, 0); break;
        case 0x03: case 0x07: o = bname(o, 0, 0); break;
        case 0x04: case 0x08: o = bname(o, 3, 0); break;
        case 0x05: case 0x09: o = bname(o, 2, 0); break;
        case 0x0A: case 0x0C: o = bname(o, atk, 1); break;
        case 0x0B: o = bname(o, atk ^ 2, 0); break;
        case 0x0D: o = bname(o, def, 1); break;
        case 0x0E: o = bname(o, eff, 1); break;
        case 0x0F: o = bname(o, active, 1); break;
        case 0x10: o = bname(o, scr, 1); break;
        case 0x11: o = move_name(o, rd16(info)); break;
        case 0x12: o = move_name(o, rd16(info + 2)); break;
        case 0x13: o = item_name(o, rd16(info + 4)); break;
        case 0x14: if (have_data()) o = gname(o, AT(PKF(80)) + 13 * info[6], 12); break;
        case 0x15: case 0x16: case 0x17: case 0x18: {
            u32 who = t == 0x15 ? atk : t == 0x16 ? def : t == 0x17 ? scr : eff;
            if (have_data() && who < 4) o = gname(o, AT(PKF(80)) + 13 * info[12 + who], 12); break; }
        case 0x1B: case 0x20: o = gname(o, COLO + 4, 7); break;                    /* us */
        case 0x1A: case 0x1D: case 0x1F: o = gname(o, colo_game_player() + 8, 7); break;   /* them */
        case 0x24: case 0x26: case 0x28: if (!(atk & 1)) o = cat(o, "Foe "); break;
        case 0x25: case 0x27: case 0x29: if (!(def & 1)) o = cat(o, "Foe "); break;
        default: break;
        }
    }
    *o = 0;
    return o;
}

static void battle_message(const u8 *b)              /* a PRINTSTRING: the game's words, as the game would say */
{
    const u8 *d = b + 8, *info = d + 4;
    u32 id = rd16(d + 2);
    char *o = msg_now, *end = msg_now + sizeof msg_now;
    if (id == 4) { o = bname(o, b[2], 1); o = cat(o, " used\n"); o = move_name(o, rd16(info)); cat(o, "!"); }
    else if (id == 1 || id == 3) { o = cat(o, (b[1] & 1) ? "Go! " : "Your foe sent out "); o = bname(o, b[1], 0); cat(o, "!"); }
    else if (id == 2) { o = bname(o, b[1], 1); cat(o, ", come back!"); }
    else if (id == 0) { o = gname(o, colo_game_player() + 8, 7); cat(o, " would like to battle!"); }
    else if (id < 12) { msg_now[0] = 0; return; }
    else { const u8 *str = bstring(id); if (!str) { msg_now[0] = 0; return; } expand(o, end, str, b, info, 0); }
    msg_frames = 40;
}

static void hp_bar(u32 x, u32 y, int hp, int max)   /* 48 pixels: green, yellow or red */
{
    if (max <= 0) max = 1;
    u32 w = 0; int h = hp < 0 ? 0 : hp;
    for (u32 k = 0; k < 48; k++) if ((int)(k * max) < h * 48) w = k + 1;
    u32 colour = w > 24 ? 2 : w > 9 ? 3 : 4;         /* (text palette 15: 2, 3, 4 - see below) */
    for (u32 py = y; py < y + 3; py++)
        for (u32 px = x; px < x + 48; px++) {
            volatile u16 *t = CANVAS_PX(CANVAS + (py >> 3) * 30 + (px >> 3)) + (py & 7) * 2 + ((px & 7) >> 2);
            u32 sh = (px & 3) * 4, v = px < x + w ? colour : SHADOW;
            *t = (*t & ~(15 << sh)) | v << sh;
        }
}

static void battle_box(u32 battler, u32 x0, u32 y0, u32 x1)
{
    const u8 *m = bmon(battler);
    if (!m) return;
    u32 ours = battler & 1;
    frame_std(x0, y0, x1, y0 + 4);
    char line[48], *o = bname(line, battler, 0);
    draw_str(8 * x0 + 8, 8 * y0 + 8, line);
    o = cat(line, "Lv"); num(o, m[0x54]);
    draw_str(8 * x0 + 84, 8 * y0 + 8, line);
    int hp = mon_hp[ours][field[battler]], mx = rd16(m + 0x58);
    draw_str(8 * x0 + 8, 8 * y0 + 22, "HP");
    hp_bar(8 * x0 + 24, 8 * y0 + 27, hp, mx);
    if (ours) { o = num(line, hp < 0 ? 0 : hp); o = cat(o, "/"); num(o, mx); draw_str(8 * x0 + 76, 8 * y0 + 22, line); }
}

static void battle_icon(u32 slot, u32 battler, int x, int y, int big)   /* an icon (big: twice the size, affine) */
{
    const u8 *m = bmon(battler);
    OAM16[(100 + slot) * 4] = 0x200;
    if (!m || mon_hp[battler & 1][field[battler]] <= 0) return;
    struct mon d; mon_read(m, &d);
    show_icon(slot, d.species, x, y);
    OAM16[(100 + slot) * 4 + 2] |= 1 << 10;                            /* behind the windows */
    if (!big) return;
    OAM16[(100 + slot) * 4 + 0] = (y & 0xFF) | 0x300;                  /* affine, double-size */
    OAM16[(100 + slot) * 4 + 1] = (x & 0x1FF) | 2 << 14 | 0 << 9;       /* matrix 0 */
}

static void draw_battle(void)
{
    hide_people(); hide_menu_objs();
    text_off();
    load_icon_palettes();
    u32 dbl = colo_info(2);
    if (!dbl) {                                         /* theirs above, ours below, as the game has it */
        battle_box(0, 0, 0, 14); battle_box(1, 15, 6, 29);
        battle_icon(0, 0, 164, 0, 1); battle_icon(2, 1, 28, 44, 1);
    } else {                                            /* two a side: theirs in a row on top, ours under */
        battle_box(0, 0, 0, 14); battle_box(2, 15, 0, 29);
        battle_box(1, 0, 9, 14); battle_box(3, 15, 9, 29);
        battle_icon(0, 0, 152, 40, 0); battle_icon(1, 2, 192, 40, 0);
        battle_icon(2, 1, 24, 40, 0); battle_icon(3, 3, 64, 40, 0);
    }
    if (msg_now[0]) say_lines(msg_now);
}

static void battle_event(const u8 *b)
{
    u32 battler = b[1], cmd = b[8], side = battler & 1;
    const u8 *d = b + 8;
    switch (cmd) {
    case 5: field[battler] = d[1] < 6 ? d[1] : field[battler]; break;
    case 6: break;
    case 10: if (field[battler] < 6) {
        mon_hp[side][field[battler]] = 0;
        if (side) { u8 *w = COLO + 48 + 100 * field[battler]; w[0x56] = w[0x57] = 0; }
        } break;
    case 16: battle_message(b); break;
    case 24: if (field[battler] < 6) {
        int dmg = (short)rd16(d + 2), *hp = &mon_hp[side][field[battler]];
        const u8 *m = bmon(battler);
        *hp = dmg == 0x7FFF ? 0 : *hp - dmg;
        if (*hp < 0) *hp = 0;
        if (m && *hp > (int)rd16(m + 0x58)) *hp = rd16(m + 0x58);
        if (side) { u8 *w = COLO + 48 + 100 * field[battler]; w[0x56] = *hp; w[0x57] = *hp >> 8; }
        break; }
    }
    battle_dirty = 1;
}

static void battle_choice_ask(u32 side);
static void battle_choice(u32 side)                 /* our battler (1 or 3) must choose: ask the player */
{
    colo_asking = 1 + ((colo_info(7) >> (8 * side)) & 0xFF);
    battle_choice_ask(side);
    colo_asking = 0;
    hide_menu_objs(); text_off();
}
static void battle_choice_ask(u32 side)
{
    u32 kind = (colo_info(7) >> (8 * side)) & 0xFF, battler = side ? 3 : 1, dbl = colo_info(2);
    if (kind == 0) {
        static const char opts[2][48] = { "FIGHT", "POK@MON" };
        char title[48], *o = cat(title, "What will "); o = bname(o, battler, 0); cat(o, " do?");
        for (;;) {
            menu_row = 11; int c = choose(title, opts, 2); menu_row = 0;
            if (c == 0) { colo_choose(side, 0, 0); return; }
            if (c == 1) {
                u32 can = 0;
                for (u32 i = 0; i < COLO[0]; i++) if (mon_hp[1][i] > 0 && field[1] != i && field[3] != i) can = 1;
                if (!can) { say("There's no one to switch in!"); continue; }
                colo_choose(side, 2, 0); return;
            }
        }
    }
    if (kind == 1) {
        const u8 *m = bmon(battler);
        struct mon d; mon_read(m, &d);
        u32 ok = (colo_info(8) >> (8 * side)) & 0xFF;
        char lines[4][48];
        u32 n = 0;
        for (u32 i = 0; i < 4; i++) {
            char *o = lines[i];
            if (!d.moves[i]) { cat(o, "-"); continue; }
            o = move_name(o, d.moves[i]); o = cat(o, "\t\t\tPP "); num(o, d.pp[i]);
            n = i + 1;
        }
        for (;;) {
            menu_row = 15 - 2 * (n ? n : 1); int c = choose("Which move?", lines, n ? n : 1); menu_row = 0;
            if (c < 0) c = 0;
            if (!(ok >> c & 1)) { say("There's no PP left for this move!"); continue; }
            u32 target = battler ^ 1;                           /* the foe opposite */
            if (dbl) {
                u32 alive0 = field[0] < 6 && mon_hp[0][field[0]] > 0, alive2 = field[2] < 6 && mon_hp[0][field[2]] > 0;
                if (alive0 && alive2) {
                    char t[2][48]; bname(t[0], 0, 1); bname(t[1], 2, 1);
                    menu_row = 11; target = choose("Which foe?", t, 2) == 1 ? 2 : 0; menu_row = 0;
                } else target = alive2 ? 2 : 0;
            }
            colo_choose(side, c, target); return;
        }
    }
    if (kind == 2) {
        for (;;) {
            u32 first = 0;                                     /* the cursor on one that can go in */
            for (u32 i = 0; i < COLO[0]; i++)
                if (mon_hp[1][i] > 0 && field[1] != i && field[3] != i) { first = i; break; }
            int c = choose_mon("Choose a POK@MON.", COLO + 48, COLO[0], first);
            if (c < 0) continue;
            if (mon_hp[1][c] <= 0) { say("There's no will to battle!"); continue; }
            if (field[1] == (u32)c || field[3] == (u32)c) { say("It's already in battle!"); continue; }
            colo_choose(side, c, 0); return;
        }
    }
}

static void colosseum(void)
{
    say("This is the COLOSSEUM. Battle with a\nfriend's RUBY or SAPPHIRE.");
    static const char opts[2][48] = { "Battle", "Not now" };
    if (choose("Would you like to battle?", opts, 2) != 0) { say("Come back any time."); return; }
    heal();
    fresh_link_engines();
    COLO[0] = PARTY_COUNT;                                   /* today's team, healed */
    memcpy(COLO + 48, PARTY, 600);
    for (u32 i = 0; i < 6; i++) { mon_hp[1][i] = rd16(COLO + 48 + 100 * i + 0x56); mon_hp[0][i] = 0; field[i & 3] = 0xFF; }
    ev_head = ev_tail = 0; msg_now[0] = 0; battle_dirty = 0;
    colo_hook = colo_hook_fn;
    say_lines("On the other GBA, choose SINGLE or\nDOUBLE BATTLE.");
    /* the link: answered in the interrupt; colo_step in our loops (idle_fn, inside wait_vblank too) */
    u16 saved_ie = REG_IE, saved_pal[3], saved_disp = DISPCNT, saved_back = PAL_BG_MEM[0];
    for (u32 i = 0; i < 3; i++) saved_pal[i] = PAL_BG_MEM[16 * 15 + 2 + i];
    PAL_BG_MEM[16 * 15 + 2] = 0x1B0E; PAL_BG_MEM[16 * 15 + 3] = 0x033F; PAL_BG_MEM[16 * 15 + 4] = 0x0C7F;
    REG_IME = 0;
    colo_begin();
    colo_active = 1;
    *(volatile u32 *)0x03007FFC = (u32)lobby_irq_stub;
    TM3CNT_H = 0; TM3CNT_L = (u16)(65536 - 13 * 1232); TM3CNT_H = 0x00C0;    /* every 13 lines, interrupting */
    REG_IE = IF_SERIAL | IF_TIMER3;
    REG_IME = 1;
    OAM16[3] = 0x80; OAM16[7] = 0; OAM16[11] = 0; OAM16[15] = 0x80;      /* affine matrix 0: half steps */
    idle_fn = battle_idle;
    held_prev = keys_now();
    u32 teams_seen = 0, st;
    while ((st = colo_info(0)) != 13) {                      /* (13: ST_DONE) */
        wait_vblank();
        if (st < 2 && (pressed() & K_B)) break;
        if (st >= 8 && !teams_seen) {                        /* the battle begins: HP from the game's party */
            for (u32 i = 0; i < 6; i++) mon_hp[0][i] = rd16(foe_party + 100 * i + 0x56);
            field[0] = field[1] = 0; field[2] = field[3] = colo_info(2) ? 1 : 0xFF;   /* the leads (the intro sends them out) */
            teams_seen = 1; battle_dirty = 1;
        }
        colo_st = st;
        if (msg_frames) msg_frames--;
        while (!msg_frames && ev_tail != ev_head) {         /* (a message stays up a moment before the next) */
            battle_event(evq[ev_tail]); ev_tail = ev_tail + 1 == EVQ ? 0 : ev_tail + 1;
        }
        if (st >= 8 && st <= 9 && battle_dirty) {
            DISPCNT = saved_disp & ~0x0E00;                 /* the battle: the room hidden, a pale ground */
            PAL_BG_MEM[0] = 0x6F7B;
            draw_battle(); battle_dirty = 0;
        }
        if (st > 9 && (DISPCNT & 0x0E00) != (saved_disp & 0x0E00)) {
            for (u32 i = 0; i < 4; i++) OAM16[(100 + i) * 4] = 0x200;
            text_off(); DISPCNT = saved_disp; PAL_BG_MEM[0] = saved_back;
        }
        u32 pend = colo_info(6);
        if (st == 8 && pend && ev_tail == ev_head && !msg_frames) {
            for (u32 side = 0; side < 2; side++) if (pend >> side & 1) { battle_choice(side); battle_dirty = 1; }
        }
    }
    idle_fn = 0;
    REG_IME = 0;
    TM3CNT_H = 0;
    colo_end();
    colo_active = 0;
    REG_IE = saved_ie;
    for (u32 i = 0; i < 3; i++) PAL_BG_MEM[16 * 15 + 2 + i] = saved_pal[i];
    DISPCNT = saved_disp; PAL_BG_MEM[0] = saved_back;
    hide_menu_objs();
    text_off();
    while (ev_tail != ev_head) { battle_event(evq[ev_tail]); ev_tail = ev_tail + 1 == EVQ ? 0 : ev_tail + 1; }
    if (!teams_seen) { say(colo_info(0) < 2 ? "The link was never made.\nCome back any time." : "No battle this time.\nCome back any time."); return; }
    /* the outcome as the game's battle engine sends it: from its own side (1 it won, 2 it lost, 3 a draw) */
    u32 outcome = colo_info(3);
    say(outcome == 2 ? "You won the battle!\nYour POK@MON are heroes." :
        outcome == 1 ? "You lost the battle...\nThe nurse downstairs can help." :
        outcome == 3 ? "The battle was a draw!\nWell matched." : "The battle is over.\nCome back any time.");
}

/* ---------------------------------------------------------------- walking about */
static void sealed_doors(void)
{
    say("The doors won't open! This POK@MON\nCENTER is your whole world now.");
    face = FACE_UP;
    if (!blocked(px, py - 1)) { step_draw(px, py, px, py - 1); py--; }
    draw_people();
}

static void chat(void)
{
    static const char *const lines[] = {
        "The CABLE CLUB is upstairs. The TRADE\nCENTER is the middle counter.",
        "I'd love to go outside, but the\ndoors won't budge.",
        "Have you traded today? It's the best\nway to fill your POK@DEX.",
    };
    say(lines[frame_no & 1 ? 0 : (frame_no & 2 ? 1 : 2)]);
}

static void interact(void)
{
    int dx = face == FACE_LEFT ? -1 : face == FACE_RIGHT ? 1 : 0, dy = face == FACE_UP ? -1 : face == FACE_DOWN ? 1 : 0;
    u32 fx = px + dx, fy = py + dy;
    const struct person *who = person_at(fx, fy);
    if (!who && (cell(fx, fy) & COUNTER)) who = person_at(fx + dx, fy + dy);   /* across a counter */
    if (!who && (cell(fx, fy) & PCELL)) { use_pc(); return; }
    if (!who) return;
    switch (who->role) {
    case ROLE_NURSE: heal(); break;
    case ROLE_TRADE: cable_club(); break;
    case ROLE_CLERK: say("I'm sorry, this room isn't open in\nthe lobby yet."); break;
    case ROLE_CHAT: chat(); break;
    case ROLE_RECORD: record_corner(); break;
    case ROLE_COLO: colosseum(); break;
    case ROLE_CLUB: {                               /* (the lobby's own room: one clerk for every room) */
        static const char rooms[3][48] = { "TRADE CENTER", "RECORD CORNER", "COLOSSEUM" };
        int r = choose("Which room would you like?", rooms, 3);
        if (r == 0) cable_club(); else if (r == 1) record_corner(); else if (r == 2) colosseum();
        break;
    }
    }
}

static void after_step(void)
{
    const struct warp *w = (const struct warp *)AT(M()->warps);
    for (u32 i = 0; i < M()->nwarps; i++)
        if (w[i].x == px && w[i].y == py) {
            px = w[i].to_x; py = w[i].to_y; face = w[i].face;
            show_map(w[i].to_map);
            return;
        }
    if (cell(px, py) & DOOR) sealed_doors();
}

__attribute__((noreturn)) void lobby_main(void)
{
    for (u32 i = 0; i < (u32)(__snap_end - __snap_start); i++) SNAP[i] = __snap_start[i];
    REG_IE = 0;
    { const u8 *b = AT(PKF(112)); box_count = rd32(b); if (box_count > 30) box_count = 0;
      memcpy(box, b + 4, 100 * box_count); }
    setup_screen();
    say(PK->nmaps > 1 ? "Welcome! Our CABLE CLUB is upstairs.\nTalk with A. START shows your team."
                             : "Welcome! The CABLE CLUB is on the\nright. Talk: A. Your team: START.");
    for (;;) {
        wait_vblank();
        u32 p = pressed(), k = keys_now();
        if (p & K_A) { interact(); draw_people(); continue; }
        if (p & K_START) { start_menu(); draw_people(); continue; }
        int dx = 0, dy = 0;
        if (k & K_UP) { dy = -1; face = FACE_UP; }
        else if (k & K_DOWN) { dy = 1; face = FACE_DOWN; }
        else if (k & K_LEFT) { dx = -1; face = FACE_LEFT; }
        else if (k & K_RIGHT) { dx = 1; face = FACE_RIGHT; }
        draw_people();
        if (!dx && !dy) continue;
        u32 nx = px + dx, ny = py + dy;
        if (blocked(nx, ny)) continue;
        step_draw(px, py, nx, ny);
        px = nx; py = ny;
        draw_people();
        after_step();
    }
}
