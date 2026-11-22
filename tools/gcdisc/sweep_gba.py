#!/usr/bin/env python3
"""Sweep every file of a GameCube disc (.ciso, read only) for GBA multiboot programs, including inside
Yaz0 files and the LZSS blobs of Colosseum/XD .fsys archives, using the C helper gcscan.c.

    python tools/gcdisc/sweep_gba.py DISC.ciso OUT_DIR [--seconds 160] [--media]

Resumable: OUT_DIR/done.txt lists the files already scanned, OUT_DIR/hits.txt collects the findings
(one line per hit: disc path, where, offset, header title/code), and unpacked blobs holding a hit are
dumped to OUT_DIR/dumps/. Each call stops after --seconds; run it again until it prints "ALL DONE".
Skipped by extension, and listed as skipped: video and audio streams (thp h4m ast samp pcm) and Box's
complete Ruby/Sapphire cartridge images (.srl), which are whole games, not multiboot programs.
--media scans the streams too (into a separate OUT_DIR), for a sweep with no gaps but the .srl games.
gcscan is compiled on first use into ~/.cache/gcscan (outside the repository).
"""
import os, re, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from ciso import CisoDisc

SKIP_EXT = {"thp", "h4m", "ast", "samp", "pcm", "srl"}


def helper():
    exe = os.path.expanduser("~/.cache/gcscan")
    src = os.path.join(HERE, "gcscan.c")
    if not os.path.exists(exe) or os.path.getmtime(exe) < os.path.getmtime(src):
        os.makedirs(os.path.dirname(exe), exist_ok=True)
        subprocess.run(["gcc", "-O2", "-o", exe, src], check=True)
    return exe


def main():
    disc_path, out = sys.argv[1], sys.argv[2]
    seconds = float(sys.argv[sys.argv.index("--seconds") + 1]) if "--seconds" in sys.argv else 160
    media = "--media" in sys.argv                 # also scan the skipped streams (not .srl), raw only
    exe = helper()
    os.makedirs(os.path.join(out, "dumps"), exist_ok=True)
    done_path = os.path.join(out, "done.txt")
    done = set(open(done_path).read().splitlines()) if os.path.exists(done_path) else set()
    d = CisoDisc(disc_path)
    files = list(d.files())
    tmp = os.path.expanduser("~/.cache/gcscan_input.bin")
    t0 = time.time()
    stats = dict(scanned=0, bytes=0)
    with open(done_path, "a") as dn, open(os.path.join(out, "hits.txt"), "a") as hits, \
            open(os.path.join(out, "notes.txt"), "a") as notes:
        for path, off, length in files:
            if path in done:
                continue
            if time.time() - t0 > seconds:
                print(f"paused: {len(done)}/{len(files)} files done; run again")
                return
            ext = path.rsplit(".", 1)[-1].lower() if "." in path else ""
            if ext in SKIP_EXT and not (media and ext != "srl"):
                notes.write(f"skipped {path} ({length} bytes, .{ext})\n")
            else:
                with open(tmp, "wb") as f:
                    pos = 0
                    while pos < length:
                        n = min(16 << 20, length - pos)
                        f.write(d.read(off + pos, n))
                        pos += n
                prefix = os.path.join(out, "dumps", re.sub(r"[^\w.-]", "_", path))
                r = subprocess.run([exe, tmp, prefix], capture_output=True, text=True)
                for line in r.stdout.splitlines():
                    if line.startswith("HIT"):
                        hits.write(f"{path}\t{line}\n")
                    elif line.startswith("BAD"):
                        notes.write(f"{path}\t{line}\n")
                    elif line.startswith("DONE"):
                        notes.write(f"{path}\t{line}\n")
                stats["scanned"] += 1
                stats["bytes"] += length
            dn.write(path + "\n")
            done.add(path)
    print(f"ALL DONE: {len(done)}/{len(files)} files ({stats['scanned']} scanned this run, "
          f"{stats['bytes'] / 1048576:.0f} MB)")


if __name__ == "__main__":
    main()
