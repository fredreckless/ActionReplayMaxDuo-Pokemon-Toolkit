#!/usr/bin/env python3
"""Path A (docs/MULTIBOOT.md) for the Bonus Disc's client.bin, in the simulator only.

    python tools/gcdisc/pathA_client.py [--seconds 40]

1. Checks client.bin with duo_events.multiboot_image (the same checks `duo_events.py multiboot` makes).
2. Prepares - but never sends - the variant with the JOY bus handshake call skipped: the LZ77 stream
   is unpacked, the 4 bytes at 0x0201036C (bl 0x020139DC = 03 F0 36 FB) become two Thumb NOPs
   (C0 46 C0 46), and it is packed again; header and ARM loader stay byte-for-byte Nintendo's.
   Written to extracted/colosseum_bonus_usa/pokedownload/client.skip_handshake.bin.
3. Runs the DUO's real mbsend program (firmware v4.2 in hwsim) against tests/multiboot_model.py's
   slave GBA: (a) the model as written (a program that answers MultiBootHandShake), and (b) a slave
   whose program never answers it, as client.bin (no SIO code; RegisterRamReset 80h/40h leaves
   SIOMLT_SEND holding one stale value), with that value 0x0000 and 0xFFFF.
Nothing goes to hardware: hwsim only.
"""
import os, sys, struct, types, argparse, hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, HERE)
from lz10 import lz10

PD = os.path.join(ROOT, "extracted", "colosseum_bonus_usa", "pokedownload")
CLIENT = os.path.join(PD, "client.bin")
PATCHED = os.path.join(PD, "client.skip_handshake.bin")
LZ_AT, RUN_AT = 0x278, 0x02010000
CALL_AT, CALL_BYTES, NOPS = 0x0201036C, bytes.fromhex("03F036FB"), bytes.fromhex("C046C046")


def lz10_pack(data):
    """Greedy LZ77 type 0x10 (GBATEK LZ77UnCompWram): matches 3-18 bytes, distance 1-4096."""
    out = bytearray(struct.pack("<I", 0x10 | len(data) << 8))
    i, n = 0, len(data)
    index = {}
    while i < n:
        flag_at = len(out); out.append(0); flags = 0
        for bit in range(8):
            if i >= n:
                break
            best_len = best_d = 0
            for j in reversed(index.get(data[i:i + 3], [])[-64:]):
                d = i - j
                if d > 4096:
                    break
                L = 0
                while L < 18 and i + L < n and data[j + L] == data[i + L]:
                    L += 1
                if L > best_len:
                    best_len, best_d = L, d
                    if L == 18:
                        break
            if best_len >= 3:
                flags |= 0x80 >> bit
                x = (best_len - 3) << 12 | (best_d - 1)
                out += bytes([x >> 8, x & 0xFF])
                step = best_len
            else:
                out.append(data[i]); step = 1
            for k in range(i, i + step):
                index.setdefault(data[k:k + 3], []).append(k)
            i += step
        out[flag_at] = flags
    return bytes(out)


def make_patched(img):
    body, used = lz10(img, LZ_AT)
    off = CALL_AT - RUN_AT
    assert body[off:off + 4] == CALL_BYTES, body[off:off + 4].hex()
    new = body[:off] + NOPS + body[off + 4:]
    packed = lz10_pack(new)
    assert lz10(packed, 0)[0] == new
    out = img[:LZ_AT] + packed
    out += bytes(-len(out) % 4)
    assert len(out) < 0x02010000 - 0x02000000, "would overlap the unpacked program"
    diff = [i for i in range(len(body)) if body[i] != new[i]]
    return out, diff, used


def run_case(W, T, MBM, image, label, never_answers=None, seconds=40):
    slave = MBM.MultibootSlave()
    gen = slave.run()

    def wrapped():
        op = next(gen)
        while True:
            if never_answers is not None and slave.result["booted"]:
                op = ("mp_slave", never_answers, op[2])
            words = yield op
            op = gen.send(words)

    hw, duo = T.run42()
    hw.mb_bios = True
    hw.attach_mp_game(wrapped(), game_master=False)
    path = os.path.join(T.tempfile.mkdtemp(), "program.mb")
    open(path, "wb").write(image)
    stop = (lambda: slave.result["handshake_done"]) if never_answers is None else None
    r, text = T.quiet(W.multiboot_session, duo, types.SimpleNamespace(file=path, seconds=seconds, send=True),
                      poll_s=0.2, stop_when=stop)
    hw.stop()
    res = slave.result
    body_ok = res["program"] is not None and res["program"][:len(image) - 0xC0] == image[0xC0:]
    print(f"\n=== {label} ===")
    print("  header arrived word for word:", res["header"] == image[:0xC0])
    print("  program arrived (decoded = file):", body_ok, f"({len(res['program'] or b'')} bytes)")
    print("  CRC matched / slave BIOS boots it:", res["crc_ok"], "/", res["booted"])
    print("  MultiBootHandShake completed:", res["handshake_done"])
    print("  BIOS SWI 25h calls:", [(c["length"], c["ok"]) for c in getattr(hw, "mb_calls", [])])
    print("  mbsend report:", {k: r.get(k) for k in ("sent", "state", "last_error", "errors", "boot_calls")})
    print("  tool output (last lines):")
    for line in text.strip().splitlines()[-6:]:
        print("   |", line)
    return res, r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=int, default=40)
    a = ap.parse_args()
    img = open(CLIENT, "rb").read()
    print("client.bin md5", hashlib.md5(img).hexdigest(), len(img), "bytes")
    import test_v4 as T
    W, MBM = T.W, T.MBM
    data, title, code = W.multiboot_image(CLIENT)
    print(f"duo_events.multiboot_image: accepted - title {title!r}, code {code!r}, {len(data) - 0xC0} bytes after the header")
    print("  0xC4-0xDF all zero (BIOS boot-mode/slave-number bytes overwrite nothing):", not any(img[0xC4:0xE0]))
    patched, diff, used = make_patched(img)
    open(PATCHED, "wb").write(patched)
    print(f"Patched variant written: {os.path.relpath(PATCHED, ROOT)} - {len(patched)} bytes, md5 {hashlib.md5(patched).hexdigest()}")
    print(f"  unpacked bytes changed: {[hex(RUN_AT + i) for i in diff]}; header+loader identical: {patched[:LZ_AT] == img[:LZ_AT]}")
    W.multiboot_image(PATCHED)
    run_case(W, T, MBM, img, "client.bin, slave program answers the handshake (model as written - NOT what client.bin does)", None, a.seconds)
    run_case(W, T, MBM, img, "client.bin, never answers; stale SIOMLT_SEND 0x0000", 0x0000, a.seconds)
    run_case(W, T, MBM, img, "client.bin, never answers; stale SIOMLT_SEND 0xFFFF", 0xFFFF, a.seconds)
    run_case(W, T, MBM, patched, "client.skip_handshake.bin, never answers; stale 0x0000", 0x0000, a.seconds)


if __name__ == "__main__":
    main()
