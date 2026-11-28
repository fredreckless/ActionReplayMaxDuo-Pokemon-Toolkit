"""Session 32's probes (tools/probes/duo_probes.py) against the simulated DUO with Reckless v4.2.

    python tests/test_probes.py

Each probe must pass the PC's validation, run to completion on the GBA-side interpreter, leave the
DUO mapped back to its own program, and produce a summary. The simulator only knows the link
registers, so the values are not the point; the scripts and the report are.
"""
import os, sys, json, tempfile, time, struct
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, ROOT, os.path.join(ROOT, "tools", "probes")]
os.environ["ACTIONREPLAY_NO_LOG"] = "1"
import paths, hwsim, fixtures, maxduo_saves as M, duo_probes as P

M.SHORT_TIMEOUT = 800


def offline():
    """The offline analysers on Datel's own image, when it is here (CRC 1767E827)."""
    import zlib, fw_regscan, fw_map
    path = os.path.join(ROOT, "firmware", "build", "fw.bin")
    if not os.path.exists(path) or zlib.crc32(open(path, "rb").read()) != 0x1767E827:
        print("SKIP offline analysers (Datel's 1.06 image isn't in firmware/build/fw.bin)")
        return 0
    fw = open(path, "rb").read()
    fails = 0
    lits, refs, acc, vals, unused = fw_regscan.scan(fw)
    for reg, kind in ((0x09FE01C0, "R16"), (0x09FE01E0, "W16"), (0x09FE0160, "R16"), (0x09FFE140, "W16"), (0x0800009C, "W16")):
        ok = kind in acc.get(reg, {})
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'} fw_regscan finds {kind} at {reg:#010x}")
    datel = sorted({c for c in range(2, 0x28) if fw_map.word(fw, fw_map.JUMPTABLE + (c - 2) * 4) != fw_map.UNKNOWN})
    ok = datel == [0x02, 0x0A, 0x0B, 0x0C, 0x11, 0x12, 0x13, 0x1A, 0x1C, 0x22, 0x24, 0x25, 0x26, 0x27]
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} fw_map: Datel's command table answers {' '.join(f'{c:02X}' for c in datel)}")
    return fails


def trace_selftest():
    """usb_trace on a synthetic USBPcap capture: five HELLOs, answers 9 ms later, one broken turn."""
    import struct, usb_trace as U
    def pkt(ep, info, payload):
        return struct.pack("<HQIHBHHBBI", 27, 0, 0, 0, info, 0, 0, ep, 1, len(payload)) + payload
    recs, t = [], 0.0
    for _ in range(5):
        recs.append((t, pkt(0x02, 0, b"CBW\x02" + bytes(4)))); t += 0.009
        recs.append((t, pkt(0x81, 1, b"SBW\x03" + struct.pack("<I", 0x104)))); t += 0.001
    recs.append((t, pkt(0x81, 1, b"SBW\x03" + bytes(4))))          # a second DUO packet in a row
    out = struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 249)
    for t, p in recs:
        out += struct.pack("<IIII", int(t), int(round((t % 1) * 1e6)), len(p), len(p)) + p
    path = os.path.join(tempfile.gettempdir(), "duo_trace_test.pcap")
    open(path, "wb").write(out)
    rows, broken, gaps, census = U.decode(path)
    ok = len(rows) == 11 and len(broken) == 1 and abs(sorted(gaps)[2] - 9.0) < 0.01 and census[0x02] == 5
    print(f"{'PASS' if ok else 'FAIL'} usb_trace decodes a synthetic capture (11 packets, 1 broken turn, 9 ms answers)")
    return 0 if ok else 1


def signature_selftest():
    """sim_vs_hw's content-independent signatures."""
    import sim_vs_hw as S
    cases = [(S.signature("r8", 0x0E000000, 16, b"\xff" * 16), "ff"),
             (S.signature("r16", 0x09000000, 16, S.open_bus(0x09000000, 16)), "openbus"),
             (S.signature("r8", 0x0E000000, 65536, None, 0xDEAB7E4E), "ff"),
             (S.signature("r16", 0x09FE0160, 2, b"\0\0"), "exact:0000"),
             (S.signature("r8", 0x08000100, 16, bytes(range(16))), "data"),
             (S.signature("crc", 0x08000000, 4, b"abcd", None, [("crc", b"abcd".hex())]), "same-as:#0")]
    bad = [(got, want) for got, want in cases if got != want]
    print(f"{'PASS' if not bad else 'FAIL'} sim_vs_hw signatures ({len(cases)} cases){'' if not bad else ': ' + str(bad)}")
    return len(bad) > 0


def ar_engine():
    """Datel's real trampoline and engine on the modelled game-time hardware, then the live engine
    answering a simulated PC through the USB-chip model (docs/AR_ENGINE.md, LIVE_VIEW_PLAN.md stage C)."""
    import zlib
    path = os.path.join(ROOT, "firmware", "build", "fw.bin")
    if not os.path.exists(path) or zlib.crc32(open(path, "rb").read()) != 0x1767E827:
        print("SKIP AR engine (Datel's 1.06 image isn't in firmware/build/fw.bin)")
        return 0
    import ar_engine_sim as A
    m = A.Machine([(0x00200100, 0x0000005A)], 1)
    m.program_hook()
    out = bytes(m.run(5))
    ok1 = out[0] == 0x5A and m.calls == 5 and m.maps_seen[:2] == [0x67, 0x07]
    print(f"{'PASS' if ok1 else 'FAIL'} Datel's engine applies a code at the hook (5 calls, 0x0067 then 0x0007)")
    ok2 = A.live_test()
    print(f"{'PASS' if ok2 else 'FAIL'} the live engine serves 64 bytes of game RAM to the PC")
    ok3 = A.live_party_test()
    print(f"{'PASS' if ok3 else 'FAIL'} duo_live.py decodes a Ruby party read through the live engine")
    ok4 = launcher_dry_run()
    print(f"{'PASS' if ok4 else 'FAIL'} the launcher has Datel's start routine write the block with the live engine and patch the hook")
    return (not ok1) + (not ok2) + (not ok3) + (not ok4)


def launcher_dry_run():
    """tools/probes/live_launch.py on the simulated DUO (v4.2): Datel's own 0x0800C5F8 writes the 8 KB
    block at 0x08020000 - live engine at +0x400, master code at +0x9C0, trampoline at +0x20 - and sets the
    patch slots so the hook reads BL 0x08000020 under mapping 0x0007. (hwsim flags the flash write, as it
    must: it is the one place the live view writes the DUO's flash.)"""
    import duo_events as W, live_launch as L, live_engine, ar_engine_sim as A
    hw = hwsim.Hw(paths.read_build("fw_v42.bin"), hwsim.make_game_rom(), "sanyo",
                  fixtures.make_gen3_save("May", 12345, save_no=337)).start()
    duo = M.MaxDuo(hwsim.Transport(hw)); duo.hello()
    hook = 0x08000200
    a, v = L.master_code(hook)
    W.upload(duo, M.LAB_STAGE, L.image(a, v), None)
    if duo.ask(W.CMD_RUN) != (W.CMD_RUN, W.RUN_ACK):
        return False
    for _ in range(40):
        time.sleep(0.25)
        if hw.bad:
            break
    time.sleep(2)
    c = hw.core
    c.write(0x0800009C, 2, 0x0120)
    blk = c.render(0x08020000, 0x2000)
    eng = live_engine.assemble()
    c.write(0x0800009C, 2, 0x0007)
    hi, lo = A.bl(hook, 0x08000020)
    return (blk[0x400:0x400 + len(eng)] == eng and struct.unpack_from("<II", blk, 0x9C0) == (a, v)
            and c.read(hook, 2)[0] == hi and c.read(hook + 2, 2)[0] == lo
            and all("flash was programmed" in b for b in hw.bad))


def main():
    fails = offline() + trace_selftest() + signature_selftest() + ar_engine()
    fw = paths.read_build("fw_v42.bin")
    hw = hwsim.Hw(fw, hwsim.make_game_rom(), "sanyo", fixtures.make_gen3_save("May", 12345, save_no=337)).start()
    try:
        duo = M.MaxDuo(hwsim.Transport(hw))
        duo.hello()
        lab = M.Lab(duo)
        for name in P.PROBES:
            ops = P.build(name)
            if name == "p_switch":                      # 20 s on hardware; keep the sim quick
                ops = [o if o[0] != "sample16" else ("sample16", o[1], 50 | (1 << 16)) for o in ops]
            t0 = time.time()
            try:
                res = lab.run(ops, timeout=120000)
                rec = {"note": f"script lab/sessions/session32/{name}.json",
                       "results": [{"op": [o[0], hex(o[1]), hex(o[2])], "hex": d.hex()} for o, d in res]}
                text = P.summarise(name, rec)
                assert text, "empty summary"
                print(f"PASS {name} ({time.time() - t0:.1f} s, {len(res)} results)")
                print("     " + text.splitlines()[0][:110])
            except Exception as e:
                fails += 1
                print(f"FAIL {name}: {type(e).__name__}: {e}")
        print(f"DUO back on its own program: {duo.hello() is not None}")
    finally:
        hw.stop() if hasattr(hw, "stop") else None
    print("all probes passed" if not fails else f"{fails} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
