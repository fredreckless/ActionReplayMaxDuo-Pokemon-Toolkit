# Session 35 - summary

## Game ROM, first 256 KB in 4 KB pages, per wait-state setting

- 0x4317: 0 of 64 pages differ
- 0x401b: 2 of 64 pages differ: pages 29 2b
- 0x4018: 4 of 64 pages differ: pages 12 1b 29 2b
- 0x0018: 6 of 64 pages differ: pages 11 12 1b 27 29 2b
- 0x4008: 5 of 64 pages differ: pages 12 21 29 2b 33
- 0x0008: 5 of 64 pages differ: pages 12 1b 27 29 2b

## Save bank across a DUO restart

- bank 1 selected before the restart; after it the chip reads bank 1 (the bank survives a restart)

## ID mode across a DUO restart

- before: 62 13 00 00; after the restart: 62 13 00 00 (still in ID mode)

## Left clean

- after a lone F0 and bank 0: 00 00 00 00

## LINK_IN at full speed

- 4000 samples; values ['0xf5d3']; bits that moved: none

## The game ROM from 4 MB to 16 MB (first 4 KB of every 64 KB)

`#` data, `.` FF, `0` zeros; one row = 1 MB.

```
4 MB  ################
5 MB  ################
6 MB  ############....
7 MB  ................
8 MB  ................
9 MB  ................
10 MB  ................
11 MB  ................
12 MB  ................
13 MB  ################
14 MB  ###########.....
15 MB  ................
```

