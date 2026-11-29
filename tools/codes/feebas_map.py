#!/usr/bin/env python3
"""feebas_map.py - where Feebas lives on Route 119 for a given seed (pret's map data and the games' own
spot algorithm), and a picture of the route with the six tiles marked.

    python3 tools/codes/feebas_map.py ruby|emerald [SEED] [--png out.png] [--search]
"""
import json, os, re, struct, sys
PRET = os.path.expanduser(os.environ.get("PRET", "~/vbuild/pret"))
SECTIONS = [(0, 45), (46, 91), (92, 139)]


def surfable_behaviours():
    src = open(f"{PRET}/pokeemerald/include/constants/metatile_behaviors.h").read()
    names = re.findall(r"^\s+(MB_\w+)", src.split("enum {", 1)[1], re.M)
    num = {n: i for i, n in enumerate(names)}
    attrs = open(f"{PRET}/pokeemerald/src/metatile_behavior.c").read()
    surf = {num[n] for n, rest in re.findall(r"\[(MB_\w+)\]\s*=\s*([^,\n]+)", attrs) if "SURFABLE" in rest}
    return surf - {num["MB_WATERFALL"]}


def route(game):
    g = {"ruby": "pokeruby", "emerald": "pokeemerald"}[game]
    blocks = open(f"{PRET}/{g}/data/layouts/Route119/map.bin", "rb").read()
    prim = open(f"{PRET}/{g}/data/tilesets/primary/general/metatile_attributes.bin", "rb").read()
    sec = open(f"{PRET}/{g}/data/tilesets/secondary/fortree/metatile_attributes.bin", "rb").read()
    W, H = 40, 140
    grid = [[struct.unpack_from("<H", blocks, 2 * (y * W + x))[0] for x in range(W)] for y in range(H)]
    def beh(v):
        m = v & 0x3FF
        a = prim if m < 512 else sec
        i = 2 * (m % 512)
        return struct.unpack_from("<H", a, i)[0] & 0xFF if i + 2 <= len(a) else 0
    return W, H, grid, beh


def water_numbers(game):
    """{(x, y): spot number} exactly as GetRoute119WaterTileNum counts them."""
    W, H, grid, beh = route(game)
    surf = surfable_behaviours()
    out, n = {}, 0
    for y0, y1 in SECTIONS:
        for y in range(y0, y1 + 1):
            for x in range(W):
                if beh(grid[y][x]) in surf:
                    n += 1
                    out[(x, y)] = n
    return out, n


def spots(seed):
    rng, s = seed, []
    while len(s) < 6:
        rng = (12345 + 0x41C64E6D * rng) & 0xFFFFFFFF
        v = (rng >> 16) % 447
        if v == 0: v = 447
        if v < 1 or v >= 4: s.append(v)
    return s


def shore(game):
    """Water tiles you can fish from land: {(x, y): (land x, land y, facing)}"""
    W, H, grid, beh = route(game)
    nums, _ = water_numbers(game)
    out = {}
    for (x, y) in nums:
        for dx, dy, face in ((0, 1, "UP"), (0, -1, "DOWN"), (1, 0, "LEFT"), (-1, 0, "RIGHT")):
            lx, ly = x + dx, y + dy
            if 0 <= lx < W and 0 <= ly < H and (lx, ly) not in nums and grid[ly][lx] >> 10 & 3 == 0:
                out[(x, y)] = (lx, ly, face)
                break
    return out


def where(game, seed):
    nums, total = water_numbers(game)
    inv = {v: k for k, v in nums.items()}
    return [inv.get(s) for s in spots(seed)], total


def png(game, seed, path, scale=8):
    """Route 119 on its side (north, Fortree, on the left): water blue, walkable land green, the rest dark;
    the six Feebas tiles red and numbered north to south, a white dot on the bank square to stand on."""
    from PIL import Image, ImageDraw
    W, H, grid, beh = route(game)
    nums, _ = water_numbers(game)
    sh = shore(game)
    im = Image.new("RGB", (H * scale, W * scale))
    d = ImageDraw.Draw(im)
    def box(x, y, c, grow=0):
        X, Y = y * scale, (W - 1 - x) * scale
        d.rectangle([X - grow, Y - grow, X + scale - 1 + grow, Y + scale - 1 + grow], fill=c)
    for y in range(H):
        for x in range(W):
            box(x, y, (70, 130, 220) if (x, y) in nums else ((110, 170, 90) if grid[y][x] >> 10 & 3 == 0 else (55, 80, 50)))
    from PIL import ImageFont
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 18)
    except OSError:
        font = ImageFont.load_default(size=18)
    tiles = sorted([p for p in where(game, seed)[0] if p], key=lambda p: p[1])
    for n, (x, y) in enumerate(tiles, 1):
        box(x, y, (230, 30, 30), grow=3)
        lx, ly, _f = sh[(x, y)]
        box(lx, ly, (255, 255, 255))
        X, Y = y * scale, (W - 1 - x) * scale
        d.text((X - 2, Y - 24 if Y > 30 else Y + 12), str(n), fill=(255, 255, 255), font=font, stroke_width=2, stroke_fill=(0, 0, 0))
    im.save(path)
    return tiles


if __name__ == "__main__":
    game = sys.argv[1]
    nums, total = water_numbers(game)
    print(f"{game}: {total} water tiles counted (the game's table says 447)")
    if "--search" in sys.argv:                   # seeds whose six spots are all fishable from land
        sh = shore(game)
        best = []
        inv = {v: k for k, v in nums.items()}
        for seed in range(65536):
            ps = [inv.get(v) for v in spots(seed)]
            k = sum(1 for p in ps if p in sh)
            if k == 6:
                best.append(seed)
        print("all six fishable from the bank:", best[:20], len(best))
    elif len(sys.argv) > 2:
        seed = int(sys.argv[2], 0)
        sh = shore(game)
        for p in where(game, seed)[0]:
            print(p, sh.get(p))
        if "--png" in sys.argv:
            png(game, seed, sys.argv[sys.argv.index("--png") + 1])
