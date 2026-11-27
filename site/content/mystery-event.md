---
title: Mystery Event (e-Reader)
section: Features
order: 30
status: proven
summary: The DUO plays the Card e-Reader+: Ruby and Sapphire receive Mystery Events, Enigma Berries and e-Card trainers.
---
Ruby and Sapphire received their events through **Mystery Event**, from the Card e-Reader+ over a GBA
link cable. The DUO's GBA plays the e-Reader: the game links, receives the event, runs it and saves.

## Proven on hardware

| What | Game | Session |
|---|---|---|
| **Eon Ticket**, given by Norman | English Ruby | 26 |
| **PUMKIN BERRY** (an e-Reader Enigma Berry) | English Ruby | 27 |
| **DRASH BERRY** from an e-Card scan | English Ruby | 28 |
| **Cool Trainer Devin** arrives in Mossdeep (a Battle-e card) | English Ruby | 30 |
| a **Trainer Hill e-Card** | Japanese Emerald | 30 |

## Tutorial: send an event

**You need:** a **GBA** link cable; your own event file; Mystery Event unlocked ([the phrase](unlocking.html)).

<ol class="steps">
<li><strong>Back up your save.</strong> The game saves after the event.</li>
<li><strong>Both GBAs off</strong>, cable connected. The game must be the link's master (on Nintendo's cable, the small purple plug); if not, the tool says so and you swap the ends.</li>
<li>Run <code>python duo_events.py event --event "YOUR EVENT.me3"</code>, switch on the DUO's GBA when asked.</li>
<li><strong>Wait for "Ready"</strong>, switch on the game, choose MYSTERY EVENT, press A.</li>
<li>The game runs the event and saves. The tool tells you where to go: for the Eon Ticket or a berry, your Dad at Petalburg Gym; for a trainer, the old man's house in Mossdeep.</li>
</ol>

## The files it takes

| File | What it is | How it's sent |
|---|---|---|
| `.raw` | an e-Card scan | the dot code is read and error-corrected, the card unpacked, and its own Mystery Event sent - exactly as the e-Reader did |
| `.me3` | a saved event (what the game stores) | wrapped in the script that makes the game store exactly that |
| `.ecb` | a saved Enigma Berry | wrapped likewise |
| `.ect` | a saved e-Reader trainer | wrapped likewise |
| Trainer Hill / Trainer Tower `.raw` | Japanese Emerald, Japanese FireRed/LeafGreen | up to four cards at once |

Every language of Ruby and Sapphire takes them.

## What hardware taught

- Session 24: the DUO as master was paced too fast (45% checksum mismatches); now paced like Ruby's own.
- Session 25: Ruby's MYSTERY EVENT menu only carries on as **master**.
- Session 29: Ruby only runs an event that arrives as a block over 256 bytes, so every event now goes as the
  game's full 2,004-byte buffer - which is why Devin then arrived.

Detail: {{gh:docs/EREADER.md|docs/EREADER.md}}.

## Watch it in the Virtual DUO

The same feature rehearsed end to end in the [Virtual DUO](virtual-duo.html): the real game in an emulator, wired to an emulated DUO running the Reckless firmware and the toolkit's own program.

{{video:ruby_eon_ticket|Ruby receives the Eon Ticket from the DUO by Mystery Event.}}
