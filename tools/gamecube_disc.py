"""Look inside a GameCube disc image you own: list its files, and those of any .tgc (embedded disc)
or U8 archive (55AA382D) inside it, flag GBA programs (the Nintendo logo at offset 4), and copy chosen
files out. Reads .ciso (Dolphin/WIT compact images) and plain .iso/.gcm. Nothing it reads or writes
belongs in this repository: point --out outside it.

    python tools/gamecube_disc.py DISC.ciso                     # the disc's files
    python tools/gamecube_disc.py DISC.ciso --open tgc/pokedownload.tgc
    python tools/gamecube_disc.py DISC.ciso --open tgc/pokedownload.tgc --extract sample0519.bin --out DIR

Formats: CISO = "CISO", block size (LE), then a 0x7FF8-byte map (1 = block present, stored in order);
GCM = disc header with the FST's offset and size at 0x424; TGC = a big-endian header (magic AE0F38A2)
whose FST file offsets are "virtual": real = offset - file_area_virtual + file_area_real (as Dolphin's
TGCBlob); U8 = magic, root node offset, header size, data offset, then 12-byte nodes as in an FST."""
import argparse
import os
import struct
import sys

GBA_LOGO = bytes.fromhex("24ffae51699aa221")


class Image:
    def __init__(self, path):
        self.f = open(path, "rb")
        head = self.f.read(0x8000)
        self.ciso = head[:4] == b"CISO"
        if self.ciso:
            self.bs = struct.unpack("<I", head[4:8])[0]
            self.map, n = {}, 0
            for i, present in enumerate(head[8:]):
                if present:
                    self.map[i] = n
                    n += 1

    def read(self, off, ln):
        if not self.ciso:
            self.f.seek(off)
            return self.f.read(ln)
        out = bytearray()
        while ln > 0:
            blk, o = divmod(off, self.bs)
            k = min(ln, self.bs - o)
            if blk in self.map:
                self.f.seek(0x8000 + self.map[blk] * self.bs + o)
                out += self.f.read(k)
            else:
                out += bytes(k)
            off += k
            ln -= k
        return bytes(out)


def nodes(table, strings_at, read_name):
    """Walk 12-byte FST/U8 nodes: yields (path, offset, size) for files."""
    n = struct.unpack(">I", table[8:12])[0]
    stack = [(n, "")]
    for i in range(1, n):
        while stack and i >= stack[-1][0]:
            stack.pop()
        e = table[i * 12:i * 12 + 12]
        name = read_name(int.from_bytes(e[1:4], "big"))
        a, b = struct.unpack(">II", e[4:])
        path = (stack[-1][1] if stack else "") + name
        if e[0]:
            stack.append((b, path + "/"))
        else:
            yield path, a, b


def _cstr(buf, at):
    return buf[at:buf.index(b"\0", at)].decode("latin1")


def disc_files(read, base=0):
    hdr = read(base, 0x440)
    fo, fs = struct.unpack(">II", hdr[0x424:0x42C])
    t = read(base + fo, fs)
    n = struct.unpack(">I", t[8:12])[0]
    return [(p, base + a, b) for p, a, b in nodes(t, n * 12, lambda no: _cstr(t, n * 12 + no))]


def tgc_files(read, base):
    h = struct.unpack(">14I", read(base, 56))
    if h[0] != 0xAE0F38A2:
        raise SystemExit("not a TGC")
    fo, fs, do, dl, fao, fav = h[4], h[5], h[7], h[8], h[9], h[13]
    t = read(base + fo, fs)
    n = struct.unpack(">I", t[8:12])[0]
    files = [(p, base + a - fav + fao, b) for p, a, b in nodes(t, n * 12, lambda no: _cstr(t, n * 12 + no))]
    return [("main.dol", base + do, dl)] + files


def u8_files(data):
    root = struct.unpack(">I", data[4:8])[0]
    n = struct.unpack(">I", data[root + 8:root + 12])[0]
    st = root + n * 12
    return list(nodes(data[root:], n * 12, lambda no: _cstr(data, st + no)))


def describe(head):
    if head[4:12] == GBA_LOGO:
        return "GBA program: game code %r, maker %r" % (head[0xAC:0xB0], head[0xB0:0xB2])
    if head[:4] == bytes.fromhex("55aa382d"):
        return "U8 archive"
    if head[:4] == bytes.fromhex("ae0f38a2"):
        return "TGC (embedded disc)"
    return ""


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("image")
    ap.add_argument("--open", metavar="PATH", help="a .tgc or U8 archive on the disc to list instead")
    ap.add_argument("--extract", metavar="NAME", nargs="+", help="files to copy out (names as listed)")
    ap.add_argument("--out", metavar="DIR", help="where to put them (outside the repository)")
    a = ap.parse_args()
    img = Image(a.image)
    files = disc_files(img.read)
    if a.open:
        hit = [f for f in files if f[0] == a.open]
        if not hit:
            raise SystemExit(f"{a.open} isn't on the disc")
        _, off, size = hit[0]
        head = img.read(off, 4)
        if head == bytes.fromhex("ae0f38a2"):
            files = tgc_files(img.read, off)
        else:
            data = img.read(off, size)
            files = [(p, off + o, s) for p, o, s in u8_files(data)]
    for path, off, size in files:
        print(f"{path:48s} {size:10d}  {describe(img.read(off, 0xC0))}")
    if a.extract:
        if not a.out:
            raise SystemExit("--out is needed with --extract")
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if os.path.abspath(a.out).startswith(here):
            raise SystemExit("--out is inside the repository: choose a folder outside it")
        os.makedirs(a.out, exist_ok=True)
        for name in a.extract:
            hit = [f for f in files if f[0] == name]
            if not hit:
                print(f"  {name}: not found", file=sys.stderr)
                continue
            _, off, size = hit[0]
            with open(os.path.join(a.out, os.path.basename(name)), "wb") as f:
                f.write(img.read(off, size))
            print(f"  copied {name} ({size} bytes)")


if __name__ == "__main__":
    main()
