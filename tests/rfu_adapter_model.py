"""
A Wireless Adapter as the clock SLAVE, for testing rfu_check (the DUO as the game, a real adapter in its
port) in the simulator. It is the other half of tests/rfu_game_model.py: what librfu's clock-master code
(librfu_intr.c sio32intr_clock_master, librfu_sio32id.c) expects of the adapter.

  ID exchange   Sio32ID as clock slave (sio32id_model.Side(0)), until the game has our ID 0x8001.
  Commands      armed with 0x80000000 while the game sends 0x9966LLCC and its LL words; then our
                answer 0x9966LL(CC+0x80) and its words, each clocked by the game's 0x80000000.
  Handshake     after every word: our SO high (busy), wait for the game's SO high, then load the next
                word with SO low (ready).

The answers are adapter.c's (what the DUO says when it plays the adapter), plus `hosts`: broadcasts
heard by a search. It is a generator for hwsim.Hw.attach_link_game (the same operations).
"""
import sio32id_model

LINE = 25
MS = 16 * LINE
IDLE = 0x80000000


class Adapter:
    def __init__(self, hosts=(), answers=None, busy=2, child=None, join_after=5, child_frames=(), swaps=()):
        self.hosts = [list(h) for h in hosts]          # 7 words each, as in a 0x1D answer
        self.answers = {0x10: [], 0x11: [0], 0x12: [0x00830117], 0x13: [0], 0x14: [0xFF],
                        0x15: [0, 0, 0, 0, 0, 0, 257], 0x16: [], 0x17: [], 0x1C: [], 0x3D: []}
        self.answers.update(answers or {})
        self.busy = busy                               # emulator blocks between "busy" and "ready"
        self.log = []                                  # (cmd, request words)
        self.searching = False
        self.id_done = False
        self.child, self.join_after, self.child_frames = child, join_after, [list(f) for f in child_frames]
        self.hosting, self.joined, self.polls, self.broadcast = False, False, 0, None
        self.swaps = set(swaps)                        # commands after which we take the clock (0x25, 0x27...)
        self.turns = []                                # (our command, the game's acknowledgement)

    def answer(self, cmd, data):
        if cmd == 0x16:
            self.broadcast = list(data)
        if cmd == 0x19:
            self.hosting = True
            return []
        if cmd == 0x1A:                                 # who has joined? (a child after join_after polls)
            self.polls += 1
            if self.hosting and self.child is not None and self.polls > self.join_after:
                self.joined = True
            return [self.child] if self.joined else []
        if cmd == 0x1B:
            self.hosting = False
            return []
        if cmd == 0x26:
            return self.child_frames.pop(0) if self.joined and self.child_frames else []
        if cmd == 0x30:
            self.joined = False
            return []
        if cmd == 0x1C:
            self.searching = True
        if cmd in (0x1D, 0x1E):
            words = [w for h in self.hosts for w in h] if self.searching else []
            if cmd == 0x1E:
                self.searching = False
            return words
        if cmd in self.answers:
            return list(self.answers[cmd])
        return None                                    # unknown: refused (0xEE)

    def run(self):
        side = sio32id_model.Side(0)
        side.out = 0
        # ---- ID exchange (clock slave): answer every word, re-armed at once
        while True:
            yield ("arm", side.out)
            got = yield ("wait_xfer", 2000 * MS)
            if got is None:
                return self.log
            if got >> 16 == 0x9966:                     # (the game moved on to commands)
                first = got
                break
            side.intr(got)
            if side.last == 0x8001:
                self.id_done = True
                yield ("arm", IDLE)                     # command mode: idle, ready
                got = yield ("wait_xfer", 2000 * MS)
                if got is None:
                    return self.log
                first = got
                break
        # ---- commands
        word = first
        while True:
            if word >> 16 != 0x9966:                    # out of step: answer idle and wait for a header
                yield ("so", 1)
                yield ("wait_si", 1, 80 * MS)
                yield ("arm", IDLE)
                word = yield ("wait_xfer", 2000 * MS)
                if word is None:
                    return self.log
                continue
            cmd, n = word & 0xFF, (word >> 8) & 0xFF
            data = []
            for i in range(n):                          # the game's request words
                yield from self._handshake()
                yield ("arm", IDLE)
                w = yield ("wait_xfer", 100 * MS)
                if w is None:
                    break
                data.append(w)
            self.log.append((cmd, data))
            ans = self.answer(cmd, data)
            words = [0x99660000 | (len(ans) << 8) | (cmd | 0x80)] + ans if ans is not None else [0x996601EE, 1]
            for w in words:                             # our answer, each word clocked by the game's idle
                yield from self._handshake()
                yield ("arm", w)
                got = yield ("wait_xfer", 100 * MS)
                if got is None:
                    break
            yield from self._handshake()
            if ans is not None and cmd in self.swaps:
                yield from self._master_turn()
            yield ("arm", IDLE)
            if cmd == 0x3D:
                yield ("delay", 10 * MS)
                return self.log
            word = yield ("wait_xfer", 2000 * MS)
            if word is None:
                return self.log

    def wait_event(self):
        """After a clock swap: what to tell the game, and when. Here: a frame, then 'nothing happened'."""
        yield ("delay", 16 * MS)
        return 0x27

    def _master_turn(self):
        """The clock swap (librfu's sio32intr_clock_slave on the game's side): we clock our command
        (0x99660027 nothing happened, 0x28 data ready, 0x29 disconnected) and its acknowledgement."""
        yield ("so", 0)                                 # done: the game goes low and arms as clock slave
        yield ("until_ready",)
        cmd = yield from self.wait_event()
        yield ("xfer", 0x99660000 | cmd, 2)
        yield ("wait_si", 1, 100 * MS)
        yield ("so", 1)
        yield ("wait_si", 0, 100 * MS)                  # it has loaded its acknowledgement
        yield ("so", 0)
        ack = yield ("xfer", IDLE, 2)
        yield ("wait_si", 1, 100 * MS)
        yield ("so", 1)
        yield ("wait_si", 0, 100 * MS)                  # the game is clock master again
        self.turns.append((0x99660000 | cmd, ack))

    def _handshake(self):
        yield ("so", 1)                                 # busy
        yield ("wait_si", 1, 80 * MS)                   # the game has seen it and raised its own
        yield ("delay", self.busy)


def union_room_host(trainer=12345, name=b"\xc3\xbb\xc9\xc5\xff\x00\x00\x00", activity=0x40, compat=0x0F82):
    """A game hosting in the Union Room as a 0x1D entry (7 words): id 0x1234, slot 0, serial 0x0002,
    RfuGameData (compatibility, trainer id, ..., activity), librfu's checksum, user name."""
    gname = bytearray(13)
    gname[0:2] = compat.to_bytes(2, "little")
    gname[2:4] = trainer.to_bytes(2, "little")
    gname[10] = activity
    check = (~(sum(gname[:8]) + sum(name)) & 0xFF)
    raw = bytes([0x34, 0x12, 0, 0, 0x02, 0x00]) + bytes(gname) + bytes([check]) + bytes(name)
    return [int.from_bytes(raw[i:i + 4], "little") for i in range(0, 28, 4)]
