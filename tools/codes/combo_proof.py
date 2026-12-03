#!/usr/bin/env python3
"""combo_proof.py - run several codes together on the Virtual DUO and check the roaming legendary still comes.

    VDUO=path/to/vduo python3 tools/codes/combo_proof.py littleroot_healer,rematch_anytime,roaming_legendary,feebas_fixed

The codes go on in the order given, after the master code, as one list (as duo_codes.py launch sends them).
Written for lab session 42, where the Mew didn't come on hardware with the healer listed first. Nothing is
saved: the screenshot goes to /tmp.
"""
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import proof as P

order = sys.argv[1].split(",")
raw = []
for cid in order:
    raw += P.raw_for("ruby", cid)
t0 = time.time()
lab = P.Lab("ruby", raw)
try:
    ok, detail = P.proof_roaming_legendary(lab, f"/tmp/combo_{os.getpid()}.png")
finally:
    lab.close()
print(f"{'PASS' if ok else 'FAIL'} [{sys.argv[1]}] {len(raw)} lines: {detail} ({time.time() - t0:.0f} s)", flush=True)
os._exit(0)
