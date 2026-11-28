#!/usr/bin/env python3
"""How faithful is the simulated DUO? Replays every lab script ever run on the real DUO through the
simulator and compares what came back.

    python tools/probes/sim_vs_hw.py [--verbose] [--write]

Sources of real results: lab/lab_runner_log.txt (sessions up to 25 October; every result of 64 bytes
or less is printed, longer ones as a CRC) and, once it exists, lab_results/*.json from later sessions
(session 32). Scripts are found by name under lab/early and lab/sessions.

The cartridge differs (the simulator's is synthetic; the real one was Ruby, Sapphire, FireRed or
LeafGreen), so results are compared as SIGNATURES that don't depend on a game's contents:
  ff / zero / openbus     - every byte 0xFF, 0x00, or the GBA's open-bus pattern for that address
  const:XX                - one repeated byte
  exact:...               - registers, the header overlay, chip IDs and anything 4 bytes or shorter
  same-as:#k / new        - for checksums: equal to an earlier checksum in the same run, or not
  data                    - varied contents (redacted save data counts as data)
A result whose signatures differ is a MISMATCH: either the model is wrong there, or it has a fact
the hardware disagrees with. --write saves the report to lab/sim_accuracy.md.
"""
import ast, glob, json, os, re, struct, sys, zlib, collections

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests"), HERE]
os.environ["ACTIONREPLAY_NO_LOG"] = "1"

RES = re.compile(r"^  \('(\w+)', (\d+), (\d+)\): (.*)$")
BIG = re.compile(r"([\d,]+) bytes -> .*\(crc ([0-9A-F]{8})\)")


def open_bus(addr, n):
    return b"".join(struct.pack("<H", ((addr + i) >> 1) & 0xFFFF) for i in range(0, n + (n & 1), 2))[:n]


def exact_region(op, addr, n):
    return (n <= 4 or 0x09FE0000 <= addr < 0x0A000000 or 0x08000020 <= addr < 0x080000A0 and addr + n <= 0x080000A0)


def signature(op, addr, n, data=None, crc=None, earlier=()):
    """data: bytes (or None if redacted/unknown); crc: the CRC of a long result."""
    if op in ("crc", "crct"):
        val = data.hex() if data else None
        for k, (o2, v2) in enumerate(earlier):
            if o2 in ("crc", "crct") and v2 == val:
                return f"same-as:#{k}"
        return "new"
    if op in ("search", "wait16"):
        return None
    if data is None and crc is None:
        return "data"
    if data is None:
        if crc == zlib.crc32(b"\xFF" * n):
            return "ff"
        if crc == zlib.crc32(bytes(n)):
            return "zero"
        if crc == zlib.crc32(open_bus(addr, n)):
            return "openbus"
        return "data"
    if exact_region(op, addr, n):
        if addr == 0x09FE01C0 or addr == 0x09FE01C2:      # LINK_IN: the low byte is the last USB byte (traffic)
            return "linkin-high:" + bytes(data[i] for i in range(1, len(data), 2)).hex()
        return "exact:" + data.hex()
    if data == b"\xFF" * n:
        return "ff"
    if data == bytes(n):
        return "zero"
    if data == open_bus(addr, n):
        return "openbus"
    if op == "r32" and data == b"".join(open_bus(a, 2) * 2 for a in range(addr & ~3, (addr & ~3) + n, 4)):
        return "openbus32"
    if len(set(data)) == 1:
        return f"const:{data[0]:02x}"
    return "data"


def find_script(name):
    hits = glob.glob(os.path.join(ROOT, "lab", "early", name)) + glob.glob(os.path.join(ROOT, "lab", "sessions", "*", name))
    return hits[0] if hits else None


def log_runs():
    """[(job id, script path, [(op, addr, n, data|None, crc|None)])] from lab_runner_log.txt."""
    path = os.path.join(ROOT, "lab", "lab_runner_log.txt")
    runs, cur = [], None
    for line in open(path, encoding="utf-8", errors="replace"):
        if line.startswith("=== job"):
            cur = None
        elif line.startswith("args: ['--lab', 'script'"):
            name = ast.literal_eval(line[6:].strip())[2]
            cur = (name, find_script(os.path.basename(name)), [])
            runs.append(cur)
        elif cur and (m := RES.match(line.rstrip("\n"))):
            op, addr, n, rest = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)
            b = BIG.search(rest)
            if b:
                cur[2].append((op, addr, n, None, int(b.group(2), 16)))
            elif rest.startswith("["):
                cur[2].append((op, addr, n, None, None))
            else:
                try:
                    cur[2].append((op, addr, n, bytes.fromhex(rest), None))
                except ValueError:
                    cur[2].append((op, addr, n, None, None))
    return runs


def probe_runs():
    """The lab's own probe ('--lab probe'): register values, and per mapping the save area, the
    flash ID and what reads after leaving ID mode. Returns a list of dicts of hex strings (None = redacted)."""
    out, cur = [], None
    hexpat = r"((?:[0-9a-f]{2} )*[0-9a-f]{2})"
    lines = []
    for path in (os.path.join(ROOT, "lab", "lab_runner_log.txt"), os.path.join(ROOT, "lab_runner_log.txt")):
        if os.path.exists(path):
            lines += open(path, encoding="utf-8", errors="replace").readlines()
    for line in lines:
        if line.startswith("args: ['--lab', 'probe']"):
            cur = {"maps": []}; out.append(cur)
        elif line.startswith("=== job"):
            cur = None
        elif cur is not None:
            if m := re.search(r"registers: 0x09FE0160=([0-9a-f]{4})\s+0x09FFE140=([0-9a-f]{4})", line):
                cur["regs"] = (m.group(1), m.group(2))
            elif "DUO mapped:" in line:
                m = re.search(r"save area: " + hexpat, line)
                cur["duo_save"] = m.group(1) if m else None
            elif m := re.match(r"\s+map 0x([0-9A-F]{4}):", line):
                cur["maps"].append({"map": int(m.group(1), 16)})
            elif cur["maps"] and "save area" in line:
                m = re.search(r"save area " + hexpat + r"\s*$", line)
                cur["maps"][-1]["save"] = m.group(1) if m else None
            elif cur["maps"] and "flash ID" in line:
                m = re.search(r"flash ID " + hexpat + r" ->.*after exit: " + hexpat, line)
                if m:
                    cur["maps"][-1]["id"], cur["maps"][-1]["after"] = m.group(1), m.group(2)
    return [p for p in out if "regs" in p]


def compare_probes(sim, stats, mism, by_kind):
    import maxduo_saves as M
    runs = probe_runs()
    if not runs:
        return 0
    ops, legacy = M.lab_probe_ops(), []
    for o in ops:          # the recorded probes predate the extra lone F0 (session 33): replay them as they were
        if legacy and o == ("w8", 0x0E005555, 0xF0) and legacy[-1] == o:
            continue
        legacy.append(o)
    res = [d for o, d in sim.lab.run(legacy)]
    simv = {"regs": (res[0][::-1].hex() if False else struct.unpack("<H", res[0])[0], struct.unpack("<H", res[1])[0]),
            "duo_save": res[3].hex(" "), "maps": []}
    for k in range(3):
        t, sv, ident, after = res[4 + 4 * k: 8 + 4 * k]
        simv["maps"].append({"save": sv.hex(" "), "id": ident.hex(" "), "after": after.hex(" ")})
    def check(label, area, hw, sm):
        if hw is None:
            return
        ok = hw == sm
        stats["match" if ok else "mismatch"] += 1
        by_kind[(area, "match" if ok else "mismatch")] += 1
        if not ok:
            mism.append(("lab probe", label, "r", 0, 0, hw, sm))
    for p in runs:
        le = lambda h: int.from_bytes(bytes.fromhex(h), "little")        # the probe prints the raw bytes
        check("0x09FE0160", "control area", le(p["regs"][0]), simv["regs"][0])
        check("0x09FFE140", "control area", le(p["regs"][1]), simv["regs"][1])
        check("save area, DUO mapped", "save chip", p.get("duo_save"), simv["duo_save"])
        for hm, smp in zip(p["maps"], simv["maps"]):
            tag = f"map {hm['map']:#06x}"
            check(f"{tag} flash ID", "save chip", hm.get("id"), smp["id"])
            check(f"{tag} after leaving ID mode", "save chip", hm.get("after"), smp["after"])
            if hm.get("save") and ("62 13" in hm["save"] or hm["save"].startswith("ff ff")):
                check(f"{tag} save area", "save chip", hm["save"], smp["save"])
    return len(runs)


def json_runs():
    out = []
    for path in sorted(glob.glob(os.path.join(ROOT, "lab_results", "lab *.json"))):
        rec = json.load(open(path))
        m = re.search(r"script (\S+)", rec.get("note", ""))
        if not m:
            continue
        res = []
        for r in rec["results"]:
            o = r["op"]
            a = int(o[1], 0) if isinstance(o[1], str) else o[1]
            n = int(o[2], 0) if isinstance(o[2], str) else o[2]
            res.append((o[0], a, n, bytes.fromhex(r["hex"]), None))
        out.append((m.group(1), os.path.join(ROOT, m.group(1)), res))
    return out


def load_ops(path):
    import maxduo_saves as M
    spec = json.load(open(path))
    return M._lab_ops(spec)


class Sim:
    def __init__(self):
        import hwsim, fixtures, paths, maxduo_saves as M
        M.SHORT_TIMEOUT = 800
        game = hwsim.make_game_rom(size=0x400000, rom_size=0x1000000)   # data, then FF to 16 MB, open bus beyond
        save = fixtures.make_gen3_save("May", 12345, save_no=337)
        self.hw = hwsim.Hw(paths.read_build("fw_v42.bin"), game, "sanyo", save).start()
        self.duo = M.MaxDuo(hwsim.Transport(self.hw))
        self.duo.hello()
        self.lab = M.Lab(self.duo)
        self.M = M

    def run(self, ops):
        res = self.lab.run(ops, timeout=300000)
        return [(o[0], o[1], self.M._out_size(o) if o[0] not in ("r8", "r16", "r32") else o[2], d) for o, d in res]


CACHE = os.path.join(ROOT, "extracted", "sim_vs_hw_cache")      # simulator results per run (git-ignored)


def compare(verbose=False, budget_s=150):
    """Replays runs not yet in the cache, for up to budget_s seconds (the simulator is slow on long
    reads); run again to continue. Searches are left out on both sides (they have no signature)."""
    import time
    t_start = time.time()
    os.makedirs(CACHE, exist_ok=True)
    sim = None
    stats, mism, skipped = collections.Counter(), [], []
    runs = log_runs() + json_runs()
    by_kind = collections.Counter()
    for k, (name, path, hw_res) in enumerate(runs):
        print(f"  replaying {k + 1}/{len(runs)} {os.path.basename(name)}", file=sys.stderr, flush=True)
        if not path or not os.path.exists(path):
            skipped.append((name, "script not in the repository")); continue
        ops = load_ops(path)
        keep = [o for o in ops if o[0] != "search"]
        hw_res = [r for r in hw_res if r[0] != "search"]
        cache = os.path.join(CACHE, f"{k:03d}_{os.path.basename(name)}.json")
        if os.path.exists(cache):
            sim_res = [(o, a, n, bytes.fromhex(d)) for o, a, n, d in json.load(open(cache))]
        else:
            if time.time() - t_start > budget_s:
                skipped.append((name, "not replayed yet (time budget; run again)")); continue
            try:
                if sim is None:
                    sim = Sim()
                sim_res = sim.run(keep)
            except Exception as e:
                why = "the simulator stops on wide save-area reads (a guard for the toolkit's own code)" \
                    if "save bus is 8 bits wide" in str(e) else f"simulator refused or failed: {type(e).__name__}: {str(e)[:80]}"
                skipped.append((name, why))
                sim = None                      # start a fresh simulated DUO for the next run
                continue
            json.dump([(o, a, n, d.hex()) for o, a, n, d in sim_res], open(cache, "w"))
        if len(sim_res) != len(hw_res):
            skipped.append((name, f"{len(hw_res)} recorded results, {len(sim_res)} from the script")); continue
        import maxduo_saves as M
        maps, cur = [], 0x0120
        for o in keep:
            if o[0] == "w16" and o[1] == 0x0800009C:
                cur = o[2]
            if M._out_size(o) or o[0] in ("r8", "r16", "r32"):
                maps.append(cur)
        e_hw, e_sim = [], []
        for i, ((op, addr, n, hd, hc), (sop, sa, sn, sd)) in enumerate(zip(hw_res, sim_res)):
            mapped = maps[i] if i < len(maps) else 0x0120
            sh = signature(op, addr, n, hd, hc, e_hw)
            ss = signature(op, addr, n, sd if (hd is not None or op in ("crc", "crct")) else None,
                           zlib.crc32(sd) if hc is not None else None, e_sim) if sh is not None else None
            if hc is not None:
                ss = signature(op, addr, n, None, zlib.crc32(sd), e_sim)
            e_hw.append((op, hd.hex() if hd else None)); e_sim.append((op, sd.hex()))
            lo, hi = 0x08000020, 0x080000A0
            if hd is not None and op in ("r8", "r16", "r32") and addr <= lo and addr + n >= hi:
                a, b = lo - addr, hi - addr
                ok = hd[a:b] == sd[a:b]
                stats["match" if ok else "mismatch"] += 1
                by_kind[("header overlay", "match" if ok else "mismatch")] += 1
                if not ok:
                    mism.append((name, i, op, lo, hi - lo, "exact:" + hd[a:b].hex(), "exact:" + sd[a:b].hex()))
            if sh is None:
                continue
            area = ("control area" if 0x09FE0000 <= addr < 0x0A000000 else "header overlay" if 0x08000020 <= addr < 0x080000A0
                    else "save chip" if 0x0E000000 <= addr < 0x10000000 else "cartridge space" if 0x08000000 <= addr < 0x0A000000
                    else "other")
            if sh == "data" and ss.startswith("exact:"):
                ss = "data"
            content = (0x08000000 <= addr < 0x08100000 and not (0x08000020 <= addr < 0x080000A0)
                       and (mapped == 0x0120 or addr < 0x08800000)) or (mapped != 0x0120 and 0x08000000 <= addr < 0x09000000
                       and not (0x08000020 <= addr < 0x080000A0))
            if addr < 0x08000000:
                content = True            # the GBA's own RAM: power-on patterns and program state, not the DUO
            structural = {"openbus"}
            if area == "save chip" and sh != ss and "ff" not in (sh, ss) and not sh.startswith("exact") \
                    and not ss.startswith("exact"):
                content = True            # both awake: the saves themselves differ (real game vs synthetic)
            if sh != ss and content and not ({sh, ss} & structural):
                stats["content"] += 1; by_kind[(area, "content")] += 1
                continue
            if sh == ss or (sh == "data" and ss in ("data",) ):
                stats["match"] += 1; by_kind[(area, "match")] += 1
            else:
                stats["mismatch"] += 1; by_kind[(area, "mismatch")] += 1
                mism.append((name, i, op, addr, n, sh, ss))
        stats["runs"] += 1
    if sim is None:
        sim = Sim()
    stats["probe runs"] = compare_probes(sim, stats, mism, by_kind)
    if sim and hasattr(sim.hw, "stop"):
        sim.hw.stop()
    return stats, mism, skipped, by_kind, len(runs)


def report(stats, mism, skipped, by_kind, total, verbose):
    L = ["# Simulator against hardware", "",
         "Made by `tools/probes/sim_vs_hw.py`: every recorded lab result replayed through the simulated DUO and compared",
         "by content-independent signature (see the tool's notes).", "",
         f"- recorded script runs: {total}; replayed: {stats['runs']}; skipped: {len(skipped)}; lab probe runs: {stats['probe runs']}",
         f"- results compared: {stats['match'] + stats['mismatch']}; **match: {stats['match']}**; **mismatch: {stats['mismatch']}**",
         f"- set aside as contents, not behaviour: {stats['content']} (the real DUO's stored data and code database, the real "
         "game's ROM and the real firmware build differ from the simulator's synthetic ones; only open bus is compared there)", "",
         "| Area | Match | Mismatch | Contents (not compared) |", "|---|---|---|---|"]
    for area in ("header overlay", "control area", "save chip", "cartridge space", "other"):
        if by_kind[(area, "match")] or by_kind[(area, "mismatch")] or by_kind[(area, "content")]:
            L.append(f"| {area} | {by_kind[(area, 'match')]} | {by_kind[(area, 'mismatch')]} | {by_kind[(area, 'content')]} |")
    if mism:
        L += ["", "## Mismatches", "", "| Script | Result | Read | Hardware | Simulator |", "|---|---|---|---|---|"]
        seen = collections.Counter()
        for name, i, op, addr, n, sh, ss in mism:
            key = (os.path.basename(name), op, addr, n, sh, ss)
            seen[key] += 1
            if seen[key] == 1:
                where = f"#{i}" if isinstance(i, int) else i
                read = f"{op} {addr:#010x} +{n:#x}" if addr else "-"
                L.append(f"| {os.path.basename(name)} | {where} | {read} | {str(sh)[:48]} | {str(ss)[:48]} |")
    if skipped:
        L += ["", "## Not replayed", ""]
        reasons = collections.Counter(r for _, r in skipped)
        L += [f"- {n} x {r}" for r, n in reasons.most_common()]
        if verbose:
            L += [f"  - {name}: {r}" for name, r in skipped]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    v = "--verbose" in sys.argv
    text = report(*compare(v), v)
    print(text)
    if "--write" in sys.argv:
        open(os.path.join(ROOT, "lab", "sim_accuracy.md"), "w", encoding="utf-8").write(text)
    sys.stdout.flush()
    os._exit(0)          # skip Unicorn's teardown at interpreter exit, which can crash
