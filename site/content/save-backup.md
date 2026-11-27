---
title: Save backup
section: Features
order: 10
status: proven
summary: Copy a GBA cartridge's save to the PC as a normal .sav, double-checked; plus a cartridge health report.
---
`maxduo_saves.py` copies the save of the game in the DUO's slot to your PC as an ordinary `.sav`
file - the same file an emulator or PKHeX opens. Pokémon Ruby, Sapphire, FireRed and LeafGreen are
proven on real hardware, and any GBA game with a Flash, EEPROM or SRAM save is detected from the save
library the game itself carries.

## Tutorial: your first backup

<ol class="steps">
<li>With the GBA <strong>off</strong>, put your game in the DUO's slot.</li>
<li>Run <code>python maxduo_saves.py --gba-save</code>.</li>
<li>Switch the GBA on when the tool asks. It goes straight to USB server mode.</li>
<li>About 50 seconds later the save is in <code>saves\&lt;game&gt;\</code>, named with the date, the trainer and the save number.</li>
</ol>

```
Saved: saves\BPGE POKEMON LEAF\2026-10-25 064412 May #33.sav
  Trainer May (ID 12345), play time 9h 10m 42s, save #33, 14/14 sections valid
```

- **Double-checked:** the GBA and the PC each compute a checksum of every block; they must agree, and a
  block that reads differently twice is never saved.
- **No duplicates:** an identical save is never stored twice, so back up as often as you like.
- **A warning if the trainer changed** since your last backup of that game.

## Other commands

| Command | What it does |
|---|---|
| `--gba-save` | back up the inserted GBA game's save |
| `--cart-report` | cartridge health: header, ROM size, a whole-ROM checksum to compare with known good dumps, read stability, the save type |
| `--restart` | restart the DUO from the PC, straight into USB server mode |
| `--list` | list or export the **DS** saves stored on the DUO, as Datel's software did |
| `--lab script FILE.json` | a small read-only experiment on the GBA ([lab](evidence.html)) |

## Evidence

- 22 October: the first complete save, after the discovery of the **wake read** - the save chip ignores
  everything until the game's ROM has been read once after each swap ([history](history.html)).
- 25 October (lab session 9): **21 consecutive saves byte-identical**; 13 of 13 restarts landed in server
  mode; LeafGreen's whole-ROM checksum matched the No-Intro value.
- Lab sessions 1-9: {{gh:lab/README.md|lab/README.md}}.
