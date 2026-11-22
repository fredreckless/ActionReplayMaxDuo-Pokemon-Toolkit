#!/usr/bin/env python3
"""List / extract a Nintendo RARC archive (read only on input); Yaz0-compressed members are
decompressed too (written as NAME, raw kept as NAME.yaz0).
Usage: rarc.py ARC [OUTDIR]"""
import struct, sys, os

def yaz0(d):
    assert d[:4] == b'Yaz0'
    n = struct.unpack_from('>I', d, 4)[0]; out = bytearray(); i = 16
    while len(out) < n:
        code = d[i]; i += 1
        for b in range(8):
            if len(out) >= n: break
            if code & (0x80 >> b):
                out.append(d[i]); i += 1
            else:
                b1, b2 = d[i], d[i+1]; i += 2
                dist = ((b1 & 0xF) << 8 | b2) + 1
                if b1 >> 4: cnt = (b1 >> 4) + 2
                else: cnt = d[i] + 0x12; i += 1
                for _ in range(cnt): out.append(out[-dist])
    return bytes(out)

def rarc(d):
    assert d[:4] == b'RARC', d[:4]
    hdr = struct.unpack_from('>IIIIIII', d, 4)  # size, hdrsize, dataoff, datalen, ...
    data0 = 0x20 + hdr[2]
    nn, noff, ne, eoff, ssz, soff = struct.unpack_from('>IIIIII', d, 0x20)
    noff += 0x20; eoff += 0x20; soff += 0x20
    s = lambda o: d[soff+o:d.index(b'\0', soff+o)].decode('latin-1')
    nodes = []
    for i in range(nn):
        typ, no, h, cnt, first = struct.unpack_from('>4sIHHI', d, noff + i*16)
        nodes.append((typ, s(no), cnt, first))
    out = []
    def walk(ni, path):
        typ, name, cnt, first = nodes[ni]
        for j in range(first, first+cnt):
            fid, h, flags, no, a, sz = struct.unpack_from('>HHHHII', d, eoff + j*20)
            n = s(no)
            if n in ('.', '..'): continue
            if fid == 0xFFFF or (flags & 0x200):  # directory
                walk(a, path + n + '/')
            else:
                out.append((path + n, data0 + a, sz))
    walk(0, nodes[0][1] + '/')
    return out

if __name__ == '__main__':
    d = open(sys.argv[1], 'rb').read()
    for p, o, l in rarc(d):
        blob = d[o:o+l]
        print('%8x %8d %s %s' % (o, l, p, blob[:4]))
        if len(sys.argv) > 2:
            fp = os.path.join(sys.argv[2], p); os.makedirs(os.path.dirname(fp), exist_ok=True)
            if blob[:4] == b'Yaz0':
                open(fp + '.yaz0', 'wb').write(blob); blob = yaz0(blob)
                print('         -> Yaz0 unpacked %d' % len(blob))
            open(fp, 'wb').write(blob)
