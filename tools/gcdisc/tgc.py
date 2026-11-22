#!/usr/bin/env python3
"""List/extract files from a TGC (embedded GameCube disc) inside a .ciso, read-only.
TGC header (u32 BE): 0x00 magic AE0F38A2, 0x08 header size, 0x10 FST offset, 0x14 FST size,
0x1C DOL offset, 0x20 DOL size, 0x24 file-area real offset, 0x34 file-area virtual offset.
A file's real offset = FST offset - virtual + real (checked: MvOpening.h4m then starts 'HVQM4 1.5')."""
import sys, struct, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ciso import CisoDisc

def tgc_files(d, base):
    h = d.read(base, 0x40)
    assert struct.unpack_from('>I', h, 0)[0] == 0xAE0F38A2, 'not a TGC'
    fo, fs = struct.unpack_from('>II', h, 0x10)
    dol, dols = struct.unpack_from('>II', h, 0x1C)
    real = struct.unpack_from('>I', h, 0x24)[0]
    virt = struct.unpack_from('>I', h, 0x34)[0]
    fst = d.read(base + fo, fs)
    count = struct.unpack_from('>I', fst, 8)[0]; st = count * 12
    out = [('__main.dol', base + dol, dols)]
    stack = [(count, '')]
    for i in range(1, count):
        while stack and i >= stack[-1][0]: stack.pop()
        w0, a, b = struct.unpack_from('>III', fst, i * 12)
        no = w0 & 0xFFFFFF
        nm = fst[st + no:fst.index(b'\0', st + no)].decode('latin-1')
        pre = stack[-1][1] if stack else ''
        if w0 >> 24: stack.append((b, pre + nm + '/'))
        else: out.append((pre + nm, base + a - virt + real, b))
    return out

if __name__ == '__main__':
    ciso, tgcname, outdir = sys.argv[1], sys.argv[2], sys.argv[3]
    want = set(sys.argv[4:])
    d = CisoDisc(ciso)
    base = [o for p, o, l in d.files() if p == tgcname][0]
    for p, o, l in tgc_files(d, base):
        mark = ''
        if p in want:
            os.makedirs(outdir, exist_ok=True)
            with open(os.path.join(outdir, p.replace('/', '_')), 'wb') as f: f.write(d.read(o, l))
            mark = '  -> extracted'
        print('%10x %10d %s%s' % (o, l, p, mark))
