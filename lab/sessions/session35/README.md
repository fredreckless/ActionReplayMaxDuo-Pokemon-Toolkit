# Session 35 - timing faults, chip state, link at speed, cartridge layout (28 November 2026, 15:36)

Read-only, run remotely by Claude; scripts from `tools/probes/session35.py`, results in [summary.md](summary.md).

- **2-cycle first access** corrupts a few of the game's first 64 4 KB pages: 2 (0x401B), 4 (0x4018),
  6 (0x0018), 5 (0x4008), 5 (0x0008); the games' 0x4317 is clean. Which pages depends on the setting,
  so the fault is data- and timing-dependent rather than tied to fixed addresses.
- **Save bank 1 survives a DUO restart; so does ID mode.** Only power-cycling the cartridge resets them.
- **Left clean:** lone F0 and bank 0 at the end.
- **LINK_IN** at full speed, 4,000 samples: 0xF5D3 throughout, nothing flickers.
- **Ruby's ROM layout:** data to about 6.75 MB, FF, data again from 13 MB to about 14.7 MB, FF to 16 MB.
