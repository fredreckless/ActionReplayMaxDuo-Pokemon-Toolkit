#!/usr/bin/env python3
"""Berry tools, the PC side: a save inspector and a clock setter for Pokemon Ruby, Sapphire, Emerald, FireRed and LeafGreen, carried to the
GBA inside the owner's own Berry Fix program.

The Berry Fix (in every Emerald, FireRed and LeafGreen) is a small loader plus a packed payload: the loader
answers the link cable's last handshake, unpacks the payload to 0x02010000 (BIOS LZ77) and jumps there
(pret berry-fix, asm/loader.s). We keep the owner's loader exactly as it is, header and all, and swap in our
own payload (tools/berrytools/payload.bin, built from main.c by build.sh). Nothing of Nintendo's is stored
in this repository: the loader comes from the owner's ROM at send time, and so do the optional assets that
make the screens look like the games - the font, and the species, move and item names - found in any of
the owner's English Ruby/Sapphire/Emerald/FireRed/LeafGreen ROMs.

    python duo_events.py inspect [--send]                 # the save inspector (reads only)
    python duo_events.py clock [--set 'YYYY-MM-DD HH:MM'] [--send]   # set the cartridge clock

    from berry_tools import build_image;  image = build_image(mode, roms_dir, when)
"""
import datetime, glob, os, struct, sys, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PAYLOAD = os.path.join(HERE, "payload.bin")
BASE = 0x02010000

# The Gen 3 English font (font0_lat, 256 glyphs x 16 bytes, 1 bit per pixel), recognised by checksums
# only: CRC-32 of its glyph for "A" (character 0xBB) and of all 4096 bytes (computed from pret pokeruby's
# graphics/fonts/font0_lat.png as its rsfont tool lays it out).
FONT_A_CRC, FONT_CRC = 0xF3DC31EF, 0xEF44D42A


def g3(s):
    """ASCII capitals/digits/space to the games' character set (enough to find names)."""
    out = bytearray()
    for c in s:
        if "A" <= c <= "Z": out.append(0xBB + ord(c) - 65)
        elif "0" <= c <= "9": out.append(0xA1 + ord(c) - 48)
        elif c == " ": out.append(0)
        elif c == "-": out.append(0xAE)
        elif c == ".": out.append(0xAD)
        else: raise ValueError(c)
    return bytes(out)


def find_font(rom):
    for p in range(0, len(rom) - 4096, 4):
        if zlib.crc32(rom[p + 0xBB * 16:p + 0xBB * 16 + 16]) == FONT_A_CRC:
            blk = rom[p:p + 4096]
            if zlib.crc32(blk) == FONT_CRC or sum(1 for g in range(256) if any(blk[g * 16:g * 16 + 16])) > 200:
                return bytes(blk)
    return None


def find_table(rom, first, stride, count, name_len):
    """A name table whose entry 1 is `first` (entry 0 is the game's placeholder)."""
    key = g3(first) + b"\xff"
    p = rom.find(key)
    while p >= 0:
        start = p - stride
        if start >= 0 and rom[start + stride:start + stride + len(key)] == key:
            names = b"".join(rom[start + i * stride:start + i * stride + name_len] for i in range(count))
            if all(0xFF in names[i * name_len:(i + 1) * name_len] or names[i * name_len] != 0 for i in range(1, 20)):
                return names
        p = rom.find(key, p + 1)
    return None


def find_natdex(rom, count=412):
    """Each species' National Pokedex number (gSpeciesToNationalPokedexNum: u16 per species from 1, so 1..251
    in order and then Treecko, the 277th species, as 252)."""
    key = b"".join(struct.pack("<H", i) for i in range(1, 252))
    p = rom.find(key)
    while p >= 0:
        if struct.unpack_from("<H", rom, p + 2 * 276)[0] == 252:
            return [0] + list(struct.unpack_from("<%dH" % (count - 1), rom, p))
        p = rom.find(key, p + 2)
    return None


# Route 119 for the Feebas map (R/S/E). Water behaviours that pokeemerald's metatile_behavior.c counts as
# surfable (TILE_FLAG_SURFABLE); MB_WATERFALL (0x13) is surfable but not a fishing spot.
SURFABLE = {0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x19, 0x22, 0x2A, 0x50, 0x51, 0x52, 0x53, 0x6C, 0x6D, 0x6F}
FEEBAS_SECTIONS = ((0, 45, 131), (46, 91, 167), (92, 139, 149))     # rows and fishing spots in each


def find_route119(rom):
    """Route 119's water as a small map: the layout (width 40, height 140, border, blocks, two tilesets) is
    found by its size and accepted only when its fishing spots per section are exactly 131, 167 and 149, as
    the game's own spot numbering assumes (wild_encounter.c), and its first four spots are where pokeemerald's
    comments put them. Output: width, height, then 2 bits a tile
    (0 land, 1 fishing spot, 2 other water), rows from the north."""
    def ptr(v):
        return v - 0x08000000 if 0x08000000 <= v < 0x08000000 + len(rom) else None
    key = struct.pack("<ii", 40, 140)
    p = rom.find(key)
    while p >= 0:
        try:
            if p % 4 == 0:
                border, blocks, prim, sec = (ptr(v) for v in struct.unpack_from("<4I", rom, p + 8))
                if None not in (blocks, prim, sec):
                    pa, sa = ptr(struct.unpack_from("<I", rom, prim + 16)[0]), ptr(struct.unpack_from("<I", rom, sec + 16)[0])
                    if pa is not None and sa is not None:
                        def kind(x, y):
                            mt = struct.unpack_from("<H", rom, blocks + 2 * (y * 40 + x))[0] & 0x3FF
                            a = struct.unpack_from("<H", rom, pa + 2 * mt if mt < 512 else sa + 2 * (mt - 512))[0] & 0xFF
                            return 0 if a not in SURFABLE else 2 if a == 0x13 else 1
                        grid = [[kind(x, y) for x in range(40)] for y in range(140)]
                        # pokeemerald's notes: spots 1-3 are the unreachable (9,7), (7,13), (15,16), and spot 4
                        # is (18,18); with the counts, this rejects a layout off by even one tile
                        first = [(x, y) for y in range(19) for x in range(40) if grid[y][x] == 1][:4]
                        if first == [(9, 7), (7, 13), (15, 16), (18, 18)] and \
                                all(sum(row.count(1) for row in grid[a:b + 1]) == n for a, b, n in FEEBAS_SECTIONS):
                            out = bytearray([40, 140])
                            for row in grid:
                                for i in range(0, 40, 4):
                                    out.append(row[i] | row[i + 1] << 2 | row[i + 2] << 4 | row[i + 3] << 6)
                            return bytes(out)
        except struct.error:
            pass
        p = rom.find(key, p + 1)
    return None


def find_baseinfo(rom, count=412):
    """Each species' growth rate, gender ratio and National Pokedex number (4 bytes per species). Growth and
    gender come from the base stats table (28-byte entries: HP, Atk, Def,
    Spe, SpA, SpD, type 1, type 2, catch rate, exp yield, ...; gender ratio at 16, growth rate at 19). Found by
    Bulbasaur's entry (45 49 49 45 65 65, Grass/Poison, catch rate 45, exp yield 64) after an empty entry 0."""
    key = bytes([45, 49, 49, 45, 65, 65, 12, 3, 45, 64])
    p = rom.find(key)
    while p >= 0:
        start = p - 28
        if start >= 0 and not any(rom[start:start + 28]) and rom[start + 28 * 4:start + 28 * 4 + 6] == bytes([39, 52, 43, 65, 60, 50]):
            nat = find_natdex(rom, count) or [0] * count
            out = bytearray()
            for i in range(count):
                e = rom[start + 28 * i:start + 28 * i + 28]
                out += bytes([e[19], e[16]]) + struct.pack("<H", nat[i])
            return bytes(out)
        p = rom.find(key, p + 1)
    return None


def assets_from_roms(roms_dir):
    """Font and name tables from the first English Gen 3 ROM that has them (any of R/S/E/FR/LG)."""
    out = {}
    for path in sorted(glob.glob(os.path.join(roms_dir, "**", "*.gba"), recursive=True)) + \
            sorted(glob.glob(os.path.join(ROOT, "*.gba"))):
        rom = open(path, "rb").read()
        code = rom[0xAC:0xB0]
        if code[:3] not in (b"AXV", b"AXP", b"BPE", b"BPR", b"BPG") or code[3:] not in (b"E", b"P"):
            continue
        if "species" not in out:
            t = find_table(rom, "BULBASAUR", 11, 412, 11)
            if t: out["species"] = t; out["species_from"] = os.path.basename(path)
        if "moves" not in out:
            t = find_table(rom, "POUND", 13, 355, 13)
            if t: out["moves"] = t
        # Items: 44-byte entries in every Gen 3 game, with the same numbering; Emerald's 377 (and FireRed/
        # LeafGreen's 375) include everything Ruby/Sapphire's 349 have, so a longer table replaces a shorter.
        nitems = {b"AXV": 349, b"AXP": 349, b"BPE": 377, b"BPR": 375, b"BPG": 375}[code[:3]]
        if len(out.get("items", b"")) < nitems * 14:
            t = find_table(rom, "MASTER BALL", 44, nitems, 14)
            if t: out["items"] = t
        if "route119" not in out and code[:3] in (b"AXV", b"AXP", b"BPE"):
            t = find_route119(rom)
            if t: out["route119"] = t
        if "baseinfo" not in out:
            t = find_baseinfo(rom)
            if t: out["baseinfo"] = t
        if "font" not in out:
            f = find_font(rom)
            if f: out["font"] = f; out["font_from"] = os.path.basename(path)
        if all(k in out for k in ("species", "moves", "font", "baseinfo", "route119")) and len(out.get("items", b"")) >= 377 * 14:
            break
    return out


def bcd(v):
    return (v // 10) << 4 | v % 10


def build_payload(mode, assets, when=None):
    """Our payload with its parameters and the assets appended (for the loader to unpack at 0x02010000)."""
    p = bytearray(open(PAYLOAD, "rb").read())
    assert p[4:8] == b"BTPR", "payload.bin is not the berry tools payload"
    p += bytes(-len(p) % 4)
    offs = {}
    for k in ("font", "species", "moves", "items", "baseinfo", "route119"):
        if k in assets:
            offs[k] = len(p); p += assets[k]; p += bytes(-len(p) % 4)
    when = when or datetime.datetime.now()
    dt = bytes([bcd(when.year % 100), bcd(when.month), bcd(when.day), (when.weekday() + 1) % 7,
                bcd(when.hour), bcd(when.minute), bcd(when.second), 0])
    struct.pack_into("<II", p, 8, 1, mode)
    p[16:24] = dt
    n = lambda k, size: len(assets[k]) // size if k in offs else 0
    struct.pack_into("<10I", p, 24, offs.get("font", 0), offs.get("species", 0), n("species", 11),
                     offs.get("moves", 0), n("moves", 13), offs.get("items", 0), n("items", 14), 14,
                     offs.get("baseinfo", 0) if "species" in offs else 0, offs.get("route119", 0))
    assert BASE + len(p) <= 0x02020000, "payload and assets would overlap the save buffers"
    return bytes(p)


def loader_from_berry_fix(mb):
    """The owner's Berry Fix: everything before its packed payload (header + loader), and where that is."""
    for i in range(0x100, 0x300, 4):
        if struct.unpack_from("<I", mb, i)[0] == 0x02010000:          # gCode in the loader's literal pool
            pay = struct.unpack_from("<I", mb, i - 4)[0] - 0x02000000   # gPayload just before it
            if 0x1F0 <= pay < 0x400 and mb[pay] == 0x10:
                return mb[:pay], pay
    raise ValueError("not a Berry Fix loader this tool knows (no gPayload/gCode literals)")


def build_image(mode, roms_dir, when=None, log=print):
    sys.path.insert(0, ROOT)
    import duo_events
    berry = None
    for path in sorted(glob.glob(os.path.join(roms_dir, "**", "*.gba"), recursive=True)):
        if open(path, "rb").read(0xB0)[0xAC:0xAF] in (b"BPE", b"BPR", b"BPG"):
            try:
                berry = open(duo_events.berry_fix_from_rom(path, os.path.join(ROOT, "extracted", "berry_fix")), "rb").read()
                break
            except Exception:
                continue
    if berry is None:
        raise SystemExit("An Emerald, FireRed or LeafGreen ROM is needed in the roms folder (for the Berry Fix's loader).")
    loader, at = loader_from_berry_fix(berry)
    assets = assets_from_roms(roms_dir)
    log(f"  Loader: the Berry Fix's own ({at:#x} bytes, header unchanged)")
    log("  Assets from your ROMs: " + (", ".join(k for k in ("font", "species", "moves", "items", "baseinfo", "route119") if k in assets) or "none")
        + ("" if "font" in assets else " (the built-in font is used)"))
    payload = build_payload(mode, assets, when)
    image = loader + duo_events.lz77_pack(payload)
    image += bytes(-len(image) % 16)
    assert BASE - 0x02000000 > len(image), "the packed payload would overlap where it unpacks"
    return image


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(prog="duo_events.py", description="Berry tools: the save explorer (reads only) and the clock setter")
    ap.add_argument("tool", choices=["inspect", "clock"])
    ap.add_argument("--set", metavar="'YYYY-MM-DD HH:MM'", help="clock: the time to offer (default: now, plus "
                    "about a minute for the transfer; you can still adjust it on the GBA before pressing A)")
    ap.add_argument("--roms", default=os.path.join(ROOT, "roms"), help="your ROMs (default: roms/)")
    ap.add_argument("--send", action="store_true", help="send it with the DUO (python duo_events.py multiboot ... --send)")
    a = ap.parse_args(argv)
    when = datetime.datetime.strptime(a.set, "%Y-%m-%d %H:%M") if a.set else \
        datetime.datetime.now() + datetime.timedelta(seconds=75)
    print(f"Building the {'save inspector' if a.tool == 'inspect' else 'clock setter'}...")
    img = build_image(1 if a.tool == "inspect" else 2, a.roms, when)
    out = os.path.join(ROOT, "extracted", "ready", "Save inspector.mb" if a.tool == "inspect" else "Clock setter.mb")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "wb").write(img)
    print(f"  Written: {out} ({len(img)} bytes)")
    if a.tool == "clock":
        print(f"  It will offer {when:%Y-%m-%d %H:%M}, ticking on from when the GBA starts it (adjust with the D-pad).")
    if not a.send:
        print(f"  Send it with:  python duo_events.py multiboot \"{out}\" --send   (or add --send here)")
        return
    sys.path.insert(0, ROOT)
    import duo_events
    duo_events.main(["multiboot", out, "--send"])


if __name__ == "__main__":
    main()
