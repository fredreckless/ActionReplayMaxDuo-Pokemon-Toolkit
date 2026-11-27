---
title: The GameCube side, recreated
section: Features
order: 95
status: progress
summary: A virtual GameCube drives the GBA programs XD, Colosseum and Pokémon Box send - reading parties, trading in, reading boxes, depositing.
---
GameCube games link to a GBA by sending it a program over the GameCube cable, then commanding it over the
**JOY Bus** - the controller-port protocol, in which the GameCube always speaks first. The toolkit
recreates the GameCube's half in the emulator: a **virtual GameCube** drives the real GBA programs
extracted from your own discs, with your real ROMs and a copy of a save.

| Program | What the virtual GameCube does | Status |
|---|---|---|
| **XD's trade program** | reads the trainer and party; **trades a Pokémon in**, saved by the game's own code | {{badge:simulator}} emulator, regression test |
| **Pokémon Box's program** | reads **all 14 boxes** of a Ruby save; **deposits a Pokémon**, saved and committed by Box's own program | {{badge:simulator}} emulator, regression test |
| **XD's battle program** | the rules (single/double, how many to choose), the party selection screen, the chosen order, the opponent's team in three parts | {{badge:progress}} mapped |
| **Colosseum's battle program** | the same steps in the older build; the opponent's team arrives as 100-byte GBA-format Pokémon | {{badge:progress}} mapped; the turn exchange is open |

## The protocol, as found

<svg class="diagram" viewBox="0 0 640 170" role="img" aria-label="A JOY Bus session: the GameCube resets the GBA, reads its ID, writes a key, then a command; the GBA program answers">
<rect class="box" x="10" y="20" width="170" height="130" rx="10"/><text x="95" y="48" text-anchor="middle">(virtual) GameCube</text><text class="small" x="95" y="68" text-anchor="middle">JOY Bus master:</text><text class="small" x="95" y="84" text-anchor="middle">always speaks first</text>
<rect class="hl" x="460" y="20" width="170" height="130" rx="10"/><text x="545" y="48" text-anchor="middle">GBA</text><text class="small" x="545" y="68" text-anchor="middle">the disc's program</text><text class="small" x="545" y="84" text-anchor="middle">+ your Pokémon game</text>
<path class="wire" d="M180 40 L460 40"/><text class="small" x="200" y="34">1 reset</text>
<path class="wire" d="M460 66 L180 66"/><text class="small" x="200" y="60">2 read: the GBA's ID ("TEST", or the game code)</text>
<path class="wire" d="M180 92 L460 92"/><text class="small" x="200" y="86">3 write: the key</text>
<path class="wire" d="M180 118 L460 118"/><text class="small" x="200" y="112">4 write: a command (0xAA, 0x99, 0x55...)</text>
<path class="air" d="M460 140 L180 140"/><text class="small" x="200" y="160">5 the answer, then data a word per read</text>
</svg>

Every exchange is a session: a JOY reset, the GameCube reads the GBA's ID, writes a key, then a command.

- **XD's trade:** `0xAA` status, `0x99` streams a 632-byte snapshot (trainer, ID, six Pokémon), `0x55`
  writes a Pokémon into a party slot, `0x44` lets the game's own save routine run in two halves.
- **Pokémon Box:** one reset, the game code, a key; `0xAA` streams the save (SaveBlock2, SaveBlock1, the PC
  boxes), `0xCC` writes into it, `0xEE` saves into the other half of the flash and `0x99` **commits** the
  last signature byte - the game's two-phase link save. Without the commit, the game treats the new save as
  damaged.
- **The battles:** `0x77` rules, `0x88` a 1920-byte block that opens "Please select 3 POKéMON", the order
  kept as six nibbles, `0x66`/`0x55` the opponent's team.

## Why not on hardware yet

The GBA's link port can only *answer* a GameCube in hardware, so the DUO can't play the GameCube on a
cable as it is. Next: disassembling Colosseum's GameCube code for the battle exchange, recording a real
Colosseum through the DUO once a GameCube-GBA cable (DOL-011) arrives, and a probe of whether timed code
can make the DUO's GBA speak first on the JOY Bus.

Detail: {{gh:docs/GAMECUBE_MULTIBOOT.md|docs/GAMECUBE_MULTIBOOT.md}}.
