#!/usr/bin/env python3
"""proof.py - prove each code on the Virtual DUO and keep one screenshot of it working.

    VDUO=path/to/vduo python3 tools/codes/proof.py ruby|emerald CODE_ID [CODE_ID ...]

For each code: boot the game in the DUO's slot with the code (encrypted, with the master code) through
Datel's real start-with-codes routine and engine, continue the test save at the place the code matters
(the game's own continue-warp, set on the title menu), do what a player would (walk, talk, choose),
check the game's memory, and keep the screenshot as site/media/codes/<game>/<code>.png. Results go to
tools/codes/proofs_<game>.json. The ROMs and saves are your own and stay local; the test saves are
savegen's (virtual/savegen: trainer TESTER).
"""
import glob, json, os, re, struct, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, "tools", "probes"), os.path.join(ROOT, "virtual", "runner"),
                os.path.join(ROOT, "virtual", "savegen")]
os.environ.setdefault("VDUO", os.path.expanduser("~/vbuild/vduo"))
os.environ["ACTIONREPLAY_NO_LOG"] = "1"
import maxduo_saves as M, duo_codes as C, duo_events as W
import savegen, profiles
from vduo import Runner

GAMES = {
    "ruby": dict(rom=lambda: glob.glob(ROOT + "/*Ruby*V1.1*.gba")[0], sav=ROOT + "/virtual/runs/savegen/made/ruby.sav",
                 hook=0x08000430),
    "emerald": dict(rom=lambda: glob.glob(ROOT + "/roms/Emerald/*Emerald Version (USA*.gba")[0],
                    sav=ROOT + "/virtual/runs/savegen/made_emerald/emerald.sav", hook=0x080005EC),
}
FACTS = {   # pret's symbol maps and headers
    "ruby": dict(local_time=0x03004038, avatar=0x0202E858, enemy=0x030045C0, text=0x020234CC, battle_text=0x020238CC, sb1_daycare=0x2F9C, mon_stride=0x50, roamer=0x3144,
                 flags=0x1220, vars=0x1340, route101_hide=(0x2EE, 0x381), clock_flag=0x835, lotto_flag=0x8CA, lilycove_1f=(13, 17),
                 weather=0x0202F7E8),
    "emerald": dict(local_time=0x03005CF8, avatar=0x02037590, enemy=0x02024744, text=0x02021FC4, battle_text=0x02022E2C, sb1_daycare=0x3030, mon_stride=0x8C, roamer=0x31DC,
                    flags=0x1270, vars=0x139C, route101_hide=(0x2EE, 0x381), clock_flag=0x895, lotto_flag=0x92A, lilycove_1f=(13, 16),
                    weather=0x02038454),
}
FLASH = ROOT + "/firmware/build/duo_flash.bin"
MEDIA = ROOT + "/site/media/codes"


class Lab(savegen.Game):
    """The game in the DUO's slot, started with codes through Datel's routine; savegen.Game's helpers."""

    def __init__(self, game, raw, log=print):
        g = GAMES[game]
        self.game, self.log, self.frames = game, log, 0
        rom = g["rom"]()
        self.p = profiles.for_rom(rom)
        self.v = Runner(duo_fw=FLASH, slot=rom, slot_save=g["sav"], slot_type="sanyo", wait_for_hello=True)
        threading.Thread(target=lambda: [None for _ in self.v.p.stderr], daemon=True).start()
        lines = [C.encrypt_pair(0xC4000000 | (g["hook"] & 0x1FFFFFF), C.MASTER_VALUE)] + [C.encrypt_pair(a, v) for a, v in raw]
        path = f"/tmp/proof_{game}_{os.getpid()}.txt"
        open(path, "w").write("".join("%08X %08X\n" % l for l in lines))
        t = M.VirtualTransport(f"127.0.0.1:{self.v.usb_port}")
        res = {}
        def go():
            try:
                with open(os.devnull, "w") as quiet:
                    old, sys.stdout = sys.stdout, quiet
                    try:
                        res["ok"] = C.main(["launch", path, "--write-block", "--yes"], t)
                    finally:
                        sys.stdout = old
            except BaseException as e:
                res["err"] = repr(e)
        th = threading.Thread(target=go, daemon=True); th.start()
        time.sleep(1.0); self.v.power_on()
        n = 0
        while th.is_alive() and n < 6000:
            self.v.run_frames("duo", 20); n += 20
        if "err" in res or th.is_alive():
            raise RuntimeError(f"the launch failed: {res.get('err', 'timeout')}")
        self.log(f"  {game}: launched with {len(raw)} code lines")

    # savegen.Game drives the partner GBA; here the game is in the DUO's slot
    def run(self, n):
        self.v.run_frames("duo", n); self.frames += n

    def read(self, addr, n):
        return self.v.read("duo", addr, n)

    def write(self, addr, data):
        self.v.write("duo", addr, data)

    def tap(self, *keys, hold=3, gap=8):
        self.v.keys("duo", *keys); self.run(hold); self.v.keys("duo"); self.run(gap)

    def screenshot(self, path):
        self.run(1); self.v.screenshot("duo", path)

    def close(self):
        self.v.close()

    # ---- moving about
    def go_to(self, group, num, x, y, before=None):
        """The game's own continue-warp, set on the title menu; before(self) runs there too (the save is
        loaded by then, so RAM changes to saved data carry into the game)."""
        p = self.p
        for _ in range(3000):
            if self.callback2() == p.sym["CB2_MainMenu"] & ~1:
                break
            self.tap("A", gap=10)
        self.run(60)
        savegen.point_continue(self, (group, num, x, y))
        if before:
            before(self)
        self.tap("A", gap=10)
        for _ in range(240):
            if self.in_overworld() and self.player_xy() == (x, y):
                break
            self.run(10)
        else:
            raise RuntimeError("didn't arrive")
        self.run(60)

    @property
    def f(self):
        return FACTS[self.game]

    def flag(self, n, on=True):
        savegen.Game.flag(self, n, on)

    def flag_get(self, n):
        return self.read(self.sb1() + self.f["flags"] + n // 8, 1)[0] >> (n % 8) & 1

    def var(self, n):
        return struct.unpack("<H", self.read(self.sb1() + self.f["vars"] + 2 * (n - 0x4000), 2))[0]

    def text(self, addr=None):
        import iv_npc
        rev = {b: c for c, b in iv_npc.CHARS.items()}
        raw = self.read(addr or self.f["text"], 0x100)
        out = []
        for b in raw:
            if b == 0xFF: break
            out.append(rev.get(b, " " if b in (0xFE, 0xFA, 0xFB) else "~"))
        return "".join(out)

    def talk_until(self, want, presses=40, gap=40):
        """Press A (YES to questions, the first choice in lists) until the message holds `want`."""
        for _ in range(presses):
            if want.lower() in self.text().lower():
                self.run(90)
                return self.text()
            self.tap("A", hold=3, gap=gap)
        raise RuntimeError(f"no message with {want!r} (last: {self.text()[:60]!r})")

    def shoot_word(self, want, out, gap=70):
        """The message being printed holds `want`: press A through the pages before it (each scroll 0xFA or
        new page 0xFB), let it print, and keep the screenshot with `want` in the window."""
        import iv_npc
        rev = {b: c for c, b in iv_npc.CHARS.items()}
        raw = self.read(self.f["text"], 0x100)
        text, breaks = "", []
        for b in raw:
            if b == 0xFF: break
            if b in (0xFA, 0xFB): breaks.append(len(text))
            text += rev.get(b, " " if b in (0xFE, 0xFA, 0xFB) else "~")
        at = text.lower().find(want.lower())
        self.run(120)
        for _ in range(sum(1 for k in breaks if k < at) if at >= 0 else 0):
            self.tap("A", hold=3, gap=gap)
        self.run(110)
        self.screenshot(out)

    def obj(self, local_id):
        for i, lid, (x, y) in self.objects():
            if lid == local_id:
                return x - 7, y - 7

    def step(self, d, n=1):
        for _ in range(n):
            self.tap(d, hold=16, gap=2)
        self.run(12)

    def walk_to(self, x, y):
        px, py = self.player_xy()
        if px != x: self.step("RIGHT" if x > px else "LEFT", abs(x - px))
        px, py = self.player_xy()
        if py != y: self.step("DOWN" if y > py else "UP", abs(y - py))

    def face_and_talk(self, local_id, tries=12, dist=1):
        """Walk next to the character (they may wander; dist 2 talks across a counter), trying below, above,
        left and right in turn; face them and press A."""
        sides = [((0, dist), "UP"), ((0, -dist), "DOWN"), ((-dist, 0), "RIGHT"), ((dist, 0), "LEFT")]
        for t in range(tries):
            ox, oy = self.obj(local_id)
            (dx, dy), face = sides[(t // 3) % 4]
            if self.player_xy() == (ox + dx, oy + dy):
                self.tap(face, hold=2, gap=8)
                self.tap("A", hold=3, gap=4)
                return True
            self.walk_to(ox + dx, oy + dy)
            if self.player_xy() == (ox + dx, oy + dy) and self.obj(local_id) == (ox, oy):
                self.tap(face, hold=2, gap=8)
                self.tap("A", hold=3, gap=4)
                return True
        raise RuntimeError("couldn't reach the character")

    def shoot_battle_intro(self, out):
        """Wait for "Wild ... appeared!" in the battle's message buffer, then keep the screenshot."""
        for _ in range(80):
            if "appeared" in self.text(self.f["battle_text"]).lower():
                self.run(45)
                break
            self.run(10)
        self.screenshot(out)

    def in_battle(self):
        return self.callback2() == self.p.sym.get("BattleMainCB2", 0) & ~1 or (
            not self.in_overworld() and self.u32(self.f["battle_text"]) != 0)

    def daycare_parents(self):
        """Two Lv 5 Zigzagoon in the Day-Care, male and female (the toolkit's .pk3 code; RAM only)."""
        import ar_engine_sim as A
        base = self.sb1() + self.f["sb1_daycare"]
        otid = struct.unpack("<I", self.read(self.p.gPlayerParty + 4, 4))[0]
        self.write(base, A.make_pk3(288, [10] * 6, exp=135, pid=0x000000F0, otid=otid, nickname="ZIGZAGOON")[:80])
        self.write(base + self.f["mon_stride"], A.make_pk3(288, [10] * 6, exp=135, pid=0x00000010, otid=otid, nickname="ZIGZAGOON")[:80])

    def lead(self):
        return W.parse_pk3(self.read(self.p.gPlayerParty, 100))[0]


# ------------------------------------------------------------------ the scenarios: code id -> proof
def set_lead(lab, species, ivs, pid, nickname=None):
    """Put a test Pokemon at the front of the party (the toolkit's own .pk3 code; RAM only)."""
    import ar_engine_sim as A
    otid = struct.unpack("<I", lab.read(lab.p.gPlayerParty + 4, 4))[0]
    lab.write(lab.p.gPlayerParty, A.make_pk3(species, ivs, exp=2000, pid=pid, otid=otid, nickname=nickname))


def proof_iv_checker(lab, out):
    lab.go_to(1, 4, 9, 10)
    set_lead(lab, 283, [31, 4, 19, 27, 8, 13], 0x2A6B19C4, "MUDKIP")  # a Mudkip with mixed IVs
    f = lab.lead()
    lab.face_and_talk(1)
    lab.run(150); lab.tap("A"); lab.run(110)
    lab.screenshot(out)
    import iv_npc
    o = lab.read(iv_npc.OUT_AT, 0xB0)
    rev = {b: c for c, b in iv_npc.CHARS.items()}
    text = "".join(rev.get(b, "|") for b in o).replace("\n", " / ")
    ivs = f["ivs"]
    want = f"HP {ivs[0]:>2}  ATTACK {ivs[1]:>2}  DEFENSE {ivs[2]:>2} / SP.ATK {ivs[4]:>2}  SP.DEF {ivs[5]:>2}  SPEED {ivs[3]:>2}"
    ok = want in text
    return ok, f"lead {f['name']} IVs {ivs}; the aide's message: {text.split('|')[1] if '|' in text else text}"


def proof_weather(value):
    def run(lab, out):
        lab.go_to(0, 9, 10, 12)                                    # Littleroot Town, outdoors
        lab.run(420)
        lab.screenshot(out)
        cur = lab.read(lab.f["weather"] + 0x6D0, 1)[0]
        return cur == value, f"the game's current weather is {cur} (the code asks for {value})"
    return run


def proof_new_day(lab, out):
    f = lab.f
    def before(lab):                    # the clock is set; today's ticket is drawn; today is already counted
        lab.flag(f["clock_flag"]); lab.flag(f["lotto_flag"])
        a = lab.sb1() + f["vars"] + 2 * 0x40
        lab.write(a, struct.pack("<H", 0x7FFF))                    # (VAR_DAYS ahead of the clock: no new day)
    lab.go_to(*f["lilycove_1f"], 10, 4, before=before)             # Lilycove Department Store, at the lottery
    lot = (lab.var(0x404B), lab.var(0x404C))
    cleared = not lab.flag_get(f["lotto_flag"])
    lab.face_and_talk(2, dist=2)
    msg = lab.talk_until("lottery" if cleared else "tomorrow")
    lab.screenshot(out)
    days = lab.var(0x4040)
    return cleared and "tomorrow" not in msg.lower(), (f"today's-ticket flag {'cleared by the new day' if cleared else 'still set'}; "
                                                      f"lottery number now {lot}; the clerk: {msg[:70]!r}")


def proof_instant_egg(lab, out, variant=0):
    lab.go_to(0, 32, 47, 5)                                        # Route 117, below the Day-Care Man
    lab.daycare_parents()
    lab.write(lab.p.gPlayerPartyCount, b"\5")                       # room for the egg (the test party has six)
    lab.write(lab.p.gPlayerParty + 500, bytes(100))
    n0 = lab.read(lab.p.gPlayerPartyCount, 1)[0]
    lab.face_and_talk(3)
    lab.talk_until("received")
    lab.screenshot(out)
    for _ in range(6):                                             # finish the conversation
        lab.tap("A", gap=40)
    n = lab.read(lab.p.gPlayerPartyCount, 1)[0]
    mons = [W.parse_pk3(lab.read(lab.p.gPlayerParty + 100 * i, 100))[0] for i in range(6)]
    eggs = [m for m in mons if m.get("egg")]
    egg = eggs[0] if eggs else mons[n - 1]
    import codebook as B
    label, raw = B.CODES_BY_ID["instant_egg"]["games"][lab.game][variant]
    pid = egg["pid"]
    if lab.game == "ruby":
        want = raw[0][1] & 0xFFFF; got = pid & 0xFFFF
    else:
        want = (raw[0][1] & 0xFFFF) | (raw[1][1] & 0xFFFF) << 16; got = pid
    nature = B.NATURES[pid % 25]
    return n == n0 + 1 and egg["egg"] and got == want, (f"party {n0}->{n}, an egg ({egg['name']}), personality {pid:08X}: "
        f"{'male' if (pid & 0xFF) >= 0xFE else 'female' if (pid & 0xFF) < 0x10 else '?'}, ability {(pid & 1) + 1}"
        + (f", {nature}" if lab.game == "emerald" else "") + f" ({label})")


def proof_daycare_lv100(lab, out):
    lab.go_to(22, 0, 2, 4)                                         # inside the Day-Care
    lab.daycare_parents()
    lab.face_and_talk(1, dist=2)
    msg = lab.talk_until("grown")
    lab.screenshot(out)
    import re
    m = re.search(r"by (?:about )?(\d+)", msg.replace("\n", " "))
    return bool(m) and int(m.group(1)) >= 90, f"the Day-Care lady: {msg[:90]!r}"


def proof_roamer(lab, out):
    import ar_engine_sim as A
    species = 408 if lab.game == "ruby" else 407                    # Latios in Ruby; Latias in Emerald's default
    lab.go_to(0, 16, 5, 15, before=route101_ready)                 # Route 101, in the grass
    r = lab.sb1() + lab.f["roamer"]
    lab.write(r, struct.pack("<IIHHBB", 0x3FFFFFFF & 0x1F7BDEF7, 0x10D7E5A3, species, 120, 40, 0) + bytes(5) + b"\1")
    for step in range(400):
        lab.step("UP" if step % 2 else "DOWN")
        if not lab.in_overworld():
            lab.run(200)
            foe = W.parse_pk3(lab.read(lab.f["enemy"], 100))[0]
            if foe.get("dex") in (380, 381):
                lab.shoot_battle_intro(out)
                return True, f"a wild {foe['name']} on Route 101 after {step + 1} steps"
            for k in ("RIGHT", "DOWN", "A"):                        # RUN
                lab.tap(k, gap=20)
            for _ in range(60):
                if lab.in_overworld(): break
                lab.tap("A", gap=30)
            lab.run(60)
    return False, "no roamer in 400 steps"


def route101_ready(lab):
    """Birch's rescue is over (the test save is from the very start)."""
    a = lab.sb1() + lab.f["vars"] + 2 * 0x60
    lab.write(a, struct.pack("<H", 3))                             # VAR_ROUTE101_STATE
    for fl in (0x52, 0x2BC, 0x2D0) + lab.f["route101_hide"]:
        lab.flag(fl)


def proof_mass_outbreak(lab, out, variant=0):
    import codebook as B
    name, species, moves = B.OUTBREAKS[variant]
    lab.go_to(0, 16, 5, 15, before=route101_ready)
    for step in range(200):
        lab.step("UP" if step % 2 else "DOWN")
        if not lab.in_overworld():
            lab.shoot_battle_intro(out)
            raw = lab.read(lab.f["enemy"], 100)
            foe = W.parse_pk3(raw)[0]
            got = list(foe.get("moves", []))
            ok = foe["species"] == species and got[:4] == moves
            return ok, f"the first wild Pokémon on Route 101: {foe.get('name')} Lv {raw[0x54]}, moves {got} (step {step + 1})"
    return False, "no wild battle in 200 steps"


def proof_caves_lit(lab, out):
    lab.go_to(24, 8, 25, 13)                                       # Granite Cave B1F, by the ladder
    lab.run(120)
    lab.screenshot(out)
    from PIL import Image
    im = Image.open(out).convert("L")
    dark = sum(1 for v in im.getdata() if v < 16) / (im.width * im.height)
    return dark < 0.2, f"Granite Cave B1F: {dark:.0%} of the screen is black (without the code: 95%)"


def proof_bike_indoors(lab, out):
    p = lab.p
    def before(lab):                                               # a Mach Bike, registered to SELECT
        key = lab.qty_key()
        lab.write(lab.sb1() + p.SB1_KEYITEMS, struct.pack("<HH", 259, 1 ^ key))
        lab.write(lab.sb1() + 0x496, struct.pack("<H", 259))
    lab.go_to(1, 4, 9, 11, before=before)                          # Professor Birch's lab
    lab.tap("SELECT", hold=4, gap=60)
    lab.run(60)
    lab.step("LEFT", 2); lab.run(30)
    lab.screenshot(out)
    flags = lab.read(lab.f["avatar"], 1)[0]
    return bool(flags & 2), f"in Birch's lab, SELECT (the registered Mach Bike): avatar flags {flags:#04x} ({'on the Mach Bike' if flags & 2 else 'not on the bike'})"


def proof_day_and_night(lab, out):
    import time as _t
    def before(lab):                    # the save's clock offset so the game's local time is 22:xx (local = RTC - offset)
        rtc_hour = _t.localtime().tm_hour
        a = lab.sb2() + 0x98
        lab.write(a + 2, struct.pack("<b", rtc_hour - 22))
        lab.flag(lab.f["clock_flag"])
    lab.go_to(0, 9, 10, 12, before=before)                        # Littleroot Town
    lab.run(120)
    lab.screenshot(out)
    hour = lab.read(lab.f["local_time"] + 2, 1)[0]
    from PIL import Image, ImageStat
    bright = ImageStat.Stat(Image.open(out).convert("L")).mean[0]
    return hour == 22 and bright < 95, f"the game's clock says {hour}:00; the screen's mean brightness is {bright:.0f} (about 150 by day)"


def proof_healer(lab, out):
    lab.go_to(0, 9, 14, 15)                                        # Littleroot Town, near the boy by the lab
    hp_at = lab.p.gPlayerParty + 0x56
    cur, mx = struct.unpack("<HH", lab.read(hp_at, 4))
    lab.write(hp_at, struct.pack("<H", 1))                         # the lead down to 1 HP
    lab.face_and_talk(3)
    lab.talk_until("fit again")
    lab.screenshot(out)
    after = struct.unpack("<H", lab.read(hp_at, 2))[0]
    return after == mx and mx > 1, f"the lead had 1/{mx} HP; after talking to the boy: {after}/{mx}"


def proof_ev_checker(lab, out):
    import ev_npc
    ivs, evs = [31, 30, 31, 31, 30, 31], [252, 0, 4, 252, 0, 0]           # a Ralts, trained in HP and Speed
    lab.go_to(0, 16, 15, 10, before=route101_ready)
    import ar_engine_sim as A
    otid = struct.unpack("<I", lab.read(lab.p.gPlayerParty + 4, 4))[0]
    lab.write(lab.p.gPlayerParty, A.make_pk3(392, ivs, exp=2000, pid=0x5C3A91E2, otid=otid, nickname="RALTS", evs=evs))
    lab.face_and_talk(1)
    lab.talk_until("power")
    text = lab.text()
    lab.run(60); lab.tap("A"); lab.run(150)                       # the second box: the EVs
    lab.screenshot(out)
    o = lab.read(ev_npc.OUT_AT, 0xA0)
    import iv_npc
    rev = {b: c for c, b in iv_npc.CHARS.items()}
    full = "".join(rev.get(b, " ") for b in o if b != 0xFF)
    t, p = ev_npc.hidden_power(ivs)
    got = dict(re.findall(r"(HP|ATK|DEF|SPA|SPD|SPE) +(\d+)", full))
    ok = got == dict(zip(ev_npc.EV_LABELS, map(str, evs))) and t in text and f"Power {p}" in text
    return ok, f"a Ralts with EVs {evs}, IVs {ivs}: the youngster says EVs {got}; {text.strip()[:60]!r} (Hidden Power {t} {p})"


def proof_roaming_legendary(lab, out, variant=0):
    import codebook as B
    name, species, _hp = B.ROAMERS[variant]
    lab.go_to(0, 16, 5, 15, before=route101_ready)
    for step in range(400):
        lab.step("UP" if step % 2 else "DOWN")
        if not lab.in_overworld():
            lab.run(200)
            foe = W.parse_pk3(lab.read(lab.f["enemy"], 100))[0]
            raw = lab.read(lab.f["enemy"], 100)
            if foe["species"] == species:
                lab.shoot_battle_intro(out)
                return True, f"a wild {foe['name']} Lv {raw[0x54]}, HP {struct.unpack_from('<HH', raw, 0x56)}, on Route 101 after {step + 1} steps"
            for k in ("RIGHT", "DOWN", "A"):
                lab.tap(k, gap=20)
            for _ in range(60):
                if lab.in_overworld(): break
                lab.tap("A", gap=30)
            lab.run(60)
    return False, f"no {name} in 400 steps"


import codebook as _B
_B.CODES_BY_ID = {c["id"]: c for c in _B.CODES}


def save_tid(game):
    """The test save's Trainer ID (SaveBlock2 +0x0A, in the newest slot's sector 0)."""
    d = open(GAMES[game]["sav"], "rb").read()
    best = None
    for slot in (0, 1):
        for s_ in range(14):
            off = (slot * 14 + s_) * 0x1000
            sid, ck, sig, cnt = struct.unpack_from("<HHII", d, off + 0xFF4)
            if sig == 0x08012025 and sid == 0 and (best is None or cnt > best[0]):
                best = (cnt, off)
    return struct.unpack_from("<H", d, best[1] + 0x0A)[0]


def raw_for(game, code_id, variant=0):
    if code_id.startswith("part_"):
        import record_codes as RC
        return RC.raw(code_id[5:], part_file(code_id[5:]), {"ruby": "Ruby", "emerald": "Emerald"}[game])
    if code_id == "secret_base_code":
        import secret_bases as S
        return S.ar_raw(test_base(), {"ruby": "Ruby", "emerald": "Emerald"}[game])
    c = _B.CODES_BY_ID[code_id]
    if c.get("generator"):
        return _B.lottery_code(game, save_tid(game))
    label, raw = c["games"][game][variant]
    return raw


def proof_lottery(lab, out):
    f = lab.f
    def before(lab):
        lab.flag(f["clock_flag"]); lab.flag(f["lotto_flag"], on=False)       # today's ticket not drawn yet
    lab.go_to(*f["lilycove_1f"], 10, 4, before=before)
    lab.face_and_talk(2, dist=2)
    msg = lab.talk_until("master ball", presses=60)
    lab.screenshot(out)
    tid = save_tid(lab.game)
    return "master ball" in msg.lower(), f"TESTER's ID is {tid:05d}; the clerk: {msg.strip()[:90]!r}"


def proof_rematch(lab, out):
    """Calvin on Route 102 (33,14 in both games), already beaten: talk to him and he should battle with CALVIN_2."""
    fl = 0x500 + 318                                        # TRAINER_FLAGS_START + TRAINER_CALVIN_1 (both games)
    lab.go_to(0, 17, 33, 16, before=lambda l: l.flag(fl))   # Route 102, two tiles below him
    sym = {"ruby": 0x0202FF5E, "emerald": 0x02038BCA}[lab.game]   # gTrainerBattleOpponent(_A)
    lab.face_and_talk(2)
    for _ in range(40):
        if not lab.in_overworld() and lab.in_battle():
            break
        lab.tap("A", gap=30)
    else:
        return False, f"no battle (message: {lab.text().strip()[:70]!r})"
    opp = struct.unpack("<H", lab.read(sym, 2))[0]
    for _ in range(80):
        if "sent out" in lab.text(lab.f["battle_text"]).lower() or "would like" in lab.text(lab.f["battle_text"]).lower():
            break
        lab.run(10)
    lab.run(110)                                            # let "would like to battle!" finish typing
    lab.screenshot(out)
    return opp == 328, f"beaten Youngster Calvin battled again: opponent id {opp} (CALVIN_2 is 328; CALVIN_1 is 318)"


FISHING = {"ruby": (0x03004B20, 0x0805A39C), "emerald": (0x03005E00, 0x0808C8C0)}   # gTasks, Task_Fishing


def proof_feebas(lab, out):
    """Seeded tile (17,22) on Route 119, fished with the Old Rod from the bank at (16,22) facing east."""
    tasks, task_fn = FISHING[lab.game]
    def before(l):
        sb1 = l.sb1()
        kpocket = {"ruby": 0x5B0, "emerald": 0x5D8}[l.game]
        key = 0 if l.game == "ruby" else l.u32(l.sb2() + 0xAC) & 0xFFFF
        l.write(sb1 + kpocket, struct.pack("<HH", 262, 1 ^ key))      # ITEM_OLD_ROD in the Key Items pocket
        l.write(sb1 + 0x496, struct.pack("<H", 262))                    # ...registered to SELECT
    lab.go_to(0, 34, 16, 22, before=before)
    lab.tap("RIGHT", hold=2, gap=10)
    seen = []
    for cast in range(24):
        lab.tap("SELECT", hold=3, gap=10)
        for _ in range(400):
            step = None
            for i in range(16):
                t = lab.read(tasks + 0x28 * i, 10)
                if struct.unpack_from("<I", t)[0] == task_fn | 1 and t[4]:
                    step = struct.unpack_from("<h", t, 8)[0]
            if step == 7:
                lab.tap("A", hold=2, gap=2)
            if not lab.in_overworld():
                break
            if step is None and lab.frames and _ > 30:
                break
            lab.run(3)
        if not lab.in_overworld():
            lab.run(200)
            raw = lab.read(lab.f["enemy"], 100)
            foe = W.parse_pk3(raw)[0]
            seen.append(foe["name"])
            if foe["species"] == 328 or foe["name"].upper() == "FEEBAS":
                lab.shoot_battle_intro(out)
                return True, f"a wild FEEBAS Lv {raw[0x54]} on cast {cast + 1} from the bank at (16,22) (earlier bites: {', '.join(seen[:-1]) or 'none'})"
            for k in ("RIGHT", "DOWN", "A"):
                lab.tap(k, gap=20)
            for _ in range(60):
                if lab.in_overworld(): break
                lab.tap("A", gap=30)
            lab.run(60); lab.tap("RIGHT", hold=2, gap=10)
        else:
            for _ in range(6):
                lab.tap("A", gap=20)
            lab.run(30)
    return False, f"no Feebas in 24 casts (bites: {', '.join(seen) or 'none'})"


def test_base():
    """WILLOW's sample base (docs/examples/Willow.txt), moved to Route 116's first blue cave (location 81)."""
    import secret_bases as S
    card = open(os.path.join(ROOT, "docs", "examples", "Willow.txt"), encoding="utf-8").read()
    card = re.sub(r"(?m)^location .*$", "location   = Blue cave, room 1, Route 116", card)
    return S.card_to_sb3(card, seed_from=1)


def proof_secret_base(lab, out):
    """The Record Workshop's AR code: the base's entrance on Route 116 is open; walk in; WILLOW's room."""
    g = {"ruby": 0x0202E828, "emerald": 0x02037318}[lab.game]          # gMapHeader (its location bytes aren't used)
    lab.go_to(0, 31, 71, 5)                                           # below the entrance at (71, 4)
    lab.run(30)
    lab.tap("UP", hold=3, gap=20)
    for _ in range(6):
        lab.tap("A", gap=40)                                          # any "enter?" question; then let the warp finish
    lab.run(240)
    loc = lab.read(lab.sb1() + 4, 2)                                  # SaveBlock 1 location: map group, map number
    lab.screenshot(out)
    inside = loc[0] == 25                                             # gMapGroup_IndoorDynamic: the Secret Base rooms
    slot = lab.read(lab.sb1() + {"ruby": 0x1A08, "emerald": 0x1A9C}[lab.game] + 19 * 160, 16)
    import secret_bases as S
    return inside, (f"walked into the entrance at Route 116 (71,4): now on map {loc[0]}.{loc[1]} "
                    f"({'a Secret Base room' if inside else 'not a base'}); base slot 19 holds "
                    f"{S.decode_name(slot[2:9], 2)!r}, location {slot[0]}")


PART_FILES = {"old_man": "BARD - song by WILLOW (ENG).om3", "trends": "TREND 1 - AWESOME BATTLE.dt3",
              "tv": "TV - Pokémon Today caught - WILLOW (ENG).tv3", "news": "NEWS - Slateport sale.pn3",
              "mail": "MAIL - a letter from WILLOW (ENG).dm3", "tower": "TOWER - WILLOW, streak 7 (ENG).bt3"}


def part_file(part):
    return open(os.path.join(ROOT, "docs", "examples", "record", PART_FILES[part]), "rb").read()


def talk_texts(lab, presses=14, gap=45):
    """Press A through a conversation, keeping every message the game prints."""
    seen = []
    for _ in range(presses):
        t = lab.text().strip()
        if t and (not seen or seen[-1] != t):
            seen.append(t)
        lab.tap("A", hold=3, gap=gap)
    return seen


def proof_part_old_man(lab, out):
    lab.go_to(10, 5, 2, 4)                                            # Mauville's Pokemon Center, below him
    lab.face_and_talk(2)
    lab.run(60)
    texts, shot = [], False
    for _ in range(14):
        t = lab.text().strip()
        if t and t not in texts:
            texts.append(t)
        if "happy friend" in t.lower() and not shot:             # WILLOW's song (the example .om3)
            lab.run(420); lab.screenshot(out); shot = True
        if len(texts) >= 3:
            break
        lab.tap("A", gap=50)
    if not shot:
        lab.screenshot(out)
    joined = " / ".join(texts)
    return shot, joined[:200]


def proof_part_trends(lab, out):
    lab.go_to(0, 11, 1, 7)                                            # Dewford Town, below the trendy-phrase boy
    lab.face_and_talk(5)
    for _ in range(20):
        if "awesome battle" in lab.text().lower():
            break
        lab.tap("A", hold=3, gap=40)
    msg = lab.text()
    lab.shoot_word("awesome battle", out)
    return "awesome battle" in msg.lower(), f"Dewford's boy: {msg.strip()[:140]!r}"


def proof_part_mail(lab, out):
    """Two Pokemon in the Day-Care (RAM); the code gives the first WILLOW's letter; take it back from the lady."""
    pc = lab.p.gPlayerPartyCount
    def before(l):
        l.daycare_parents()
        if l.read(pc, 1)[0] > 5:                                      # room for one more: the sixth place empty
            l.write(pc, b"\x05"); l.write(l.p.gPlayerParty + 500, bytes(100))
    lab.go_to(22, 0, 2, 4, before=before)                             # Route 117's Day-Care, across the counter
    n0 = lab.read(pc, 1)[0]
    lab.face_and_talk(1, dist=2)
    seen = []
    for _ in range(30):
        t = lab.text().strip()
        if t and (not seen or seen[-1] != t):
            seen.append(t)
        if lab.read(pc, 1)[0] > n0:
            lab.run(90); lab.screenshot(out)                         # "... took back ZIGZAGOON"
            break
        lab.tap("A", gap=45)
    n1 = lab.read(pc, 1)[0]
    mon = W.parse_pk3(lab.read(lab.p.gPlayerParty + 100 * (n1 - 1), 100))[0]
    return n1 > n0 and mon["item"] == 121, (f"took {mon['name']} back from the Day-Care: it holds item {mon['item']} "
                                            f"(121 = Orange Mail, WILLOW's letter); party {n0} -> {n1}")


def proof_part_tower(lab, out):
    """A memory check: the trainer lands in the last of the Battle Tower's five mixed-in records, whole, with a
    checksum the game accepts (the Tower itself is post-game in the test save)."""
    import records as R
    lab.go_to(0, 9, 10, 12)
    lab.run(120)
    want = part_file("tower")
    got = lab.read(0x02024EA4 + 0xA8 + 0xA4 + 4 * 164, 164)               # SaveBlock 2 battleTower.records[4]
    lab.screenshot(out)
    ok = got == want and R.tower_checksum(got) == struct.unpack_from("<I", got, 0xA0)[0]
    return ok, f"SaveBlock 2's mixed Tower record 5 {'holds' if got == want else 'does not hold'} WILLOW's trainer; checksum {'good' if ok else 'bad'}"


def proof_part_news(lab, out):
    return watch_tv(lab, out, "slateport")


def proof_part_tv(lab, out):
    return watch_tv(lab, out, "willow")


def watch_tv(lab, out, want):
    def before(l):                                                    # the test save's own shows off the air,
        at = {"ruby": 0x2738, "emerald": 0x27CC}[l.game]              # so the TV can only show the code's
        for i in range(25):
            a = l.sb1() + at + 36 * i + 1
            l.write(a, b"\0")
        sysf = {"ruby": 0x800, "emerald": 0x860}[l.game]
        l.flag(sysf + 0x32); l.flag(sysf + 0x31, on=False)          # the TV started, not yet watched today
    lab.go_to(2, 1, 2, 2, before=before)                              # a house in Oldale, below its TV at (2,1)
    lab.tap("UP", hold=2, gap=10)
    sysf = {"ruby": 0x800, "emerald": 0x860}[lab.game]
    # The room's TV is switched on or off as the map loads; arriving by the continue-warp, the map loaded while
    # the game was still reading the save, before the code's first write. Entering the room normally, with the
    # code already running, it would be on: so clear the "watched" flag the load set, as that entrance would.
    lab.flag(sysf + 0x31, on=False)
    news = lab.read(lab.sb1() + {"ruby": 0x2ABC, "emerald": 0x2B50}[lab.game], 8)
    state = f"(TV start {lab.flag_get(sysf + 0x32)}, watched {lab.flag_get(sysf + 0x31)}, news {news.hex()})"
    lab.tap("A", gap=60)
    seen = []
    for _ in range(40):
        t = lab.text().strip()
        if t and (not seen or seen[-1] != t):
            seen.append(t)
        if want in t.lower():
            lab.shoot_word(want, out)
            return True, f"the TV: {t[:140]!r}"
        lab.tap("A", gap=45)
    lab.screenshot(out)
    return False, "the TV said: " + " / ".join(x[:60] for x in seen) + " " + state


SCENARIOS = {"iv_checker": proof_iv_checker, "new_day": proof_new_day, "instant_egg": proof_instant_egg,
             "daycare_lv100": proof_daycare_lv100, "roamer_route101": proof_roamer,
             "mass_outbreak": proof_mass_outbreak, "day_and_night": proof_day_and_night, "littleroot_healer": proof_healer, "ev_hp_checker": proof_ev_checker, "lottery_jackpot": proof_lottery, "roaming_legendary": proof_roaming_legendary, "caves_lit": proof_caves_lit, "bike_run_indoors": proof_bike_indoors, "rematch_anytime": proof_rematch, "feebas_fixed": proof_feebas, "secret_base_code": proof_secret_base, "part_old_man": proof_part_old_man, "part_trends": proof_part_trends, "part_tv": proof_part_tv, "part_news": proof_part_news, "part_mail": proof_part_mail, "part_tower": proof_part_tower}
for _wid, _name, _val, _what in _B.WEATHER:
    SCENARIOS[f"weather_{_wid}"] = proof_weather(_val)


def main(argv):
    game, ids = argv[0], argv[1:]
    os.makedirs(f"{MEDIA}/{game}", exist_ok=True)
    res_path = f"{HERE}/proofs_{game}.json"
    results = json.load(open(res_path)) if os.path.exists(res_path) else {}
    control = "--control" in ids
    ids = [i for i in ids if not i.startswith("--")]
    for cid in ids:
        out = f"{MEDIA}/{game}/{cid}.png" if not control else f"/tmp/control_{game}_{cid}.png"
        lab = Lab(game, [] if control else raw_for(game, cid))
        try:
            ok, detail = SCENARIOS[cid](lab, out)
        except Exception as e:
            ok, detail = False, f"error: {e}"
            lab.screenshot(out + ".failed.png")
        finally:
            lab.close()
        if control:                     # without the code the effect must not happen
            results[cid + ":control"] = dict(ok=not ok, detail=detail, when=time.strftime("%Y-%m-%d %H:%M"))
            print(f"{'PASS' if not ok else 'FAIL'} {game} {cid} CONTROL (no code): {detail}", flush=True)
            json.dump(results, open(res_path, "w"), indent=1)
            continue
        results[cid] = dict(ok=ok, detail=detail, when=time.strftime("%Y-%m-%d %H:%M"))
        print(f"{'PASS' if ok else 'FAIL'} {game} {cid}: {detail}", flush=True)
        json.dump(results, open(res_path, "w"), indent=1)
    os._exit(0)


if __name__ == "__main__":
    main(sys.argv[1:])
