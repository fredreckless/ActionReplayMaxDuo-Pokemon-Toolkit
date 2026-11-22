#!/usr/bin/env python3
"""Read-only access to a GameCube disc stored as a .ciso image, plus its FST.

CISO layout (as written by common GameCube dumping/conversion tools):
  0x0000  'CISO'
  0x0004  u32 LE block size
  0x0008  0x7FF8-byte block map: 1 = block stored, 0 = block absent (all zero)
  0x8000  stored blocks, in order
GCM (disc) layout used here: 0x0000 game ID (6 bytes), 0x0020 title,
0x0420 DOL offset, 0x0424 FST offset, 0x0428 FST size (all u32 BE).
FST: 12-byte entries (u8 is_dir, u24 name offset, u32 offset/parent, u32 length/next),
root entry's 'next' = entry count; the string table follows the entries.
The .ciso is only ever opened for reading.
"""
import struct, sys

class CisoDisc:
    def __init__(self, path):
        self.f = open(path, 'rb')
        hdr = self.f.read(0x8000)
        if hdr[:4] != b'CISO':
            raise ValueError('not a CISO file: %r' % hdr[:4])
        self.bs = struct.unpack_from('<I', hdr, 4)[0]
        bmap = hdr[8:0x8000]
        self.index = {}
        n = 0
        for i, b in enumerate(bmap):
            if b:
                self.index[i] = n; n += 1
        self.nblocks = len(bmap)
    def read(self, off, size):
        out = bytearray()
        while size > 0:
            blk, inner = divmod(off, self.bs)
            take = min(size, self.bs - inner)
            if blk in self.index:
                self.f.seek(0x8000 + self.index[blk] * self.bs + inner)
                d = self.f.read(take)
                out += d + b'\0' * (take - len(d))
            else:
                out += b'\0' * take
            off += take; size -= take
        return bytes(out)
    def header(self):
        h = self.read(0, 0x440)
        return dict(game_id=h[:6].decode('ascii', 'replace'),
                    title=h[0x20:0x60].split(b'\0')[0].decode('latin-1'),
                    dol=struct.unpack_from('>I', h, 0x420)[0],
                    fst=struct.unpack_from('>I', h, 0x424)[0],
                    fst_size=struct.unpack_from('>I', h, 0x428)[0])
    def files(self):
        """Yield (path, disc_offset, length) for every file in the FST."""
        h = self.header()
        fst = self.read(h['fst'], h['fst_size'])
        count = struct.unpack_from('>I', fst, 8)[0]
        strtab = count * 12
        def name(i):
            no = struct.unpack_from('>I', fst, i * 12)[0] & 0xFFFFFF
            e = fst.index(b'\0', strtab + no)
            return fst[strtab + no:e].decode('latin-1')
        stack = [(count, '')]
        i = 1
        while i < count:
            while stack and i >= stack[-1][0]:
                stack.pop()
            w0, a, b = struct.unpack_from('>III', fst, i * 12)
            prefix = stack[-1][1] if stack else ''
            if w0 >> 24:
                stack.append((b, prefix + name(i) + '/'))
            else:
                yield prefix + name(i), a, b
            i += 1

if __name__ == '__main__':
    d = CisoDisc(sys.argv[1])
    print(d.header(), 'block size', hex(d.bs), 'stored blocks', len(d.index))
    for p, o, l in d.files():
        print('%10x %10d %s' % (o, l, p))
