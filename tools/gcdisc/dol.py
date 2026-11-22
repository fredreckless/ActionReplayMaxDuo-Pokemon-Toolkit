"""Read a GameCube .dol (read only): section table, address<->file offset mapping,
PowerPC disassembly helpers and string/xref search.  Used for the GameCube side of
the GBA link (which GBA library calls the disc makes, and in what order)."""
import struct, sys

class Dol:
    def __init__(self, path):
        self.data = open(path, 'rb').read()
        d = self.data
        self.secs = []  # (kind, idx, off, addr, size)
        for i in range(18):
            off = struct.unpack_from('>I', d, i*4)[0]
            addr = struct.unpack_from('>I', d, 0x48 + i*4)[0]
            size = struct.unpack_from('>I', d, 0x90 + i*4)[0]
            if size:
                self.secs.append(('T' if i < 7 else 'D', i if i < 7 else i-7, off, addr, size))
        self.bss = struct.unpack_from('>II', d, 0xD8)
        self.entry = struct.unpack_from('>I', d, 0xE0)[0]

    def a2o(self, a):
        for k, i, off, addr, size in self.secs:
            if addr <= a < addr+size:
                return off + a - addr
        return None

    def o2a(self, o):
        for k, i, off, addr, size in self.secs:
            if off <= o < off+size:
                return addr + o - off
        return None

    def text(self):
        return [(addr, self.data[off:off+size]) for k, i, off, addr, size in self.secs if k == 'T']

    def u32(self, a):
        return struct.unpack_from('>I', self.data, self.a2o(a))[0]

    def cstr(self, a, n=200):
        o = self.a2o(a); e = self.data.find(b'\0', o, o+n)
        return self.data[o:e].decode('latin-1')

def disasm(dol, start, count=None, end=None):
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_PPC, capstone.CS_MODE_32 | capstone.CS_MODE_BIG_ENDIAN)
    o = dol.a2o(start)
    stop = (dol.a2o(end) if end else o + 4*count)
    for ins in md.disasm(dol.data[o:stop], start):
        yield ins

def xrefs_to(dol, target):
    """Find lis rX,hi / addi|ori|lwz|... rY,rX,lo pairs (within 64 instructions) and bl calls to target."""
    hi_a = (target + 0x8000) >> 16 & 0xFFFF; lo_a = target & 0xFFFF
    hi_o = target >> 16
    out = []
    for base, blob in dol.text():
        n = len(blob)//4
        w = struct.unpack('>%dI' % n, blob[:n*4])
        for i, x in enumerate(w):
            op = x >> 26
            if op == 18 and (x & 3) == 1:  # bl
                li = x & 0x03FFFFFC
                if li & 0x02000000: li -= 0x04000000
                if base + 4*i + li == target:
                    out.append((base+4*i, 'bl'))
            if op == 15 and ((x >> 16) & 31) == 0:  # lis rD
                rd = (x >> 21) & 31; imm = x & 0xFFFF
                for j in range(i+1, min(n, i+64)):
                    y = w[j]; op2 = y >> 26; ra = (y >> 16) & 31
                    if ra != rd: continue
                    lo = y & 0xFFFF
                    if op2 == 14 and imm == hi_a and lo == lo_a:  # addi
                        out.append((base+4*i, 'lis/addi')); break
                    if op2 == 24 and imm == hi_o and lo == lo_a:  # ori
                        out.append((base+4*i, 'lis/ori')); break
                    if op2 in (32,34,36,38,40,44,48,50,52,54) and imm == hi_a and lo == lo_a:
                        out.append((base+4*i, 'lis/ldst')); break
    return out

def find_func_start(dol, a):
    """Walk back to the nearest 'stwu r1,-X(r1)' (function prologue)."""
    while True:
        x = dol.u32(a)
        if (x & 0xFFFF0000) == 0x94210000 and (x & 0x8000):
            # include a preceding 'mflr r0' / 'stw r0,4(r1)'
            while dol.u32(a-4) in (0x7C0802A6, 0x90010004):
                a -= 4
            return a
        a -= 4

if __name__ == '__main__':
    d = Dol(sys.argv[1])
    for s in d.secs: print('%s%d off=%06X addr=%08X size=%06X' % s)
    print('bss %08X+%X entry %08X' % (d.bss + (d.entry,)))

R13 = None; R2 = None
def sda_bases(dol):
    """Read r13/r2 from __init_registers (lis/ori pairs near the entry point)."""
    regs = {}
    for ins in disasm(dol, dol.entry, 200):
        pass
    import capstone
    for base, blob in dol.text():
        for i in range(0, min(len(blob), 0x4000), 4):
            x = struct.unpack_from('>I', blob, i)[0]
            if x >> 26 == 15 and ((x >> 16) & 31) == 0 and ((x >> 21) & 31) in (2, 13):
                y = struct.unpack_from('>I', blob, i+4)[0]
                if y >> 26 == 24:
                    regs[(x >> 21) & 31] = ((x & 0xFFFF) << 16) | (y & 0xFFFF)
    return regs.get(13), regs.get(2)

def sda_xrefs(dol, target, reg=13, base=None):
    """D-form instructions (addi/lwz/stw/...) using rA=reg with base+simm == target."""
    out = []
    for b, blob in dol.text():
        n = len(blob)//4
        w = struct.unpack('>%dI' % n, blob[:n*4])
        for i, x in enumerate(w):
            op = x >> 26
            if op in (14, 32, 34, 36, 38, 40, 42, 44, 48, 50, 52, 54) and ((x >> 16) & 31) == reg:
                simm = x & 0xFFFF
                if simm & 0x8000: simm -= 0x10000
                if (base + simm) & 0xFFFFFFFF == target:
                    out.append(b + 4*i)
    return out
