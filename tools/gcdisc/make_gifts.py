#!/usr/bin/env python3
"""From your own discs and cartridges, make every gift program the DUO can send over the link cable, in
one step, into one folder (read only on the originals; nothing is sent).

    python tools/gcdisc/make_gifts.py ROMS_DIR [OUT_DIR=extracted/ready] [--channel-seed 0x2dd9e1b]

What it looks for in ROMS_DIR (searched recursively; discs by their game ID, cartridges by header code):
  Colosseum Bonus Disc (PC6E01)  -> the three Jirachi programs from tgc/pokedownload.tgc, each with the
                                    GameCube handshake skipped (skip_handshake.py): WISHMKR (client.bin),
                                    METEOR (client.2003_1112.bin), Negaiboshi (sample0519.bin, Japanese)
  Pokemon Channel (GPAP01)       -> Channel's own Jirachi (channel_jirachi.py, run from the disc's DOL)
                                    and pokechan.bin made standalone around it (make_pokechan_variant.py)
  Emerald / FireRed / LeafGreen  -> the Berry Program fix in that cartridge's language
                                    (duo_events.berry_fix_from_rom), one per language
It writes OUT_DIR/README.txt saying which cartridge each program is for, and how to send it."""
import glob, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE); sys.path.insert(0, ROOT)
from ciso import CisoDisc
from tgc import tgc_files

LANG = {"E": "English", "D": "German", "F": "French", "I": "Italian", "S": "Spanish", "J": "Japanese"}


def run(*args):
    r = subprocess.run([sys.executable, *args], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"failed: {' '.join(args)}\n{r.stdout}{r.stderr}")
    return r.stdout.strip()


def build(roms, out=None, seed="0x2dd9e1b", quiet=False):
    """Make every gift into OUT (default extracted/ready); returns [(file name, for whom, what, seconds)]."""
    out = out or os.path.join(ROOT, "extracted", "ready")
    os.makedirs(out, exist_ok=True)
    work = os.path.join(out, "work"); os.makedirs(work, exist_ok=True)
    notes = []
    for path in sorted(glob.glob(os.path.join(roms, "**", "*.ciso"), recursive=True)):
        d = CisoDisc(path); gid = d.read(0, 6).decode("latin1")
        if gid == "PC6E01":
            base = [o for p, o, l in d.files() if p == "tgc/pokedownload.tgc"][0]
            files = {p: (o, l) for p, o, l in tgc_files(d, base)}
            for src, name, who in (("client.bin", "Jirachi WISHMKR", "North American (USA) Ruby or Sapphire only"),
                                   ("client.2003_1112.bin", "Jirachi METEOR (prototype)", "North American (USA) Ruby or Sapphire only"),
                                   ("sample0519.bin", "Jirachi Negaiboshi", "Japanese Ruby or Sapphire")):
                o, l = files[src]
                raw = os.path.join(work, src); open(raw, "wb").write(d.read(o, l))
                dst = os.path.join(out, f"{name}.bin")
                run(os.path.join(HERE, "skip_handshake.py"), raw, dst)
                notes.append((os.path.basename(dst), who, "Bonus Disc program, GameCube handshake skipped"))
        elif gid == "GPAP01":
            pc = [(o, l) for p, o, l in d.files() if p.rsplit("/", 1)[-1] == "pokechan.bin"][0]
            raw = os.path.join(work, "pokechan.bin"); open(raw, "wb").write(d.read(*pc))
            dol = os.path.join(work, "Channel.main.dol"); run(os.path.join(HERE, "getdol.py"), path, dol)
            pk3 = os.path.join(out, f"CHANNEL Jirachi (English, seed {seed}).pk3")
            dst = os.path.join(out, "Jirachi CHANNEL (standalone).bin")
            try:                                   # (needs unicorn, capstone and keystone: the emulator, disassembler, assembler)
                run(os.path.join(HERE, "channel_jirachi.py"), dol, "--seed", seed, "--lang", "0", "--out", pk3)   # 0 = English
                run(os.path.join(HERE, "make_pokechan_variant.py"), raw, dol, pk3, dst)
            except SystemExit as e:
                import re
                missing = sorted(set(re.findall(r"No module named '(\w+)'", str(e))))
                if not missing:
                    raise
                pipname = {"keystone": "keystone-engine"}
                hint = "python -m pip install unicorn capstone keystone-engine"
                if not os.path.exists(dst):
                    print(f"  (Channel's Jirachi skipped: needs {', '.join(missing)} - {hint})")
                    continue
                print(f"  (Channel's Jirachi: kept the copy made earlier; to remake it: {hint})")
            notes.append((os.path.basename(dst), "Ruby or Sapphire (pictures in English)",
                          f"Channel's program around a Jirachi made by Channel's own code (seed {seed}); "
                          "the .pk3 can also be traded with duo_events.py trade --pk3"))
    import duo_events
    seen = set()
    for path in sorted(glob.glob(os.path.join(roms, "**", "*.gba"), recursive=True)):
        h = open(path, "rb").read(0xB0)
        if h[0xAC:0xAF] not in (b"BPE", b"BPR", b"BPG") or h[0xAF:0xB0].decode() in seen:
            continue
        lang = h[0xAF:0xB0].decode()
        try:
            mb = duo_events.berry_fix_from_rom(path, out)
        except Exception as e:
            print(f"  (no Berry Fix taken from {os.path.basename(path)}: {e})"); continue
        seen.add(lang)
        notes.append((os.path.basename(mb), f"{LANG.get(lang, lang)} Ruby or Sapphire (first revisions)",
                      "Berry Program fix; may move the cartridge clock on, or reset the Pacifidlog TM day"))
    from catalogue import entry_kind                       # (23 Nov) the BIOS writes 0xC4/0xC5 on the link cable
    for n, who, what in notes:
        b = open(os.path.join(out, n), "rb").read()
        if "safe" not in entry_kind(b):
            raise SystemExit(f"{n}: {entry_kind(b)} - it would crash after a link-cable send")
    with open(os.path.join(out, "README.txt"), "w", encoding="utf-8") as f:
        f.write("Gift programs made from your own discs and cartridges (do not share them: Nintendo's code).\n"
                "Send one with:  python duo_events.py multiboot \"<file>\" --send\n"
                "then switch the other GBA on holding START+SELECT, with the cartridge named below in it.\n"
                "Back up the save first (python maxduo_saves.py --gba-save).\n\n")
        for n, who, what in notes:
            size = os.path.getsize(os.path.join(out, n))
            secs = (size - 0xC0) / 2 * 0.0004                     # ~0.40 ms per 16-bit half (5 scanlines + BIOS gap)
            f.write(f"{n}\n    for: {who}\n    what: {what}\n"
                    f"    the BIOS send itself takes about {secs:.0f} s (the DUO doesn't answer the PC meanwhile)\n\n")
    result = [(n, who, what, (os.path.getsize(os.path.join(out, n)) - 0xC0) / 2 * 0.0004) for n, who, what in notes]
    if not quiet:
        for n, who, _, _ in result:
            print(f"  {n:45}  for {who}")
        print(f"{len(result)} programs in {out} (see README.txt)")
    return result


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    seed = sys.argv[sys.argv.index("--channel-seed") + 1] if "--channel-seed" in sys.argv else "0x2dd9e1b"
    build(a[0], a[1] if len(a) > 1 else None, seed)


if __name__ == "__main__":
    main()
