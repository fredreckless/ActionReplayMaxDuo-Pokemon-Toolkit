# How accurate is the simulated DUO?

The simulator (`virtual/core/duocore.c`, driven by `tests/hwsim.py` and the Virtual DUO) is only as good as
the hardware facts behind it. This page keeps score: every behaviour, where the knowledge comes from, and
whether the model has been compared with the real DUO. Made by `tools/probes/behaviours.py --write`.

**32 behaviours: 10 checked against hardware, 10 modelled but not yet checked, 11 missing, 1 where hardware disagrees with the model.**

| Behaviour | Source | Status | Settled by |
|---|---|---|---|
| Sanyo leaves ID mode on a single F0; AA-55-F0 did not within a 0x400 wait | measured (lab probe, test 1) | **disagrees** | p_idexit |
| AR button on LINK_IN bit 10 (clear = pressed) | datel-code | **missing** | p_switch |
| Which address bits the Actel decodes in 0x09FE0000-0x09FFFFFF | unknown | **missing** | p_decode |
| The other 20 control registers: read-back values | unknown | **missing** | p_regs |
| EEPROM saves | - | **missing** | - |
| 0x0802EAC4-0x0802FFFF and 0x0803C000-0x0803FFFF contents | unknown | **missing** | p_flash |
| First bytes after a start-up occasionally garbled (2 of 30+) | measured (sessions 6-7) | **missing** | p_garble |
| Mapping 0x0067 opens a code window at 0x09FE0400 | datel-code | **missing** | p_window (read side) |
| Four address/value slots (ROM patch hardware?) | datel-code (interpretation) | **missing** | p_regs (read side only) |
| DS card save chip over SPI on LINK_OUT 10-12 / LINK_IN 12 | datel-code | **missing** | p_switch (DS card in/out) |
| ~9 ms per packet; 2.6 s fixed per run | measured (session 9) | **missing** | usb, speed_* |
| Which wait states the DUO's own flash tolerates | unknown | **missing** | p_waitcnt |
| AR switch on LINK_IN bits 13-14 (variant 0) | datel-code + seen on hardware | **modelled** | p_switch |
| Nothing else mapped in the cartridge space | partly measured (session 3) | **modelled** | p_busmap |
| SST command set (program, sector/block/chip erase, ID) | datasheet | **modelled** | - |
| SST 39VF400A answers ID BF/2780 in software-ID mode | measured | **modelled** | - |
| DUO flash is 512 KB, mirrored once below 1 MB, open bus above | measured (session 1) | **modelled** | p_mirror |
| Does the overlay repeat in the flash's mirror at 0x08080000? | guess (model says no) | **modelled** | p_mirror |
| Save area is an 8-bit bus: wide reads repeat the byte | measured (session 5) | **modelled** | - |
| 128 KB Flash banks switched with AA-55-B0 then the bank number | datasheet + games | **modelled** | - |
| The USB chip holds one packet with the GBA off | measured (session 2b) | **modelled** | - |
| 2-cycle first access corrupts game ROM reads (Ruby) | measured (session 3) | **modelled** | p_waitcnt |
| 0x09FFE140 reads 0xF0A0; Datel writes 0x0FF0 | measured + datel-code | **checked** | p_regs |
| LINK_IN/OUT: byte in bits 0-7, strobe bit 8, strict turn-taking | measured + datel-code | **checked** | - |
| 0x0800009C reads F0 0F | measured | **checked** | - |
| Mapping 0x0120 = DUO; 0x0101/0x0007/0x0001 = game | measured | **checked** | - |
| Above the cartridge the GBA reads the address bits (open bus) | measured (session 3) | **checked** | p_busmap |
| Header 0x08000020-0x9F reads zero in every mapping and width | measured (sessions 3, 3b) | **checked** | - |
| Game ROM: data, FF padding to 16 MB, open bus from 16 MB | measured (sessions 3, 4) | **checked** | p_mirror |
| Sanyo 62/13, Macronix C2/09, SST BF/D4 IDs in ID mode | measured (Sanyo) | **checked** | - |
| Save chip sleeps after every swap-in; any ROM read wakes it | measured (early, session 1) | **checked** | - |
| 0x09FE0160 reads 0 on this DUO | measured | **checked** | p_regs |

## Replaying the real lab results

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

## What the hardware runs will change

Session 32 (`tools/probes/README.md`) is aimed at every *missing*, *modelled* and *disagrees* line with a probe
named above. Once it has run, `sim_vs_hw.py` replays its results too, the model is corrected where they
differ, and the corrected lines move to *checked*.
