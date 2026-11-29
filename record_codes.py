"""record_codes.py - Action Replay codes for the Record Workshop's parts (docs/RECORD_CODES.md).

    python record_codes.py FILE GAME          a code for one part file: .sb3 .tv3 .pn3 .om3 .dt3 .dm3 .bt3
    python record_codes.py FILE.rm3 GAME      one code per part of a whole record (and a single code if it fits)

GAME is Ruby, Sapphire or Emerald (English cartridges: the master code is the English one). Each code writes
the part straight into where Record Mixing would leave it in the save, so the game has it without mixing:

  part            Ruby / Sapphire (SaveBlock 1 at 0x02025734;      Emerald (SaveBlock 1 through 0x03005D8C,
                  SaveBlock 2 at 0x02024EA4): 32-bit writes         SaveBlock 2 through 0x03005D90): 16-bit
                                                                    pointer writes
  Secret Base     SB1 +0x1A08, the last of 20 (never your own)      SB1 +0x1A9C, the last of 20
  TV show         SB1 +0x2738, the mixed-show places from the end   SB1 +0x27CC, the same
  PokeNews        SB1 +0x2ABC, all 16                               SB1 +0x2B50
  old man         SB1 +0x2D94                                       SB1 +0x2E28 (+ his language bytes)
  Dewford trends  SB1 +0x2DD4, from the top                         SB1 +0x2E68
  day-care mail   SB1 +0x303C, the letters that hold Mail           SB1 +0x3030 + 80 (+140), (+ languages)
  Battle Tower    SB2 +0x14C, the last of the 5 mixed trainers      (Ruby's record doesn't fit Emerald's)

The same conversions the game makes when an Emerald receives these from a Ruby (pokeemerald record_mixing.c,
tv.c TranslateRubyShows, mauville_old_man.c SanitizeReceivedRubyOldMan) are made here, and the workshop's
JavaScript does exactly the same (checked line for line). Proven on the Virtual DUO: tools/codes/proof.py.
"""
import os, struct, sys

import duo_codes as C
import secret_bases as SB

DATEL_LINES = 200                      # the most lines Datel's engine takes at once (master code included)
HOOK = {"Ruby": 0xC4000430, "Sapphire": 0xC4000430, "Emerald": 0xC40005EC}
RUBY_BLOCK = {"sb1": 0x02025734, "sb2": 0x02024EA4}
EM_PTR = {"sb1": 0x03005D8C, "sb2": 0x03005D90}
ENGLISH = 2
# (block, offset of the first place, size of one place, places, which end to fill from)
DEST = {
    "bases":   {"ruby": ("sb1", 0x1A08, 160, 20, "end"), "emerald": ("sb1", 0x1A9C, 160, 20, "end")},
    "tv":      {"ruby": ("sb1", 0x2738, 36, 24, "end"), "emerald": ("sb1", 0x27CC, 36, 24, "end")},   # the 25th is kept spare (LAST_TVSHOW_IDX)
    "news":    {"ruby": ("sb1", 0x2ABC, 64, 1, "start"), "emerald": ("sb1", 0x2B50, 64, 1, "start")},
    "old_man": {"ruby": ("sb1", 0x2D94, 64, 1, "start"), "emerald": ("sb1", 0x2E28, 64, 1, "start")},
    "trends":  {"ruby": ("sb1", 0x2DD4, 8, 5, "start"), "emerald": ("sb1", 0x2E68, 8, 5, "start")},
    "mail":    {"ruby": ("sb1", 0x303C, 56, 2, "start"), "emerald": ("sb1", 0x3080, 140, 2, "start")},
    "tower":   {"ruby": ("sb2", 0x014C, 164, 5, "end")},
}
TV_MIXED_FROM = 5                      # TV places 0-4 are the player's own shows
LABEL = {"bases": "Secret Base", "tv": "TV show", "news": "PokeNews", "old_man": "Mauville old man",
         "trends": "Dewford trends", "mail": "Day-care letters", "tower": "Battle Tower trainer"}


def fam(game):
    return "emerald" if game == "Emerald" else "ruby"


def for_game(part, b, game):
    """The part's bytes as the game keeps them (the conversions mixing makes)."""
    b = bytearray(b)
    em = game == "Emerald"
    if part == "bases":
        b = bytearray(SB.normalise(bytes(b)))
        b[0x0D] = (b[0x0D] or ENGLISH) if em else 0
    elif part == "old_man" and em:                    # Emerald keeps languages where Ruby has padding
        kind = b[0]
        if kind == 0: b[0x2A] = ENGLISH                                    # the Bard
        elif kind == 1: b[0x02] = ENGLISH                                  # the Hipster
        elif kind == 2:                                                    # the Trader: each name's language
            for i in range(4): b[0x31 + i] = ENGLISH if b[1 + i] else 0
        elif kind == 3:                                                    # the Storyteller: each tale's
            for i in range(4): b[0x34 + i] = ENGLISH if b[4 + i] else 0
        elif kind == 4: b[0x20] = ENGLISH                                  # Giddy
    elif part == "tv":
        b[1] = 1                                      # a mixed-in show goes on the air (tv.c sub_80C004C)
        if em and b[0] == 7:                          # TranslateRubyShows: the Battle Tower profile
            b[0x1E] = ENGLISH
    elif part == "news":                              # SetMixedPokeNews: each item arrives "on the way"
        for i in range(0, 64, 4):
            if b[i]: b[i + 1] = 1
    elif part == "mail" and em:
        b[0x37] = ENGLISH | ENGLISH << 4              # the writer's and the Pokemon's languages
    return bytes(b)


def items_of(part, data):
    """A part file's places: bases, TV shows and trends may come several at once; mail is two letters."""
    if part == "mail":                                # 120 bytes: two letters, the number of Pokemon, items
        letters = [data[0:56], data[56:112]]
        return [(i, l) for i, l in enumerate(letters) if struct.unpack_from("<H", l, 0x20)[0]]   # only real Mail (its item)
    size = {"bases": 160, "tv": 36, "news": 64, "old_man": 64, "trends": 8, "tower": 164}[part]
    out = [(None, data[i:i + size]) for i in range(0, len(data), size) if any(data[i:i + size])]
    if part == "trends":
        out = [(None, b) for b in trend_order([b for _, b in out])]
    return out


def trend_order(items):
    """The order Ruby keeps its trends in (dewford_trend.c sub_80FA46C, mode 2): trendiness, then its
    maximum, the random number, then the words, highest first."""
    def key(b):
        a, rand, w0, w1 = struct.unpack("<4H", b)
        return [a & 0x7F, a >> 7 & 0x7F, rand, w0, w1]
    items = list(items)
    for h in range(len(items)):
        for i in range(h + 1, len(items)):
            ka, kb = key(items[i]), key(items[h])
            before = next(((x > y) for x, y in zip(ka, kb) if x != y), True)
            if before:
                items[i], items[h] = items[h], items[i]
    return items


def raw(part, data, game):
    """[(address word, value word)] unencrypted, without the master code."""
    if fam(game) not in DEST[part]:
        raise ValueError(f"a Ruby/Sapphire {LABEL[part]} doesn't go into Emerald")
    block, first, size, places, end = DEST[part][fam(game)]
    out = []
    items = items_of(part, data)
    if len(items) > places - (TV_MIXED_FROM if part == "tv" else 0):
        raise ValueError(f"at most {places} {LABEL[part]} places")
    for k, (fixed, item) in enumerate(items):
        slot = fixed if fixed is not None else (places - 1 - k if end == "end" else k)
        b = for_game(part, item, game)
        at = first + slot * size
        if fam(game) == "ruby":
            a = RUBY_BLOCK[block] + at
            out += [C.write_code(a + i, 2, struct.unpack_from("<I", b, i)[0]) for i in range(0, len(b) - 3, 4)]
            if len(b) % 4:
                out.append(C.write_code(a + len(b) - 2, 1, struct.unpack_from("<H", b, len(b) - 2)[0]))
        else:
            p = (1 << 30) | (1 << 25) | C.raw_address(EM_PTR[block])
            out += [(p, ((at + i) // 2) << 16 | struct.unpack_from("<H", b, i)[0]) for i in range(0, len(b), 2)]
    return out


def code(part, data, game):
    return ["%08X %08X" % C.encrypt_pair(a, v) for a, v in [(HOOK[game], C.MASTER_VALUE)] + raw(part, data, game)]


def record_codes(rec, game):
    """[(label, lines)] for a whole record: a code per part (one per Secret Base), then, if everything fits
    Datel's 200 lines, the lot as one code."""
    import records as R
    parts = R.split(rec)
    out, everything = [], []
    for part in ("bases", "tv", "news", "old_man", "trends", "mail", "tower"):
        items = [b for b in parts.get(part, []) if any(b)]
        if not items or fam(game) not in DEST[part]:
            continue
        if part == "bases":
            for b in items:
                f = SB.parse_sb3(b)
                out.append((f"Secret Base: {SB.owner_name(f)}, {SB.location_short(f['location'])}", code("bases", b, game)))
                everything += raw("bases", b, game)
        else:
            data = b"".join(items)
            if raw(part, data, game):
                out.append((LABEL[part], code(part, data, game)))
                everything += raw(part, data, game)
    if 1 + len(everything) <= DATEL_LINES and len(out) > 1:
        out.append(("The whole record in one code", ["%08X %08X" % C.encrypt_pair(a, v)
                                                      for a, v in [(HOOK[game], C.MASTER_VALUE)] + everything]))
    return out


PART_OF_EXT = {".sb3": "bases", ".tv3": "tv", ".pn3": "news", ".om3": "old_man", ".dt3": "trends", ".dm3": "mail", ".bt3": "tower"}


def main(argv):
    if len(argv) != 2 or argv[1] not in HOOK:
        print(__doc__); return 2
    path, game = argv
    data = open(path, "rb").read()
    ext = os.path.splitext(path)[1].lower()
    if ext == ".rm3":
        for label, lines in record_codes(data, game):
            print(f"# {label} ({len(lines)} lines)")
            print("\n".join(lines)); print()
    else:
        part = PART_OF_EXT[ext]
        print(f"# {LABEL[part]} for {game} (master code first)")
        print("\n".join(code(part, data, game)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
