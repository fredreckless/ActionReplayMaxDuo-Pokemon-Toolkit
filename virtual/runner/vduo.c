/*
 * vduo - the Virtual DUO runner: two GBAs on a link cable in mGBA, one of them with the MAX DUO
 * (the shared C core, duocore.c) in its cartridge slot. No window: it's driven by a test script
 * over stdin/stdout, and by duo_events.py over a local TCP socket that stands in for USB.
 *
 *   vduo --duo-fw FW.bin [--slot GAME.gba --slot-save GAME.sav --slot-type sanyo]
 *        [--partner GAME.gba --partner-save GAME.sav] [--duo-player 0|1]
 *        (--partner none: a GBA with no cartridge in, waiting in its BIOS for a multiboot program)
 *        [--usb-port 7714] [--wait-for-hello] [--log-ctrl FILE]
 *
 * Nothing is ever written to the ROM or save files named here: every save lives in memory, and
 * leaves only through an explicit `save_sav` command.
 *
 * Commands (one per line on stdin; one reply line on stdout, "ok ..." or "err ..."):
 *   status                         frames, the DUO's mapping, the link's turn, counters
 *   run_frames PLAYER N            run until PLAYER (duo|partner) has shown N more frames
 *   keys PLAYER HEXMASK            buttons held from now on (GBA KEYINPUT bits, 1 = held)
 *   read PLAYER ADDR LEN           memory, as hex (no side effects on the cartridge)
 *   write PLAYER ADDR HEX          poke RAM (not the cartridge)
 *   flashpoke duo OFF HEX          set bytes of the DUO's flash directly (tests: the code list Datel's engine reads)
 * Environment: VDUO_PAUSED=1 runs the GBAs only inside run_frames (every run repeatable);
 * VDUO_FAKE_EPOCH=SECONDS gives the partner's cartridge clock that start time, running with the emulation.
 *   state_save PLAYER PATH         an mGBA save state (the DUO's GBA: the core's state too)
 *   state_load PLAYER PATH
 *   screenshot PLAYER PATH         a PNG of the current frame
 *   audio PLAYER PATH|-            from now on, its sound to PATH (16-bit stereo, 32768 Hz, raw); - stops
 *   audio_pos PLAYER               how many samples of its sound are in the file so far
 *   save_sav PLAYER PATH           the cartridge's save as it stands now, to a new file
 *   save_flash duo PATH            the DUO's own flash (512 KB) as it stands: its codes database
 *                                  survives switch-ons, so this is what --duo-fw takes next time
 *   power_on                       start the DUO's GBA (with --wait-for-hello it starts off)
 *   reset PLAYER                   a soft reset (the GBA restarts; the DUO's USB chip doesn't)
 *   events                         unmodelled control-area accesses and faults so far
 *   quit
 *
 * USB socket (one client at a time), frames of 9 bytes:
 *   client -> vduo   'W' + 8 bytes   the PC writes a packet; vduo answers 'A' (taken) or 'N'
 *                                    (refused: the USB chip still holds the PC's last packet)
 *   vduo -> client   'R' + 8 bytes   a packet from the GBA
 *
 * Two GBAs are scheduled cooperatively on one thread with mGBA's lockstep link driver: a GBA
 * that has to wait for the other leaves its run loop early and isn't run until it's signalled,
 * which keeps every link transfer deterministic.
 */
#include <mgba/core/core.h>
#include <mgba/core/blip_buf.h>
#include <mgba/core/config.h>
#include <mgba/core/log.h>
#include <mgba/core/lockstep.h>
#include <mgba/gba/core.h>
#include <mgba/internal/gba/gba.h>
#include <mgba/internal/gba/io.h>
#include <mgba/internal/gba/memory.h>
#include <mgba/internal/gba/savedata.h>
#include <mgba/internal/gba/sio/lockstep.h>
#include <mgba-util/png-io.h>
#include <mgba-util/vfs.h>

#include "duocore.h"

#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <poll.h>
#include <signal.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

#define ROM_SPACE 0x02000000u
#define MAX_EVENTS 256

/* ------------------------------------------------------------------ the DUO, as a cartridge-bus device */

struct Event { char text[200]; unsigned count; };

struct Duo {
	struct GBACartBus bus;
	duo_t* core;
	struct GBA* gba;
	int rtc;                    /* the slot's game has a real-time clock (Ruby, Sapphire, Emerald) */
	uint8_t usbOut[64][8];      /* GBA packets on their way to the PC */
	int usbOutHead, usbOutTail;
	struct Event events[MAX_EVENTS];
	int nEvents;
	unsigned violations, bad, failures, packetsFromGba, packetsFromPc;
	FILE* ctrlLog;
};

static void note(struct Duo* duo, const char* fmt, ...) {
	char text[200];
	va_list ap;
	va_start(ap, fmt);
	vsnprintf(text, sizeof(text), fmt, ap);
	va_end(ap);
	for (int i = 0; i < duo->nEvents; ++i) {
		if (!strcmp(duo->events[i].text, text)) {
			++duo->events[i].count;
			return;
		}
	}
	if (duo->nEvents < MAX_EVENTS) {
		snprintf(duo->events[duo->nEvents].text, sizeof(duo->events[0].text), "%s", text);
		duo->events[duo->nEvents++].count = 1;
	}
}

static uint32_t pcOf(struct Duo* duo) {
	return duo->gba->cpu->gprs[ARM_PC] - (duo->gba->cpu->executionMode == MODE_THUMB ? 4 : 8);
}

static void render(struct Duo* duo, uint32_t lo, uint32_t hi) {
	if (hi > ROM_SPACE) {
		hi = ROM_SPACE;
	}
	if (hi > lo) {
		duo_render(duo->core, DUO_ROM_BASE + lo, (uint8_t*) duo->gba->memory.rom + lo, hi - lo);
	}
}

static void apply(struct Duo* duo, const duo_result* r) {
	if (r->flags & DUO_F_ROM_CHANGED) {
		render(duo, r->rom_lo, r->rom_hi);
		render(duo, r->rom_lo2, r->rom_hi2);
	}
	if (r->flags & DUO_F_VIOLATION) {
		++duo->violations;
		note(duo, "save violation: %s (pc %08X)", r->msg, pcOf(duo));
	}
	if (r->flags & DUO_F_FLASH_CHANGED) {
		note(duo, "the DUO's flash programmed or erased (Datel's own code, pc in %s)",
		     (pcOf(duo) >> 24) == 3 ? "IWRAM" : (pcOf(duo) >> 24) == 2 ? "EWRAM" : "ROM");
	}
	if (r->flags & DUO_F_BAD) {
		++duo->bad;
		note(duo, "bad access: %s (pc %08X)", r->msg, pcOf(duo));
	}
	if (r->flags & DUO_F_USB_SENT) {
		uint8_t pkt[8];
		if (duo_usb_take(duo->core, pkt)) {
			memcpy(duo->usbOut[duo->usbOutTail], pkt, 8);
			duo->usbOutTail = (duo->usbOutTail + 1) % 64;
			++duo->packetsFromGba;
		}
	}
}

static int unmodelled(uint32_t address) {
	return address >= DUO_CTRL_LO && address <= DUO_CTRL_HI && (address & ~1u) != 0x09FE01C0u && (address & ~1u) != 0x09FE01E0u;
}

/* The game's real-time clock (Ruby, Sapphire, Emerald): the DUO passes the cartridge's GPIO through, so
 * with the game mapped in, 0x080000C4-0x080000C9 go to mGBA's own RTC (its pins live in the ROM buffer). */
static int gpioReg(struct Duo* duo, uint32_t address) {
	uint32_t a = address & 0x0FFFFFFFu;
	return duo->rtc && duo_mapped(duo->core) && a >= 0x080000C4u && a <= 0x080000C9u;
}

static uint32_t _duoLoad(struct GBACartBus* bus, uint32_t address, int width) {
	struct Duo* duo = bus->context;
	duo_result r;
	if (gpioReg(duo, address)) {
		uint8_t* rom = (uint8_t*) duo->gba->memory.rom;
		uint32_t a = address & 0xFFFFFF;
		return width == 1 ? rom[a] : width == 2 ? rom[a] | rom[a + 1] << 8 : rom[a] | rom[a + 1] << 8 | rom[a + 2] << 16 | (uint32_t) rom[a + 3] << 24;
	}
	uint32_t v = duo_read(duo->core, address, width, &r);
	apply(duo, &r);
	if (unmodelled(address) && !duo_mapped(duo->core)) {
		note(duo, "unmodelled read %08X/%d -> %X (pc %08X)", address, width, v, pcOf(duo));
		if (duo->ctrlLog) {
			fprintf(duo->ctrlLog, "R %08X %d %X pc=%08X\n", address, width, v, pcOf(duo));
		}
	} else if (duo->ctrlLog && address >= DUO_CTRL_LO && address <= DUO_CTRL_HI) {
		fprintf(duo->ctrlLog, "r %08X %d %04X pc=%08X\n", address, width, v, pcOf(duo));
	}
	return v;
}

static void _duoStore(struct GBACartBus* bus, uint32_t address, int width, uint32_t value) {
	struct Duo* duo = bus->context;
	duo_result r;
	if (duo->ctrlLog && address >= DUO_CTRL_LO && address <= DUO_CTRL_HI) {
		fprintf(duo->ctrlLog, "w %08X %d %04X pc=%08X\n", address, width, value, pcOf(duo));
	}
	if (gpioReg(duo, address)) {
		GBAHardwareGPIOWrite(&duo->gba->memory.hw, address & 0xFFFFFE, (uint16_t) value);
		return;
	}
	duo_write(duo->core, address, width, value, &r);
	if (r.status == DUO_FAIL) {
		/* on hardware the write simply does nothing that we know of: record it and carry on */
		++duo->failures;
		note(duo, "%s (pc %08X)", r.msg, pcOf(duo));
		if (duo->ctrlLog) {
			fprintf(duo->ctrlLog, "W %08X %d %X pc=%08X %s\n", address, width, value, pcOf(duo), r.msg);
		}
		return;
	}
	apply(duo, &r);
}

static void _duoFetch(struct GBACartBus* bus, uint32_t address) {
	struct Duo* duo = bus->context;
	if (duo_wants_rom_reads(duo->core)) {        /* running game code wakes the save chip too */
		duo_result r;
		duo_read(duo->core, address & ~1u, 2, &r);
		apply(duo, &r);
	}
}

static void _duoWaitcnt(struct GBACartBus* bus, uint16_t value) {
	struct Duo* duo = bus->context;
	duo_result r;
	duo_set_waitcnt(duo->core, value, &r);
	apply(duo, &r);
}

/* ------------------------------------------------------------------ players and the link */

struct Wire {                       /* normal mode's two wires (see wireWrite) */
	struct GBASIODriver d;
	struct Player* p;
	struct mTimingEvent done;
	uint32_t sent;
};

struct Player {
	const char* name;
	struct mCore* core;
	struct GBASIOLockstepNode node;
	struct Wire wire;
	color_t* video;
	int awake;              /* 1: may run; 0: waiting for the link */
	unsigned waitMask;
	int32_t cyclesPosted;
	int powered;
	int64_t timeOffset;     /* so a GBA switched on later keeps pace from then on */
	int64_t clock;          /* emulated cycles run (mGBA's own 64-bit count needs its debuggers) */
	uint32_t lastMaster;
	struct VFile* save;     /* in memory: the files on disk are never written */
	FILE* audio;            /* recording: its sound, 16-bit stereo at 32768 Hz, raw */
};

static struct Player players[2];
static int nPlayers;
static struct GBASIOLockstep lockstep;
static struct Duo duo;
static struct Player* duoPlayer;
static struct Player* partnerPlayer;

static uint32_t masterOf(struct Player* p) {
	/* (21 November: with the cycles run since the last event, so "which GBA is behind" is exact
	 * to the instruction - normal mode's handshakes need it; masterCycles alone moves in jumps) */
	return (uint32_t) mTimingCurrentTime(&((struct GBA*) p->core->board)->timing);
}

static void tick(struct Player* p) {             /* after running: count the cycles (wrap-safe) */
	uint32_t m = masterOf(p);
	p->clock += (uint32_t) (m - p->lastMaster);
	p->lastMaster = m;
}

static void resync(struct Player* p) {           /* after a reset or a state load */
	p->lastMaster = masterOf(p);
}

static int64_t timeOf(struct Player* p) {
	return p->clock + p->timeOffset;
}

static void switchOn(struct Player* p) {
	/* line its clock up with the GBAs already running, so it neither races nor waits */
	int64_t now = -1;
	for (int i = 0; i < nPlayers; ++i) {
		if (&players[i] != p && players[i].powered && (now < 0 || timeOf(&players[i]) < now)) {
			now = timeOf(&players[i]);
		}
	}
	if (now >= 0) {
		p->timeOffset = now - p->clock;
	}
	p->powered = 1;
}

static FILE* linkLog;           /* --log-link: every change in what each GBA received on the cable */
static uint16_t lastMulti[2][5];

static void logLink(struct Player* p) {
	if (!linkLog) {
		return;
	}
	struct GBA* g = p->core->board;
	int i = p - players;
	uint16_t now[5] = { g->memory.io[REG_SIOMULTI0 >> 1], g->memory.io[REG_SIOMULTI1 >> 1],
	                    g->memory.io[REG_SIOMULTI2 >> 1], g->memory.io[REG_SIOMULTI3 >> 1], g->memory.io[REG_SIOMLT_SEND >> 1] };
	if (memcmp(now, lastMulti[i], sizeof(now))) {
		memcpy(lastMulti[i], now, sizeof(now));
		fprintf(linkLog, "%-7s f%-6u got %04x %04x %04x %04x  sends %04x  siocnt %04x\n", p->name,
		        p->core->frameCounter(p->core), now[0], now[1], now[2], now[3], now[4], g->sio.siocnt);
	}
}

static struct Player* byId(int id) {
	for (int i = 0; i < nPlayers; ++i) {
		if (players[i].node.id == id) {
			return &players[i];
		}
	}
	return NULL;
}

/* The same bookkeeping as mGBA's Qt frontend (MultiplayerController.cpp), with "wait" meaning
 * "don't run this GBA" instead of blocking a thread. */
static bool _signal(struct mLockstep* ls, unsigned mask) {
	UNUSED(ls);
	struct Player* p = byId(0);
	p->waitMask &= ~mask;
	if (!p->waitMask && p->awake < 1) {
		p->awake = 1;
		return true;
	}
	return false;
}

static bool _wait(struct mLockstep* ls, unsigned mask) {
	UNUSED(ls);
	struct Player* p = byId(0);
	p->waitMask |= mask;
	if (p->awake > 0) {
		p->awake = 0;
		return true;
	}
	return false;
}

static void _addCycles(struct mLockstep* ls, int id, int32_t cycles) {
	UNUSED(ls);
	if (cycles < 0) {
		abort();
	}
	if (!id) {
		for (int i = 1; i < nPlayers; ++i) {
			struct Player* p = byId(i);
			if (p->node.d.p->mode > SIO_MULTI) {
				continue;
			}
			p->cyclesPosted += cycles;
			if (p->awake < 1) {
				p->node.nextEvent += p->cyclesPosted;
			}
			p->awake = 1;
		}
	} else {
		byId(id)->cyclesPosted += cycles;
	}
}

static int32_t _useCycles(struct mLockstep* ls, int id, int32_t cycles) {
	UNUSED(ls);
	struct Player* p = byId(id);
	p->cyclesPosted -= cycles;
	if (p->cyclesPosted <= 0) {
		p->awake = 0;
	}
	return p->cyclesPosted;
}

static int32_t _unusedCycles(struct mLockstep* ls, int id) {
	UNUSED(ls);
	return byId(id)->cyclesPosted;
}

static void _unload(struct mLockstep* ls, int id) {
	UNUSED(ls);
	if (id) {
		struct Player* p = byId(id);
		p->cyclesPosted = 0;
		struct Player* m = byId(0);
		m->waitMask &= ~(1 << id);
		if (!m->waitMask && m->awake < 1) {
			m->awake = 1;
		}
	} else {
		for (int i = 1; i < nPlayers; ++i) {
			struct Player* p = byId(i);
			p->cyclesPosted += lockstep.players[0]->eventDiff;
			if (p->awake < 1) {
				p->node.nextEvent += p->cyclesPosted;
				p->awake = 1;
			}
		}
	}
}

/* ------------------------------------------------------------------ setting up */

static void _quietLog(struct mLogger* logger, int category, enum mLogLevel level, const char* format, va_list args) {
	UNUSED(logger);
	if (level & (mLOG_FATAL | mLOG_ERROR)) {
		fprintf(stderr, "mgba [%s]: ", mLogCategoryName(category));
		vfprintf(stderr, format, args);
		fputc('\n', stderr);
	}
}
static struct mLogger quietLogger = { .log = _quietLog };

static uint8_t* slurp(const char* path, size_t* len) {
	FILE* f = fopen(path, "rb");
	if (!f) {
		fprintf(stderr, "vduo: can't open %s: %s\n", path, strerror(errno));
		exit(2);
	}
	fseek(f, 0, SEEK_END);
	long n = ftell(f);
	fseek(f, 0, SEEK_SET);
	uint8_t* buf = malloc(n ? n : 1);
	if (fread(buf, 1, n, f) != (size_t) n) {
		fprintf(stderr, "vduo: can't read %s\n", path);
		exit(2);
	}
	fclose(f);
	*len = n;
	return buf;
}

static struct VFile* memCopy(const uint8_t* data, size_t len) {
	struct VFile* vf = VFileMemChunk(NULL, len);
	vf->write(vf, data, len);
	vf->seek(vf, 0, SEEK_SET);
	return vf;
}

#define AUDIO_RATE 32768

static void drainAudio(struct Player* p) {     /* the sound so far, interleaved, to its file */
	blip_t* l = p->core->getAudioChannel(p->core, 0);
	blip_t* r = p->core->getAudioChannel(p->core, 1);
	int16_t buf[2 * 1024];
	int n;
	while ((n = blip_samples_avail(l)) > 0) {
		if (n > 1024) {
			n = 1024;
		}
		blip_read_samples(l, buf, n, true);
		blip_read_samples(r, buf + 1, n, true);
		fwrite(buf, 4, n, p->audio);
	}
}

static struct mCore* newCore(struct Player* p) {
	struct mCore* core = GBACoreCreate();
	core->init(core);
	mCoreInitConfig(core, NULL);
	mCoreConfigSetValue(&core->config, "idleOptimization", "ignore");   /* never skip a polling loop */
	mCoreConfigSetIntValue(&core->config, "skipBios", 1);              /* mGBA's own BIOS, straight to the cartridge */
	mCoreConfigSetIntValue(&core->config, "volume", 0x100);            /* full volume (its default is silence) */
	mCoreLoadConfig(core);
	unsigned w, h;
	core->desiredVideoDimensions(core, &w, &h);
	p->video = calloc(w * h, sizeof(color_t));
	core->setVideoBuffer(core, p->video, w);
	core->setAudioBufferSize(core, 2048);
	p->core = core;
	return core;
}

/* ------------------------------------------------------------------ normal mode (21 November 2026)
 * mGBA 0.10.5's link cable carries normal mode one way only (its own TODO): each GBA receives the
 * one before it, the master FFFFh, and the slave's SO never reaches the master's SI. The Wireless
 * Adapter conversation (Mystery Gift: the DUO playing the adapter) needs the real thing, so for two
 * GBAs normal mode is wired here instead, as GBATEK's "SIO Normal Mode" describes it:
 *   - each GBA's SO pin (SIOCNT bit 3) is the other's SI (SIOCNT bit 2), at once;
 *   - at 2 MHz a slave's first bit goes out at its SO level, not its word's top bit (see wireDone);
 *   - a master's START (internal clock) clocks 8 or 32 bits at 256 kHz or 2 MHz; when they're done
 *     the two words are exchanged if the slave was armed (both STARTs clear, each IRQ if enabled),
 *     and if it wasn't, the master reads every bit as the slave's SO level and the slave sees nothing.
 * Multi-player mode stays on mGBA's lockstep, unchanged. */
static struct Player* otherOf(struct Player* p) {
	return p == &players[0] ? &players[1] : &players[0];
}

static int wirePin(struct Player* p) {         /* SO: SIOCNT bit 3, armed or not */
	struct GBA* gba = p->core->board;
	return gba->sio.siocnt >> 3 & 1;
}

static void wireSiTo(struct Player* to, int pin) {
	struct GBA* gba = to->core->board;
	gba->sio.siocnt = (gba->sio.siocnt & ~0x0004) | (pin << 2);
}

static void wireFinish(struct Player* p, uint32_t got) {
	struct GBA* gba = p->core->board;
	if (gba->sio.mode == SIO_NORMAL_32) {
		gba->memory.io[REG_SIODATA32_LO >> 1] = got;
		gba->memory.io[REG_SIODATA32_HI >> 1] = got >> 16;
	} else {
		gba->memory.io[REG_SIODATA8 >> 1] = got & 0xFF;
	}
	gba->sio.siocnt &= ~0x0080;
	if (gba->sio.siocnt & 0x4000) {
		GBARaiseIRQ(gba, GBA_IRQ_SIO, 0);
	}
}

static uint32_t wireWord(struct Player* p) {
	struct GBA* gba = p->core->board;
	if (gba->sio.mode == SIO_NORMAL_32) {
		return gba->memory.io[REG_SIODATA32_LO >> 1] | (uint32_t) gba->memory.io[REG_SIODATA32_HI >> 1] << 16;
	}
	return gba->memory.io[REG_SIODATA8 >> 1] & 0xFF;
}

static void wireDone(struct mTiming* timing, void* context, uint32_t late) {
	UNUSED(timing);
	UNUSED(late);
	struct Player* p = context;                       /* the master */
	struct Player* o = otherOf(p);
	struct GBA* og = o->core->board;
	int bits = ((struct GBA*) p->core->board)->sio.mode == SIO_NORMAL_32 ? 32 : 8;
	uint32_t got;
	if (o->powered && (og->sio.mode == SIO_NORMAL_32 || og->sio.mode == SIO_NORMAL_8)
	        && (og->sio.siocnt & 0x0081) == 0x0080) {
		/* a slave's first bit goes out at its SO level, not the word's top bit (the DUO's lab
		 * sessions: "only the first bit is late", adapter.c E_FIRSTBIT - which is why it always
		 * loads a word with SO at its top bit, and checks the game's slave words without it) */
		got = wireWord(o);
		if (((struct GBA*) p->core->board)->sio.siocnt & 0x0002) {   /* (at 2 MHz: at 256 kHz it's in time) */
			got = (got & (bits == 32 ? 0x7FFFFFFF : 0x7F)) | (uint32_t) wirePin(o) << (bits - 1);
		}
		wireFinish(o, p->wire.sent);
	} else {
		got = wirePin(o) ? (bits == 32 ? 0xFFFFFFFF : 0xFF) : 0;
	}
	wireFinish(p, got);
	if (getenv("VDUO_WIRE_LOG")) {
		FILE* f = fopen(getenv("VDUO_WIRE_LOG"), "a");
		fprintf(f, "DONE %s got %08x  other cnt %04x clocks %lld/%lld\n", p->name, got, og->sio.siocnt,
		        (long long) timeOf(p), (long long) timeOf(o));
		fclose(f);
	}
	wireSiTo(o, wirePin(p));
	wireSiTo(p, wirePin(o));
}

static uint16_t wireWrite(struct GBASIODriver* driver, uint32_t address, uint16_t value) {
	struct Wire* w = (struct Wire*) driver;
	struct Player* p = w->p;
	struct Player* o = otherOf(p);
	struct GBA* gba = p->core->board;
	if (!o->core) {                                     /* no other GBA on the cable (a game alone in the */
		if (address == REG_SIOCNT) {                    /* DUO's slot): SI floats high, nothing answers */
			value |= 0x0004;
		}
		return value;
	}
	static FILE* dbg;
	if (getenv("VDUO_WIRE_LOG")) {
		if (!dbg) dbg = fopen(getenv("VDUO_WIRE_LOG"), "a");
		fprintf(dbg, "%s f%u t%lld w%03x %04x cnt %04x data %08x mode %d\n", p->name, p->core->frameCounter(p->core),
		        (long long) timeOf(p), address, value, gba->sio.siocnt, wireWord(p), gba->sio.mode);
		fflush(dbg);
	}
	if (address == REG_SIOCNT) {
		value = (value & ~0x0004) | (wirePin(o) << 2);     /* SI: the other's SO */
		int starting = (value & 0x0081) == 0x0081 && (gba->sio.siocnt & 0x0081) != 0x0081;
		gba->sio.siocnt = value;                            /* (so the pin below sees it) */
		if (starting) {                                     /* a master's START: clock it out */
			w->sent = wireWord(p);
			int bits = gba->sio.mode == SIO_NORMAL_32 ? 32 : 8;
			int32_t cycles = bits * ((value & 2) ? 8 : 64);
			mTimingDeschedule(&gba->timing, &w->done);
			mTimingSchedule(&gba->timing, &w->done, cycles);
		}
		wireSiTo(o, wirePin(p));
	}
	return value;
}

static void attachLink(struct Player* p) {
	struct GBA* gba = p->core->board;
	GBASIOLockstepNodeCreate(&p->node);
	GBASIOLockstepAttachNode(&lockstep, &p->node);
	GBASIOSetDriver(&gba->sio, &p->node.d, SIO_MULTI);
	memset(&p->wire, 0, sizeof(p->wire));
	p->wire.p = p;
	p->wire.d.writeRegister = wireWrite;
	p->wire.done.context = p;
	p->wire.done.callback = wireDone;
	p->wire.done.name = "Virtual DUO normal-mode wire";
	p->wire.done.priority = 0x80;
	GBASIOSetDriver(&gba->sio, &p->wire.d, SIO_NORMAL_32);
	p->awake = 1;
}

static void duoAfterReset(void) {
	struct GBA* gba = duoPlayer->core->board;
	gba->memory.cartBus = &duo.bus;
	gba->memory.hw.devices = HW_NONE;            /* the DUO's own header mustn't switch on an RTC */
	if (duo.rtc) {
		GBAHardwareInitRTC(&gba->memory.hw);     /* the game's clock, reached through the DUO (gpioReg) */
	}
	GBASavedataForceType(&gba->memory.savedata, SAVEDATA_FORCE_NONE);
	gba->idleOptimization = IDLE_LOOP_IGNORE;
	duo.gba = gba;
	duo_result r;
	duo_set_waitcnt(duo.core, gba->memory.io[REG_WAITCNT >> 1], &r);
	render(&duo, 0, ROM_SPACE);                   /* what the cartridge reads now */
}

/* ------------------------------------------------------------------ USB socket */

static int usbListen = -1, usbClient = -1;
static uint8_t usbIn[9];
static int usbInLen;

static void usbOpen(int port) {
	usbListen = socket(AF_INET, SOCK_STREAM, 0);
	int one = 1;
	setsockopt(usbListen, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));
	struct sockaddr_in a = { .sin_family = AF_INET, .sin_port = htons(port), .sin_addr.s_addr = htonl(INADDR_LOOPBACK) };
	if (bind(usbListen, (struct sockaddr*) &a, sizeof(a)) || listen(usbListen, 1)) {
		fprintf(stderr, "vduo: can't listen on 127.0.0.1:%d: %s\n", port, strerror(errno));
		exit(2);
	}
	fcntl(usbListen, F_SETFL, O_NONBLOCK);
}

static void usbClose(void) {
	if (usbClient >= 0) {
		close(usbClient);
	}
	usbClient = -1;
	usbInLen = 0;
}

static void usbService(void) {
	if (usbListen < 0) {
		return;
	}
	if (usbClient < 0) {
		usbClient = accept(usbListen, NULL, NULL);
		if (usbClient < 0) {
			return;
		}
		fcntl(usbClient, F_SETFL, O_NONBLOCK);
		int one = 1;
		setsockopt(usbClient, IPPROTO_TCP, TCP_NODELAY, &one, sizeof(one));
	}
	for (;;) {                                   /* PC packets in */
		ssize_t n = recv(usbClient, usbIn + usbInLen, 9 - usbInLen, 0);
		if (n == 0) {
			usbClose();
			return;
		}
		if (n < 0) {
			if (errno != EAGAIN && errno != EWOULDBLOCK) {
				usbClose();
				return;
			}
			break;
		}
		usbInLen += n;
		if (usbInLen < 9) {
			continue;
		}
		usbInLen = 0;
		if (usbIn[0] != 'W') {
			usbClose();
			return;
		}
		duo_result r;
		char answer = duo_usb_from_pc(duo.core, usbIn + 1, 8, &r) == DUO_OK ? 'A' : 'N';
		if (answer == 'A') {
			++duo.packetsFromPc;
		}
		if (send(usbClient, &answer, 1, MSG_NOSIGNAL) != 1) {
			usbClose();
			return;
		}
	}
	while (duo.usbOutHead != duo.usbOutTail) {    /* GBA packets out */
		uint8_t frame[9] = { 'R' };
		memcpy(frame + 1, duo.usbOut[duo.usbOutHead], 8);
		if (send(usbClient, frame, 9, MSG_NOSIGNAL) != 9) {
			usbClose();
			return;
		}
		duo.usbOutHead = (duo.usbOutHead + 1) % 64;
	}
}

/* ------------------------------------------------------------------ commands */

static struct Player* named(const char* name) {
	if (name && !strcmp(name, "duo")) {
		return duoPlayer;
	}
	if (name && !strcmp(name, "partner")) {
		return partnerPlayer;
	}
	return NULL;
}

static int writeFile(const char* path, const void* a, size_t na, const void* b, size_t nb) {
	FILE* f = fopen(path, "wb");
	if (!f) {
		return 0;
	}
	int ok = fwrite(a, 1, na, f) == na && (!nb || fwrite(b, 1, nb, f) == nb);
	return fclose(f) == 0 && ok;
}

static void reply(const char* fmt, ...) {
	va_list ap;
	va_start(ap, fmt);
	vfprintf(stdout, fmt, ap);
	va_end(ap);
	fputc('\n', stdout);
	fflush(stdout);
}

/* A pending run_frames: answered from the main loop once the frames have gone by. */
static struct Player* waitPlayer;
static uint32_t waitUntil;
static int quitting;

static void command(char* line) {
	char* argv[8] = { 0 };
	int argc = 0;
	for (char* t = strtok(line, " \t\r\n"); t && argc < 8; t = strtok(NULL, " \t\r\n")) {
		argv[argc++] = t;
	}
	if (!argc) {
		return;
	}
	const char* c = argv[0];
	struct Player* p = named(argv[1]);
	if (!strcmp(c, "quit")) {
		quitting = 1;
		reply("ok bye");
	} else if (!strcmp(c, "status")) {
		reply("ok duo_frames=%u partner_frames=%u powered=%d mapped=%#x awake=%d turn=%s "
		      "from_pc=%u from_gba=%u violations=%u bad=%u unmodelled_writes=%u flash_programs=%u flash_erases=%u events=%d",
		      duoPlayer->core->frameCounter(duoPlayer->core),
		      partnerPlayer ? partnerPlayer->core->frameCounter(partnerPlayer->core) : 0,
		      duoPlayer->powered, duo_mapped(duo.core), duo_awake(duo.core), duo_usb_turn(duo.core) ? "gba" : "pc",
		      duo.packetsFromPc, duo.packetsFromGba, duo.violations, duo.bad, duo.failures,
		      duo_flash_programs(duo.core), duo_flash_erases(duo.core), duo.nEvents);
	} else if (!strcmp(c, "link")) {
		char out[600];
		int n = snprintf(out, sizeof(out), "ok transfer=%d attached=%d multi=%d", lockstep.d.transferActive,
		                 lockstep.d.attached, lockstep.attachedMulti);
		for (int i = 0; i < nPlayers; ++i) {
			struct Player* q = &players[i];
			struct GBA* g = q->core->board;
			n += snprintf(out + n, sizeof(out) - n, " | %s id=%d awake=%d wait=%u posted=%d next=%d diff=%d mode=%d siocnt=%04x frames=%u time=%lld",
			              q->name, q->node.id, q->awake, q->waitMask, q->cyclesPosted, q->node.nextEvent, q->node.eventDiff,
			              q->node.mode, g->sio.siocnt, q->core->frameCounter(q->core), (long long) timeOf(q));
		}
		reply("%s", out);
	} else if (!strcmp(c, "events")) {
		for (int i = 0; i < duo.nEvents; ++i) {
			fprintf(stdout, "event %u %s\n", duo.events[i].count, duo.events[i].text);
		}
		reply("ok %d", duo.nEvents);
	} else if (!strcmp(c, "power_on")) {
		if (!duoPlayer->powered) {
			switchOn(duoPlayer);
		}
		reply("ok");
	} else if (!p) {
		reply("err unknown command or player: %s %s", c, argv[1] ? argv[1] : "");
	} else if (!strcmp(c, "run_frames") && argc == 3) {
		waitPlayer = p;
		waitUntil = p->core->frameCounter(p->core) + strtoul(argv[2], NULL, 0);
		if (p == duoPlayer && !p->powered) {
			reply("err the DUO's GBA is off");
			waitPlayer = NULL;
		}
	} else if (!strcmp(c, "keys") && argc == 3) {
		p->core->setKeys(p->core, strtoul(argv[2], NULL, 16));
		reply("ok");
	} else if (!strcmp(c, "read") && argc == 4) {
		uint32_t a = strtoul(argv[2], NULL, 0), n = strtoul(argv[3], NULL, 0);
		if (n > 0x40000) {
			reply("err too long");
			return;
		}
		char* hex = malloc(2 * n + 1);
		for (uint32_t i = 0; i < n; ++i) {
			uint32_t b;
			if (p == duoPlayer && (a + i) >= DUO_ROM_BASE && (a + i) < 0x10000000u) {
				uint8_t one;
				duo_render(duo.core, a + i, &one, 1);
				b = one;
			} else {
				b = p->core->rawRead8(p->core, a + i, -1);
			}
			sprintf(hex + 2 * i, "%02x", b & 0xFF);
		}
		hex[2 * n] = 0;
		reply("ok %s", hex);
		free(hex);
	} else if (!strcmp(c, "flashpoke") && argc == 4) {     /* flashpoke duo OFF HEX: the DUO's flash, directly (tests) */
		uint32_t off = strtoul(argv[2], NULL, 0);
		size_t n = strlen(argv[3]) / 2;
		uint8_t *buf = malloc(n ? n : 1);
		for (size_t i = 0; i < n; ++i) { unsigned b; sscanf(argv[3] + 2 * i, "%2x", &b); buf[i] = (uint8_t) b; }
		duo_flash_poke(duo.core, off, buf, (uint32_t) n);
		free(buf);
		reply("ok");
	} else if (!strcmp(c, "write") && argc == 4) {
		uint32_t a = strtoul(argv[2], NULL, 0);
		size_t n = strlen(argv[3]) / 2;
		if (a >= 0x08000000u) {
			reply("err only RAM can be poked");
			return;
		}
		for (size_t i = 0; i < n; ++i) {
			unsigned b;
			sscanf(argv[3] + 2 * i, "%2x", &b);
			p->core->rawWrite8(p->core, a + i, -1, b);
		}
		reply("ok");
	} else if (!strcmp(c, "state_save") && argc == 3) {
		size_t n = p->core->stateSize(p->core);
		uint8_t* st = malloc(n);
		p->core->saveState(p->core, st);
		size_t m = p == duoPlayer ? duo_state_size(duo.core) : 0;
		uint8_t* ds = m ? malloc(m) : NULL;
		if (ds) {
			duo_state_save(duo.core, ds);
		}
		uint32_t hdr[3] = { 0x4F554456u /* VDUO */, (uint32_t) n, (uint32_t) m };
		FILE* f = fopen(argv[2], "wb");
		int ok = f && fwrite(hdr, 1, 12, f) == 12 && fwrite(st, 1, n, f) == n && (!m || fwrite(ds, 1, m, f) == m);
		if (f && fclose(f)) {
			ok = 0;
		}
		free(st);
		free(ds);
		reply(ok ? "ok" : "err can't write %s", argv[2]);
	} else if (!strcmp(c, "regs") && argc == 2) {         /* the CPU's registers (a debugging aid) */
		struct Player* p = named(argv[1]);
		if (!p) { reply("err no such player"); return; }
		struct ARMCore* cpu = ((struct GBA*) p->core->board)->cpu;
		reply("ok r0=%08x r1=%08x r2=%08x r3=%08x r4=%08x r5=%08x r6=%08x r7=%08x sp=%08x lr=%08x pc=%08x cpsr=%08x",
		      cpu->gprs[0], cpu->gprs[1], cpu->gprs[2], cpu->gprs[3], cpu->gprs[4], cpu->gprs[5], cpu->gprs[6],
		      cpu->gprs[7], cpu->gprs[13], cpu->gprs[14], cpu->gprs[15], cpu->cpsr.packed);
	} else if (!strcmp(c, "state_load") && argc == 3) {
		size_t len;
		uint8_t* buf = slurp(argv[2], &len);
		uint32_t hdr[3];
		memcpy(hdr, buf, 12);
		if (len < 12 || hdr[0] != 0x4F554456u || 12 + hdr[1] + hdr[2] != len || hdr[1] != p->core->stateSize(p->core) ||
		    (p == duoPlayer) != (hdr[2] != 0)) {
			reply("err not a state for this player");
		} else if (!p->core->loadState(p->core, buf + 12)) {
			reply("err mGBA refused the state");
		} else {
			resync(p);
			if (p == duoPlayer) {
				if (duo_state_load(duo.core, buf + 12 + hdr[1], hdr[2]) != DUO_OK) {
					reply("err the DUO's part of the state doesn't fit this DUO");
					free(buf);
					return;
				}
				duoAfterReset();
			}
			reply("ok");
		}
		free(buf);
	} else if (!strcmp(c, "audio") && argc == 3) {
		struct Player* p = named(argv[1]);
		if (!p) {
			reply("err no player %s", argv[1]);
			return;
		}
		if (p->audio) {
			fclose(p->audio);
			p->audio = NULL;
		}
		if (strcmp(argv[2], "-")) {
			p->audio = fopen(argv[2], "ab");
			for (int ch = 0; ch < 2; ++ch) {
				blip_t* b = p->core->getAudioChannel(p->core, ch);
				blip_set_rates(b, p->core->frequency(p->core), AUDIO_RATE);
				blip_clear(b);
			}
		}
		reply(p->audio || !strcmp(argv[2], "-") ? "ok" : "err can't write %s", argv[2]);
	} else if (!strcmp(c, "audio_pos") && argc == 2) {
		struct Player* p = named(argv[1]);
		if (!p || !p->audio) {
			reply("err no sound being kept for %s", argv[1]);
			return;
		}
		drainAudio(p);
		reply("ok %ld", ftell(p->audio) / 4);
	} else if (!strcmp(c, "screenshot") && argc == 3) {
		unsigned w, h;
		p->core->desiredVideoDimensions(p->core, &w, &h);
		struct VFile* vf = VFileOpen(argv[2], O_CREAT | O_TRUNC | O_WRONLY);
		png_structp png = vf ? PNGWriteOpen(vf) : NULL;
		png_infop info = png ? PNGWriteHeader(png, w, h) : NULL;
		int ok = info && PNGWritePixels(png, w, h, w, p->video);
		if (png) {
			PNGWriteClose(png, info);
		}
		if (vf) {
			vf->close(vf);
		}
		reply(ok ? "ok" : "err can't write %s", argv[2]);
	} else if (!strcmp(c, "save_sav") && argc == 3) {
		if (p == duoPlayer) {                     /* the game in the DUO's slot: the core's save chip */
			size_t n = duo_save_size(duo.core);
			uint8_t* s = malloc(n ? n : 1);
			duo_save_copy(duo.core, s);
			int ok = writeFile(argv[2], s, n, NULL, 0);
			free(s);
			reply(ok ? "ok %zu" : "err can't write %s", ok ? n : 0, argv[2]);
		} else {
			struct GBA* gba = p->core->board;
			size_t n = GBASavedataSize(&gba->memory.savedata);
			int ok = writeFile(argv[2], gba->memory.savedata.data, n, NULL, 0);
			reply(ok ? "ok %zu" : "err can't write %s", ok ? n : 0, argv[2]);
		}
	} else if (!strcmp(c, "save_flash") && argc == 3 && p == duoPlayer) {
		/* the DUO's own flash as it stands (Datel's program and its codes database): the DUO's
		 * flash keeps its contents across switch-ons, so pass this file as --duo-fw next time */
		uint8_t* f = malloc(0x80000);
		duo_flash_copy(duo.core, f);
		int ok = writeFile(argv[2], f, 0x80000, NULL, 0);
		free(f);
		reply(ok ? "ok" : "err can't write %s", argv[2]);
	} else if (!strcmp(c, "reset")) {
		p->core->reset(p->core);
		resync(p);
		if (p == duoPlayer) {
			duoAfterReset();
		}
		reply("ok");
	} else {
		reply("err bad command: %s", c);
	}
}

static char cmdBuf[4096];
static size_t cmdLen;

static void stdinService(void) {
	for (;;) {
		ssize_t n = read(0, cmdBuf + cmdLen, sizeof(cmdBuf) - 1 - cmdLen);
		if (n == 0) {
			quitting = 1;
			return;
		}
		if (n < 0) {
			return;
		}
		cmdLen += n;
		char* nl;
		while (!waitPlayer && (nl = memchr(cmdBuf, '\n', cmdLen))) {
			*nl = 0;
			char line[4096];
			memcpy(line, cmdBuf, nl - cmdBuf + 1);
			cmdLen -= nl - cmdBuf + 1;
			memmove(cmdBuf, nl + 1, cmdLen);
			command(line);
		}
		if (waitPlayer || cmdLen == sizeof(cmdBuf) - 1) {
			return;
		}
	}
}

/* ------------------------------------------------------------------ main */

static void usage(void) {
	fprintf(stderr, "usage: vduo --duo-fw FW.bin [--slot GAME.gba --slot-save GAME.sav --slot-type T] "
	                "[--partner GAME.gba --partner-save GAME.sav] [--duo-player 0|1] [--usb-port N] "
	                "[--wait-for-hello] [--log-ctrl FILE]\n");
	exit(2);
}

int main(int argc, char** argv) {
	const char *fw = NULL, *slot = NULL, *slotSave = NULL, *slotType = "none", *partner = NULL, *partnerSave = NULL, *ctrlLog = NULL;
	int duoId = 0, usbPort = 7714, waitHello = 0;
	for (int i = 1; i < argc; ++i) {
		const char* a = argv[i];
		const char* v = i + 1 < argc ? argv[i + 1] : NULL;
		if (!strcmp(a, "--duo-fw") && v) { fw = v; ++i; }
		else if (!strcmp(a, "--slot") && v) { slot = v; ++i; }
		else if (!strcmp(a, "--slot-save") && v) { slotSave = v; ++i; }
		else if (!strcmp(a, "--slot-type") && v) { slotType = v; ++i; }
		else if (!strcmp(a, "--partner") && v) { partner = v; ++i; }
		else if (!strcmp(a, "--partner-save") && v) { partnerSave = v; ++i; }
		else if (!strcmp(a, "--duo-player") && v) { duoId = atoi(v); ++i; }
		else if (!strcmp(a, "--usb-port") && v) { usbPort = atoi(v); ++i; }
		else if (!strcmp(a, "--log-ctrl") && v) { ctrlLog = v; ++i; }
		else if (!strcmp(a, "--log-link") && v) { linkLog = fopen(v, "w"); setvbuf(linkLog, NULL, _IOLBF, 0); ++i; }
		else if (!strcmp(a, "--wait-for-hello")) { waitHello = 1; }
		else usage();
	}
	if (!fw) {
		usage();
	}
	static const char* types[] = { "sanyo", "macronix", "flash512", "sram", "eeprom", "none" };
	int type = -1;
	for (int i = 0; i < 6; ++i) {
		if (!strcmp(slotType, types[i])) {
			type = i;
		}
	}
	if (type < 0) {
		usage();
	}
	signal(SIGPIPE, SIG_IGN);
	mLogSetDefaultLogger(&quietLogger);

	/* the DUO: its flash, the game in its slot and that game's save */
	size_t fwLen, gameLen = 0, saveLen = 0;
	uint8_t* fwData = slurp(fw, &fwLen);
	uint8_t* game = slot ? slurp(slot, &gameLen) : NULL;
	duo.rtc = game && gameLen > 0xB0 && (!memcmp(game + 0xAC, "AXV", 3) || !memcmp(game + 0xAC, "AXP", 3) || !memcmp(game + 0xAC, "BPE", 3));
	uint8_t* save = slotSave ? slurp(slotSave, &saveLen) : NULL;
	duo.core = duo_new(fwData, fwLen, game ? game : (const uint8_t*) "", gameLen, type, save ? save : (const uint8_t*) "", saveLen);
	duo.bus = (struct GBACartBus) { .context = &duo, .load = _duoLoad, .store = _duoStore, .fetch = _duoFetch, .waitcnt = _duoWaitcnt };
	if (ctrlLog) {
		duo.ctrlLog = fopen(ctrlLog, "w");
	}

	/* the link: players in cable order (player 0 is the master's end) */
	GBASIOLockstepInit(&lockstep);
	mLockstepInit(&lockstep.d);
	lockstep.d.signal = _signal;
	lockstep.d.wait = _wait;
	lockstep.d.addCycles = _addCycles;
	lockstep.d.useCycles = _useCycles;
	lockstep.d.unusedCycles = _unusedCycles;
	lockstep.d.unload = _unload;

	nPlayers = partner ? 2 : 1;
	duoPlayer = &players[partner ? duoId : 0];
	partnerPlayer = partner ? &players[1 - duoId] : NULL;
	duoPlayer->name = "duo";

	/* the DUO's GBA: a ROM space the core renders, 32 MB so that nothing is mirrored */
	newCore(duoPlayer);
	uint8_t* image = malloc(ROM_SPACE);
	duo_render(duo.core, DUO_ROM_BASE, image, ROM_SPACE);
	duoPlayer->core->loadROM(duoPlayer->core, memCopy(image, ROM_SPACE));
	free(image);
	if (partner) {
		partnerPlayer->name = "partner";
		newCore(partnerPlayer);
		size_t n;
		int empty = !strcmp(partner, "none");     /* no cartridge: the BIOS waits for a multiboot program
		                                           * (virtual/mgba/multiboot_bios.c, in mGBA's own BIOS) */
		uint8_t* rom = empty ? NULL : slurp(partner, &n);
		if (rom) {
			partnerPlayer->core->loadROM(partnerPlayer->core, memCopy(rom, n));
		}
		if (getenv("VDUO_FAKE_EPOCH")) {         /* a clock that runs with the emulation: the same run every time */
			partnerPlayer->core->rtc.override = RTC_FAKE_EPOCH;
			partnerPlayer->core->rtc.value = (int64_t) atoll(getenv("VDUO_FAKE_EPOCH")) * 1000;
		}
		free(rom);
		if (partnerSave) {
			uint8_t* s = slurp(partnerSave, &n);
			partnerPlayer->save = memCopy(s, n);
			free(s);
		} else {
			partnerPlayer->save = VFileMemChunk(NULL, 0);
		}
		if (!empty) {
			partnerPlayer->core->loadSave(partnerPlayer->core, partnerPlayer->save);
		}
		partnerPlayer->powered = 1;
	}
	for (int i = 0; i < nPlayers; ++i) {
		players[i].core->reset(players[i].core);
		resync(&players[i]);
		attachLink(&players[i]);
	}
	duoAfterReset();
	duoPlayer->powered = !waitHello;

	usbOpen(usbPort);
	fcntl(0, F_SETFL, O_NONBLOCK);
	reply("ready usb=127.0.0.1:%d duo_player=%d partner=%s core=\"%s\"", usbPort, duoPlayer->node.id,
	      partner ? "yes" : "no", duo_version());

	unsigned spins = 0;
	while (!quitting) {
		if ((++spins & 63) == 0 || !(duoPlayer->powered || partnerPlayer)) {
			usbService();
			stdinService();
			if (waitHello && !duoPlayer->powered && duo_usb_pending(duo.core)) {
				switchOn(duoPlayer);                 /* the hello is waiting: switch the GBA on */
			}
		}
		/* run whichever GBA is behind in emulated time (real GBAs share one clock rate) */
		struct Player* next = NULL;
		for (int i = 0; i < nPlayers; ++i) {
			struct Player* p = &players[i];
			if (p->awake > 0 && p->powered && (!next || timeOf(p) < timeOf(next))) {
				next = p;
			}
		}
		int ran = 0;
		static int pausedMode = -1;
		if (pausedMode < 0) {
			pausedMode = getenv("VDUO_PAUSED") != NULL;    /* only ever run inside a run_frames: exact, repeatable */
		}
		if (pausedMode && !waitPlayer) {
			next = NULL;
		}
		if (next) {
			/* in normal mode (the Wireless Adapter's conversation) the two GBAs answer each other
			 * within microseconds on the SO/SI lines: run a few instructions at a time, not a slice */
			int fine = 0;
			for (int i = 0; i < nPlayers; ++i) {
				int m = players[i].core ? ((struct GBA*) players[i].core->board)->sio.mode : 0;
				if (m == SIO_NORMAL_32 || m == SIO_NORMAL_8) {
					fine++;
				}
			}
			if (fine == nPlayers && nPlayers == 2) {
				players[0].awake = players[1].awake = 1;    /* (the lockstep doesn't hold normal mode) */
				next->core->step(next->core);           /* one instruction at a time */
			} else {
				next->core->runLoop(next->core);
			}
			if (next->audio) {
				drainAudio(next);
			}
			tick(next);
			logLink(next);
			ran = 1;
		}
		if (waitPlayer && waitPlayer->core->frameCounter(waitPlayer->core) >= waitUntil) {
			waitPlayer = NULL;
			reply("ok");
			stdinService();                          /* commands queued behind it */
		}
		if (!ran) {
			/* nothing can run: the DUO's GBA is off (or the link is waiting on it) */
			struct pollfd fds[2] = { { .fd = 0, .events = POLLIN }, { .fd = usbClient >= 0 ? usbClient : usbListen, .events = POLLIN } };
			poll(fds, 2, 5);
			usbService();
			stdinService();
			if (waitHello && !duoPlayer->powered && duo_usb_pending(duo.core)) {
				switchOn(duoPlayer);
			}
		}
	}
	usbClose();
	return 0;
}
