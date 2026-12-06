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
static const u8 *player_name(void) { return (const u8 *)blob_words + 4; }   /* (the trade's trainer: ours) */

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
/* a person's role byte: the role (bits 0-2), which visitor's lines (3-5), the way they face (6-7: down,
 * up, left, right) */
#define ROLE(p) ((p)->role & 7)
static u8 npc_face[32];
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
/* the storm outside: now and then a flash of lightning (the whole screen brightened, BLDCNT/BLDY, twice) */
#define BLDCNT REG16(0x04000050)
#define BLDY   REG16(0x04000054)
#define BLDALPHA REG16(0x04000052)
static PERSIST u32 storm_seed = 0x5EED, storm_wait = 400, storm_t, storm_on;
/* the storm's story (kept through the link rooms): its clock in frames, which of its turns have come
 * (1 the power cut, 2 the lights back and the storm easing, 4 the storm passed), and what's happened since */
static PERSIST u32 story_t, story_done, power_out, candles_lit, room_view, dark_on;
#define STORY_CUT    (3 * 3600)                     /* (3 minutes in: the power goes) */
#define STORY_EASE   (7 * 3600)                     /* (7: it comes back, and the storm eases) */
#define STORY_PASSED (10 * 3600)                    /* (10: it has passed) */
/* the power cut: everything but the text darkened (BLDY); the candles are semi-transparent sprites,
 * blended at full strength (BLDALPHA 16:0) and so not darkened */
static void dark_base(void)
{
    u32 want = power_out && room_view;
    if (want) { BLDCNT = 0x2EFE; BLDALPHA = 0x0010; BLDY = 8; }
    else if (dark_on) { BLDCNT = 0; BLDY = 0; }
    dark_on = want;
}
static void storm(void)
{
    story_t++;
    if (!storm_on || idle_fn) { if (storm_t) { storm_t = 0; dark_on = 1; dark_base(); } return; }
    if (storm_t == 0) {
        if (dark_on != (power_out && room_view)) dark_base();
        if (--storm_wait) return;
        storm_seed = storm_seed * 1103515245 + 12345;
        storm_wait = ((story_done & 2) ? 1400 : 500) + ((storm_seed >> 16) & 1023);   /* 8 to 25 seconds; rarer as it eases */
        storm_t = 1;
    }
    static const u8 flash[] = { 0, 12, 14, 6, 0, 0, 16, 16, 14, 12, 10, 8, 7, 6, 5, 4, 3, 2, 1, 0 };
    BLDCNT = 0x00BF; BLDY = flash[storm_t];
    if (++storm_t >= sizeof flash) { storm_t = 0; dark_on = 1; dark_base(); }
}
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
    storm();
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

static u32 ink_c = INK, shade_c = SHADOW;   /* the colours glyphs are drawn in (the text palette's) */
static u32 small_font;                      /* 1: the game's small font (font 4: the party screen's) */
static void glyph(u32 x, u32 y, u32 code)   /* draw one glyph with its top left at pixel (x, y) */
{
    const u8 *g = AT(PKF(small_font ? 136 : 48)) + 32 * code;
    for (u32 row = 0; row < 16; row++) {
        u32 bits = g[2 * row] | g[2 * row + 1] << 8, py = y + row;
        if (!bits) continue;
        for (u32 col = 0; col < 8; col++) {
            u32 v = bits >> (2 * col) & 3, px = x + col;
            if (!v || px >= 240 || py >= 160) continue;
            volatile u16 *t = CANVAS_PX(CANVAS + (py >> 3) * 30 + (px >> 3)) + (py & 7) * 2 + ((px & 7) >> 2);
            u32 sh = (px & 3) * 4;
            *t = (*t & ~(15 << sh)) | (v == 1 ? ink_c : shade_c) << sh;
        }
    }
}

static u32 width_of(u32 code) { return AT(PKF(small_font ? 140 : 52))[code]; }

/* the summary screen's text colours (its sSummaryScreenTextColors: an id to a colour and a shadow, in
 * palette 13); id 1 puts back the window's own (15 on 10) */
static int have_data(void);
static void text_colour(u32 id)
{
    if (id == 1 || !have_data() || !PKF(152)) { ink_c = 15; shade_c = 10; return; }
    const u8 *t = AT(PKF(152));
    for (u32 i = 0; i < 8; i++)
        if (t[4 * i] == id || t[4 * i] == 0xFF) { ink_c = t[4 * i + 1]; shade_c = t[4 * i + 3]; return; }
}

static void draw_str(u32 x0, u32 y, const char *s)
{
    u32 x = x0;
    for (; *s; s++) {
        u32 c;
        if (*s == '\n') { x = x0; y += 16; continue; }
        if (*s == '\t') { u32 t = 48; while (x0 + t <= x) t += 48; x = x0 + t; continue; }   /* (no divide) */
        if (*s == '\x02') { if (!*++s) break; x = x0 + (u8)*s; continue; }   /* (the game's CLEAR_TO) */
        if (*s == '\x03') { if (!*++s) break; x += (u8)*s; continue; }        /* (its CLEAR and SKIP) */
        if (*s == '\x04') { if (!*++s) break; text_colour((u8)*s); continue; }  /* (the summary's colours) */
        if (*s == '\x01') { c = (u8)*++s; if (!*s) break; }
        else c = code_of(*s);
        glyph(x, y, c);
        x += width_of(c);
    }
}

static u32 str_width(const char *s)             /* a line's width in pixels (to its end or a new line) */
{
    u32 x = 0;
    for (; *s && *s != '\n' && *s != '\f'; s++) {
        if (*s == '\x02') { if (!*++s) break; x = (u8)*s; continue; }
        if (*s == '\x03') { if (!*++s) break; x += (u8)*s; continue; }
        if (*s == '\x04') { if (!*++s) break; continue; }
        u32 c = *s == '\x01' ? (u8)*++s : code_of(*s);
        if (!*s) break;
        x += width_of(c);
    }
    return x;
}

static void pixel(u32 px, u32 py, u32 colour)  /* one pixel of the text layer's canvas */
{
    if (px >= 240 || py >= 160) return;
    volatile u16 *t = CANVAS_PX(CANVAS + (py >> 3) * 30 + (px >> 3)) + (py & 7) * 2 + ((px & 7) >> 2);
    u32 sh = (px & 3) * 4;
    *t = (*t & ~(15 << sh)) | colour << sh;
}

#define RED 2                                   /* (the game's text palette: 2 is its red) */
static void rect(u32 x0, u32 y0, u32 x1, u32 y1, u32 colour)   /* the game's menu cursor: a red outline */
{
    for (u32 x = x0; x <= x1; x++) { pixel(x, y0, colour); pixel(x, y1, colour); }
    for (u32 y = y0; y <= y1; y++) { pixel(x0, y, colour); pixel(x1, y, colour); }
}

/* The game's menu cursor is a sprite (a red outline drawn over the window, its frame too): two 64 x 32
 * sprites (OAM 0, 1), their tiles drawn here (OBJ tiles 960-1023, palette 11: 1 red) */
#define CURSOR_TILE 960
static void cursor_box(u32 x0, u32 y0, u32 x1, u32 y1)
{
    volatile u16 *t = VRAM16(0x10000 + 32 * CURSOR_TILE);
    for (u32 i = 0; i < 64 * 16; i++) t[i] = 0;
    PAL_OB_MEM[16 * 11 + 1] = 0x2D9F;                    /* (the game's cursor red) */
    u32 w = x1 - x0 + 1, h = y1 - y0 + 1;
    if (w > 128) w = 128;
    if (h > 32) h = 32;
    for (u32 y = 0; y < h; y++)
        for (u32 x = 0; x < w; x++) {
            if (y && y + 1 < h && x && x + 1 < w) continue;
            if ((!y || y + 1 == h) && (!x || x + 1 == w)) continue;      /* (its corners rounded off) */
            u32 k = x >> 6, lx = x & 63, tile = k * 32 + (y >> 3) * 8 + (lx >> 3);
            volatile u16 *px = t + 16 * tile + (y & 7) * 2 + ((lx & 7) >> 2);
            *px |= 1 << ((lx & 3) * 4);
        }
    for (u32 k = 0; k < 2; k++) {
        u32 slot = k;                    /* (first in OAM: a sprite earlier in OAM but further back would show through) */
        OAM16[slot * 4 + 0] = (k * 64 < w ? (y0 & 0xFF) : 0x200) | 1 << 14;       /* wide */
        OAM16[slot * 4 + 1] = ((x0 + 64 * k) & 0x1FF) | 3 << 14;                  /* 64 x 32 */
        OAM16[slot * 4 + 2] = (CURSOR_TILE + 32 * k) | 0 << 10 | 11 << 12;
    }
}
static void cursor_off(void) { OAM16[0] = 0x200; OAM16[4] = 0x200; }

/* the red arrow at the end of a box that waits for A: the game's own (text.c DrawDownArrow), right after the
 * text, bobbing through its four frames every 6 frames; a plain one without the ROM */
static int have_data(void);
static void more_arrow_frame(u32 x, u32 y, u32 f)
{
    if (!have_data() || !PKF(148)) {
        for (u32 r = 0; r < 4; r++) for (u32 c = r; c < 7 - r; c++) pixel(x + c, y + 6 + r, RED);
        return;
    }
    const u8 *t = AT(PKF(148)) + 64 * (f & 3);
    for (u32 row = 0; row < 16; row++)
        for (u32 col = 0; col < 8; col++) {
            u32 v = (t[32 * (row >> 3) + 4 * (row & 7) + (col >> 1)] >> (4 * (col & 1))) & 15;
            pixel(x + col, y + row, v ? v : PAPER);
        }
}
static void wait_a_arrow(u32 x, u32 y)
{
    for (u32 wait = 0, frame = 0;; ) {
        if (!wait) more_arrow_frame(x, y, frame++);
        if (++wait == 6) wait = 0;
        wait_vblank();
        if (pressed() & (K_A | K_B)) return;
    }
}

static void say_lines(const char *s) { frame_dlg(); draw_str(16, 120, s); }
static void wait_a(void);

/* A message in the dialogue box as the game shows it: two lines at a time, scrolling a line at a time
 * ('\n'), a fresh box at '\f', and the red arrow while it waits for A. With `last_waits` 0 the last two
 * lines stay up (for a question). */
static void say_pages(const char *s, int last_waits)
{
    const char *line[12];
    while (*s) {
        u32 n = 0;
        line[n++] = s;
        while (*s && *s != '\f') { if (*s == '\n' && n < 12) line[n++] = s + 1; s++; }
        int more_boxes = *s == '\f';
        if (*s) s++;
        for (u32 i = 0; i < n; i += (i + 2 < n) ? 1 : 2) {
            char two[160], *o = two;
            for (u32 k = i; k < i + 2 && k < n; k++) {
                const char *q = line[k];
                while (*q && *q != '\n' && *q != '\f' && o < two + 150) { if (*q == '\x01' || *q == '\x02' || *q == '\x03') *o++ = *q++; *o++ = *q++; }
                if (k + 1 < i + 2 && k + 1 < n) *o++ = '\n';
            }
            *o = 0;
            say_lines(two);
            u32 last = i + 2 >= n;
            if (!last || more_boxes) {                 /* (more to come: the arrow) */
                u32 k = (i + 1 < n) ? i + 1 : i;
                wait_a_arrow(16 + str_width(line[k]), 120 + 16 * (k - i));
            } else if (last_waits) wait_a();            /* (the last box: the game waits without one) */
            if (last) break;
        }
    }
}

static void wait_a(void)
{
    for (;;) { wait_vblank(); u32 p = pressed(); if (p & (K_A | K_B)) break; }
}

static void say(const char *s) { say_lines(s); wait_a(); text_off(); }

/* ---------------------------------------------------------------- the game's own words
 * From the owner's ROM (lobby_pack.py GAME_TEXT, in this order). Without them (the lobby's own look) the
 * lobby says its own lines instead. */
enum { T_NURSE_WELCOME, T_NURSE_OKAY, T_NURSE_THANKS, T_NURSE_BYE, T_COLO_WELCOME, T_TRADE_WELCOME,
       T_RECORD_WELCOME, T_PLEASE_WAIT, T_PLEASE_ENTER, T_COME_AGAIN, T_LINK_ERROR, T_TRADE_TWO, T_DOUBLE_TWO,
       T_YES, T_NO, T_POKEMON, T_EXIT, T_CHOOSE_POKE, T_DO_WHAT, T_SUMMARY, T_SWITCH, T_CANCEL, T_PC_SOMEONES,
       T_PC_OPENED, T_WITHDRAW, T_DEPOSIT, T_SEE_YA, T_WITHDRAW_HELP, T_DEPOSIT_HELP, T_SEE_YA_HELP, T_ONLY_ONE,
       T_PARTY_FULL, T_BOX_FULL, T_WHAT_DO, T_BATTLE_WHAT_WILL, T_BATTLE_OPTIONS, T_BATTLE_PP, T_TYPE, T_LAST_POKE };
static int have_data(void);
static char *cat(char *o, const char *s);
static const u8 *gtext(u32 id)
{
    if (!have_data() || !PKF(124)) return 0;
    const u8 *t = AT(PKF(124));
    return id < rd32(t) ? AT(rd32(t + 4 + 4 * id)) : 0;
}

static const u8 *player_name(void);
/* a game string in the lobby's form: '\n' a new line (or a scroll), '\f' a new box, "\x02" n the game's
 * CLEAR_TO, "\x03" n its CLEAR; {PLAYER} and {STR_VAR_1} filled in; colours and pauses left out */
static char *gconv(char *o, char *end, const u8 *s, const char *var)
{
    static const u8 FC_ARGS[25] = { 0, 1, 1, 1, 3, 1, 1, 0, 1, 0, 0, 2, 1, 1, 1, 0, 2, 1, 1, 1, 1, 0, 0, 0, 0 };
    for (; *s != 0xFF && o < end - 3; s++) {
        u32 c = *s;
        if (c == 0xFE || c == 0xFA) { *o++ = '\n'; continue; }
        if (c == 0xFB) { *o++ = '\f'; continue; }
        if (c == 0xFC) {
            u32 k = *++s;
            if ((k == 0x13 || k == 0x11 || k == 0x12) && s[1]) { *o++ = k == 0x13 ? '\x02' : '\x03'; *o++ = s[1]; }
            s += k < 25 ? FC_ARGS[k] : 0;
            continue;
        }
        if (c == 0xFD) {
            u32 k = *++s;
            const u8 *n = k == 1 ? player_name() : 0;
            if (n) for (u32 i = 0; i < 7 && n[i] != 0xFF && o < end - 3; i++) {
                if (n[i]) { *o++ = '\x01'; *o++ = n[i]; } else *o++ = ' ';
            }
            if (k != 1 && var) while (*var && o < end - 3) *o++ = *var++;   /* (STR_VAR_1; in battle text, the Pokemon) */
            continue;
        }
        if (!c) { *o++ = ' '; continue; }
        *o++ = '\x01'; *o++ = c;
    }
    *o = 0;
    return o;
}

static char *gword_n(char *o, u32 n, u32 id, const char *fallback)   /* the game's words, or ours, in n bytes */
{
    const u8 *g = gtext(id);
    if (g) return gconv(o, o + n - 1, g, 0);
    return cat(o, fallback);
}
static char *gword(char *o, u32 id, const char *fallback) { return gword_n(o, 48, id, fallback); }

/* a script menu (script_menu.c DrawMultichoiceMenu): its window at (left, top), as wide as its widest
 * choice, the choices a line apart, the red outline on one. Returns the choice, or -1 for B */
static int multichoice(u32 left, u32 top, const char items[][48], u32 n)
{
    u32 w = 0;
    for (u32 i = 0; i < n; i++) { u32 t = (str_width(items[i]) + 7) >> 3; if (t > w) w = t; }
    u32 right = left + w + 1;
    if (right > 29) { left -= right - 29; right = 29; }
    frame_std(left, top, right, top + 2 * n + 1);
    for (u32 i = 0; i < n; i++) draw_str(8 * (left + 1), 8 * (top + 1 + 2 * i), items[i]);
    u32 sel = 0;
    for (;;) {
        cursor_box(8 * (left + 1) - 1, 8 * (top + 1 + 2 * sel), 8 * right, 8 * (top + 1 + 2 * sel) + 15);
        wait_vblank();
        u32 p = pressed();
        if (p & K_UP) sel = sel ? sel - 1 : n - 1;
        if (p & K_DOWN) sel = sel + 1 < n ? sel + 1 : 0;
        if (p & K_A) { cursor_off(); text_off(); return sel; }
        if (p & K_B) { cursor_off(); text_off(); return -1; }
    }
}

static void game_say(u32 id, const char *var, const char *fallback)
{
    static PERSIST char buf[400];
    const u8 *g = gtext(id);
    if (!g) { say(fallback); return; }
    gconv(buf, buf + sizeof buf, g, var);
    say_pages(buf, 1);
    text_off();
}

/* YES / NO, where the game puts it (menu.c DisplayYesNoMenu(20, 8)): the red outline on the choice */
static int yes_no(void)
{
    char y[48], n[48];
    gword(y, T_YES, "YES"); gword(n, T_NO, "NO");
    frame_std(20, 8, 26, 13);
    draw_str(168, 72, y); draw_str(168, 88, n);           /* (InitYesNoMenu: the words at left + 1) */
    u32 sel = 0;
    for (;;) {
        cursor_box(167, 72 + 16 * sel, 208, 87 + 16 * sel);
        wait_vblank();
        u32 p = pressed();
        if (p & (K_UP | K_DOWN)) sel ^= 1;
        if (p & K_A) { cursor_off(); text_off(); return sel == 0; }
        if (p & K_B) { cursor_off(); text_off(); return 0; }
    }
}

/* a question in the game's words; its last box stays up for YES / NO */
static int game_ask(u32 id, const char *var, const char *fallback)
{
    static PERSIST char buf[400];
    const u8 *g = gtext(id);
    if (g) gconv(buf, buf + sizeof buf, g, var);
    else { char *o = buf; while (*fallback && o < buf + 390) *o++ = *fallback++; *o = 0; }
    say_pages(buf, 0);
    return yes_no();
}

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

static PERSIST u32 gale_traded, glasses, react, react_species, gave_species;
static int person_gone(u32 i)                    /* (GALE, once the sailor has traded it to you) */
{
    const struct person *p = &people()[i];
    return gale_traded && cur_map == 0 && PK->nmaps > 1 && (p->role & 7) == 4 && ((p->role >> 3) & 7) == 7;
}
static const struct person *person_at(u32 x, u32 y)
{
    for (u32 i = 0; i < M()->npeople; i++)
        if (people()[i].x == x && people()[i].y == y && !person_gone(i)) return &people()[i];
    return 0;
}

/* the storm's things (with the real Pokemon Centre only): candles, lit while the power's out once you
 * come back into a room, and a bucket catching a drip downstairs. Their pictures are the lobby's own,
 * drawn here into OBJ tiles 704-719 (the summary's picture's, meanwhile), palette 15 */
#define PROP_TILE 704
struct prop { u8 map, x, y, kind; };                /* kind: 0 a candle, 1 the bucket */
static const struct prop PROPS[] = {
    { 0, 4, 3, 0 }, { 0, 9, 3, 0 }, { 0, 11, 6, 0 }, { 0, 13, 7, 1 },
    { 1, 5, 3, 0 }, { 1, 9, 3, 0 }, { 1, 3, 7, 0 }, { 1, 8, 7, 0 },
};
static int prop_shown(const struct prop *q)
{
    return PK->nmaps > 1 && q->map == cur_map && (q->kind == 1 || (candles_lit && power_out));
}
static const struct prop *prop_at(u32 x, u32 y)
{
    for (u32 i = 0; i < sizeof PROPS / sizeof PROPS[0]; i++)
        if (PROPS[i].x == x && PROPS[i].y == y && prop_shown(&PROPS[i])) return &PROPS[i];
    return 0;
}
static void prop_px(u32 frame, u32 x, u32 y, u32 c)  /* a pixel of a 16 x 16 picture (four tiles, 1D) */
{
    volatile u16 *t = VRAM16(0x10000 + 32 * (PROP_TILE + 4 * frame + ((y >> 3) << 1) + (x >> 3))) + (y & 7) * 2 + ((x & 7) >> 2);
    *t = (*t & ~(15 << ((x & 3) * 4))) | c << ((x & 3) * 4);
}
static void prop_rect(u32 frame, u32 x0, u32 y0, u32 x1, u32 y1, u32 c)
{
    for (u32 y = y0; y <= y1; y++) for (u32 x = x0; x <= x1; x++) prop_px(frame, x, y, c);
}
static void props_load(void)
{
    static const u16 PAL[11] = { 0, 0x6BDF, 0x4E7B, 0x13FF, 0x027F, 0x7FFF, 0x4A52, 0x294A, 0x7E8C, 0x7F57, 0x22DC };
    for (u32 i = 0; i < 11; i++) PAL_OB_MEM[16 * 15 + i] = PAL[i];
    volatile u16 *t = VRAM16(0x10000 + 32 * PROP_TILE);
    for (u32 i = 0; i < 16 * 16; i++) t[i] = 0;
    for (u32 f = 0; f < 2; f++) {                   /* a candle in its brass dish; its flame in two shapes */
        prop_rect(f, 4, 13, 11, 13, 10); prop_rect(f, 5, 14, 10, 14, 10);
        prop_rect(f, 6, 7, 8, 12, 1); prop_rect(f, 9, 7, 9, 12, 2); prop_px(f, 7, 6, 7);
        prop_rect(f, 7, 4, 8, 5, 4); prop_px(f, 7 + f, 5, 5); prop_px(f, 8 - f, 3, 3); prop_px(f, 7 + f, 4, 3);
    }
    for (u32 f = 2; f < 4; f++) {                   /* a bucket under a drip: the drop falling, then a ripple */
        prop_rect(f, 4, 6, 11, 6, 7); prop_px(f, 3, 7, 7); prop_px(f, 12, 7, 7);
        prop_rect(f, 3, 8, 12, 8, 7); prop_rect(f, 4, 9, 11, 15, 6); prop_rect(f, 4, 9, 4, 15, 7);
        prop_rect(f, 5, 9, 10, 9, 8);
    }
    prop_rect(2, 8, 0, 8, 2, 9);
    prop_rect(3, 6, 9, 9, 9, 9);
}

static void draw_props(u32 slot)
{
    for (u32 i = 0; i < sizeof PROPS / sizeof PROPS[0] && slot < 128; i++) {
        const struct prop *q = &PROPS[i];
        if (!prop_shown(q)) continue;
        u32 frame = q->kind * 2 + ((frame_no >> (q->kind ? 5 : 3)) & 1);
        int x = q->x * 16 + (int)ox, y = q->y * 16 + (int)oy;
        OAM16[slot * 4 + 0] = (y & 0xFF) | (q->kind ? 0 : 1 << 10);      /* (a candle: semi-transparent, so it glows) */
        OAM16[slot * 4 + 1] = (x & 0x1FF) | 1 << 14;
        OAM16[slot * 4 + 2] = (PROP_TILE + 4 * frame) | 2 << 10 | 15 << 12;
        slot++;
    }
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
    put_obj(2, 0, player_frame(walking), face == FACE_RIGHT ? 0x1000 : 0, pxl + ox, pyl + oy);
    u32 n = M()->npeople, i;
    for (i = 0; i < n && i < 30; i++) {
        u32 f = npc_face[i];
        if (person_gone(i)) { OAM16[(3 + i) * 4] = 0x200; continue; }
        put_obj(3 + i, people()[i].sprite, f == 3 ? 2 : f, f == 3 ? 0x1000 : 0, people()[i].x * 16 + ox, people()[i].y * 16 + oy);
    }
    for (i = 3 + i; i < 128; i++) OAM16[i * 4] = 0x200;                  /* the rest hidden */
    draw_props(3 + (n < 30 ? n : 30));
}

static void draw_people(void) { draw_people_at(px * 16, py * 16, 0); }

/* the camera, as the game's follows its player: the player always at the same place on the screen (the
 * tile at (112, 72)); the room scrolls round them */
static void camera(int cx, int cy)                               /* (cx, cy: the player's place, in pixels) */
{
    ox = (u32)(112 - cx); oy = (u32)(72 - cy);
    for (u32 b = 1; b <= 3; b++) { BGHOFS(b) = (u16)(0 - ox); BGVOFS(b) = (u16)(0 - oy); }
    /* beyond the room, black as in the game: window 0 shows the room's layers only over the room (a
     * background wraps round at 256 pixels and would show the room again) */
    int l = (int)ox, t = (int)oy, r = l + 16 * M()->w, b = t + 16 * M()->h;
    l = l < 0 ? 0 : l > 240 ? 240 : l; r = r < 0 ? 0 : r > 240 ? 240 : r;
    t = t < 0 ? 0 : t > 160 ? 160 : t; b = b < 0 ? 0 : b > 160 ? 160 : b;
    REG16(0x04000040) = l << 8 | r; REG16(0x04000044) = t << 8 | b;
    REG16(0x04000048) = 0x003F;                                  /* inside: everything */
    REG16(0x0400004A) = 0x0031;                                  /* outside: the text, people, blending */
}

static void step_draw(u32 fx, u32 fy, u32 tx, u32 ty)          /* 8 frames from one tile to the next */
{
    int sx = ((int)tx - (int)fx) * 2, sy = ((int)ty - (int)fy) * 2;       /* 2 pixels a frame */
    for (u32 f = 1; f <= 8; f++) {
        wait_vblank();
        int cx = fx * 16 + sx * (int)f, cy = fy * 16 + sy * (int)f;
        camera(cx, cy);
        draw_people_at(cx, cy, f < 5 ? 1 : 2);
    }
}

static void show_map(u32 n)
{
    cur_map = n;
    const struct map *m = M();
    for (u32 i = 0; i < m->npeople && i < 32; i++) npc_face[i] = ((const struct person *)AT(m->people))[i].role >> 6;
    DISPCNT |= 0x0080;
    for (u32 layer = 0; layer < 3; layer++) {
        volatile u16 *sb = VRAM16((28 + layer) * 0x800);
        const u8 *src = AT(m->layers) + layer * (4 * m->w * m->h) * 2;
        for (u32 y = 0; y < 32; y++)
            for (u32 x = 0; x < 32; x++)
                sb[y * 32 + x] = (x < 2u * m->w && y < 2u * m->h) ? rd16(src + 2 * (y * 2 * m->w + x)) : 0;
    }
    camera(px * 16, py * 16);
    if (PK->nmaps > 1) props_load();
    draw_people();
    room_view = 1;
    DISPCNT &= ~0x0080;
}

static int blocked(u32 x, u32 y) { return (cell(x, y) & SOLID) || person_at(x, y) || prop_at(x, y); }

/* the rooms' and people's tiles: kept packed (lobby_pack.py chunked), unpacked 8 KB at a time through the
 * icons' buffer straight into VRAM */
extern u32 inflate_raw(const u8 *, u8 *, u32);
static PERSIST int icon_chunk_loaded;
static void tiles_to(volatile u16 *dst, u32 table_off)
{
    const u8 *t = AT(table_off);
    for (u32 i = 0, n = rd32(t); i < n; i++) {
        u32 got = inflate_raw(t + rd32(t + 4 + 4 * i), ICONBUF, 8192);
        copy16(dst + 4096 * i, ICONBUF, (got + 1) & ~1u);
    }
    icon_chunk_loaded = -1;
}

static void setup_screen(void)
{
    DISPCNT = 0x0080;                                            /* (forced blank while loading) */
    for (u32 a = 0x04000008; a < 0x04000056; a += 2) REG16(a) = 0;   /* no scroll, window, blend or fade
                                                                    * left from whatever ran before */
    copy16(PAL_BG_MEM, AT(PK->bgpal), 512);
    copy16(PAL_BG_MEM + 16 * 14, AT(PKF(60)), 64);   /* the text's palettes: 14, 15 */
    copy16(PAL_OB_MEM, AT(PK->objpal), 512);
    tiles_to(VRAM16(0), PK->tiles);
    copy16(VRAM16(TEXT_CB * 0x4000 + 0x20 * FRAME9), AT(PKF(56)), 23 * 32);
    tiles_to(VRAM16(0x10000), PK->objtiles);
    clear_text();
    BG0CNT = TEXT_CB << 2 | TEXT_SB << 8 | 0;                    /* the text: priority 0 */
    BG1CNT = 0 << 2 | 28 << 8 | 1;                               /* the rooms' top layer: above people */
    BG2CNT = 0 << 2 | 29 << 8 | 2;                               /* middle: below them (as in the games) */
    BG3CNT = 0 << 2 | 30 << 8 | 3;                               /* bottom */
    px = PK->start_x; py = PK->start_y; face = PK->start_face;
    show_map(PK->start_map);
    DISPCNT = 0x0100 | 0x0200 | 0x0400 | 0x0800 | 0x1000 | 0x0040 | 0x2000; /* mode 0, BG0-3, OBJ, 1D; window 0 */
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
        rect(20, 23 + 16 * sel + top, 228, 38 + 16 * sel + top, RED);     /* (the game's red outline) */
        wait_vblank();
        u32 p = 0;
        while (!(p = pressed() & (K_UP | K_DOWN | K_A | K_B))) wait_vblank();
        rect(20, 23 + 16 * sel + top, 228, 38 + 16 * sel + top, PAPER);
        if (p & K_UP) sel = sel ? sel - 1 : n - 1;
        if (p & K_DOWN) sel = sel + 1 < n ? sel + 1 : 0;
        if (p & K_A) { text_off(); return sel; }
        if (p & K_B) { text_off(); return -1; }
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
/* the storm's words: the visitors' (lines 0-5 downstairs, 6 upstairs, 7 GALE the WINGULL; each as the
 * storm builds, during the power cut, and as it passes: STORY_TEXT 3 * who + stage) and the rest, in the
 * pack (lobby_pack.py STORY_TEXT, DEFLATE-packed: they'd take 2 KB as they are) */
enum { SX_SAILOR_HAPPY = 24, SX_SAILOR_OFFER = 25, SX_SAILOR_NO = 26, SX_TRADED = 27, SX_FOR_GALE = 28, SX_SAILOR_AFTER = 29, SX_GLASSES_THANKS = 30, SX_GLASSES_DELAYED = 31, SX_GLASSES_LOST = 32, SX_WAS_THAT = 33, SX_SENT_OFF = 34, SX_HEARD_BATTLE = 35, SX_MIXED = 36, SX_GIRL_CANDLES = 37, SX_CUT = 38, SX_LIGHTS_BACK = 39, SX_PASSED = 40, SX_BUCKET = 41, SX_CANDLE = 42, SX_GLASSES_FOUND = 43, SX_CANDLES_LIT = 44, SX_NURSE_PASSED = 45, SX_PC_OUT = 46, SX_DOORS_AFTER = 47, SX_WHICH_GIVE = 48 };
static PERSIST char ts_buf[128];
static const char *ts(u32 n)
{
    ts_buf[0] = 0;
    if (!PKF(196)) return ts_buf;
    u32 len = inflate_raw(AT(PKF(196)), ICONBUF, 8192);
    icon_chunk_loaded = -1;
    const u8 *t = ICONBUF, *end = ICONBUF + len;
    while (n && t < end) { if (!*t++) n--; }
    u32 k = 0;
    while (t < end && *t && k < sizeof ts_buf - 1) ts_buf[k++] = (char)*t++;
    ts_buf[k] = 0;
    return ts_buf;
}

static void hide_menu_objs(void) { for (u32 i = 100; i < 128; i++) OAM16[i * 4] = 0x200; }
static void hide_people(void) { for (u32 i = 0; i < 100; i++) OAM16[i * 4] = 0x200; }   /* (under a whole-screen menu) */

static void show_icon(u32 slot, u32 species, int x, int y)   /* an icon (OAM 100 + slot), above the text */
{
    if (!have_data() || species == 0 || species >= 412) return;
    u32 chunk = (species - 1) >> 3;
    if ((int)chunk != icon_chunk_loaded) {
        extern u32 inflate_raw(const u8 *, u8 *, u32);
        if (!inflate_raw(AT(rd32(AT(PKF(96)) + 4 * chunk)), ICONBUF, 8 * 1024)) return;
        icon_chunk_loaded = chunk;
    }
    /* (packed a pixel to a byte, in rows: it packs smaller. Here back into the GBA's 4bpp tiles) */
    const u8 *px = ICONBUF + 1024 * ((species - 1) & 7);
    volatile u16 *t = VRAM16(0x10000 + 32 * (OBJ_ICON_TILE + 16 * slot));
    for (u32 ty = 0; ty < 4; ty++)
        for (u32 tx = 0; tx < 4; tx++)
            for (u32 y = 0; y < 8; y++) {
                const u8 *r = px + (ty * 8 + y) * 32 + tx * 8;
                volatile u16 *o = t + 16 * (ty * 4 + tx) + 2 * y;
                o[0] = r[0] | r[1] << 4 | r[2] << 8 | r[3] << 12;
                o[1] = r[4] | r[5] << 4 | r[6] << 8 | r[7] << 12;
            }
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
static int game_summary(const u8 *m);
static void summary(const u8 *m)
{
    if (game_summary(m)) return;                     /* (the game's own screen, when the ROM gave it) */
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
/* ---------------------------------------------------------------- the game's own screens
 * Pictures, tilemaps, palettes and box layouts from the owner's ROM (lobby_pack.py SCREEN_NAMES, in this
 * order), LZ77-packed: the BIOS unpacks each straight into VRAM. While one of these screens is up the room
 * isn't, so they borrow its tiles and maps; restore_room() puts the room back. */
enum { S_PARTY_GFX, S_PARTY_PAL, S_PARTY_MAP, S_HPBAR, S_BOX_BIG, S_BOX_SMALL, S_BOX_EMPTY, S_TB_TILES, S_TB_MAP,
       S_TB_PAL, S_BG_TILES, S_BG_MAP, S_BG_PAL, S_HB_LARGE, S_HB_SMALL, S_HB_PAL, S_HPBAR_PAL,
       S_ORDER_GFX, S_STATUS_GFX, S_STATUS_PAL };
static int have_screens(void) { return have_data() && PKF(128); }
static const u8 *scr(u32 i) { const u8 *t = AT(PKF(128)); return AT(rd32(t + 4 + 4 * i)); }
extern u32 inflate_raw(const u8 *, u8 *, u32);
static void lz_vram(u32 i, volatile void *dst)       /* (DEFLATE: unpacked in the icons' buffer, then copied) */
{
    u32 n = inflate_raw(scr(i), ICONBUF, 8192);
    icon_chunk_loaded = -1;
    copy16((volatile u16 *)dst, ICONBUF, (n + 1) & ~1u);
}
static void lz_ram(u32 i, u8 *dst) { inflate_raw(scr(i), dst, 8192); }

static void ink_cell(u32 x, u32 y, u32 pal)           /* a clear cell of the canvas (the screen shows through) */
{
    volatile u16 *t = CANVAS_PX(CANVAS + y * 30 + x);
    for (u32 i = 0; i < 16; i++) t[i] = 0;
    TEXTMAP[y * 32 + x] = (CANVAS + y * 30 + x) | pal << 12;
}
static void ink_area(u32 x0, u32 y0, u32 x1, u32 y1, u32 pal)
{
    for (u32 y = y0; y <= y1; y++) for (u32 x = x0; x <= x1; x++) ink_cell(x, y, pal);
}

static void blank_screen(void)
{
    DISPCNT = 0x0080;
    for (u32 a = 0x04000010; a < 0x04000020; a += 2) REG16(a) = 0;    /* no scroll */
    BLDCNT = 0; BLDY = 0; room_view = 0; dark_on = 0;
    hide_people(); hide_menu_objs(); text_off();
}

static void restore_room(void)                         /* back from a whole-screen menu: the room as it was */
{
    u8 faces[32];
    for (u32 i = 0; i < 32; i++) faces[i] = npc_face[i];
    blank_screen();
    copy16(PAL_BG_MEM, AT(PK->bgpal), 512);
    copy16(PAL_BG_MEM + 16 * 14, AT(PKF(60)), 64);
    tiles_to(VRAM16(0), PK->tiles);
    tiles_to(VRAM16(0x10000), PK->objtiles);                          /* (the battle borrowed the people's) */
    copy16(PAL_OB_MEM, AT(PK->objpal), 512);
    BG0CNT = TEXT_CB << 2 | TEXT_SB << 8 | 0;
    BG1CNT = 0 << 2 | 28 << 8 | 1; BG2CNT = 0 << 2 | 29 << 8 | 2; BG3CNT = 0 << 2 | 30 << 8 | 3;
    show_map(cur_map);
    for (u32 i = 0; i < 32; i++) npc_face[i] = faces[i];
    draw_people();
    DISPCNT = 0x0100 | 0x0200 | 0x0400 | 0x0800 | 0x1000 | 0x0040 | 0x2000;
}

/* the text palette for writing on the game's screens (13): white with a grey shadow, as the game's party
 * and battle screens write; and for the health bars, their frame, green, yellow, red and highlight */
#define WHITE_INK 1
#define WHITE_SHADE 8
static void screen_text_palette(void)
{
    volatile u16 *p = PAL_BG_MEM + 16 * 13;
    p[1] = 0x7FFF; p[8] = 0x2529; p[2] = 0x2108; p[3] = 0x2BEE; p[4] = 0x0B7F; p[5] = 0x10DF; p[6] = 0x7BDE; p[7] = 0x4210;
}
static void white_text(void) { ink_c = WHITE_INK; shade_c = WHITE_SHADE; }
static void dark_text(void) { ink_c = INK; shade_c = SHADOW; }

static void bar(u32 x, u32 y, int hp, int max)        /* a health bar, 48 pixels, drawn on the canvas */
{
    if (max <= 0) max = 1;
    u32 w = 0; int h = hp < 0 ? 0 : hp;
    for (u32 k = 0; k < 48; k++) if ((int)(k * max) < h * 48) w = k + 1;
    u32 colour = w > 24 ? 3 : w > 9 ? 4 : 5;
    for (u32 px = x; px < x + 48; px++) {
        pixel(px, y, 2); pixel(px, y + 4, 2);
        for (u32 py = y + 1; py < y + 4; py++) pixel(px, py, px < x + w ? (py == y + 1 ? 6 : colour) : 7);
    }
    for (u32 py = y; py <= y + 4; py++) { pixel(x - 1, py, 2); pixel(x + 48, py, 2); }
}

/* the party screen's health bar, from the game's own tiles (party_menu_hpbar: "H", "P", eight fill levels,
 * the end), in its green, yellow or red (palettes 4, 5, 6 of the screen's) */
static void hp_tiles(volatile u16 *at, int hp, int max)
{
    if (max <= 0) max = 1;
    u32 w = 0; int h = hp < 0 ? 0 : hp;
    for (u32 k = 0; k < 48; k++) if ((int)(k * max) < h * 48) w = k + 1;
    u32 pal = w > 24 ? 4 : w > 9 ? 5 : 6;
    at[0] = 0x3109; at[1] = 0x310A;                    /* (party_menu.c PartyMenuDoDrawHPBar: these very entries) */
    for (u32 j = 0; j < 6; j++) { u32 f = w > 8 * j ? w - 8 * j : 0; at[2 + j] = (0x100 + (f > 8 ? 8 : f)) | pal << 12; }
    at[8] = 0x310B;
}

static char *lv_num(char *o, u32 lv) { *o++ = '\x01'; *o++ = 0x34; return num(o, lv); }   /* (the game's "Lv" mark) */

/* ---------------------------------------------------------------- the party screen (party_menu.c's look)
 * Its background and boxes from the ROM: the first Pokemon in the big box on the left, the others in the
 * five on the right, CANCEL below. The chosen box lights up (the game's palettes 7 and 9; 5 for one
 * that has fainted). */
static PERSIST u8 boxlay[3][80];
static void party_box(u32 i, u32 n, const u8 *mons, u32 sel)
{
    volatile u16 *map = VRAM16(0x3000);
    u32 have = i < n, fainted = have && !rd16(mons + 100 * i + 0x56);
    u32 pal = (fainted ? 5 : 3) + (i == sel ? 4 : 0);
    if (i == 0) {
        for (u32 y = 0; y < 7; y++) for (u32 x = 0; x < 11; x++) map[(3 + y) * 32 + x] = boxlay[0][y * 11 + x] | pal << 12;
    } else {
        const u8 *l = have ? boxlay[1] : boxlay[2];
        if (!have) pal = 3;
        u32 y0 = 1 + 3 * (i - 1);
        for (u32 y = 0; y < 3; y++) for (u32 x = 0; x < 19; x++) map[(y0 + y) * 32 + 11 + x] = l[y * 19 + x] | pal << 12;
    }
}
static void party_cancel(u32 lit)
{
    static const u8 tl[12] = { 0x2A, 0x0B, 0x0C, 0x0D, 0x0E, 0x2F, 0x1A, 0x1B, 0x1C, 0x1D, 0x1E, 0x1F };
    volatile u16 *map = VRAM16(0x3800);
    for (u32 k = 0; k < 6; k++) { map[18 * 32 + 24 + k] = tl[k] | (lit ? 2 : 1) << 12; map[19 * 32 + 24 + k] = tl[6 + k] | (lit ? 2 : 1) << 12; }
}
static void party_message(const char *title)
{
    frame_std(0, 16, 23, 19);
    draw_str(8, 136, title);
}
/* party_menu.c's places for the standard layout: PartyMonTextSettings (where each one's text sprites go,
 * in tiles), gUnknown_08376738 (its "Lv" or status, and its gender), gUnknown_08376858 (its HP bar),
 * gUnknown_08376678 (its icon's centre) */
static const u8 PM_TEXT[6][2] = { { 1, 4 }, { 12, 1 }, { 12, 4 }, { 12, 7 }, { 12, 10 }, { 12, 13 } };
static const u8 PM_LV[6][2] = { { 6, 5 }, { 17, 2 }, { 17, 5 }, { 17, 8 }, { 17, 11 }, { 17, 14 } };
static const u8 PM_ICON[6][2] = { { 16, 40 }, { 104, 18 }, { 104, 42 }, { 104, 66 }, { 104, 90 }, { 104, 114 } };

static u32 gender_of(const u8 *m, u32 species)       /* 0 male, 1 female, 2 neither (GetMonGender) */
{
    if (!have_data() || !PKF(144) || species >= 412) return 2;
    u32 ratio = AT(PKF(144))[species];
    if (ratio == 255) return 2;
    if (ratio == 254) return 1;
    if (ratio == 0) return 0;
    return (rd32(m) & 0xFF) < ratio ? 1 : 0;
}

static u32 status_of(const u8 *m)                    /* GetMonStatusAndPokerus: 0, or 1 PSN .. 5 BRN, 7 FNT */
{
    if (!rd16(m + 0x56)) return 7;
    u32 st = rd32(m + 0x50);
    if (st & 0x88) return 1;
    if (st & 0x40) return 2;
    if (st & 0x07) return 3;
    if (st & 0x20) return 4;
    if (st & 0x10) return 5;
    return 0;
}

/* a number as party_menu.c lines it up (menu.c AlignInt1, type 1): its right edge at `edge` */
static char *num_to(char *o, u32 v, u32 edge)
{
    char d[8]; num(d, v);
    u32 w = str_width(d);                              /* (in the font being drawn with) */
    if (edge > w) { *o++ = '\x02'; *o++ = edge - w; }
    return cat(o, d);
}

static void icon_frames_keep(u32 i, u32 species, u32 hp, u32 mx);
static void party_load(const char *title, const u8 *mons, u32 n, u32 sel)
{
    blank_screen();
    /* LoadPartyMenuGraphics: the background, its boxes' tiles and palettes at 0x0000; the HP bar, "Lv" and
     * genders, and the status icons in the second character block (0x6000, 0x6180, 0x7180) */
    lz_vram(S_PARTY_GFX, VRAM16(0));
    lz_vram(S_PARTY_MAP, VRAM16(0x3800));
    lz_vram(S_PARTY_PAL, PAL_BG_MEM);
    lz_vram(S_HPBAR, VRAM16(0x6000));
    lz_vram(S_ORDER_GFX, VRAM16(0x6180));
    lz_vram(S_STATUS_GFX, VRAM16(0x7180));
    lz_vram(S_STATUS_PAL, PAL_BG_MEM + 16 * 11);
    for (u32 k = 0; k < 3; k++) lz_ram(S_BOX_BIG + k, boxlay[k]);
    for (u32 i = 0; i < 0x400; i++) { VRAM16(0x3000)[i] = 0; VRAM16(0xF000)[i] = 0; }
    screen_text_palette();
    load_icon_palettes();
    /* (the game's BG1 and BG3: the background and the boxes; its BG0, the bars and marks, is our BG1 here,
     * and its text window, our BG0) */
    BG3CNT = 0 << 2 | 7 << 8 | 3; BG2CNT = 0 << 2 | 6 << 8 | 2; BG1CNT = 1 << 2 | 30 << 8 | 1;
    REG16(0x0400001A) = 0x1FF;                            /* (sub_806B4A8: the boxes' layer one pixel down, REG_BG3VOFS = -1) */
    for (u32 i = 0; i < 6; i++) party_box(i, n, mons, sel);
    party_cancel(sel == 6);
    white_text();
    small_font = 1;
    volatile u16 *marks = VRAM16(0xF000);
    for (u32 i = 0; i < n && i < 6; i++) {
        const u8 *m = mons + 100 * i;
        struct mon d; mon_read(m, &d);
        if (!d.species) continue;
        int hp = rd16(m + 0x56), mx = rd16(m + 0x58);
        u32 bx = 8 * PM_TEXT[i][0], by = 8 * PM_TEXT[i][1], left = i == 0;
        u32 lvx = PM_LV[i][0], lvy = PM_LV[i][1];
        /* the text sprites' places (PartyMonOAMSettings): the name at (24, 0), 16 high; the level's digits
         * and the HP, the lower half of a line of the small font, at (32, 16) and (37 or 101, 32 or 16) */
        u32 hpx = bx + (left ? 37 : 101), hpy = by + (left ? 24 : 8);
        ink_area((bx + 24) >> 3, by >> 3, (bx + 87) >> 3, (by + 15) >> 3, 13);
        ink_area((bx + 32) >> 3, (by + 16) >> 3, (bx + 63) >> 3, (by + 23) >> 3, 13);
        ink_area(hpx >> 3, (hpy + 8) >> 3, (hpx + 63) >> 3, (hpy + 15) >> 3, 13);
        char line[48], *o;
        mon_name(line, m); draw_str(bx + 24, by, line);
        u32 st = status_of(m);
        if (st && st != 6) {                               /* PartyMenuPutStatusTilemap */
            for (u32 k = 0; k < 4; k++) marks[(lvy + 1) * 32 + lvx - 1 + k] = (0x18C + 4 * (st - 1) + k) | 0xB000;
        } else {                                           /* PartyMenuDoPrintLevel: "Lv", then (after 8) the level */
            marks[(lvy + 1) * 32 + lvx - 1] = 0x10C + 0x40;
            o = cat(line, "\x03\x08"); num(o, m[0x54]);
            draw_str(bx + 32, by + 8, line);
        }
        u32 g = gender_of(m, d.species);                   /* PartyMenuDoPrintGenderIcon */
        int nido = (d.species == 29 || d.species == 32);   /* (Nidoran: no mark if it still has its own name) */
        if (nido) { char a[24], b2[24]; mon_name(a, m); species_name(b2, d.species); for (u32 k = 0;; k++) { if (a[k] != b2[k]) { nido = 0; break; } if (!a[k]) break; } }
        if (g < 2 && !nido) marks[(lvy + 1) * 32 + lvx + 3] = 0x10C + (g ? 0x44 : 0x42);
        hp_tiles(marks + (left ? 7 * 32 + 2 : (2 + 3 * (i - 1)) * 32 + 21), hp, mx);
        o = num_to(line, hp, 15); o = cat(o, "/"); num_to(o, mx, 35);   /* PartyMenuDoPrintHP */
        draw_str(hpx, hpy, line);
        show_icon(i, d.species, PM_ICON[i][0] - 16, PM_ICON[i][1] - 16);
        icon_frames_keep(i, d.species, hp, mx);
    }
    small_font = 0;
    dark_text();
    party_message(title);
    DISPCNT = 0x0100 | 0x0200 | 0x0400 | 0x0800 | 0x1000 | 0x0040;
}

/* the icons' animation (pokemon_icon.c sMonIconAnims, chosen by HP as SetMonIconAnimByHP does; the one
 * chosen also bobs, party_menu.c UpdateMonIconFrame_806DA0C): two frames, each shown its time and one more */
static u8 ic_idx[6], ic_cnt[6], ic_anim[6];
#define IC_KEEP_TILE 768                              /* (each icon's two frames kept in spare OBJ tiles: the battle's,
                                                       * meanwhile; the second unpacked from the pack's own) */
#define IC_TWO_TILE  864
static void icon_frames_keep(u32 i, u32 species, u32 hp, u32 mx)
{
    volatile u16 *a = VRAM16(0x10000 + 32 * (OBJ_ICON_TILE + 16 * i)), *b = VRAM16(0x10000 + 32 * (IC_KEEP_TILE + 16 * i));
    volatile u16 *c = VRAM16(0x10000 + 32 * (IC_TWO_TILE + 16 * i));
    for (u32 k = 0; k < 256; k++) b[k] = c[k] = a[k];
    if (have_data() && PKF(188) && inflate_raw(AT(PKF(188)), ICONBUF, 8192)) {
        icon_chunk_loaded = -1;
        for (u32 k = 0, n = rd32(ICONBUF); k < n && k < 6; k++)
            if (rd16(ICONBUF + 4 + 516 * k) == species) copy16(c, ICONBUF + 8 + 516 * k, 512);
    }
    u32 f = 0;                                        /* GetHPBarLevel: 48ths */
    while (f < 48 && (f + 1) * mx <= hp * 48) f++;
    if (!f && hp) f = 1;
    ic_anim[i] = hp == mx ? 0 : f >= 25 ? 1 : f >= 10 ? 2 : f ? 3 : 4;
    ic_idx[i] = ic_cnt[i] = 0;
}
static void icon_tick(u32 i, int chosen, int y)
{
    static const u8 TIME[5] = { 6, 8, 14, 22, 29 };
    if (ic_cnt[i]) { ic_cnt[i]--; return; }
    if (ic_idx[i] == 2) { ic_idx[i] = 0; return; }       /* (ANIMCMD_JUMP: a frame of its own) */
    volatile u16 *to = VRAM16(0x10000 + 32 * (OBJ_ICON_TILE + 16 * i));
    volatile u16 *from = VRAM16(0x10000 + 32 * ((ic_idx[i] && ic_anim[i] != 4 ? IC_TWO_TILE : IC_KEEP_TILE) + 16 * i));
    for (u32 k = 0; k < 256; k++) to[k] = from[k];
    ic_cnt[i] = TIME[ic_anim[i]];
    ic_idx[i]++;
    if (chosen) OAM16[(100 + i) * 4] = (OAM16[(100 + i) * 4] & ~0xFF) | ((y + (ic_idx[i] & 1 ? -3 : 1)) & 0xFF);
}

/* choose one of up to six (the party screen); 6 is CANCEL. Returns the choice, or -1 */
static int party_screen(const char *title, const u8 *mons, u32 n, u32 sel, int keep)
{
    if (!keep) party_load(title, mons, n, sel);
    else { for (u32 i = 0; i < 6; i++) party_box(i, n, mons, sel); party_cancel(sel == 6); party_message(title); }
    for (;;) {
        wait_vblank();
        for (u32 i = 0; i < n && i < 6; i++) icon_tick(i, i == sel, PM_ICON[i][1] - 16);
        u32 p = pressed(), old = sel;
        if (p & K_UP) sel = sel == 0 ? 6 : sel == 6 ? n - 1 : sel - 1;
        if (p & K_DOWN) sel = sel == 6 ? 0 : sel + 1 >= n ? 6 : sel + 1;
        if ((p & K_LEFT) && sel != 6 && sel) sel = 0;
        if ((p & K_RIGHT) && sel == 0 && n > 1) sel = 1;
        if (sel != old) {
            if (old < 6) OAM16[(100 + old) * 4] = (OAM16[(100 + old) * 4] & ~0xFF) | ((PM_ICON[old][1] - 16) & 0xFF);
            if (sel < 6) OAM16[(100 + sel) * 4] = (OAM16[(100 + sel) * 4] & ~0xFF) | ((PM_ICON[sel][1] - 16) & 0xFF);
            if (old < 6) party_box(old, n, mons, 0xFF); else party_cancel(0);
            if (sel < 6) party_box(sel, n, mons, sel); else party_cancel(1);
        }
        if (p & K_A) return sel == 6 ? -1 : (int)sel;
        if (p & K_B) return -1;
    }
}

/* the old list (more than six: the PC's box), or everything without the game's screens */
static void party_row(const u8 *m, u32 y)
{
    char line[48], *o;
    mon_name(line, m); draw_str(54, y, line);
    o = lv_num(line, m[0x54]); draw_str(140, y, line);
    o = num(line, rd16(m + 0x56)); o = cat(o, "/"); num(o, rd16(m + 0x58)); draw_str(180, y, line);
}

static void draw_mon_list(const char *title, const u8 *mons, u32 n, u32 top)
{
    hide_menu_objs(); hide_people();
    frame_std(0, 0, 29, 19);
    draw_str(16, 8, title);
    if (n > 6) draw_str(168, 8, top ? "more above" : "more below");
    for (u32 i = top; i < n && i < top + 6; i++) party_row(mons + 100 * i, 32 + 20 * (i - top));
    u32 sp[6], left = 0;
    for (u32 i = top; i < n && i < top + 6; i++) { struct mon d; mon_read(mons + 100 * i, &d); sp[i - top] = d.species; if (d.species) left |= 1 << (i - top); }
    while (left) {
        int chunk = icon_chunk_loaded;
        u32 any = 0;
        for (u32 k = 0; k < 6; k++) if ((left >> k & 1) && (int)((sp[k] - 1) >> 3) == chunk) any = 1;
        for (u32 k = 0; k < 6; k++) {
            if (!(left >> k & 1)) continue;
            if (any && (int)((sp[k] - 1) >> 3) != chunk) continue;
            show_icon(k, sp[k], 18, 32 + 20 * k - 10);
            left &= ~(1u << k);
            if (!any) break;
        }
    }
}

static int list_mons(const char *title, const u8 *mons, u32 n, u32 sel)
{
    if (!n) return -1;
    load_icon_palettes();
    u32 top = sel >= 6 ? sel - 5 : 0, drawn_top = 0xFF;
    for (;;) {
        if (sel < top) top = sel;
        if (sel >= top + 6) top = sel - 5;
        if (top != drawn_top) { draw_mon_list(title, mons, n, top); drawn_top = top; }
        u32 y = 32 + 20 * (sel - top);
        rect(48, y - 1, 228, y + 15, RED);
        u32 p;
        do { wait_vblank(); p = pressed(); } while (!(p & (K_UP | K_DOWN | K_A | K_B)));
        rect(48, y - 1, 228, y + 15, PAPER);
        if (p & K_UP) sel = sel ? sel - 1 : n - 1;
        if (p & K_DOWN) sel = sel + 1 < n ? sel + 1 : 0;
        if (p & (K_A | K_B)) { hide_menu_objs(); text_off(); return (p & K_A) ? (int)sel : -1; }
    }
}

/* choose a Pokemon: the party screen for a party, the list for the PC's box. The caller puts the room back
 * (restore_room) when it's done with whole-screen menus. */
static u32 on_screen;                                   /* 1: a game screen is up (the room isn't) */
static int choose_mon(const char *title, const u8 *mons, u32 n, u32 sel)
{
    if (have_screens() && n <= 6) { int r = party_screen(title, mons, n, sel, 0); on_screen = 1; return r; }
    return list_mons(title, mons, n, sel);
}
static void back_to_room(void) { if (on_screen) { restore_room(); on_screen = 0; } }

static void swap_mons(u8 *a, u8 *b) { for (u32 i = 0; i < 100; i++) { u8 t = a[i]; a[i] = b[i]; b[i] = t; } }

/* a small menu in a window, with the game's red outline on the choice; the dialogue box can explain each */
static int window_menu(u32 x0, u32 y0, u32 x1, const char items[][48], u32 n, u32 sel, const char *const *help)
{
    frame_std(x0, y0, x1, y0 + 2 * n + 1);
    for (u32 i = 0; i < n; i++) draw_str(8 * x0 + 8, 8 * y0 + 8 + 16 * i, items[i]);
    u32 shown = 0xFF;
    for (;;) {
        if (help && shown != sel) { say_lines(help[sel]); shown = sel; }
        cursor_box(8 * (x0 + 1) - 1, 8 * y0 + 8 + 16 * sel, 8 * x1, 8 * y0 + 23 + 16 * sel);
        wait_vblank();
        u32 p = pressed();
        if (p & (K_UP | K_DOWN)) sel = (p & K_UP) ? (sel ? sel - 1 : n - 1) : (sel + 1 < n ? sel + 1 : 0);
        if (p & K_A) { cursor_off(); text_off(); return sel; }
        if (p & K_B) { cursor_off(); text_off(); return -1; }
    }
}

static void party_menu(void)                          /* START, POKEMON: as the game's party screen */
{
    char choose_t[48], cancel_t[48];
    gword(choose_t, T_CHOOSE_POKE, "Choose a POK@MON.");
    gword(cancel_t, T_CANCEL, "CANCEL");
    u32 sel = 0; int keep = 0;
    for (;;) {
        int i = have_screens() ? party_screen(choose_t, PARTY, PARTY_COUNT, sel, keep) : list_mons(choose_t, PARTY, PARTY_COUNT, sel);
        on_screen = have_screens();
        if (i < 0) return;
        sel = i; keep = 1;
        char items[3][48], q[64], name[24];
        gword(items[0], T_SUMMARY, "SUMMARY"); gword(items[1], T_SWITCH, "SWITCH"); cat(items[2], cancel_t);
        mon_name(name, PARTY + 100 * i);
        { const u8 *g = gtext(T_DO_WHAT); if (g) gconv(q, q + 63, g, name); else { char *o = cat(q, "Do what with "); o = cat(o, name); cat(o, "?"); } }
        if (have_screens()) { frame_std(0, 16, 18, 19); draw_str(8, 136, q); }
        int c = have_screens() ? window_menu(19, 12, 29, items, 3, 0, 0) : choose(q, items, 3);
        if (c == 0) { summary(PARTY + 100 * i); keep = 0; }
        else if (c == 1) {
            int j = have_screens() ? party_screen("Move to where?", PARTY, PARTY_COUNT, i, 1) : list_mons("Move to where?", PARTY, PARTY_COUNT, i);
            if (j >= 0 && j != i) { swap_mons(PARTY + 100 * i, PARTY + 100 * j); keep = 0; sel = j; }
        }
    }
}

/* ---------------------------------------------------------------- the summary (pokemon_summary_screen.c)
 * Its pictures and tilemaps from the ROM where the game loads them (LoadPokemonSummaryScreenGraphics), its
 * four pages shown with the backgrounds set as the game leaves them on each, and its words where its
 * Menu_PrintText calls put them, in its colours. (Ported without the pages' sliding.) */
enum { S_SUM_INFO = 20, S_SUM_EGG, S_SUM_SKILLS, S_SUM_BATTLE, S_SUM_CONTEST, S_SUM_GFX, S_SUM_PAL, S_SUM_TYPES,
       S_SUM_TYPES_PAL, S_SUM_BALL, S_SUM_BALL_PAL, S_SUM_TEXT_TILES, S_SUM_BUTTONS, S_SUM_MARKS, S_SUM_MARKS_PAL };
#define SUM_MARKS_TILE 240
enum { T_S_TYPE = 39, T_S_OT, T_S_EXP, T_S_NEXT, T_S_HP, T_S_ATK, T_S_DEF, T_S_SPATK, T_S_SPDEF, T_S_SPEED, T_S_NONE,
       T_S_RIBBONS, T_S_SPACE, T_S_NATURE, T_S_MET, T_S_MET2, T_S_TRADE, T_S_FATEFUL, T_S_EGG2, T_S_MALE, T_S_FEMALE,
       T_S_COMMA, T_S_ONEDASH, T_S_TWODASH, T_S_HIDEOUT, T_S_FERRY, T_S_SECRETBASE, T_S_PAGE0, T_S_PAGE1, T_S_PAGE2,
       T_S_PAGE3, T_S_HDR_INFO, T_S_HDR_CANCEL, T_PC_BOOT, T_PC_WHICH, T_PC_SOMEONE, T_PC_LOGOFF,
       T_COLO_INFO1, T_COLO_INFO2 };
#define SUM_TYPE_TILE 0                                /* OBJ tiles: the type icons (the people's, meanwhile) */
#define SUM_BALL_TILE 200

static char *sgw(char *o, u32 id) { const u8 *g = gtext(id); return g ? gconv(o, o + 60, g, 0) : o; }
static char *colour(char *o, u32 id) { *o++ = '\x04'; *o++ = id; return o; }
static char *dec_n(char *o, u32 v, u32 n)                /* (ConvertIntToDecimalStringN, leading zeros) */
{
    char d[12]; char *e = num(d, v); u32 len = e - d;
    while (len < n) { *o++ = '0'; n--; }
    return cat(o, d);
}
static void sum_tile(u32 tile, u32 pal, u32 x, u32 y)    /* SummaryScreen_PlaceTextTile */
{
    TEXTMAP[y * 32 + x] = (pal << 12) + 0x280 + tile * 2;
    TEXTMAP[(y + 1) * 32 + x] = (pal << 12) + 0x281 + tile * 2;
}
static void sum_print(u32 x, u32 y, const char *s) { text_colour(1); draw_str(x, y, s); text_colour(1); }
static void sum_centered(u32 left, u32 top, u32 width, const char *s)
{
    u32 w = str_width(s);
    sum_print(8 * left + (w < width ? (width - w) >> 1 : 0), 8 * top, s);
}
static void sum_right(u32 right, u32 top, const char *s) { sum_print(8 * right - str_width(s), 8 * top, s); }

static void sum_type_icon(u32 k, u32 type, u32 x, u32 y) /* SummaryScreen_DrawTypeIcon: 32 x 16, OAM 110 + k */
{
    const u8 *t = AT(PKF(152)) + 32;
    u32 slot = 110 + k;
    OAM16[slot * 4 + 0] = (y & 0xFF) | 1 << 14;
    OAM16[slot * 4 + 1] = (x & 0x1FF) | 2 << 14;
    OAM16[slot * 4 + 2] = (SUM_TYPE_TILE + 8 * type) | 1 << 10 | t[type < 23 ? type : 0] << 12;
}

static void sum_load(void)
{
    blank_screen();
    lz_vram(S_SUM_GFX, VRAM16(0));
    lz_vram(S_SUM_INFO, VRAM16(0xE000)); lz_vram(S_SUM_EGG, VRAM16(0xE800));
    lz_vram(S_SUM_SKILLS, VRAM16(0x4800)); lz_vram(S_SUM_BATTLE, VRAM16(0x5800)); lz_vram(S_SUM_CONTEST, VRAM16(0x6800));
    for (u32 i = 0; i < 0x400; i++) { VRAM16(0x4000)[i] = 0; VRAM16(0x5000)[i] = 0; VRAM16(0x6000)[i] = 0; }
    /* (as the game's sliding tasks leave them, sub_80A1488 and sub_80A1654 and, with no status, sub_80A1048:
     * the moves pages' lower left clear, the status row blank) */
    for (u32 y = 13; y < 20; y++) for (u32 x = 0; x < 10; x++) { VRAM16(0x5800)[y * 32 + x] = 0; VRAM16(0x6800)[y * 32 + x] = 0; }
    for (u32 y = 18; y < 20; y++) for (u32 x = 0; x < 10; x++) VRAM16(0xE000)[y * 32 + x] = 1;
    lz_vram(S_SUM_PAL, PAL_BG_MEM);
    lz_vram(S_SUM_TEXT_TILES, VRAM16(0xD000)); lz_vram(S_SUM_BUTTONS, VRAM16(0xD140));
    lz_vram(S_SUM_TYPES, VRAM16(0x10000 + 32 * SUM_TYPE_TILE));
    lz_vram(S_SUM_TYPES_PAL, PAL_OB_MEM + 16 * 13);
    lz_vram(S_SUM_BALL, VRAM16(0x10000 + 32 * SUM_BALL_TILE));
    lz_vram(S_SUM_BALL_PAL, PAL_OB_MEM + 16 * 3);
    lz_vram(S_SUM_MARKS, VRAM16(0x10000 + 32 * SUM_MARKS_TILE));
    lz_vram(S_SUM_MARKS_PAL, PAL_OB_MEM + 16 * 2);
    /* SummaryScreen_LoadPalettes: palette 13 (the text's colours) and bits of 8 and 15, from the game's own */
    const u8 *t = AT(PKF(152));
    const u16 *g = (const u16 *)(t + 56), *font = (const u16 *)(t + 88);
    volatile u16 *P = PAL_BG_MEM;
    P[129] = g[14]; P[136] = g[15]; P[143] = g[14]; P[137] = g[15];
    static const u8 FROM[15] = { 6, 7, 10, 11, 14, 15, 6, 7, 4, 5, 8, 9, 2, 3, 1 };
    for (u32 i = 0; i < 15; i++) P[209 + i] = g[FROM[i]];
    for (u32 i = 0; i < 16; i++) P[240 + i] = font[i];
    P[249] = g[3];
    BG3CNT = 0x5C03;                                      /* (sub_809DE64) */
}

static void sum_page_bgs(u32 page)                    /* the backgrounds as the game leaves them on each page */
{
    static const u16 CNT[4][2] = { { 0x4801, 0x4A02 }, { 0x4802, 0x4801 }, { 0x4A01, 0x4802 }, { 0x4A02, 0x4C01 } };
    static const u16 X[4][2] = { { 0, 0 }, { 0, 256 }, { 256, 256 }, { 256, 256 } };
    BG1CNT = CNT[page][0]; BG2CNT = CNT[page][1];
    REG16(0x04000014) = X[page][0]; REG16(0x04000018) = X[page][1];
    /* DrawSummaryScreenNavigationDots (pages 0 to 3, all four there) */
    volatile u16 *nav = VRAM16(0xE016);
    for (u32 i = 0; i < 4; i++) {
        u16 a, b;
        if (i < page) { a = 0x4046; b = 0x4047; }
        else if (i == page) { if (i != 3) { a = 0x4041; b = 0x4042; } else { a = 0x404B; b = 0x404C; } }
        else { if (i != 3) { a = 0x4043; b = 0x4044; } else { a = 0x4048; b = 0x4049; } }
        nav[2 * i] = a; nav[2 * i + 1] = b; nav[32 + 2 * i] = a + 0x10; nav[32 + 2 * i + 1] = b + 0x10;
    }
}

static int game_summary(const u8 *m)
{
    if (!have_screens() || !PKF(152) || !gtext(T_S_PAGE0)) return 0;
    struct mon d; mon_read(m, &d);
    if (!d.species || d.species >= 412) return 0;
    u32 misc0 = 0, ribbons = 0;
    {   /* the misc part: pokerus, met location, origins; ribbons */
        u32 pid = rd32(m), key = pid ^ rd32(m + 4);
        const u8 *ord = ORDER24[umod(pid, 24)];
        misc0 = rd32(m + 32 + 12 * ord[3]) ^ key;
        ribbons = rd32(m + 32 + 12 * ord[3] + 8) ^ key;
    }
    u32 met_loc = (misc0 >> 8) & 0xFF, origins = misc0 >> 16, met_lv = origins & 0x7F, met_game = (origins >> 7) & 15;
    u32 ot_female = origins >> 15;
    sum_load();
    on_screen = 1;
    u32 page = 0;
    for (;;) {
        hide_people(); hide_menu_objs(); text_off();
        ink_area(0, 0, 29, 19, 13);
        sum_page_bgs(page);
        char line[96], *o;
        /* PrintSummaryWindowHeaderText */
        static const u8 ACTION[4] = { T_S_HDR_CANCEL, 0, T_S_HDR_INFO, T_S_HDR_INFO };
        o = cat(line, "\x03\x02"); o = colour(o, 13); sgw(o, T_S_PAGE0 + page); sum_print(0, 0, line);
        if (ACTION[page]) {
            sum_tile(5, 15, 23, 0); sum_tile(6, 15, 24, 0);
            o = colour(line, 13); sgw(o, ACTION[page]); sum_print(200, 0, line);
        }
        /* the left panel (sub_809FAC8, sub_80A0958, sub_80A0A2C) */
        u32 dex = AT(PKF(180))[2 * (d.species - 1)] | AT(PKF(180))[2 * (d.species - 1) + 1] << 8;
        if (dex && dex <= 202) {
            sum_tile(2, d.shiny ? 8 : 15, 1, 2);
            o = colour(line, d.shiny ? 8 : 13); dec_n(o, dex, 3); sum_print(17, 16, line);
        }
        o = colour(line, 13); mon_name(o, m); sum_print(8, 96, line);
        o = colour(line, 13); o = cat(o, "\x03\x07/"); species_name(o, d.species); sum_print(0, 112, line);
        o = colour(line, 13); *o++ = '\x01'; *o++ = 0x34; num(o, m[0x54]); sum_print(24, 128, line);
        if (d.species != 29 && d.species != 32) {
            u32 gd = gender_of(m, d.species);
            if (gd < 2) { o = colour(line, gd ? 12 : 11); sgw(o, gd ? T_S_FEMALE : T_S_MALE); sum_print(56, 128, line); }
        }
        if (!show_picture(d.species, d.shiny, 8, 32)) show_icon(0, d.species, 24, 48);
        else {                                             /* (the picture in palette 4, as the game has it) */
            OAM16[99 * 4 + 2] = (OAM16[99 * 4 + 2] & 0x0FFF) | 4 << 12;
            OAM16[99 * 4 + 1] |= 1 << 12;                  /* (facing the other way, as the game shows it here) */
            for (u32 i = 0; i < 16; i++) PAL_OB_MEM[16 * 4 + i] = PAL_OB_MEM[16 * 15 + i];
            lz_vram(S_SUM_TYPES_PAL, PAL_OB_MEM + 16 * 13);
        }
        OAM16[98 * 4 + 0] = 128; OAM16[98 * 4 + 1] = 0x1FE | 1 << 14;              /* the ball (16 x 16 at (-2, 128)) */
        OAM16[98 * 4 + 2] = SUM_BALL_TILE | 3 << 10 | 3 << 12;
        OAM16[97 * 4 + 0] = 22 | 1 << 14; OAM16[97 * 4 + 1] = 44 | 1 << 14;     /* the markings (sub_80A1D84) */
        OAM16[97 * 4 + 2] = (SUM_MARKS_TILE + 4 * (m[0x1B] & 15)) | 2 << 12;
        if (page == 0) {                                   /* POKeMON INFO */
            sgw(line, T_TYPE); sum_print(88, 48, line);
            sum_tile(0, 15, 22, 4); sum_tile(2, 15, 23, 4);
            o = colour(line, 13); o = sgw(o, T_S_OT); o = colour(o, ot_female ? 10 : 9); gname(o, m + 0x14, 7); sum_print(88, 32, line);
            o = colour(line, 13); dec_n(o, rd16(m + 4), 5); sum_print(193, 32, line);
            const u8 *types = AT(PKF(164)) + 2 * d.species;
            sum_type_icon(0, types[0], 120, 48);
            if (types[1] != types[0]) sum_type_icon(1, types[1], 160, 48);
            u32 ab = AT(PKF(84))[2 * d.species + (d.alt_ability && AT(PKF(84))[2 * d.species + 1] ? 1 : 0)];
            o = colour(line, 13); gname(o, AT(PKF(80)) + 13 * ab, 12); sum_print(88, 72, line);
            { const u8 *t = AT(PKF(168)); if (ab < rd32(t)) { gconv(line, line + 95, AT(rd32(t + 4 + 4 * ab)), 0); sum_print(88, 88, line); } }
            /* PokemonSummaryScreen_PrintTrainerMemo */
            o = colour(line, 14); o = gname(o, AT(PKF(92)) + 8 * d.nature, 8); o = colour(o, 1);
            if (d.nature != 1 && d.nature != 21) o = sgw(o, T_S_SPACE);         /* (not BOLD, GENTLE) */
            o = sgw(o, T_S_NATURE);
            const u8 *me = player_name();
            u32 mine = rd16(m + 4) == rd16((const u8 *)blob_words + 12);
            for (u32 i = 0; mine && i < 7; i++) { if (m[0x14 + i] != me[i]) mine = 0; if (me[i] == 0xFF) break; }
            u32 trade = mine ? met_loc >= 88 : (!(met_game == 1 || met_game == 2 || met_game == 3) || (met_loc != 0xFF && met_loc >= 88));
            if (!mine && met_loc == 0xFF && (met_game >= 1 && met_game <= 3)) {
                *o++ = '\x01'; *o++ = 0x34; o = colour(o, 14); o = num(o, met_lv ? met_lv : 5); o = colour(o, 1); o = sgw(o, T_S_COMMA);
                *o++ = '\n'; sgw(o, T_S_FATEFUL);
            } else if (trade) { *o++ = '\n'; sgw(o, T_S_TRADE); }
            else {
                *o++ = '\x01'; *o++ = 0x34; o = colour(o, 14); o = num(o, met_lv ? met_lv : 5); o = colour(o, 1); o = sgw(o, T_S_COMMA);
                *o++ = '\n'; o = colour(o, 14);
                if (met_loc < 88) { const u8 *pl = AT(PKF(172)); o = gconv(o, o + 40, AT(rd32(pl + 4 + 4 * met_loc)), 0); }
                o = colour(o, 1); sgw(o, met_lv ? (mine ? T_S_MET : T_S_MET2) : T_S_EGG2);
            }
            sum_print(88, 112, line);
        } else if (page == 1) {                            /* POKeMON SKILLS */
            o = colour(line, 13); o = sgw(o, T_S_EXP); sum_print(88, 112, line);
            o = colour(line, 13); o = sgw(o, T_S_NEXT); sum_print(88, 128, line);
            static const u8 LBL[6] = { T_S_HP, T_S_ATK, T_S_DEF, T_S_SPATK, T_S_SPDEF, T_S_SPEED };
            for (u32 i = 0; i < 6; i++) { o = colour(line, 13); sgw(o, LBL[i]); sum_centered(i < 3 ? 11 : 22, 7 + 2 * (i % 3 == 0 ? 0 : i % 3), i < 3 ? 42 : 36, line); }
            item_name(line, d.item); if (!d.item) sgw(line, T_S_NONE); sum_print(88, 32, line);
            u32 nrib = 0;
            for (u32 k = 0; k < 15; k += 3) nrib += (ribbons >> k) & 7;
            for (u32 k = 15; k < 27; k++) nrib += (ribbons >> k) & 1;
            if (!nrib) sgw(line, T_S_NONE);
            else { o = sgw(line, T_S_RIBBONS); o -= 4; o = dec_n(o, nrib, 2); *o = 0; }
            sum_print(168, 32, line);
            num(line, d.exp); sum_right(29, 14, line);
            static const u8 STAT_AT[5] = { 0x5A, 0x5C, 0x60, 0x62, 0x5E };
            static const u8 SX[5] = { 16, 16, 27, 27, 27 }, SY[5] = { 9, 11, 7, 9, 11 }, SW[5] = { 50, 50, 18, 18, 18 };
            for (u32 i = 0; i < 5; i++) { num(line, rd16(m + STAT_AT[i])); sum_centered(SX[i], SY[i], SW[i], line); }
            o = num_to(line, rd16(m + 0x56), 24); o = cat(o, "/"); num_to(o, rd16(m + 0x58), 48);
            sum_print(126, 56, line);
            /* DrawExperienceProgressBar: the points to the next level, and the bar's eight tiles */
            const u32 *exp = (const u32 *)AT(PKF(156));
            u32 lv = m[0x54], rate = AT(PKF(160))[d.species], ticks = 0, to_next = 0;
            if (lv < 100 && rate < 6) {
                u32 next = exp[101 * rate + lv + 1], cur = exp[101 * rate + lv];
                to_next = next - d.exp;
                u32 since = d.exp - cur, span = next - cur;
                while (ticks < 64 && (ticks + 1) * span <= since * 64) ticks++;     /* (since * 64 / span, no divide) */
                if (!ticks && since) ticks = 1;
            }
            num(line, to_next); sum_right(29, 16, line);
            volatile u16 *bar = VRAM16(0x4CAA);
            for (u32 i = 0; i < 8; i++) { u32 f = ticks > 8 * i ? ticks - 8 * i : 0; bar[i] = 0x2062 + (f >= 8 ? 8 : f); }
        } else {                                           /* BATTLE MOVES, CONTEST MOVES */
            for (u32 i = 0; i < 4; i++) {
                u32 mv = d.moves[i], y = 4 + 2 * i;
                if (!mv) { o = colour(line, 13); sgw(o, T_S_ONEDASH); sum_print(120, 8 * y, line); sgw(line, T_S_TWODASH); sum_print(208, 8 * y, line); continue; }
                u32 type = page == 2 ? (mv < 355 ? AT(PKF(132))[mv] : 0) : (mv < 355 ? AT(PKF(176))[mv] : 0) + 18;
                sum_type_icon(i, type, 87, 8 * y);
                o = colour(line, 13); move_name(o, mv); sum_print(120, 8 * y, line);
                sum_tile(1, 15, 24, y);
                u32 base = mv < 355 ? AT(PKF(88))[mv] : 0, mx = base + ((base * 205) >> 10) * ((d.ppup >> (2 * i)) & 3);
                o = num_to(line, d.pp[i], 14); o = cat(o, "/"); num_to(o, mx, 32);
                sum_print(200, 8 * y, line);
            }
        }
        DISPCNT = 0x1F40;
        u32 p;
        do { wait_vblank(); p = pressed(); } while (!(p & (K_LEFT | K_RIGHT | K_A | K_B)));
        if (p & K_B) break;
        if ((p & K_A) && page == 0) break;                 /* (A: CANCEL on the first page) */
        if (p & K_RIGHT) page = page == 3 ? 3 : page + 1;
        if (p & K_LEFT) page = page ? page - 1 : 0;
        for (u32 k = 0; k < 4; k++) OAM16[(110 + k) * 4] = 0x200;
    }
    for (u32 k = 0; k < 4; k++) OAM16[(110 + k) * 4] = 0x200;
    OAM16[97 * 4] = 0x200; OAM16[98 * 4] = 0x200; OAM16[99 * 4] = 0x200;
    text_off();
    return 1;
}

/* ---------------------------------------------------------------- the PC (in memory: the build fills it) */
static void use_pc_storage(void);
static void use_pc(void)
{
    if (power_out) { say(ts(SX_PC_OUT)); return; }
    /* data/scripts/pc.inc: "booted up the PC.", "Which PC should be accessed?" (ScriptMenu_CreatePCMenu: its
     * window at (0, 0), 8 tiles of text; here SOMEONE'S PC and LOG OFF, the lobby having no PC of yours) */
    game_say(T_PC_BOOT, 0, "You booted up the PC.");
    for (;;) {
        { static PERSIST char q[80]; const u8 *g = gtext(T_PC_WHICH); if (g) { gconv(q, q + 79, g, 0); say_lines(q); } }
        char pcs[2][48];
        gword(pcs[0], T_PC_SOMEONE, "SOMEONE'S PC"); gword(pcs[1], T_PC_LOGOFF, "LOG OFF");
        frame_std(0, 0, 10, 5);
        draw_str(8, 8, pcs[0]); draw_str(8, 24, pcs[1]);
        u32 at = 0; int pick = -1;
        while (pick < 0) {
            cursor_box(7, 8 + 16 * at, 80, 23 + 16 * at);
            wait_vblank();
            u32 p = pressed();
            if (p & (K_UP | K_DOWN)) at ^= 1;
            if (p & K_A) pick = at;
            if (p & K_B) pick = 1;
        }
        cursor_off(); text_off();
        if (pick == 1) return;
        game_say(T_PC_SOMEONES, 0, "Accessed someone's PC.");
        game_say(T_PC_OPENED, 0, "POK@MON Storage System opened.");
        use_pc_storage();
    }
}

static void use_pc_storage(void)
{
    for (;;) {
        char items[3][48], help[3][128];
        const char *hp[3] = { help[0], help[1], help[2] };
        gword(items[0], T_WITHDRAW, "WITHDRAW POK@MON"); gword(items[1], T_DEPOSIT, "DEPOSIT POK@MON"); gword(items[2], T_SEE_YA, "SEE YA!");
        gword_n(help[0], 128, T_WITHDRAW_HELP, "Move POK@MON stored in BOXES to\nyour party.");
        gword_n(help[1], 128, T_DEPOSIT_HELP, "Store POK@MON in your party in BOXES.");
        gword_n(help[2], 128, T_SEE_YA_HELP, "Return to the previous menu.");
        int c = window_menu(0, 0, 13, items, 3, 0, hp);
        if (c == 0) {
            if (!box_count) { say("There are no POK@MON in the BOX."); continue; }
            if (PARTY_COUNT >= 6) { game_say(T_PARTY_FULL, 0, "Your party is full!"); continue; }
            int i = list_mons("Which one will you take?", box, box_count, 0);
            if (i < 0) continue;
            memcpy(PARTY + 100 * PARTY_COUNT, box + 100 * i, 100); PARTY_COUNT++;
            for (u32 k = i; k + 1 < box_count; k++) memcpy(box + 100 * k, box + 100 * (k + 1), 100);
            box_count--;
        } else if (c == 1) {
            if (PARTY_COUNT <= 1) { game_say(T_LAST_POKE, 0, "That's your last POK@MON!"); continue; }
            if (box_count >= 30) { game_say(T_BOX_FULL, 0, "The BOX is full."); continue; }
            char t[48]; gword(t, T_CHOOSE_POKE, "Choose a POK@MON.");
            int i = choose_mon(t, PARTY, PARTY_COUNT, 0);
            back_to_room();
            if (i < 0) continue;
            memcpy(box + 100 * box_count, PARTY + 100 * i, 100); box_count++;
            for (u32 k = i; k + 1 < PARTY_COUNT; k++) memcpy(PARTY + 100 * k, PARTY + 100 * (k + 1), 100);
            PARTY_COUNT--;
        } else return;
    }
}

/* ---------------------------------------------------------------- the START menu (start_menu.c's window) */
static void start_menu(void)
{
    char items[2][48];
    gword(items[0], T_POKEMON, "POK@MON"); gword(items[1], T_EXIT, "EXIT");
    u32 sel = 0, drawn = 0;
    for (;;) {
        if (!drawn) { frame_std(22, 0, 29, 2 * 2 + 3); for (u32 i = 0; i < 2; i++) draw_str(184, 16 + 16 * i, items[i]); drawn = 1; }
        cursor_box(183, 16 + 16 * sel, 232, 31 + 16 * sel);
        wait_vblank();
        u32 p = pressed();
        if (p & (K_UP | K_DOWN)) sel ^= 1;
        if (p & (K_B | K_START)) break;
        if (p & K_A) {
            if (sel == 1) break;
            cursor_off(); text_off();
            party_menu();
            back_to_room();
            drawn = 0;
        }
    }
    cursor_off();
    text_off();
}

static void heal_party(u8 *party, u32 n)
{
    for (u32 i = 0; i < n; i++) {
        u8 *m = party + 100 * i;
        m[0x56] = m[0x58]; m[0x57] = m[0x59];                    /* HP back to full */
        m[0x50] = m[0x51] = m[0x52] = m[0x53] = 0;              /* no status */
    }
}

static void heal(void)                                 /* the nurse, in the game's words */
{
    if (!gtext(T_NURSE_WELCOME)) {
        heal_party(PARTY, PARTY_COUNT);
        say("Your POK@MON are rested and ready.\nGood luck in the CABLE CLUB!");
        return;
    }
    if (!game_ask(T_NURSE_WELCOME, 0, "")) { game_say(T_NURSE_BYE, 0, ""); return; }
    { static PERSIST char buf[200]; gconv(buf, buf + sizeof buf, gtext(T_NURSE_OKAY), 0); say_pages(buf, 0); }
    for (u32 f = 0; f < 100; f++) wait_vblank();         /* (the machine's little tune) */
    heal_party(PARTY, PARTY_COUNT);
    game_say(T_NURSE_THANKS, 0, "");
    if (story_done & 4) say(ts(SX_NURSE_PASSED));
    game_say(T_NURSE_BYE, 0, "");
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

volatile u32 lobby_phase;                             /* 1 while a room waits for the other GBA (the rehearsal watches) */
static void please_wait(void)                         /* "Please wait. ... B Button: Cancel" */
{
    lobby_phase = 1;
    static char buf[120];
    const u8 *g = gtext(T_PLEASE_WAIT);
    if (g) gconv(buf, buf + sizeof buf, g, 0); else cat(buf, "Please wait.\nOn the other GBA, talk to the attendant.");
    say_lines(buf);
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
    if (!game_ask(T_RECORD_WELCOME, 0, "This is the RECORD CORNER. Mix your\nrecords with a friend's RUBY or SAPPHIRE.\fWould you like to mix records?")) {
        game_say(T_COME_AGAIN, 0, "Please come again."); return;
    }
    fresh_link_engines();
    mix_shown = 0xFF;
    please_wait();
    u32 st = mix_lobby_run(pressed, mix_status);
    text_off();
    if (st < 2) { say("The link was never made.\nCome back any time."); return; }
    const u8 *r = mix_received();
    u32 bases = 0, first = 0xFF;
    for (u32 i = 0; i < 20; i++)
        if (r[0xA0 * i]) { if (first == 0xFF) first = i; bases++; }
    react = 3;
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
    if (!game_ask(T_TRADE_WELCOME, 0, "Welcome to the CABLE CLUB! Trade with\na friend's RUBY or SAPPHIRE here.\fWould you like to trade POK@MON?")) {
        game_say(T_COME_AGAIN, 0, "Please come again."); return;
    }
    int pick = choose_mon("Which POK@MON will you offer?", PARTY, PARTY_COUNT, 0);
    back_to_room();
    if (pick < 0) { game_say(T_COME_AGAIN, 0, "Please come again."); return; }
    fresh_link_engines();
    cur_pick = pick;
    { struct mon d; mon_read(PARTY + 100 * pick, &d); react_species = d.species; }
    shown_state = 0xFF;
    please_wait();
    link_run();
    clear_text();
    char msg[90], *o;
    if (traded) {
        react = 1;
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
static PERSIST u8 evq[EVQ][88];
static volatile u32 ev_head, ev_tail;
static PERSIST u8 foe_party[600];
static u32 field[4] = { 0xFF, 0xFF, 0xFF, 0xFF };   /* each battler's party slot */
static int mon_hp[2][6];                            /* [0] the game's side, [1] ours */
static u32 battle_dirty, msg_frames;
volatile u32 colo_asking, colo_st;       /* (read from outside too: the rehearsal watches them) */
static PERSIST char msg_now[160];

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

/* ---- the battle screen, as the game draws a link battle (battle_bg.c: the text box, the building
 * background; battle_interface.c: the health boxes). With the game's screens missing (the lobby's own
 * look), plain windows instead. */
#define BG1VOFS REG16(0x04000016)
#define HB_TILE 0                                   /* OBJ tiles for the health boxes (the people's, meanwhile) */
static u32 battle_shown;                            /* 1: the battle screen is up */
static void battle_load(void)
{
    blank_screen();
    if (have_screens()) {
        lz_vram(S_TB_TILES, VRAM16(0));
        lz_vram(S_TB_MAP, VRAM16(26 * 0x800));
        lz_vram(S_TB_PAL, PAL_BG_MEM);
        lz_vram(S_BG_TILES, VRAM16(0x4000));
        lz_vram(S_BG_MAP, VRAM16(28 * 0x800));
        lz_vram(S_BG_PAL, PAL_BG_MEM + 32);
        lz_vram(S_HB_PAL, PAL_OB_MEM + 16 * 10);          /* (the boxes' tiles: battle_box, one copy each) */
        lz_vram(S_HPBAR_PAL, PAL_OB_MEM + 16 * 7);         /* (gUnknown_08D1214C: the bars') */
        BG1CNT = 0 << 2 | 26 << 8 | 2 << 14 | 1;           /* the text box: 32 x 64, three layouts */
        BG3CNT = 1 << 2 | 28 << 8 | 1 << 14 | 3;           /* the background */
        BG1VOFS = 0;
    }
    screen_text_palette();
    { volatile u16 *p13 = PAL_BG_MEM + 16 * 13; p13[9] = 0x294A; p13[10] = 0x5EF7; }
    if (have_screens()) {                               /* ApplyPlayerChosenFrameToBattleMenu: the window frame (the
                                                         * player's, here the first) at tiles 0x12 and 0x22, its
                                                         * palette in 1, and four colours of palette 5 */
        copy16(VRAM16(32 * 0x12), AT(PKF(56)), 9 * 32);
        copy16(VRAM16(32 * 0x22), AT(PKF(56)), 9 * 32);
        for (u32 i = 0; i < 9 * 16; i++) {                 /* (the first set's clear pixels end up colour 15 in Ruby, */
            volatile u16 *q = VRAM16(32 * 0x12) + i; u16 w = *q;   /* as its VRAM showed: so the action window's edge) */
            for (u32 sh = 0; sh < 16; sh += 4) if (!((w >> sh) & 15)) w |= 15 << sh;
            *q = w;
        }
        copy16(PAL_BG_MEM + 16, AT(PKF(60)), 32);
        PAL_BG_MEM[92] = 0x7FE0; PAL_BG_MEM[93] = 0x2529; PAL_BG_MEM[94] = 0x7FFF; PAL_BG_MEM[95] = 0x675A; }
    load_icon_palettes();
    OAM16[3] = 0x80; OAM16[7] = 0; OAM16[11] = 0; OAM16[15] = 0x80;      /* affine matrix 0: twice the size */
    DISPCNT = 0x0100 | (have_screens() ? 0x0200 | 0x0800 : 0) | 0x1000 | 0x0040;
    if (!have_screens()) PAL_BG_MEM[0] = 0x6F7B;
    battle_shown = 1;
}

/* ---- the health boxes and the Pokemon, ported from battle_interface.c and battle_gfx_sfx_util.c: the
 * same sprites at the same places, the text drawn by the game's own rules (text.c, font 4: each glyph's
 * columns up to its width, its empty pixels in the background colour) into a strip of 8 x 16 cells, then
 * copied into the box's tiles where the game copies it; the bars from the game's own parts.
 * Positions are the game's (from this GBA's side): 0 ours, 1 theirs, 2 our second, 3 their second. */
static const u8 *bpart(u32 k) { return AT(rd32((const u8 *)AT(PKF(184)) + 4 * k)); }
#define HB_ELEM(n) (bpart(0) + 32 * (n))
#define HB_BAR_TILE 256                              /* each position's bar sprite: 9 tiles */
#define BACK_TILE 768                                /* our Pokemon's back pictures: 64 tiles each */
static PERSIST u8 hb_strip[7 * 64];
static u32 hb_x, hb_fg, hb_bg, hb_sh, hb_spacing;
static void hb_px(u32 x, u32 y, u32 c)
{
    if (x >= 56) return;
    u8 *t = hb_strip + (x >> 3) * 64 + (y >> 3) * 32 + (y & 7) * 4 + ((x & 7) >> 1);
    *t = (x & 1) ? (*t & 0x0F) | c << 4 : (*t & 0xF0) | c;
}
static void hb_glyph(u32 code)                       /* text.c DrawGlyphTiles, font 4 */
{
    u32 w = hb_spacing ? hb_spacing : AT(PKF(140))[code];
    const u8 *g = AT(PKF(136)) + 32 * code;
    for (u32 col = 0; col < w && col < 8; col++)
        for (u32 row = 0; row < 16; row++) {
            u32 v = (g[2 * row] | g[2 * row + 1] << 8) >> (2 * col) & 3;
            hb_px(hb_x + col, row, v == 1 ? hb_fg : v == 2 ? hb_sh : hb_bg);
        }
    hb_x += w;
}
static void hb_skip_to(u32 x) { while (hb_x < x) { for (u32 r = 0; r < 16; r++) hb_px(hb_x, r, hb_bg); hb_x++; } }
static void hb_number(u32 n, u32 align)              /* ConvertIntToDecimalString, right-aligned to align */
{
    char d[6]; u32 k = 0, w = 0;
    do { u32 q = 0; while ((q + 1) * 10 <= n) q++; d[k++] = (char)(n - 10 * q); n = q; } while (n && k < 5);
    for (u32 i = 0; i < k; i++) w += AT(PKF(140))[0xA1 + d[i]];
    if (align > w) hb_skip_to(hb_x + align - w);
    while (k) hb_glyph(0xA1 + d[--k]);
}
static void hb_start(u32 fg, u32 bg)                 /* (what the game's buffer holds where a line ends: its
                                                      * background, from the lines before) */
{ hb_x = 0; hb_fg = fg; hb_bg = bg; hb_sh = 3; hb_spacing = 0; for (u32 i = 0; i < sizeof hb_strip; i++) hb_strip[i] = (u8)(bg * 0x11); }
static void hb_obj(u32 tile, const u8 *src) { copy16(VRAM16(0x10000 + 32 * tile), src, 32); }

static u32 bpos(u32 battler) { return (battler & 1) ? (battler == 1 ? 0 : 2) : (battler == 0 ? 1 : 3); }
static const u8 HB_XY[2][4][2] = {                  /* sub_8043F44: each box's centre */
    { { 158, 88 }, { 44, 30 }, { 0, 0 }, { 0, 0 } },
    { { 159, 77 }, { 44, 19 }, { 171, 102 }, { 32, 44 } } };
static const u8 BATTLER_XY[2][4][2] = {              /* gUnknown_0837F578: each Pokemon's centre */
    { { 72, 80 }, { 176, 40 }, { 48, 40 }, { 112, 80 } },
    { { 32, 80 }, { 200, 40 }, { 90, 88 }, { 152, 32 } } };

static u8 oam_y0[22];                                /* (OAM 100-121: where each was put, for the bounce) */
static void oam_put(u32 slot, int x, int y, u32 shape, u32 size, u32 tile, u32 prio, u32 pal)
{
    if (slot >= 100 && slot < 122) oam_y0[slot - 100] = (u8)y;
    OAM16[slot * 4 + 0] = (y & 0xFF) | shape << 14;
    OAM16[slot * 4 + 1] = (x & 0x1FF) | size << 14;
    OAM16[slot * 4 + 2] = tile | prio << 10 | pal << 12;
}

/* without the game's screens (the lobby's own look): a plain window with the name, level, bar and HP */
static void battle_box_plain(u32 battler, int x, int y, int large)
{
    const u8 *m = bmon(battler);
    if (!m) return;
    frame_std(x >> 3, y >> 3, (x >> 3) + 12, (y >> 3) + 4);
    ink_c = 9; shade_c = 10;
    char line[48], *o = bname(line, battler, 0);
    draw_str(x + 14, y + 3, line);
    o = num(line, m[0x54]);
    draw_str(x + (large ? 86 : 82), y + 3, line);
    int hp = mon_hp[battler & 1][field[battler]], mx = rd16(m + 0x58);
    bar(x + (large ? 50 : 42), y + 17, hp, mx);
    if (large) { o = num(line, hp < 0 ? 0 : hp); o = cat(o, "/"); num(o, mx); draw_str(x + 98 - str_width(line), y + 22, line); }
    dark_text();
}

/* a health box: its bar's sprites first (OAM 104 + 2k: the game gives the bar the higher subpriority, so
 * it shows through the box's gap), then the box's two (OAM 112 + 2k), then its contents */
static void battle_box(u32 battler, u32 dbl)
{
    u32 pos = bpos(battler), k = pos, side = pos & 1, base = 112 + 2 * k, bar = 104 + 2 * k;
    OAM16[base * 4] = OAM16[(base + 1) * 4] = OAM16[bar * 4] = OAM16[(bar + 1) * 4] = 0x200;
    if (side) OAM16[(120 + (pos >> 1)) * 4] = 0x200;
    const u8 *m = bmon(battler);
    if (!m || !have_screens() || !PKF(184)) return;
    struct mon d; mon_read(m, &d);
    u32 tile = dbl ? (side ? 128 + 64 * (pos >> 1) : 64 * (pos >> 1)) : (side ? 128 : 0);
    if (dbl) {                                           /* (gBattleWindowSmall2Gfx / Small3Gfx, one per box) */
        u32 n = inflate_raw(bpart(side ? 5 : 4), ICONBUF, 8192);
        icon_chunk_loaded = -1;
        copy16(VRAM16(0x10000 + 32 * tile), ICONBUF, n);
    } else lz_vram(side ? S_HB_SMALL : S_HB_LARGE, VRAM16(0x10000 + 32 * tile));
    int cx = HB_XY[dbl][pos][0], cy = HB_XY[dbl][pos][1];
    int big = !dbl && !side;                             /* (ours in a single battle: 64 x 64 each, with HP and EXP) */
    if (big) {                                           /* (made 64 x 32, then squared: its corner stays 16 up) */
        oam_put(base, cx - 32, cy - 16, 0, 3, tile, 1, 10); oam_put(base + 1, cx + 32, cy - 16, 0, 3, tile + 64, 1, 10); }
    else { oam_put(base, cx - 32, cy - 16, 1, 3, tile, 1, 10); oam_put(base + 1, cx + 32, cy - 16, 1, 3, tile + 32, 1, 10); }
    /* its bar: a sprite of its own (gSpriteTemplates_820A56C, subsprites 32 x 8 at -16 and +16 from its centre) */
    u32 bt = HB_BAR_TILE + 9 * pos, bx = cx + (side ? 8 : 16);
    oam_put(bar, bx - 16, cy, 1, 1, bt, 1, 7);
    oam_put(bar + 1, bx + 16, cy, 1, 1, bt + 4, 1, 7);
    if (side) {                                          /* (theirs: an 8 x 8 more at -32, for the caught mark: not in link battles) */
        static const u8 zero[32];
        hb_obj(bt + 8, zero);
        oam_put(120 + (pos >> 1), bx - 32, cy, 0, 0, bt + 8, 1, 7);
    }
    hb_obj(bt, HB_ELEM(1)); hb_obj(bt + 1, HB_ELEM(2));                /* ("HP": no status) */
    int hp = mon_hp[battler & 1][field[battler]], mx = rd16(m + 0x58);
    if (hp < 0) hp = 0;
    u32 fill = 0;                                        /* CalcBarFilledPixels, 48 pixels */
    while (fill < 48 && (fill + 1) * (u32)mx <= (u32)hp * 48) fill++;
    if (!fill && hp > 0) fill = 1;
    u32 part = fill > 24 ? 3 : fill > 9 ? 0x2F : 0x38;
    for (u32 i = 0; i < 6; i++) { u32 f = fill > 8 * i ? fill - 8 * i : 0; hb_obj(bt + 2 + i, HB_ELEM(part + (f > 8 ? 8 : f))); }
    for (u32 i = 0; i < 3; i++) hb_obj(tile + (big ? 0x1A : side ? 0x11 : 0x12) + i, HB_ELEM(0x27));   /* (no status icon) */
    /* the name, then the gender (sub_80451A0): only the cells' lower halves, the upper ones its blank part */
    static const u8 NAME_AT[3][7] = { { 2, 3, 4, 5, 6, 7, 64 }, { 1, 2, 3, 4, 5, 6, 7 }, { 2, 3, 4, 5, 6, 7, 32 } };
    const u8 *at = NAME_AT[big ? 0 : side ? 1 : 2];
    hb_start(1, 2);
    { char nm[24], *e = mon_name(nm, m); *e = 0;
      for (const char *c = nm; *c; c++) hb_glyph(*c == '\x01' ? (u8)*++c : code_of(*c)); }
    hb_sh = 2;
    u32 g = gender_of(m, d.species);
    if (g == 0) { hb_fg = 0xB; hb_glyph(0xB5); }
    else if (g == 1) { hb_fg = 0xA; hb_glyph(0xB6); }
    hb_skip_to(0x37);
    for (u32 i = 0; i < 7; i++) { hb_obj(tile + at[i], HB_ELEM(0x2B)); hb_obj(tile + at[i] + 8, hb_strip + 64 * i + 32); }
    /* the level (sub_8043FC0): "Lv" (the font's colon), then its digits, to 15 pixels */
    static const u8 LV_AT[3][2] = { { 74, 75 }, { 41, 42 }, { 42, 43 } };
    const u8 *lv = LV_AT[big ? 0 : side ? 1 : 2];
    hb_start(1, 2);
    if (m[0x54] >= 100) hb_number(100, 0);
    else { hb_skip_to(1); hb_spacing = 4; hb_glyph(0xF0); hb_spacing = 0; hb_number(m[0x54], 0); }
    hb_skip_to(15);
    hb_obj(tile + lv[0], hb_strip + 32); hb_obj(tile + lv[1], hb_strip + 64 + 32);
    if (!big) return;
    /* the HP, as numbers (UpdateHpTextInHealthbox): the current to 19 pixels and "/", then the most to 15 */
    hb_start(1, 2); hb_number(hp, 19); hb_glyph(0xBA);
    hb_obj(tile + 31, hb_strip + 32); hb_obj(tile + 88, hb_strip + 96); hb_obj(tile + 89, hb_strip + 160);
    hb_start(1, 2); hb_number(mx, 15);
    hb_obj(tile + 90, hb_strip + 32); hb_obj(tile + 91, hb_strip + 96);
    /* and the experience bar (sub_8045D58 case 1): 64 pixels */
    const u32 *exp = (const u32 *)AT(PKF(156));
    u32 lvl = m[0x54], rate = AT(PKF(160))[d.species], ticks = 0;
    if (lvl < 100 && rate < 6) {
        u32 next = exp[101 * rate + lvl + 1], cur = exp[101 * rate + lvl], since = d.exp - cur, span = next - cur;
        while (ticks < 64 && (ticks + 1) * span <= since * 64) ticks++;
        if (!ticks && since) ticks = 1;
    }
    for (u32 i = 0; i < 8; i++) {
        u32 f = ticks > 8 * i ? ticks - 8 * i : 0;
        hb_obj(tile + (i < 4 ? 0x24 + i : 92 + i), HB_ELEM(0xC + (f > 8 ? 8 : f)));
    }
}

/* a Pokemon on the field: ours from behind (its back picture, gMonBackPicCoords' offset); theirs as its
 * icon at twice the size, where its front picture would stand (their pictures aren't in the lobby: all
 * 386 wouldn't fit in the GBA's memory) */
static void battle_icon(u32 battler, u32 dbl)
{
    u32 pos = bpos(battler), slot = pos;
    OAM16[(100 + slot) * 4] = 0x200;
    const u8 *m = bmon(battler);
    if (!m || mon_hp[battler & 1][field[battler]] <= 0) return;
    struct mon d; mon_read(m, &d);
    int cx = BATTLER_XY[dbl][pos][0], cy = BATTLER_XY[dbl][pos][1];
    if (!(pos & 1) && have_data() && PKF(184)) {
        const u8 *t = bpart(6);
        for (u32 i = 0, n = rd32(t); i < n; i++) {
            const u8 *e = t + 4 + 12 * i;
            if (rd16(e) != d.species || e[2] != d.shiny) continue;
            register const u8 *src asm("r0") = AT(rd32(e + 4));
            register u8 *dst asm("r1") = ICONBUF;
            asm volatile("swi 0x11" : "+r"(src), "+r"(dst) : : "r2", "r3", "memory");
            icon_chunk_loaded = -1;
            u32 tile = BACK_TILE + 64 * (pos >> 1), pal = 8 + (pos >> 1);
            copy16(VRAM16(0x10000 + 32 * tile), ICONBUF, 2048);
            copy16(PAL_OB_MEM + 16 * pal, AT(rd32(e + 8)), 32);
            oam_put(100 + slot, cx - 32, cy + e[3] - 32, 0, 3, tile, 2, pal);
            return;
        }
    }
    int yo = 0;
    if (have_data() && PKF(184) && d.species < 440) yo = (int)bpart(2)[d.species] - (int)bpart(3)[d.species];
    show_icon(slot, d.species, 0, 0);
    OAM16[(100 + slot) * 4 + 2] |= 2 << 10;                             /* behind the boxes and the text */
    OAM16[(100 + slot) * 4 + 0] = ((cy + yo - 32) & 0xFF) | 0x300;     /* affine, double-size: 64 x 64 */
    OAM16[(100 + slot) * 4 + 1] = ((cx - 32) & 0x1FF) | 2 << 14 | 0 << 9;
}

/* the text box's own words: white on its blue, two lines at (16, 120) as the game writes them */
static void battle_text(const char *s)
{
    if (have_screens()) { BG1VOFS = 0; ink_area(1, 15, 28, 18, 13); white_text(); draw_str(16, 120, s); dark_text(); }
    else say_lines(s);
}

static void draw_battle(void)
{
    if (!battle_shown) battle_load();
    text_off();
    u32 dbl = colo_info(2);
    if (have_screens() && PKF(184))
        for (u32 b = 0; b < (dbl ? 4u : 2u); b++) { battle_box(b, dbl); battle_icon(b, dbl); }
    else if (!dbl) {                                    /* (the lobby's own look: plain windows, as before) */
        battle_box_plain(0, 10, 12, 0); battle_box_plain(1, 126, 72, 1);
        battle_icon(0, dbl); battle_icon(1, dbl);
    } else {
        battle_box_plain(0, 12, 4, 0); battle_box_plain(2, 0, 30, 0);
        battle_box_plain(1, 128, 62, 0); battle_box_plain(3, 140, 86, 0);
        for (u32 b = 0; b < 4; b++) battle_icon(b, dbl);
    }
    if (msg_now[0]) battle_text(msg_now);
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

/* the battle's menus, where the game has them: FIGHT / BAG / POKEMON / RUN beside "What will ... do?"
 * (the text box's second layout), the moves with their PP and type (its third) */
/* the one choosing bobs, its box and itself (battle_main.c DoBounceEffect, objc_dp11b_pingpong: y2 =
 * Sin(phase, 1) + 1, the phase 7 on each frame, the box's from 0x80 and the Pokemon's from 0xC0) */
static int bounce_b = -1;
static u8 bounce_ph[2];
static int bounce_y(u32 ph) { return ph == 64 ? 2 : ph <= 128 ? 1 : 0; }   /* (gSineTable's sign, its peak 256) */
static void bounce_set(u32 slot, int dy)
{
    if ((OAM16[slot * 4] & 0x300) == 0x200) return;       /* (hidden) */
    OAM16[slot * 4] = (OAM16[slot * 4] & ~0xFF) | ((oam_y0[slot - 100] + dy) & 0xFF);
}
static void bounce_tick(void)
{
    if (bounce_b < 0) return;
    u32 pos = bpos((u32)bounce_b), k = pos;
    int dy = bounce_y(bounce_ph[0]);
    bounce_set(112 + 2 * k, dy); bounce_set(113 + 2 * k, dy); bounce_set(104 + 2 * k, dy); bounce_set(105 + 2 * k, dy);
    if (!(OAM16[(100 + pos) * 4] & 0x100)) bounce_set(100 + pos, bounce_y(bounce_ph[1]));   /* (not the icons, affine) */
    bounce_ph[0] = (u8)(bounce_ph[0] + 7); bounce_ph[1] = (u8)(bounce_ph[1] + 7);
}
static void bounce_end(void)
{
    if (bounce_b < 0) return;
    u32 pos = bpos((u32)bounce_b), k = pos;
    bounce_set(112 + 2 * k, 0); bounce_set(113 + 2 * k, 0); bounce_set(104 + 2 * k, 0); bounce_set(105 + 2 * k, 0);
    if (!(OAM16[(100 + pos) * 4] & 0x100)) bounce_set(100 + pos, 0);
    bounce_b = -1;
}

static int battle_menu4(const char *items[4], const u32 xy[4][2], u32 n, u32 sel, u32 w, void (*hint)(u32))
{
    ink_c = 9; shade_c = 10;
    for (u32 i = 0; i < n; i++) if (items[i][0]) draw_str(xy[i][0], xy[i][1], items[i]);
    dark_text();
    u32 shown = 0xFF;
    for (;;) {
        if (hint && shown != sel) { hint(sel); shown = sel; }
        cursor_box(xy[sel][0] - 1, xy[sel][1], xy[sel][0] + w, xy[sel][1] + 15);     /* (the game's: its subsprites from x - 1) */
        wait_vblank();
        bounce_tick();
        u32 p = pressed(), was = sel;
        if ((p & K_LEFT) && (sel & 1)) sel--;
        if ((p & K_RIGHT) && !(sel & 1) && sel + 1 < n) sel++;
        if ((p & K_UP) && sel >= 2) sel -= 2;
        if ((p & K_DOWN) && sel + 2 < n) sel += 2;
        if (sel != was && !items[sel][0]) sel = was;
        if (p & K_A) { cursor_off(); return sel; }
        if (p & K_B) { cursor_off(); return -1; }
    }
}

static struct mon move_mon;                          /* (for the move menu's PP and type) */
static void move_hint(u32 i)
{
    ink_area(22, 15, 28, 18, 13);
    ink_c = 9; shade_c = 10;
    char line[48], *o = cat(line, "PP");
    draw_str(184, 120, line);
    o = num(line, move_mon.pp[i]); o = cat(o, "/");
    if (have_data() && move_mon.moves[i] < 355) {
        u32 base = AT(PKF(88))[move_mon.moves[i]];
        num(o, base + ((base * 205) >> 10) * ((move_mon.ppup >> (2 * i)) & 3));    /* (base / 5, no divide) */
    }
    draw_str(232 - str_width(line), 120, line);
    if (have_data() && PKF(132) && move_mon.moves[i] < 355) {             /* the move's type, in the game's word */
        gname(line, AT(PKF(120)) + 7 * AT(PKF(132))[move_mon.moves[i]], 7);
        draw_str(184, 136, line);
    }
    dark_text();
}

static void battle_choice_ask(u32 side);
static void battle_choice(u32 side)                 /* our battler (1 or 3) must choose: ask the player */
{
    colo_asking = 1 + ((colo_info(7) >> (8 * side)) & 0xFF);
    battle_choice_ask(side);
    colo_asking = 0;
    cursor_off();
    if (have_screens()) BG1VOFS = 0;
}
static void battle_choice_ask_now(u32 side);
static void battle_choice_ask(u32 side)
{
    bounce_b = side ? 3 : 1; bounce_ph[0] = 0x80; bounce_ph[1] = 0xC0;
    battle_choice_ask_now(side);
    bounce_end();
}
static void battle_choice_ask_now(u32 side)
{
    u32 kind = (colo_info(7) >> (8 * side)) & 0xFF, battler = side ? 3 : 1, dbl = colo_info(2);
    if (kind == 0) {
        for (;;) {
            char q[96], name[24], words[96];
            bname(name, battler, 0);
            { const u8 *g = gtext(T_BATTLE_WHAT_WILL); if (g) gconv(q, q + 95, g, name); else { char *o = cat(q, "What will\n"); o = cat(o, name); cat(o, " do?"); } }
            int c;
            if (have_screens()) {
                BG1VOFS = 160;
                ink_area(1, 15, 28, 18, 13); white_text(); draw_str(16, 120, q); dark_text();
                char it[4][48]; const char *items[4] = { it[0], it[1], it[2], it[3] };
                const u8 *g = gtext(T_BATTLE_OPTIONS);
                if (g) gconv(words, words + 95, g, 0); else cat(words, "FIGHT\x02\x2e" "BAG\nPOK@MON\x02\x2e" "RUN");
                /* (the game's own line: FIGHT, BAG; POKEMON, RUN, its columns 46 pixels apart) */
                u32 k = 0; char *o = it[0];
                for (const char *w = words; *w && k < 4; w++) {
                    if (*w == '\n' || *w == '\x02') { *o = 0; o = it[++k]; if (*w == '\x02') w++; continue; }
                    if (*w == '\x01') *o++ = *w++;
                    *o++ = *w;
                }
                *o = 0;
                static const u32 xy[4][2] = { { 144, 120 }, { 190, 120 }, { 144, 136 }, { 190, 136 } };
                c = battle_menu4(items, xy, 4, 0, 42, 0);
            } else {
                static const char opts[2][48] = { "FIGHT", "POK@MON" };
                menu_row = 11; c = choose(q, opts, 2); menu_row = 0;
                if (c == 1) c = 2;
            }
            if (c == 0) { colo_choose(side, 0, 0); return; }
            if (c == 1) { battle_text("Items can't be used now."); for (u32 f = 0; f < 60; f++) wait_vblank(); continue; }
            if (c == 3) { battle_text("No! There's no running\nfrom a TRAINER battle!"); for (u32 f = 0; f < 60; f++) wait_vblank(); continue; }
            if (c == 2) {
                u32 can = 0;
                for (u32 i = 0; i < COLO[0]; i++) if (mon_hp[1][i] > 0 && field[1] != i && field[3] != i) can = 1;
                if (!can) { battle_text("There's no one to switch in!"); for (u32 f = 0; f < 60; f++) wait_vblank(); continue; }
                colo_choose(side, 2, 0); return;
            }
        }
    }
    if (kind == 1) {
        const u8 *m = bmon(battler);
        mon_read(m, &move_mon);
        u32 ok = (colo_info(8) >> (8 * side)) & 0xFF;
        char lines[4][48];
        const char *items[4] = { lines[0], lines[1], lines[2], lines[3] };
        u32 n = 0;
        for (u32 i = 0; i < 4; i++) {
            lines[i][0] = 0;
            if (move_mon.moves[i]) { move_name(lines[i], move_mon.moves[i]); n = i + 1; }
            else cat(lines[i], "-");
        }
        for (;;) {
            int c;
            if (have_screens()) {
                BG1VOFS = 320;
                ink_area(1, 15, 28, 18, 13);
                static const u32 xy[4][2] = { { 11, 120 }, { 91, 120 }, { 11, 136 }, { 91, 136 } };
                c = battle_menu4(items, xy, n ? n : 1, 0, 70, move_hint);
            } else {
                char l2[4][48];
                for (u32 i = 0; i < 4; i++) { char *o = cat(l2[i], lines[i]); o = cat(o, "\t\t\tPP "); num(o, move_mon.pp[i]); }
                menu_row = 15 - 2 * (n ? n : 1); c = choose("Which move?", l2, n ? n : 1); menu_row = 0;
            }
            if (c < 0) { if (have_screens()) { kind = 0; battle_choice_ask(side); return; } c = 0; }
            if (!(ok >> c & 1)) { battle_text("There's no PP left for\nthis move!"); for (u32 f = 0; f < 60; f++) wait_vblank(); continue; }
            u32 target = battler ^ 1;                           /* the foe opposite */
            if (dbl) {
                u32 alive0 = field[0] < 6 && mon_hp[0][field[0]] > 0, alive2 = field[2] < 6 && mon_hp[0][field[2]] > 0;
                if (alive0 && alive2) {
                    char t[2][48]; bname(t[0], 0, 1); bname(t[1], 2, 1);
                    if (have_screens()) {
                        const char *ti[2] = { t[0], t[1] };
                        static const u32 xy[2][2] = { { 11, 120 }, { 91, 120 } };
                        BG1VOFS = 320; ink_area(1, 15, 28, 18, 13);
                        int tc = battle_menu4(ti, xy, 2, 0, 70, 0);
                        if (tc < 0) continue;
                        target = tc == 1 ? 2 : 0;
                    } else { menu_row = 11; target = choose("Which foe?", t, 2) == 1 ? 2 : 0; menu_row = 0; }
                } else target = alive2 ? 2 : 0;
            }
            colo_choose(side, c, target); return;
        }
    }
    if (kind == 2) {
        char t[48]; gword(t, T_CHOOSE_POKE, "Choose a POK@MON.");
        for (;;) {
            u32 first = 0;                                     /* the cursor on one that can go in */
            for (u32 i = 0; i < COLO[0]; i++)
                if (mon_hp[1][i] > 0 && field[1] != i && field[3] != i) { first = i; break; }
            int c = choose_mon(t, COLO + 48, COLO[0], first);
            on_screen = 0;
            if (c >= 0 && mon_hp[1][c] <= 0) { party_message("There's no will to battle!"); for (u32 f = 0; f < 60; f++) wait_vblank(); continue; }
            if (c >= 0 && (field[1] == (u32)c || field[3] == (u32)c)) { party_message("It's already in battle!"); for (u32 f = 0; f < 60; f++) wait_vblank(); continue; }
            if (c < 0) continue;
            battle_shown = 0;                              /* (the battle screen again, after the party's) */
            colo_choose(side, c, 0); return;
        }
    }
}

static void colosseum(void)
{
    {   /* cable_club.inc 1A3EA6: the welcome, then YES / NO / INFO (multichoice 17, 6) */
        static PERSIST char buf[300];
        const u8 *g = gtext(T_COLO_WELCOME);
        if (g) gconv(buf, buf + sizeof buf, g, 0); else cat(buf, "This is the COLOSSEUM. Battle with a\nfriend's RUBY or SAPPHIRE.\fWould you like to battle?");
        say_pages(buf, 0);
        char ch[3][48];
        gword(ch[0], T_YES, "YES"); gword(ch[1], T_NO, "NO"); gword(ch[2], T_S_HDR_INFO, "INFO");
        for (;;) {
            int c = multichoice(17, 6, ch, gtext(T_COLO_INFO1) ? 3 : 2);
            if (c == 0) break;
            if (c != 2) { game_say(T_COME_AGAIN, 0, "Please come again."); return; }
            game_say(T_COLO_INFO1, 0, "");                 /* (INFO: the rules, then the question again) */
            { const u8 *q = gtext(T_COLO_INFO2); if (q) { gconv(buf, buf + sizeof buf, q, 0); say_pages(buf, 0); } }
        }
    }
    fresh_link_engines();
    COLO[0] = PARTY_COUNT;                                   /* today's team, healed (a copy: the battle's own) */
    memcpy(COLO + 48, PARTY, 600);
    heal_party(COLO + 48, PARTY_COUNT);
    for (u32 i = 0; i < 6; i++) { mon_hp[1][i] = rd16(COLO + 48 + 100 * i + 0x56); mon_hp[0][i] = 0; field[i & 3] = 0xFF; }
    ev_head = ev_tail = 0; msg_now[0] = 0; battle_dirty = 0;
    colo_hook = colo_hook_fn;
    please_wait();
    /* the link: answered in the interrupt; colo_step in our loops (idle_fn, inside wait_vblank too) */
    u16 saved_ie = REG_IE;
    battle_shown = 0;
    REG_IME = 0;
    colo_begin();
    colo_active = 1;
    *(volatile u32 *)0x03007FFC = (u32)lobby_irq_stub;
    TM3CNT_H = 0; TM3CNT_L = (u16)(65536 - 13 * 1232); TM3CNT_H = 0x00C0;    /* every 13 lines, interrupting */
    REG_IE = IF_SERIAL | IF_TIMER3;
    REG_IME = 1;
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
        if (st >= 8 && st <= 9 && battle_dirty) { draw_battle(); battle_dirty = 0; }
        if (st > 9 && battle_shown) { restore_room(); battle_shown = 0; }   /* (the battle over: back in the room) */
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
    if (battle_shown) { restore_room(); battle_shown = 0; }
    hide_menu_objs();
    text_off();
    while (ev_tail != ev_head) { battle_event(evq[ev_tail]); ev_tail = ev_tail + 1 == EVQ ? 0 : ev_tail + 1; }
    if (!teams_seen) { say(colo_info(0) < 2 ? "The link was never made.\nCome back any time." : "No battle this time.\nCome back any time."); return; }
    /* the outcome as the game's battle engine sends it: from its own side (1 it won, 2 it lost, 3 a draw) */
    u32 outcome = colo_info(3);
    react = 2;
    say(outcome == 2 ? "You won the battle!\nYour POK@MON are heroes." :
        outcome == 1 ? "You lost the battle...\nThe nurse downstairs can help." :
        outcome == 3 ? "The battle was a draw!\nWell matched." : "The battle is over.\nCome back any time.");
}

/* ---------------------------------------------------------------- walking about */
static void sealed_doors(void)
{
    say(story_done & 4 ? ts(SX_DOORS_AFTER)
                       : "Rain is lashing against the doors!\nNo one can go out in this storm.");
    face = FACE_UP;
    if (!blocked(px, py - 1)) { step_draw(px, py, px, py - 1); py--; }
    draw_people();
}


static void sailor(void)                             /* ISAAC: GALE hates storms; he'd swap it */
{
    char line[90], *o;
    if (gale_traded) {
        o = cat(line, ts(SX_SAILOR_HAPPY));
        o = species_name(o, gave_species); cat(o, "!");
        say(line); return;
    }
    say(ts((story_done & 2) ? 2 : power_out ? 1 : 0));
    say_pages(ts(SX_SAILOR_OFFER), 0);
    if (!yes_no()) { say(ts(SX_SAILOR_NO)); return; }
    int pick = choose_mon(ts(SX_WHICH_GIVE), PARTY, PARTY_COUNT, 0);
    back_to_room();
    if (pick < 0) { say(ts(SX_SAILOR_NO)); return; }
    struct mon d; mon_read(PARTY + 100 * pick, &d); gave_species = d.species;
    memcpy(PARTY + 100 * pick, AT(PKF(192)), 100);
    gale_traded = 1;
    draw_people();
    o = cat(line, ts(SX_TRADED)); o = species_name(o, gave_species); cat(o, ts(SX_FOR_GALE));
    say(line);
    say(ts(SX_SAILOR_AFTER));
}

static void old_man(void)                            /* he can't find his glasses */
{
    if (glasses == 1) {
        say(ts(SX_GLASSES_THANKS));
        say(ts(SX_GLASSES_DELAYED));
        glasses = 2; return;
    }
    say(ts(6 + ((story_done & 2) ? 2 : power_out ? 1 : 0)));
    if (!glasses) say(ts(SX_GLASSES_LOST));
}

static void chat(u32 who)
{
    who &= 7;
    if (react && who != 7) {                         /* (what you've been doing upstairs: the next one you talk to noticed) */
        char line[90], *o;
        if (react == 1) { o = cat(line, ts(SX_WAS_THAT)); o = species_name(o, react_species); cat(o, ts(SX_SENT_OFF)); }
        else cat(line, react == 2 ? ts(SX_HEARD_BATTLE)
                                  : ts(SX_MIXED));
        react = 0;
        say(line); return;
    }
    if (PK->nmaps > 1 && cur_map == 0) {
        if (who == 0) { sailor(); return; }
        if (who == 2) { old_man(); return; }
    }
    u32 st = (story_done & 2) ? 2 : power_out ? 1 : 0;
    if (who == 3 && st == 1 && candles_lit) { say(ts(SX_GIRL_CANDLES)); return; }
    say(ts(3 * who + st));
}

/* the storm's turns, between steps in the room */
static void story_events(void)
{
    if ((!storm_on && !(story_done & 4)) || (story_done & 0x80)) return;   /* (not started; or held back: 0x80) */
    if (!(story_done & 1) && story_t >= STORY_CUT) {
        story_done |= 1;
        storm_t = 1;                                     /* (a flash of lightning first) */
        for (u32 f = 0; f < 24; f++) wait_vblank();
        power_out = 1; candles_lit = 0; dark_base();
        draw_people();
        say(ts(SX_CUT));
    }
    if ((story_done & 1) && !(story_done & 2) && story_t >= STORY_EASE) {
        story_done |= 2;
        power_out = 0; candles_lit = 0; dark_base();
        draw_people();
        say(ts(SX_LIGHTS_BACK));
    }
    if ((story_done & 2) && !(story_done & 4) && story_t >= STORY_PASSED) {
        story_done |= 4;
        storm_on = 0;
        say(ts(SX_PASSED));
    }
}

static void interact(void)
{
    lobby_phase = 0;
    int dx = face == FACE_LEFT ? -1 : face == FACE_RIGHT ? 1 : 0, dy = face == FACE_UP ? -1 : face == FACE_DOWN ? 1 : 0;
    u32 fx = px + dx, fy = py + dy;
    const struct person *who = person_at(fx, fy);
    if (!who && (cell(fx, fy) & COUNTER)) who = person_at(fx + dx, fy + dy);   /* across a counter */
    if (!who && (cell(fx, fy) & PCELL)) { use_pc(); return; }
    if (!who) {
        const struct prop *q = prop_at(fx, fy);
        if (q) say(q->kind ? ts(SX_BUCKET)
                           : ts(SX_CANDLE));
        else if (PK->nmaps > 1 && cur_map == 0 && fx == 13 && fy == 8 && !glasses) {
            say(ts(SX_GLASSES_FOUND));
            glasses = 1;
        }
        return;
    }
    {   u32 i = who - people();                       /* (faceplayer: everyone turns to you, as in the game) */
        npc_face[i] = face == FACE_UP ? 0 : face == FACE_DOWN ? 1 : face == FACE_LEFT ? 3 : 2;
        draw_people(); }
    switch (ROLE(who)) {
    case ROLE_NURSE: heal(); break;
    case ROLE_TRADE: cable_club(); break;
    case ROLE_CLERK: say("I'm sorry, this room isn't open in\nthe lobby yet."); break;
    case ROLE_CHAT: chat((who->role >> 3) & 7); break;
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
            if (power_out && PK->nmaps > 1 && !candles_lit) {
                candles_lit = 1; draw_people();
                say(ts(SX_CANDLES_LIT));
            }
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
    storm_on = 1;
    say("A storm has closed in over MOSSDEEP.\nEveryone must shelter indoors.");
    story_t = 0;
    say(PK->nmaps > 1 ? "The CABLE CLUB is upstairs.\nTalk with A. START shows your team."
                      : "The CABLE CLUB is on the right.\nTalk: A. Your team: START.");
    for (;;) {
        wait_vblank();
        story_events();
        u32 p = pressed(), k = keys_now();
        if (p & K_A) { interact(); lobby_phase = 0; draw_people(); continue; }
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
