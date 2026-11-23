#!/usr/bin/env python3
"""Print a table of the GBA programs you have extracted (sizes, CRC-32 and MD5, header facts), so that
anyone can check their own extraction against the published hashes without sharing Nintendo's data.

    python tools/gcdisc/catalogue.py [extracted]  > catalogue.md

Only files that are programs as they come off the disc or out of the ROM are listed (our variants and
emulator outputs are skipped: *skip_handshake*, *standalone*, *.unpacked, dumps). Header facts: the code
at 0xAC, whether the 0xBD complement is valid (the BIOS refuses an invalid one on the link cable), and
whether the 156-byte logo is present (CRC D0BEB55E) or blank (filled in by the GameCube when sending),
and whether the entry at 0xC0 survives the link-cable BIOS writing 0xC4/0xC5 (a branch, or zeros).
vpk0 files (e-Reader applications) are marked as such."""
import hashlib, os, sys, zlib

SKIP = ("skip_handshake", "standalone", ".unpacked", "ewram", "iwram", "_after", "blob", "E_unpacked",
        "/sweep", "/emu/", "/shots/", "/scans/", "/test_saves/", "/glitch/", "/ready/")


def entry_kind(b):
    """What the link-cable BIOS's writes to 0xC4/0xC5 (boot mode, slave number) do to this program."""
    if b[0xC3] == 0xEA:
        return "branch (safe)"
    if not any(b[0xC0:0xE0]):
        return "zeros (safe)"
    return "code at 0xC4 (needs an entry fix)"


def facts(b, name=""):
    if "ereader_app" in name:
        return "e-Reader app (unpacked)", "-", "-", "-"
    if b.find(b"vpk0", 0, 0x40) >= 0:
        return "vpk0 (e-Reader app)", "-", "-", "-"
    if len(b) < 0xE0:
        return "?", "-", "-", "-"
    code = b[0xAC:0xB0].decode("latin1")
    code = code if code.isprintable() and code.strip("\0") else "(blank)"
    c = (-(0x19 + sum(b[0xA0:0xBD]))) & 0xFF
    ok = "valid" if c == b[0xBD] else "invalid"
    logo = b[4:0xA0]
    lg = "yes" if zlib.crc32(logo) == 0xD0BEB55E else ("blank" if not any(logo) else "no")
    return code, ok, lg, entry_kind(b)


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "extracted"
    rows = {}
    for d, _, files in os.walk(root):
        for f in files:
            p = os.path.join(d, f).replace("\\", "/")
            if not f.endswith((".bin", ".mb")) or any(s in p for s in SKIP):
                continue
            b = open(p, "rb").read()
            if not 0x1000 <= len(b) <= 0x40000:                     # (GBA programs fit in 256 KB)
                continue
            m = hashlib.md5(b).hexdigest()
            if m in rows:
                rows[m][0].append(os.path.relpath(p, root).replace("\\", "/"))
            else:
                rows[m] = [[os.path.relpath(p, root).replace("\\", "/")], len(b), "%08X" % zlib.crc32(b), m, *facts(b, p)]
    print("| File(s) | Bytes | CRC-32 | MD5 | Header code | 0xBD complement | Logo | Entry at 0xC0 |")
    print("|---|---|---|---|---|---|---|---|")
    for r in sorted(rows.values(), key=lambda r: r[0][0]):
        print("| %s | %d | %s | `%s` | %s | %s | %s | %s |" % ("<br>".join(f"`{n}`" for n in sorted(r[0])), *r[1:]))
    print(f"\n{len(rows)} distinct programs.")


if __name__ == "__main__":
    main()
