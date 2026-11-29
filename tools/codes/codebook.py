#!/usr/bin/env python3
"""codebook.py - every code on the codes pages, defined once for Ruby/Sapphire and for Emerald.

Each entry: id, title, a one-line summary, what to know, and for each game a list of variants
(label, raw code lines). The pages (pages.py), the plain code files and the proofs (proof.py) all
come from here. Addresses: pret's symbol maps (pokeruby_rev1.sym, the same for every English
Ruby/Sapphire; pokeemerald.sym). Emerald's save blocks move (gSaveBlock1Ptr), so codes that change
saved data use Datel's pointer writes (checked on Datel's own engine: subtype 1; 16-bit: offset =
2 x the value's upper half).
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [ROOT, HERE]
import duo_codes as C
import iv_npc

MASTER = {"ruby": (0xC4000430, C.MASTER_VALUE), "emerald": (0xC40005EC, C.MASTER_VALUE)}
RUBY_SB1, E_SB1_PTR = 0x02025734, 0x03005D8C
NATURES = ("Hardy Lonely Brave Adamant Naughty Bold Docile Relaxed Impish Lax Timid Hasty Serious Jolly "
           "Naive Modest Mild Quiet Bashful Rash Calm Gentle Sassy Careful Quirky").split()


def w8(a, v): return C.write_code(a, 0, v)
def w16(a, v): return C.write_code(a, 1, v)
def w32(a, v): return C.write_code(a, 2, v)
def e16(off, v): return iv_npc.ptr_write16(E_SB1_PTR, off, v)                 # Emerald: gSaveBlock1Ptr + off
def e32(off, v): return [e16(off, v & 0xFFFF), e16(off + 2, v >> 16)]


def egg_pid(nature, male, second_ability=False):
    """A personality value (Emerald eggs use all of it): this nature, gender for every species that can be
    that gender (low byte 0xFE+ male, 0x00 female), the chosen ability (bit 0)."""
    for hi in range(1, 0x10000):
        for lo in ((0xFE, 0xFF) if male else (0x00, 0x01)):
            if (lo & 1) != int(second_ability):
                continue
            pid = (hi << 16) | (lo + 0x100 * 0x10)          # a nonzero middle byte, for luck
            pid = (pid & 0xFFFF0000) | (0x1000 | lo)
            if pid % 25 == nature:
                return pid
    raise ValueError


WEATHER = [("snow", "Snow", 0x04, "Snow falls outdoors on every map."),
           ("volcanic_ash", "Volcanic ash", 0x07, "Ash falls everywhere, as on Route 113."),
           ("sandstorm", "Sandstorm", 0x08, "A sandstorm everywhere, and a permanent sandstorm in every battle."),
           ("downpour", "Downpour", 0x0D, "Heavy rain everywhere, and permanent rain in every battle."),
           ("drought", "Drought", 0x0C, "Harsh sun everywhere, and permanent sun in every battle."),
           ("fog", "Thick fog", 0x06, "Fog everywhere.")]
NEXT_WEATHER = {"ruby": 0x0202F7E8 + 0x6D1, "emerald": 0x02038454 + 0x6D1}       # gWeather.nextWeather

CODES = []

CODES.append(dict(
    id="iv_checker", title="IV Checker: Professor Birch's aide", featured=True,
    summary="Talk to the scientist in Professor Birch's lab and he tells you your first Pokémon's IVs and their total: the hidden stats the game never shows.",
    notes=["It's long: add it as one cheat next to the master code. Paste it, or send it from the PC with the toolkit.",
           "While it's on, the aide gives the IV check instead of his usual lines. Turn it off and he's back to normal.",
           "It only reads your Pokémon. Nothing in your save changes."],
    games={g: [("", [(a, v) for _, a, v in iv_npc.raw_codes("lab", g)])] for g in ("ruby", "emerald")},
    how="A small native program, kept in memory the game never uses, decrypts your lead's IVs with the game's own scheme. "
        "The aide's script is pointed at it while you're in the lab."))

for wid, name, val, what in WEATHER:
    CODES.append(dict(
        id=f"weather_{wid}", title=f"Weather: {name.lower()}", group="Weather anywhere",
        summary=what, notes=["Use one weather code at a time."],
        games={g: [("", [w8(NEXT_WEATHER[g], val)])] for g in ("ruby", "emerald")},
        how="Sets the weather the game is changing to (gWeather.nextWeather). Battles take rain, sun and sandstorm from the overworld weather."))

CODES.append(dict(
    id="new_day", title="New day on demand",
    summary="Each time the game checks the clock (going through a door, for example), a new day begins: a new lottery number and another ticket, a new Mirage Island roll, the Shoal Cave items back, the daily berry gifts again.",
    notes=["Needs a working clock: the game must think at least a day has passed since you started.",
           "Each new day counts all the time since the start, so Pokérus wears off (its stat boost stays).",
           "Leave it off when you don't need it: it keeps rerolling."],
    games={"ruby": [("", [w16(RUBY_SB1 + 0x1340 + 0x40 * 2, 0)])],
           "emerald": [("", [e16(0x139C + 0x40 * 2, 0)])]},
    how="Holds the game's day counter (VAR_DAYS) at zero, so the clock is always a day or more ahead of it and the day-change routine runs."))

RUBY_EGGS = [("Male, first ability", 0x01FE), ("Male, second ability", 0x01FF),
             ("Female, first ability", 0x0100), ("Female, second ability", 0x0101)]
E_EGGS = [("Male, Adamant", NATURES.index("Adamant"), True), ("Female, Modest", NATURES.index("Modest"), False),
          ("Male, Jolly", NATURES.index("Jolly"), True), ("Female, Timid", NATURES.index("Timid"), False)]
CODES.append(dict(
    id="instant_egg", title="Instant Day-Care egg, your choice of gender",
    summary="The Day-Care Man always has an egg ready, and you choose its gender. On Ruby/Sapphire you also choose the ability; on Emerald, the nature too.",
    notes=["You need two compatible Pokémon in the Day-Care.", "Use one egg code at a time.",
           "Ruby/Sapphire: nature and shininess come from a random half the code can't touch."],
    games={"ruby": [(l, [w16(RUBY_SB1 + 0x2F9C + 0x118, v)]) for l, v in RUBY_EGGS],
           "emerald": [(l, e32(0x3030 + 0x118, egg_pid(n, m))) for l, n, m in E_EGGS]},
    how="Sets the Day-Care's pending-egg personality. Ruby/Sapphire keep the low half (gender in the low byte, ability in bit 0); Emerald keeps all of it, nature included."))

CODES.append(dict(
    id="daycare_lv100", title="Day-Care to Lv 100",
    summary="Both Pokémon in the Day-Care come out at Lv 100, learning their moves on the way.",
    notes=["The Day-Care charges for the levels: about ¥9,600 from Lv 5."],
    games={"ruby": [("", [w32(RUBY_SB1 + 0x2F9C + 0x110, 1640000), w32(RUBY_SB1 + 0x2F9C + 0x114, 1640000)])],
           "emerald": [("", e32(0x3030 + 0x88, 1640000) + e32(0x3030 + 0x8C + 0x88, 1640000))]},
    how="Sets both step counters to 1,640,000, the most experience any Pokémon needs for Lv 100. The game adds the steps as experience when you take them back."))

CODES.append(dict(
    id="roamer_route101", title="Latios/Latias on Route 101",
    summary="The roaming legendary stays on Route 101, where it turns up in about one wild encounter in four.",
    notes=["It must already be roaming (after the Elite Four and the TV news)."],
    games={"ruby": [("", [w16(0x02039302, 0x1000)])], "emerald": [("", [w16(0x0203BC86, 0x1000)])]},
    how="Holds the roamer's location (map group 0, map 16) on Route 101; the game moves it every time you change maps."))


def e8(off, v):                                  # Emerald: an 8-bit pointer write (offset = the value's upper 24 bits)
    return (1 << 30) | (0 << 25) | C.raw_address(E_SB1_PTR), (off << 8) | (v & 0xFF)
def if8(addr, val, sub=0):                       # "if the byte at addr == val": sub 0 = the next line, 1 = the next two
    return (sub << 30) | (1 << 27) | (0 << 25) | C.raw_address(addr), val


MAP_HEADER = {"ruby": 0x0202E828, "emerald": 0x02037318}      # gMapHeader (fixed RAM in both)
OUTBREAKS = [("Eevee", 133, [33, 39, 270, 28]), ("Bagon that knows Dragon Dance", 395, [99, 349, 44, 43]),
             ("Beldum", 398, [36, 0, 0, 0]), ("Larvitar that knows Dragon Dance", 246, [44, 43, 349, 201])]


def outbreak(game, species, moves, level=5, chance=100, where=(0, 16)):
    group, num = where
    f = [(0x00, species), (0x02, num | group << 8), (0x04, level), (0x08, moves[0]), (0x0A, moves[1]),
         (0x0C, moves[2]), (0x0E, moves[3]), (0x10, chance << 8), (0x12, 1)]     # (offset from the record, 16 bits)
    if game == "ruby":
        return [w16(RUBY_SB1 + 0x2AFC + o, v) for o, v in f]
    return [e16(0x2B90 + o, v) for o, v in f]


CODES.append(dict(
    id="mass_outbreak", title="Mass outbreak of a rare Pokémon on Route 101",
    summary="Start a mass outbreak (the kind the TV announces) of a Pokémon you'd never normally find, with moves you choose: every wild encounter on Route 101 becomes it.",
    notes=["Use one outbreak code at a time.", "They're Lv 5, so they're easy to catch with your first Poké Balls.",
           "Bagon and Larvitar already know Dragon Dance, which they'd normally only get by breeding."],
    games={g: [(name, outbreak(g, sp, mv)) for name, sp, mv in OUTBREAKS] for g in ("ruby", "emerald")},
    how="Writes the game's own mass-outbreak record: species, map, level, four moves, the chance per encounter (100%) and a day left. The game's wild-encounter code does the rest."))

CODES.append(dict(
    id="caves_lit", title="Dark caves lit without Flash",
    summary="Dark caves like Granite Cave are lit as if you'd used Flash, without needing the HM or a Pokémon to carry it.",
    notes=["It only acts on cave maps."],
    games={g: [("", [if8(MAP_HEADER[g] + 0x15, 1), w16(0x0400004A, 0x1F1F)])] for g in ("ruby", "emerald")},
    how="A dark cave is drawn with a window: inside the light circle every layer shows, outside it only a black one. "
        "On cave maps (the map header's cave flag) the code sets the outside of the window (WINOUT) to show every layer too. "
        "Just holding the save's flash level at 0 isn't enough: the darkness is set up as the map loads."))

CODES.append(dict(
    id="bike_run_indoors", title="Bike and run indoors",
    summary="Ride your bike and use the Running Shoes inside buildings: Pokémon Centers, the Department Store, gyms.",
    notes=["Ruby/Sapphire: the game treats buildings like towns while it's on, so Fly and Dig work indoors too."],
    games={"ruby": [("", [if8(MAP_HEADER["ruby"] + 0x17, 8), w8(MAP_HEADER["ruby"] + 0x17, 1)])],
           "emerald": [("", [if8(MAP_HEADER["emerald"] + 0x17, 8), w8(MAP_HEADER["emerald"] + 0x1A, 0x07)])]},
    how="Ruby/Sapphire only ban the bike and running shoes on maps of the indoor type, so the code makes indoor maps count as towns. Emerald has a permission byte in its map header (bike, escape, running), which the code sets on indoor maps."))
def if_(kind, size, addr, val, sub=0):          # Datel's comparisons (checked on the engine): 1 ==, 2 !=,
    return (sub << 30) | (kind << 27) | (size << 25) | C.raw_address(addr), val   # 3/4 < > signed, 5/6 < > unsigned, 7 AND


def blob_writes(base, data):
    """32-bit writes of a block of bytes (scripts, text, programs) into the unused end of EWRAM."""
    data = data + b"\0" * (-len(data) % 4)
    import struct
    return [w32(base + i, struct.unpack_from("<I", data, i)[0]) for i in range(0, len(data), 4)]


LOCAL_TIME = {"ruby": 0x03004038, "emerald": 0x03005CF8}       # gLocalTime: days, hours, minutes, seconds
NIGHT_BLDCNT, NIGHT_BLDY = 0x1EFE, 7      # darken BG1-3, sprites and backdrop (not BG0: text boxes stay clear),
NIGHT_WININ = 0x3F3F                      # keeping the shadows' blend targets; and let effects happen inside the windows
CODES.append(dict(
    id="day_and_night", title="Day and night",
    summary="Ruby, Sapphire and Emerald have a real-time clock but no day and night. With this code the world grows dark from 7 pm to 6 am, by the game's own clock.",
    notes=["Text boxes stay bright, so you can still read everything.", "It dims everything at night, indoors too, and some battle effects look different at night."],
    games={g: [("", [if_(6, 0, LOCAL_TIME[g] + 2, 18, sub=1), w16(0x04000050, NIGHT_BLDCNT), w16(0x04000054, NIGHT_BLDY),
                     if_(6, 0, LOCAL_TIME[g] + 2, 18), w16(0x04000048, NIGHT_WININ),
                     if_(5, 0, LOCAL_TIME[g] + 2, 6, sub=1), w16(0x04000050, NIGHT_BLDCNT), w16(0x04000054, NIGHT_BLDY),
                     if_(5, 0, LOCAL_TIME[g] + 2, 6), w16(0x04000048, NIGHT_WININ)])]
           for g in ("ruby", "emerald")},
    how="Reads the hour from the game's clock (gLocalTime). After 18:59 or before 06:00 it sets the GBA's blending to darken "
        "(BLDCNT, BLDY 7 of 16) and lets effects show inside the overworld's windows (WININ), every frame."))

HEAL_SCRIPT, HEAL_TEXT1, HEAL_TEXT2 = 0x0203FB00, 0x0203FB20, 0x0203FB70


def heal_codes(game):
    import struct
    script = (b"\x0f\x00" + struct.pack("<I", HEAL_TEXT1) + b"\x09\x02" + b"\x25\x00\x00"      # msgbox; special HealPlayerParty
              + b"\x0f\x00" + struct.pack("<I", HEAL_TEXT2) + b"\x09\x02" + b"\x02")              # msgbox; end
    t1 = iv_npc.encode("You look tired! Let me heal\nyour POKéMON for you.")
    t2 = iv_npc.encode("There! They're all fit again.\nGood luck out there!")
    out = blob_writes(HEAL_SCRIPT, script) + blob_writes(HEAL_TEXT1, t1) + blob_writes(HEAL_TEXT2, t2)
    off = 0x18 * 2 + 0x10                                          # Littleroot's object 3 (the boy by the lab): his script
    if game == "ruby":
        return out + [if_(1, 1, RUBY_SB1 + 4, 0x0900), w32(RUBY_SB1 + 0xC20 + off, HEAL_SCRIPT)]
    return out + [if_(1, 1, MAP_HEADER["emerald"] + 0x12, 10, sub=1), e16(0xC70 + off, HEAL_SCRIPT & 0xFFFF),
                  e16(0xC70 + off + 2, HEAL_SCRIPT >> 16)]


CODES.append(dict(
    id="littleroot_healer", title="A healer in Littleroot Town",
    summary="The boy who walks about outside Professor Birch's lab in Littleroot Town heals your whole team, like a Pokémon Center, whenever you talk to him.",
    notes=["Littleroot is one Fly away from almost anywhere once you have Fly.", "While it's on, he heals instead of his usual line."],
    games={g: [("", heal_codes(g))] for g in ("ruby", "emerald")},
    how="A short game script in memory the game never uses: two messages around the game's own HealPlayerParty special. The boy's script is pointed at it while you're in Littleroot."))
import ev_npc
CODES.append(dict(
    id="ev_hp_checker", title="EV and Hidden Power checker: the youngster on Route 101", featured=True,
    summary="Talk to the youngster on Route 101 and he reads your first Pokémon's EVs (the training it's had) and tells you its Hidden Power type and power.",
    notes=["It's long: add it as one cheat next to the master code, on its own. With the master code it fits in one launch from a MAX DUO.",
           "While it's on, the youngster gives the reading instead of his usual line.", "It only reads your Pokémon. Nothing in your save changes."],
    games={g: [("", ev_npc.raw_codes(g))] for g in ("ruby", "emerald")},
    how="The same idea as the IV Checker: a program in memory the game never uses decrypts the lead's Effort and IV data, "
        "then works out Hidden Power with the game's own formula (bits 0 and 1 of each IV)."))

LOTTERY_L = {"ruby": ("fixed", RUBY_SB1 + 0x1340 + 2 * 0x4B), "emerald": ("ptr", 0x139C + 2 * 0x4B)}   # VAR_LOTTERY_RND_L


def lottery_code(game, tid):
    kind, where = LOTTERY_L[game]
    return [w16(where, tid)] if kind == "fixed" else [e16(where, tid)]


CODES.append(dict(
    id="lottery_jackpot", title="Win the lottery jackpot (your own code)",
    summary="The Lilycove lottery's ticket number becomes your Trainer ID, so every Pokémon you caught yourself matches all five digits: the jackpot, a Master Ball, every time you draw.",
    notes=["Type your Trainer ID (IDNo. on your Trainer Card) to make your code.",
           "One draw a day: add the New day code to draw again straight away."],
    generator=True,
    games={g: [("", lottery_code(g, 12345))] for g in ("ruby", "emerald")},
    how="The lottery compares the last digits of its number (VAR_LOTTERY_RND_L) with each of your Pokémon's OT ID. The code sets the number to your ID."))

ROAMERS = [("Mew", 151, 100), ("Celebi", 251, 100), ("Jirachi", 409, 100), ("Deoxys", 410, 50),
           ("Lugia", 249, 106), ("Ho-Oh", 250, 106)]             # name, species (Gen 3 index), base HP
ROAMER_REC = {"ruby": RUBY_SB1 + 0x3144, "emerald": 0x31DC}
ROAMER_LOC = {"ruby": 0x02039302, "emerald": 0x0203BC86}


def roamer_codes(game, species, base_hp, level=30, iv=20):
    import struct
    hp = (2 * base_hp + iv) * level // 100 + level + 10            # its real maximum HP at this level
    ivs = sum(iv << (5 * i) for i in range(6))
    rec = struct.pack("<IIHHBBBBBBBB", ivs, 0x8A3C1D55, species, hp, level, 0, 0, 0, 0, 0, 0, 1)   # ...active = 1
    words = struct.unpack("<5I", rec)
    if game == "ruby":
        out = [w32(ROAMER_REC["ruby"] + 4 * i, wd) for i, wd in enumerate(words)]
    else:
        out = [x for i, wd in enumerate(words) for x in e32(ROAMER_REC["emerald"] + 4 * i, wd)]
    return out + [w16(ROAMER_LOC[game], 0x1000)]


CODES.append(dict(
    id="roaming_legendary", title="A roaming legendary of your choice on Route 101",
    summary="Turn the roaming-Pokémon slot on from the very start and fill it with a Pokémon you can't normally find in the game: Mew, Celebi, Jirachi, Deoxys, Lugia or Ho-Oh, roaming Route 101 at Lv 30.",
    notes=["Use one at a time. Don't use it together with the Latios/Latias code: they share the same slot.",
           "It turns up in about one wild encounter in four on Route 101. Bring Poké Balls.",
           "If you catch it, the code brings it straight back, so turn it off once you have what you wanted.",
           "Replaces the real roaming Latios or Latias while it's on."],
    games={g: [(name, roamer_codes(g, sp, hp)) for name, sp, hp in ROAMERS] for g in ("ruby", "emerald")},
    how="Writes the game's own roamer record (species, level, IVs, personality, HP, 'active') and holds its location on Route 101. The game creates the wild Pokémon from that record."))

def rematch_codes(game):
    """Every rematch-table entry 'wants a rematch' (Ruby/Sapphire's 56 Trainer's Eye trainers; Emerald's 64 ordinary ones)."""
    if game == "ruby":
        a = RUBY_SB1 + 0x97A                                   # trainerRematches[56], 2-aligned
        return [w16(a, 0x0101)] + [w32(a + 2 + 4 * i, 0x01010101) for i in range(13)] + [w16(a + 54, 0x0101)]
    return [e16(0x9CA + 2 * i, 0x0101) for i in range(32)]     # entries 0-63 (Rose to Wally's last route battle)


CODES.append(dict(
    id="rematch_anytime", title="Trainer rematches whenever you like",
    summary="Every trainer who has a rematch team is always ready for one: talk to a trainer you've already beaten and they battle you again with their next, stronger team.",
    notes=["They move up a team each time you beat them, the same way the game's own rematches do, up to their fifth and strongest team.",
           "Good for EXP and prize money, and for seeing trainers' late-game teams early.",
           "Gym leaders and the Elite Four aren't affected."],
    games={g: [("", rematch_codes(g))] for g in ("ruby", "emerald")},
    how="The save keeps one 'wants a rematch' byte per trainer in the rematch table (the one the PokéNav's Trainer's Eye or Match Call reads). "
        "Normally the game sets one at random now and then as you walk; the code keeps them all set, so the trainer's own script always goes down its rematch branch."))


FEEBAS_SEED = 3173       # tools/codes/feebas_map.py --search: one of two seeds whose six tiles can all be fished from the bank


CODES.append(dict(
    id="feebas_fixed", title="Feebas on six known tiles of Route 119",
    summary="Feebas only lives on six water tiles of Route 119, and normally nobody knows which. This code fixes them to the six marked on the map below, every one of which you can fish from the riverbank: no Surf needed.",
    notes=["Any rod works. On a marked tile about half your bites are Feebas (the game's own odds); the rest are the route's usual fish.",
           "Stand on the bank square shown for each tile and face the water. The tiles are the same in Ruby, Sapphire and Emerald.",
           "Feebas evolves into Milotic when its Beauty is high: feed it dry Pokéblocks (Blue ones help)."],
    extra=('<figure class="map"><img src="media/codes/{game}/feebas_fixed_map.png" width="1120" height="320" alt="Route 119 with the six Feebas tiles marked" loading="lazy">'
           '<figcaption>Route 119 on its side: north (towards Fortree) on the left, south (Route 118) on the right. '
           'Red: the six Feebas tiles, numbered north to south. White: the bank square to stand on, facing the red tile next to it.</figcaption></figure>'),
    games={"ruby": [("", [w16(RUBY_SB1 + 0x2DD6, FEEBAS_SEED)])],
           "emerald": [("", [e16(0x2E6A, FEEBAS_SEED)])]},
    how="The game works out Feebas's tiles from a seed: the random number stored with Dewford Town's trendy phrase, which changes whenever the phrase does. "
        "The code holds that number at one we picked by running the game's own tile algorithm on Route 119's map for every possible seed, so the six tiles never move."))


def lines(game, code):
    """All of a code's raw lines for a game (every variant)."""
    return [l for _, ls in code["games"][game] for l in ls]


def encrypted(raw):
    return ["%08X %08X" % C.encrypt_pair(a, v) for a, v in raw]


if __name__ == "__main__":
    for c in CODES:
        for g in ("ruby", "emerald"):
            for label, raw in c["games"][g]:
                print(g, c["id"], label or "-", len(raw), "lines")
