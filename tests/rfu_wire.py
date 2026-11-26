"""
A link cable in pure Python, for two generators that speak hwsim's link-port operations to each other
(tests/rfu_game_model.py's Game and tests/rfu_adapter_model.py's Adapter): no emulator in between. Both
sides use the same operations, so either can be the clock master:

  ("so", level)          this side's SO line
  ("wait_si", level, t)  until the other side's SO is at level: True, or False after t blocks
  ("arm", word)          clock slave, ready: word loaded, SO low
  ("wait_xfer", t)       until the other side clocks a word into us (we must be armed): the word, or None
  ("xfer", word[, 2])    clock a word as master: the other side's loaded word if it was armed, else its
                         idle SO level (all ones or zeros) and our word is lost, as on hardware
  ("delay", t)
  ("until_ready",)       until the other side is armed

Time is in emulator blocks (25 a scanline, as hwsim). A Clock runs any number of wires on one timeline, so
two games and their adapters (tests/rfu_air.py) move in step; `run_until(t)` lets an outside timeline (the
emulated DUO) pull this one along.
"""
XFER_BLOCKS = 6


class Side:
    def __init__(self, clock, gen, name):
        self.clock, self.gen, self.name = clock, gen, name
        self.peer = None
        self.so, self.armed, self.inbox = 1, None, None
        self.op, self.wake, self.done, self.result, self.error = None, 0, False, None, None
        self.send = None                                   # the value for the next resume

    def _cond(self):
        """None: not waiting on a condition; else the value to resume with, or False to keep waiting."""
        k = self.op[0]
        if k == "wait_si":
            return True if self.peer.so == self.op[1] else None
        if k == "wait_xfer":
            if self.inbox is not None:
                w, self.inbox = self.inbox, None
                return ("word", w)
            return None
        if k == "until_ready":
            return True if self.peer.armed is not None else None
        return None

    def ready(self, now):
        """Can this side take a step now? Sets self.send."""
        if self.done:
            return False
        if self.op is None:
            return True
        k = self.op[0]
        if k in ("wait_si", "wait_xfer", "until_ready"):
            c = self._cond()
            if c is not None:
                self.send = c[1] if isinstance(c, tuple) else c
                return True
            if self.wake is not None and now >= self.wake:
                self.send = False if k == "wait_si" else None
                return True
            return False
        return now >= self.wake

    def step(self, now):
        try:
            op = self.gen.send(self.send) if self.op is not None else next(self.gen)
        except StopIteration as e:
            self.done, self.result = True, e.value
            return
        except Exception as e:                             # (a model's LinkError ends that side)
            self.done, self.error = True, e
            return
        self.op, self.send = op, None
        k = op[0]
        if k == "so":
            self.so = op[1]
            self.wake = now
        elif k == "arm":
            self.armed, self.so, self.inbox = op[1], 0, None
            self.wake = now
        elif k == "delay":
            self.wake = now + op[1]
        elif k == "wait_si":
            self.wake = now + op[2]
        elif k == "wait_xfer":
            self.wake = None if len(op) < 2 or op[1] is None else now + op[1]
        elif k == "until_ready":
            self.wake = None
        elif k == "xfer":
            p = self.peer
            if p.armed is not None:
                got, p.armed, p.inbox = p.armed, None, op[1]
            else:
                got = 0xFFFFFFFF if p.so else 0
            self.send = got
            self.wake = now + XFER_BLOCKS
        else:
            raise ValueError(f"{self.name}: unknown operation {op!r}")


class Clock:
    def __init__(self):
        self.now = 0
        self.sides = []
        self.hooks = []                                    # called with the time after each step
        self.running = False

    def wire(self, master, slave, names=("game", "adapter")):
        a, b = Side(self, master, names[0]), Side(self, slave, names[1])
        a.peer, b.peer = b, a
        self.sides += [a, b]
        return a, b

    def run_until(self, t, max_steps=10_000_000):
        if self.running:                               # (a model pulling the clock from inside a step)
            return
        self.running = True
        try:
            self._run_until(t, max_steps)
        finally:
            self.running = False

    def _run_until(self, t, max_steps):
        steps = 0
        while True:
            moved = True
            while moved:                                   # everything that can happen now
                moved = False
                for s in self.sides:
                    if s.ready(self.now):
                        s.step(self.now)
                        moved = True
                        steps += 1
                        if steps > max_steps:
                            raise RuntimeError("the wire is spinning without time passing")
            for h in self.hooks:
                h(self.now)
            wakes = [s.wake for s in self.sides if not s.done and s.wake is not None and s.wake > self.now]
            if not wakes or min(wakes) > t:
                self.now = max(self.now, t)
                return
            self.now = min(wakes)

    def run(self, until_done, limit):
        """Run until until_done() or the time limit (blocks)."""
        while not until_done() and self.now < limit:
            self.run_until(self.now + 400)
        return until_done()
