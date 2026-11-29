#!/usr/bin/env python3
"""codelist.py - put every toolkit code into the Action Replay's own code list, so you can switch them on
and off in Datel's menu (ACTION REPLAY > the game > SELECT CODES) with no PC.

    python tools/codes/codelist.py show ruby|emerald          # what would go on the DUO (offline)
    python tools/codes/codelist.py upload ruby|emerald         # send it (asks you to type YES)
    python tools/codes/codelist.py upload ruby --tid 12345     # also add your personal Lottery jackpot code

Ruby/Sapphire go on as two lists (Pokemon Ruby, Pokemon Sapphire) and Emerald as one; with the game in the
DUO, Datel's menu opens straight on it: [CURRENT GAME, 32 CODES] > SELECT CODES > CURRENT GAME.

How Datel keeps code lists (worked out from firmware 1.06 and checked in the Virtual DUO, docs/CODELIST.md):
each game is a file in the DUO's storage area. The file's directory entry has the cartridge's game code as its
id (that's how the menu finds the inserted game), flag 0x10 (a code list; 0x0F = all four users) and the
game's name; its body is
    u32 number of codes
    per code: u32 (number of words | on/off bits << 16), a 20-byte name, then the code's words
              (encrypted, as typed). 0xC000 = the master code, switched on; 0x4000 = on; 0 = off.
The file goes on with Datel's own "receive a file" USB command (0x0B), which hands it to the same routine the
menu uses to save a game's codes (md_AddFile, 0x08003138). Sending the same game again replaces it.
Every code starts switched off except the master code; Datel's limit is 200 lines switched on at once.
"""
import os, struct, sys, zlib
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, "tools", "probes")]
import codebook as B

GAME_NAMES = {"ruby": "Pokemon Ruby/Sapphire", "emerald": "Pokemon Emerald"}
# One code list per cartridge: Datel's menu matches a list to the inserted game by its id, which is the
# cartridge's 4-letter game code read as a 32-bit number (0x080010C4: header 0xAC-0xAF). English carts.
CARTS = {"ruby": [("AXVE", "Pokemon Ruby"), ("AXPE", "Pokemon Sapphire")], "emerald": [("BPEE", "Pokemon Emerald")]}
SHORT = {"iv_checker": "IV Checker (lab)", "new_day": "New day now", "daycare_lv100": "Day-Care to Lv 100",
         "roamer_route101": "Roamer on Route 101", "mass_outbreak": "Outbreak", "caves_lit": "Caves lit",
         "bike_run_indoors": "Bike & run indoors", "day_and_night": "Day and night",
         "littleroot_healer": "Littleroot healer", "ev_hp_checker": "EV & HP checker",
         "roaming_legendary": "Roamer", "rematch_anytime": "Rematch anytime", "feebas_fixed": "Feebas tiles fixed",
         "instant_egg": "Egg", "lottery_jackpot": "Lottery jackpot"}
SHORT_VARIANT = {"Bagon that knows Dragon Dance": "Bagon DD", "Larvitar that knows Dragon Dance": "Larvitar DD",
                 "Male, first ability": "M ability 1", "Male, second ability": "M ability 2",
                 "Female, first ability": "F ability 1", "Female, second ability": "F ability 2"}
FLAG_CODES, ALL_USERS = 0x10, 0x0F
ON_MASTER, ON, OFF = 0xC000, 0x4000, 0x0000
NAME_LEN = 20


def code_name(c, label):
    if c["id"].startswith("weather_"):
        return "Weather: " + {"volcanic_ash": "Ash"}.get(c["id"][8:], c["id"][8:].title())
    base = SHORT.get(c["id"], c["title"])
    if label:
        base += ": " + SHORT_VARIANT.get(label, label)
    return base[:NAME_LEN - 1]


def entries(game, tid=None):
    """[(name, on_bits, [(addr, value) encrypted])], the master code first."""
    import duo_codes as C
    hook = {"ruby": 0x08000430, "emerald": 0x080005EC}[game]
    out = [("(M)", ON_MASTER, [C.encrypt_pair(0xC4000000 | (hook & 0x1FFFFFF), C.MASTER_VALUE)])]
    for c in B.CODES:
        if c.get("generator"):
            if tid is None:
                continue
            raw_vars = [("", B.lottery_code(game, tid))]
        else:
            raw_vars = c["games"][game]
        for label, raw in raw_vars:
            out.append((code_name(c, label), OFF, [C.encrypt_pair(a, v) for a, v in raw]))
    return out


def body(game, tid=None):
    es = entries(game, tid)
    b = bytearray(struct.pack("<I", len(es)))
    for name, bits, pairs in es:
        b += struct.pack("<I", (2 * len(pairs)) | bits << 16)
        b += name.encode("ascii")[:NAME_LEN - 1].ljust(NAME_LEN, b"\0")
        for a, v in pairs:
            b += struct.pack("<II", a, v)
    return bytes(b), es


def file_image(game, tid=None, cart=None):
    """The 0x20-byte directory entry Datel's receive expects, then the body padded to 0x80-byte blocks."""
    data, es = body(game, tid)
    blocks = (len(data) + 0x7F) // 0x80
    code, name = cart or CARTS[game][0]
    hdr = code.encode() + name.encode()[:0x16].ljust(0x17, b"\0") + bytes([FLAG_CODES | ALL_USERS])
    hdr += struct.pack(">HH", 0, blocks)          # first block (Datel picks it), block count: big-endian
    return hdr + data.ljust(blocks * 0x80, b"\0"), es


RECV_FILE, CHECKSUM_DATA, IS_FILE_GOOD = 0x0B, 0x0F, 0x20


def upload(t, blob, progress=None):
    """Datel's ReceiveFile (0x0B), the same exchange as its firmware update (0x0C)."""
    import maxduo_saves as Msav
    def send(cmd, arg=0, timeout=Msav.SHORT_TIMEOUT):
        t.write(b"CBW" + bytes([cmd]) + struct.pack("<I", arg))
        return Msav.parse(t.read(timeout))
    assert len(blob) % 8 == 0 and len(blob) <= 0x23000
    code, _ = send(RECV_FILE, len(blob), Msav.LONG_TIMEOUT)
    if code != 0x0D:
        raise Msav.DuoError(f"the DUO isn't ready for the file (reply 0x{code:02X})")
    code, _ = send(CHECKSUM_DATA, zlib.crc32(blob))
    if code != 0x0D:
        raise Msav.DuoError(f"the DUO refused the checksum (reply 0x{code:02X})")
    for off in range(0, len(blob), 8):
        t.write(blob[off:off + 8])
        code, got = Msav.parse(t.read())
        if code != 0x10 or got != off + 8:
            raise Msav.DuoError(f"transfer out of step at {off:#x} (reply 0x{code:02X}, {got:#x})")
        if progress:
            progress(off + 8, len(blob))
    code, status = send(IS_FILE_GOOD, 0, Msav.LONG_TIMEOUT)
    if code != 0x21 or status != 0:
        raise Msav.DuoError(f"the DUO didn't store the file (reply 0x{code:02X}, status {status})")


def main(argv):
    if len(argv) < 2 or argv[0] not in ("show", "upload") or argv[1] not in GAME_NAMES:
        print(__doc__); return 2
    game = argv[1]
    tid = int(argv[argv.index("--tid") + 1]) if "--tid" in argv else None
    blob, es = file_image(game, tid)
    print(f"{' and '.join(n for _, n in CARTS[game])}: {len(es)} codes, {sum(len(p) for _, _, p in es)} lines, {len(blob)} bytes")
    for name, bits, pairs in es:
        print(f"  [{'x' if bits else ' '}] {name:20s} {len(pairs):3d} line(s)")
    if argv[0] == "show":
        return 0
    print("\nThis adds the code list above to your DUO's storage (the area that also holds DS saves), using\n"
          "Datel's own 'receive a file' command. A code list with the same name is replaced; nothing else changes.")
    if "--yes" not in argv and input("Type YES to send it: ").strip() != "YES":
        print("Nothing sent."); return 1
    import maxduo_saves as Msav
    t = Msav.VirtualTransport(argv[argv.index("--virtual") + 1]) if "--virtual" in argv else Msav.UsbTransport()
    duo = Msav.MaxDuo(t)
    duo.connect(wait_s=60)
    users, files = Msav.parse_directory(duo.download(Msav.DIRECTORY))      # read-only: what's there now
    lists = [f["name"] for f in files if f["flags"] & FLAG_CODES]
    print(f"Your DUO holds {len(files)} stored file(s); code lists: {', '.join(lists) or 'none'}.")
    for cart in CARTS[game]:
        if cart[1] in lists:
            print(f"  '{cart[1]}' is already there: it will be replaced by this one.")
    for cart in CARTS[game]:
        blob, _ = file_image(game, tid, cart)
        print(f"{cart[1]} ({cart[0]}):")
        upload(t, blob, lambda n, tot: print(f"\r  {n}/{tot} bytes", end="", flush=True))
        print()
    print("Stored. On the DUO, with the game in: ACTION REPLAY shows it as the current game; SELECT CODES to switch codes on.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
