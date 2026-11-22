#!/usr/bin/env python3
"""Scan a .ciso disc (read-only) for GBA ROM/multiboot headers.
A GBA header has the Nintendo logo at +0x04 (156 bytes; we match its first 16)
and, at +0xB2, the fixed byte 0x96. Prints disc offset, the file it falls in,
the entry branch at +0, title (+0xA0), game code (+0xAC) and header checksum validity."""
import sys, struct
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from ciso import CisoDisc
LOGO16 = bytes.fromhex('24FFAE51699AA2213D84820A84E409AD')
def main(path):
    d = CisoDisc(path)
    files = sorted(d.files(), key=lambda t: t[1])
    def where(off):
        for p, o, l in files:
            if o <= off < o + l: return '%s+0x%x' % (p, off - o)
        return '(outside FST)'
    total = max(d.index) + 1
    hits = []
    tail = b''
    for blk in range(total):
        if blk not in d.index:
            tail = b''; continue
        base = blk * d.bs
        data = tail + d.read(base, d.bs)
        start = base - len(tail)
        i = data.find(LOGO16)
        while i >= 0:
            hits.append(start + i - 4)
            i = data.find(LOGO16, i + 1)
        tail = data[-32:]
    for h in sorted(set(hits)):
        hd = d.read(h, 0xC0)
        chk = (-(sum(hd[0xA0:0xBD]) + 0x19)) & 0xFF
        print('0x%09x %-40s b0=%08x title=%r code=%r fixed96=%s chk=%s' % (
            h, where(h), struct.unpack_from('<I', hd, 0)[0], hd[0xA0:0xAC], hd[0xAC:0xB0],
            hd[0xB2] == 0x96, 'ok' if chk == hd[0xBD] else 'bad'))
    print('hits:', len(set(hits)))
if __name__ == '__main__':
    main(sys.argv[1])
