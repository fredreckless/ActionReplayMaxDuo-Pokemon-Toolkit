"""Annotated PowerPC listing of the Bonus Disc's JoyBoot code (__main.dol of tgc/pokedownload.tgc):
the GameCube side that boots client.bin and then talks to it.  Read only.
usage: python gc_joyboot.py __main.dol OUT.txt"""
import sys, struct, os
sys.path.insert(0, os.path.dirname(__file__))
from dol import *

NAMES = {0x80048f7c: 'GBAGetStatus(chan,*status)', 0x80049070: 'GBAReset(chan,*status)',
         0x800491e8: 'GBARead(chan,*dst4,*status)', 0x8004933c: 'GBAWrite(chan,*src4,*status)',
         0x80048e28: 'GBAJoyBootAsync(chan,palette,speed,prog,len,*status,cb)', 0x800494d8: 'GBASync(chan)',
         0x80048ef8: 'GBAGetStatusAsync', 0x80048fec: 'GBAResetAsync', 0x80049158: 'GBAReadAsync',
         0x800492a0: 'GBAWriteAsync'}

def main(path, out, lo=0x80010000, hi=0x80011600):
    d = Dol(path)
    r13, r2 = sda_bases(d)
    funcs = []
    a = lo
    while a < hi:
        if (d.u32(a) & 0xFFFF8000) == 0x94218000:
            funcs.append(find_func_start(d, a))
        a += 4
    with open(out, 'w') as f:
        f.write('r13=%08X r2=%08X\n' % (r13, r2))
        for fs in funcs:
            callers = [hex(x) for x, k in xrefs_to(d, fs) if k == 'bl']
            f.write('\n===== func %08X  (bl from %s)\n' % (fs, callers[:6]))
            for ins in disasm(d, fs, 2000):
                note = ''
                if ins.mnemonic in ('bl', 'b') and ins.op_str.startswith('0x'):
                    t = int(ins.op_str, 16); note = NAMES.get(t, '')
                ops = ins.op_str
                for reg, base in (('r13', r13), ('r2', r2)):
                    if ', %s' % reg in ops or '(%s)' % reg in ops:
                        try:
                            imm = int(ops.split(',')[-1].strip().split('(')[0], 0)
                            ea = (base + imm) & 0xFFFFFFFF
                            o = d.a2o(ea)
                            raw = d.data[o:o+8] if o else b''
                            note += ' [%08X] %s' % (ea, raw.hex())
                        except ValueError:
                            pass
                f.write('%08X  %08X  %-8s %-28s %s\n' % (ins.address, struct.unpack('>I', ins.bytes)[0], ins.mnemonic, ops, note))
                if ins.mnemonic == 'blr' and d.u32(ins.address + 4) != 0 and (d.u32(ins.address+4) & 0xFFFF8000) in (0x94218000,) or (ins.mnemonic == 'blr' and d.u32(ins.address+4) == 0x7C0802A6):
                    break
                if ins.address + 4 in funcs:
                    break

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
