#!/usr/bin/env python3
"""Run duo_events.multiboot_image (the header/size checks `duo_events.py multiboot` makes before path A
sends anything) over every candidate GBA program extracted from the discs, plus the raw header facts.
Nothing is sent anywhere.   Usage: mbcheck.py [FILE...]   (default: all extracted candidates)"""
import os, sys, glob, zlib, hashlib, struct
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
import duo_events as W
files = sys.argv[1:] or sorted(
    glob.glob(os.path.join(ROOT, 'extracted', 'colosseum_bonus_usa', 'pokedownload', 'client*.bin')) +
    glob.glob(os.path.join(ROOT, 'extracted', 'colosseum_usa', '*.bin')) +
    glob.glob(os.path.join(ROOT, 'extracted', 'xd_eur', '*.bin')) +
    glob.glob(os.path.join(ROOT, 'extracted', 'box_eur', '*', '*', 'agbbin.bin')) +
    glob.glob(os.path.join(ROOT, 'extracted', 'channel_eur', '*.bin')))
for f in files:
    d = open(f, 'rb').read()
    logo = zlib.crc32(d[4:160]) == W.NINTENDO_LOGO_CRC
    chk = (sum(d[0xA0:0xBD]) + 0x19 + d[0xBD]) & 0xFF == 0
    try:
        W.multiboot_image(f); verdict = 'accepted'
    except Exception as e:
        verdict = 'REJECTED: ' + str(e).split(': ', 1)[-1][:90]
    print(f"{os.path.relpath(f, ROOT):70s} {len(d):7d}  code={d[0xAC:0xB0]!r:9s} logo={'ok' if logo else 'BAD'} "
          f"chk={'ok' if chk else 'bad'} md5={hashlib.md5(d).hexdigest()[:8]}  {verdict}")
