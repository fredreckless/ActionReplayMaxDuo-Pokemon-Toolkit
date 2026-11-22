#!/usr/bin/env python3
"""Make the "GameCube handshake skipped" variant of any of the Bonus Disc's GBA programs (client.bin,
client.2003_1112.bin, sample0519.bin) - prepared for path A, never sent.

    python tools/gcdisc/skip_handshake.py IN.bin OUT.bin

All three use the same loader: ARM code at 0x144 does RegisterRamReset, then LZ77UnCompWram from the
address in the literal at 0x170 to the one at 0x174 (client.bin: 0x02000278 -> 0x02010000; sample0519:
-> 0x02018000), and jumps there. The unpacked program contains the same JOY bus handshake function as
client.bin (found by its first 24 bytes, the ones at client.bin's 0x020139DC) and calls it exactly once.
That one BL becomes two Thumb NOPs; the program is re-packed (round trip checked); header and loader
stay byte for byte. Anything not matching these expectations is refused.
"""
import hashlib, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lz10 import lz10
from pathA_client import lz10_pack

HANDSHAKE_HEAD = bytes.fromhex("30b500250a4a10880721084310800948058008480088031c")
NOPS = bytes.fromhex("C046C046")


def bl_target(d, a, base):
    hi, lo = struct.unpack_from("<HH", d, a)
    if hi >> 11 != 0x1E or lo >> 11 != 0x1F:
        return None
    off = (hi & 0x7FF) << 12 | (lo & 0x7FF) << 1
    if off & 0x400000:
        off -= 0x800000
    return base + a + 4 + off


def make(img):
    src, dst = struct.unpack_from("<II", img, 0x170)
    assert img[0xC0:0xC4] == bytes.fromhex("1f0000ea") and 0x02000000 <= src < 0x02040000, "not the Bonus Disc loader"
    lz_at = src - 0x02000000
    body, used = lz10(img, lz_at)
    h = body.find(HANDSHAKE_HEAD)
    assert h >= 0 and body.find(HANDSHAKE_HEAD, h + 1) < 0, "handshake function not found exactly once"
    target = dst + h
    calls = [a for a in range(0, len(body) - 3, 2) if bl_target(body, a, dst) == target]
    assert len(calls) == 1, f"expected one call to the handshake, found {len(calls)}"
    a = calls[0]
    new = body[:a] + NOPS + body[a + 4:]
    packed = lz10_pack(new)
    assert lz10(packed, 0)[0] == new
    out = img[:lz_at] + packed
    out += bytes(-len(out) % 4)
    assert 0x02000000 + len(out) <= dst, "the packed program would overlap where it unpacks"
    return out, target, dst + a


if __name__ == "__main__":
    img = open(sys.argv[1], "rb").read()
    out, target, call = make(img)
    open(sys.argv[2], "wb").write(out)
    print(f"{os.path.basename(sys.argv[2])}: handshake at {target:#x}, its call at {call:#x} -> NOPs; "
          f"{len(out)} bytes, md5 {hashlib.md5(out).hexdigest()}")
