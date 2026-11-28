#!/usr/bin/env python3
"""duo_live.py - watch a Gen 3 Pokemon game live while you play it with the MAX DUO on top.

    python duo_live.py party            # the party, decoded: species, level, nature, IVs, EVs, moves
    python duo_live.py watch [SECONDS]  # the party again every few seconds
    python duo_live.py peek ADDR [N]    # N bytes of the game's memory (hex)

Needs the Reckless live engine running at the game's Action Replay hook (docs/LIVE_VIEW_PLAN.md,
stage D - not yet available on hardware). The engine answers one 8-byte request per frame:
"CBW" 0x4C + address -> the 8 bytes there. This tool only reads; it never changes the game.
"""
import os, struct, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

READ8 = 0x4C
NATURES = ("Hardy Lonely Brave Adamant Naughty Bold Docile Relaxed Impish Lax Timid Hasty Serious Jolly "
           "Naive Modest Mild Quiet Bashful Rash Calm Gentle Sassy Careful Quirky").split()
# Where each game keeps its party (pret's symbols: gPlayerPartyCount, gPlayerParty)
PARTY_AT = {"AXV": (0x03004350, 0x03004360), "AXP": (0x03004350, 0x03004360),       # Ruby, Sapphire
            "BPE": (0x020244E9, 0x020244EC),                                         # Emerald
            "BPR": (0x02024029, 0x02024284), "BPG": (0x02024029, 0x02024284)}        # FireRed, LeafGreen


class LiveLink:
    """Reads the game's memory through the live engine, 8 bytes a frame."""
    def __init__(self, transport, timeout_ms=250, retries=8):
        self.t, self.timeout, self.retries = transport, timeout_ms, retries
        self.requests = 0

    def read8(self, addr):
        last = None
        for _ in range(self.retries):
            self.t.write(b"CBW" + bytes([READ8]) + struct.pack("<I", addr))
            self.requests += 1
            try:
                return bytes(self.t.read(self.timeout))
            except Exception as e:                # no hook call in time (a pause, a loading screen): ask again
                last = e
        raise IOError(f"the live engine didn't answer at {addr:#010x} ({last})")

    def read(self, addr, n):
        out = bytearray()
        a = addr & ~7
        while len(out) < (addr - a) + n:
            out += self.read8(a + len(out))
        return bytes(out[addr - a:addr - a + n])


def game_code(link):
    return link.read(0x080000AC, 4).decode("ascii", "replace")


def decode_party(raw_count, raw_party):
    import duo_events as W
    n = min(raw_count[0], 6)
    mons = []
    for i in range(n):
        data = raw_party[100 * i:100 * (i + 1)]
        f, problems = W.parse_pk3(data)
        level = data[0x54]
        cur, mx, atk, dfn, spe, spa, spd = struct.unpack_from("<7H", data, 0x56)   # party fields
        mons.append(dict(f, level=level, hp=(cur, mx), stats=(mx, atk, dfn, spe, spa, spd),
                         nature=NATURES[f["pid"] % 25], problems=problems))
    return mons


def show(mons):
    for m in mons:
        iv = "/".join(f"{x:2d}" for x in m["ivs"])
        ev = "/".join(str(x) for x in m["evs"])
        print(f"  #{m['dex']:03d} {m['name']:<11} Lv{m['level']:3d}  HP {m['hp'][0]}/{m['hp'][1]:<4} "
              f"{m['nature']:<8} IVs {iv}  EVs {ev}{'  SHINY' if m['shiny'] else ''}{'  (egg)' if m['egg'] else ''}")


def party(link):
    code = game_code(link)
    if code[:3] not in PARTY_AT:
        raise SystemExit(f"game {code!r} isn't one this tool knows (Ruby, Sapphire, Emerald, FireRed, LeafGreen)")
    count_at, party_at = PARTY_AT[code[:3]]
    return decode_party(link.read(count_at, 1), link.read(party_at, 600))


def main(argv=None, transport=None):
    argv = sys.argv[1:] if argv is None else argv
    if transport is None:
        import maxduo_saves as M
        transport = M.UsbTransport()
    link = LiveLink(transport)
    cmd = argv[0] if argv else "party"
    if cmd == "party":
        t0 = time.time()
        mons = party(link)
        print(f"Party ({len(mons)}), read in {time.time() - t0:.1f} s:")
        show(mons)
        return mons
    if cmd == "watch":
        every = float(argv[1]) if len(argv) > 1 else 3
        while True:
            print(time.strftime("%H:%M:%S")); show(party(link)); time.sleep(every)
    if cmd == "peek":
        addr, n = int(argv[1], 0), int(argv[2], 0) if len(argv) > 2 else 16
        data = link.read(addr, n)
        for o in range(0, n, 16):
            print(f"  {addr + o:08X}  {data[o:o + 16].hex(' ')}")
        return data
    raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
