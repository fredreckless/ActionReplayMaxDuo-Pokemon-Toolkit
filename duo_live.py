#!/usr/bin/env python3
"""duo_live.py - watch a Gen 3 Pokemon game live while you play it with the MAX DUO on top.

    python duo_live.py party            # the party, decoded: species, level, nature, IVs, EVs, moves
    python duo_live.py watch [SECONDS]  # the party again every few seconds
    python duo_live.py peek ADDR [N]    # N bytes of the game's memory (hex)
    python duo_live.py battle           # the opponent's Pokemon in a battle: IVs and nature
    python duo_live.py soak [SECONDS]   # the party every few seconds, logged with timings (a stall test)
    python duo_live.py launch --game AXVE --rev 2 [--write-block]   # start the game with the live engine

Needs the Reckless live engine running at the game's Action Replay hook (docs/LIVE_VIEW_PLAN.md,
stage D). "launch" puts it there: from USB SERVER MODE it hands Datel's own start-with-codes routine the
live engine and the game's master code (tools/probes/live_launch.py). That writes the DUO's 8 KB code
block at 0x08020000, the block Datel's menu rewrites for every start with codes. It's a dry run unless
you add --write-block, and then it asks for YES. The engine answers one 8-byte request per frame:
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
    def __init__(self, transport, timeout_ms=250, retries=4, waits=24):
        self.t, self.timeout, self.retries, self.waits = transport, timeout_ms, retries, waits   # (6 s a request)
        self.requests = 0

    def read8(self, addr):
        # The USB link strictly takes turns (PC packet, GBA packet). So once a request is sent, wait for
        # its answer rather than asking again: while the game saves or loads it may not call the hook for
        # a second or two, and a second request then either is refused (the chip still holds the late
        # answer) or gets the late answer, for the wrong address (hardware, 3 December: session 42).
        last = None
        for _ in range(self.retries):
            try:
                self.t.write(b"CBW" + bytes([READ8]) + struct.pack("<I", addr))
            except Exception as e:                # refused: a late answer is still waiting; clear it
                last = e
                try:
                    self.t.read(self.timeout)
                except Exception:
                    pass
                continue
            self.requests += 1
            for _ in range(self.waits):
                try:
                    return bytes(self.t.read(self.timeout))
                except Exception as e:            # no hook call yet (a save, a loading screen): keep waiting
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


# The opponent's party (gEnemyParty). Emerald and FireRed/LeafGreen: right after/before gPlayerParty in pret's
# maps. Ruby/Sapphire: 0x030045C0 in pret's pokeruby map (0x030045B8 is checked too, by the checksum).
ENEMY_AT = {"AXV": (0x030045C0, 0x030045B8), "AXP": (0x030045C0, 0x030045B8), "BPE": (0x02024744,),
            "BPR": (0x0202402C,), "BPG": (0x0202402C,)}


def enemy(link):
    """The opponent's Pokemon (wild or trainer), first slot found with a good checksum."""
    import duo_events as W
    code = game_code(link)
    for at in ENEMY_AT.get(code[:3], ()):
        raw = link.read(at, 100)
        if any(raw):
            try:
                f, problems = W.parse_pk3(raw)
            except ValueError:
                continue
            if not problems:
                return at, decode_party(bytes([1]), raw)
    return None, []


def party(link):
    code = game_code(link)
    if code[:3] not in PARTY_AT:
        raise SystemExit(f"game {code!r} isn't one this tool knows (Ruby, Sapphire, Emerald, FireRed, LeafGreen)")
    count_at, party_at = PARTY_AT[code[:3]]
    return decode_party(link.read(count_at, 1), link.read(party_at, 600))


def launch(argv, transport=None):
    import argparse, zlib
    sys.path.insert(0, os.path.join(HERE, "tools", "probes"))
    import duo_codes as C, live_launch as L
    ap = argparse.ArgumentParser(prog="duo_live.py launch")
    ap.add_argument("--game", default="AXVE"); ap.add_argument("--rev", type=int)
    ap.add_argument("--hook", type=lambda x: int(x, 0))
    ap.add_argument("--write-block", action="store_true"); ap.add_argument("--yes", action="store_true")
    o = ap.parse_args(argv)
    hook = o.hook or C.known_hook(o.game, o.rev)
    if hook is None:
        raise SystemExit(f"No known hook for {o.game} rev {o.rev}; give --hook (see duo_codes.py hook).")
    a, v = 0xC4000000 | (hook & 0x01FFFFFF), C.MASTER_VALUE     # the same master code that worked in session 40
    img = L.image(a, v)
    print(f"{o.game}: hook {hook:#010x}, master code {a:08X} {v:08X}; launch program {len(img)} bytes, "
          f"CRC {zlib.crc32(img):08X}")
    if not o.write_block:
        print("Dry run: nothing sent. Add --write-block to start the game with the live engine.")
        return img
    if not o.yes and input("This writes the DUO's 8 KB code block, then starts the game. Type YES: ").strip() != "YES":
        print("Nothing sent."); return None
    import maxduo_saves as Msav, duo_events as W
    duo = Msav.MaxDuo(transport or Msav.UsbTransport()); duo.connect(wait_s=60)
    W.upload(duo, Msav.LAB_STAGE, img, None)
    reply = duo.ask(W.CMD_RUN)
    if reply != (W.CMD_RUN, W.RUN_ACK):
        raise SystemExit(f"The DUO didn't start the program ({reply}).")
    print("Sent. Once the game is running, try: python duo_live.py party")
    return img


def main(argv=None, transport=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "launch":
        return launch(argv[1:], transport)
    if transport is None:
        import maxduo_saves as M
        transport = M.UsbTransport()
    link = LiveLink(transport)
    cmd = argv[0] if argv else "party"
    for _ in range(8):                        # a reply left over from an interrupted run would shift every answer
        try:
            transport.read(60)
        except Exception:
            break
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
    if cmd == "battle":                       # the opponent's Pokemon, with its hidden IVs and nature
        at, mons = enemy(link)
        if not mons:
            print("No opponent found (not in a battle, or this game's address isn't known).")
            return []
        print(f"Opponent (at {at:#010x}):")
        show(mons)
        return mons
    if cmd == "linktest":                     # one 8-byte read every 0.2 s, logged with times, never giving up
        secs = float(argv[1]) if len(argv) > 1 else 120
        t0, ok, bad, last = time.time(), 0, 0, None
        log = open(os.path.join(HERE, "lab_results", "linktest.txt"), "a")
        for _ in range(8):                    # a reply left over from an earlier run would shift every answer
            try:
                transport.read(100)
            except Exception:
                break
        while time.time() - t0 < secs:
            try:
                transport.write(b"CBW" + bytes([READ8]) + struct.pack("<I", 0x080000A0), 500)
                data = bytes(transport.read(500))
                state = "ok " + data.hex()
                ok += 1
            except Exception as e:
                state = "FAIL " + type(e).__name__ + " " + str(e)[:60]
                bad += 1
                try:                          # a late answer would block every later request: take it
                    transport.read(3000)
                except Exception:
                    pass
            if state[:4] != (last or "")[:4]:
                line = f"{time.time() - t0:7.2f}s  {state}  (ok {ok}, failed {bad})"
                print(line, flush=True); log.write(line + "\n"); log.flush()
            last = state
            time.sleep(0.2)
        print(f"done: ok {ok}, failed {bad}")
        return ok, bad
    if cmd == "soak":                         # the party every few seconds: changes, timings and any stall, logged
        secs = float(argv[1]) if len(argv) > 1 else 600
        every = float(argv[2]) if len(argv) > 2 else 3
        log = open(os.path.join(HERE, "lab_results", "soak.txt"), "a")
        def say(line):
            line = time.strftime("%H:%M:%S ") + line
            print(line, flush=True); log.write(line + "\n"); log.flush()
        for _ in range(8):
            try:
                transport.read(100)
            except Exception:
                break
        t0, reads, fails, last, times = time.time(), 0, 0, None, []
        say(f"soak for {secs:.0f} s, party every {every} s")
        while time.time() - t0 < secs:
            t1 = time.time()
            try:
                mons = party(link)
                reads += 1
                times.append(time.time() - t1)
                now = [(m["dex"], m["level"], m["hp"][0], m["hp"][1]) for m in mons]
                if now != last:
                    say("party: " + ", ".join(f"{m['name'].strip()} Lv{m['level']} HP {m['hp'][0]}/{m['hp'][1]}" for m in mons)
                        + f"  (read in {times[-1]:.1f} s)")
                last = now
            except BaseException as e:
                if isinstance(e, KeyboardInterrupt):
                    break
                fails += 1
                say(f"FAIL after {time.time() - t1:.1f} s: {type(e).__name__} {str(e)[:80]}")
                time.sleep(2)
            time.sleep(every)
        if times:
            times.sort()
            say(f"done: {reads} party reads, {fails} failed; read time median {times[len(times)//2]:.2f} s, "
                f"max {times[-1]:.2f} s; {link.requests} requests")
        return reads, fails
    if cmd == "peek":
        addr, n = int(argv[1], 0), int(argv[2], 0) if len(argv) > 2 else 16
        data = link.read(addr, n)
        for o in range(0, n, 16):
            print(f"  {addr + o:08X}  {data[o:o + 16].hex(' ')}")
        return data
    raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
