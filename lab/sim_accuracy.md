# Simulator against hardware

Made by `tools/probes/sim_vs_hw.py`: every recorded lab result replayed through the simulated DUO and compared
by content-independent signature (see the tool's notes).

- recorded script runs: 90; replayed: 90; skipped: 0; lab probe runs: 2
- results compared: 1266; **match: 1261**; **mismatch: 5**
- set aside as contents, not behaviour: 815 (the real DUO's stored data and code database, the real game's ROM and the real firmware build differ from the simulator's synthetic ones; only open bus is compared there)

| Area | Match | Mismatch | Contents (not compared) |
|---|---|---|---|
| header overlay | 3 | 0 | 0 |
| control area | 232 | 0 | 0 |
| save chip | 106 | 0 | 4 |
| cartridge space | 920 | 5 | 811 |

## Mismatches

| Script | Result | Read | Hardware | Simulator |
|---|---|---|---|---|
| s33_openbus.json | #3 | r32 0x08100000 +0x10 | openbus32 | openbus |
| s33_openbus.json | #7 | r32 0x09000000 +0x10 | openbus32 | openbus |
| s33_openbus.json | #11 | r32 0x09f00002 +0x10 | openbus32 | openbus |
