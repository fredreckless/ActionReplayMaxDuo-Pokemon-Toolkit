"""
"The air" between Wireless Adapters, for the simulator: each game (or the DUO playing one) talks to its
own adapter model over a link port, and the adapters relay to each other here. Stage 2 of the
over-the-air work (docs/WIRELESS.md); it carries what librfu's commands do, not the radio itself:

  0x16      a station's broadcast (24 bytes: serial, RfuGameData, user name; the adapter adds the checksum)
  0x19-0x1B host: open, who has joined (child id | slot << 16), close for new joiners
  0x1C-0x1E search: every hosting station's broadcast, as 7-word entries (id, slot, serial, game data,
            checksum, user name), up to four
  0x1F-0x21 connect to a host by id; 0x20/0x21 answer status << 24 | slot << 16 | our id
  0x24/0x25 send (carried by the radio rounds, one packet a frame each way, in order): a parent's words (byte count, then 3-byte-headed sub-frames) reach every child; a
            child's (byte count << 8, then 2-byte-headed sub-frames) reach its parent - the formats
            adapter.c's host_receive / join_receive take, and pass on unchanged
  0x26      receive: the oldest packet waiting (the same words the sender gave), or nothing
  0x25/0x27 the clock swap: the adapter says 0x28 "data ready" as soon as a packet arrives, else
            0x27 "nothing happened" after `wait_frames` frames (the low byte of the game's 0x17 system
            config, as adapter.c reads it: 32 for Emerald's 0x003C0420; 2 before any 0x17)
  0x30      disconnect (both ends)

Children sit in slot 0 only, as in the DUO's own adapter.c. Time is the stations' clock (emulator
blocks): `Air.now` is read through a callable, so the emulated DUO's adapter (inside hwsim) and Python
games on a rfu_wire.Clock share one timeline; `Air.pull` lets the DUO's side drag the Python side along.
"""
import rfu_adapter_model as RAM

MS = RAM.MS
FRAME = 228 * RAM.LINE                                 # a radio round: once a frame


class Air:
    def __init__(self, now=lambda: 0):
        self.now = now
        self.stations = []
        self.pull = lambda t: None                     # (set when Python games run on their own clock)
        self.log = []                                  # (time, station id, what)
        self.next_round, self.rounds = None, 0

    def tick(self):
        """The radio rounds up to now, one a frame: in each, a parent's pending packet goes to its
        children and each child's to its parent, as the adapters exchange data once per radio frame
        (the child answering in the parent's frame)."""
        t = self.now()
        if self.next_round is None:
            self.next_round = t
        while t >= self.next_round:
            for p in self.stations:
                if p.children and p.pending:
                    words = p.pending.pop(0)
                    for c in p.children:
                        c.inbox.append(words)
            for c in self.stations:
                if c.parent is not None and c.pending:
                    c.parent.inbox.append(c.pending.pop(0))
            self.rounds += 1
            self.next_round += FRAME

    def add(self, station):
        station.air, station.id = self, 0x1234 + 0x1111 * len(self.stations)
        self.stations.append(station)
        return station

    def hosts(self, me):
        return [s for s in self.stations if s is not me and s.hosting and s.broadcast is not None]


def entry(station):
    """A host as a search answer lists it (7 words)."""
    b = bytes(station.broadcast)
    check = ~(sum(b[2:10]) + sum(b[16:24])) & 0xFF
    raw = station.id.to_bytes(2, "little") + bytes([0, 0]) + b[0:15] + bytes([check]) + b[16:24]
    return [int.from_bytes(raw[i:i + 4], "little") for i in range(0, 28, 4)]


class AirAdapter(RAM.Adapter):
    def __init__(self, wait_frames=2, **kw):
        kw.setdefault("swaps", (0x25, 0x27))
        super().__init__(**kw)
        self.air, self.id = None, 0
        self.wait_frames = wait_frames
        self.raw_broadcast = None
        self.parent, self.children, self.inbox = None, [], []
        self.connecting = None
        self.sent = self.received = 0
        self.pending, self.queued_max = [], 0

    # -------------------------------------------------------------- what the adapter tells its game
    def answer(self, cmd, data):
        air = self.air
        air.pull(air.now())
        air.tick()
        if cmd == 0x16:
            raw = b"".join(w.to_bytes(4, "little") for w in data)[:24]
            self.broadcast = raw.ljust(24, b"\0")
            return []
        if cmd == 0x17:                                 # system config: its low byte is the swap's timeout
            self.wait_frames = (data[0] & 0xFF if data else 0) or self.wait_frames      # (frames; Emerald 0x20)
            return []
        if cmd == 0x19:
            self.hosting = True
            return []
        if cmd == 0x1A:
            return [c.id | i << 16 for i, c in enumerate(self.children[:1])]
        if cmd == 0x1B:
            self.hosting = False
            return [c.id | i << 16 for i, c in enumerate(self.children[:1])]
        if cmd == 0x1C:
            self.searching = True
            return []
        if cmd in (0x1D, 0x1E):
            words = [w for h in air.hosts(self)[:4] for w in entry(h)] if self.searching else []
            if cmd == 0x1E:
                self.searching = False
            return words
        if cmd == 0x1F:
            host = next((h for h in air.hosts(self) if h.id == (data[0] & 0xFFFF if data else -1)), None)
            self.connecting = host
            if host is not None and not host.children:
                host.children.append(self)
                self.parent = host
                air.log.append((air.now(), self.id, f"joined {host.id:#06x}"))
            return []
        if cmd in (0x20, 0x21):
            ok = self.parent is not None and self.parent is self.connecting
            return [(0 if ok else (1 if cmd == 0x20 and self.connecting else 4)) << 24 | self.id]
        if cmd in (0x24, 0x25):
            self.transmit(list(data))
            return []
        if cmd == 0x27:                                 # "wait": the clock swap follows
            return []
        if cmd == 0x26:
            self.received += bool(self.inbox)
            return self.inbox.pop(0) if self.inbox else []
        if cmd == 0x30:
            self.hang_up()
            return []
        if cmd == 0x11:
            return [0xFF if (self.parent or self.children) else 0]
        if cmd == 0x13:
            state = 1 if self.hosting else 5 if self.parent else 0
            return [state << 24 | ((1 << 16 | self.parent.id) if self.parent else 0)]
        return super().answer(cmd, data)

    def transmit(self, words):
        """Held until a radio round (Air.tick) carries it: one packet a round, in order. (A game sends at
        most one a frame; the Python games aren't paced by a frame, so they can get ahead: `queued_max`.)"""
        if not words:
            return
        self.pending.append(list(words))
        self.queued_max = max(self.queued_max, len(self.pending))
        self.sent += 1
        self.air.log.append((self.air.now(), self.id, f"sent {len(words)} words"))

    def hang_up(self):
        for c in self.children:
            c.parent = None
        if self.parent:
            self.parent.children = [c for c in self.parent.children if c is not self]
        self.children, self.parent = [], None

    def wait_event(self):
        for _ in range(self.wait_frames * 16):
            self.air.pull(self.air.now())
            self.air.tick()
            if self.inbox:
                return 0x28
            yield ("delay", MS)
        return 0x28 if self.inbox else 0x27
