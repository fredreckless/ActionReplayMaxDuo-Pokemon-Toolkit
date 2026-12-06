#!/usr/bin/env python3
"""lobby_pack.py - the lobby's pictures and maps, as one block appended to the program (docs/LOBBY.md).

Two sources:
  own_pack()           this project's own room and people (lobby_assets.py): what's committed
  rom_pack(ROM.gba)    the real Pokemon Centre, upstairs Cable Club and people, read from the owner's own
                       English Ruby or Sapphire ROM at build time; never written anywhere but the built
                       program, which stays on the owner's PC

The pack (all little-endian; offsets from the pack's start):
  0  'LBPK'            4  off bg palettes (16 x 16 colours)     8  off tiles   12  tile count
  16 off obj palettes (16 x 16)   20 off obj tiles   24 obj tile count   28 sprite count   32 off sprites
  36 map count   40 off maps   44 start: map, x, y, facing
  48 off font (256 glyphs, 8 x 16, 2 bits a pixel: 0 clear, 1 ink, 2 shadow; by the game's character codes)
  52 off widths (256 bytes)   56 off frames (9 tiles: a menu's frame; then 14: the game's dialogue frame)
  60 off text palettes (2: 14 the menu frame's, 15 the text's: 1 ink, 8 shadow, 15 paper)   64 flags (1: the
  dialogue frame is there; 2: the game data below is there, read from the owner's ROM)
  68 species names (11 each, 412)  72 move names (13 each, 355)  76 item names (14 each, 349)
  80 ability names (13 each, 78)   84 each species' two abilities   88 each move's PP   92 natures (8 each, 25)
  96 icons: an offset per chunk of 16 species (raw DEFLATE of 16 x 512 bytes: 32 x 32, 4bpp; species 1 first)
  100 each species' icon palette   104 3 icon palettes
  108 pictures: count, then 12 bytes each: species, shiny, 0, 0, offset (LZ77 64 x 64), offset (palette)
  112 the PC: count, then 100 bytes each (party form)
  116 battle text: count (strings from id 12), then an offset each (0 if none); then 8 offsets: the stats'
  names   120 type names (7 each, 18)
  sprite (8 bytes): u16 first tile, u8 palette, u8 frames, u8 width, u8 height, u8 0, u8 0
                    (frames: 1, 3 (down, up, left) or 9 (and two walking frames each); sprite 0 is the player)
  map (32 bytes): u8 width, height, 0, 0; u32 off layers (top, middle, bottom: 2w x 2h screen entries each);
                  u32 off cells (w x h: 1 solid, 2 counter, 4 sealed door, 8 a PC); u32 people, off people (4 bytes:
                  x, y, sprite, role: 0 none, 1 nurse, 2 Trade Center clerk, 3 another clerk, 4 chatter,
                  5 Record Corner clerk, 6 a clerk for every room, 7 Colosseum clerk);
                  u32 warps, off warps (8 bytes: x, y, to map, to x, to y, facing, 0, 0); u32 0
"""
import struct

FACE_DOWN, FACE_UP, FACE_LEFT, FACE_RIGHT = 0, 1, 2, 3
SOLID, COUNTER, DOOR, PC = 1, 2, 4, 8


def pack(bg_pals, tiles, obj_pals, sprites, maps, start, text, data=None, box=()):
    """bg_pals: 16 lists of 16 colours (15-bit); tiles: bytes (4bpp); obj_pals likewise; sprites: list of
    dict(tiles=bytes, palette, frames, width, height); maps: list of dict(w, h, layers=(top, mid, bottom)
    lists of u16, cells=bytes, people=[(x, y, sprite, role)], warps=[(x, y, to_map, to_x, to_y, facing)])."""
    out = bytearray(128)
    def put(data):
        while len(out) % 4: out.append(0)
        at = len(out); out.extend(data); return at
    def pals(ps):
        ps = list(ps) + [[0] * 16] * (16 - len(ps))
        return b"".join(struct.pack("<16H", *(list(p) + [0] * 16)[:16]) for p in ps[:16])
    o_bgp = put(pals(bg_pals))
    o_tiles = put(tiles)
    o_obp = put(pals(obj_pals))
    objt, table, first = bytearray(), bytearray(), 0
    for s in sprites:
        table += struct.pack("<HBBBBBB", first, s["palette"], s["frames"], s["width"], s["height"], 0, 0)
        objt += s["tiles"]; first += len(s["tiles"]) // 32
    o_objt = put(bytes(objt)); o_spr = put(bytes(table))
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
        import zlib
        raw = b"".join(ic for ic in data["icons"][1:])
        chunks = []
        for k in range(0, len(raw), 16 * 512):
            c = zlib.compressobj(9, zlib.DEFLATED, -15)
            chunks.append(put(c.compress(raw[k:k + 16 * 512]) + c.flush()))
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
    o_box = put(struct.pack("<I", len(box)) + b"".join(box))
    struct.pack_into("<I", out, 112, o_box)
    if data and data.get("battle_strings"):
        strs, stats = data["battle_strings"], data["stat_names"]
        offs = [put(x) if x else 0 for x in strs]
        soffs = [put(x) for x in stats]
        o_bs = put(struct.pack("<I", len(strs)) + b"".join(struct.pack("<I", a) for a in offs + soffs))
        o_types = put(data["type_names"])
        struct.pack_into("<II", out, 116, o_bs, o_types)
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
# the cartridges): Oldale's Pokemon Centre 1F and 2F map headers, the object graphics table, the object
# palettes. Addresses only; everything else is followed from there in the owner's ROM.
ROM_TABLES = {
    ("AXVE", 0): (0x08305AF4, 0x08305B10, 0x0836DC58, 0x0837377C),
    ("AXVE", 1): (0x08305B0C, 0x08305B28, 0x0836DC70, 0x08373794),
    ("AXVE", 2): (0x08305B0C, 0x08305B28, 0x0836DC70, 0x08373794),
    ("AXPE", 0): (0x08305A84, 0x08305AA0, 0x0836DBE8, 0x0837370C),
    ("AXPE", 1): (0x08305A9C, 0x08305AB8, 0x0836DC00, 0x08373724),
    ("AXPE", 2): (0x08305A9C, 0x08305AB8, 0x0836DC00, 0x08373724),
}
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
    d["move_pp"] = bytes(rom[o(moves_t) + 12 * i + 4] for i in range(N_MOVES))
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
    bs_t, types_t = BATTLE_TABLES[(code, rev)]
    strs = []
    for i in range(369):
        a = u32(bs_t + 4 * i)
        strs.append(game_string(rom, a) if 0x08000000 <= a < 0x09000000 else None)
    d["battle_strings"] = strs
    d["stat_names"] = [game_string(rom, u32(bs_t - 0x34 + 4 * k)) for k in range(8)]
    d["type_names"] = rom[o(types_t):][:7 * 18]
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
            people.append((x, y, sprite(gfx, 1), role))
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
