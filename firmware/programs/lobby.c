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
enum { SOLID = 1, COUNTER = 2, DOOR = 4 };
enum { ROLE_NONE, ROLE_NURSE, ROLE_TRADE, ROLE_CLERK, ROLE_CHAT, ROLE_RECORD, ROLE_CLUB };
/* the Record Corner: mix.c built with -DLOBBY, its own object file */
extern u32 mix_lobby_run(u32 (*pressed)(void), void (*status)(u32));
extern const u8 *mix_received(void);

enum { FACE_DOWN, FACE_UP, FACE_LEFT, FACE_RIGHT };

/* the lobby's own state: kept when the link engine's is put back between visits */
#define PERSIST __attribute__((section(".persist")))
static PERSIST u32 px, py, face, held_prev, frame_no, cur_map, ox, oy;
static PERSIST u8 party_keep[600];
extern u8 __snap_start[], __snap_end[];
#define SNAP ((u8 *)0x02030000)     /* a copy of the engine's variables as built (above the image) */

static u32 rd16(const u8 *p) { return p[0] | p[1] << 8; }
static u32 rd32(const u8 *p) { return rd16(p) | rd16(p + 2) << 16; }
#define PKF(off) rd32(AT(off))              /* a field of the pack's header */

static void copy16(volatile u16 *d, const void *s, u32 bytes)
{
    const u8 *p = s;
    for (u32 i = 0; i < bytes; i += 2) d[i >> 1] = p[i] | p[i + 1] << 8;
}

static void wait_vblank(void)
{
    while ((VCOUNT & 0xFF) >= 160) ;
    while ((VCOUNT & 0xFF) < 160) ;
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
static int choose(const char *title, const char lines[][48], u32 n)
{
    u32 sel = 0, bottom = 2 * n + 4;
    frame_std(0, 0, 29, bottom);
    draw_str(16, 8, title);
    for (u32 i = 0; i < n; i++) draw_str(24, 24 + 16 * i, lines[i]);
    for (;;) {
        for (u32 i = 0; i < n; i++) {                  /* the cursor: a column of its own */
            paper_cell(1, 3 + 2 * i); paper_cell(1, 4 + 2 * i); paper_cell(2, 3 + 2 * i); paper_cell(2, 4 + 2 * i);
            if (i == sel) glyph(10, 24 + 16 * i, code_of('>'));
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

static void show_party(void)
{
    char lines[6][48];
    party_lines(lines);
    choose("Your team", lines, PARTY_COUNT);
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

void lobby_irq(void)
{
    u16 f = REG_IF & REG_IE;
    if (f & IF_SERIAL) {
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
    memcpy(party_keep, PARTY, 600);
    for (u32 i = 0; i < (u32)(__snap_end - __snap_start); i++) __snap_start[i] = SNAP[i];
    memcpy(PARTY, party_keep, 600);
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
    if (!who) return;
    switch (who->role) {
    case ROLE_NURSE: heal(); break;
    case ROLE_TRADE: cable_club(); break;
    case ROLE_CLERK: say("I'm sorry, this room isn't open in\nthe lobby yet."); break;
    case ROLE_CHAT: chat(); break;
    case ROLE_RECORD: record_corner(); break;
    case ROLE_CLUB: {                               /* (the lobby's own room: one clerk for every room) */
        static const char rooms[2][48] = { "TRADE CENTER", "RECORD CORNER" };
        int r = choose("Which room would you like?", rooms, 2);
        if (r == 0) cable_club(); else if (r == 1) record_corner();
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
    setup_screen();
    say(PK->nmaps > 1 ? "Welcome! Our CABLE CLUB is upstairs.\nTalk with A. START shows your team."
                             : "Welcome! The CABLE CLUB is on the\nright. Talk: A. Your team: START.");
    for (;;) {
        wait_vblank();
        u32 p = pressed(), k = keys_now();
        if (p & K_A) { interact(); draw_people(); continue; }
        if (p & K_START) { show_party(); continue; }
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
