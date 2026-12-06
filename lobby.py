#!/usr/bin/env python3
"""lobby.py - the Pokemon Centre lobby: a multiboot program for a GBA with no cartridge (docs/LOBBY.md).

You're inside a Pokemon Centre you can't leave, with the team you choose here, and the Cable Club's Trade
Center links to English Ruby or Sapphire on another GBA. The DUO sends the program over the link cable;
the same cable then joins the two GBAs.

    python lobby.py --pk3 A.pk3 [B.pk3 ... up to 6] --logo-from RUBY.gba         (builds lobby.mb)
    python lobby.py --pk3 A.pk3 ... --logo-from RUBY.gba --send                  (and sends it with the DUO)

--logo-from: your own cartridge's ROM file (a dump made with duo_rom.py --whole will do). Every multiboot
program's header must carry Nintendo's logo, which isn't kept in this project, so it's copied from yours
into the program you build. The .mb file stays on your PC.

Needs LLVM (clang, ld.lld, llvm-objcopy, llvm-nm), as the toolkit's other GBA programs do.
"""
import argparse, os, struct, subprocess, sys, tempfile, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
PROGRAMS = os.path.join(HERE, "firmware", "programs")
sys.path.insert(0, os.path.join(HERE, "firmware"))
sys.path.insert(0, PROGRAMS)
sys.path.insert(0, HERE)

LOAD_AT = 0x02000000
NINTENDO_LOGO_CRC = 0xD0BEB55E
MAX_IMAGE = 0x3FF40 + 0xC0


def _tool(name):
    import programs
    return programs._tool(name)


def compile_lobby(keep_elf=None):
    """The program (bytes, loaded at 0x02000000) and its symbols."""
    import programs, thumbcheck
    with tempfile.TemporaryDirectory() as work:
        o1, o2, o3, o4, o5, elf, binf = (os.path.join(work, f) for f in ("lobby.o", "crt0.o", "mix.o", "inflate.o", "colo.o", "lobby.elf", "lobby.bin"))
        flags = ["--target=armv4t-none-eabi", "-mthumb", "-Os", "-ffreestanding", "-fno-builtin", "-nostdlib",
                 "-fno-pic", "-Wall", "-Werror", "-I", PROGRAMS]
        subprocess.run([_tool("clang"), *flags, "-c", os.path.join(PROGRAMS, "lobby.c"), "-o", o1], check=True)
        subprocess.run([_tool("clang"), *flags, "-DLOBBY", "-c", os.path.join(PROGRAMS, "mix.c"), "-o", o3], check=True)
        subprocess.run([_tool("clang"), *flags, "-DINFLATE_STATE_PERSIST", "-c", os.path.join(PROGRAMS, "inflate.c"), "-o", o4], check=True)
        subprocess.run([_tool("clang"), *flags, "-DLOBBY", "-c", os.path.join(PROGRAMS, "colosseum.c"), "-o", o5], check=True)
        subprocess.run([_tool("clang"), "--target=armv4t-none-eabi", "-c", os.path.join(PROGRAMS, "lobby_crt0.s"),
                        "-o", o2], check=True)
        subprocess.run([_tool("ld.lld"), "-T", os.path.join(PROGRAMS, "lobby.ld"), o2, o1, o3, o4, o5, "-o", elf], check=True)
        subprocess.run([_tool("llvm-objcopy"), "-O", "binary", elf, binf], check=True)
        nm = subprocess.run([_tool("llvm-nm"), elf], capture_output=True, text=True, check=True).stdout
        dis = subprocess.run([_tool("llvm-objdump"), "-d", "--triple=thumbv4t-none-eabi", "--section=.image", elf],
                             capture_output=True, text=True, check=True).stdout
        image = open(binf, "rb").read()
        if keep_elf:
            import shutil; shutil.copy(elf, keep_elf)
    syms = {p[2]: int(p[0], 16) for p in (l.split() for l in nm.splitlines()) if len(p) == 3}
    # ARM7TDMI: Thumb-1 only, after the hand-written ARM at the start (lobby_crt0.s)
    import re
    bad = []
    arm_end = syms["lobby_irq_stub"] + 0x60          # (the header, start and interrupt stub are ARM code, by hand)
    for line in dis.splitlines():
        m = re.match(r"\s*([0-9a-f]+):\s+((?:[0-9a-f]{4} ?)+)\s+(\S+)", line)
        if not m or m.group(3).startswith(".") or int(m.group(1), 16) < arm_end:
            continue
        mnem, size = m.group(3).split(".")[0], len(m.group(2).replace(" ", "")) // 2
        if mnem not in thumbcheck.THUMB1 | {"adcs"} or (size == 4 and mnem != "bl"):
            bad.append(line.strip())
    if bad:
        raise SystemExit("lobby: not ARM7TDMI-compatible:\n  " + "\n  ".join(bad[:20]))
    return bytearray(image), syms


def _deflate(data):
    """Raw DEFLATE, as small as we can make it: zopfli if it's installed (pip install zopfli: about 5%
    smaller), otherwise zlib at level 9. Either way inflate.c reads it."""
    try:
        import zopfli.zopfli as Z
        return Z.compress(bytes(data), numiterations=15, gzip_mode=0)[2:-4]     # (a zlib stream: header, Adler-32 off)
    except ImportError:
        c = zlib.compressobj(9, zlib.DEFLATED, -15, 9)
        return c.compress(bytes(data)) + c.flush()


def _in_place_safe(packed, out_len, region=0x40000, margin=16):
    """After a multiboot send the packed program sits at the top of EWRAM and unpacks to its start: True
    if no write ever reaches packed bytes not yet read (zlib replays it a byte of input at a time; the
    output it gives after n bytes is the most inflate.c can have written by then)."""
    gap = ((region - len(packed)) & ~3)
    d, out = zlib.decompressobj(-15), 0
    for i in range(len(packed)):
        out += len(d.decompress(packed[i:i + 1]))
        if out + margin > gap + i:
            return False
    out += len(d.flush())
    return out == out_len


def _thumb_calls(data, end, forward=True):
    """Thumb's BL (a call) holds the distance to where it goes; the same function called from many places
    gives many different distances. Written as the place it goes instead, the calls repeat and pack
    smaller (as xz's BCJ filters do). forward: to places; else back. lobby_unpack.c undoes it."""
    d = bytearray(data)
    i = 0
    while i + 4 <= end:
        h1, h2 = d[i] | d[i + 1] << 8, d[i + 2] | d[i + 3] << 8
        if h1 & 0xF800 == 0xF000 and h2 & 0xF800 == 0xF800:
            v = (h1 & 0x7FF) << 11 | (h2 & 0x7FF)
            v = (v + ((i + 4) >> 1) if forward else v - ((i + 4) >> 1)) & 0x3FFFFF
            h1, h2 = 0xF000 | v >> 11, 0xF800 | (v & 0x7FF)
            d[i:i + 4] = bytes((h1 & 0xFF, h1 >> 8, h2 & 0xFF, h2 >> 8))
            i += 4
        else:
            i += 2
    return bytes(d)


def pack_for_sending(image, code_end):
    """The lobby as it's sent: lobby_unpack.s's header and start, the unpacker (lobby_unpack.c with
    inflate.c, for IWRAM, in ARM), then the program DEFLATE-packed. Unpacked, it's `image` byte for byte
    (checked here). Returns None if packing wouldn't help or can't be made safe."""
    with tempfile.TemporaryDirectory() as work:
        hdr_o, hdr_elf, hdr_bin = (os.path.join(work, f) for f in ("h.o", "h.elf", "h.bin"))
        subprocess.run([_tool("clang"), "--target=armv4t-none-eabi", "-c", os.path.join(PROGRAMS, "lobby_unpack.s"), "-o", hdr_o], check=True)
        subprocess.run([_tool("ld.lld"), "-T", os.path.join(PROGRAMS, "lobby_unpack_hdr.ld"), hdr_o, "-o", hdr_elf], check=True)
        subprocess.run([_tool("llvm-objcopy"), "-O", "binary", hdr_elf, hdr_bin], check=True)
        flags = ["--target=armv4t-none-eabi", "-marm", "-O2", "-ffreestanding", "-fno-builtin", "-nostdlib",
                 "-fno-pic", "-Wall", "-Werror", "-I", PROGRAMS]
        objs = []
        for src in ("lobby_unpack.c", "inflate.c"):
            o = os.path.join(work, src + ".o")
            subprocess.run([_tool("clang"), *flags, "-DINFLATE_FAST", "-c", os.path.join(PROGRAMS, src), "-o", o], check=True)
            objs.append(o)
        un_elf, un_bin = os.path.join(work, "u.elf"), os.path.join(work, "u.bin")
        subprocess.run([_tool("ld.lld"), "-T", os.path.join(PROGRAMS, "lobby_unpack.ld"), *objs, "-o", un_elf], check=True)
        subprocess.run([_tool("llvm-objcopy"), "-O", "binary", "-j", ".iwram", un_elf, un_bin], check=True)
        head, unpacker = bytearray(open(hdr_bin, "rb").read()), open(un_bin, "rb").read()
    unpacker += bytes(-len(unpacker) % 4)
    unpacker += struct.pack("<I", code_end)           # (the last word: how far the calls were rewritten)
    filtered = _thumb_calls(image, code_end)
    packed = _deflate(filtered)
    d = zlib.decompressobj(-15)
    if _thumb_calls(d.decompress(packed) + d.flush(), code_end, forward=False) != bytes(image):
        raise SystemExit("lobby: packing didn't give the program back exactly")
    if not _in_place_safe(packed, len(image)):
        print("  (sent unpacked: this program can't unpack in place after a multiboot send)")
        return None
    if head[0xDC:0xE0] != b"PACK" or head[0xC3] != 0xEA:
        raise SystemExit("lobby: lobby_unpack.s's header isn't laid out as the BIOS expects")
    head[4:0xC0] = image[4:0xC0]                      # (the program's own logo, title and checksum; our own branch at 0)
    out = bytearray(head)
    un_at = len(out); out += unpacker
    pk_at = len(out); out += packed
    out += bytes(-len(out) % 16)
    struct.pack_into("<IIIII", out, 0xC8, len(out), un_at, len(unpacker), pk_at, len(packed))
    return bytes(out)


def build(pk3_paths, logo_from, keep_elf=None, graphics_from=None, player="brendan", bases=(), box_paths=()):
    import duo_events as E
    raws = [open(p, "rb").read() for p in pk3_paths]
    if not 1 <= len(raws) <= 6:
        raise SystemExit("The lobby's team is 1 to 6 Pokemon: give one to six .pk3 files.")
    for p, raw in zip(pk3_paths, raws):
        f, problems = E.parse_pk3(raw)
        if problems:
            raise SystemExit(f"{os.path.basename(p)}: " + "; ".join(problems))
        E.uprint(f"  {os.path.basename(p)}: {E.describe_pk3(f)}")
    image, syms = compile_lobby(keep_elf)
    blob = E.build_trade_blob(raws, 0)
    at = syms["blob_words"] - LOAD_AT
    image[at:at + len(blob)] = blob
    # the Record Corner's record: your Secret Bases (if any), as the trainer of your first Pokemon
    base_files = [open(b, "rb").read() for b in bases]
    mix = bytearray(E.build_mix_blob(base_files))
    if not base_files:
        mix[1] = blob[2]; mix[4:16] = blob[4:16]          # (our gender, name and ID: the trade's trainer)
    at = syms["mix_blob_store"] - LOAD_AT
    image[at:at + len(mix)] = mix
    # the Colosseum's trainer and card (the party itself is put in at each visit: today's team)
    colo = E.build_colosseum_blob(raws)
    at = syms["colo_blob_store"] - LOAD_AT
    image[at:at + len(colo)] = colo
    rom = open(logo_from, "rb").read(0xC0)
    logo = rom[4:4 + 156]
    if zlib.crc32(logo) != NINTENDO_LOGO_CRC:
        raise SystemExit(f"{os.path.basename(logo_from)} doesn't start with a GBA cartridge header (no logo found).")
    image[4:4 + 156] = logo
    image[0xBD] = (-(sum(image[0xA0:0xBD]) + 0x19)) & 0xFF
    # the rooms and people, right after the program: the owner's ROM's, or this project's own drawings
    import lobby_pack
    assert len(image) == syms["__image_end"] - LOAD_AT
    box_raws = [open(p, "rb").read() for p in box_paths]
    if len(box_raws) > 30:
        raise SystemExit("The lobby's PC holds up to 30 Pokemon.")
    for p, raw in zip(box_paths, box_raws):
        f, problems = E.parse_pk3(raw)
        if problems:
            raise SystemExit(f"{os.path.basename(p)}: " + "; ".join(problems))
        E.uprint(f"  in the PC: {os.path.basename(p)}: {E.describe_pk3(f)}")
    box = [E.pk3_party_form(r) for r in box_raws]
    team = [(E.parse_pk3(r)[0]["species"], bool(E.parse_pk3(r)[0]["shiny"])) for r in raws + box_raws]
    image += (lobby_pack.rom_pack(graphics_from, player, team, box) if graphics_from else lobby_pack.own_pack(box))
    image += bytes(-len(image) % 16)
    struct.pack_into("<I", image, 0xC8, len(image))
    if len(image) > MAX_IMAGE:
        raise SystemExit(f"The lobby is {len(image)} bytes: more than a multiboot program can be.")
    # while it runs it also needs, above itself, its snapshot (lobby.ld: __snap_start..__snap_end) and the
    # icons' buffer (8 KB, lobby.c ICONBUF): all of it inside the 256 KB of EWRAM
    need = ((len(image) + 15) & ~15) + (syms["__snap_end"] - syms["__snap_start"]) + 8192
    if need > 0x40000:
        raise SystemExit(f"The lobby needs {need} bytes of EWRAM while it runs: more than the 262,144 there are.")
    print(f"  In EWRAM while it runs: {need:,} bytes of 262,144 ({0x40000 - need:,} to spare).")
    return bytes(image), syms["__image_end"] - LOAD_AT


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog="\n".join(__doc__.splitlines()[2:]))
    ap.add_argument("--pk3", nargs="+", required=True, help="the team: 1 to 6 .pk3 files (the first is shown as the trainer)")
    ap.add_argument("--logo-from", required=True, help="your own GBA ROM file, for the header's logo")
    ap.add_argument("--graphics-from", metavar="ROM.gba",
                    help="your own English Ruby or Sapphire ROM: the real Pokemon Centre, Cable Club and people "
                         "(read when you build; only the built program holds them). Without it, the lobby's own drawings")
    ap.add_argument("--base", nargs="*", default=[], metavar="FILE.sb3",
                    help="Secret Bases to bring to the Record Corner (up to 20; the first is yours)")
    ap.add_argument("--box", nargs="*", default=[], metavar="FILE.pk3",
                    help="Pokemon in the lobby's PC (up to 30): swap them into your team between visits")
    ap.add_argument("--player", choices=("brendan", "may"), default="brendan", help="with --graphics-from: who you are")
    ap.add_argument("--out", default=os.path.join(HERE, "lobby.mb"), help="where to write the program (default lobby.mb)")
    ap.add_argument("--elf", help=argparse.SUPPRESS)          # (tests: keep the linked program, for its symbols)
    ap.add_argument("--send", action="store_true", help="then send it with the DUO (python duo_events.py multiboot FILE --send)")
    ap.add_argument("--unpacked", action="store_true", help="write the program as it runs, not packed for sending")
    a = ap.parse_args(argv)
    image, code_end = build(a.pk3, a.logo_from, a.elf, a.graphics_from, a.player, a.base, a.box)
    sent = None if a.unpacked else pack_for_sending(image, code_end)
    open(a.out, "wb").write(sent or image)
    print(f"Built {a.out}: {len(image):,} bytes ({len(image) / 1024:.1f} KB of the 256 KB a multiboot program may use).")
    if sent:
        print(f"  Packed for sending: {len(sent):,} bytes ({100 * len(sent) // len(image)}% of that); it unpacks itself on the GBA.")
    if a.send:
        print("Sending it with the DUO: link cable from the DUO's GBA (purple plug) to the other GBA, which has no cartridge.")
        return subprocess.call([sys.executable, os.path.join(HERE, "duo_events.py"), "multiboot", a.out, "--send"])
    print("Send it with:  python duo_events.py multiboot " + os.path.basename(a.out) + " --send")
    return 0


if __name__ == "__main__":
    sys.exit(main())
