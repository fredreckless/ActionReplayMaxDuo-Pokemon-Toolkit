---
title: Evidence and history
section: Evidence
order: 1
summary: Every hardware session in order - what was tried on a real DUO and GBA, and what it proved.
---
Every claim of **proven on hardware** on this site traces back to a session here. Each session's scripts,
complete output log and conclusions are in the repository's `lab/` folder.

## Save backups (22-25 October)

| When | Session | Proved |
|---|---|---|
| 22 Oct | early probes | **the wake read**: the save chip answers only after the game's ROM has been read once after each swap; the first complete save |
| 24 Oct | 1-4 | where the time goes (33 s save-tag search, 10.3 s a bank); the DUO's 512 KB flash mapped; memory timing; baselines for Sapphire, FireRed, LeafGreen |
| 24 Oct | 5 | v4's fast save met the **8-bit save bus** - refused safely; led to v4.1 |
| 25 Oct | 6-9 | v4.1: 13/13 restarts, **21 identical saves**, LeafGreen's ROM matching No-Intro |

## Mystery Gift, the cable route (27-31 October)

| When | Session | Proved |
|---|---|---|
| 27 Oct | 10 | a real Japanese Emerald accepts the DUO as Wireless Adapter 0x8001 |
| 27 Oct | 11-13 | the 2 MHz first-bit problem found and fixed |
| 28 Oct | 15-18 | the ready flick; 4,171 search answers intact; the serial sweep built |
| 28 Oct | 19 | Japanese Emerald's serial is **0x7F7F**; every Mystery Gift step runs |
| 28 Oct | **20** | **the Old Sea Map received** - a Wonder Card over the whole link, saved by the game |
| 29 Oct | 21-22 | Old Sea Map then MysticTicket; runs back to back |
| 29 Oct | **23** | **English LeafGreen: the Aurora Ticket**, first time |
| 31 Oct | 28 | US and Japanese MysticTicket cards on European LeafGreen |

## Mystery Event, the e-Reader route (29 October - 1 November)

| When | Session | Proved |
|---|---|---|
| 29 Oct | 24-25 | the handshake; link players with 0 mismatches; Ruby's menu must be master |
| 30 Oct | **26** | **the Eon Ticket from Norman** - end to end |
| 30 Oct | 27 | the PUMKIN BERRY, an Enigma Berry |
| 31 Oct | 28 | the DRASH BERRY from an e-Card scan |
| 1 Nov | 30 | Cool Trainer Devin in Mossdeep; a Trainer Hill card into Japanese Emerald |

## Trades, mixing and battles (31 October - 12 November)

| When | Session | Proved |
|---|---|---|
| 31 Oct | 29 | **the first trade: WISHMKR Jirachi into Ruby** |
| 1 Nov | 30 | a trade through to leaving the room |
| 5 Nov | 31 | trades into Japanese Emerald and LeafGreen; four at a sitting |
| 6 Nov | - | **Record Mixing with Ruby**, both bases rounds |
| 7 Nov | - | a **whole record**, TV and the Bard's song; **the first link battle** |
| 12 Nov | - | the battle checklist: double battles; the Battle Tower with the roles swapped |

## Multiboot and the GameCube gifts (November)

| When | Proved |
|---|---|
| November | the Berry Fix sent by the DUO's multiboot sender |
| 23 Nov | the Bonus Disc and Channel Jirachi on hardware; one "Jirachi received" flag per cartridge |
| 26 Nov | **the save explorer** on a real GBA; the clock setter met a cartridge with a flat clock battery |

## In the simulator and emulator, waiting for hardware

Over the air with real adapters (tests 21-23), Wonder News, the Union Room, Mystery Gift with a friend, the
Berry Blender, Contests, the Battle Tower retest, Pokémon Box and XD's trade on the GameCube side: see
[what's next](roadmap.html).

Sessions in full: {{gh:lab/README.md|lab/README.md}}; the story of the first five days: [history](history.html).
