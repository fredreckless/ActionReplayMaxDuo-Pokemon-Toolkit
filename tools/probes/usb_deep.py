#!/usr/bin/env python3
"""The DUO's USB side in detail, using only standard read-only requests and two harmless commands.

    python tools/probes/usb_deep.py

1. Every descriptor: device, configuration (raw bytes), the language list and string indices 0-15.
2. GET_STATUS on the device, the interface and both endpoints; GET_CONFIGURATION.
3. Timing, 100 of each: Datel's HELLO (0x02, answered by Datel's main loop) and Reckless's version
   query (0x09, answered by the Reckless handler), split into the PC's write time and the wait for the
   answer - to see where the 48 ms HELLO round trip goes.
Writes lab/sessions/session36/usb_deep.txt. Sends nothing that changes anything on the DUO.
"""
import os, statistics, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
import maxduo_saves as M

OUT = os.path.join(ROOT, "lab", "sessions", "session36")
lines = []


def say(s=""):
    print(s); lines.append(s)


def stats(name, xs):
    xs = sorted(xs)
    say(f"  {name}: min {xs[0]:.2f}  median {statistics.median(xs):.2f}  90% {xs[len(xs) * 9 // 10]:.2f}  max {xs[-1]:.2f} ms")


def main():
    t = M.UsbTransport()
    d, usb = t.dev, t.usb
    say("1. Descriptors")
    say(f"  device: bcdUSB {d.bcdUSB:#06x}, class {d.bDeviceClass}/{d.bDeviceSubClass}/{d.bDeviceProtocol}, "
        f"ep0 {d.bMaxPacketSize0}, {d.idVendor:04X}:{d.idProduct:04X}, bcdDevice {d.bcdDevice:#06x}, configs {d.bNumConfigurations}")
    try:
        raw = d.ctrl_transfer(0x80, 6, 0x0200, 0, 255)
        say(f"  configuration descriptor ({len(raw)} bytes): {bytes(raw).hex(' ')}")
    except Exception as e:
        say(f"  configuration descriptor: {e}")
    try:
        langs = d.ctrl_transfer(0x80, 6, 0x0300, 0, 255)
        say(f"  string 0 (languages): {bytes(langs).hex(' ')}")
    except Exception as e:
        say(f"  string 0: {e}")
    for i in range(1, 4):            # asking for strings 3-15 in one go made the chip drop off the bus (session 36)
        try:
            say(f"  string {i}: {usb.util.get_string(d, i)!r}")
        except Exception as e:
            say(f"  string {i}: none ({type(e).__name__}: {e})")
            break
    say("\n2. Status")
    for label, rt, idx in (("device", 0x80, 0), ("interface 0", 0x81, 0), ("endpoint 0x81", 0x82, 0x81), ("endpoint 0x02", 0x82, 0x02)):
        try:
            say(f"  {label}: {bytes(d.ctrl_transfer(rt, 0, 0, idx, 2)).hex(' ')}")
        except Exception as e:
            say(f"  {label}: {e}")
    try:
        say(f"  configuration: {bytes(d.ctrl_transfer(0x80, 8, 0, 0, 1)).hex()}")
    except Exception as e:
        say(f"  configuration: {e}")
    say("\n3. Timing (100 each)")
    for name, cmd in (("HELLO 0x02 (Datel's main loop)", M.HELLO), ("version 0x09 (Reckless)", M.CMD_INFO)):
        w, r, tot = [], [], []
        for _ in range(100):
            t0 = time.perf_counter()
            t.write(M.packet(cmd, 0))
            t1 = time.perf_counter()
            t.read(M.SHORT_TIMEOUT)
            t2 = time.perf_counter()
            w.append((t1 - t0) * 1000); r.append((t2 - t1) * 1000); tot.append((t2 - t0) * 1000)
        say(f" {name}")
        stats("write", w); stats("answer", r); stats("round trip", tot)
    t.close()
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "usb_deep.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(f"\n-> lab/sessions/session36/usb_deep.txt")


if __name__ == "__main__":
    main()
