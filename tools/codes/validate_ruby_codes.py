"""validate_ruby_codes.py - run English Ruby 1.1's own functions on a snapshot of the running game (from
codes_rehearsal.py), with and without each code's effect, to show what the game does with it.

    python3 tools/codes/validate_ruby_codes.py [RUBY_1.1.gba] [SNAPSHOT_DIR]

Function addresses are from pret's pokeruby_rev1.sym. The ROM and snapshot stay local (Nintendo's)."""
import os, sys, struct
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [R, R + "/tools/probes"]
from unicorn import *
from unicorn.arm_const import *
import glob
import duo_events as W, ar_engine_sim as A
ROM = open(sys.argv[1] if len(sys.argv) > 1 else glob.glob(R + "/*Ruby*V1.1*.gba")[0], "rb").read()
SNAP = sys.argv[2] if len(sys.argv) > 2 else os.path.expanduser("~/vbuild/runs/codes")
SB1 = 0x02025734; DAYCARE = SB1 + 0x2F9C; FLAGS = SB1 + 0x1220; VARS = SB1 + 0x1340
PARTY_COUNT, PARTY = 0x03004350, 0x03004360
F = dict(UpdatePerDay=0x0806A3B0, GiveEggFromDaycare=0x080421C0, TakeSelected=0x08041590, IsRoamerAt=0x0813443C)
SWI = {0x081E0838: "Sqrt", 0x081E0804: "CpuSet", 0x081E0800: "CpuFastSet"}
STOP = 0x0203FF00

def machine():
    mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB); mu.ctl_set_cpu_model(UC_CPU_ARM_926)
    mu.mem_map(0x08000000, 0x1000000); mu.mem_write(0x08000000, ROM)
    mu.mem_map(0x02000000, 0x40000); mu.mem_write(0x02000000, open(SNAP + "/ewram.bin", "rb").read())
    mu.mem_map(0x03000000, 0x8000); mu.mem_write(0x03000000, open(SNAP + "/iwram.bin", "rb").read())
    for base, size in ((0x04000000, 0x1000), (0x05000000, 0x1000), (0x06000000, 0x18000), (0x07000000, 0x1000), (0x0E000000, 0x10000), (0, 0x4000)):
        mu.mem_map(base, size)
    mu.mem_write(STOP, b"\xfe\xe7")
    def swi(mu, addr, size, _):
        name = SWI[addr]; r = [mu.reg_read(x) for x in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2)]
        if name == "Sqrt":
            mu.reg_write(UC_ARM_REG_R0, int(r[0] ** 0.5))
        else:
            n = r[2] & 0x1FFFFF; fixed = r[2] >> 24 & 1; wide = name == "CpuFastSet" or r[2] >> 26 & 1
            step = 4 if wide else 2
            src = mu.mem_read(r[0], step) if fixed else mu.mem_read(r[0], n * step)
            mu.mem_write(r[1], bytes(src) * n if fixed else bytes(src))
        mu.reg_write(UC_ARM_REG_PC, mu.reg_read(UC_ARM_REG_LR))
    for a in SWI: mu.hook_add(UC_HOOK_CODE, swi, begin=a, end=a + 1)
    return mu

def call(mu, fn, *args):
    for reg, val in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), args): mu.reg_write(reg, val)
    mu.reg_write(UC_ARM_REG_SP, 0x03007E00); mu.reg_write(UC_ARM_REG_LR, STOP | 1)
    mu.emu_start(fn | 1, STOP, count=5_000_000)
    return mu.reg_read(UC_ARM_REG_R0)

r16 = lambda mu, a: struct.unpack("<H", mu.mem_read(a, 2))[0]
w16 = lambda mu, a, v: mu.mem_write(a, struct.pack("<H", v))
w32 = lambda mu, a, v: mu.mem_write(a, struct.pack("<I", v))
results = []
def check(name, ok, detail):
    results.append(ok); print(f"{'PASS' if ok else 'FAIL'} {name}: {detail}", flush=True)

def parents(mu):
    mu.mem_write(DAYCARE, A.make_pk3(288, [10] * 6, exp=135, pid=0x000000F0)[:80])         # Zigzagoon, male, Lv 5
    mu.mem_write(DAYCARE + 0x50, A.make_pk3(288, [10] * 6, exp=135, pid=0x00000010)[:80])  # Zigzagoon, female

def last_mon(mu):
    n = mu.mem_read(PARTY_COUNT, 1)[0]
    raw = bytes(mu.mem_read(PARTY + 100 * (n - 1), 100))
    f, problems = W.parse_pk3(raw)
    return n, f, raw, problems

# 1. Instant egg with chosen gender/ability: pendingEggPersonality = 0x01FE (the code), then the Day-Care Man's give
mu = machine(); parents(mu); w16(mu, DAYCARE + 0x118, 0x01FE); n0 = mu.mem_read(PARTY_COUNT, 1)[0]
call(mu, F["GiveEggFromDaycare"])
n, f, raw, probs = last_mon(mu)
pid = f["pid"]
check("Instant egg (male, first ability)", n == n0 + 1 and f["egg"] and pid & 0xFFFF == 0x01FE and (pid & 0xFF) >= 127 and pid & 1 == 0 and not probs,
      f"party {n0}->{n}, egg={f['egg']}, species #{f['dex']} {f['name']}, PID {pid:08X} (low byte {pid & 0xFF:#x} >= 127: male; bit 0 = 0: first ability), checksum {'ok' if not probs else probs}")

# 2. Day-Care to Lv 100: steps = 1,640,000 (the code), withdraw slot 0
for steps, label in ((0, "without the code"), (1640000, "with the code")):
    mu = machine(); parents(mu); w32(mu, DAYCARE + 0x110, steps); w32(mu, DAYCARE + 0x114, steps)
    call(mu, F["TakeSelected"], DAYCARE, 0)
    n, f, raw, probs = last_mon(mu)
    lvl = raw[0x54]
    if steps: check("Day-Care to Lv 100", lvl == 100 and not probs, f"withdrawn {f['name']} is Lv {lvl} (was Lv 5), checksum {'ok' if not probs else probs}")
    else: print(f"     control, {label}: withdrawn at Lv {lvl}")

# 3. A new day on demand: VAR_DAYS = 0 (the code), the clock says day 7
for days_var, label in ((7, "control (VAR_DAYS already 7)"), (0, "with the code")):
    mu = machine(); w16(mu, VARS + 0x40 * 2, days_var)
    b = FLAGS + 0x8CA // 8; mu.mem_write(b, bytes([mu.mem_read(b, 1)[0] | 1 << (0x8CA % 8)]))    # FLAG_DAILY_PICKED_LOTTO_TICKET
    lot0 = (r16(mu, VARS + 0x4C * 2), r16(mu, VARS + 0x4B * 2)); mir0 = (r16(mu, VARS + 0x24 * 2), r16(mu, VARS + 0x25 * 2))
    mu.mem_write(0x0203F000, struct.pack("<hbbb", 7, 12, 0, 0))
    call(mu, F["UpdatePerDay"], 0x0203F000)
    flag = mu.mem_read(b, 1)[0] >> (0x8CA % 8) & 1
    lot = (r16(mu, VARS + 0x4C * 2), r16(mu, VARS + 0x4B * 2)); mir = (r16(mu, VARS + 0x24 * 2), r16(mu, VARS + 0x25 * 2))
    detail = f"lotto-ticket flag {'cleared' if not flag else 'still set'}, lottery number {lot0}->{lot}, Mirage Island roll {mir0}->{mir}, VAR_DAYS -> {r16(mu, VARS + 0x80)}"
    if days_var: print(f"     {label}: {detail}")
    else: check("A new day on demand", not flag and lot != lot0 and mir != mir0, detail)

# 4. Latios on Route 101: sRoamerLocation = 00 10 (the code), roamer active
for loc, label in ((0x1900, "control (roamer on Route 110)"), (0x1000, "with the code")):
    mu = machine(); mu.mem_write(SB1 + 0x3144 + 0x13, b"\1"); w16(mu, 0x02039302, loc)
    at = call(mu, F["IsRoamerAt"], 0, 0x10)
    if loc == 0x1900: print(f"     {label}: IsRoamerAt(Route 101) = {at}")
    else: check("Latios on Route 101", at == 1, f"IsRoamerAt(Route 101) = {at}")

print(f"{sum(results)}/{len(results)} passed"); os._exit(0)
