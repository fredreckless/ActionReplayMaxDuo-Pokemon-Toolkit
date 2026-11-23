#!/usr/bin/env python3
"""Unpack Nintendo's vpk0 compression (used by e-Reader applications, and on the N64). Read only.

    python tools/gcdisc/vpk0.py IN.bin OFFSET OUT.bin      # OFFSET of the 'vpk0' magic inside IN

Format (as described by the vpk0 Rust crate's decoder, tehzz/vpk0 - format.rs, decode.rs):
  'vpk0', u32 big-endian unpacked size, u8 method (0 one-sample, 1 two-sample), then a big-endian
  bit stream (most significant bit first) holding two Huffman trees (offsets, then lengths) and the data.
  Tree: repeat { bit 0: a leaf of 8 bits, pushed; bit 1: if fewer than 2 entries are pending, the tree
  is complete, else pop right then left and push a node }. The root is the last entry. A tree read walks
  from the root (bit 1 = right) to a leaf whose value is a bit count n; the value read is the next n bits.
  Data: bit 0 = a literal byte (8 bits); bit 1 = a copy: move = offsets value; for method 1, if move < 3
  then back = (move + 1) + (offsets value << 2) - 8, else back = (move << 2) - 8; for method 0 back = move.
  Then length = lengths value; copy that many bytes from back bytes behind the output's end."""
import sys


class Bits:
    def __init__(self, b, pos):
        self.b, self.bit = b, pos * 8

    def read(self, n):
        v = 0
        for _ in range(n):
            byte = self.b[self.bit >> 3]
            v = v << 1 | (byte >> (7 - (self.bit & 7)) & 1)
            self.bit += 1
        return v


def read_tree(bits):
    entries, pending = [], []
    while True:
        if bits.read(1):
            if len(pending) < 2:
                break
            right, left = pending.pop(), pending.pop()
            entries.append(("node", left, right))
        else:
            entries.append(("leaf", bits.read(8)))
        pending.append(len(entries) - 1)
    return entries


def tree_value(tree, bits):
    if not tree:
        return 0
    e = tree[-1]
    while e[0] == "node":
        e = tree[e[2]] if bits.read(1) else tree[e[1]]
    return bits.read(e[1])


def unpack(b, off=0):
    if b[off:off + 4] != b"vpk0":
        raise ValueError("no vpk0 magic")
    size = int.from_bytes(b[off + 4:off + 8], "big")
    method = b[off + 8]
    bits = Bits(b, off + 9)
    offsets, lengths = read_tree(bits), read_tree(bits)
    out = bytearray()
    while len(out) < size:
        if bits.read(1):
            move = tree_value(offsets, bits)
            if method:
                back = (move + 1 + (tree_value(offsets, bits) << 2) - 8) if move < 3 else (move << 2) - 8
            else:
                back = move
            if back <= 0 or back > len(out):
                raise ValueError(f"bad look-back {back} at {len(out):#x}")
            n = tree_value(lengths, bits)
            for _ in range(n):
                out.append(out[-back])
        else:
            out.append(bits.read(8))
    return bytes(out[:size]), (bits.bit + 7) // 8 - off


if __name__ == "__main__":
    data = open(sys.argv[1], "rb").read()
    out, used = unpack(data, int(sys.argv[2], 0))
    open(sys.argv[3], "wb").write(out)
    print(f"{len(out)} bytes unpacked from {used} packed bytes")
