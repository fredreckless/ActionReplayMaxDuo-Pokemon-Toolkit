#!/usr/bin/env python3
"""List/extract a Nintendo U8 archive (magic 55AA382D). Header: u32 root node offset,
u32 nodes+strings size, u32 data offset. Nodes: 12 bytes (u8 type 1=dir, u24 name offset,
u32 data offset / parent, u32 size / next). Usage: u8.py ARCHIVE [OUTDIR]"""
import sys, struct, os
def entries(buf):
    assert buf[:4] == b'\x55\xAA\x38\x2D', 'not U8'
    root = struct.unpack_from('>I', buf, 4)[0]
    n = struct.unpack_from('>I', buf, root + 8)[0]
    st = root + n * 12
    stack = [(n, '')]
    for i in range(1, n):
        while stack and i >= stack[-1][0]: stack.pop()
        t, a, b = struct.unpack_from('>III', buf, root + i * 12)
        no = t & 0xFFFFFF
        nm = buf[st + no:buf.index(b'\0', st + no)].decode('latin-1')
        pre = stack[-1][1] if stack else ''
        if t >> 24: stack.append((b, pre + nm + '/'))
        else: yield pre + nm, a, b
if __name__ == '__main__':
    buf = open(sys.argv[1], 'rb').read()
    out = sys.argv[2] if len(sys.argv) > 2 else None
    for p, o, l in entries(buf):
        d = buf[o:o + l]
        print('%8x %8d %s  %s' % (o, l, p, d[:8].hex()))
        if out:
            fp = os.path.join(out, p); os.makedirs(os.path.dirname(fp), exist_ok=True)
            open(fp, 'wb').write(d)
