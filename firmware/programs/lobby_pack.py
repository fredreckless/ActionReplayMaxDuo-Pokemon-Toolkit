#!/usr/bin/env python3
"""lobby_pack.py - the lobby's pictures and maps, as one block appended to the program (docs/LOBBY.md).

Two sources:
  own_pack()           this project's own room and people (lobby_assets.py): what's committed
  rom_pack(ROM.gba)    the real Pokemon Centre, upstairs Cable Club and people, read from the owner's own
                       English Ruby or Sapphire ROM at build time; never written anywhere but the built
                       program, which stays on the owner's PC

The pack (all little-endian; offsets from the pack's start):
  0  'LBPK'            4  off bg palettes (16 x 16 colours)     8  off tiles   12  tile count
  16 off obj palettes (16 x 16)   20 off obj tiles   24 obj tile count
     (the tiles, both kinds: a count of chunks, then an offset each; each chunk 8 KB of tiles, raw DEFLATE,
     unpacked into VRAM when the room is drawn: they needn't take up memory meanwhile)   28 sprite count   32 off sprites
  36 map count   40 off maps   44 start: map, x, y, facing
  48 off font (256 glyphs, 8 x 16, 2 bits a pixel: 0 clear, 1 ink, 2 shadow; by the game's character codes)
  52 off widths (256 bytes)   56 off frames (9 tiles: a menu's frame; then 14: the game's dialogue frame)
  60 off text palettes (2: 14 the menu frame's, 15 the text's: 1 ink, 8 shadow, 15 paper)   64 flags (1: the
  dialogue frame is there; 2: the game data below is there, read from the owner's ROM)
  68 species names (11 each, 412)  72 move names (13 each, 355)  76 item names (14 each, 349)
  80 ability names (13 each, 78)   84 each species' two abilities   88 each move's PP   92 natures (8 each, 25)
  96 icons: an offset per chunk of 8 species (raw DEFLATE of 8 x 1024 bytes: 32 x 32, a pixel to a byte, row
     by row; species 1 first. About 15% smaller packed than the GBA's 4bpp tiles)
  100 each species' icon palette   104 3 icon palettes
  108 pictures: count, then 12 bytes each: species, shiny, 0, 0, offset (LZ77 64 x 64), offset (palette)
  112 the PC: count, then 100 bytes each (party form)
  116 battle text: count (strings from id 12), then an offset each (0 if none); then 8 offsets: the stats'
  names   120 type names (7 each, 18)
  124 the game's own words (GAME_TEXT below, in lobby.c's T_ order): count, then an offset each
  128 the game's own screens' pictures (SCREEN_NAMES below, in lobby.c's S_ order): count, then an offset
      each, every one raw DEFLATE
  132 each move's type
  136 the game's small font (text.c font 4, the party screen's): 256 glyphs as above   140 its widths
  144 each species' gender ratio (gBaseStats: 0 always male, 254 always female, 255 none)
  148 the red arrow a message box waits with (text.c sDownArrowTiles): 4 frames of 8 x 16, 4bpp, upper tile
      then lower; its pixels are the text palette's own colours
  152 the summary screen's tables: its 8 text colours (id, colour, background, shadow), each type's sprite
      palette (24), and the two palettes it builds its text colours from (32 + 32)
  156 the experience tables (gExperienceTables: 6 growth rates x 101 levels, u32)
  160 each species' growth rate     164 each species' two types
  168 ability descriptions: count, then an offset each     172 the places' names (map sections): likewise
  176 each move's contest category     180 each species' Hoenn POKeDEX number (gSpeciesToHoennPokedexNum, u16)
  184 the battle screen (battle_interface.c): off the health boxes' parts (gHealthboxElementsGfxTable, the first 65:
      2080 bytes, 4bpp), off the status icons' colours (16 bytes), off each species' front picture's y offset and
      off its elevation (440 bytes each), off the doubles' health boxes (gBattleWindowSmall2Gfx, Small3Gfx:
      raw DEFLATE, 2048 bytes each unpacked), off the team's back pictures: count, then 12 bytes each:
      species, shiny, y offset, 0, offset (LZ77 64 x 64), offset (palette)
  188 the team's icons' second frames (the party screen's animation), raw DEFLATE: count, then 516 bytes
      each: species (u16), 0 (u16), the frame (32 x 32, 4bpp)
  192 the storm's story: off the sailor's WINGULL, GALE (100 bytes, the game's party form: lobby_pack.gale())
  196 off the storm's words (STORY_TEXT, raw DEFLATE: each ends with a 0)
  (the header is 200 bytes)
  sprite (8 bytes): u16 first tile, u8 palette, u8 frames, u8 width, u8 height, u8 0, u8 0
                    (frames: 1, 3 (down, up, left) or 9 (and two walking frames each); sprite 0 is the player)
  map (32 bytes): u8 width, height, 0, 0; u32 off layers (top, middle, bottom: 2w x 2h screen entries each);
                  u32 off cells (w x h: 1 solid, 2 counter, 4 sealed door, 8 a PC); u32 people, off people (4 bytes:
                  x, y, sprite, role: 0 none, 1 nurse, 2 Trade Center clerk, 3 another clerk, 4 chatter,
                  5 Record Corner clerk, 6 a clerk for every room, 7 Colosseum clerk; bits 3-5: a chatter's
                  lines; bits 6-7: facing, 0 down, 1 up, 2 left, 3 right);
                  u32 warps, off warps (8 bytes: x, y, to map, to x, to y, facing, 0, 0); u32 0
"""
import struct

FACE_DOWN, FACE_UP, FACE_LEFT, FACE_RIGHT = 0, 1, 2, 3
SOLID, COUNTER, DOOR, PC = 1, 2, 4, 8


def pack(bg_pals, tiles, obj_pals, sprites, maps, start, text, data=None, box=()):
    """bg_pals: 16 lists of 16 colours (15-bit); tiles: bytes (4bpp); obj_pals likewise; sprites: list of
    dict(tiles=bytes, palette, frames, width, height); maps: list of dict(w, h, layers=(top, mid, bottom)
    lists of u16, cells=bytes, people=[(x, y, sprite, role)], warps=[(x, y, to_map, to_x, to_y, facing)])."""
    out = bytearray(200)
    def put(data):
        while len(out) % 4: out.append(0)
        at = len(out); out.extend(data); return at
    def pals(ps):
        ps = list(ps) + [[0] * 16] * (16 - len(ps))
        return b"".join(struct.pack("<16H", *(list(p) + [0] * 16)[:16]) for p in ps[:16])
    o_bgp = put(pals(bg_pals))
    o_tiles = put(chunked(tiles))
    o_obp = put(pals(obj_pals))
    objt, table, first = bytearray(), bytearray(), 0
    for s in sprites:
        table += struct.pack("<HBBBBBB", first, s["palette"], s["frames"], s["width"], s["height"], 0, 0)
        objt += s["tiles"]; first += len(s["tiles"]) // 32
    o_objt = put(chunked(bytes(objt))); o_spr = put(bytes(table))
    recs = bytearray()
    for m in maps:
        lay = put(b"".join(struct.pack(f"<{len(l)}H", *l) for l in m["layers"]))
        cells = put(bytes(m["cells"]))
        ppl = put(b"".join(struct.pack("<4B", *p) for p in m["people"]))
        wps = put(b"".join(struct.pack("<6B2x", *w) for w in m["warps"]))
        recs += struct.pack("<BBxxIIIIIII", m["w"], m["h"], lay, cells, len(m["people"]), ppl, len(m["warps"]), wps, 0)
    o_maps = put(bytes(recs))
    o_font = put(text["font"]); o_wid = put(text["widths"]); o_frames = put(text["frames"])
    o_tpal = put(pals(text["pals"])[:64])
    flags = text["flags"] | (2 if data else 0)
    struct.pack_into("<IIIII", out, 48, o_font, o_wid, o_frames, o_tpal, flags)
    if data:
        offs = [put(data[k]) for k in ("species", "moves", "items", "abilities", "species_abilities", "move_pp", "natures")]
        raw = b"".join(icon_rows(ic) for ic in data["icons"][1:])
        chunks = []
        for k in range(0, len(raw), 8 * 1024):
            chunks.append(put(deflate(raw[k:k + 8 * 1024])))
        o_icon_index = put(b"".join(struct.pack("<I", a) for a in chunks))
        o_icon_pi = put(data["icon_pal_index"]); o_icon_pals = put(pals(data["icon_pals"])[:96])
        pics = data["pictures"]
        recs_p = bytearray(struct.pack("<I", len(pics)))
        stored = []
        for (sp, shiny, lz, pal) in pics:
            stored.append((sp, shiny, put(lz), put(struct.pack("<16H", *pal))))
        for (sp, shiny, a, b) in stored:
            recs_p += struct.pack("<HBxII", sp, shiny, a, b)
        o_pics = put(bytes(recs_p))
        struct.pack_into("<7I", out, 68, *offs)
        struct.pack_into("<IIII", out, 96, o_icon_index, o_icon_pi, o_icon_pals, o_pics)
    struct.pack_into("<II", out, 192, put(gale()), put(deflate(b"".join(t.encode("latin-1") + b"\0" for t in STORY_TEXT))))
    o_box = put(struct.pack("<I", len(box)) + b"".join(box))
    struct.pack_into("<I", out, 112, o_box)
    if data and data.get("battle_strings"):
        strs, stats = data["battle_strings"], data["stat_names"]
        offs = [put(x) if x else 0 for x in strs]
        soffs = [put(x) for x in stats]
        o_bs = put(struct.pack("<I", len(strs)) + b"".join(struct.pack("<I", a) for a in offs + soffs))
        o_types = put(data["type_names"])
        struct.pack_into("<II", out, 116, o_bs, o_types)
    if data and data.get("summary"):
        sm = data["summary"]
        def table(strs):
            offs = [put(x) for x in strs]
            return put(struct.pack("<I", len(offs)) + b"".join(struct.pack("<I", a) for a in offs))
        struct.pack_into("<IIIIIII", out, 152, put(sm["tables"]), put(sm["exp"]), put(sm["growth"]), put(sm["types"]),
                         table(sm["abilities"]), table(sm["places"]), put(sm["contest"]))
        struct.pack_into("<I", out, 180, put(sm["hoenn"]))
    if data and data.get("battle"):
        b = data["battle"]
        backs = []
        for (sp, shiny, yo, lz, pal) in b["backs"]:
            backs.append((sp, shiny, yo, put(lz), put(struct.pack("<16H", *pal))))
        o_backs = put(struct.pack("<I", len(backs)) + b"".join(struct.pack("<HBBII", *e) for e in backs))
        offs = [put(b["elements"]), put(b["status_pal"]), put(b["front_y"]), put(b["elevation"]),
                put(b["small2"]), put(b["small3"]), o_backs]
        struct.pack_into("<I", out, 184, put(struct.pack("<7I", *offs)))
    if data and data.get("icon2"):
        struct.pack_into("<I", out, 188, put(deflate(struct.pack("<I", len(data["icon2"])) +
                                             b"".join(struct.pack("<HH", sp, 0) + fr for sp, fr in data["icon2"]))))
    if data and data.get("down_arrow"):
        struct.pack_into("<I", out, 148, put(data["down_arrow"]))
    if data and data.get("small_font"):
        struct.pack_into("<III", out, 136, put(data["small_font"]), put(data["small_widths"]), put(data["gender_ratio"]))
    if data and data.get("move_types"):
        struct.pack_into("<I", out, 132, put(data["move_types"]))
    if data and data.get("screens"):
        offs = [put(x) for x in data["screens"]]
        struct.pack_into("<I", out, 128, put(struct.pack("<I", len(offs)) + b"".join(struct.pack("<I", a) for a in offs)))
    if data and data.get("game_text"):
        offs = [put(x) for x in data["game_text"]]
        struct.pack_into("<I", out, 124, put(struct.pack("<I", len(offs)) + b"".join(struct.pack("<I", a) for a in offs)))
    struct.pack_into("<4sIIIIIIIIIIBBBB", out, 0, b"LBPK", o_bgp, o_tiles, len(tiles) // 32, o_obp, o_objt,
                     len(objt) // 32, len(sprites), o_spr, len(maps), o_maps, *start)
    while len(out) % 16: out.append(0)
    return bytes(out)


# ---------------------------------------------------------------- this project's own room
def own_pack(box=()):
    import lobby_assets as A
    bgpal = [A.rgb15(A.BG[c]) for c in A.BG_ORDER]
    obpal = [A.rgb15(A.OB[c]) for c in A.OB_ORDER]
    tiles, index, pieces = [bytes(32)], {bytes(32): 0}, {}
    for name, art in A.M.items():
        rows = A.grid(art); ids = []
        for y in (0, 8):
            for x in (0, 8):
                t = A.tile4(rows, x, y, A.BG_ORDER)
                if t not in index: index[t] = len(tiles); tiles.append(t)
                ids.append(index[t])
        pieces[name] = ids
    W, H = 15, 10
    bottom = []
    for y in range(2 * H):
        for x in range(2 * W):
            bottom.append(pieces[A.PIECE[A.ROOM[y // 2][x // 2]]][(y % 2) * 2 + x % 2])
    empty = [0] * (4 * W * H)
    cells = bytes((SOLID if A.ROOM[y][x] in A.SOLID else 0) | (COUNTER if A.ROOM[y][x] in "KL" else 0) |
                  (DOOR if A.ROOM[y][x] == "X" else 0) | (PC if A.ROOM[y][x] == "P" else 0)
                  for y in range(H) for x in range(W))
    def spr(arts):
        t = b""
        for art in arts:
            rows = A.grid(art)
            for y in (0, 8):
                for x in (0, 8):
                    t += A.tile4(rows, x, y, A.OB_ORDER)
        return t
    sprites = [dict(tiles=spr([A.P_DOWN, A.P_UP, A.P_LEFT]), palette=0, frames=3, width=16, height=16),
               dict(tiles=spr([A.NURSE]), palette=0, frames=1, width=16, height=16),
               dict(tiles=spr([A.CLERK]), palette=0, frames=1, width=16, height=16)]
    room = dict(w=W, h=H, layers=(empty, empty, bottom), cells=cells,
                people=[(5, 1, 1, 1), (12, 1, 2, 6)], warps=[])
    return pack([bgpal], b"".join(tiles), [obpal], sprites, [room], (0, 7, 6, FACE_UP), own_text(), None, box)


# the game's character codes for the letters the lobby's own font draws (English Ruby/Sapphire's charset)
CHARSET = {" ": 0x00, "!": 0xAB, "?": 0xAC, ".": 0xAD, "-": 0xAE, "'": 0xB4, ",": 0xB8, "/": 0xBA, ":": 0xF0,
           "(": 0x5C, ")": 0x5D, "&": 0x2D, "+": 0x2E, "%": 0x5B, "=": 0x35, "\u00e9": 0x1B, ">": 0xEF}
for _i in range(26):
    CHARSET[chr(65 + _i)] = 0xBB + _i; CHARSET[chr(97 + _i)] = 0xD5 + _i
for _i in range(10):
    CHARSET[chr(48 + _i)] = 0xA1 + _i


def own_text():
    """The lobby's own font (DejaVu Sans Mono Bold, free to embed) in the game's layout, and its own frame."""
    from PIL import Image, ImageDraw, ImageFont
    import lobby_assets as A
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 10)
    glyphs, widths = bytearray(256 * 32), bytearray([6] * 256)
    for ch, code in CHARSET.items():
        im = Image.new("L", (8, 16), 0)
        d = ImageDraw.Draw(im)
        if ch == ">":
            d.polygon([(1, 4), (1, 12), (5, 8)], fill=255); w = 7
        else:
            d.text((0, 1), ch, font=font, fill=255); w = min(8, int(font.getlength(ch)) + 1)
        px = [[1 if im.getpixel((x, y)) > 120 else 0 for x in range(8)] for y in range(16)]
        for y in range(16):                       # (a shadow to the right and below, as the game's font has)
            for x in range(8):
                if not px[y][x] and ((x and px[y][x - 1] == 1) or (y and px[y - 1][x] == 1)):
                    px[y][x] = 2
        for y in range(16):
            row = 0
            for x in range(8): row |= px[y][x] << (2 * x)
            struct.pack_into("<H", glyphs, code * 32 + 2 * y, row)
        widths[code] = w if ch != " " else 4
    f = lambda rows: A.tile4(rows, 0, 0, A.BG_ORDER)
    tl = ["kkkkkkkk"] + ["kwwwwwww"] * 7
    def hflip(r): return [x[::-1] for x in r]
    def vflip(r): return r[::-1]
    t = ["kkkkkkkk"] + ["wwwwwwww"] * 7; l = ["kwwwwwww"] * 8; c = ["wwwwwwww"] * 8
    nine = [tl, t, hflip(tl), l, c, hflip(l), vflip(tl), vflip(t), vflip(hflip(tl))]
    frames = b"".join(f(r) for r in nine) + bytes(14 * 32)
    pal = [A.rgb15(A.BG[c_]) for c_ in A.BG_ORDER]
    text_pal = [0] * 16                       # (the game's layout: 1 ink, 8 shadow, 15 paper)
    text_pal[1], text_pal[8], text_pal[15] = A.rgb15("383838"), A.rgb15("C8C8C8"), A.rgb15("F8F8F8")
    return dict(font=bytes(glyphs), widths=bytes(widths), frames=frames, pals=[pal, text_pal], flags=0)


# ---------------------------------------------------------------- the owner's own ROM
# Where pret's source puts what we read, in each English revision (pokeruby built for each, byte-identical to
# the cartridges): Mossdeep City's Pokemon Centre 1F and 2F map headers, the object graphics table, the
# object palettes. Addresses only; everything else is followed from there in the owner's ROM.
ROM_TABLES = {
    ("AXVE", 0): (0x08306814, 0x08306830, 0x0836DC58, 0x0837377C),
    ("AXVE", 1): (0x0830682C, 0x08306848, 0x0836DC70, 0x08373794),
    ("AXVE", 2): (0x0830682C, 0x08306848, 0x0836DC70, 0x08373794),
    ("AXPE", 0): (0x083067A4, 0x083067C0, 0x0836DBE8, 0x0837370C),
    ("AXPE", 1): (0x083067BC, 0x083067D8, 0x0836DC00, 0x08373724),
    ("AXPE", 2): (0x083067BC, 0x083067D8, 0x0836DC00, 0x08373724),
}
# The storm: downstairs, the map's own visitors give way to ours, sheltering from it (pokeruby
# include/constants/event_objects.h: the object graphics). (x, y, graphics, which lines in lobby.c's chat(),
# facing: 0 down, 1 up, 2 left, 3 right). Upstairs, the map's own visitor gets lines 6.
GFX_SAILOR, GFX_SCIENTIST, GFX_OLD_MAN, GFX_GIRL, GFX_WOMAN, GFX_FISHERMAN, GFX_WINGULL = 49, 46, 21, 8, 20, 50, 211
STORM_VISITORS = [(13, 5, GFX_SAILOR, 0, 2), (3, 4, GFX_SCIENTIST, 1, 3), (9, 7, GFX_OLD_MAN, 2, 1),
                  (2, 7, GFX_GIRL, 3, 1), (10, 4, GFX_WOMAN, 4, 2), (4, 8, GFX_FISHERMAN, 5, 1),
                  (12, 5, GFX_WINGULL, 7, 3)]     # (the sailor's WINGULL, GALE, sheltering by him)
GFX_BRENDAN, GFX_MAY, GFX_NURSE, GFX_TEALA = 0, 89, 58, 85
# the game data for menus and the summary: gMonIconTable, gMonIconPaletteIndices, gMonIconPalettes, gSpeciesNames,
# gMoveNames, gItems, gAbilityNames, gBaseStats, gNatureNames, gMonFrontPicTable, gMonPaletteTable, gBattleMoves
DATA_TABLES = {
    ("AXVE", 0): (0x083BBD20, 0x083BC400, 0x08E966D8, 0x081F716C, 0x081F8320, 0x083C5564, 0x081FA248, 0x081FEC18, 0x083C1004, 0x081E8354, 0x081EA5B4, 0x081FB12C),
    ("AXVE", 1): (0x083BBD3C, 0x083BC41C, 0x08E966D8, 0x081F7184, 0x081F8338, 0x083C5580, 0x081FA260, 0x081FEC30, 0x083C1020, 0x081E836C, 0x081EA5CC, 0x081FB144),
    ("AXVE", 2): (0x083BBD3C, 0x083BC41C, 0x08E966D8, 0x081F7184, 0x081F8338, 0x083C5580, 0x081FA260, 0x081FEC30, 0x083C1020, 0x081E836C, 0x081EA5CC, 0x081FB144),
    ("AXPE", 0): (0x083BBD78, 0x083BC458, 0x08E966D8, 0x081F70FC, 0x081F82B0, 0x083C55BC, 0x081FA1D8, 0x081FEBA8, 0x083C105C, 0x081E82E4, 0x081EA544, 0x081FB0BC),
    ("AXPE", 1): (0x083BBD98, 0x083BC478, 0x08E966D8, 0x081F7114, 0x081F82C8, 0x083C55DC, 0x081FA1F0, 0x081FEBC0, 0x083C107C, 0x081E82FC, 0x081EA55C, 0x081FB0D4),
    ("AXPE", 2): (0x083BBD98, 0x083BC478, 0x08E966D8, 0x081F7114, 0x081F82C8, 0x083C55DC, 0x081FA1F0, 0x081FEBC0, 0x083C107C, 0x081E82FC, 0x081EA55C, 0x081FB0D4),
}
N_SPECIES, N_MOVES, N_ITEMS, N_ABILITIES = 412, 355, 349, 78
# battle text: gBattleStringsTable (from string id 12; 369 of them) and gTypeNames; the stats' names
# (gUnknown_08400F58) sit 0x34 bytes before the table in every revision
BATTLE_TABLES = {
    ("AXVE", 0): (0x08400F8C, 0x081F9870), ("AXVE", 1): (0x08400FA8, 0x081F9888), ("AXVE", 2): (0x08400FA8, 0x081F9888),
    ("AXPE", 0): (0x08400FE4, 0x081F9800), ("AXPE", 1): (0x08401004, 0x081F9818), ("AXPE", 2): (0x08401004, 0x081F9818),
}


# The game's own words that the lobby shows (the nurse, the Cable Club, menus, the PC, the battle menu):
# where each is in every English revision (nm on pokeruby's builds). GAME_TEXT, in lobby.c's T_ order: (name,
# strings after it): 1 is the one that follows (some have no label of their own).
TEXT_NAMES = ['gText_NurseJoy_Welcome', 'gText_NurseJoy_OkayIllTakeYourPokemon', 'gText_NurseJoy_ThankYouForWaiting', 'gText_NurseJoy_WeHopeToSeeYouAgain', 'OldaleTown_PokemonCenter_2F_Text_1A4510', 'OldaleTown_PokemonCenter_2F_Text_1A457E', 'OldaleTown_PokemonCenter_2F_Text_1A45FE', 'OldaleTown_PokemonCenter_2F_Text_1A490C', 'OldaleTown_PokemonCenter_2F_Text_1A4A22', 'OldaleTown_PokemonCenter_2F_Text_1A4B59', 'OldaleTown_PokemonCenter_2F_Text_1A4A85', 'OldaleTown_PokemonCenter_2F_Text_1A48A3', 'OldaleTown_PokemonCenter_2F_Text_1A486A', 'OtherText_Yes', 'OtherText_No', 'SystemText_Pokemon', 'SystemText_Exit', 'OtherText_ChoosePoke', 'OtherText_DoWhat', 'OtherText_Summary', 'OtherText_Switch2', 'gOtherText_CancelNoTerminator', 'Text_WhichPCShouldBeAccessed', 'PCText_WithdrawPoke', 'PCText_DepositPoke', 'PCText_SeeYa', 'PCText_MovePokeToParty', 'PCText_StorePokeInBox', 'PCText_ReturnToPrevMenu', 'gPCText_OnlyOne', 'gPCText_PartyFull2', 'PCText_BoxIsFull', 'PCText_WhatYouDo', 'BattleText_PlayerMenu', 'BattleText_MenuOptions', 'BattleText_PP', 'gOtherText_Type2', 'PCText_LastPoke']
TEXT_ADDRS = {
    ('AXVE', 0): (0x081A0A7D, 0x081A1245, 0x081A0B14, 0x081A0AFA, 0x081A4510, 0x081A457E, 0x081A45FE, 0x081A490C, 0x081A4A22, 0x081A4B59, 0x081A4A85, 0x081A48A3, 0x081A486A, 0x084102E6, 0x084102EA, 0x0842C47A, 0x0842C49D, 0x0840F619, 0x0840F67C, 0x0840EF4B, 0x0840EF44, 0x0840E645, 0x081A0A01, 0x08410B46, 0x08410B57, 0x08410B74, 0x08410B7C, 0x08410BA8, 0x08410BFF, 0x08410C1C, 0x08410C40, 0x08410912, 0x08410880, 0x08400CBB, 0x08400CF3, 0x08400D38, 0x0840F7F3, 0x08410966),
    ('AXVE', 1): (0x081A0A9D, 0x081A1265, 0x081A0B34, 0x081A0B1A, 0x081A4530, 0x081A459E, 0x081A461E, 0x081A492C, 0x081A4A42, 0x081A4B79, 0x081A4AA5, 0x081A48C3, 0x081A488A, 0x084102FD, 0x08410301, 0x0842C48E, 0x0842C4B1, 0x0840F630, 0x0840F693, 0x0840EF67, 0x0840EF60, 0x0840E661, 0x081A0A21, 0x08410B5D, 0x08410B6E, 0x08410B8B, 0x08410B93, 0x08410BBF, 0x08410C16, 0x08410C33, 0x08410C57, 0x08410929, 0x08410897, 0x08400CD7, 0x08400D0F, 0x08400D54, 0x0840F80A, 0x0841097D),
    ('AXVE', 2): (0x081A0A9D, 0x081A1265, 0x081A0B34, 0x081A0B1A, 0x081A4530, 0x081A459E, 0x081A461E, 0x081A492C, 0x081A4A42, 0x081A4B79, 0x081A4AA5, 0x081A48C3, 0x081A488A, 0x084102FD, 0x08410301, 0x0842C48E, 0x0842C4B1, 0x0840F630, 0x0840F693, 0x0840EF67, 0x0840EF60, 0x0840E661, 0x081A0A21, 0x08410B5D, 0x08410B6E, 0x08410B8B, 0x08410B93, 0x08410BBF, 0x08410C16, 0x08410C33, 0x08410C57, 0x08410929, 0x08410897, 0x08400CD7, 0x08400D0F, 0x08400D54, 0x0840F80A, 0x0841097D),
    ('AXPE', 0): (0x081A0A0D, 0x081A11D5, 0x081A0AA4, 0x081A0A8A, 0x081A44A0, 0x081A450E, 0x081A458E, 0x081A489C, 0x081A49B2, 0x081A4AE9, 0x081A4A15, 0x081A4833, 0x081A47FA, 0x08410342, 0x08410346, 0x0842C4D6, 0x0842C4F9, 0x0840F675, 0x0840F6D8, 0x0840EFA7, 0x0840EFA0, 0x0840E6A0, 0x081A0991, 0x08410BA2, 0x08410BB3, 0x08410BD0, 0x08410BD8, 0x08410C04, 0x08410C5B, 0x08410C78, 0x08410C9C, 0x0841096E, 0x084108DC, 0x08400D13, 0x08400D4B, 0x08400D90, 0x0840F84F, 0x084109C2),
    ('AXPE', 1): (0x081A0A2D, 0x081A11F5, 0x081A0AC4, 0x081A0AAA, 0x081A44C0, 0x081A452E, 0x081A45AE, 0x081A48BC, 0x081A49D2, 0x081A4B09, 0x081A4A35, 0x081A4853, 0x081A481A, 0x0841035D, 0x08410361, 0x0842C4EE, 0x0842C511, 0x0840F690, 0x0840F6F3, 0x0840EFC7, 0x0840EFC0, 0x0840E6C0, 0x081A09B1, 0x08410BBD, 0x08410BCE, 0x08410BEB, 0x08410BF3, 0x08410C1F, 0x08410C76, 0x08410C93, 0x08410CB7, 0x08410989, 0x084108F7, 0x08400D33, 0x08400D6B, 0x08400DB0, 0x0840F86A, 0x084109DD),
    ('AXPE', 2): (0x081A0A2D, 0x081A11F5, 0x081A0AC4, 0x081A0AAA, 0x081A44C0, 0x081A452E, 0x081A45AE, 0x081A48BC, 0x081A49D2, 0x081A4B09, 0x081A4A35, 0x081A4853, 0x081A481A, 0x0841035D, 0x08410361, 0x0842C4EE, 0x0842C511, 0x0840F690, 0x0840F6F3, 0x0840EFC7, 0x0840EFC0, 0x0840E6C0, 0x081A09B1, 0x08410BBD, 0x08410BCE, 0x08410BEB, 0x08410BF3, 0x08410C1F, 0x08410C76, 0x08410C93, 0x08410CB7, 0x08410989, 0x084108F7, 0x08400D33, 0x08400D6B, 0x08400DB0, 0x0840F86A, 0x084109DD),
}
GAME_TEXT = [("gText_NurseJoy_Welcome", 0), ("gText_NurseJoy_OkayIllTakeYourPokemon", 0),
             ("gText_NurseJoy_ThankYouForWaiting", 0), ("gText_NurseJoy_WeHopeToSeeYouAgain", 0),
             ("OldaleTown_PokemonCenter_2F_Text_1A4510", 0), ("OldaleTown_PokemonCenter_2F_Text_1A457E", 0),
             ("OldaleTown_PokemonCenter_2F_Text_1A45FE", 0), ("OldaleTown_PokemonCenter_2F_Text_1A490C", 0),
             ("OldaleTown_PokemonCenter_2F_Text_1A4A22", 0), ("OldaleTown_PokemonCenter_2F_Text_1A4B59", 0),
             ("OldaleTown_PokemonCenter_2F_Text_1A4A85", 0), ("OldaleTown_PokemonCenter_2F_Text_1A48A3", 0),
             ("OldaleTown_PokemonCenter_2F_Text_1A486A", 0), ("OtherText_Yes", 0), ("OtherText_No", 0),
             ("SystemText_Pokemon", 0), ("SystemText_Exit", 0), ("OtherText_ChoosePoke", 0), ("OtherText_DoWhat", 0),
             ("OtherText_Summary", 0), ("OtherText_Switch2", 0), ("gOtherText_CancelNoTerminator", 0),
             ("Text_WhichPCShouldBeAccessed", 1), ("Text_WhichPCShouldBeAccessed", 2), ("PCText_WithdrawPoke", 0),
             ("PCText_DepositPoke", 0), ("PCText_SeeYa", 0), ("PCText_MovePokeToParty", 0), ("PCText_StorePokeInBox", 0),
             ("PCText_ReturnToPrevMenu", 0), ("gPCText_OnlyOne", 0), ("gPCText_PartyFull2", 0), ("PCText_BoxIsFull", 0),
             ("PCText_WhatYouDo", 0), ("BattleText_PlayerMenu", -0x13),   # (BattleText_OtherMenu, just before: "What should ... do?", as a link battle asks)
             ("BattleText_MenuOptions", 0), ("BattleText_PP", 0),
             ("gOtherText_Type2", 0), ("PCText_LastPoke", 0)]


# The game's own screens (the party menu, the battle's text box and background, its health boxes, the
# summary): where each picture, tilemap, palette and box layout is, in every English revision.
SCREEN_NAMES = ['gPartyMenuMisc_Gfx', 'gPartyMenuMisc_Pal', 'gPartyMenuMisc_Tilemap', 'gPartyMenuHpBar_Gfx', 'gUnknown_083769D8', 'gUnknown_08376A25', 'gUnknown_08376A5E', 'gBattleTextboxTiles', 'gBattleTextboxTilemap', 'gBattleTextboxPalette', 'gBattleEnvironmentTiles_Building', 'gBattleEnvironmentTilemap_Building', 'gBattleEnvironmentPalette_BattleTower', 'gBattleWindowLargeGfx', 'gBattleWindowSmallGfx', 'gUnknown_08D1212C', 'gUnknown_08D1214C', 'gPartyMenuOrderText_Gfx', 'gStatusGfx_Icons', 'gStatusPal_Icons']
SCREEN_ADDRS = {
    ('AXVE', 0): (0x08E71354, 0x08E716A0, 0x08E71788, 0x08E71894, 0x083769D8, 0x08376A25, 0x08376A5E, 0x08D00000, 0x08D00524, 0x08D004E0, 0x08E62514, 0x08E62AFC, 0x08E62AC0, 0x08D1F52C, 0x08D1F7E0, 0x08D1212C, 0x08D1214C, 0x08E71934, 0x08E72860, 0x08E72A50),
    ('AXVE', 1): (0x08E71354, 0x08E716A0, 0x08E71788, 0x08E71894, 0x083769F0, 0x08376A3D, 0x08376A76, 0x08D00000, 0x08D00524, 0x08D004E0, 0x08E62514, 0x08E62AFC, 0x08E62AC0, 0x08D1F52C, 0x08D1F7E0, 0x08D1212C, 0x08D1214C, 0x08E71934, 0x08E72860, 0x08E72A50),
    ('AXVE', 2): (0x08E71354, 0x08E716A0, 0x08E71788, 0x08E71894, 0x083769F0, 0x08376A3D, 0x08376A76, 0x08D00000, 0x08D00524, 0x08D004E0, 0x08E62514, 0x08E62AFC, 0x08E62AC0, 0x08D1F52C, 0x08D1F7E0, 0x08D1212C, 0x08D1214C, 0x08E71934, 0x08E72860, 0x08E72A50),
    ('AXPE', 0): (0x08E71354, 0x08E716A0, 0x08E71788, 0x08E71894, 0x08376968, 0x083769B5, 0x083769EE, 0x08D00000, 0x08D00524, 0x08D004E0, 0x08E62514, 0x08E62AFC, 0x08E62AC0, 0x08D1F52C, 0x08D1F7E0, 0x08D1212C, 0x08D1214C, 0x08E71934, 0x08E72860, 0x08E72A50),
    ('AXPE', 1): (0x08E71354, 0x08E716A0, 0x08E71788, 0x08E71894, 0x08376980, 0x083769CD, 0x08376A06, 0x08D00000, 0x08D00524, 0x08D004E0, 0x08E62514, 0x08E62AFC, 0x08E62AC0, 0x08D1F52C, 0x08D1F7E0, 0x08D1212C, 0x08D1214C, 0x08E71934, 0x08E72860, 0x08E72A50),
    ('AXPE', 2): (0x08E71354, 0x08E716A0, 0x08E71788, 0x08E71894, 0x08376980, 0x083769CD, 0x08376A06, 0x08D00000, 0x08D00524, 0x08D004E0, 0x08E62514, 0x08E62AFC, 0x08E62AC0, 0x08D1F52C, 0x08D1F7E0, 0x08D1212C, 0x08D1214C, 0x08E71934, 0x08E72860, 0x08E72A50),
}
# (the box layouts are plain bytes in the ROM, and the two health box palettes plain colours; the rest is
# LZ77 there. Here each is unpacked, then packed again, all alike, with DEFLATE: lobby.c unpacks one into
# its 8 KB buffer and copies it into VRAM. Every one is 8 KB or less)
SCREEN_RAW = {"gUnknown_083769D8": 77, "gUnknown_08376A25": 57, "gUnknown_08376A5E": 57, "gBattleTextboxTilemap": 0x1000,
              "gUnknown_08D1212C": 32, "gUnknown_08D1214C": 32}


# The storm's words (lobby.c ts(): the visitors' first, 3 * who + stage, then lobby.c's ST_ order). In the
# lobby's text: '\n' a new line, '\f' a new box, '@' an e with an accent
STORY_TEXT = [
    "No boats are leaving MOSSDEEP until\nthe sea calms down. Not one!",
    "Lights out, and the wind howling...\nGALE hates storms, poor thing.",
    "The wind's dropping. The ferry might\nsail tonight after all!",
    "The SPACE CENTER called off today's\nlaunch. Winds like these...!",
    "The power's out across the island!\nThe SPACE CENTER is on its backup.",
    "The pressure's rising. Good! The\nlaunch is only put off, not lost.",
    "I've lived on MOSSDEEP all my life,\nbut I've never seen rain like this.",
    "When I was a boy, they said storms\nlike this rose from the deep sea.",
    "Hear that? The rain's easing. The old\nlegends can sleep a while longer.",
    "The thunder's so loud! I'm staying\nright here, next to the NURSE.",
    "It's so dark! I'm not moving an inch\nuntil the lights come back on!",
    "Is it over? The thunder sounds\nmuch further away now.",
    "The NURSE says no one leaves until\nthe storm passes. Let's trade!",
    "The CABLE CLUB still works in the\ndark. Fancy a trade while we wait?",
    "Nearly over! One more trade before\nthe doors open?",
    "My boat's tied up down at the pier.\nI hope the waves don't take it...",
    "Listen to those waves hit the pier.\nI hope my boat's still tied up...",
    "The sea's settling down, I reckon.\nMy boat'll be fine.",
    "Everyone's waiting out the storm in\nthe CABLE CLUB. Why not battle?",
    "The lights went out right in the\nmiddle of my battle! I still won.",
    "The storm's moving off. One last\nbattle before it's gone?",
    "GALE: Pihyoo...\nShe's huddled against the sailor.",
    "GALE: Pihyo...\nShe's tucked her head under a wing.",
    "GALE: Pihyoo!\nShe's ruffling her feathers dry.",
    "GALE looks happier with you already.\nI'll take good care of your ",   # SAILOR_HAPPY
    "GALE gets so scared in storms.\fWould you take her somewhere calmer?\nI'd swap her for one of yours.",   # SAILOR_OFFER
    "I understand. GALE and I will\nwait it out together.",   # SAILOR_NO
    "You traded your ",   # TRADED
    " for GALE!",   # FOR_GALE
    "Look after GALE for me. She's braver\nthan she looks, once the sun's out.",   # SAILOR_AFTER
    "My glasses! Bless you, young one.\nNow, the ferry timetable says...",   # GLASSES_THANKS
    "...DELAYED. Well, I could have\ntold you that without my glasses!",   # GLASSES_DELAYED
    "Oh dear, I've put my glasses down\nsomewhere. I can't read a thing.",   # GLASSES_LOST
    "Was that a ",   # WAS_THAT
    " you sent off?\nI hope it likes its new home!",   # SENT_OFF
    "I heard a rumble upstairs. Thunder,\nor was that your battle?",   # HEARD_BATTLE
    "Mixing records? Maybe someone's\nSECRET BASE has a drier roof!",   # MIXED
    "CRACK! Lightning struck nearby,\nand all the lights went out!",   # CUT
    "The lights flicker back on!\nThe thunder is further away now.",   # LIGHTS_BACK
    "The rain has stopped. The storm\nhas passed over MOSSDEEP!",   # PASSED
    "There's a pair of glasses in the\nplant pot! Someone must have lost them.",   # GLASSES_FOUND
    "The storm has passed. The ferry will\nrun again soon, they say.",   # NURSE_PASSED
    "The PC won't turn on.\nThe power's out!",   # PC_OUT
    "The rain has stopped, but the doors stay\nshut until the harbor is cleared.",   # DOORS_AFTER
    "Which POK@MON will you give?",   # WHICH_GIVE
    "GALE's still a little jumpy. Walk\nwith her a while and she'll settle.",   # GALE_SETTLING
    "GALE looks so much calmer now!\nWould you like to swap back?",   # GALE_CALM
    "Where's GALE? Bring her along,\nand we can swap back.",   # NO_GALE
    "Fair enough! GALE's in good hands.",   # KEEP_GALE
    "You swapped GALE back for\nyour ",   # SWAPPED_BACK
    "GALE: Pihyoo!\nShe's glad to be home with ISAAC.",   # GALE_HOME
]


def gale():
    """The sailor's WINGULL, nicknamed GALE, for the trade he offers during the storm: made here, not read
    from any game (Lv 20, met at Mossdeep, a POKe BALL, OT ISAAC; its party fields worked out as the game
    does, duo_events.pk3_party_form)."""
    import duo_events as E
    text = lambda t, n: bytes(0xBB + ord(c) - 65 for c in t).ljust(n, b"\xff")
    pid, tid, sid = 0x5A1C0E27, 51309, 22717
    g = struct.pack("<HHIBBH", 309, 0, E.pk3_exp_for_level(0, 20), 0, 70, 0)          # WINGULL; exp; friendship
    a = struct.pack("<4H4B", 45, 55, 48, 0, 40, 25, 20, 0)                              # GROWL, WATER GUN, SUPERSONIC
    e = bytes(12)
    ivs = 18 | 22 << 5 | 15 << 10 | 25 << 15 | 20 << 20 | 17 << 25
    m = struct.pack("<BBHII", 0, 13, 20 | 2 << 7 | 4 << 11, ivs, 0)                     # MOSSDEEP, Lv 20, RUBY, POKe BALL
    blocks = g + a + e + m
    head = struct.pack("<II", pid, tid | sid << 16) + text("GALE", 10) + bytes([2, 0x02]) + text("ISAAC", 7) + b"\x00"
    head += struct.pack("<HH", sum(struct.unpack("<24H", blocks)) & 0xFFFF, 0)
    pk3 = head + blocks
    assert len(pk3) == 80
    return E.pk3_party_form(pk3)


def chunked(tiles):
    """Tiles in 8 KB chunks, each raw DEFLATE: a count, then an offset (from the table) each, then the chunks."""
    chunks = [deflate(tiles[k:k + 8192]) for k in range(0, len(tiles), 8192)]
    out = bytearray(struct.pack("<I", len(chunks)))
    at = 4 + 4 * len(chunks)
    for c in chunks:
        out += struct.pack("<I", at); at += len(c)
    return bytes(out) + b"".join(chunks)


def deflate(data):
    """Raw DEFLATE, as small as we can: zopfli if it's installed (pip install zopfli), else zlib at 9."""
    try:
        import zopfli.zopfli as Z
        return Z.compress(bytes(data), numiterations=15, gzip_mode=0)[2:-4]
    except ImportError:
        import zlib
        c = zlib.compressobj(9, zlib.DEFLATED, -15, 9)
        return c.compress(bytes(data)) + c.flush()


def icon_rows(tiles):
    """An icon's first frame (4 x 4 tiles of 8 x 8, 4bpp) as 32 rows of 32 pixels, a byte each."""
    out = bytearray(1024)
    for t in range(16):
        for y in range(8):
            for x in range(8):
                b = tiles[32 * t + 4 * y + (x >> 1)]
                out[((t >> 2) * 8 + y) * 32 + (t & 3) * 8 + x] = (b >> (4 * (x & 1))) & 15
    return bytes(out)


def screens(rom, code, rev):
    out = []
    for name, at in zip(SCREEN_NAMES, SCREEN_ADDRS[(code, rev)]):
        o = at - 0x08000000
        raw = rom[o:o + SCREEN_RAW[name]] if name in SCREEN_RAW else lz77(rom, o)
        assert len(raw) <= 8192
        out.append(deflate(raw + bytes(-len(raw) % 4)))
    return out


# The small font (pokeruby text.c: sFonts[] Latin font 4, type 1): gFont4LatinGlyphs, sFont4Widths, and
# sFontType1Map (each glyph's upper and lower 8 x 8 tile)
SMALL_FONT = {
    ("AXVE", 0): (0x08EA6BC4, 0x081E63BA, 0x081E5FF0), ("AXVE", 1): (0x08EA6BC4, 0x081E63D2, 0x081E6008),
    ("AXVE", 2): (0x08EA6BC4, 0x081E63D2, 0x081E6008), ("AXPE", 0): (0x08EA6D70, 0x081E634A, 0x081E5F80),
    ("AXPE", 1): (0x08EA6D70, 0x081E6362, 0x081E5F98), ("AXPE", 2): (0x08EA6D70, 0x081E6362, 0x081E5F98),
}


# The battle screen (battle_interface.c, battle_gfx_sfx_util.c): gHealthboxElementsGfxTable,
# gBattleInterfaceStatusIcons_DynPal, gBattleWindowSmall2Gfx, gBattleWindowSmall3Gfx, gMonBackPicTable,
# gMonBackPicCoords, gMonFrontPicCoords, gEnemyMonElevation (nm on pokeruby's builds)
BATTLE_ADDRS = {
    ('AXVE', 0): (0x08D1216C, 0x08E903F8, 0x08D1F96C, 0x08D1FB04, 0x081E97F4, 0x081E9114, 0x081E7C74, 0x081ECB14),
    ('AXVE', 1): (0x08D1216C, 0x08E903F8, 0x08D1F96C, 0x08D1FB04, 0x081E980C, 0x081E912C, 0x081E7C8C, 0x081ECB2C),
    ('AXVE', 2): (0x08D1216C, 0x08E903F8, 0x08D1F96C, 0x08D1FB04, 0x081E980C, 0x081E912C, 0x081E7C8C, 0x081ECB2C),
    ('AXPE', 0): (0x08D1216C, 0x08E903F8, 0x08D1F96C, 0x08D1FB04, 0x081E9784, 0x081E90A4, 0x081E7C04, 0x081ECAA4),
    ('AXPE', 1): (0x08D1216C, 0x08E903F8, 0x08D1F96C, 0x08D1FB04, 0x081E979C, 0x081E90BC, 0x081E7C1C, 0x081ECABC),
    ('AXPE', 2): (0x08D1216C, 0x08E903F8, 0x08D1F96C, 0x08D1FB04, 0x081E979C, 0x081E90BC, 0x081E7C1C, 0x081ECABC),
}


def battle_data(rom, code, rev, team_species, pal_t):
    """The battle screen's parts, and the team's back pictures (with their palettes: normal or shiny)."""
    import duo_rom
    elem, dynpal, small2, small3, back_t, back_c, front_c, elev = (a - 0x08000000 for a in BATTLE_ADDRS[(code, rev)])
    u32 = lambda o: struct.unpack_from("<I", rom, o)[0]
    backs = []
    for sp, shiny in sorted(set(team_species)):
        a = u32(back_t + 8 * sp) - 0x08000000
        lz = rom[a:a + duo_rom.lz77_length(rom[a:])]
        pal_lz = u32(pal_t - 0x08000000 + 8 * sp + (0xDC0 if shiny else 0)) - 0x08000000
        pal = list(struct.unpack_from("<16H", lz77(rom, pal_lz), 0))
        backs.append((sp, int(shiny), rom[back_c + 4 * sp + 1], bytes(lz), pal))
    return dict(elements=rom[elem:elem + 65 * 32], status_pal=rom[dynpal:dynpal + 16],   # (the parts it uses: 0-64)
                front_y=bytes(rom[front_c + 4 * i + 1] for i in range(440)), elevation=rom[elev:elev + 440],
                small2=deflate(lz77(rom, small2)), small3=deflate(lz77(rom, small3)), backs=backs)


DOWN_ARROW = {("AXVE", 0): 0x081E5EF0, ("AXVE", 1): 0x081E5F08, ("AXVE", 2): 0x081E5F08,
              ("AXPE", 0): 0x081E5E80, ("AXPE", 1): 0x081E5E98, ("AXPE", 2): 0x081E5E98}


def small_font(rom, code, rev):
    """The small font in the lobby's glyph form (8 x 16, 2 bits a pixel: 1 ink, 2 shadow), and its widths."""
    glyphs_at, widths_at, map_at = (a - 0x08000000 for a in SMALL_FONT[(code, rev)])
    out, widths = bytearray(256 * 32), bytearray(b"\x06" * 256)
    for g in range(247):
        for half in (0, 1):
            tile = rom[map_at + 2 * g + half]
            src = rom[glyphs_at + 32 * tile:][:32]
            for y in range(8):
                row4 = struct.unpack_from("<I", src, 4 * y)[0]; row = 0
                for x in range(8):
                    v = (row4 >> (4 * x)) & 15
                    row |= (1 if v == 15 else 2 if v == 14 else 0) << (2 * x)
                struct.pack_into("<H", out, g * 32 + 2 * (8 * half + y), row)
        widths[g] = rom[widths_at + rom[map_at + 2 * g + 1]]
    return bytes(out), bytes(widths)


def game_texts(rom, code, rev):
    addrs = dict(zip(TEXT_NAMES, TEXT_ADDRS[(code, rev)]))
    addrs.update(zip(SUMMARY_NAMES, SUMMARY_ADDRS[(code, rev)]))
    addrs.update(zip(("gPCText_SomeonesPC", "gPCText_LogOff"), PC_ADDRS[(code, rev)]))
    addrs.update(zip(("OldaleTown_PokemonCenter_2F_Text_1A4696", "OldaleTown_PokemonCenter_2F_Text_1A4826"), COLO_INFO[(code, rev)]))
    out = []
    for name, after in GAME_TEXT:
        if name.startswith("*"):                     # (from a table of pointers: the after-th)
            o = struct.unpack_from("<I", rom, addrs[name[1:]] - 0x08000000 + 4 * after)[0] - 0x08000000
        else:
            o = addrs[name] - 0x08000000
            if after < 0:                            # (a string with no label of its own, just before)
                o += after; after = 0
            for _ in range(after):
                o = rom.index(b"\xff", o) + 1
        out.append(rom[o:rom.index(b"\xff", o) + 1])
    return out


# The summary screen (pokemon_summary_screen.c), its pictures, tables and words: where they are in every
# English revision (nm on pokeruby's builds)
SUMMARY_NAMES = ['gUnknown_08E73508', 'gUnknown_08E74E88', 'gStatusScreen_Tilemap', 'gUnknown_08E73E88', 'gUnknown_08E74688', 'gStatusScreen_Gfx', 'gStatusScreen_Pal', 'gMoveTypes_Gfx', 'gMoveTypes_Pal', 'sBallSpriteSheets', 'sBallSpritePalettes', 'gSummaryScreenTextTiles', 'sSummaryScreenButtonTiles', 'sSummaryScreenTextColors', 'sMoveTypeToOamPaletteNum', 'gUnknownPalette_81E6692', 'gFontDefaultPalette', 'gExperienceTables', 'gAbilityDescriptions', 'gRegionMapEntries', 'gContestMoves', 'sPageHeaderTexts', 'gOtherText_Type2', 'gOtherText_OriginalTrainer', 'gOtherText_ExpPoints', 'gOtherText_NextLv', 'gOtherText_Terminator18', 'gOtherText_HP', 'gOtherText_Attack', 'gOtherText_Defense', 'gOtherText_SpAtk', 'gOtherText_SpDef', 'gOtherText_Speed', 'gOtherText_None', 'gOtherText_Ribbons00', 'gOtherText_Terminator4', 'gOtherText_Nature', 'gOtherText_Met', 'gOtherText_Met2', 'gOtherText_ObtainedInTrade', 'gOtherText_FatefulEncounter', 'gOtherText_Egg2', 'gOtherText_MaleSymbol2', 'gOtherText_FemaleSymbol2', 'gOtherText_Comma', 'gOtherText_OneDash', 'gOtherText_TwoDashes', 'gOtherText_Hideout', 'gOtherText_Ferry', 'gOtherText_SecretBase']
SUMMARY_ADDRS = {
    ('AXVE', 0): (0x08E73508, 0x08E74E88, 0x08E73D08, 0x08E73E88, 0x08E74688, 0x08E72A78, 0x08E73468, 0x08E71D10, 0x08E726E4, 0x0820A92C, 0x0820A98C, 0x083C133C, 0x083C147C, 0x083C15BC, 0x083C11D8, 0x081E6692, 0x081E66B2, 0x081FDF78, 0x081FA110, 0x083E73C4, 0x083CF594, 0x083C1068, 0x0840F7F3, 0x0840F7EF, 0x0840F81A, 0x0840F826, 0x0840F7EE, 0x0840F7EB, 0x0840F7C6, 0x0840F7CD, 0x0840F7D5, 0x0840F7DD, 0x0840F7E5, 0x0840E66F, 0x0840F82F, 0x0842D0E6, 0x0842D0E7, 0x0842D0F3, 0x0842D12B, 0x0842D103, 0x0842D118, 0x0842D0FB, 0x0840E689, 0x0840E68B, 0x0842D0F1, 0x0840E680, 0x0840E682, 0x084117DB, 0x084117C9, 0x084117CF),
    ('AXVE', 1): (0x08E73508, 0x08E74E88, 0x08E73D08, 0x08E73E88, 0x08E74688, 0x08E72A78, 0x08E73468, 0x08E71D10, 0x08E726E4, 0x0820A944, 0x0820A9A4, 0x083C1358, 0x083C1498, 0x083C15D8, 0x083C11F4, 0x081E66AA, 0x081E66CA, 0x081FDF90, 0x081FA128, 0x083E73E0, 0x083CF5B0, 0x083C1084, 0x0840F80A, 0x0840F806, 0x0840F831, 0x0840F83D, 0x0840F805, 0x0840F802, 0x0840F7DD, 0x0840F7E4, 0x0840F7EC, 0x0840F7F4, 0x0840F7FC, 0x0840E68B, 0x0840F846, 0x0842D0FA, 0x0842D0FB, 0x0842D107, 0x0842D13F, 0x0842D117, 0x0842D12C, 0x0842D10F, 0x0840E6A5, 0x0840E6A7, 0x0842D105, 0x0840E69C, 0x0840E69E, 0x084117F2, 0x084117E0, 0x084117E6),
    ('AXVE', 2): (0x08E73508, 0x08E74E88, 0x08E73D08, 0x08E73E88, 0x08E74688, 0x08E72A78, 0x08E73468, 0x08E71D10, 0x08E726E4, 0x0820A944, 0x0820A9A4, 0x083C1358, 0x083C1498, 0x083C15D8, 0x083C11F4, 0x081E66AA, 0x081E66CA, 0x081FDF90, 0x081FA128, 0x083E73E0, 0x083CF5B0, 0x083C1084, 0x0840F80A, 0x0840F806, 0x0840F831, 0x0840F83D, 0x0840F805, 0x0840F802, 0x0840F7DD, 0x0840F7E4, 0x0840F7EC, 0x0840F7F4, 0x0840F7FC, 0x0840E68B, 0x0840F846, 0x0842D0FA, 0x0842D0FB, 0x0842D107, 0x0842D13F, 0x0842D117, 0x0842D12C, 0x0842D10F, 0x0840E6A5, 0x0840E6A7, 0x0842D105, 0x0840E69C, 0x0840E69E, 0x084117F2, 0x084117E0, 0x084117E6),
    ('AXPE', 0): (0x08E73508, 0x08E74E88, 0x08E73D08, 0x08E73E88, 0x08E74688, 0x08E72A78, 0x08E73468, 0x08E71D10, 0x08E726E4, 0x0820A8BC, 0x0820A91C, 0x083C1394, 0x083C14D4, 0x083C1614, 0x083C1230, 0x081E6622, 0x081E6642, 0x081FDF08, 0x081FA0A0, 0x083E741C, 0x083CF5EC, 0x083C10C0, 0x0840F84F, 0x0840F84B, 0x0840F876, 0x0840F882, 0x0840F84A, 0x0840F847, 0x0840F822, 0x0840F829, 0x0840F831, 0x0840F839, 0x0840F841, 0x0840E6CA, 0x0840F88B, 0x0842D142, 0x0842D143, 0x0842D14F, 0x0842D187, 0x0842D15F, 0x0842D174, 0x0842D157, 0x0840E6E4, 0x0840E6E6, 0x0842D14D, 0x0840E6DB, 0x0840E6DD, 0x08411837, 0x08411825, 0x0841182B),
    ('AXPE', 1): (0x08E73508, 0x08E74E88, 0x08E73D08, 0x08E73E88, 0x08E74688, 0x08E72A78, 0x08E73468, 0x08E71D10, 0x08E726E4, 0x0820A8D4, 0x0820A934, 0x083C13B4, 0x083C14F4, 0x083C1634, 0x083C1250, 0x081E663A, 0x081E665A, 0x081FDF20, 0x081FA0B8, 0x083E743C, 0x083CF60C, 0x083C10E0, 0x0840F86A, 0x0840F866, 0x0840F891, 0x0840F89D, 0x0840F865, 0x0840F862, 0x0840F83D, 0x0840F844, 0x0840F84C, 0x0840F854, 0x0840F85C, 0x0840E6EA, 0x0840F8A6, 0x0842D15A, 0x0842D15B, 0x0842D167, 0x0842D19F, 0x0842D177, 0x0842D18C, 0x0842D16F, 0x0840E704, 0x0840E706, 0x0842D165, 0x0840E6FB, 0x0840E6FD, 0x08411852, 0x08411840, 0x08411846),
    ('AXPE', 2): (0x08E73508, 0x08E74E88, 0x08E73D08, 0x08E73E88, 0x08E74688, 0x08E72A78, 0x08E73468, 0x08E71D10, 0x08E726E4, 0x0820A8D4, 0x0820A934, 0x083C13B4, 0x083C14F4, 0x083C1634, 0x083C1250, 0x081E663A, 0x081E665A, 0x081FDF20, 0x081FA0B8, 0x083E743C, 0x083CF60C, 0x083C10E0, 0x0840F86A, 0x0840F866, 0x0840F891, 0x0840F89D, 0x0840F865, 0x0840F862, 0x0840F83D, 0x0840F844, 0x0840F84C, 0x0840F854, 0x0840F85C, 0x0840E6EA, 0x0840F8A6, 0x0842D15A, 0x0842D15B, 0x0842D167, 0x0842D19F, 0x0842D177, 0x0842D18C, 0x0842D16F, 0x0840E704, 0x0840E706, 0x0842D165, 0x0840E6FB, 0x0840E6FD, 0x08411852, 0x08411840, 0x08411846),
}
HOENN_DEX = {("AXVE", 0): 0x081FC1E0, ("AXVE", 1): 0x081FC1F8, ("AXVE", 2): 0x081FC1F8,
             ("AXPE", 0): 0x081FC170, ("AXPE", 1): 0x081FC188, ("AXPE", 2): 0x081FC188}
SUMMARY_TEXT = ["gOtherText_Type2", "gOtherText_OriginalTrainer", "gOtherText_ExpPoints", "gOtherText_NextLv", "gOtherText_HP",
                "gOtherText_Attack", "gOtherText_Defense", "gOtherText_SpAtk", "gOtherText_SpDef", "gOtherText_Speed",
                "gOtherText_None", "gOtherText_Ribbons00", "gOtherText_Terminator4", "gOtherText_Nature", "gOtherText_Met",
                "gOtherText_Met2", "gOtherText_ObtainedInTrade", "gOtherText_FatefulEncounter", "gOtherText_Egg2",
                "gOtherText_MaleSymbol2", "gOtherText_FemaleSymbol2", "gOtherText_Comma", "gOtherText_OneDash",
                "gOtherText_TwoDashes", "gOtherText_Hideout", "gOtherText_Ferry", "gOtherText_SecretBase"]
PC_ADDRS = {("AXVE", 0): (0x08410753, 0x08410782), ("AXVE", 1): (0x0841076A, 0x08410799), ("AXVE", 2): (0x0841076A, 0x08410799),
            ("AXPE", 0): (0x084107AF, 0x084107DE), ("AXPE", 1): (0x084107CA, 0x084107F9), ("AXPE", 2): (0x084107CA, 0x084107F9)}
COLO_INFO = {("AXVE", 0): (0x081A4696, 0x081A4826), ("AXVE", 1): (0x081A46B6, 0x081A4846), ("AXVE", 2): (0x081A46B6, 0x081A4846),
             ("AXPE", 0): (0x081A4626, 0x081A47B6), ("AXPE", 1): (0x081A4646, 0x081A47D6), ("AXPE", 2): (0x081A4646, 0x081A47D6)}
GAME_TEXT += [(n, 0) for n in SUMMARY_TEXT] + [("*sPageHeaderTexts", k) for k in (1, 2, 3, 4, 6, 7)] + \
    [("Text_WhichPCShouldBeAccessed", -0x15),      # ("{PLAYER} booted up the PC.", data/text/pc.inc: just before)
     ("Text_WhichPCShouldBeAccessed", 0), ("gPCText_SomeonesPC", 0), ("gPCText_LogOff", 0),
     ("OldaleTown_PokemonCenter_2F_Text_1A4696", 0), ("OldaleTown_PokemonCenter_2F_Text_1A4826", 0)]
# (LoadPokemonSummaryScreenGraphics: three tilemaps are plain halfwords in the ROM, as are the text and button
# tiles; the rest is LZ77. The ball's picture and palette are found through their sprite sheet entries)
SUMMARY_SCREENS = [("gUnknown_08E73508", 0x800), ("gUnknown_08E74E88", 0), ("gStatusScreen_Tilemap", 0),
                   ("gUnknown_08E73E88", 0x800), ("gUnknown_08E74688", 0x800), ("gStatusScreen_Gfx", 0), ("gStatusScreen_Pal", 0),
                   ("gMoveTypes_Gfx", 0), ("gMoveTypes_Pal", 0), ("*sBallSpriteSheets", 0), ("*sBallSpritePalettes", 0),
                   ("gSummaryScreenTextTiles", 320), ("sSummaryScreenButtonTiles", 256)]


# the markings sprite (mon_markings.c gUnknown_083E4A14, 16 frames of 32 x 8) and its palette
MARKINGS = {("AXVE", 0): (0x083E4A14, 0x083C131C), ("AXVE", 1): (0x083E4A30, 0x083C1338), ("AXVE", 2): (0x083E4A30, 0x083C1338),
            ("AXPE", 0): (0x083E4A6C, 0x083C1374), ("AXPE", 1): (0x083E4A8C, 0x083C1394), ("AXPE", 2): (0x083E4A8C, 0x083C1394)}


def summary_data(rom, code, rev):
    a = dict(zip(SUMMARY_NAMES, SUMMARY_ADDRS[(code, rev)]))
    o = lambda x: x - 0x08000000
    u32 = lambda x: struct.unpack_from("<I", rom, o(x))[0]
    screens = []
    for name, raw_len in SUMMARY_SCREENS:
        at = u32(a[name[1:]]) if name.startswith("*") else a[name]
        raw = rom[o(at):o(at) + raw_len] if raw_len else lz77(rom, o(at))
        assert len(raw) <= 8192
        screens.append(deflate(raw + bytes(-len(raw) % 4)))
    for at, n in zip(MARKINGS[(code, rev)], (2048, 32)):
        screens.append(deflate(rom[o(at):o(at) + n]))
    tables = rom[o(a["sSummaryScreenTextColors"]):][:32] + rom[o(a["sMoveTypeToOamPaletteNum"]):][:23] + b"\0" \
        + rom[o(a["gUnknownPalette_81E6692"]):][:32] + rom[o(a["gFontDefaultPalette"]):][:32]
    abilities = [game_string(rom, u32(a["gAbilityDescriptions"] + 4 * i)) for i in range(N_ABILITIES)]
    places = [game_string(rom, u32(a["gRegionMapEntries"] + 8 * i + 4)) for i in range(88)]
    contest = bytes(rom[o(a["gContestMoves"]) + 8 * i + 1] & 7 for i in range(N_MOVES))
    hoenn = rom[o(HOENN_DEX[(code, rev)]):][:0x336]
    return screens, dict(hoenn=hoenn, tables=tables, exp=rom[o(a["gExperienceTables"]):][:0xCA0], abilities=abilities,
                         places=places, contest=contest)


def game_string(rom, at):
    o = at - 0x08000000
    e = rom.index(b"\xff", o)
    return rom[o:e + 1]


def rom_data(rom, code, rev, team_species):
    """Names, icons and the team's pictures (team_species: (species, shiny) pairs)."""
    import duo_events as E
    (icons_t, iconpi_t, iconpal_t, spn_t, mvn_t, items_t, abn_t, base_t, nat_t, front_t, pal_t, moves_t) = DATA_TABLES[(code, rev)]
    o = lambda a: a - 0x08000000
    u32 = lambda a: struct.unpack_from("<I", rom, o(a))[0]
    d = {}
    d["species"] = rom[o(spn_t):][:11 * N_SPECIES]
    d["moves"] = rom[o(mvn_t):][:13 * N_MOVES]
    d["items"] = b"".join(rom[o(items_t) + 44 * i:][:14] for i in range(N_ITEMS))
    d["abilities"] = rom[o(abn_t):][:13 * N_ABILITIES]
    d["species_abilities"] = b"".join(rom[o(base_t) + 28 * i + 22:][:2] for i in range(N_SPECIES))
    d["gender_ratio"] = bytes(rom[o(base_t) + 28 * i + 16] for i in range(N_SPECIES))
    d["small_font"], d["small_widths"] = small_font(rom, code, rev)
    d["down_arrow"] = rom[DOWN_ARROW[(code, rev)] - 0x08000000:][:256]
    d["move_pp"] = bytes(rom[o(moves_t) + 12 * i + 4] for i in range(N_MOVES))
    d["move_types"] = bytes(rom[o(moves_t) + 12 * i + 2] for i in range(N_MOVES))
    nat = b""
    for k in range(25):
        a = o(u32(nat_t + 4 * k)); n = rom[a:a + 8]
        nat += (n.split(b"\xff")[0] + b"\xff" * 8)[:8]
    d["natures"] = nat
    icons = [None]
    for sp in range(1, N_SPECIES):
        a = u32(icons_t + 4 * sp)
        icons.append(rom[o(a):][:512])                       # (the first of its two frames)
    d["icons"] = icons
    d["icon_pal_index"] = rom[o(iconpi_t):][:N_SPECIES]
    d["icon_pals"] = [list(struct.unpack_from("<16H", rom, o(iconpal_t) + 32 * k)) for k in range(3)]
    pics = []
    for sp, shiny in sorted(set(team_species)):
        a = u32(front_t + 8 * sp)
        import duo_rom
        lz = rom[o(a):][:duo_rom.lz77_length(rom[o(a):])]
        pal_lz = u32(pal_t + 8 * sp) if not shiny else u32(pal_t + 8 * sp + 0xDC0)   # (shiny: gMonShinyPaletteTable follows)
        pal = list(struct.unpack_from("<16H", lz77(rom, o(pal_lz)), 0))
        pics.append((sp, int(shiny), bytes(lz), pal))
    d["pictures"] = pics
    d["battle"] = battle_data(rom, code, rev, team_species, pal_t)
    d["icon2"] = [(sp, rom[o(u32(icons_t + 4 * sp)) + 512:][:512]) for sp in sorted({sp for sp, _ in team_species})]
    bs_t, types_t = BATTLE_TABLES[(code, rev)]
    strs = []
    for i in range(369):
        a = u32(bs_t + 4 * i)
        strs.append(game_string(rom, a) if 0x08000000 <= a < 0x09000000 else None)
    d["battle_strings"] = strs
    d["stat_names"] = [game_string(rom, u32(bs_t - 0x34 + 4 * k)) for k in range(8)]
    d["type_names"] = rom[o(types_t):][:7 * 18]
    d["game_text"] = game_texts(rom, code, rev)
    d["screens"] = screens(rom, code, rev)
    more, d["summary"] = summary_data(rom, code, rev)
    d["screens"] += more                              # (lobby.c S_SUM_... onwards)
    d["summary"]["growth"] = bytes(rom[o(base_t) + 28 * i + 19] for i in range(N_SPECIES))
    d["summary"]["types"] = b"".join(rom[o(base_t) + 28 * i + 6:][:2] for i in range(N_SPECIES))
    return d
# and the text: the font (gFont3LatinGlyphs, sFont3Widths), the dialogue frame, the text palette, the frames
TEXT_TABLES = {
    ("AXVE", 0): (0x08EA2C44, 0x081E6594, 0x08EA0108, 0x081E66B2, 0x083761F0),
    ("AXVE", 1): (0x08EA2C44, 0x081E65AC, 0x08EA0108, 0x081E66CA, 0x08376208),
    ("AXVE", 2): (0x08EA2C44, 0x081E65AC, 0x08EA0108, 0x081E66CA, 0x08376208),
    ("AXPE", 0): (0x08EA2DF0, 0x081E6524, 0x08EA02B4, 0x081E6642, 0x08376180),
    ("AXPE", 1): (0x08EA2DF0, 0x081E653C, 0x08EA02B4, 0x081E665A, 0x08376198),
    ("AXPE", 2): (0x08EA2DF0, 0x081E653C, 0x08EA02B4, 0x081E665A, 0x08376198),
}


def rom_text(rom, code, rev):
    font_at, widths_at, dlg_at, pal_at, frames_at = TEXT_TABLES[(code, rev)]
    o = lambda a: a - 0x08000000
    glyphs = bytearray(256 * 32)
    for g in range(254):                     # 8 x 16: two 4bpp tiles; 0 clear, 0xF ink, 0xE shadow
        src = rom[o(font_at) + 64 * g:][:64]
        for half in (0, 1):
            for y in range(8):
                row4 = struct.unpack_from("<I", src, 32 * half + 4 * y)[0]; row = 0
                for x in range(8):
                    v = (row4 >> (4 * x)) & 15
                    row |= (1 if v == 15 else 2 if v == 14 else 0) << (2 * x)
                struct.pack_into("<H", glyphs, g * 32 + 2 * (8 * half + y), row)
    widths = rom[o(widths_at):][:256].ljust(256, b"\x06")
    frame_tiles = struct.unpack_from("<I", rom, o(frames_at))[0]
    frame_pal = struct.unpack_from("<I", rom, o(frames_at) + 4)[0]
    frames = rom[o(frame_tiles):][:9 * 32] + rom[o(dlg_at):][:14 * 32]
    pal14 = list(struct.unpack_from("<16H", rom, o(frame_pal)))
    pal15 = list(struct.unpack_from("<16H", rom, o(pal_at)))
    return dict(font=bytes(glyphs), widths=bytes(widths), frames=frames, pals=[pal14, pal15], flags=1)


def lz77(rom, at):
    """The BIOS's LZ77 (type 0x10)."""
    hdr = struct.unpack_from("<I", rom, at)[0]
    assert hdr & 0xFF == 0x10, "not LZ77 data"
    size, out, i = hdr >> 8, bytearray(), at + 4
    while len(out) < size:
        flags = rom[i]; i += 1
        for b in range(8):
            if len(out) >= size: break
            if flags & (0x80 >> b):
                n = (rom[i] >> 4) + 3; d = ((rom[i] & 15) << 8 | rom[i + 1]) + 1; i += 2
                for _ in range(n): out.append(out[-d])
            else:
                out.append(rom[i]); i += 1
    return bytes(out)


def rom_pack(path, player="brendan", team=(), box=()):
    rom = open(path, "rb").read()
    code, rev = rom[0xAC:0xB0].decode("latin-1"), rom[0xBC]
    if (code, rev) not in ROM_TABLES:
        raise SystemExit(f"The lobby can read its pictures from English Ruby or Sapphire (AXVE/AXPE, v1.0-v1.2); "
                         f"this ROM is {code} v1.{rev}.")
    h1, h2, gfx_table, pal_table = ROM_TABLES[(code, rev)]
    u8 = lambda a: rom[a - 0x08000000]
    u16 = lambda a: struct.unpack_from("<H", rom, a - 0x08000000)[0]
    s16 = lambda a: struct.unpack_from("<h", rom, a - 0x08000000)[0]
    u32 = lambda a: struct.unpack_from("<I", rom, a - 0x08000000)[0]
    def tileset(a):
        compressed, tiles, pals, metatiles, attrs = u8(a), u32(a + 4), u32(a + 8), u32(a + 12), u32(a + 16)
        return dict(compressed=compressed, tiles=tiles, pals=pals, metatiles=metatiles, attrs=attrs)
    def tiles_of(ts, count=512):
        data = lz77(rom, ts["tiles"] - 0x08000000) if ts["compressed"] else rom[ts["tiles"] - 0x08000000:][:count * 32]
        return data[:count * 32].ljust(count * 32, b"\0")
    headers = [h1, h2]
    layout0 = u32(h1)
    prim, sec = tileset(u32(layout0 + 16)), tileset(u32(layout0 + 20))
    tiles = tiles_of(prim) + tiles_of(sec)
    bg_pals = [[u16(prim["pals"] + 32 * p + 2 * c) for c in range(16)] for p in range(6)] + \
              [[u16(sec["pals"] + 32 * p + 2 * c) for c in range(16)] for p in range(6, 12)]
    bg_pals[0][0] = 0                                    # (the backdrop: black outside the rooms)
    # people: the player, then whoever stands in the two rooms (one picture per kind)
    sprites, obj_pals, pal_slot, spr_of = [], [], {}, {}
    def palette(tag):
        a = pal_table
        while True:
            data, t = u32(a), u16(a + 4)
            if t == tag or t == 0x11FF: break
            a += 8
        if tag not in pal_slot:
            pal_slot[tag] = len(obj_pals)
            obj_pals.append([u16(data + 2 * c) for c in range(16)])
        return pal_slot[tag]
    def sprite(gfx, frames):
        if gfx in spr_of: return spr_of[gfx]
        info = u32(gfx_table + 4 * gfx)
        tag, w, h, images = u16(info + 2), s16(info + 8), s16(info + 10), u32(info + 0x1C)
        data = b""
        for f in range(frames):
            img, size = u32(images + 8 * f), u16(images + 8 * f + 4)
            data += rom[img - 0x08000000:][:size]
        spr_of[gfx] = len(sprites)
        sprites.append(dict(tiles=data, palette=palette(tag), frames=frames, width=w, height=h))
        return spr_of[gfx]
    sprite(GFX_MAY if player == "may" else GFX_BRENDAN, 9)
    maps = []
    for mi, hdr in enumerate(headers):
        layout, events = u32(hdr), u32(hdr + 4)
        w, h, mapdata = u32(layout), u32(layout + 4), u32(layout + 12)
        top, mid, bot = [0] * (4 * w * h), [0] * (4 * w * h), [0] * (4 * w * h)
        cells = bytearray(w * h)
        for y in range(h):
            for x in range(w):
                v = u16(mapdata + 2 * (y * w + x))
                mid_id, coll = v & 0x3FF, (v >> 10) & 3
                ts, idx = (prim, mid_id) if mid_id < 512 else (sec, mid_id - 512)
                mt = [u16(ts["metatiles"] + 16 * idx + 2 * k) for k in range(8)]
                attr = u16(ts["attrs"] + 2 * idx)
                layer, behaviour = attr >> 12, attr & 0xFF
                lower, upper = mt[:4], mt[4:]
                if layer == 2:   b_, m_, t_ = lower, [0] * 4, upper
                elif layer == 1: b_, m_, t_ = lower, upper, [0] * 4
                else:            b_, m_, t_ = [0x3014] * 4, lower, upper
                for k in range(4):
                    at = (2 * y + k // 2) * (2 * w) + 2 * x + k % 2
                    bot[at], mid[at], top[at] = b_[k], m_[k], t_[k]
                cells[y * w + x] = (SOLID if coll else 0) | (COUNTER if behaviour == 0x80 else 0) | (PC if behaviour == 0x83 else 0)
        n_obj, n_warp = u8(events), u8(events + 1)
        objs, warps = u32(events + 4), u32(events + 8)
        people = []
        for k in range(n_obj):
            o = objs + 24 * k
            gfx, x, y = u8(o + 1), s16(o + 4), s16(o + 6)
            # the attendants upstairs, left to right: the Colosseum, the Trade Center, the Record Corner
            role = 1 if gfx == GFX_NURSE else ({4: 7, 7: 2, 10: 5}.get(x, 3) if gfx == GFX_TEALA else 4)
            if role == 4:
                if mi == 0: continue                         # (downstairs: the storm's visitors instead, below)
                role |= 6 << 3
            people.append((x, y, sprite(gfx, 3), role))   # (three frames: they turn to whoever talks to them)
        if mi == 0:
            for x, y, gfx, line, facing in STORM_VISITORS:
                people.append((x, y, sprite(gfx, 3), 4 | line << 3 | facing << 6))
        wl = []
        for k in range(n_warp):
            a = warps + 8 * k
            x, y, warp_id, mnum, mgrp = s16(a), s16(a + 2), u8(a + 5), u8(a + 6), u8(a + 7)
            wl.append((x, y, warp_id, mnum, mgrp))
        maps.append(dict(w=w, h=h, layers=(top, mid, bot), cells=cells, people=people, raw_warps=wl))
    # the warps: the stairs join the two maps (a warp whose destination warp leads back to it); 1F's other
    # warps are the front doors, sealed; 2F's others lead to the link rooms, behind the counters, unused
    for mi in (0, 1):
        mine, other, out = maps[mi]["raw_warps"], maps[1 - mi]["raw_warps"], []
        for k, (x, y, warp_id, mnum, mgrp) in enumerate(mine):
            if warp_id < len(other) and other[warp_id][2] == k and other[warp_id][4] == mgrp:   # (same group: the stairs)
                tx, ty = other[warp_id][:2]
                out.append((x, y, 1 - mi, tx, ty, FACE_DOWN))
            elif mi == 0:
                maps[0]["cells"][y * maps[0]["w"] + x] |= DOOR
        maps[mi]["warps"] = out
    # start: in front of the nurse's counter, facing her
    nurse = [p for p in maps[0]["people"] if p[3] == 1][0]
    return pack(bg_pals, tiles, obj_pals, sprites, maps, (0, nurse[0], nurse[1] + 2, FACE_UP), rom_text(rom, code, rev),
                rom_data(rom, code, rev, team), box)
