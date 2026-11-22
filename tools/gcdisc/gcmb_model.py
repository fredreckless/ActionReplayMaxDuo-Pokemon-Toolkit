"""Word-level model of the GameCube -> GBA "GCMB" boot used by the Colosseum Bonus Disc.

GameCube side: transcribed from the disc's own code (__main.dol of tgc/pokedownload.tgc,
function 0x800100C4; listing in extracted/.../disasm/gc_joyboot.txt).
GBA side: transcribed from pret's libgcnmultiboot.s (the copy inside Ruby/Sapphire/Emerald).

It checks, without hardware, that the two sides agree: every magic byte, the key checks, the
encryption, the size word and the boot key - and that the GBA ends up with the program byte for byte.
Then it models the "PKEG" exchange and the result word, decoded the way the disc decodes it.
Timing and electrical behaviour are NOT modelled (that is what a capture would measure).

JOY bus byte order (GBATEK): JOY_TRANS/JOY_RECV words travel low byte first, so the GameCube's
big-endian GBARead/GBAWrite buffers hold the byte-reversed word; the disc uses stwbrx/byte swaps
exactly where that is needed (noted below).
usage: python gcmb_model.py client.bin [seed]
"""
import struct, sys, random

M = 0xFFFFFFFF
def bswap(x): return struct.unpack('<I', struct.pack('>I', x))[0]
def h32(h, v):                     # GameCubeMultiBoot_Hash / the GC's unrolled loop: poly 0xA1C1
    h = (h ^ v) & M
    for _ in range(32):
        h = (h >> 1) ^ 0xA1C1 if h & 1 else h >> 1
    return h
def popc(x): return bin(x).count('1')
KAWA = 0x6177614B

class GbaGcmb:
    """GBA side (libgcnmultiboot), driven by JOY bus commands. Values are the GBA's own u32s."""
    def __init__(self, vcount, counter2):
        self.vcount, self.counter2 = vcount, counter2
        self.state = 'idle'; self.trans = 0; self.joystat = 0; self.mem = bytearray()
        self.keyb = 0; self.progress = 0; self.log = []
    # JOY reset (0xFF) -> GameCubeMultiBoot_BeginHandshake
    def reset(self):
        self.trans = struct.unpack('<I', b'AXVE')[0]; self.joystat = 0x10
        self.keyb = self.vcount << 8           # KEYB+1 = saved VCount
        self.state = 'sent_code'
    def read(self):                            # master reads JOY_TRANS (cmd 0x14)
        v = self.trans
        if self.state == 'counter2_or_keyc':
            v = self.keyc_deriv if self.keyc_deriv else ((self.counter2 << 8) + 0xCC) & M
        return v
    def write(self, v):                        # master writes JOY_RECV (cmd 0x15)
        s = self.state
        if s == 'sent_code':
            assert v == struct.unpack('<I', b'AXVE')[0], 'GBA: game code echo wrong'
            self.state = 'keya'
        elif s == 'keya':
            assert v >> 24 == 0xDD, 'GBA: KeyA magic'
            self.keya = v
            kb = (self.keyb & ~0xFF0000) | (self.counter2 << 16)
            n = popc(kb >> 8)
            if not (7 <= n <= 14):
                kb = (kb & ~0xFF0000) | ((0 if n > 14 else 0xFF) << 16)
            self.keyb = kb & M
            self.trans = (self.keyb + 0xEE) & M; self.joystat = 0x30
            self.state = 'size'
        elif s == 'size':
            assert v < 0x4000, 'GBA: image too big'
            self.words_left = (v + 1) * 2; self.state = 'image'; self.raw = []
        elif s == 'image':
            self.joystat = (((len(self.raw) * 4 + 4) & 4) + 8) << 2   # ((cur_ptr & 4)+8)<<2 after the store
            self.raw.append(v); self.words_left -= 1
            if self.words_left == 0:
                self._main()
                self.state = 'counter2_or_keyc'
        elif s == 'counter2_or_keyc':
            assert v >> 24 == 0xBB, 'GBA: boot key magic'
            boot = v & 0xFFFF
            assert boot == h32(self.keyc, 0xBB) & 0xFFFF, 'GBA: boot key mismatch'
            self.progress = 2; self.state = 'done'
    def _main(self):                           # GameCubeMultiBoot_Main: logo check, decrypt, KeyC
        raw = self.raw
        hdr = struct.pack('<40I', *raw[:40]); out = bytearray(hdr)
        h = (self.keya ^ self.keyb) & M; sk = (h * KAWA + 1) & M
        for c in raw[40:]:
            p = ((c ^ sk) + h) & M
            out += struct.pack('<I', p); h = h32(h, p); sk = (sk * KAWA + 1) & M
        self.mem = out; self.hash = h
        self.keyc = ((self.vcount << 24) - 1) & M
        self.keyc_deriv = ((h32(h, self.keyc) << 8) + 0xFF) & M

def gc_send(prog, gba, rng):
    """GameCube side, as in __main.dol 0x800100C4.  Returns a log of (command, value)."""
    log = []
    size = (len(prog) + 7) & ~7; prog = prog + bytes(size - len(prog))
    # wait for "AXVE": GetStatus, Reset, poll status==0x18, Read; value (BE buffer) == 0x41585645
    gba.reset(); log.append(('reset', None))
    # (GC waits for status 0x18: JOYSTAT general flag 0x10 + 'JOY_TRANS loaded' 0x08)
    buf = bswap(gba.read()); log.append(('read', buf))
    assert buf == 0x41585645, 'GC: no "AXVE"'
    # status must be 0x10 (JOYSTAT general flag), then echo the same 4 bytes
    gba.write(bswap(buf)); log.append(('write', buf))
    # KeyA: 0xDD | 24 random bits with 10..24 bits set (else 0xDD654321 after 33 tries)
    for t in range(40):
        if t > 0x20: ka = 0xDD654321; break
        ka = 0xDD000000 | rng.getrandbits(24)
        if 10 <= popc(ka) <= 24: break
    gba.write(ka); log.append(('write KeyA', ka))      # stwbrx: GBA receives ka as its u32
    kb = gba.read(); log.append(('read KeyB', kb))       # GC byte-swaps the buffer back to kb
    assert kb & 0xFF == 0xEE and 7 <= popc(kb >> 8) <= 14, 'GC: KeyB invalid'
    kb &= 0xFFFFFF00
    gba.write((size >> 3) - 1); log.append(('write size', (size >> 3) - 1))
    h = (ka ^ kb) & M; sk = (h * KAWA + 1) & M
    want = 0x30
    for i in range(0, size, 4):
        p = struct.unpack_from('<I', prog, i)[0]
        if i < 0xA0:
            c = p
        else:
            c = ((p - h) & M) ^ sk; h = h32(h, p); sk = (sk * KAWA + 1) & M
        gba.write(c)
        assert gba.joystat & 0x30 == want, 'GC: status after write %x != %x' % (gba.joystat, want)
        want ^= 0x10
    log.append(('write image', size // 4))
    # poll (status & 0x0A)==8 and read: 0xCC.. = counter2 (keep polling), 0xFF.. = KeyC derivation
    v = gba.read(); log.append(('read KeyC-deriv', v))
    assert v & 0xFF == 0xFF
    target = v >> 8
    for vc in range(256):
        keyc = ((vc << 24) - 1) & M
        if h32(h, keyc) == target:
            boot = (h32(keyc, 0xBB) | 0xBB000000) & M
            break
    else:
        raise AssertionError('GC: no VCount matches the KeyC derivation')
    gba.write(boot); log.append(('write BootKey', boot))
    return log

# Result word: client.bin puts it in JOY_TRANS; the GC reads it into a big-endian buffer
# (so it compares bswap(word)) and picks a FrontEnd screen (__main.dol 0x80011048, 0x800087E0).
GC_RESULT = {0x00100000: (3, 'Finish0'), 0x00200000: (5, 'ErrFailed'), 0x01000000: (6, 'ErrWrongCartridge'),
             0x04000000: (7, 'ErrNoSaveData0'), 0x08000000: (8, 'ErrNoGameProgress0'),
             0x10000000: (9, 'ErrFullPokemon0'), 0x20000000: (10, 'ErrDestroyData'),
             0x80000000: (11, 'ErrNoFlash'), 0x00400000: (13, 'ErrAlreadyGiven'),
             0x00800000: (14, 'ErrWrongCartridge')}
def gc_decode_result(gba_word):
    return GC_RESULT.get(bswap(gba_word), (12, 'ErrInvData'))

if __name__ == '__main__':
    prog = open(sys.argv[1], 'rb').read()
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    ok = 0
    for s in range(seed, seed + 200):
        rng = random.Random(s)
        gba = GbaGcmb(vcount=rng.randrange(228), counter2=rng.randrange(256))
        log = gc_send(prog, gba, rng)
        assert gba.progress == 2
        assert bytes(gba.mem[:len(prog)]) == prog, 'image differs'
        ok += 1
        if s == seed:
            for c, v in log: print('  %-16s %s' % (c, '' if v is None else hex(v)))
    print('runs: %d, all booted with the image byte-for-byte (%d bytes, %d words incl. padding)' % (ok, len(prog), len(gba.raw)))
    print('result words client.bin can send -> what the disc shows:')
    for w, t in [(0x1000, 'You got JIRACHI!'), (0x0002, 'no save file (2)'), (0x0004, 'no save file (5)'),
                 (0x0020, 'save corrupted (3)'), (0x0080, 'save corrupted (9)'), (0x0001, 'not N.American R/S / incompatible'),
                 (0x2000, 'save failure'), (0x0008, 'no Pokedex'), (0x0010, 'party full'), (0x4000, 'already received')]:
        print('  0x%04X %-36s -> GC code %2d %s' % ((w,t) + gc_decode_result(w)))
