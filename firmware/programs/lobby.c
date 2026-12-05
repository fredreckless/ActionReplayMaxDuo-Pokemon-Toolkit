/* lobby.c - "the Pokemon Centre lobby": a multiboot program for a GBA with no cartridge (docs/LOBBY.md).
 *
 * You stand in a Pokemon Centre with no way out: the doors are sealed. The nurse heals your team, the PC
 * shows it, and the Cable Club's clerk takes you to the Trade Center, where you trade with English Ruby
 * or Sapphire on another GBA over an ordinary link cable. The team is baked in when the program is built
 * (python lobby.py --pk3 ...); a Pokemon traded in stays for as long as the GBA is on.
 *
 * The link is trade.c's engine, unchanged in what it says on the wire (built here with -DLOBBY: no PC,
 * one trade a visit, and the player's own yes or no). All pictures are this project's own
 * (lobby_assets.py). Nothing here touches a cartridge: there isn't one. */
#define LOBBY 1
#include "trade.c"
#include "lobby_assets.h"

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

#define TEXT_SB  30                 /* screen blocks (2 KB each): the text layer, the room */
#define ROOM_SB  28
#define ROOM_CB  1                  /* character block of the room's tiles (the font's is 0) */
#define FONT_BASE 1                 /* tile numbers on the text layer: the font from 1, then the frame */
#define FRAME_BASE (FONT_BASE + 95)

enum { FACE_DOWN, FACE_UP, FACE_LEFT, FACE_RIGHT };

/* the lobby's own state: kept when the link engine's is put back between visits */
#define PERSIST __attribute__((section(".persist")))
static PERSIST u32 px = 7, py = 6, face = FACE_UP, held_prev, frame_no;
static PERSIST u8 party_keep[600];
extern u8 __snap_start[], __snap_end[];
#define SNAP ((u8 *)0x02030000)     /* a copy of the engine's variables as built (above the image) */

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

/* ---------------------------------------------------------------- text */
static void put_char(u32 x, u32 y, char c)
{
    if (c < 32 || c > 126) c = '?';
    VRAM16(TEXT_SB * 0x800)[y * 32 + x] = FONT_BASE + (c - 32);
}

static void put_text(u32 x, u32 y, const char *s)
{
    while (*s && x < 29) put_char(x++, y, *s++);
}

static void clear_text(void)
{
    for (u32 i = 0; i < 32 * 20; i++) VRAM16(TEXT_SB * 0x800)[i] = 0;
}

/* the box: rows y0..y1, the whole width; FRAME tiles: corner, top, side, inside (flipped for the rest) */
static void box(u32 y0, u32 y1)
{
    volatile u16 *m = VRAM16(TEXT_SB * 0x800);
    for (u32 y = y0; y <= y1; y++)
        for (u32 x = 0; x < 30; x++) {
            u32 top = y == y0, bot = y == y1, left = x == 0, right = x == 29;
            u16 t;
            if ((top || bot) && (left || right)) t = FRAME_BASE + 0;
            else if (top || bot) t = FRAME_BASE + 1;
            else if (left || right) t = FRAME_BASE + 2;
            else t = FRAME_BASE + 3;
            if (right) t |= 0x400;                      /* (horizontal flip) */
            if (bot) t |= 0x800;                        /* (vertical flip) */
            m[y * 32 + x] = t;
        }
}

/* a message in the box at the bottom: up to three lines of 27 characters ('\n' between them) */
static void say_lines(const char *s)
{
    box(15, 19);
    u32 x = 2, y = 16;
    for (; *s; s++) {
        if (*s == '\n') { x = 2; y++; continue; }
        if (x < 28 && y <= 18) put_char(x++, y, *s);
    }
}

static void wait_a(void)
{
    for (;;) { wait_vblank(); u32 p = pressed(); if (p & (K_A | K_B)) break; }
}

static void say(const char *s) { say_lines(s); wait_a(); clear_text(); }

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

/* the game's characters (Western charset) to ASCII, for nicknames */
static char gchar(u8 c)
{
    if (c >= 0xBB && c <= 0xD4) return 'A' + (c - 0xBB);
    if (c >= 0xD5 && c <= 0xEE) return 'a' + (c - 0xD5);
    if (c >= 0xA1 && c <= 0xAA) return '0' + (c - 0xA1);
    switch (c) {
    case 0x00: return ' ';
    case 0xAB: return '!';
    case 0xAC: return '?';
    case 0xAD: return '.';
    case 0xAE: return '-';
    case 0xB4: return '\'';
    case 0xB5: return 'm';           /* (the male sign) */
    case 0xB6: return 'f';           /* (the female sign) */
    case 0xB8: return ',';
    case 0xBA: return '/';
    }
    return '?';
}

static char *mon_name(char *out, const u8 *mon)
{
    for (u32 i = 0; i < 10 && mon[8 + i] != 0xFF; i++) *out++ = gchar(mon[8 + i]);
    *out = 0;
    return out;
}

static u32 rd16(const u8 *p) { return p[0] | p[1] << 8; }

/* ---------------------------------------------------------------- the room and the people */
static void draw_people(void)
{
    /* OAM: attr0 y, square; attr1 x, 16x16 (size 1); attr2 tile, priority 1 */
    static const u8 who[3] = { 0, SPR_NURSE, SPR_CLERK };
    u32 pxs[3] = { px * 16, 5 * 16, 12 * 16 }, pys[3] = { py * 16 - 4, 1 * 16 - 4, 1 * 16 - 4 };
    for (u32 i = 0; i < 3; i++) {
        u32 tile = who[i] * 4, flip = 0;
        if (i == 0) {
            tile = (face == FACE_UP ? SPR_UP : face == FACE_DOWN ? SPR_DOWN : SPR_LEFT) * 4;
            flip = face == FACE_RIGHT ? 0x1000 : 0;
        }
        OAM16[i * 4 + 0] = (pys[i] & 0xFF);
        OAM16[i * 4 + 1] = (pxs[i] & 0x1FF) | 0x4000 | flip;
        OAM16[i * 4 + 2] = tile | 0x400;
    }
    for (u32 i = 3; i < 128; i++) OAM16[i * 4] = 0x200;          /* the rest hidden */
}

static void step_draw(u32 fx, u32 fy, u32 tx, u32 ty)          /* 8 frames from one tile to the next */
{
    int sx = ((int)tx - (int)fx) * 2, sy = ((int)ty - (int)fy) * 2;       /* 2 pixels a frame */
    for (u32 f = 1; f <= 8; f++) {
        wait_vblank();
        u32 x = fx * 16 + sx * (int)f, y = fy * 16 + sy * (int)f;
        OAM16[0] = ((y - 4 - ((f & 4) ? 1 : 0)) & 0xFF);
        OAM16[1] = (x & 0x1FF) | 0x4000 | (face == FACE_RIGHT ? 0x1000 : 0);
    }
}

static int solid(u32 x, u32 y)
{
    if (x >= 15 || y >= 10) return 1;
    return ROOM_SOLID[y] >> x & 1;
}

static void setup_screen(void)
{
    DISPCNT = 0x0080;                                            /* (forced blank while loading) */
    for (u32 a = 0x04000008; a < 0x04000056; a += 2) REG16(a) = 0;   /* no scroll, window, blend or fade
                                                                    * left from whatever ran before */
    copy16(PAL_BG_MEM, PAL_BG, sizeof PAL_BG);
    copy16(PAL_OB_MEM, PAL_OB, sizeof PAL_OB);
    copy16(VRAM16(ROOM_CB * 0x4000), ROOM_TILES, sizeof ROOM_TILES);
    copy16(VRAM16(0x20 * FONT_BASE), FONT_TILES, sizeof FONT_TILES);
    copy16(VRAM16(0x20 * FRAME_BASE), FRAME_TILES, sizeof FRAME_TILES);
    copy16(VRAM16(0x10000), SPRITE_TILES, sizeof SPRITE_TILES);
    volatile u16 *map = VRAM16(ROOM_SB * 0x800);
    for (u32 y = 0; y < 32; y++)
        for (u32 x = 0; x < 32; x++)
            map[y * 32 + x] = (x < 30 && y < 20) ? rd16(ROOM_MAP + 2 * (y * 30 + x)) : 0;
    clear_text();
    BG0CNT = 0 << 2 | TEXT_SB << 8 | 0;                          /* the text: priority 0 */
    BG1CNT = ROOM_CB << 2 | ROOM_SB << 8 | 2;                    /* the room: priority 2 */
    draw_people();
    DISPCNT = 0x0000 | 0x0100 | 0x0200 | 0x1000 | 0x0040;        /* mode 0, BG0, BG1, OBJ, 1D */
}

/* ---------------------------------------------------------------- menus */
/* a list of up to 6 lines in a box from the top; returns the choice, or -1 for B */
static int choose(const char *title, const char lines[][28], u32 n)
{
    u32 sel = 0;
    for (;;) {
        box(0, n + 2);
        put_text(2, 1, title);
        for (u32 i = 0; i < n; i++) {
            put_char(1, 2 + i, i == sel ? '>' : ' ');
            put_text(2, 2 + i, lines[i]);
        }
        wait_vblank();
        u32 p = pressed();
        if (p & K_UP) sel = sel ? sel - 1 : n - 1;
        if (p & K_DOWN) sel = sel + 1 < n ? sel + 1 : 0;
        if (p & K_A) { clear_text(); return sel; }
        if (p & K_B) { clear_text(); return -1; }
    }
}

static void party_lines(char lines[][28])
{
    for (u32 i = 0; i < PARTY_COUNT; i++) {
        const u8 *m = PARTY + 100 * i;
        char *o = lines[i];
        o = mon_name(o, m);
        while (o < lines[i] + 11) *o++ = ' ';
        o = cat(o, "Lv"); o = num(o, m[0x54]);
        o = cat(o, "  HP "); o = num(o, rd16(m + 0x56)); o = cat(o, "/"); num(o, rd16(m + 0x58));
    }
}

static void show_party(void)
{
    char lines[6][28];
    party_lines(lines);
    choose("Your team (B: close)", lines, PARTY_COUNT);
}

static void heal(void)
{
    for (u32 i = 0; i < PARTY_COUNT; i++) {
        u8 *m = PARTY + 100 * i;
        m[0x56] = m[0x58]; m[0x57] = m[0x59];                    /* HP back to full */
        m[0x50] = m[0x51] = m[0x52] = m[0x53] = 0;              /* no status */
    }
    say("Your POKeMON are rested\nand ready. Good luck in\nthe CABLE CLUB!");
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
    for (u32 x = 2; x < 28; x++) put_char(x, 18, ' ');
    if (state < sizeof words / sizeof words[0]) put_text(2, 18, words[state]);
}

static void ask_trade(void)        /* their Pokemon is known: show it, and ask the player */
{
    char a[28], b[28], *o;
    const u8 *theirs = game_party + 100 * partner_pick, *ours = PARTY + 100 * OUR_PICK;
    o = cat(a, "Theirs: "); o = mon_name(o, theirs); o = cat(o, " Lv"); num(o, theirs[0x54]);
    o = cat(b, "Yours:  "); o = mon_name(o, ours); o = cat(o, " Lv"); num(o, ours[0x54]);
    box(0, 4);
    put_text(2, 1, a); put_text(2, 2, b); put_text(2, 3, "Trade? A: yes   B: no");
}

static void link_run(void)          /* trade.c's start(), with the player instead of the PC */
{
    u16 saved_ie = REG_IE;
    REG_IE = saved_ie & ~IF_SERIAL;
    RCNT = 0;
    SIOCNT = MULTI_MODE | BAUD_115200 | CNT_IRQ;
    REG_IF = IF_SERIAL;
    loaded = SLAVE_HS;
    SIOMLT_SEND = loaded;
    blob_ready = 1;
    last_vcount = VCOUNT & 0xFF;
    u32 last_done = now(), next_cycle = last_done, in_flight = 0, started_at = 0, asked = 0;
    held_prev = keys_now();
    while (state != ST_DONE) {
        if (!role_known) {
            si_low_run = SIOCNT & CNT_SI ? 0 : si_low_run < SI_LOW_NEEDED ? si_low_run + 1 : si_low_run;
            is_master = si_low_run >= SI_LOW_NEEDED;
        }
        int linked = state >= ST_CONNECTED && hs_run != 0xFFFF;
        if (REG_IF & IF_SERIAL) {
            REG_IF = IF_SERIAL;
            in_flight = 0;
            int was = linked;
            on_transfer();
            last_done = now();
            if (!was && state >= ST_CONNECTED && hs_run != 0xFFFF)
                next_cycle = last_done + LINK_UP_WAIT;
        } else if (in_flight && now() - started_at > 2 * LINES_PER_FRAME) {
            in_flight = 0;
        } else if (is_master && !in_flight && !(SIOCNT & CNT_START) && now() - last_done >= GAP_AFTER_DONE) {
            int cycle_start = !linked || send_idx == 0;
            if (!cycle_start || (int)(now() - next_cycle) >= 0) {
                if (cycle_start)
                    next_cycle = now() + LINES_PER_FRAME;
                in_flight = 1; started_at = now();
                SIOCNT = MULTI_MODE | BAUD_115200 | CNT_IRQ | CNT_START;
            }
        }
        if (rw_need && send_idx == 0 && recv_idx == 0 && !in_flight) {
            rw_give_way = is_master;
            rw_plan_run(is_master ? 0 : 1);
        }
        if (close_pending && !qcount && !tx_on && state != ST_DONE) {
            if (!close_at) close_at = now() | 1;
            else if (now() - close_at > 10 * LINES_PER_FRAME) state = ST_DONE;
        }
        if (in_flight || (REG_IF & IF_SERIAL)) continue;
        /* the player, between transfers: a few register reads and screen words at most */
        link_status();
        u32 p = pressed();
        if (state < ST_CONNECTED && (p & K_B)) break;                       /* stop waiting */
        int want = (!is_master && have_partner_pick && !sent_yes && state == ST_CHOSEN) || master_wait_yes;
        if (want && !asked && !lobby_answer) { ask_trade(); asked = 1; }
        if (asked && !lobby_answer) {
            if (p & K_A) lobby_answer = 1;
            if (p & K_B) lobby_answer = 2;
            if (lobby_answer) { box(0, 4); put_text(2, 2, lobby_answer == 1 ? "Trading!" : "Not this time."); }
        }
    }
    SIOCNT = 0;
    REG_IF = IF_SERIAL;
    REG_IE = saved_ie;
}

static void cable_club(void)
{
    say("Welcome to the CABLE CLUB!\nTrade with a friend's RUBY\nor SAPPHIRE here.");
    char lines[6][28];
    party_lines(lines);
    int pick = choose("Which one will you offer?", lines, PARTY_COUNT);
    if (pick < 0) { say("Come back any time."); return; }
    /* the link engine's variables as they were built, the team as it is now */
    memcpy(party_keep, PARTY, 600);
    for (u32 i = 0; i < (u32)(__snap_end - __snap_start); i++) __snap_start[i] = SNAP[i];
    memcpy(PARTY, party_keep, 600);
    cur_pick = pick;
    shown_state = 0xFF;
    box(15, 19);
    put_text(2, 16, "On the other GBA, choose");
    put_text(2, 17, "TRADE CENTER.    B: stop");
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

/* ---------------------------------------------------------------- the room */
static void sealed_doors(void)
{
    say("The doors won't open!\nThis POKeMON CENTER is\nyour whole world now.");
    face = FACE_UP;
    step_draw(px, py, px, py - 1);
    py--;
    draw_people();
}

static void interact(void)
{
    if (face != FACE_UP) return;
    if (px == 1 && py == 2) { show_party(); return; }               /* the PC */
    if (py == 3 && px >= 3 && px <= 7) { heal(); return; }           /* the nurse's counter */
    if (py == 3 && px >= 10 && px <= 13) { cable_club(); return; }   /* the Cable Club */
}

__attribute__((noreturn)) void lobby_main(void)
{
    for (u32 i = 0; i < (u32)(__snap_end - __snap_start); i++) SNAP[i] = __snap_start[i];
    REG_IE = 0;
    setup_screen();
    say("Welcome! The CABLE CLUB\nis on the right. Talk: A.\nYour team: START.");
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
        if (solid(nx, ny)) continue;
        step_draw(px, py, nx, ny);
        px = nx; py = ny;
        draw_people();
        if (py == DOOR_ROW && px >= DOOR_X0 && px <= DOOR_X1) sealed_doors();
    }
}
