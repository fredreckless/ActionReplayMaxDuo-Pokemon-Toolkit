#!/usr/bin/env python3
"""lobby_assets.py - draws the Pokemon Centre lobby's own pictures, and writes lobby_assets.h (the text).

All the art here is drawn for this project (no game's graphics): a room, three people, a text box and
a font. The font's glyphs are rendered from DejaVu Sans Mono Bold (Bitstream Vera / DejaVu licence,
free to embed and redistribute), 8 x 8, one colour.

    python3 firmware/programs/lobby_assets.py        (writes firmware/programs/lobby_assets.h)
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))

def rgb15(h):
    r, g, b = int(h[0:2], 16) >> 3, int(h[2:4], 16) >> 3, int(h[4:6], 16) >> 3
    return r | g << 5 | b << 10

# ---------------------------------------------------------------- palettes (16 colours each)
# BG palette 0: the room and the text box. Letters name the colours in the drawings below.
BG = {".": "000000", "w": "F8F8F8", "k": "283040", "f": "F4E6CC", "g": "E6D0AE", "b": "CFE0F4",
      "B": "8EA6D0", "c": "A8683C", "C": "E2A06C", "r": "D04848", "p": "F2A8B8", "G": "58A858",
      "D": "2F6E3A", "s": "848C98", "l": "C4CCD6", "h": "6A5644"}
BG_ORDER = ".wkfgbBcCrpGDslh"
# OBJ palette 0: the people. "." is transparent.
OB = {".": "000000", "w": "F8F8F8", "k": "202028", "s": "F0C8A0", "S": "C89870", "t": "2E9AA0",
      "T": "1E6870", "y": "F0D050", "n": "5A4030", "p": "F2A8B8", "P": "D06888", "u": "4868C0",
      "U": "2C3E88", "g": "A0A8B0", "r": "D04848", "e": "3A3A44"}
OB_ORDER = ".wksStTynpPuUgre"

# ---------------------------------------------------------------- the room's 16 x 16 pieces
M = {}
M["floor"] = """
ffffffffgggggggg
ffffffffgggggggg
ffffffffgggggggg
ffffffffgggggggg
ffffffffgggggggg
ffffffffgggggggg
ffffffffgggggggg
ffffffffgggggggg
ggggggggffffffff
ggggggggffffffff
ggggggggffffffff
ggggggggffffffff
ggggggggffffffff
ggggggggffffffff
ggggggggffffffff
ggggggggffffffff"""
M["wall"] = """
bbbbbbbbbbbbbbbb
bbbbbbbbbbbbbbbb
bBbbbbbbbBbbbbbb
bbbbbbbbbbbbbbbb
bbbbbbbbbbbbbbbb
bbbbbbbbbbbbbbbb
bbbbbBbbbbbbbbBb
bbbbbbbbbbbbbbbb
bbbbbbbbbbbbbbbb
bbbbbbbbbbbbbbbb
bbBbbbbbbbbBbbbb
bbbbbbbbbbbbbbbb
bbbbbbbbbbbbbbbb
bbbbbbbbbbbbbbbb
bbbbbbbbbbbbbbbb
bbbbbbbbbbbbbbbb"""
M["wallbase"] = """
bbbbbbbbbbbbbbbb
bbbbbbbbbbbbbbbb
bbbbbbbBbbbbbbbb
bbbbbbbbbbbbbbbb
bbbbbbbbbbbbbbbb
bbbbbbbbbbbbbBbb
bbbbbbbbbbbbbbbb
bbbbbbbbbbbbbbbb
bbbbbbbbbbbbbbbb
bbbbbbbbbbbbbbbb
BBBBBBBBBBBBBBBB
BBBBBBBBBBBBBBBB
ssssssssssssssss
ffffffffgggggggg
ffffffffgggggggg
ffffffffgggggggg"""
M["counter"] = """
CCCCCCCCCCCCCCCC
CCCCCCCCCCCCCCCC
CwwCCCCCCCCCCwwC
CCCCCCCCCCCCCCCC
hhhhhhhhhhhhhhhh
cccccccccccccccc
cccccccccccccccc
ccrrcccccccccccc
ccrrcccccccccccc
cccccccccccccccc
cccccccccccccccc
cccccccccccccccc
cccccccccccccccc
hhhhhhhhhhhhhhhh
ffffffffgggggggg
ffffffffgggggggg"""
M["counter_club"] = """
CCCCCCCCCCCCCCCC
CCCCCCCCCCCCCCCC
CwwCCCCCCCCCCwwC
CCCCCCCCCCCCCCCC
hhhhhhhhhhhhhhhh
BBBBBBBBBBBBBBBB
BBBBBBBBBBBBBBBB
BBwwwBBBBBBwwwBB
BBwBBBBBBBBBBwBB
BBwwwBBBBBBwwwBB
BBBBBBBBBBBBBBBB
BBBBBBBBBBBBBBBB
BBBBBBBBBBBBBBBB
hhhhhhhhhhhhhhhh
ffffffffgggggggg
ffffffffgggggggg"""
M["pc"] = """
bbbbbbbbbbbbbbbb
bbsssssssssssbbb
bbslllllllllsbbb
bbslkkkkkkklsbbb
bbslkGGGGGklsbbb
bbslkGkkkGklsbbb
bbslkGGGGGklsbbb
bbslkkkkkkklsbbb
bbslllllllllsbbb
bbsssssssssssbbb
BBBBBssssBBBBBBB
BBBBsssssssBBBBB
ssssllllllllssss
fflllllllllllggg
ffssssssssssssgg
ffffffffgggggggg"""
M["plant"] = """
ffffffGGGfffgggg
fffGGGDGGGGggggg
ffGDGGGDGDGGgggg
fGGGDGGGGGDGGggg
fGDGGGDGDGGGGggg
fGGGGDGGGGDGgggg
ffGDGGGGDGGGgggg
fffGGDGDGGGggggg
ggggcCCCCCcfffff
gggcCCCCCCCcffff
gggcCCCCCCCcffff
ggggcCCCCCcfffff
ggggcccccccfffff
gggggggfffffffff
gggggggfffffffff
gggggggfffffffff"""
M["mat"] = """
rrrrrrrrrrrrrrrr
rpppppppppppppprr
rprrrrrrrrrrrrpr
rprrrrrrrrrrrrpr
rprrwwrrrrwwrrpr
rprrrwwrrwwrrrpr
rprrrrwwwwrrrrpr
rprrrrrwwrrrrrpr
rprrrrwwwwrrrrpr
rprrrwwrrwwrrrpr
rprrwwrrrrwwrrpr
rprrrrrrrrrrrrpr
rprrrrrrrrrrrrpr
rpppppppppppppprr
rrrrrrrrrrrrrrrr
kkkkkkkkkkkkkkkk"""

# The room, 15 x 10 pieces (240 x 160): W wall, V wall's base, F floor, K counter, L Cable Club
# counter, P the PC, T a plant, X the sealed doors.
ROOM = [
    "WWWWWWWWWWWWWWW",
    "VPVVVVVVVVVVVVV",
    "FFFKKKKKFFLLLLF",
    "TFFFFFFFFFFFFFT",
    "FFFFFFFFFFFFFFF",
    "FFFFFFFFFFFFFFF",
    "FFFFFFFFFFFFFFF",
    "TFFFFFFFFFFFFFT",
    "FFFFFFFFFFFFFFF",
    "WWWWWWXXXWWWWWW",
]
PIECE = {"W": "wall", "V": "wallbase", "F": "floor", "K": "counter", "L": "counter_club", "P": "pc",
         "T": "plant", "X": "mat"}
SOLID = {"W", "V", "K", "L", "P", "T"}     # (X: the doors: you can step on them, and they send you back)

# ---------------------------------------------------------------- the people, 16 x 16
P_DOWN = """
.....kkkkkk.....
....kttttttk....
...kttTTTTttk...
...ktttttttk....
..kTTTTTTTTTTk..
...kssssssssk...
...ksksssskskk..
...kssssssssk...
....kssssssk....
...kyyyyyyyyk...
..kyykkyykkyyk..
..ksyyyyyyyysk..
...kyyyyyyyyk...
....kuukkuuk....
....kuuk.kuuk...
....kkkk.kkkk..."""
P_UP = """
.....kkkkkk.....
....kttttttk....
...kttttttttk...
...kttttttttk...
..kTTTTTTTTTTk..
...knnnnnnnnk...
...knnnnnnnnk...
...knnnnnnnnk...
....knnnnnnk....
...kyyyyyyyyk...
..kyyyyyyyyyyk..
..ksyyyyyyyysk..
...kyyyyyyyyk...
....kuukkuuk....
....kuuk.kuuk...
....kkkk.kkkk..."""
P_LEFT = """
.....kkkkk......
....kttttttk....
...kTTttttttk...
..kTTTtttttk....
.kTTTTTTTTTTk...
...kssssnnnk....
...kksssnnnk....
...kssssnnnk....
....ksssnnk.....
....kyyyyyk.....
....kyyyyyyk....
....kyysyyyk....
....kyyyyyk.....
.....kuuuk......
.....kuuuk......
.....kkkkk......"""
NURSE = """
.....kkkkkk.....
....kwwwwwwk....
...kwwpPPpwwk...
...kwwwwwwwwk...
...kPPPPPPPPk...
...kPssssssPk...
...kPkssssksPk..
...kPssssssPk...
....kssPPssk....
...kwwwwwwwwk...
..kwwppwwppwwk..
..kswwwwwwwwsk..
...kwwwwwwwwk...
....kppppppk....
....kwwk.kwwk...
....kkkk.kkkk..."""
CLERK = """
.....kkkkkk.....
....kUUUUUUk....
...kUUuuuuUUk...
..kkkkkkkkkkkk..
...knnnnnnnnk...
...knssssssnk...
...ksksssskskk..
...kssssssssk...
....kssggssk....
...kuuuwwuuuk...
..kuuuuwwuuuuk..
..ksuuuwwuuusk..
...kuuuuuuuuk...
....kUUUUUUk....
....kUUk.kUUk...
....kkkk.kkkk..."""
SPRITES = [("player_down", P_DOWN), ("player_up", P_UP), ("player_left", P_LEFT), ("nurse", NURSE), ("clerk", CLERK)]

# ---------------------------------------------------------------- packing
def grid(s, w=16, h=16):
    rows = [r for r in s.strip("\n").split("\n")]
    rows = [r[:w].ljust(w, r[-1] if r else ".") for r in rows][:h]
    assert len(rows) == h, (len(rows), s[:40])
    return rows

def tile4(rows, x0, y0, order):
    out = bytearray()
    for y in range(8):
        for x in range(0, 8, 2):
            a = order.index(rows[y0 + y][x0 + x]); b = order.index(rows[y0 + y][x0 + x + 1])
            out.append(a | b << 4)
    return bytes(out)

def font_tiles():
    from PIL import Image, ImageDraw, ImageFont
    path = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
    font = ImageFont.truetype(path, 9)
    tiles = []
    for c in range(32, 127):
        im = Image.new("L", (8, 8), 0)
        d = ImageDraw.Draw(im)
        bb = font.getbbox(chr(c))
        d.text((max(0, (8 - (bb[2] - bb[0])) // 2 - bb[0]), -2), chr(c), font=font, fill=255)
        rows = ["".join("k" if im.getpixel((x, y)) > 110 else "w" for x in range(8)) for y in range(8)]
        tiles.append(tile4(rows, 0, 0, BG_ORDER))
    return tiles

def c_bytes(name, data, kind="u8"):
    body = ",".join(f"0x{b:02X}" for b in data)
    return f"static const {kind} {name}[{len(data)}] = {{{body}}};\n"

def main():
    """lobby_assets.h: the lobby's first text (a fixed 8 x 8 font and box). Kept as a record; the program
    no longer includes it: its text, like its rooms and people, now comes from the pack (lobby_pack.py)."""
    pal_text = [rgb15(BG[c]) for c in BG_ORDER]
    frame = {}
    for nm, art in (("tl", "kkkkkkkk" + "kwwwwwww" * 7), ("t", "kkkkkkkk" + "wwwwwwww" * 7),
                    ("l", "kwwwwwww" * 8), ("c", "wwwwwwww" * 8)):
        frame[nm] = tile4([art[i:i + 8] for i in range(0, 64, 8)], 0, 0, BG_ORDER)
    font = font_tiles()
    h = ["/* lobby_assets.h - written by lobby_assets.py: the lobby's text (see there) */\n"]
    h.append(c_bytes("PAL_TEXT", b"".join(v.to_bytes(2, "little") for v in pal_text)))
    h.append(c_bytes("FONT_TILES", b"".join(font)))
    h.append(c_bytes("FRAME_TILES", frame["tl"] + frame["t"] + frame["l"] + frame["c"]))
    open(os.path.join(HERE, "lobby_assets.h"), "w").write("".join(h))
    print(f"lobby_assets.h: {len(font)} font glyphs and the text box")

if __name__ == "__main__":
    main()
