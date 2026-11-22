#!/usr/bin/env python3
"""How much of the MAX DUO does the Reckless toolkit use? Measured, not guessed.

    python tools/duo_memory_map.py [--quick]

1. GBA RAM (simulator): Datel's firmware v4.2 runs in tests/hwsim.py; every write to EWRAM
   (0x02000000-0x0203FFFF, 256 KB) and IWRAM (0x03000000-0x03007FFF, 32 KB) is recorded while the DUO
   (a) boots into USB server mode, (b) backs up a 128 KB save, (c) sends a multiboot program with
   mbsend (path A), to a simulated GBA. Reported per 1 KB, as "used" / "never written".
2. The DUO's own flash (512 KB): what the firmware image occupies, and which stretches of it are blank
   (0xFF); the storage and code-database areas are listed from docs/FINDINGS.md (their contents are on
   the device, not in the repository).
Nothing touches hardware.
"""
import os, sys, types, tempfile, collections
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import test_v4 as T
import hwsim
from unicorn import UC_HOOK_MEM_WRITE

EW, EW_END = 0x02000000, 0x02040000
IW, IW_END = 0x03000000, 0x03008000
KB = 1024


def ranges(pages, lo, hi):
    out, start = [], None
    for p in range(lo, hi, KB):
        used = p in pages
        if used and start is None:
            start = p
        if not used and start is not None:
            out.append((start, p)); start = None
    if start is not None:
        out.append((start, hi))
    return out


def fmt(rs):
    return ", ".join(f"{a:#010x}-{b - 1:#010x} ({(b - a) // KB} KB)" for a, b in rs) or "none"


def measure(label, run, phases):
    pages = collections.defaultdict(set)
    phase = {"now": "boot"}

    hw = hwsim.Hw(T.FW42, T.GAME, "sanyo", T.RUBY)
    T.LIVE.append(hw)

    def on_write(uc, access, addr, size, value, _):
        pages[phase["now"]].add(addr & ~(KB - 1))
    hw.mu.hook_add(UC_HOOK_MEM_WRITE, on_write, begin=EW, end=EW_END - 1)
    hw.mu.hook_add(UC_HOOK_MEM_WRITE, on_write, begin=IW, end=IW_END - 1)
    hw.start()
    duo = T.M.MaxDuo(hwsim.Transport(hw)); duo.hello()
    run(hw, duo, phase)
    hw.stop()
    return pages


def main():
    quick = "--quick" in sys.argv
    if T.FW42 is None:
        sys.exit("build the firmware first (firmware/build_firmware.py)")

    def run(hw, duo, phase):
        phase["now"] = "save backup"
        T.gba_save(duo)
        phase["now"] = "multiboot send"
        if not quick:
            import multiboot_model as MBM
            slave = MBM.MultibootSlave()
            hw.mb_bios = True
            hw.attach_mp_game(slave.run(), game_master=False)
            img = T.mb_image(body_len=0x1F000)          # near the largest the sender's buffer takes
            path = os.path.join(tempfile.mkdtemp(), "big.mb"); open(path, "wb").write(img)
            T.quiet(T.W.multiboot_session, duo, types.SimpleNamespace(file=path, seconds=200, send=True),
                    poll_s=0.2, stop_when=lambda: slave.result["handshake_done"])
    pages = measure("all", run, None)

    every = set().union(*pages.values())
    print("GBA RAM written by Datel's firmware + Reckless v4.2 in the simulator (1 KB granularity)\n")
    for ph in ("boot", "save backup", "multiboot send"):
        if ph in pages:
            print(f"  [{ph}] EWRAM: {fmt(ranges(pages[ph], EW, EW_END))}")
            print(f"  [{ph}] IWRAM: {fmt(ranges(pages[ph], IW, IW_END))}")
    used_ew = sum(1 for p in range(EW, EW_END, KB) if p in every)
    used_iw = sum(1 for p in range(IW, IW_END, KB) if p in every)
    print(f"\n  EWRAM pages ever written: {used_ew} of 256 KB; never written: {fmt(ranges(set(range(EW, EW_END, KB)) - every, EW, EW_END))}")
    print(f"  IWRAM pages ever written: {used_iw} of 32 KB; never written: {fmt(ranges(set(range(IW, IW_END, KB)) - every, IW, IW_END))}")

    fw = T.FW42
    print(f"\nThe DUO's flash (512 KB at 0x08000000): firmware image v4.2 = {len(fw)} bytes "
          f"(0x08000000-{0x08000000 + len(fw) - 1:#010x})")
    blank, start = [], None
    for i in range(0, len(fw), 256):
        b = fw[i:i + 256]
        if b == b"\xff" * len(b):
            start = i if start is None else start
        elif start is not None:
            blank.append((start, i)); start = None
    if start is not None:
        blank.append((start, len(fw)))
    big = [(a, b) for a, b in blank if b - a >= 1024]
    print("  blank (0xFF) stretches of 1 KB or more inside the image:",
          ", ".join(f"{0x08000000 + a:#010x}+{(b - a) // KB} KB" for a, b in big) or "none")
    print(f"  after the image, up to Datel's storage at 0x08030000: {0x30000 - len(fw)} bytes "
          f"({(0x30000 - len(fw)) / KB:.1f} KB) - contents on the device unknown here (lab read needed)")
    print("  0x08030000-0x0803BFFF Datel's storage (48 KB); 0x0803C000-0x0803FFFF (16 KB, not described);"
          " 0x08040000-0x0807FFFF code database (256 KB) - docs/FINDINGS.md")


if __name__ == "__main__":
    main()
