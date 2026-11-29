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
