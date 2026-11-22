#!/usr/bin/env python3
"""Disassemble a GBA binary range (ARM or Thumb) with literal-pool and I/O register notes.
usage: gbadis.py FILE BASE START END [arm|thumb]   (addresses hex, absolute)"""
import sys, struct, capstone
IO = {0x4000134:'RCNT',0x4000140:'JOYCNT',0x4000150:'JOY_RECV',0x4000154:'JOY_TRANS',0x4000158:'JOYSTAT',
      0x4000120:'SIODATA32/MULTI0',0x4000128:'SIOCNT',0x400012A:'SIODATA8/MLT_SEND',0x4000200:'IE',0x4000202:'IF',
      0x4000208:'IME',0x4000000:'DISPCNT',0x4000130:'KEYINPUT',0x3007FFC:'IRQ vector',0xE005555:'FLASH 5555',0xE002AAA:'FLASH 2AAA'}
def main():
    f, base, s, e = sys.argv[1], int(sys.argv[2],16), int(sys.argv[3],16), int(sys.argv[4],16)
    mode = sys.argv[5] if len(sys.argv)>5 else 'thumb'
    d = open(f,'rb').read()
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB if mode=='thumb' else capstone.CS_MODE_ARM)
    md.skipdata = True  # keep going past literal pools / data
    for i in md.disasm(d[s-base:e-base], s):
        note=''
        if i.mnemonic.startswith('ldr') and '[pc' in i.op_str:
            try:
                off=int(i.op_str.split('#')[-1].rstrip(']'),16) if '#' in i.op_str else 0
                pc=((i.address+4)&~3) if mode=='thumb' else i.address+8
                v=struct.unpack_from('<I',d,pc+off-base)[0]
                note=f'  ; =0x{v:08X} {IO.get(v,"")}'
            except Exception: pass
        print(f'{i.address:08X}: {i.bytes.hex():<10} {i.mnemonic:<8} {i.op_str}{note}')
main()
