"""The Action Replay's game-time hardware in the core (docs/AR_ENGINE.md): the block-backed header
overlay, the ROM-patch slots, mapping 0x0067's window and registers, and the save chip staying awake
while the trampoline switches 0x0007 <-> 0x0067. A model from Datel's code (tools/probes/ar_engine_sim.py
runs Datel's real engine on it); not yet confirmed on hardware.

    python virtual/tests/test_ar.py
"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "core"))
import duocore

CTRL, MAP = 0x09FE0000, 0x0800009C
TESTS = []


def test(f):
    TESTS.append(f)
    return f


def core_with_block():
    fw = bytearray(b"\xff" * 0x30000)
    blk = bytearray(0x2000)
    blk[0x20:0x40] = bytes(range(0x20, 0x40))               # stand-in trampoline
    blk[0x400:0x410] = b"ENGINE-STANDIN.."
    blk[0x9C0:0x9C8] = struct.pack("<II", 0x00200100, 0x5A)
    fw[0x20000:0x22000] = blk
    game = bytearray(b"\x00" * 0x10000)
    game[0x200:0x204] = b"\x11\x22\x33\x44"
    return duocore.Core(bytes(fw), bytes(game), "sanyo", bytes(0x20000))


def rd(c, a, w=2):
    return c.read(a, w)[0]


@test
def test_overlay_shows_the_block():
    c = core_with_block()
    assert rd(c, 0x08000020) == 0x2120 and rd(c, 0x0800009C) == 0x0FF0
    c.write(MAP, 2, 0x0007)
    assert rd(c, 0x08000022) == 0x2322                        # game mapped: still the block's +0x20


@test
def test_patch_slots_replace_two_halfwords():
    c = core_with_block()
    hook = 0x08000200
    for off, v in ((0x000, hook >> 1 & 0xFFFF), (0x020, hook >> 17), (0x040, 0xF7FF),
                   (0x080, (hook >> 1) + 1 & 0xFFFF), (0x0A0, hook >> 17), (0x0C0, 0xFE0E)):
        c.write(CTRL + off, 2, v)
    assert rd(c, 0x08000200) == 0xFFFF                        # not while the DUO is mapped (its own flash shows)
    c.write(MAP, 2, 0x0007)
    assert rd(c, 0x08000200) == 0xF7FF and rd(c, 0x08000202) == 0xFE0E
    c.write(MAP, 2, 0x0101)
    assert rd(c, 0x08000200) == 0x2211                        # the plain game mapping: no patches


@test
def test_mode_0067_window_and_registers():
    c = core_with_block()
    c.write(MAP, 2, 0x0007)
    assert rd(c, CTRL + 0x400) == ((CTRL + 0x400) >> 1) & 0xFFFF          # 0x0007: open bus
    c.write(MAP, 2, 0x0067)
    assert c.read(CTRL + 0x400, 4)[0] == struct.unpack("<I", b"ENGI")[0]  # 0x0067: the block's engine
    assert c.read(CTRL + 0x9C0, 4)[0] == 0x00200100                         # and the code list
    c.write(CTRL + 0x180, 2, 0x1234)
    assert rd(c, CTRL + 0x180) == 0x1234                                    # the engine's own register
    assert rd(c, CTRL + 0x1C0) & 0x6000 == 0x6000                           # LINK_IN answers (switch ON)


@test
def test_save_chip_stays_awake_across_hook_calls():
    c = core_with_block()
    c.write(MAP, 2, 0x0007)
    rd(c, 0x08000000)                                         # the wake read
    assert c.awake
    for _ in range(3):
        c.write(MAP, 2, 0x0067); c.write(MAP, 2, 0x0007)
    assert c.awake, "the trampoline's 0x0067/0x0007 switches must not put the save chip to sleep"
    c.write(MAP, 2, 0x0120)
    assert not c.awake                                        # back to the DUO: asleep, as measured


if __name__ == "__main__":
    for t in TESTS:
        t(); print("PASS", t.__name__)
    print(f"{len(TESTS)} AR tests passed")
