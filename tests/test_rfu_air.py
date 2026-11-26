"""Over the air, stage 2, in pure Python (no emulator): two games, each with its own Wireless Adapter
model on a link cable (tests/rfu_wire.py), and the adapters talking over tests/rfu_air.py.
    python tests/test_rfu_air.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rfu_game_model as G
import rfu_wire, rfu_air

SERIAL = G.DECOMP_DISTRIBUTOR_SERIAL
CARD = G.EN_EMERALD | 1 << 5                       # English Emerald, hasCard
UNAME = [0xFFC9CFBE, 0, 0xC9CFBE00 >> 8, 0]        # (any 8 bytes)


def words(b):
    b = bytes(b) + bytes(-len(b) % 4)
    return [int.from_bytes(b[i:i + 4], "little") for i in range(0, len(b), 4)]


def host_game(game, frames, out):
    """A game hosting: broadcast, open, wait for a child, then one 'send, then wait' per frame."""
    yield ("until_ready",)
    assert (yield from game.check_id()) == 0x8001
    yield from game.command(0x10)
    yield from game.command(0x17, [0x003C0420])
    yield from game.command(0x16, [SERIAL | CARD << 16, 0x3039, 0x00150000, 0, 0x00CFBE00, 0xFF])
    yield from game.command(0x19)
    for _ in range(300):
        ack = yield from game.command(0x1A)
        if len(ack) > 1:
            out["child"] = ack[1]
            break
        yield ("delay", 16 * G.MS)
    else:
        raise G.LinkError("nobody joined")
    yield from game.command(0x1B)
    out["got"] = []
    for f in frames:                                   # parent sub-frame: 3-byte header (size, ...), data
        sub = bytes([len(f), 0, 1 << 2]) + f           # (slots bit 18: slot 0)
        ready = yield from game.change(0x25, [len(sub)] + words(sub))
        if ready == 0x99660028:
            ack = yield from game.command(0x26)
            out["got"].append(ack[1:])
    yield from game.command(0x30, [1])
    out["done"] = True


def child_game(game, replies, out):
    """A game searching for that host, joining, then answering each packet it reads."""
    h = yield from G.find_distributor(game, compat=G.EN_EMERALD, serial=SERIAL)
    out["host"] = h
    res = yield from G.connect_to(game, h["id"])
    out["connect"] = res
    out["got"] = []
    for r in replies:
        ack = yield from game.command(0x26)
        out["got"].append(ack[1:])
        sub = bytes([len(r), 0]) + r                   # child sub-frame: 2-byte header
        out["ready"] = yield from game.change(0x25, [len(sub) << 8] + words(sub))
    out["done"] = True


def run(frames, replies, limit_s=20):
    clock = rfu_wire.Clock()
    air = rfu_air.Air(now=lambda: clock.now)
    ha, ca = air.add(rfu_air.AirAdapter()), air.add(rfu_air.AirAdapter())
    hg, cg = G.Game(), G.Game()
    host, child = {}, {}
    gh, _ = clock.wire(host_game(hg, frames, host), ha.run(), ("host game", "host adapter"))
    gc, _ = clock.wire(child_game(cg, replies, child), ca.run(), ("child game", "child adapter"))
    clock.run(lambda: (host.get("done") and child.get("done")) or gh.error or gc.error, limit_s * 60 * 228 * 25)
    errors = [(x.name, x.error) for x in clock.sides if x.error]
    assert not errors, (errors, hg.errors, cg.errors)
    return air, ha, ca, host, child, clock


def main():
    frames = [b"WONDER", b"CARD", b"PART3"]
    replies = [b"ok1", b"ok2", b"ok3"]
    air, ha, ca, host, child, clock = run(frames, replies)
    h = child["host"]
    assert h["checksum_ok"] and h["serial"] == SERIAL and h["gname"]["hasCard"] and h["gname"]["trainer"] == 0x3039, h
    assert child["connect"]["status"] == 0 and host["child"] & 0xFFFF == ca.id, (child["connect"], hex(host["child"]))
    assert child["connect"]["swap"] in (0x99660027, 0x99660028)
    # the child read the host's packets as sent: byte count, then the 3-byte-headed sub-frame
    got = [G.parse_host_frames([0] + w) for w in child["got"]]
    assert [g[0]["data"] for g in got] == frames, child["got"]
    # and the host read the child's: byte count << 8, then the 2-byte-headed sub-frame
    back = []
    for w in host["got"]:
        raw = b"".join(x.to_bytes(4, "little") for x in w[1:])
        n = w[0] >> 8
        back.append(raw[2:2 + raw[0]] if n else b"")
    assert back == replies, host["got"]
    assert [t for t, _ in ha.turns] == [0x99660028] * 3 and [a for _, a in ca.turns][0] == 0x996600A8, (ha.turns, ca.turns)
    assert ha.sent == 3 and ca.sent == 3 and not ha.children and ca.parent is None   # hung up at the end
    print(f"[PASS] air: a game hosts, another finds it, joins, and three packets go each way "
          f"({clock.now / (228 * 25):.0f} frames)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
