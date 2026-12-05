#!/usr/bin/env python3
"""duo_codes.py - Action Replay codes for the MAX DUO, from the PC.

    python duo_codes.py decrypt codes.txt            # show each code decrypted, with what it does
    python duo_codes.py check codes.txt [--game AXVE] # is there a master code, does its hook fit the game
    python duo_codes.py master HOOK                  # make a master code for a hook (e.g. 0x08000430)
    python duo_codes.py make money [--game AXVE]     # ready-made codes for Ruby/Sapphire (raw, then encrypted)
    python duo_codes.py encrypt codes.txt            # raw -> encrypted (default keys)
    python duo_codes.py launch codes.txt             # dry run: build the launch program and show it
    python duo_codes.py launch codes.txt --write-block   # start the game on the DUO with these codes

A codes file is plain text: one code per line as two 8-digit hex words ("D8BAE4D9 4864DCE5"), with
optional names on their own lines and '#' comments. Codes can be encrypted (as published for the AR MAX
and AR V3) or raw; the tool works out which (or say --raw / --encrypted).

How it works (docs/AR_ENGINE.md, docs/CODES.md):
  - Encrypted codes are TEA-decrypted with Datel's keys, exactly as the DUO's firmware does (0x0800C488).
    A DEADFACE code changes the keys for the codes after it; the new keys come from two tables in your
    own Datel 1.06 image (firmware/build/fw.bin), read at run time and never copied into this tool.
  - ID codes (value 001DC0DE) only name the game and are left out of the list.
  - "launch" builds a tiny program for the Reckless firmware (run from RAM with command 0x23) that hands
    the decrypted list to Datel's own start-with-codes routine (0x0800C5F8). That routine is the one
    Datel's menu uses: it writes the 8 KB code block at DUO flash 0x08020000 (Datel rewrites the same
    block every time you start a game with codes), patches the hook and starts the game.

--write-block is the only thing here that changes the DUO (that one 8 KB block). Everything else is
offline. The tool asks you to type YES before it sends anything.
"""
import argparse, os, re, struct, sys, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

M32 = 0xFFFFFFFF
DELTA = 0x9E3779B9
DEFAULT_KEYS = (0x7AA9648F, 0x7FAE6994, 0xC0EFAAD5, 0x42712C57)
ID_VALUE = 0x001DC0DE
DEADFACE = 0xDEADFACE
MAX_CODES = 200                                   # Datel's list: 0x640 bytes at block +0x9C0

# Datel's key tables in its firmware (0x0800C400): T1 in ROM, T2 in IWRAM 0x03002138, which its start-up
# copies from ROM 0x0802E354 -> 0x03002088 (so T2 sits at ROM 0x0802E404)
FW_T1, FW_T2 = 0x0800EF4C, 0x0802E354 + (0x03002138 - 0x03002088)

# The master-code hook: where each game reads the keys (ReadKeys), found by the same byte pattern in each
# ROM (docs/CODES.md); AXVE rev 2 read from a cartridge in session 39. Keyed by game code + revision
# byte (header 0xBC).
HOOKS = {("BPEE", None): 0x080005EC, ("BPEJ", None): 0x080005EC, ("BPED", None): 0x080005EC,
         ("BPEF", None): 0x080005EC, ("BPES", None): 0x080005EC, ("BPEI", None): 0x080005EC,
         ("BPRE", 0): 0x080005F0, ("BPGE", 1): 0x08000604,
         ("BPRE", 1): 0x08000604, ("BPGE", 0): 0x080005F0,           # (from pret rebuilds, Dec 2026)
         ("AXVE", 0): 0x08000430, ("AXVE", 1): 0x08000430, ("AXVE", 2): 0x08000430,
         ("AXPE", 0): 0x08000430, ("AXPE", 1): 0x08000430, ("AXPE", 2): 0x08000430, ("AXVJ", None): 0x08000434,
         ("AXVS", None): 0x08000564, ("AXVD", None): 0x08000564, ("AXVF", None): 0x08000564,
         ("AXVI", None): 0x08000564}
HOOK_PATTERN = re.compile(rb"\x00\xb5.\x48\x01\x88.\x4a\x10\x1c\x03\x1c\x4b\x40", re.S)
HOOK_OFFSET = 8
MASTER_VALUE = 0x00008401                          # hook type 1, 4 codes per call, bit 15: as Datel's own


# ---------------------------------------------------------------- TEA, as Datel's firmware does it
def decrypt_pair(a, v, keys=DEFAULT_KEYS):
    k0, k1, k2, k3 = keys
    s = (DELTA * 32) & M32
    for _ in range(32):
        v = (v - ((((a << 4) + k2) & M32) ^ ((a + s) & M32) ^ (((a >> 5) + k3) & M32))) & M32
        a = (a - ((((v << 4) + k0) & M32) ^ ((v + s) & M32) ^ (((v >> 5) + k1) & M32))) & M32
        s = (s - DELTA) & M32
    return a, v


def encrypt_pair(a, v, keys=DEFAULT_KEYS):
    k0, k1, k2, k3 = keys
    s = 0
    for _ in range(32):
        s = (s + DELTA) & M32
        a = (a + ((((v << 4) + k0) & M32) ^ ((v + s) & M32) ^ (((v >> 5) + k1) & M32))) & M32
        v = (v + ((((a << 4) + k2) & M32) ^ ((a + s) & M32) ^ (((a >> 5) + k3) & M32))) & M32
    return a, v


def firmware_image():
    for p in (os.path.join(HERE, "firmware", "build", "fw.bin"),):
        if os.path.exists(p):
            return open(p, "rb").read()
    return None


def make_keys(s10, s14, fw=None):
    """Datel's 0x0800C440: four keys from the two seed bytes (0x02000010, 0x02000014). Seeds 0, 0 give
    the default keys. Needs the firmware's tables."""
    if (s10, s14) == (0, 0):
        return DEFAULT_KEYS
    fw = fw or firmware_image()
    if fw is None:
        raise SystemExit("These codes contain a DEADFACE (key change) code. Decrypting them needs your own "
                         "Datel 1.06 image at firmware/build/fw.bin (see firmware/README.md).")
    t1 = fw[FW_T1 - 0x08000000:FW_T1 - 0x08000000 + 256]
    t2 = fw[FW_T2 - 0x08000000:FW_T2 - 0x08000000 + 256]
    keys = []
    for j in range(4):
        i = (s14 + j) & 0xFF
        k = 0
        for n in range(4):
            k = ((k << 8) | ((t1[(s10 + n) & 0xFF] + t2[i]) & 0xFF)) & M32
        keys.append(k)
    return tuple(keys)


# ---------------------------------------------------------------- reading codes
HEXPAIR = re.compile(r"^\s*([0-9A-Fa-f]{8})[\s:+-]*([0-9A-Fa-f]{8})\s*(?:#.*)?$")


def parse(text):
    """-> [(name, a, v)]: each code line with the name above it (or '')."""
    out, name = [], ""
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or s.startswith(";"):
            continue
        m = HEXPAIR.match(s)
        if m:
            out.append((name, int(m.group(1), 16), int(m.group(2), 16)))
        else:
            name = s.strip("[]: ")
    return out


def decrypt_list(pairs, fw=None):
    """Decrypts in order, following DEADFACE key changes. -> [(name, a, v, note)] with DEADFACE lines
    marked (note 'keys') so the caller can drop them."""
    keys, out = DEFAULT_KEYS, []
    for name, a, v in pairs:
        da, dv = decrypt_pair(a, v, keys)
        if da == DEADFACE:
            keys = make_keys((dv >> 8) & 0xFF, dv & 0xFF, fw)
            out.append((name, da, dv, "keys"))
        else:
            out.append((name, da, dv, ""))
    return out


def looks_decrypted(a, v):
    return is_master(a) or v == ID_VALUE or a == DEADFACE


def detect(pairs):
    """'encrypted' or 'raw', from whether the master/ID code reads sensibly after decryption."""
    if not pairs:
        return "raw"
    dec = decrypt_list(pairs[:4], fw=b"\0" * 0x30000)
    if any(looks_decrypted(a, v) for _, a, v, _n in dec):
        return "encrypted"
    if any(looks_decrypted(a, v) for _, a, v in pairs[:4]):
        return "raw"
    return "unknown"


def is_master(a):
    return (a >> 24) == 0xC4 and 0x08000000 <= ((a & 0x01FFFFFF) | 0x08000000) < 0x0A000000


def master_hook(a):
    return (a & 0x01FFFFFF) | 0x08000000


# ---------------------------------------------------------------- what a code does
SIZES = {0: "8-bit", 1: "16-bit", 2: "32-bit", 3: "?"}
CONDS = {1: "if ==", 2: "if !=", 3: "if < (signed)", 4: "if > (signed)", 5: "if < (unsigned)",
         6: "if > (unsigned)", 7: "if AND"}


def code_address(a):
    """The raw-code address: bits 0-19, with bits 20-23 giving the top nibble (0x00200100 -> 0x02000100)."""
    return ((a & 0x00F00000) << 4) | (a & 0x000FFFFF)


def raw_address(addr):
    return ((addr >> 4) & 0x00F00000) | (addr & 0x000FFFFF)


def describe(a, v):
    if is_master(a):
        return (f"master code: hook {master_hook(a):#010x}, type {v & 0xFF}, {(v >> 8) & 0x7F} codes "
                f"per call{', bit 15' if v & 0x8000 else ''}")
    if v == ID_VALUE:
        return f"ID code: game {struct.pack('<I', a).decode('ascii', 'replace')}"
    if a == DEADFACE:
        return f"key change (DEADFACE), seeds {(v >> 8) & 0xFF:#04x} {v & 0xFF:#04x}"
    if a == 0:
        return "special code (address 0: a slide, ROM patch or end marker; see the community AR V3 tables)"
    size, kind, sub = (a >> 25) & 3, (a >> 27) & 7, (a >> 30) & 3
    where = code_address(a)
    if kind == 0 and sub == 0:
        n = {0: 2, 1: 4, 2: 8}.get(size, 8)
        return f"write {SIZES[size]} {v & ((1 << (4 * n)) - 1):#0{n + 2}x} to {where:#010x}"
    if kind in CONDS:
        return f"{CONDS[kind]} {SIZES[size]} at {where:#010x} vs {v:#x} (type {kind}, subtype {sub})"
    return f"type {kind} subtype {sub}, {SIZES[size]}, {where:#010x}, {v:#010x}"


def check(codes, game=None, rev=None):
    """-> list of problems (strings). codes: decrypted [(a, v)] in launch order."""
    probs = []
    masters = [i for i, (a, _) in enumerate(codes) if is_master(a)]
    if not masters:
        probs.append("no master code: the game would start without a hook, so the codes would never run")
    elif masters[0] != 0:
        probs.append("the master code isn't first")
    if len(masters) > 1:
        probs.append(f"{len(masters)} master codes; Datel's routine uses the first")
    if len(codes) > MAX_CODES:
        probs.append(f"{len(codes)} code lines; the DUO holds {MAX_CODES}")
    if masters and game:
        want = known_hook(game, rev)
        got = master_hook(codes[masters[0]][0])
        if want is None:
            probs.append(f"no known hook for {game}{'' if rev is None else f' rev {rev}'} to compare with "
                         f"(the master code says {got:#010x})")
        elif want != got:
            probs.append(f"the master code hooks {got:#010x}, but {game} reads its keys at {want:#010x}")
    return probs


def known_hook(game, rev=None):
    return HOOKS.get((game, rev), HOOKS.get((game, None)))


def find_hook(rom):
    """The ReadKeys hook in a ROM (or its first few KB), by the same pattern as the table above."""
    m = HOOK_PATTERN.search(rom[:0x10000])
    return 0x08000000 + m.start() + HOOK_OFFSET if m else None


# ---------------------------------------------------------------- ready-made codes
# Ruby/Sapphire (their save blocks don't move): gSaveBlock1 0x02025734, money at +0x490, coins at +0x494
RECIPES = {
    "money": ("Max money (999,999)", [(0x02025734 + 0x490, 2, 999999)]),
    "coins": ("Max Game Corner coins (9,999)", [(0x02025734 + 0x494, 1, 9999)]),
}
RECIPE_GAMES = ("AXVE", "AXPE", "AXVJ", "AXPJ", "AXVD", "AXPD", "AXVF", "AXPF", "AXVS", "AXPS", "AXVI", "AXPI")


def write_code(addr, size, value):
    return (size << 25) | raw_address(addr), value


# ---------------------------------------------------------------- the launch program
PROGRAM_AT = 0x02038010
RUN_MAGIC = struct.unpack("<I", b"RKR1")[0]
DATEL_START_WITH_CODES = 0x0800C5F8
ENGINE_IMAGE, ENGINE_IWRAM, ENGINE_LEN = 0x0802E510, 0x03002244, 0x5B4   # Datel's in-game engine
CODES_LEN = MAX_CODES * 8


def launch_body(codes):
    """The program: copy Datel's engine from its image in the DUO's flash (0x0802E510) to IWRAM 0x03002244,
    where Datel's start-up would have put it (in server mode it isn't there), then call Datel's 0x0800C5F8
    with r0 = the code list."""
    from keystone import Ks, KS_ARCH_ARM, KS_MODE_THUMB
    head_len = 0
    for _ in range(2):
        codes_at = PROGRAM_AT + head_len
        src = f"""
            push {{r4, lr}}
            ldr  r0, ={ENGINE_IMAGE:#x}
            ldr  r1, ={ENGINE_IWRAM:#x}
            ldr  r2, ={ENGINE_LEN:#x}
        copy:
            ldrh r3, [r0]
            strh r3, [r1]
            adds r0, #2
            adds r1, #2
            subs r2, #2
            bne  copy
            ldr  r0, ={codes_at:#x}
            ldr  r3, ={DATEL_START_WITH_CODES | 1:#x}
            bl   via_r3
            movs r0, #0
            pop  {{r4}}
            pop  {{r1}}
            bx   r1
        via_r3:
            bx   r3
            .ltorg
        """
        head, _ = Ks(KS_ARCH_ARM, KS_MODE_THUMB).asm(src, PROGRAM_AT)
        head = bytes(head) + b"\0" * (-len(head) % 4)
        head_len = len(head)
    lst = b"".join(struct.pack("<II", a, v) for a, v in codes)
    body = head + lst + bytes(CODES_LEN - len(lst))
    assert PROGRAM_AT + len(body) <= 0x0203AE00
    return body


def launch_image(codes):
    if len(codes) > MAX_CODES:
        raise ValueError(f"{len(codes)} codes; the DUO holds {MAX_CODES}")
    body = launch_body(codes)
    return struct.pack("<IIII", RUN_MAGIC, len(body), zlib.crc32(body), 1) + body


# ---------------------------------------------------------------- the command line
def load(path, mode="auto"):
    text = sys.stdin.read() if path == "-" else open(path, encoding="utf-8", errors="replace").read()
    pairs = parse(text)
    if not pairs:
        raise SystemExit(f"No codes found in {path} (expected lines like 'D8BAE4D9 4864DCE5').")
    if mode == "auto":
        mode = detect(pairs)
        if mode == "unknown":
            raise SystemExit("Can't tell whether these codes are encrypted (no master or ID code at the top). "
                             "Say --encrypted or --raw.")
    if mode == "encrypted":
        rows = decrypt_list(pairs)
    else:
        rows = [(n, a, v, "") for n, a, v in pairs]
    return mode, rows


def launch_list(rows):
    """The codes Datel's routine gets: everything but ID and key-change lines."""
    return [(a, v) for _n, a, v, note in rows if note != "keys" and v != ID_VALUE]


def show(rows):
    last = None
    for name, a, v, note in rows:
        if name != last and name:
            print(f"  [{name}]")
            last = name
        print(f"    {a:08X} {v:08X}   {describe(a, v)}")


def main(argv=None, transport=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=("decrypt", "check", "master", "make", "encrypt", "launch", "hook"))
    ap.add_argument("arg", nargs="?")
    ap.add_argument("--game", help="game code, e.g. AXVE (Ruby USA)")
    ap.add_argument("--rev", type=int, help="game revision (header byte 0xBC)")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--raw", action="store_const", dest="mode", const="raw")
    g.add_argument("--encrypted", action="store_const", dest="mode", const="encrypted")
    ap.add_argument("--write-block", action="store_true",
                    help="really launch: writes the DUO's 8 KB code block (asks first)")
    ap.add_argument("--yes", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--out", help="launch: also save the launch program to this file")
    o = ap.parse_args(argv)
    mode = o.mode or "auto"

    if o.command == "master":
        if not o.arg:
            if not o.game or known_hook(o.game, o.rev) is None:
                raise SystemExit("Give a hook address, or --game with a known game.")
            hook = known_hook(o.game, o.rev)
        else:
            hook = int(o.arg, 0)
        a, v = 0xC4000000 | (hook & 0x01FFFFFF), MASTER_VALUE
        ea, ev = encrypt_pair(a, v)
        print(f"Master code for hook {hook:#010x}:\n  encrypted  {ea:08X} {ev:08X}\n  raw        {a:08X} {v:08X}")
        return (a, v)

    if o.command == "hook":
        rom = open(o.arg, "rb").read()
        h = find_hook(rom)
        print(f"{o.arg}: game {rom[0xAC:0xB0].decode('ascii', 'replace')} rev {rom[0xBC]}, hook "
              f"{'not found' if h is None else f'{h:#010x}'}")
        return h

    if o.command == "make":
        game = o.game or "AXVE"
        if game not in RECIPE_GAMES:
            raise SystemExit(f"Ready-made codes are for Ruby and Sapphire for now ({', '.join(RECIPE_GAMES)}).")
        names = [o.arg] if o.arg else list(RECIPES)
        hook = known_hook(game, o.rev)
        lines = [f"# {game}: made by duo_codes.py (raw on the left as comments, encrypted for the DUO)"]
        if hook is not None:
            ma = (0xC4000000 | (hook & 0x01FFFFFF), MASTER_VALUE)
            lines += ["Master code", "%08X %08X   # raw %08X %08X" % (*encrypt_pair(*ma), *ma)]
        else:
            lines += [f"# No master code: the hook for {game}{'' if o.rev is None else f' rev {o.rev}'} isn't "
                      "known yet. Add one with 'duo_codes.py master HOOK'."]
        for n in names:
            if n not in RECIPES:
                raise SystemExit(f"Unknown recipe {n}; there are: {', '.join(RECIPES)}")
            title, writes = RECIPES[n]
            lines.append(title)
            for addr, size, val in writes:
                c = write_code(addr, size, val)
                lines.append("%08X %08X   # raw %08X %08X" % (*encrypt_pair(*c), *c))
        print("\n".join(lines))
        return lines

    if not o.arg:
        raise SystemExit("Give a codes file (or - for standard input).")
    detected, rows = load(o.arg, mode)

    if o.command == "decrypt":
        print(f"{len(rows)} code lines ({detected}):")
        show(rows)
        return rows

    if o.command == "encrypt":
        if detected == "encrypted":
            raise SystemExit("These codes are already encrypted.")
        for name, a, v, _ in rows:
            ea, ev = encrypt_pair(a, v)
            print(f"{ea:08X} {ev:08X}" + (f"   # {name}" if name else ""))
        return rows

    codes = launch_list(rows)
    probs = check(codes, o.game, o.rev)
    if o.command == "check":
        print(f"{len(codes)} code lines for the DUO ({detected}).")
        for p in probs:
            print(f"  ! {p}")
        if not probs:
            print("  Looks right.")
        return probs

    # launch
    img = launch_image(codes)
    print(f"{len(codes)} code lines; launch program {len(img)} bytes, CRC {zlib.crc32(img):08X}")
    show([(n, a, v, note) for n, a, v, note in rows if note != "keys" and v != ID_VALUE])
    for p in probs:
        print(f"  ! {p}")
    if o.out:
        open(o.out, "wb").write(img)
        print(f"Saved the launch program to {o.out}")
    if not o.write_block:
        print("Dry run: nothing sent. Add --write-block to start the game on the DUO with these codes.")
        return img
    if probs and not any(p.startswith("no known hook") for p in probs):
        raise SystemExit("Not launching until the problems above are fixed.")
    if not o.yes:
        print("\nThis writes the DUO's 8 KB code block (DUO flash 0x08020000, the block Datel's menu rewrites\n"
              "each time you start with codes), then starts the game. Your cartridge's save isn't touched.")
        if input("Type YES to go ahead: ").strip() != "YES":
            print("Nothing sent.")
            return None
    import maxduo_saves as Msav, duo_events as W
    duo = Msav.MaxDuo(transport or Msav.UsbTransport())
    duo.connect(wait_s=60)             # clears any packet left over from an interrupted run
    W.upload(duo, Msav.LAB_STAGE, img, None)
    reply = duo.ask(W.CMD_RUN)
    if reply != (W.CMD_RUN, W.RUN_ACK):
        raise SystemExit(f"The DUO didn't start the program ({reply}).")
    print("Sent. The game should start with your codes in a second or two.")
    return img


if __name__ == "__main__":
    main()
