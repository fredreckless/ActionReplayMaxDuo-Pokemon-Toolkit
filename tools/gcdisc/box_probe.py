"""Pokemon Box R&S's GBA program (agbbin.bin) driven by a virtual GameCube in the emulator: the opening found
on 25 November (one JOY reset only; the game code answered; the key at S+0x10; low-byte commands). Work in
progress: emulator only, a copy of a save, nothing written to any cartridge."""
import sys, struct as st; sys.path.insert(0, 'tools/gcdisc')
import emu_client as E
from joy_master import JoyMaster
rom = open('Pokemon - Ruby Version (U) (V1.1).gba', 'rb').read()
save = open('saves/AXVE POKEMON RUBY/2026-11-05 202930 MARIUS #2610.sav', 'rb').read()
g = E.GBA(open('extracted/box_eur/gbarom/gbarom/agbbin.bin','rb').read(), rom, save, 120000, [], bios=open('bios/gba_bios.bin','rb').read())
S = 0x0201DA80
f=0
while not g.io[0x140] & 0x40 and f < 30 and not g.soft_reset:
    g.run(g.frame+1); f+=1
print('JOY on at frame', g.frame, 'IE', hex(st.unpack_from('<H', g.io, 0x200)[0]), 'IME', g.io[0x208], 'S', bytes(g.mu.mem_read(S,0x18)).hex())
st.pack_into('<H', g.io, 0x200, st.unpack_from('<H', g.io, 0x200)[0] | 0x80); st.pack_into('<H', g.io, 0x208, 1)
jm = JoyMaster(g)
Sx = lambda: bytes(g.mu.mem_read(S, 0x18)).hex()
jm.reset(); print('reset read', hex(jm.read()), Sx())
key = st.unpack('<I', bytes(g.mu.mem_read(S + 0x10, 4)))[0]; print('key', hex(key))
jm.write(key); print('key written', Sx(), 'JOYSTAT', hex(g.io[0x158]))
last=None
for i in range(150):
    jm.write(0xAA); r = jm.read()
    sx = Sx()
    if (r, sx[:12]) != last:
        print(i, 'frame', g.frame, '0xAA ->', hex(r), sx, 'AF10', bytes(g.mu.mem_read(0x0200AF10, 8)).hex(), 'reset', g.soft_reset)
        last = (r, sx[:12])
    if g.soft_reset: break
g.screenshot('extracted/shots/vbox7.png')
