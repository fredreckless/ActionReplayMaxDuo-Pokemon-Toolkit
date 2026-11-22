#!/usr/bin/env python3
"""Copy a disc's main DOL (boot.dol, offset at 0x420 of the disc header) out of a .ciso, read-only.
Usage: getdol.py CISO OUT.dol"""
import sys, os, struct, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ciso import CisoDisc
d = CisoDisc(sys.argv[1]); off = d.header()['dol']
h = d.read(off, 0x100)
end = max(struct.unpack_from('>I', h, i*4)[0] + struct.unpack_from('>I', h, 0x90 + i*4)[0] for i in range(18))
dol = d.read(off, end); open(sys.argv[2], 'wb').write(dol)
print(sys.argv[2], len(dol), hashlib.md5(dol).hexdigest())
