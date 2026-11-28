# Session 34: mapping the DUO - summary

## The DUO's flash, 4 KB per character

`#` used, `.` blank (FF), `0` zeros. One row = 64 KB.

```
0x08000000  ################
0x08010000  ################
0x08020000  00#############0
0x08030000  #####....##....#
0x08040000  ################
0x08050000  ################
0x08060000  ################
0x08070000  ################
```

117 pages used, 8 blank, 3 zero.

## Game ROM at 2-cycle first access

- 4 KB checksums that differ from the games' timing: 0 of 64
- single reads at page start + 0x100 that differ: 0 of 32

## Waking the save chip

- before the wake read: ff ff ff ff (asleep)
- straight after it: awake
- after a pause: awake

## Save-chip banks (checksums of each bank's first 4 KB)

- as found: bank 0
- bank 0 and bank 1 differ: True
- after remapping, the chip is in bank 1 (the bank survives)
- switched back to bank 0: True

## Under the game mappings

### mapping 0x0101

- overlay 0x20-0x2F: zeros; 0x9C reads f0 0f
- control area: 0x000=open bus, 0x020=open bus, 0x040=open bus, 0x060=open bus, 0x080=open bus, 0x0a0=open bus, 0x0c0=open bus, 0x0e0=open bus, 0x100=open bus, 0x120=open bus, 0x140=open bus, 0x160=open bus, 0x180=open bus, 0x1a0=open bus, 0x1c0=open bus, 0x1e0=open bus
- 0x09FE0400: open bus

### mapping 0x0007

- overlay 0x20-0x2F: zeros; 0x9C reads f0 0f
- control area: 0x000=open bus, 0x020=open bus, 0x040=open bus, 0x060=open bus, 0x080=open bus, 0x0a0=open bus, 0x0c0=open bus, 0x0e0=open bus, 0x100=open bus, 0x120=open bus, 0x140=open bus, 0x160=open bus, 0x180=open bus, 0x1a0=open bus, 0x1c0=open bus, 0x1e0=open bus
- 0x09FE0400: open bus

### mapping 0x0001

- overlay 0x20-0x2F: zeros; 0x9C reads f0 0f
- control area: 0x000=open bus, 0x020=open bus, 0x040=open bus, 0x060=open bus, 0x080=open bus, 0x0a0=open bus, 0x0c0=open bus, 0x0e0=open bus, 0x100=open bus, 0x120=open bus, 0x140=open bus, 0x160=open bus, 0x180=open bus, 0x1a0=open bus, 0x1c0=open bus, 0x1e0=open bus
- 0x09FE0400: open bus

