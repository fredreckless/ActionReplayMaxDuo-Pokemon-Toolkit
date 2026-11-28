"""One HELLO to the DUO: is it on USB and answering? Read-only."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import maxduo_saves as M
t = M.UsbTransport()
try:
    print("HELLO ->", hex(M.MaxDuo(t).hello()))
finally:
    t.close()
