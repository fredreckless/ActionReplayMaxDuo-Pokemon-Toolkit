/*
 * duocore.c - the MAX DUO's hardware, modelled once (see duocore.h).
 *
 * Sources for each behaviour: docs/FINDINGS.md and docs/HARDWARE.md in the toolkit, and the
 * toolkit's tests/hwsim.py, which this first version reproduces exactly.
 */
#include "duocore.h"

#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define FLASH_SIZE   0x80000u    /* SST 39VF400A: 512 KB */
#define MIRROR_END   0x100000u   /* the flash appears twice below 1 MB, open bus above */
#define OVERLAY_LO   0x20u       /* the Actel overlays the header in every mode and width */
#define OVERLAY_HI   0xA0u
#define MAPREG_OFF   0x9Cu
#define LINK_IN      0x09FE01C0u /* read: a byte from the USB chip, its strobe in bit 8 */
#define LINK_OUT     0x09FE01E0u /* write: a byte from the GBA, the GBA's strobe in bit 8 */
#define STROBE       0x0100u
#define AT_SWITCH_ON 0x6000u    /* LINK_IN bits 13 and 14: the DUO's AT switch, ON (see below) */
#define REG_0160     0x09FE0160u /* reads 0x0000 on hardware (lab probe, 22 October 2026) */
#define REG_E140     0x09FFE140u /* Datel writes 0x0FF0 here; reads are open bus (0xF0A0), session 32 */
#define CTRL_LO      0x09FE0000u /* session 32: 0x09FE0000-0x09FE01FF is decoded (reads 0 unless below), */
#define CTRL_HI      0x09FE0200u /*   everything from 0x09FE0200 up reads as open bus, no mirrors */
#define REG_0080     0x09FE0080u /* reads 0x0FF0 at rest (session 32) */
#define LINK_IN_REST 0x9400u    /* LINK_IN bits 10 (AR button up), 12 (serial in idle) and 15 read 1 at
                                   rest (sessions 32-33: 0xF5xx with the switch ON) */

/* The USB chip's side of the link (the Cypress, as observed: strict alternation). */
enum cy_state {
    CY_PC_TURN = 0,             /* waiting for the PC's packet; its strobe follows the GBA's */
    CY_DELIVER = 1,             /* handing a PC packet to the GBA, a byte per strobe */
    CY_GBA_TURN = 2             /* taking the GBA's packet, a byte per strobe */
};

static const uint8_t MAPREG_READ[4] = {0xF0, 0x0F, 0x00, 0x00};
static const uint8_t FLASH_ID[4] = {0xBF, 0xBF, 0x82, 0x27};   /* SST BF / 2780, as halfwords */
static const uint8_t SAVE_IDS[3][2] = {{0x62, 0x13}, {0xC2, 0x09}, {0xBF, 0xD4}};

struct duo {
    uint8_t flash[FLASH_SIZE];
    uint8_t *game;
    size_t game_len;
    int save_type;
    uint8_t *save;
    size_t save_size;

    /* the Actel */
    uint16_t mapped;            /* 0: the DUO program; else the game map value */
    int flash_id;               /* the DUO's flash is in software-ID mode */
    uint16_t waitcnt;

    /* the game's save chip */
    int awake;
    int bank;
    int id_mode;
    int ncmd;                   /* a Flash command in progress: up to three (offset, value) */
    uint32_t cmd_off[3];
    uint8_t cmd_val[3];
    uint32_t save_writes;
    uint32_t ignored;
    int game_saves;             /* VDUO_GAME_SAVES: the game in the slot may program and erase its own Flash
                                 * save, as the real chip lets it (rehearsals with the game on the DUO's GBA) */
    int program_next;           /* (A0 seen: the next write programs a byte) */
    int erase_armed;            /* (80 seen: AA 55 then 10 erases the chip, 30 a 4 KB sector) */

    /* the Actel's link registers and the Cypress chip behind them */
    uint16_t link_in;           /* what LINK_IN reads */
    uint16_t link_out;          /* what the GBA last wrote to LINK_OUT */
    int cy;                     /* enum cy_state */
    uint8_t to_gba[8];          /* the PC's packet, being handed over */
    int to_gba_n;               /* bytes the GBA has taken */
    uint8_t from_gba[8];        /* the GBA's packet, as it arrives */
    int from_gba_n;
    uint8_t sent[8];            /* the GBA's last complete packet, waiting for the host */
    int sent_ready;

    int at_switch;              /* the DUO's ON/OFF switch: 1 = ON */

    /* the Action Replay's game-time hardware (docs/AR_ENGINE.md; modelled from Datel's code, run with
       Datel's real engine in tools/probes/ar_engine_sim.py; not yet seen on hardware) */
    uint16_t areg[0x100];       /* control registers 0x09FE0000-0x09FE01FF as last written, by halfword */
    uint16_t preg[0x80];        /* the write-only slot registers 0x09FE0200-0x09FE02FF (one per halfword) */

    /* the SST flash's command decoder */
    int fcmd_n;
    uint8_t fcmd_val[6];
    uint32_t flash_programs, flash_erases;
};

const char *duo_version(void) { return "duocore 0.2 (USB at register level, 12 November 2026)"; }

/* ------------------------------------------------------------------ helpers */

static void clear(duo_result *r) {
    if (!r) return;
    r->status = DUO_OK;
    r->flags = 0;
    r->rom_lo = r->rom_hi = 0;
    r->rom_lo2 = r->rom_hi2 = 0;
    r->cycles = 0;
    r->msg[0] = 0;
}

static void say(duo_result *r, const char *fmt, ...) {
    if (!r) return;
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(r->msg, DUO_MSG, fmt, ap);
    va_end(ap);
}

/* Python's "{:#x}": 0 is "0x0". */
static const char *hx(char *buf, uint32_t v) {
    snprintf(buf, 16, "0x%x", v);
    return buf;
}

/* Mode 0x0067's window at 0x09FE0000 (the AR block): a second range, so a frontend that keeps a rendered
 * copy of the ROM space for instruction fetches (vduo) redraws it when the mapping or its registers change. */
static void window_changed(duo_result *r) {
    if (!r) return;
    r->rom_lo2 = CTRL_LO - DUO_ROM_BASE;
    r->rom_hi2 = r->rom_lo2 + 0x2000;
    if (!(r->flags & DUO_F_ROM_CHANGED)) {      /* nothing else changed: the window is the first range too */
        r->rom_lo = r->rom_lo2;
        r->rom_hi = r->rom_hi2;
    }
    r->flags |= DUO_F_ROM_CHANGED;
}

static void rom_changed(duo_result *r, uint32_t lo, uint32_t hi) {
    if (!r) return;
    if (r->flags & DUO_F_ROM_CHANGED) {
        if (lo < r->rom_lo) r->rom_lo = lo;
        if (hi > r->rom_hi) r->rom_hi = hi;
    } else {
        r->rom_lo = lo;
        r->rom_hi = hi;
    }
    r->flags |= DUO_F_ROM_CHANGED;
}

static int is_game_map(uint32_t v) { return v == 0x0101 || v == 0x0007 || v == 0x0001 || v == 0x0067; }
static int ar_map(uint32_t v) { return v == 0x0007 || v == 0x0067; }          /* the game with the AR attached */
#define AR_BLOCK     0x20000u   /* DUO flash 0x08020000: trampoline +0x20, engine +0x400, codes +0x9C0 */

/* The ROM-patch slots: (address low, address high, value) as offsets in the control area. Datel's start
   routine uses the first two for the hook's BL; its engine writes the others for ROM-patch codes. */
static const uint16_t SLOTS[6][3] = {{0x000, 0x020, 0x040}, {0x080, 0x0A0, 0x0C0}, {0x100, 0x120, 0x060},
                                     {0x200, 0x220, 0x0E0}, {0x280, 0x2A0, 0x240}, {0x2C0, 0x2E0, 0x260}};
static uint16_t creg(const duo_t *d, uint16_t off) { return off < 0x200 ? d->areg[off >> 1] : d->preg[((off - 0x200) >> 1) & 0x7F]; }
static int patched(const duo_t *d, uint32_t off, uint16_t *val) {
    uint32_t ha = off >> 1;                   /* the slots hold halfword addresses within the ROM */
    for (int i = 0; i < 6; i++) {
        uint32_t a = (uint32_t)creg(d, SLOTS[i][0]) | (uint32_t)creg(d, SLOTS[i][1]) << 16;
        if (a != 0xFFFFFFFFu && a != 0 && (a & 0x00FFFFFFu) == ha) { *val = creg(d, SLOTS[i][2]); return 1; }
    }
    return 0;
}

static int too_fast(uint16_t waitcnt) { return ((waitcnt >> 2) & 3) == 2; }   /* 2-cycle first access */

static int banked(int t) { return t == DUO_SAVE_SANYO || t == DUO_SAVE_MACRONIX; }

static int is_flash(int t) { return t == DUO_SAVE_SANYO || t == DUO_SAVE_MACRONIX || t == DUO_SAVE_FLASH512; }

static const char *type_name(int t) {
    static const char *n[] = {"sanyo", "macronix", "flash512", "sram", "eeprom", "none"};
    return (t >= 0 && t <= 5) ? n[t] : "?";
}

/* ------------------------------------------------------------------ life */

duo_t *duo_new(const uint8_t *fw, size_t fw_len, const uint8_t *game, size_t game_len,
               int save_type, const uint8_t *save, size_t save_len) {
    duo_t *d = calloc(1, sizeof *d);
    if (!d) return NULL;
    memset(d->flash, 0xFF, FLASH_SIZE);
    memcpy(d->flash, fw, fw_len < FLASH_SIZE ? fw_len : FLASH_SIZE);
    if (game_len > DUO_ROM_SIZE) game_len = DUO_ROM_SIZE;
    d->game = malloc(game_len ? game_len : 1);
    if (!d->game) { free(d); return NULL; }
    memcpy(d->game, game, game_len);
    d->game_len = game_len;
    d->save_type = save_type;
    d->game_saves = getenv("VDUO_GAME_SAVES") != NULL;
    switch (save_type) {
    case DUO_SAVE_SANYO: case DUO_SAVE_MACRONIX: d->save_size = 0x20000; break;
    case DUO_SAVE_FLASH512: d->save_size = 0x10000; break;
    case DUO_SAVE_SRAM: d->save_size = 0x8000; break;
    default: d->save_size = 0;
    }
    d->save = malloc(d->save_size ? d->save_size : 1);
    if (!d->save) { free(d->game); free(d); return NULL; }
    memset(d->save, 0xFF, d->save_size);
    memcpy(d->save, save, save_len < d->save_size ? save_len : d->save_size);
    d->waitcnt = 0x4314;
    d->cy = CY_PC_TURN;                 /* both strobes low, nothing waiting */
    d->at_switch = 1;
    return d;
}

void duo_free(duo_t *d) {
    if (!d) return;
    free(d->game);
    free(d->save);
    free(d);
}

/* ------------------------------------------------------------------ what the bus sees */

uint32_t duo_rom_span(const duo_t *d) {
    uint32_t span = d->game_len > MIRROR_END ? (uint32_t)d->game_len : MIRROR_END;
    return span < DUO_ROM_SIZE ? span : DUO_ROM_SIZE;
}

/* Open bus beyond the cartridge: the GBA reads back the address bits (a halfword each). */
static uint8_t open_bus(uint32_t off) {
    uint32_t h = ((DUO_ROM_BASE + (off & ~1u)) >> 1) & 0xFFFF;
    return (off & 1) ? (uint8_t)(h >> 8) : (uint8_t)h;
}

static int is_open_bus(const duo_t *d, uint32_t off) {
    if (off < OVERLAY_HI) return 0;
    if (d->mapped == 0x0067 && off >= CTRL_LO - DUO_ROM_BASE && off < CTRL_LO - DUO_ROM_BASE + 0x2000) return 0;
    if (d->mapped) return off >= d->game_len;
    if (off < MIRROR_END) return 0;
    if (off >= CTRL_LO - DUO_ROM_BASE && off < CTRL_HI - DUO_ROM_BASE) return 0;
    return 1;
}

static uint8_t rom_byte(const duo_t *d, uint32_t off) {
    if (off >= OVERLAY_LO && off < OVERLAY_HI)              /* the Actel's window over the header: it shows */
        return off >= MAPREG_OFF ? MAPREG_READ[off - MAPREG_OFF]   /* the AR block's +0x20 (the trampoline; */
                                 : d->flash[AR_BLOCK + off];        /* zeros while no codes are set) */
    if (d->mapped == 0x0067 && off >= CTRL_LO - DUO_ROM_BASE && off < CTRL_LO - DUO_ROM_BASE + 0x2000) {
        uint32_t c = off - (CTRL_LO - DUO_ROM_BASE);
        if (c >= 0x200) return d->flash[AR_BLOCK + c];       /* mode 0x0067: the AR block at 0x09FE0000 */
        if ((c & ~3u) == 0x1C0) return (c & 1) ? (uint8_t)((d->link_in | LINK_IN_REST | (d->at_switch ? AT_SWITCH_ON : 0)) >> 8)
                                               : (uint8_t)d->link_in;
        if ((c & ~1u) == 0x180 || (c & ~1u) == 0x1A0) return (uint8_t)(d->areg[c >> 1] >> (8 * (c & 1)));
        return 0x00;
    }
    if (d->mapped && ar_map(d->mapped)) {                    /* ROM-patch slots, the game with the AR */
        uint16_t pv;
        if (patched(d, off, &pv)) return (uint8_t)(pv >> (8 * (off & 1)));
    }
    if (!d->mapped) {                                        /* the DUO's own flash */
        uint32_t li = (off & ~3u) == LINK_IN - DUO_ROM_BASE;          /* LINK_IN reads at both halfwords */
        if (li && !(off & 1)) return (uint8_t)d->link_in;
        if (li) return (uint8_t)((d->link_in | LINK_IN_REST | (d->at_switch ? AT_SWITCH_ON : 0)) >> 8);
        if (off >= CTRL_LO - DUO_ROM_BASE && off < CTRL_HI - DUO_ROM_BASE) {
            if ((off & ~1u) == REG_0080 - DUO_ROM_BASE) return (off & 1) ? 0x0F : 0xF0;
            if ((off & ~1u) == 0x09FE0180 - DUO_ROM_BASE || (off & ~1u) == 0x09FE01A0 - DUO_ROM_BASE)
                return (uint8_t)(d->areg[((off - (CTRL_LO - DUO_ROM_BASE)) >> 1) & 0xFF] >> (8 * (off & 1)));
            if ((off & ~1u) == LINK_OUT - DUO_ROM_BASE) return (off & 1) ? 0x00 : 0x02;   /* reads 0x0002, not the
                                                                       GBA's last write (sessions 32-33) */
            return 0x00;                                               /* 0x09FE0160 and the rest */
        }
        if (d->flash_id && off < 4) return FLASH_ID[off];
        return off < MIRROR_END ? d->flash[off & (FLASH_SIZE - 1)] : open_bus(off);
    }
    if (off >= d->game_len) return open_bus(off);            /* the game's ROM chip, FF-padded */
    uint8_t b = d->game[off];
    if (too_fast(d->waitcnt) && off >= 0x100 && off < 0x80000 && ((off - 0x100) & 0xFFF) == 0)
        b ^= 0x02;                       /* 2-cycle first access: misread (bit 1 flipped on hardware, session 37) */
    return b;
}

static uint8_t save_byte(const duo_t *d, uint32_t off) {
    off &= DUO_SAVE_SIZE - 1;
    if (!d->mapped || !d->awake || d->save_type == DUO_SAVE_EEPROM || d->save_type == DUO_SAVE_NONE)
        return 0xFF;                                         /* asleep, or nothing there */
    if (d->id_mode && is_flash(d->save_type))
        return (off & 3) < 2 ? SAVE_IDS[d->save_type][off & 1] : 0x00;   /* ID, 00 00, repeating (session 32) */
    if (d->save_type == DUO_SAVE_SRAM)
        return d->save[off & 0x7FFF];
    return d->save[(uint32_t)d->bank * 0x10000 + off];
}

static uint8_t bus_byte(const duo_t *d, uint32_t addr) {
    if (addr >= DUO_ROM_BASE && addr < DUO_ROM_BASE + DUO_ROM_SIZE)
        return rom_byte(d, addr - DUO_ROM_BASE);
    if (addr >= DUO_SAVE_BASE && addr < DUO_SAVE_BASE + 0x02000000u)
        return save_byte(d, addr - DUO_SAVE_BASE);
    return 0xFF;
}

void duo_render(const duo_t *d, uint32_t addr, uint8_t *out, size_t len) {
    /* fast paths for the long spans hosts refresh */
    if (addr >= DUO_ROM_BASE && addr + len <= DUO_ROM_BASE + DUO_ROM_SIZE) {
        uint32_t off = addr - DUO_ROM_BASE;
        for (size_t i = 0; i < len; i++) out[i] = rom_byte(d, off + (uint32_t)i);
        return;
    }
    for (size_t i = 0; i < len; i++) out[i] = bus_byte(d, addr + (uint32_t)i);
}

int duo_wants_rom_reads(const duo_t *d) { return d->mapped && !d->awake; }

/* ------------------------------------------------------------------ reads */

uint32_t duo_read(duo_t *d, uint32_t addr, int width, duo_result *r) {
    char a[16];
    clear(r);
    uint32_t v = 0;
    if (addr >= DUO_ROM_BASE && addr < DUO_ROM_BASE + DUO_ROM_SIZE) {
        /* Any game ROM read, at any address and width, wakes the save chip (lab session 4). */
        if (d->mapped && !d->awake) {
            d->awake = 1;
            if (r) r->flags |= DUO_F_SAVE_CHANGED | DUO_F_WOKE;
        }
        if (addr >= DUO_CTRL_LO && addr <= DUO_CTRL_HI && d->mapped) {
            if (r) r->flags |= DUO_F_BAD;
            say(r, "read of DUO register area %s while the game was mapped", hx(a, addr));
        }
        for (int i = 0; i < width; i++) v |= (uint32_t)rom_byte(d, addr - DUO_ROM_BASE + i) << (8 * i);
        if (width == 4 && is_open_bus(d, addr - DUO_ROM_BASE))
            v = (v & 0xFFFFu) * 0x10001u;   /* a 32-bit read of open bus repeats the low halfword (session 33) */
        return v;
    }
    if (addr >= DUO_SAVE_BASE && addr < DUO_SAVE_BASE + 0x02000000u) {
        uint8_t b = save_byte(d, addr - DUO_SAVE_BASE);
        if (width != 1 && d->mapped) {
            /* The save area is an 8-bit bus: wider reads return the byte repeated (lab 5). */
            if (r) r->flags |= DUO_F_BAD;
            say(r, "%d-bit read of the save area at %s: the GBA's save bus is 8 bits wide, "
                   "so the real chip would return one byte repeated (found on real hardware, lab session 5)",
                8 * width, hx(a, addr));
        }
        for (int i = 0; i < width; i++) v |= (uint32_t)b << (8 * i);
        return v;
    }
    return 0;
}

/* ------------------------------------------------------------------ writes */

static void link_write(duo_t *d, uint16_t v, duo_result *r);

/*
 * The SST 39VF400A's command set (x16; command addresses are word addresses 0x5555 and 0x2AAA,
 * i.e. bytes 0xAAAA and 0x5554; only the low byte of a command matters):
 *   AA 55 90            software ID entry      AA 55 F0, or F0 alone   ID exit
 *   AA 55 A0 data@addr  program a word (bits can only go from 1 to 0)
 *   AA 55 80 AA 55 30@SA  erase a 2 KWord (4 KB) sector;  50@BA  a 32 KWord block;  10@5555  the chip
 * Program and erase finish at once (Datel's data polling sees the final value straight away).
 * A write that fits no sequence returns 0: an unexpected write, as before.
 */
static void flash_changed(duo_t *d, uint32_t lo, uint32_t hi, duo_result *r) {
    (void)d;
    rom_changed(r, lo, hi);                     /* the flash ... */
    if (r) {                                    /* ... and its mirror above it */
        r->rom_lo2 = lo + FLASH_SIZE;
        r->rom_hi2 = hi + FLASH_SIZE;
        r->flags |= DUO_F_FLASH_CHANGED;
    }
}

static int flash_command(duo_t *d, uint32_t off, uint32_t value, duo_result *r) {
    uint32_t w = (off & (FLASH_SIZE - 1)) >> 1;        /* the chip's word address */
    uint8_t c = (uint8_t)value;
    int n = d->fcmd_n;
    if (n == 0 && c == 0xF0) {                          /* reset / ID exit, any address */
        if (d->flash_id) { d->flash_id = 0; rom_changed(r, 0, 4); }
        return 1;
    }
    if (n == 3 && d->fcmd_val[2] == 0xA0) {             /* the data of a word program */
        uint32_t b = w << 1;
        uint16_t old = (uint16_t)(d->flash[b] | d->flash[b + 1] << 8);
        uint16_t now = (uint16_t)(old & value);
        d->flash[b] = (uint8_t)now;
        d->flash[b + 1] = (uint8_t)(now >> 8);
        d->fcmd_n = 0;
        d->flash_programs++;
        flash_changed(d, b, b + 2, r);
        return 1;
    }
    static const uint32_t ADDR[6] = {0x5555, 0x2AAA, 0x5555, 0x5555, 0x2AAA, 0};
    static const uint8_t VAL[6] = {0xAA, 0x55, 0, 0xAA, 0x55, 0};
    if (n == 5) {                                       /* the last cycle of an erase */
        d->fcmd_n = 0;
        uint32_t lo, len;
        /* A sector erase clears 8 KB as the GBA sees it, not the datasheet's 4 KB: Datel's firmware
         * (0x0800BA2C) uses an 8 KB write step when the chip answers BFBF, as this one does, and erases
         * once per step, so with 4 KB its storage FAT kept stale bytes (seen with the code list, 29 Nov). */
        if (c == 0x30) { lo = (w & ~0xFFFu) << 1; len = 0x2000; }
        else if (c == 0x50) { lo = (w & ~0x7FFFu) << 1; len = 0x10000; }
        else if (c == 0x10 && w == 0x5555) { lo = 0; len = FLASH_SIZE; }
        else return 0;
        memset(d->flash + lo, 0xFF, len);
        d->flash_erases++;
        flash_changed(d, lo, lo + len, r);
        return 1;
    }
    if (w != ADDR[n] || (n != 2 && c != VAL[n]) || (n == 3 && d->fcmd_val[2] != 0x80)) {
        d->fcmd_n = 0;
        return 0;
    }
    d->fcmd_val[n] = c;
    d->fcmd_n = n + 1;
    if (n == 2) {
        switch (c) {
        case 0x90: d->fcmd_n = 0; if (!d->flash_id) { d->flash_id = 1; rom_changed(r, 0, 4); } break;
        case 0xF0: d->fcmd_n = 0; if (d->flash_id) { d->flash_id = 0; rom_changed(r, 0, 4); } break;
        case 0xA0: case 0x80: break;
        default: d->fcmd_n = 0; return 0;
        }
    }
    return 1;
}

static void rom_write(duo_t *d, uint32_t addr, int width, uint32_t value, duo_result *r) {
    char a[16], b[16];
    uint32_t v = value & 0xFFFF;
    if (!d->mapped && (addr & ~1u) == REG_E140) return;    /* Datel writes 0x0FF0 after each swap back: meaning unknown */
    int ctl = !d->mapped || d->mapped == 0x0067;           /* the control area answers in these modes */
    if (ctl && (addr & ~1u) == LINK_OUT) {                  /* a byte (and strobe) to the USB chip */
        uint16_t out = d->link_out;
        if (width == 1)
            out = (addr & 1) ? (uint16_t)((out & 0x00FF) | (value & 0xFF) << 8) : (uint16_t)((out & 0xFF00) | (value & 0xFF));
        else
            out = (uint16_t)v;
        link_write(d, out, r);
        return;
    }
    if (ctl && addr >= CTRL_LO && addr < CTRL_LO + 0x300 && (addr & ~1u) != LINK_OUT) {
        uint32_t c = (addr - CTRL_LO) & ~1u;                /* the AR's registers: kept, by halfword */
        if (c < 0x200) d->areg[c >> 1] = (uint16_t)v; else d->preg[(c - 0x200) >> 1] = (uint16_t)v;
        if (d->mapped && (c == 0x180 || c == 0x1A0)) window_changed(r);   /* the engine's own registers */
        else if (d->mapped) { rom_changed(r, 0, duo_rom_span(d)); window_changed(r); }   /* a patch may now read differently */
        return;
    }
    if (addr == DUO_MAPREG) {
        int keep = 0;
        if (is_game_map(v)) {
            keep = d->mapped && ar_map(d->mapped) && ar_map(v);   /* 0x0007 <-> 0x0067 every hook call: */
            d->mapped = (uint16_t)v;            /* the game swaps in; its save chip sleeps */
            if (!keep) d->awake = 0;            /*   the game stays in, so the save chip stays awake */
        } else if (v == DUO_MAP_DUO) {
            d->mapped = 0;
            d->awake = 0;
        } else {
            if (r) r->status = DUO_FAIL;
            say(r, "unexpected mapping value %s", hx(a, v));
            return;
        }
        d->flash_id = 0;                        /* a swap shows the flash's array again */
        if (!keep) rom_changed(r, 0, duo_rom_span(d));   /* (0x0007 <-> 0x0067 changes only the window) */
        window_changed(r);
        if (r) r->flags |= DUO_F_SAVE_CHANGED;
        return;
    }
    if (!d->mapped && addr - DUO_ROM_BASE < MIRROR_END && flash_command(d, addr - DUO_ROM_BASE, v, r))
        return;
    if (r) r->status = DUO_FAIL;
    if (d->mapped)
        say(r, "unexpected write %s to %s (mapped=%u)", hx(a, v), hx(b, addr), d->mapped);
    else
        say(r, "unexpected write %s to %s (mapped=None)", hx(a, v), hx(b, addr));
}

static void save_write(duo_t *d, uint32_t off, uint32_t value, duo_result *r) {
    char a[16], b[16];
    uint8_t v = value & 0xFF;
    if (!d->mapped || !d->awake) return;        /* nothing connected (or asleep): ignored */
    d->save_writes++;
    int t = d->save_type;
    if (t == DUO_SAVE_SRAM) {
        if (r) r->flags |= DUO_F_VIOLATION | DUO_F_SAVE_CHANGED;
        say(r, "SRAM write %s at %s", hx(a, v), hx(b, off));
        d->save[off & 0x7FFF] = v;
        return;
    }
    if (t == DUO_SAVE_EEPROM || t == DUO_SAVE_NONE) {
        if (r) r->flags |= DUO_F_VIOLATION;
        say(r, "write to %s cart at %s", type_name(t), hx(a, off));
        return;
    }
    /* A Flash chip. A lone F0 at any address resets it (test 1, 22 October: at 0 and at 0x5555). */
    if (d->program_next) {                      /* (VDUO_GAME_SAVES) program: bits only go from 1 to 0 */
        d->program_next = 0;
        d->save[(uint32_t)(banked(t) ? d->bank : 0) * 0x10000 + (off & 0xFFFF)] &= v;
        if (r) r->flags |= DUO_F_VIOLATION | DUO_F_SAVE_CHANGED;
        return;
    }
    if (d->erase_armed && d->ncmd == 2) {       /* (VDUO_GAME_SAVES) AA 55 80 AA 55, then 10 or 30 */
        d->erase_armed = 0;
        d->ncmd = 0;
        uint32_t base = (uint32_t)(banked(t) ? d->bank : 0) * 0x10000;
        if (v == 0x10 && off == 0x5555) memset(d->save, 0xFF, d->save_size);
        else if (v == 0x30) memset(d->save + base + (off & 0xF000), 0xFF, 0x1000);
        if (r) r->flags |= DUO_F_VIOLATION | DUO_F_SAVE_CHANGED;
        return;
    }
    if (v == 0xF0 && d->ncmd == 0) {               /* reset */
        d->id_mode = 0;
        if (r) r->flags |= DUO_F_SAVE_CHANGED;
        return;
    }
    int n = d->ncmd + 1;                        /* the sequence so far, with this write */
    uint32_t so[4];
    uint8_t sv[4];
    for (int i = 0; i < d->ncmd; i++) { so[i] = d->cmd_off[i]; sv[i] = d->cmd_val[i]; }
    so[n - 1] = off;
    sv[n - 1] = v;
    static const uint32_t UO[2] = {0x5555, 0x2AAA};
    static const uint8_t UV[2] = {0xAA, 0x55};
    int unlock_prefix = 1;
    for (int i = 0; i < n && i < 2; i++)
        if (so[i] != UO[i] || sv[i] != UV[i]) unlock_prefix = 0;
    if (n <= 2 && unlock_prefix) {
        for (int i = 0; i < n; i++) { d->cmd_off[i] = so[i]; d->cmd_val[i] = sv[i]; }
        d->ncmd = n;
        return;
    }
    if (n == 3 && unlock_prefix && off == 0x5555) {
        d->ncmd = 0;
        if (v == 0x90) {
            d->id_mode = 1;
        } else if (v == 0xF0) {
            if (t != DUO_SAVE_SANYO)                /* the Sanyo LE26FV10N1TS ignores AA-55-F0 (session 32, */
                d->id_mode = 0;                     /*   seven waits up to 0x40000): only a lone F0 works */
        } else if (d->game_saves && v == 0xA0) {
            d->program_next = 1;
        } else if (d->game_saves && v == 0x80) {
            d->erase_armed = 1;
        } else if (v == 0xB0 && banked(t)) {
            for (int i = 0; i < 3; i++) { d->cmd_off[i] = so[i]; d->cmd_val[i] = sv[i]; }
            d->ncmd = 3;
        } else {
            if (r) r->flags |= DUO_F_VIOLATION;
            say(r, "Flash command %s (could alter the save)", hx(a, v));
        }
        if (r) r->flags |= DUO_F_SAVE_CHANGED;
        return;
    }
    if (n == 4 && so[2] == 0x5555 && sv[2] == 0xB0 && off == 0) {   /* bank switch */
        d->bank = v & 1;
        d->ncmd = 0;
        if (r) r->flags |= DUO_F_SAVE_CHANGED;
        return;
    }
    /* Real Flash chips ignore an incomplete or out-of-order sequence and reset. */
    d->ignored++;
    if (off == 0x5555 && v == 0xAA) {
        d->cmd_off[0] = off;
        d->cmd_val[0] = v;
        d->ncmd = 1;
    } else {
        d->ncmd = 0;
    }
}

void duo_write(duo_t *d, uint32_t addr, int width, uint32_t value, duo_result *r) {
    clear(r);
    if (addr >= DUO_ROM_BASE && addr < DUO_ROM_BASE + DUO_ROM_SIZE)
        rom_write(d, addr, width, value, r);
    else if (addr >= DUO_SAVE_BASE && addr < DUO_SAVE_BASE + DUO_SAVE_SIZE)
        save_write(d, addr - DUO_SAVE_BASE, value, r);
}

void duo_set_waitcnt(duo_t *d, uint16_t waitcnt, duo_result *r) {
    clear(r);
    uint16_t old = d->waitcnt;
    d->waitcnt = waitcnt;
    if (d->mapped && too_fast(old) != too_fast(waitcnt))
        rom_changed(r, 0, duo_rom_span(d));
}

/* ------------------------------------------------------------------ USB */

static void hexdump(char *out, size_t cap, const uint8_t *p, size_t n) {
    size_t k = 0;
    out[0] = 0;
    for (size_t i = 0; i < n && k + 3 < cap; i++) k += (size_t)snprintf(out + k, cap - k, "%02x", p[i]);
}

/*
 * The link, as Datel's routines drive it (0x0800C1DC, 0x0800C1FC, 0x0800C29C in 1.06):
 * LINK_IN's low byte carries a byte from the USB chip and bit 8 its strobe; LINK_OUT's low
 * byte carries a byte from the GBA and bit 8 the GBA's strobe. The GBA acts when the strobes
 * differ and answers by making them equal; the USB chip acts when they're equal and answers by
 * making them differ. A packet is eight bytes, two per round (strobe high, then low).
 *
 *   PC to GBA: the chip shows byte 0 and flips its strobe; the GBA reads it and copies the strobe;
 *              the chip shows the next byte and flips again ... after the eighth, the GBA's turn.
 *   GBA to PC: the chip flips its strobe to ask for a byte; the GBA writes it and copies the
 *              strobe; the chip latches it and asks again ... after the eighth, the PC's turn.
 *
 * Datel's "is a packet waiting?" (0x0800C1DC) is LINK_IN's bit 8. The chip reacts at once (no
 * time is modelled: the ~9 ms per packet measured in the lab is the PC's USB polling).
 * LINK_IN's other bits (9-15) are read by Datel elsewhere and not modelled yet: they read 0, as
 * open bus did before.
 */
static int strobes_equal(const duo_t *d) { return ((d->link_in ^ d->link_out) & STROBE) == 0; }

static void show(duo_t *d, uint8_t byte) {      /* the chip puts a byte out and flips its strobe */
    d->link_in = (uint16_t)(((d->link_in & ~0xFFu) | byte) ^ STROBE);
}

static void cypress_step(duo_t *d, duo_result *r) {
    if (!strobes_equal(d)) return;              /* the GBA hasn't answered yet */
    switch (d->cy) {
    case CY_DELIVER:
        if (++d->to_gba_n < 8) {
            show(d, d->to_gba[d->to_gba_n]);
        } else {                                /* the GBA has the whole packet: its turn */
            d->cy = CY_GBA_TURN;
            d->from_gba_n = 0;
            d->link_in ^= STROBE;               /* ask for the first byte */
        }
        break;
    case CY_GBA_TURN:
        d->from_gba[d->from_gba_n++] = (uint8_t)d->link_out;
        if (d->from_gba_n < 8) {
            d->link_in ^= STROBE;               /* ask for the next */
        } else {                                /* a whole packet: it goes to the PC */
            memcpy(d->sent, d->from_gba, 8);
            d->sent_ready = 1;
            d->cy = CY_PC_TURN;
            if (r) r->flags |= DUO_F_USB_SENT;
        }
        break;
    default:                                    /* idle: nothing to say, strobes stay equal */
        break;
    }
}

static void link_write(duo_t *d, uint16_t v, duo_result *r) {
    d->link_out = v;
    if (d->cy == CY_PC_TURN)
        d->link_in = (uint16_t)((d->link_in & ~STROBE) | (v & STROBE));   /* nothing waiting */
    else
        cypress_step(d, r);
}

int duo_usb_turn(const duo_t *d) { return d->cy == CY_PC_TURN ? 0 : 1; }
int duo_usb_pending(const duo_t *d) { return d->cy == CY_DELIVER && d->to_gba_n == 0; }

int duo_usb_from_pc(duo_t *d, const uint8_t *pkt, size_t len, duo_result *r) {
    char h[80];
    clear(r);
    if (d->cy != CY_PC_TURN) {
        hexdump(h, sizeof h, pkt, len);
        if (r) r->status = DUO_FAIL;
        say(r, "PC sent two packets in a row (%s) - the DUO never takes it", h);
        return DUO_FAIL;
    }
    memset(d->to_gba, 0, 8);
    memcpy(d->to_gba, pkt, len < 8 ? len : 8);
    d->to_gba_n = 0;
    d->cy = CY_DELIVER;
    show(d, d->to_gba[0]);
    return DUO_OK;
}

int duo_usb_take(duo_t *d, uint8_t *out) {
    if (!d->sent_ready) return 0;
    memcpy(out, d->sent, 8);
    d->sent_ready = 0;
    return 1;
}

uint16_t duo_link_in(const duo_t *d) { return (uint16_t)(d->link_in | LINK_IN_REST | (d->at_switch ? AT_SWITCH_ON : 0)); }

/* The DUO's AT switch. Datel's 0x0800BAF0 reads it: when 0x09FE0160 reads 1, ON is LINK_IN bit 9
 * clear; otherwise (0x0000, as measured) ON is LINK_IN bits 13 and 14 both set. Off, Datel's
 * start-up shows "The Action Replay switch is currently set to OFF". */
void duo_set_switch(duo_t *d, int on) { d->at_switch = on ? 1 : 0; }
uint16_t duo_link_out(const duo_t *d) { return d->link_out; }

/* ------------------------------------------------------------------ save states
 * Everything that can change: the flash, the Actel, the save chip and its contents, the link.
 * The game's ROM never changes, so a state only records its size (and is refused for another). */
#define STATE_MAGIC 0x31435544u   /* "DUC1" */

size_t duo_state_size(const duo_t *d) { return 16 + sizeof(struct duo) + d->save_size; }

void duo_state_save(const duo_t *d, uint8_t *out) {
    uint32_t hdr[4] = {STATE_MAGIC, (uint32_t)sizeof(struct duo), (uint32_t)d->game_len, (uint32_t)d->save_size};
    struct duo copy = *d;
    copy.game = NULL;                          /* pointers mean nothing in a file */
    copy.save = NULL;
    memcpy(out, hdr, 16);
    memcpy(out + 16, &copy, sizeof copy);
    memcpy(out + 16 + sizeof copy, d->save, d->save_size);
}

int duo_state_load(duo_t *d, const uint8_t *in, size_t len) {
    uint32_t hdr[4];
    if (len < 16) return DUO_FAIL;
    memcpy(hdr, in, 16);
    if (hdr[0] != STATE_MAGIC || hdr[1] != sizeof(struct duo) || hdr[2] != d->game_len ||
        hdr[3] != d->save_size || len != duo_state_size(d))
        return DUO_FAIL;
    uint8_t *game = d->game, *save = d->save;
    memcpy(d, in + 16, sizeof(struct duo));
    d->game = game;
    d->save = save;
    memcpy(d->save, in + 16 + sizeof(struct duo), d->save_size);
    return DUO_OK;
}

/* ------------------------------------------------------------------ state */

int duo_mapped(const duo_t *d) { return d->mapped; }
int duo_awake(const duo_t *d) { return d->awake; }
int duo_bank(const duo_t *d) { return d->bank; }
int duo_id_mode(const duo_t *d) { return d->id_mode; }
int duo_flash_id_mode(const duo_t *d) { return d->flash_id; }
uint16_t duo_waitcnt(const duo_t *d) { return d->waitcnt; }
uint32_t duo_save_writes(const duo_t *d) { return d->save_writes; }
uint32_t duo_ignored(const duo_t *d) { return d->ignored; }
size_t duo_save_size(const duo_t *d) { return d->save_size; }
void duo_save_copy(const duo_t *d, uint8_t *out) { memcpy(out, d->save, d->save_size); }
int duo_cmd_len(const duo_t *d) { return d->ncmd; }
uint32_t duo_flash_programs(const duo_t *d) { return d->flash_programs; }
uint32_t duo_flash_erases(const duo_t *d) { return d->flash_erases; }
void duo_flash_copy(const duo_t *d, uint8_t *out) { memcpy(out, d->flash, FLASH_SIZE); }
void duo_flash_poke(duo_t *d, uint32_t off, const uint8_t *data, uint32_t n) {   /* test fixture: set flash bytes directly */
    for (uint32_t i = 0; i < n && off + i < FLASH_SIZE; ++i) d->flash[off + i] = data[i];
}
