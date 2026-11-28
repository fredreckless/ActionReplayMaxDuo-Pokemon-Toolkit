#!/usr/bin/env python3
"""Session 37, PC side: 1,000 version queries and 300 HELLOs timed, then ten timed DUO restarts.
Read-only (HELLO 0x02, version 0x09, restart 0x21). -> lab/sessions/session37/pc_soak.txt"""
import os, statistics, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import maxduo_saves as M

lines = []
def say(s):
    print(s); lines.append(s)

def dist(name, xs, errors):
    xs = sorted(xs)
    say(f"{name}: n={len(xs)}, errors {errors}; min {xs[0]:.2f}, median {statistics.median(xs):.2f}, "
        f"99% {xs[int(len(xs) * .99) - 1]:.2f}, max {xs[-1]:.2f} ms")

t = M.UsbTransport()
d = M.MaxDuo(t)
for name, cmd, n in (("version 0x09", M.CMD_INFO, 1000), ("HELLO 0x02", M.HELLO, 300)):
    xs, err = [], 0
    for _ in range(n):
        t0 = time.perf_counter()
        try:
            d.ask(cmd)
            xs.append((time.perf_counter() - t0) * 1000)
        except Exception:
            err += 1
    dist(name, xs, err)
rs = []
for k in range(10):
    rs.append(d.restart())
say("restart to HELLO answered: " + ", ".join(f"{x:.2f}" for x in rs) + f" s (median {statistics.median(rs):.2f})")
t.close()
open(os.path.join(ROOT, "lab", "sessions", "session37", "pc_soak.txt"), "w").write("\n".join(lines) + "\n")
