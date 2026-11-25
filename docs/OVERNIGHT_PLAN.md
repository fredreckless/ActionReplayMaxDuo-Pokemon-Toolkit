# Overnight plan, 25-26 November (hourly check-ins until midday)

Fred asked (25 Nov, 21:10) for the hourly schedule to run until midday, planned in advance. Each
check-in first looks for hardware results (`logs/adapter_check_*.json` outside `logs/_from_tests`,
`logs/latest.log`, new saves) and deals with those before anything else. It then does its slot's
step, or finishes the previous slot's if that ran over.

The rules are unchanged:
- simulator or emulator first;
- copies of saves only;
- nothing is sent to the DUO and no real cartridge save is written without Fred's yes in chat;
- never delete files;
- commit as we go (git push is Fred's);
- keep the evening log in [COMPATIBILITY.md](COMPATIBILITY.md) up to date.

| Time (UK) | Step | Goal |
|---|---|---|
| 21:52 | Pokémon Box: what sets the program's "ready" flag (0x0200AF10+2); then read the boxes | GameCube's side |
| 22:52 | Pokémon Box: the virtual Box reads all 14 boxes, then deposits one Pokémon into a copy of a save; a regression test | GameCube's side |
| 23:52 | Over the air, stage 2: an "air" model for the simulator: game ↔ its adapter ↔ the air ↔ a real adapter ↔ the DUO | wireless |
| 00:52 | Over the air, stage 2: the DUO's distributor (adapter.c's host side) driving a real adapter with 0x24/0x26; size check | wireless |
| 01:52 | Over the air, stage 2: end to end in the simulator, the Wonder Card reaching the game over the air | wireless |
| 02:52 | Over the air, stage 2: tests, planted bugs, docs; hardware test 23 written | wireless |
| 03:52 | XD's battle program: what its 240-byte 0x88 block is (feed it, watch the GBA screen) | GameCube's side |
| 04:52 | Colosseum's battle program: the first steps of its battle exchange in the emulator | GameCube's side |
| 05:52 | Over the air: the DUO joining a game's Union Room as a child through a real adapter (simulator) | wireless |
| 06:52 | Union Room over the air, continued; or the wireless minigames (Berry Crush), read from the source | wireless |
| 07:52 | The save explorer and clock setter as `duo_events.py inspect/clock` (INTEGRATION.md), tested | multiboot |
| 08:52 | The test suite in chunks; fix any regressions | quality |
| 09:52 | Docs: COMPATIBILITY, GAMECUBE_MULTIBOOT, WIRELESS, HANDOVER brought up to date | docs |
| 10:52 | Catch-up on whatever ran over; the hardware test list for Fred | buffer |
| 11:52 | Wrap-up: a short summary and one notification | |
