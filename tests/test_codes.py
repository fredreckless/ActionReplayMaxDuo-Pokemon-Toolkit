"""duo_codes.py: decryption, key changes, checks, ready-made codes and the launch program.

    python tests/test_codes.py

The vectors are Datel's own codes as published (an Emerald master code and its ID code). Where your
own Datel 1.06 image is in firmware/build/fw.bin, the key-change generator is checked against Datel's
routine run in an emulator, Datel's engine runs the ready-made codes, and the launch program runs on the
simulated DUO (Reckless v4.2). Nothing touches hardware.
"""
import os, sys, struct, time, zlib
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, ROOT, os.path.join(ROOT, "tools", "probes"), os.path.join(ROOT, "firmware")]
os.environ["ACTIONREPLAY_NO_LOG"] = "1"
import duo_codes as C

FW_PATH = os.path.join(ROOT, "firmware", "build", "fw.bin")
HAVE_FW = os.path.exists(FW_PATH) and zlib.crc32(open(FW_PATH, "rb").read()) == 0x1767E827
results = []


def t(name, ok):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'} {name}")


def offline():
    t("Datel's Emerald master code decrypts to hook 0x080005EC, type 1",
      C.decrypt_pair(0xD8BAE4D9, 0x4864DCE5) == (0xC40005EC, 0x00008401))
    t("its ID code decrypts to BPEE / 001DC0DE", C.decrypt_pair(0xA86CDBA5, 0x19BA49B3) == (0x45455042, C.ID_VALUE))
    t("encrypt is the inverse of decrypt", all(C.decrypt_pair(*C.encrypt_pair(a, v)) == (a, v)
                                              for a, v in ((0, 0), (0xDEADBEEF, 0x12345678), (0xFFFFFFFF, 1))))
    text = "# test\nMaster Code\nD8BAE4D9 4864DCE5\nA86CDBA5 19BA49B3\n\nMoney\n%08X-%08X\n" % C.encrypt_pair(0x04225BC4, 999999)
    pairs = C.parse(text)
    t("parse reads names, hyphens and comments", [p[0] for p in pairs] == ["Master Code", "Master Code", "Money"])
    t("encrypted codes are recognised", C.detect(pairs) == "encrypted")
    raw = [(n, *C.decrypt_pair(a, v)) for n, a, v in pairs]
    t("raw codes are recognised", C.detect(raw) == "raw")
    rows = C.decrypt_list(pairs)
    codes = C.launch_list(rows)
    t("the ID code is left out of the launch list", codes == [(0xC40005EC, 0x8401), (0x04225BC4, 999999)])
    t("check passes the Emerald list", C.check(codes, "BPEE") == [])
    t("check notices a missing master code", any("no master code" in p for p in C.check(codes[1:])))
    t("check notices a hook for another game", any("reads its keys at 0x080005f0" in p for p in C.check(codes, "BPRE", 0)))
    t("master makes Datel's Emerald code back", C.encrypt_pair(0xC4000000 | 0x080005EC & 0x1FFFFFF, C.MASTER_VALUE) == (0xD8BAE4D9, 0x4864DCE5))
    t("raw addresses: 0x02025BC4 <-> 0x00225BC4", C.raw_address(0x02025BC4) == 0x00225BC4 and C.code_address(0x00225BC4) == 0x02025BC4)
    t("the money code is a 32-bit write", C.describe(*C.write_code(0x02025BC4, 2, 999999)) == "write 32-bit 0x000f423f to 0x02025bc4")
    img = C.launch_image(codes)
    magic, n, crc, entry = struct.unpack_from("<IIII", img)
    t("the launch program is a valid RKR1 image", magic == C.RUN_MAGIC and n == len(img) - 16 and crc == zlib.crc32(img[16:]))


def with_firmware():
    if not HAVE_FW:
        print("SKIP firmware checks (Datel's 1.06 image isn't in firmware/build/fw.bin)")
        return
    from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB
    from unicorn.arm_const import UC_ARM_REG_SP, UC_ARM_REG_LR
    fw = open(FW_PATH, "rb").read()
    good = True
    for s10, s14 in ((0, 0), (0x12, 0x34), (0xFF, 0xFE), (0, 0x80), (7, 0)):
        mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        mu.mem_map(0x08000000, (len(fw) + 0xFFF) & ~0xFFF); mu.mem_write(0x08000000, fw)
        mu.mem_map(0x02000000, 0x40000); mu.mem_map(0x03000000, 0x8000)
        mu.mem_write(0x03002088, fw[0x2E354:0x2E354 + 0x2000])          # Datel's start-up .data copy
        mu.mem_write(0x02000010, bytes([s10])); mu.mem_write(0x02000014, bytes([s14]))
        mu.reg_write(UC_ARM_REG_SP, 0x03007F00); mu.reg_write(UC_ARM_REG_LR, 0x02030001)
        mu.emu_start(0x0800C441, 0x02030000, count=10000)
        good &= struct.unpack("<4I", mu.mem_read(0x02000020, 16)) == C.make_keys(s10, s14, fw)
    t("DEADFACE keys match Datel's 0x0800C440 for five seed pairs", good)
    keys = C.make_keys(0x12, 0x34, fw)
    dead = C.encrypt_pair(C.DEADFACE, 0x1234)
    later = C.encrypt_pair(0x04225BC4, 999999, keys)
    rows = C.decrypt_list([("", *dead), ("", *later)], fw)
    t("codes after a DEADFACE decrypt with the new keys", rows[0][3] == "keys" and rows[1][1:3] == (0x04225BC4, 999999))

    import ar_engine_sim as A
    money, coins = C.write_code(0x02025BC4, 2, 999999), C.write_code(0x02025BC8, 1, 9999)
    m = A.Machine([money, coins], 1)
    m.program_hook(); m.run(5)
    t("Datel's engine applies the ready-made money and coins codes",
      struct.unpack("<IH", bytes(m.mu.mem_read(0x02025BC4, 6))) == (999999, 9999))

    import hwsim, fixtures, paths, maxduo_saves as M, duo_events as W
    M.SHORT_TIMEOUT = 800
    hw = hwsim.Hw(paths.read_build("fw_v42.bin"), hwsim.make_game_rom(), "sanyo",
                  fixtures.make_gen3_save("May", 12345, save_no=337)).start()
    duo = M.MaxDuo(hwsim.Transport(hw)); duo.hello()
    hook = 0x08000200
    codes = [(0xC4000000 | (hook & 0x1FFFFFF), C.MASTER_VALUE), money, coins]
    W.upload(duo, M.LAB_STAGE, C.launch_image(codes), None)
    ran = duo.ask(W.CMD_RUN) == (W.CMD_RUN, W.RUN_ACK)
    for _ in range(40):
        time.sleep(0.25)
        if hw.bad:
            break
    time.sleep(2)
    c = hw.core
    c.write(0x0800009C, 2, 0x0120); blk = c.render(0x08020000, 0x2000); c.write(0x0800009C, 2, 0x0007)
    hi, lo = A.bl(hook, 0x08000020)
    # the test game is random bytes, so it faults once it starts: only the launch itself is checked
    t("launch: Datel's routine writes its engine and the codes to the block and patches the hook",
      ran and blk[0x400:0x400 + 0x5B4] == fw[0x2E510:0x2E510 + 0x5B4]
      and [struct.unpack_from("<II", blk, 0x9C0 + 8 * i) for i in range(4)] == codes + [(0, 0)]
      and c.read(hook, 2)[0] == hi and c.read(hook + 2, 2)[0] == lo
      and any("flash was programmed" in b for b in hw.bad))


def roms():
    import glob
    for path in sorted(glob.glob(os.path.join(ROOT, "*.gba")) + glob.glob(os.path.join(ROOT, "roms", "*.gba"))):
        rom = open(path, "rb").read(0x10000)
        game, rev = rom[0xAC:0xB0].decode("ascii", "replace"), rom[0xBC]
        want = C.known_hook(game, rev)
        if want is not None:
            t(f"the ReadKeys pattern finds {game} rev {rev}'s hook in your ROM", C.find_hook(rom) == want)


def codelist():
    """tools/codes/codelist.py: the code-list file Datel's receive-a-file command stores (docs/CODELIST.md)."""
    sys.path[:0] = [os.path.join(ROOT, "tools", "codes")]
    import codelist as CL
    for game, carts in CL.CARTS.items():
        for code, name in carts:
            blob, es = CL.file_image(game, None, (code, name))
            hdr, body = blob[:0x20], blob[0x20:]
            blocks = struct.unpack_from(">H", hdr, 0x1E)[0]
            ok = (hdr[:4] == code.encode() and hdr[4:4 + len(name)] == name.encode() and hdr[0x1B] == 0x1F
                  and len(body) == blocks * 0x80 and len(blob) % 8 == 0 and len(blob) <= 0x23000)
            n, = struct.unpack_from("<I", body)
            pos, walked, master_on = 4, 0, False
            for i in range(n):
                w, = struct.unpack_from("<I", body, pos)
                words, bits = w & 0xFFFF, w >> 16
                if i == 0:
                    master_on = bits == 0xC000 and C.decrypt_pair(*struct.unpack_from("<II", body, pos + 0x18)) == (
                        0xC4000000 | ({"ruby": 0x08000430, "emerald": 0x080005EC}[game] & 0x1FFFFFF), C.MASTER_VALUE)
                elif bits:
                    ok = False                                   # everything else starts switched off
                pos += 0x18 + 4 * words; walked += 1
            t(f"code list {name} ({code}): Datel's entry and {n} codes, master code on, the rest off, "
              f"{len(blob)} bytes", ok and walked == n == len(es) and master_on and body[pos:].strip(b"\0") == b"")


def secret_base_code():
    """secret_bases.ar_code: the Record Workshop's code for a base (the workshop's JavaScript gives the same lines)."""
    import secret_bases as S
    card = open(os.path.join(ROOT, "docs", "examples", "Willow.txt"), encoding="utf-8").read()
    sb3 = S.card_to_sb3(card, seed_from=1)
    for game, n in (("Ruby", 41), ("Emerald", 81)):
        lines = S.ar_code(sb3, game)
        raw = [C.decrypt_pair(*(int(w, 16) for w in l.split())) for l in lines]
        back = bytearray(160)
        for a, v in raw[1:]:
            if game == "Ruby":
                struct.pack_into("<I", back, C.code_address(a & 0x00FFFFFF) - 0x02025734 - 0x1A08 - 19 * 160, v)
            else:
                struct.pack_into("<H", back, (v >> 16) * 2 - 0x1A9C - 19 * 160, v & 0xFFFF)
        want = bytearray(S.normalise(sb3)); want[0x0D] = 0 if game == "Ruby" else (want[0x0D] or 2)
        t(f"secret base AR code for {game}: master code + {n - 1} writes that rebuild the base in slot 19",
          len(lines) == n and raw[0] == (S.AR_HOOK[game], 0x8401) and bytes(back) == bytes(want))


def record_part_codes():
    """record_codes.py: every Record Workshop part as a code; decrypted, the writes rebuild the part where it goes."""
    import glob, record_codes as RC
    for path in sorted(glob.glob(os.path.join(ROOT, "docs", "examples", "record", "*"))):
        part = RC.PART_OF_EXT[os.path.splitext(path)[1]]
        data = open(path, "rb").read()
        for game in ("Ruby", "Emerald"):
            if game == "Emerald" and part == "tower":
                continue
            lines = RC.code(part, data, game)
            raw = [C.decrypt_pair(*(int(w, 16) for w in l.split())) for l in lines]
            block, first, size, places, end = RC.DEST[part][RC.fam(game)]
            mem = {}
            for a, v in raw[1:]:
                if game == "Ruby":
                    at, n = C.code_address(a & 0x00FFFFFF) - RC.RUBY_BLOCK[block], {0x04: 4, 0x02: 2}[a >> 24]
                    for i in range(n): mem[at + i] = v >> (8 * i) & 0xFF
                else:
                    at = (v >> 16) * 2
                    mem[at], mem[at + 1] = v & 0xFF, v >> 8 & 0xFF
            ok = raw[0] == (RC.HOOK[game], C.MASTER_VALUE)
            for k, (fixed, item) in enumerate(RC.items_of(part, data)):
                slot = fixed if fixed is not None else (places - 1 - k if end == "end" else k)
                want = RC.for_game(part, item, game)
                ok &= [mem.get(first + slot * size + i) for i in range(len(want))] == list(want)
            t(f"{RC.LABEL[part]} code for {game} ({os.path.basename(path)}): {len(lines)} lines rebuild it in place", ok)


if __name__ == "__main__":
    offline(); codelist(); secret_base_code(); record_part_codes(); roms(); with_firmware()
    print(f"\n{sum(results)}/{len(results)} passed")
    sys.stdout.flush()
    os._exit(0 if all(results) else 1)
