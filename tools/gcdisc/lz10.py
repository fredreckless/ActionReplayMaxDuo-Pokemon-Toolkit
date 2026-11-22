#!/usr/bin/env python3
"""GBA BIOS LZ77 (type 0x10) decompressor, per GBATEK 'LZ77UnCompWram'.
Usage: lz10.py IN OFFSET OUT  -> writes decompressed data, prints sizes."""
import sys, struct
def lz10(b, off=0):
    hdr = struct.unpack_from('<I', b, off)[0]
    assert hdr & 0xFF == 0x10, 'not LZ77 type 10'
    size = hdr >> 8; out = bytearray(); p = off + 4
    while len(out) < size:
        flags = b[p]; p += 1
        for bit in range(8):
            if len(out) >= size: break
            if flags & (0x80 >> bit):
                x = (b[p] << 8) | b[p + 1]; p += 2
                n = (x >> 12) + 3; disp = (x & 0xFFF) + 1
                for _ in range(n): out.append(out[-disp])
            else:
                out.append(b[p]); p += 1
    return bytes(out[:size]), p - off
if __name__ == '__main__':
    b = open(sys.argv[1], 'rb').read()
    data, used = lz10(b, int(sys.argv[2], 0))
    open(sys.argv[3], 'wb').write(data)
    print('compressed %d bytes -> %d bytes' % (used, len(data)))
