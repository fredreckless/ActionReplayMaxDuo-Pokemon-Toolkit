#!/usr/bin/env python3
"""Extract named files (FST paths, or bare names matched anywhere) from a .ciso, read-only.
Usage: extract.py CISO OUTDIR NAME [NAME...]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ciso import CisoDisc
ciso, out, names = sys.argv[1], sys.argv[2], set(sys.argv[3:])
d = CisoDisc(ciso); os.makedirs(out, exist_ok=True)
for p, o, l in d.files():
    if p in names or p.rsplit('/', 1)[-1] in names:
        fp = os.path.join(out, p.replace('/', '_'))
        open(fp, 'wb').write(d.read(o, l)); print('%8d %s' % (l, fp))
