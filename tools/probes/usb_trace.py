#!/usr/bin/env python3
"""Decode a USB capture of the MAX DUO: every CBW/SBW packet, named, timed and checked for turns.

    python tools/probes/usb_trace.py capture.pcapng [--all]

Capture with Wireshark + USBPcap on Windows while Datel's own PC program (or this toolkit) talks to
the DUO. Watching changes nothing on the device. The decoder reads pcapng (or classic pcap) with
USBPcap's link type (249), keeps the interrupt transfers on endpoints 0x02 (PC to DUO) and 0x81
(DUO to PC) that carry data, and prints:
  - each packet: time, direction, command or reply code with its name, 32-bit argument;
  - turn-taking: any two packets in a row from the same side (the DUO's strict-alternation rule);
  - timing: the gap between a PC packet and the DUO's answer (median, spread) - the "~9 ms" question;
  - a census of every command seen, with the ones this toolkit doesn't send marked.
Summaries contain command numbers and timings only; data payloads are shown only with --all.
"""
import os, statistics, struct, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))

NAMES = {0x02: "hello", 0x03: "GBA save (Reckless)", 0x04: "lab set address", 0x05: "lab poke", 0x06: "lab exec",
         0x07: "run staged program", 0x09: "version", 0x0A: "receive file", 0x0B: "receive file (2)",
         0x0C: "firmware update: receive", 0x0E: "stream ack", 0x0F: "firmware update: checksum",
         0x10: "stream continue", 0x11: "directory", 0x12: "DS card read", 0x13: "send stored file",
         0x16: "checksum", 0x18: "start sending", 0x19: "acknowledge", 0x1A: "DS card save size",
         0x1C: "DELETE FILE", 0x1D: "pace", 0x1E: "upload", 0x1F: "CRC wrong / upload ack",
         0x20: "is the file good", 0x21: "restart", 0x22: "fixed value", 0x23: "run from RAM",
         0x24: "DS card page", 0x25: "receive (3)", 0x26: "stored-file info", 0x27: "DS card status"}
USBPCAP = 249


def records(path):
    """(timestamp seconds, packet bytes) from pcapng or pcap with USBPcap's link type."""
    data = open(path, "rb").read()
    if data[:4] == b"\x0a\x0d\x0d\x0a":
        pos, links, res = 0, [], {}
        bo = "<"
        while pos + 12 <= len(data):
            btype, blen = struct.unpack_from(bo + "II", data, pos)
            if btype == 0x0A0D0D0A:
                bo = "<" if struct.unpack_from("<I", data, pos + 8)[0] == 0x1A2B3C4D else ">"
                btype, blen = struct.unpack_from(bo + "II", data, pos)
                links = []
            elif btype == 1:                                   # interface description
                link = struct.unpack_from(bo + "H", data, pos + 8)[0]
                links.append(link)
                res[len(links) - 1] = 1e-6
            elif btype == 6:                                   # enhanced packet
                iface, hi, lo, cap = struct.unpack_from(bo + "IIII", data, pos + 8)
                if links and links[iface] == USBPCAP:
                    yield ((hi << 32) | lo) * res.get(iface, 1e-6), data[pos + 28: pos + 28 + cap]
            if blen < 12:
                break
            pos += blen
    else:
        magic = struct.unpack_from("<I", data, 0)[0]
        bo = "<" if magic in (0xA1B2C3D4, 0xA1B23C4D) else ">"
        nano = magic in (0xA1B23C4D, 0x4D3CB2A1)
        if struct.unpack_from(bo + "I", data, 20)[0] != USBPCAP:
            sys.exit("not a USBPcap capture (link type 249)")
        pos = 24
        while pos + 16 <= len(data):
            sec, frac, cap, _ = struct.unpack_from(bo + "IIII", data, pos)
            yield sec + frac * (1e-9 if nano else 1e-6), data[pos + 16: pos + 16 + cap]
            pos += 16 + cap


def usb_packets(path):
    """(time, endpoint, payload) for interrupt transfers that carry data."""
    for t, p in records(path):
        if len(p) < 27:
            continue
        hdr_len = struct.unpack_from("<H", p, 0)[0]
        endpoint, transfer = p[21], p[22]
        info = p[16]                                    # bit 0: 1 = completion (device to host data)
        payload = p[hdr_len:]
        if transfer != 1 or not payload:               # 1 = interrupt
            continue
        ep = endpoint & 0x7F
        if (endpoint & 0x80 and ep == 1 and info & 1) or (not endpoint & 0x80 and ep == 2 and not info & 1):
            yield t, endpoint, payload


def decode(path, show_all=False):
    rows, last_side, broken, census = [], None, [], collections.Counter()
    pending, gaps = None, []
    for t, ep, pay in usb_packets(path):
        side = "PC " if ep == 0x02 else "DUO"
        tag, code = pay[:3], pay[3] if len(pay) > 3 else None
        arg = struct.unpack_from("<I", pay, 4)[0] if len(pay) >= 8 else None
        kind = "cmd" if tag == b"CBW" else "rep" if tag == b"SBW" else "data"
        if side == last_side:
            broken.append(t)
        last_side = side
        if side == "PC ":
            pending = t
            if kind == "cmd":
                census[code] += 1
        elif pending is not None:
            gaps.append((t - pending) * 1000)
            pending = None
        rows.append((t, side, kind, code, arg, pay))
    return rows, broken, gaps, census


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    show_all = "--all" in sys.argv
    rows, broken, gaps, census = decode(sys.argv[1], show_all)
    if not rows:
        sys.exit("no MAX DUO interrupt packets found (endpoints 0x02/0x81)")
    t0 = rows[0][0]
    try:
        import maxduo_saves as M
        ours = M.SAFE_COMMANDS
    except Exception:
        ours = set()
    for t, side, kind, code, arg, pay in rows[:2000]:
        name = NAMES.get(code, "") if kind == "cmd" else ""
        line = f"{(t - t0) * 1000:10.2f} ms  {side} "
        if kind == "data":
            line += f"data {pay.hex(' ') if show_all else f'({len(pay)} bytes)'}"
        else:
            line += f"{'CBW' if kind == 'cmd' else 'SBW'} {code:#04x} {arg:#010x}  {name}"
        print(line)
    print(f"\n{len(rows)} packets over {(rows[-1][0] - t0):.2f} s")
    print(f"turn-taking: {'kept throughout' if not broken else f'{len(broken)} packets followed one from the same side'}")
    if gaps:
        g = sorted(gaps)
        print(f"PC packet -> DUO answer: median {statistics.median(g):.2f} ms, 10% {g[len(g) // 10]:.2f}, "
              f"90% {g[len(g) * 9 // 10]:.2f}, max {g[-1]:.2f} (n={len(g)})")
    print("commands seen:")
    for code, n in sorted(census.items()):
        flag = "" if code in ours else "   <- not sent by this toolkit"
        print(f"  {code:#04x} {NAMES.get(code, '?'):26s} x{n}{flag}")


if __name__ == "__main__":
    main()
