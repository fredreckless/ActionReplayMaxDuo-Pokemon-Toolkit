#!/usr/bin/env python3
"""Draw what an emulated GBA shows (for emu_client.py screenshots): GBATEK's LCD rules for the modes the
multiboot programs use - text backgrounds (mode 0/1 BG0-3, 4bpp or 8bpp tiles, sizes, scrolling,
priorities), the bitmap modes 3 and 4 (with sprites over them: 23 Nov, Channel's text box is made of sprites), and regular
(non-affine) sprites. Not drawn: affine backgrounds
and sprites, windows, blending, mosaic. Good enough to read a program's text screens.

    from gba_screen import render;  render(vram, pal, oam, io).save("shot.png")
"""
import struct
from PIL import Image

W, H = 240, 160


def rgb(c):
    return ((c & 31) << 3, (c >> 5 & 31) << 3, (c >> 10 & 31) << 3)


def render(vram, pal, oam, io, scale=2):
    u16 = lambda b, o: struct.unpack_from("<H", b, o)[0]
    dispcnt = u16(io, 0)
    mode = dispcnt & 7
    backdrop = rgb(u16(pal, 0))
    # layers: list of (priority, order, pixel function) - drawn back to front
    img = [[backdrop] * W for _ in range(H)]
    prio = [[4] * W for _ in range(H)]
    if mode == 3 and dispcnt & 0x400:
        for y in range(H):
            for x in range(W):
                img[y][x] = rgb(u16(vram, 2 * (y * W + x)))
                prio[y][x] = u16(io, 0xC) & 3
    if mode == 4 and dispcnt & 0x400:
        base = 0xA000 if dispcnt & 0x10 else 0
        for y in range(H):
            for x in range(W):
                img[y][x] = rgb(u16(pal, 2 * vram[base + y * W + x]))
                prio[y][x] = u16(io, 0xC) & 3
    layers = []
    for bg in range(4):
        if not dispcnt & (0x100 << bg) or (mode == 1 and bg > 2) or mode >= 2:
            continue
        if mode == 1 and bg == 2:
            continue                                   # (affine: not drawn)
        cnt = u16(io, 8 + 2 * bg)
        layers.append((cnt & 3, bg, cnt))
    # draw lowest priority (3) first; for equal priority, higher BG number first
    for p, bg, cnt in sorted(layers, key=lambda t: (-t[0], -t[1])):
        hofs, vofs = u16(io, 0x10 + 4 * bg) & 0x1FF, u16(io, 0x12 + 4 * bg) & 0x1FF
        cbase, sbase = (cnt >> 2 & 3) * 0x4000, (cnt >> 8 & 31) * 0x800
        bpp8 = cnt & 0x80
        size = cnt >> 14
        mw, mh = (256, 512, 256, 512)[size], (256, 256, 512, 512)[size]
        for y in range(H):
            yy = (y + vofs) % mh
            for x in range(W):
                xx = (x + hofs) % mw
                blk = (xx // 256) + (yy // 256) * (2 if mw == 512 else 1)
                e = u16(vram, sbase + blk * 0x800 + ((yy % 256) // 8 * 32 + (xx % 256) // 8) * 2)
                tile, hf, vf, pb = e & 0x3FF, e >> 10 & 1, e >> 11 & 1, e >> 12
                tx, ty = xx % 8, yy % 8
                if hf: tx = 7 - tx
                if vf: ty = 7 - ty
                if bpp8:
                    a = cbase + tile * 64 + ty * 8 + tx
                    c = vram[a] if a < 0x10000 else 0
                    col = c
                else:
                    a = cbase + tile * 32 + ty * 4 + tx // 2
                    c = (vram[a] >> (4 * (tx & 1)) & 15) if a < 0x10000 else 0
                    col = pb * 16 + c
                if c:
                    img[y][x] = rgb(u16(pal, 2 * col))
                    prio[y][x] = p
    if dispcnt & 0x1000:                               # sprites (regular only)
        one_d = dispcnt & 0x40
        shapes = {(0, 0): (8, 8), (0, 1): (16, 16), (0, 2): (32, 32), (0, 3): (64, 64),
                  (1, 0): (16, 8), (1, 1): (32, 8), (1, 2): (32, 16), (1, 3): (64, 32),
                  (2, 0): (8, 16), (2, 1): (8, 32), (2, 2): (16, 32), (2, 3): (32, 64)}
        for n in range(127, -1, -1):
            a0, a1, a2 = struct.unpack_from("<HHH", oam, n * 8)
            if a0 & 0x300 == 0x200 or a0 & 0x100:     # hidden, or affine (not drawn)
                continue
            shape, sz = a0 >> 14, a1 >> 14
            if shape == 3:
                continue
            w, h = shapes[(shape, sz)]
            y0, x0 = a0 & 0xFF, a1 & 0x1FF
            if y0 >= 160: y0 -= 256
            if x0 >= 240: x0 -= 512
            bpp8, hf, vf = a0 & 0x2000, a1 >> 12 & 1, a1 >> 13 & 1
            tile, p, pb = a2 & 0x3FF, a2 >> 10 & 3, a2 >> 12
            for sy in range(h):
                y = y0 + sy
                if not 0 <= y < H: continue
                for sx in range(w):
                    x = x0 + sx
                    if not 0 <= x < W or p > prio[y][x]: continue
                    px, py = (w - 1 - sx) if hf else sx, (h - 1 - sy) if vf else sy
                    tw = w // 8
                    if bpp8:
                        t = tile + ((py // 8) * tw * 2 if one_d else (py // 8) * 32) + (px // 8) * 2
                        a = 0x10000 + t * 32 + (py % 8) * 8 + px % 8
                        c = vram[a] if a < len(vram) else 0
                        col = 256 + c
                    else:
                        t = tile + ((py // 8) * tw if one_d else (py // 8) * 32) + px // 8
                        a = 0x10000 + t * 32 + (py % 8) * 4 + (px % 8) // 2
                        c = (vram[a] >> (4 * (px & 1)) & 15) if a < len(vram) else 0
                        col = 256 + pb * 16 + c
                    if c:
                        img[y][x] = rgb(u16(pal, 2 * col))
                        prio[y][x] = p
    return _out(img, scale)


def _out(img, scale):
    im = Image.new("RGB", (W, H))
    im.putdata([px for row in img for px in row])
    return im.resize((W * scale, H * scale), Image.NEAREST)
