# Simulator against hardware

Made by `tools/probes/sim_vs_hw.py`: every recorded lab result replayed through the simulated DUO and compared
by content-independent signature (see the tool's notes).

- recorded script runs: 64; replayed: 64; skipped: 0; lab probe runs: 1
- results compared: 347; **match: 342**; **mismatch: 5**
- set aside as contents, not behaviour: 228 (the real DUO's stored data and code database, the real game's ROM and the real firmware build differ from the simulator's synthetic ones; only open bus is compared there)

| Area | Match | Mismatch | Contents (not compared) |
|---|---|---|---|
| header overlay | 2 | 0 | 0 |
| control area | 2 | 0 | 0 |
| save chip | 70 | 5 | 2 |
| cartridge space | 268 | 0 | 226 |

## Mismatches

| Script | Result | Read | Hardware | Simulator |
|---|---|---|---|---|
| lab probe | map 0x0101 after leaving ID mode | - | 62 13 00 00 | 00 00 00 00 |
| lab probe | map 0x0007 save area | - | 62 13 00 00 62 13 00 00 62 13 00 00 62 13 00 00 | 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 |
