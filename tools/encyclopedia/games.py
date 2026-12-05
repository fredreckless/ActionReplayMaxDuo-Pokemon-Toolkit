"""The five English Gen 3 games as the encyclopedia sees them: where the Action Replay hooks in, where the save
blocks are, and the offsets inside them (pret's pokeruby, pokeemerald and pokefirered: include/global.h,
include/constants/flags.h and vars.h, src/event_data.c). Addresses only; nothing of the games' data."""

GAMES = {
    "ruby":      dict(title="Ruby", code="AXVE", rev=1, hook=0x08000430, family="rs"),
    "sapphire":  dict(title="Sapphire", code="AXPE", rev=1, hook=0x08000430, family="rs"),
    "emerald":   dict(title="Emerald", code="BPEE", rev=0, hook=0x080005EC, family="e"),
    "firered":   dict(title="FireRed", code="BPRE", rev=0, hook=0x080005F0, family="frlg"),
    "leafgreen": dict(title="LeafGreen", code="BPGE", rev=1, hook=0x08000604, family="frlg"),
}

FAMILY = {
    # Ruby and Sapphire: save blocks at fixed addresses, nothing encrypted
    "rs": dict(sb1=0x02025734, sb2=0x02024EA4, sb1_ptr=None, sb2_ptr=None,
               money=0x490, coins=0x494, pc_items=0x498, pc_slots=50, flags=0x1220, vars=0x1340,
               seen_copies=(0x938, 0x3A8C), dex=0x18, sys_flags=0x800, badge1=0x807,
               national=dict(magic_off=0x02, magic=0xDA, var=0x4046, var_value=0x302, flag=0x836),
               repel_var=0x4021, encrypted_money=False),
    # Emerald: save blocks move (gSaveBlock1Ptr, gSaveBlock2Ptr); money and bag quantities encrypted
    "e": dict(sb1=None, sb2=None, sb1_ptr=0x03005D8C, sb2_ptr=0x03005D90,
              money=0x490, coins=0x494, pc_items=0x498, pc_slots=50, flags=0x1270, vars=0x139C,
              seen_copies=(0x988, 0x3B24), dex=0x18, sys_flags=0x860, badge1=0x867,
              national=dict(magic_off=0x02, magic=0xDA, var=0x4046, var_value=0x302, flag=0x896),
              repel_var=0x4021, encrypted_money=True),
    # FireRed and LeafGreen: as Emerald, other offsets
    "frlg": dict(sb1=None, sb2=None, sb1_ptr=0x03005008, sb2_ptr=0x0300500C,
                 money=0x290, coins=0x294, pc_items=0x298, pc_slots=30, flags=0xEE0, vars=0x1000,
                 seen_copies=(0x5F8, 0x3A18), dex=0x18, sys_flags=0x800, badge1=0x820,
                 national=dict(magic_off=0x03, magic=0xB9, var=0x404E, var_value=0x6258, flag=0x840),
                 repel_var=0x4020, encrypted_money=True),
}

DEX_BYTES = 52           # (386 + 1 bits, rounded up to whole bytes: pret's DEX_FLAGS_NO / NUM_DEX_FLAG_BYTES)


# Each revision's hooks: the usual master code's (where the game reads the keys) and the wild Pokémon
# modifier's (inside CreateBoxMon). Found by rebuilding every English revision from pret's source (the
# rebuilt v1.1 Ruby and Sapphire, v1.0 FireRed and v1.1 LeafGreen match our cartridge copies byte for byte)
# and comparing: Ruby and Sapphire have both hooks, and every memory address, the same in all three
# revisions; FireRed and LeafGreen have every memory address the same in both, but v1.1's code sits 0x14
# bytes later, so both hooks move. Emerald had one English release.
# wtw: the instruction in MapGridGetCollisionAt that masks the collision bits (movs r0, #0xC0), found by
# its bytes (C0 20 00 01 01 40 88 0A, once in each ROM) and named by the pret builds' symbols.
_RS = {r: dict(hook=0x08000430, wild=0x0803A82A) for r in (0, 1, 2)}
_FRLG = {0: dict(hook=0x080005F0, wild=0x0803DAE6, wtw=0x08058E2E), 1: dict(hook=0x08000604, wild=0x0803DAFA, wtw=0x08058E42)}
REVISIONS = {"ruby": {r: dict(_RS[r], wtw=0x080563E8 if r == 0 else 0x08056408) for r in _RS},
             "sapphire": {r: dict(_RS[r], wtw=0x080563EC if r == 0 else 0x0805640C) for r in _RS},
             "emerald": {0: dict(hook=0x080005EC, wild=0x08067BDE, wtw=0x08088208)},
             "firered": _FRLG, "leafgreen": _FRLG}
WALL = {"rs": (0, 9, 5, 2), "e": (0, 9, 5, 2), "frlg": (3, 0, 6, 2)}   # a tile with a wall to its north
TESTED_REV = {g: v["rev"] for g, v in GAMES.items()}       # the revision of our own copy of each game
VNAME = lambda rev: f"v1.{rev}"

import os as _os
for _g in GAMES:                                            # ENCYC_REV_<GAME>=n: test another revision
    _r = _os.environ.get(f"ENCYC_REV_{_g.upper()}")
    if _r is not None and int(_r) != GAMES[_g]["rev"]:
        GAMES[_g] = dict(GAMES[_g], rev=int(_r), hook=REVISIONS[_g][int(_r)]["hook"])

def results_name(game):
    rev = GAMES[game]["rev"]
    return f"{game}.results.json" if rev == TESTED_REV[game] else f"{game}.rev{rev}.results.json"

# gBattleMons (pret: one struct BattlePokemon, 0x58 bytes, per battler; the same in every revision)
for _f, _a in (("rs", 0x02024A80), ("e", 0x02024084), ("frlg", 0x02023BE4)):
    FAMILY[_f]["battle_mons"] = _a

# Safari Zone (pret's safari_zone.c: EWRAM_DATA u8 gNumSafariBalls; u16 gSafariZoneStepCounter, right after)
FAMILY["rs"]["safari_balls"] = 0x02038808
FAMILY["frlg"]["safari_balls"] = 0x02039994
FAMILY["e"]["safari_balls"] = 0x0203A04C       # (pret's Emerald build: gNumSafariBalls, sSafariZoneStepCounter after it)
FAMILY["e"]["battle_points"] = 0xEB8            # SaveBlock2: frontier.battlePoints (offsetof, compiled with agbcc)

# gPlayerParty (100 bytes each; level 0x54, HP 0x56, max HP 0x58, Attack ... Sp. Def to 0x62: not encrypted)
for _f, _a in (("rs", 0x03004360), ("e", 0x020244EC), ("frlg", 0x02024284)):
    FAMILY[_f]["party"] = _a
FAMILY["rs"]["bag_tmhm"] = 0x640               # SaveBlock1 bagPocket_TMHM (Ruby/Sapphire: quantities not encrypted)
