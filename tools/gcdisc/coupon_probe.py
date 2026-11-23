#!/usr/bin/env python3
"""Feed coupon.bin (Colosseum/XD, Japanese R/S) GameCube commands through joy_master.py and show what it
does with them. Emulator only; Japanese Ruby ROM and your own BIOS; blank save. Work in progress."""
import sys, struct; sys.path.insert(0, 'tools/gcdisc')
import emu_client as E
from joy_master import JoyMaster
rom = open('roms/Ruby/Pocket Monsters - Ruby (Japan).gba', 'rb').read()
bios = open('bios/gba_bios.bin', 'rb').read()
img = open('extracted/colosseum_usa/coupon.bin', 'rb').read()
g = E.GBA(img, rom, b'\xff' * 0x20000, 120000, [], bios=bios)
while g.frame < 900 and not g.io[0x140] & 0x40: g.run(g.frame + 5)
S = lambda: bytes(g.mu.mem_read(0x02015710, 0x24)).hex()
print('frame', g.frame, 'JOYCNT', hex(g.io[0x140]), 'S', S(), g.problems[:2])
jm = JoyMaster(g)
k28, k2c = struct.unpack('<II', bytes(g.mu.mem_read(0x02015710 + 0x28, 8)))
print('keys', hex(k28), hex(k2c))
jm.reset(); print('after reset: read ->', hex(jm.read()))
jm.write(k2c); print('key 2C written; S', S())
jm.write(0xAA000000); print('AA: read ->', hex(jm.read()))
def cmd(word):
    jm.reset(); jm.read(); jm.write(k2c); jm.write(word); return jm.read()
print('66 ->', hex(cmd(0x66000000)), 'S', S())
for k in range(9):
    jm.write(0x11223300 + k)
    print('  data', k, 'S', S()[20:48])
print("S' (36 bytes) now:", bytes(g.mu.mem_read(0x020150B0, 0x24)).hex(), '| flag', g.mu.mem_read(0x020150A0, 1).hex())
g.run(g.frame + 120)
print('frame', g.frame, 'problems', g.problems[:3], 'flash', dict(g.flash.log), 'S', S())
g.screenshot('extracted/shots/coupon_probe.png')
