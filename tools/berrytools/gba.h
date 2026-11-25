/* Berry tools: small GBA helpers (our own code; register names and meanings from GBATEK). */
#pragma once
typedef unsigned char u8;   typedef unsigned short u16;   typedef unsigned int u32;
typedef signed char s8;     typedef signed short s16;     typedef signed int s32;
#define REG16(a) (*(volatile u16 *)(a))
#define REG32(a) (*(volatile u32 *)(a))
#define DISPCNT  REG16(0x04000000)
#define VCOUNT   REG16(0x04000006)
#define KEYINPUT REG16(0x04000130)
#define IME      REG16(0x04000208)
#define VRAM     ((volatile u16 *)0x06000000)
#define RGB(r, g, b) ((u16)(((r) >> 3) | (((g) >> 3) << 5) | (((b) >> 3) << 10)))
enum { K_A = 1, K_B = 2, K_SELECT = 4, K_START = 8, K_RIGHT = 16, K_LEFT = 32, K_UP = 64, K_DOWN = 128, K_R = 256, K_L = 512 };

/* what the PC fills in (crt0.s 'params', 64 bytes) */
struct Params {
    char magic[4];          /* "BTPR" */
    u32 version;            /* 1 */
    u32 mode;               /* 1 = inspect (read only), 2 = set the clock */
    u8  dt[8];              /* mode 2: BCD year, month, day, weekday, hour, minute, second, 0 */
    u32 font_ofs;           /* from 0x02010000: 256 glyphs x 16 bytes (8x16, 1bpp, rows top-down, MSB left), 0 = built-in */
    u32 species_ofs;        /* species names, 11 bytes each (Gen 3 text), 0 = none */
    u32 nspecies;
    u32 moves_ofs;          /* move names, 13 bytes each */
    u32 nmoves;
    u32 items_ofs;          /* item names, 14 bytes each (stride items_stride) */
    u32 nitems;
    u32 items_stride;
    u32 baseinfo_ofs;       /* per species (as many as names), 4 bytes: growth rate, gender ratio, National Pokedex number (u16); 0 = none */
    u32 route119_ofs;       /* (reserved: Route 119 fishing spots for the Feebas map) */
};
extern struct Params params;
