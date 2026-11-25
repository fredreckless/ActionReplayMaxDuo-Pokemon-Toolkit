/*
 * rfu_check: the DUO's GBA as the GAME, with a real Wireless Adapter in its link port
 * (firmware v4.2 program; "python duo_events.py adapter-check").
 *
 * The other adapter programs play the adapter for a game. This one does the opposite: it plays
 * the game's side of the link, as librfu does (Emerald decompilation: librfu_stwi.c
 * AgbRFU_SoftReset, librfu_sio32id.c, librfu_intr.c sio32intr_clock_master), and records every
 * answer the real adapter gives, so the PC can compare them with what adapter.c answers.
 *
 *   1. AgbRFU_SoftReset, then librfu's Sio32ID exchange as clock master (256 kHz): NINTENDO,
 *      and the adapter's ID (0x8001 expected).
 *   2. The commands a game sends on its way into a search, at 2 MHz, each with librfu's ready
 *      handshake (after every word: wait for the adapter's SO high, raise ours, wait for its SO
 *      low): 0x10 hello, 0x12 version, 0x13 status, 0x11 signal, 0x14 slots, 0x15 config,
 *      0x17 setup (Emerald's 0x003C0420), 0x16 broadcast data (an empty name, serial 0x0002).
 *   3. 0x1C start searching, 0x1D "search results?" once a frame for the seconds the PC asks for,
 *      keeping every host heard (its id, serial, game name, user name), 0x1E stop searching.
 *   4. 0x13 status again, then 0x3D sleep - as a game does when you cancel.
 *
 * In its default mode it never hosts (0x19), never connects (0x1F) and sends no data: the adapter only
 * answers questions and listens.
 *
 * HOST mode (GO with bit 16; "adapter-check --host"): after the questions, the DUO broadcasts what a
 * Mystery Gift distributor broadcasts (0x16: the serial the PC chose, a game name saying "Emerald, has a
 * Wonder Card", user name "DUO"; the layout adapter.c's build_host uses) and opens a host (0x19). It
 * polls "who has joined?" (0x1A) once a frame; when a game joins it closes the host to others (0x1B) and
 * reads what the game sends (0x26) once a frame, keeping the first frames, then hangs up (0x30) and
 * sleeps. It sends the game nothing (no 0x24), so the game's Mystery Gift gives up with its own
 * communication error: this stage only asks "does a real game find and join the DUO over the air?".
 * Nothing touches either cartridge.
 *
 * PC conversation (one packet answered per packet received):
 *   0x2A POLL arg  -> 0x2A value   (arg & 0xFF selects, arg >> 8 is an index or a parameter)
 *        0 status: bits 0-3 step (0 waiting, 1 reset+ID, 2 commands, 3 searching, 4 done, 5 failed),
 *          bits 8-15 entries logged, bits 16-23 hosts heard, bit 24 the ID exchange worked
 *        1 the adapter's ID (0 if none), bits 16-31: Sio32ID transfers used
 *        2 entry i head: cmd | retries << 8 | answer words << 16 (the header's length field) |
 *          bit 31 failed (no answer after librfu's two retries)
 *        3 entry i, word j (index = i * 16 + j): word 0 is the answer's header, then its data
 *        4 entry i timing: the longest wait (scanlines) for the adapter's SO high | for low << 16
 *        5 host k, word j (index = k * 8 + j): word 0 = id | polls when first heard << 16,
 *          words 1-7 as in the 0x1D answer (id/slot, then serial and the 13+1+8 bytes of names)
 *        6 searches: 0x1D polls made | polls answered with at least one host << 16
 *        7 host: child id | joined at poll << 16, and the frames received (index i: word i of the
 *          captured 0x26 answers, header words included, up to 64 words)
 *        8 set the host's serial (arg >> 8) and language (arg >> 24) before GO
 *        9 GO: start, with bits 8-15 = seconds to search or host (1-60; default 10), bit 16 = host mode
 *   0x2B STOP      -> 0x2B status, then this program returns to the firmware.
 */
typedef unsigned int u32;
typedef unsigned short u16;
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

#define REG16(a) (*(volatile u16 *)(a))
#define REG32(a) (*(volatile u32 *)(a))
#define SIODATA32 REG32(0x04000120)
#define SIOCNT    REG16(0x04000128)
#define RCNT      REG16(0x04000134)
#define VCOUNT    REG16(0x04000006)

#define CNT_INTERNAL 0x0001          /* we are the clock master */
#define CNT_2MHZ     0x0002
#define CNT_SI       0x0004          /* the adapter's SO */
#define CNT_SO       0x0008          /* ours */
#define CNT_START    0x0080
#define CNT_32BIT    0x1000

#define IDLE_WORD 0x80000000u
#define LINES_PER_FRAME 228
#define MS_LINES  16                 /* ~1 ms in scanlines (63.6 us each) */

void *memset(void *d, int c, unsigned n) { u8 *p = d; while (n--) *p++ = (u8)c; return d; }

static api_t *api;
static u8 pkt[8];
static u32 lines_total, last_vcount;
static u32 now(void)
{
    u32 v = VCOUNT & 0xFF;
    u32 d = v >= last_vcount ? v - last_vcount : v + LINES_PER_FRAME - last_vcount;
    last_vcount = v;
    lines_total += d;
    return lines_total;
}

/* ------------------------------------------------------------------ what we record */
#define LOG_N 24
#define LOG_W 16
#define HOST_N 16
static u32 log_head[LOG_N], log_word[LOG_N][LOG_W], log_time[LOG_N], log_count;
static u32 host[HOST_N][8], host_count;
static u32 step, adapter_id, id_xfers, search_s = 10, go, stop_requested, polls, polls_hit;
static u32 host_mode, host_serial = 0x7F7D, host_lang = 2, child, child_at, cap[64], cap_n;

static u32 status_word(void)
{
    return step | (log_count & 0xFF) << 8 | (host_count & 0xFF) << 16 | (adapter_id == 0x8001) << 24;
}

/* ------------------------------------------------------------------ the PC */
static int pc_service(void)
{
    if (!api->avail())
        return 0;
    api->recv8(pkt);
    u32 arg = pkt[4] | pkt[5] << 8 | pkt[6] << 16 | (u32)pkt[7] << 24;
    if (pkt[3] == 0x2B) {
        api->reply(0x2B, status_word());
        stop_requested = 1;
        return 1;
    }
    u32 v = 0xFFFFFFFF, idx = arg >> 8;
    switch (arg & 0xFF) {
    case 0: v = status_word(); break;
    case 1: v = adapter_id | id_xfers << 16; break;
    case 2: v = idx < LOG_N ? log_head[idx] : 0; break;
    case 3: v = (idx >> 4) < LOG_N ? log_word[idx >> 4][idx & 15] : 0; break;
    case 4: v = idx < LOG_N ? log_time[idx] : 0; break;
    case 5: v = (idx >> 3) < HOST_N ? host[idx >> 3][idx & 7] : 0; break;
    case 6: v = polls | polls_hit << 16; break;
    case 7: v = idx == 0 ? child | child_at << 16 : idx <= 64 ? cap[idx - 1] : cap_n; break;
    case 8: host_serial = idx & 0x7FFF; host_lang = (arg >> 24) & 0xF; v = host_serial; break;
    case 9:
        host_mode = idx >> 8 & 1;
        idx &= 0xFF;
        if (idx >= 1 && idx <= 60)
            search_s = idx;
        go = 1;
        v = search_s;
        break;
    }
    api->reply(0x2A, v);
    return 0;
}

/* wait some scanlines, still answering the PC */
static void pause_lines(u32 lines)
{
    u32 t0 = now();
    while (now() - t0 < lines && !stop_requested)
        pc_service();
}

/* ------------------------------------------------------------------ one 32-bit word, as clock master */
static int xfer(u32 out, u32 speed, u32 *in)
{
    u32 t0 = now();
    SIODATA32 = out;
    SIOCNT = CNT_32BIT | CNT_INTERNAL | speed;                  /* SO low */
    SIOCNT = CNT_32BIT | CNT_INTERNAL | speed | CNT_START;
    for (u32 spin = 0; SIOCNT & CNT_START; spin++)
        if (now() - t0 > 4 || spin > 20000)                      /* 32 bits take 128 us at 256 kHz */
            return 0;
    *in = SIODATA32;
    return 1;
}

/* ------------------------------------------------------------------ 1. reset and the ID exchange */
static void soft_reset(void)
{
    /* AgbRFU_SoftReset: RCNT 0x8000, 0x80A0, then 0x80A2 for 0x11 ticks of 1024 cycles (~1.1 ms) */
    RCNT = 0x8000;
    RCNT = 0x80A0;
    u32 t0 = now();
    while (now() - t0 < 18)
        RCNT = 0x80A2;
    RCNT = 0x80A0;
    SIOCNT = CNT_32BIT;
    pause_lines(2);
    RCNT = 0;                                                    /* Sio32IDInit */
    SIOCNT = CNT_32BIT;
}

static const u16 nintendo[4] = { 0x494E, 0x544E, 0x4E45, 0x4F44 };

/* librfu's Sio32ID as clock master (MS_mode = 1, as tests/sio32id_model.py Side(1)) */
static u32 check_id(void)
{
    u32 count = 0, send_id = 0, recv_id = 0, last = 0, out = 0;
    for (u32 round = 0; round < 30 * 8 && !stop_requested; round++) {
        for (int i = 0; i < 64; i++) {
            u32 d;
            if (!xfer(out, 0, &d))
                break;
            id_xfers++;
            u32 unk0 = d & 0xFFFF, r = d >> 16;                 /* their echo of ours (low), their id (high) */
            if (last == 0) {
                if (unk0 == recv_id) {
                    if (count < 4) {
                        if (recv_id == (u16)~send_id && r == (u16)~recv_id)
                            count++;
                    } else
                        last = r;
                } else
                    count = 0;
            }
            send_id = count < 4 ? nintendo[count] : 0x8001;
            recv_id = (u16)~r;
            out = send_id | recv_id << 16;
            /* MS_mode 1 (clock master): our id in the low half, the echo of theirs in the high half */
            if (last)
                return last;
            if (!(count || r == 0x494E))
                break;                                           /* the next Sio32IDMain() round */
            pause_lines(2);                                      /* librfu's 600-iteration delay */
        }
        pause_lines(2 * MS_LINES);
    }
    return 0;
}

/* ------------------------------------------------------------------ 2. a command, as librfu sends it */
static u32 cur_wait_hi, cur_wait_lo;

static int handshake(void)
{
    /* wait for the adapter's SO high (busy), raise ours, wait for its SO low (ready) */
    u32 t0 = now(), w;
    while (!(SIOCNT & CNT_SI)) {
        pc_service();
        if (now() - t0 > 80 * MS_LINES)
            return 0;
    }
    w = now() - t0;
    if (w > cur_wait_hi) cur_wait_hi = w;
    SIOCNT = CNT_32BIT | CNT_INTERNAL | CNT_2MHZ | CNT_SO;
    t0 = now();
    while (SIOCNT & CNT_SI) {
        pc_service();
        if (now() - t0 > 80 * MS_LINES)
            return 0;
    }
    w = now() - t0;
    if (w > cur_wait_lo) cur_wait_lo = w;
    SIOCNT = CNT_32BIT | CNT_INTERNAL | CNT_2MHZ;                /* SO low again */
    return 1;
}

static int attempt(u32 cmd, const u32 *data, u32 n, u32 *rx, u32 *rx_n)
{
    u32 state = 0, next = 0, ack_len = 0, got, k = 0;
    u32 out = 0x99660000 | n << 8 | cmd;
    for (;;) {
        if (!xfer(out, CNT_2MHZ, &got))
            return 0;
        if (state == 0) {                                        /* sending our request */
            if (got != IDLE_WORD)
                return 0;
            if (next < n) out = data[next++];
            else { state = 1; out = IDLE_WORD; }
        } else if (state == 1) {                                 /* the answer's header */
            if (got >> 16 != 0x9966)
                return 0;
            rx[0] = got; k = 1;
            ack_len = (got >> 8) & 0xFF;
            if (ack_len) { state = 2; out = IDLE_WORD; }
            else state = 3;
        } else {                                                 /* the answer's data */
            if (k < LOG_W * 2) rx[k] = got;
            k++;
            if (k > ack_len) state = 3;
            else out = IDLE_WORD;
        }
        if (!handshake())
            return 0;
        if (state == 3) {
            *rx_n = k;
            return 1;
        }
    }
}

static u32 rx[LOG_W * 2], rx_n;

/* librfu: up to two retries, 130 ms apart; the answer (header first) is left in rx */
static int command(u32 cmd, const u32 *data, u32 n, int logged)
{
    u32 tries = 0;
    cur_wait_hi = cur_wait_lo = 0;
    for (;;) {
        rx_n = 0;
        if (attempt(cmd, data, n, rx, &rx_n))
            break;
        SIOCNT = CNT_32BIT | CNT_INTERNAL | CNT_2MHZ;            /* SO low, as before a command */
        if (++tries > 2 || stop_requested) {
            if (logged && log_count < LOG_N) {
                log_head[log_count] = cmd | tries << 8 | 0x80000000u;
                log_time[log_count] = cur_wait_hi | cur_wait_lo << 16;
                log_count++;
            }
            return 0;
        }
        pause_lines(130 * MS_LINES);
    }
    if (logged && log_count < LOG_N) {
        u32 i = log_count++;
        log_head[i] = cmd | tries << 8 | ((rx[0] >> 8) & 0xFF) << 16;
        for (u32 j = 0; j < LOG_W && j < rx_n; j++)
            log_word[i][j] = rx[j];
        log_time[i] = cur_wait_hi | cur_wait_lo << 16;
    }
    return 1;
}

/* ------------------------------------------------------------------ 3. what the search hears */
static void keep_hosts(void)
{
    u32 words = (rx[0] >> 8) & 0xFF;                             /* 7 words per host */
    if (words)
        polls_hit++;
    for (u32 h = 0; h + 7 <= words && 1 + h + 7 <= LOG_W * 2; h += 7) {
        const u32 *e = rx + 1 + h;
        u32 k, same = 0;
        for (k = 0; k < host_count; k++) {
            same = 1;
            for (u32 j = 0; j < 7; j++)
                if (host[k][1 + j] != e[j]) { same = 0; break; }
            if (same) break;
        }
        if (!same && host_count < HOST_N) {
            host[host_count][0] = (e[0] & 0xFFFF) | (polls & 0xFFFF) << 16;
            for (u32 j = 0; j < 7; j++)
                host[host_count][1 + j] = e[j];
            host_count++;
        }
    }
}

/* ------------------------------------------------------------------ host mode: a distributor on the air */
static void host_config(u32 *cfg)
{
    /* serial (2), RfuGameData (13), checksum (1), user name (8): as adapter.c build_host */
    u8 b[24];
    static const u8 uname[8] = { 0xBE, 0xCF, 0xC9, 0x00, 0xFF, 0, 0, 0 };          /* "DUO " */
    u32 compat = host_lang | 1 << 5 | 1 << 7 | 1 << 8 | 1 << 9 | 3 << 10;         /* hasCard, Emerald */
    u8 sum = 0;
    memset(b, 0, sizeof b);
    b[0] = host_serial; b[1] = host_serial >> 8;
    b[2] = compat; b[3] = compat >> 8;
    b[4] = 0x34; b[5] = 0x12;                                    /* trainer ID */
    b[12] = 21;                                                  /* ACTIVITY_WONDER_CARD, not started */
    for (int i = 0; i < 8; i++) { b[16 + i] = uname[i]; sum += b[2 + i] + uname[i]; }
    b[15] = ~sum;
    for (int i = 0; i < 6; i++)
        cfg[i] = b[4 * i] | b[4 * i + 1] << 8 | b[4 * i + 2] << 16 | (u32)b[4 * i + 3] << 24;
}

static void run_host(void)
{
    u32 cfg[6];
    host_config(cfg);
    if (!command(0x16, cfg, 6, 1) || !command(0x19, 0, 0, 1))
        return;
    u32 t0 = now(), logged = 0;
    while (!stop_requested && !child && now() - t0 < search_s * 60 * LINES_PER_FRAME) {
        u32 f0 = now();
        if (!command(0x1A, 0, 0, !logged))
            return;
        logged = 1;
        polls++;
        if ((rx[0] >> 8) & 0xFF) {                               /* someone joined: id (16) and slot */
            child = rx[1] & 0xFFFF;
            child_at = polls;
            command(0x1A, 0, 0, 1);                              /* (logged: what joining looks like) */
        }
        while (now() - f0 < LINES_PER_FRAME && !stop_requested)
            pc_service();
    }
    command(0x1B, 0, 0, 1);                                      /* close the host to others */
    if (child) {
        command(0x13, 0, 0, 1);
        for (int f = 0; f < 120 && !stop_requested; f++) {       /* two seconds of the game's frames */
            u32 f0 = now();
            if (!command(0x26, 0, 0, f == 0))
                break;
            u32 n = (rx[0] >> 8) & 0xFF;
            if (n) polls_hit++;
            for (u32 j = 0; j < 1 + n && j < LOG_W * 2 && cap_n < 64; j++)
                if (n) cap[cap_n++] = rx[j];
            while (now() - f0 < LINES_PER_FRAME && !stop_requested)
                pc_service();
        }
        static const u32 slot0[1] = { 1 };
        command(0x30, slot0, 1, 1);                              /* hang up on slot 0 */
    }
}

/* ------------------------------------------------------------------ entry */
__attribute__((section(".text.start")))
u32 start(api_t *a)
{
    api = a;
    u16 saved_rcnt = RCNT, saved_siocnt = SIOCNT;
    last_vcount = VCOUNT & 0xFF;
    while (!go && !stop_requested)                               /* wait for the PC's GO */
        pc_service();
    if (!stop_requested) {
        step = 1;
        soft_reset();
        adapter_id = check_id();
        if (adapter_id != 0x8001) {
            step = 5;
        } else {
            static const u32 setup[1] = { 0x003C0420 };          /* what Emerald sends */
            /* serial 0x0002 and an empty game name: the user name's end mark and librfu's
             * checksum (~(sum of gname[0..7] + uname[0..7])) */
            static const u32 bdata[6] = { 0x00000002, 0, 0, 0, 0, 0x0000FFFF };
            static const u8 order[6] = { 0x10, 0x12, 0x13, 0x11, 0x14, 0x15 };
            step = 2;
            SIOCNT = CNT_32BIT | CNT_INTERNAL | CNT_2MHZ;        /* librfu's command mode, SO low */
            pause_lines(LINES_PER_FRAME);
            for (int i = 0; i < 6 && !stop_requested; i++)
                command(order[i], 0, 0, 1);
            command(0x17, setup, 1, 1);
            command(0x16, bdata, 6, 1);
            command(0x13, 0, 0, 1);
            step = 3;
            if (host_mode) {
                run_host();
            } else if (command(0x1C, 0, 0, 1)) {
                u32 t0 = now(), first_logged = 0;
                while (!stop_requested && now() - t0 < search_s * 60 * LINES_PER_FRAME) {
                    u32 f0 = now();
                    if (!command(0x1D, 0, 0, !first_logged)) {
                        break;
                    }
                    first_logged = 1;
                    polls++;
                    keep_hosts();
                    while (now() - f0 < LINES_PER_FRAME && !stop_requested)   /* once a frame */
                        pc_service();
                }
                command(0x1D, 0, 0, 1);                          /* the last answer, logged */
                command(0x1E, 0, 0, 1);
            }
            command(0x13, 0, 0, 1);
            command(0x3D, 0, 0, 1);                              /* sleep, as a game does */
            step = 4;
        }
    }
    SIOCNT = saved_siocnt & ~CNT_START;
    RCNT = saved_rcnt;
    while (!stop_requested)                                      /* the PC reads, then stops us */
        pc_service();
    return status_word();
}
