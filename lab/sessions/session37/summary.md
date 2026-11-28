# Session 37 - summary

## 1. The 8-bit save bus

- 16-bit reads give each byte twice: True (bytes at even addresses: True)
- 32-bit reads give each byte four times: True (bytes at 4-aligned addresses: True)

## 2. Save-area mirrors (16 bytes at +0x100 of each)

(Inconclusive if these bytes are all zero: see session 37b, which uses a place with data.)

- 0x0e000000: the same as 0x0E000000 (mirror)
- 0x0e010000: the same as 0x0E000000 (mirror)
- 0x0e100000: the same as 0x0E000000 (mirror)
- 0x0e800000: the same as 0x0E000000 (mirror)
- 0x0f000000: the same as 0x0E000000 (mirror)
- 0x0fff0000: the same as 0x0E000000 (mirror)

## 3. Asleep without a remap?

- awake at the start: True
- after ~1 s idle: still awake
- after ~4 s idle: still awake
- after ~8 s idle: still awake

## 4. 0x0018 faults, five passes over session 35's pages

- page 0x11: wrong in passes none; 0 different wrong checksum(s)
- page 0x12: wrong in passes [1, 2, 3, 4, 5]; 1 different wrong checksum(s)
- page 0x1b: wrong in passes [1, 2, 4, 5]; 1 different wrong checksum(s)
- page 0x27: wrong in passes [3, 5]; 1 different wrong checksum(s)
- page 0x29: wrong in passes [1, 2, 3, 4, 5]; 1 different wrong checksum(s)
- page 0x2b: wrong in passes [1, 2, 3, 4, 5]; 1 different wrong checksum(s)
- page 0x29 read twice at 0x0018: 0 and 1 wrong bytes; same places both times: False
  - offsets (first 12): []; bits flipped: [1]

## 5. The whole flash against its mirror

- 512 KB at 0x08000000 vs 0x08080000: different
- the same without the header area (0x00-0x9F) and the last 0x60 bytes: identical

## 6. The GBA's RAM after a save backup (`#` non-zero, `.` zero; 1 KB per character)

```
EWRAM 0x02000000  ##...#####...###################################################
EWRAM 0x02010000  #...#...###.#...##########.##..##...#...#...#...################
EWRAM 0x02020000  #...............................................................
EWRAM 0x02030000  ...............................##########..#..#.................
IWRAM 0x03000000  ####.#####.....................#
```

EWRAM non-zero: 110 KB of 256; IWRAM: 10 KB of 32. (Non-zero means written since power-on, by anything, including the lab itself at 0x02038000-0x0203AFFF.)

## 2b. Save-area mirrors, at +0x8000 (a place with data)

- 0x0E008000 is data
- 0x0e018000: same (mirror)
- 0x0e108000: same (mirror)
- 0x0e808000: same (mirror)
- 0x0f008000: same (mirror)
- 0x0fff8000: same (mirror)
- 0x0e018000: same (mirror)

## 5b. Where the flash and its mirror differ

- mapping register: f0 0f vs mirror 00 00
- last 0x60 bytes: same; first 0x9C bytes: same

## 8. Garbled first bytes

- 20 restarts, 160 header reads: 0 garbled

## 9. s37_stream_code: 2 runs, 65,536 bytes each, identical: True
## 9. s37_stream_blank: 2 runs, 126,976 bytes each, identical: True

## 7. Datel's storage directory

- entries listed: 2; file types: see the log (names and contents not reproduced here)

Stream job times: 132.2 s, 132.8 s, 106.0 s, 106.2 s

## 9-10. PC-side soak

```
version 0x09: n=1000, errors 0; min 9.81, median 16.00, 99% 24.13, max 26.10 ms
HELLO 0x02: n=300, errors 0; min 13.51, median 48.01, 99% 56.69, max 57.17 ms
restart to HELLO answered: 0.50, 0.50, 0.50, 0.50, 0.50, 0.50, 0.52, 0.50, 0.50, 0.52 s (median 0.50)
```
