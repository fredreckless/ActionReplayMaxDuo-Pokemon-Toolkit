#!/usr/bin/env python3
"""Thumb BL call graph by linear sweep (heuristic). usage: thumbcalls.py FILE BASE ROOT [TARGET...]
Prints functions reachable from ROOT, and the call path to each TARGET (hex)."""
import sys, struct
f=sys.argv[1]; base=int(sys.argv[2],16); root=int(sys.argv[3],16); targets=[int(t,16) for t in sys.argv[4:]]
d=open(f,'rb').read(); edges={}
# Each BL pair at a halfword boundary; attribute to the nearest preceding 'push {...lr}' start
starts=[]
for o in range(0,len(d)-1,2):
    h=struct.unpack_from('<H',d,o)[0]
    if (h&0xFF00)==0xB500: starts.append(base+o)
import bisect
for o in range(0,len(d)-3,2):
    h1,h2=struct.unpack_from('<HH',d,o)
    if (h1&0xF800)==0xF000 and (h2&0xF800)==0xF800:
        off=((h1&0x7FF)<<12)|((h2&0x7FF)<<1)
        if off&0x400000: off-=0x800000
        t=base+o+4+off
        if base<=t<base+len(d): starts.append(t)
starts=sorted(set(starts))
calls={}
for o in range(0,len(d)-3,2):
    h1,h2=struct.unpack_from('<HH',d,o)
    if (h1&0xF800)==0xF000 and (h2&0xF800)==0xF800:
        off=((h1&0x7FF)<<12)|((h2&0x7FF)<<1)
        if off&0x400000: off-=0x800000
        t=base+o+4+off
        if base<=t<base+len(d):
            i=bisect.bisect_right(starts,base+o)-1
            fn=starts[i] if i>=0 else base
            calls.setdefault(fn,set()).add(t)
seen={root:None}; q=[root]
while q:
    fn=q.pop()
    i=bisect.bisect_right(starts,fn)-1
    key=starts[i] if i>=0 and starts[i]<=fn else fn
    for t in sorted(calls.get(fn,set())|calls.get(key,set())):
        if t not in seen: seen[t]=fn; q.append(t)
print('reachable functions:',len(seen))
for T in targets:
    i=bisect.bisect_right(starts,T)-1; fnT=starts[i]
    hit=[s for s in seen if s==fnT]
    if not hit: print(f'{T:08X} (in fn {fnT:08X}): NOT reachable from {root:08X}'); continue
    p=[fnT]
    while seen[p[-1]] is not None: p.append(seen[p[-1]])
    print(f'{T:08X} (in fn {fnT:08X}): path', ' <- '.join(f'{x:08X}' for x in p))
