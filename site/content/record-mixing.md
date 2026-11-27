---
title: Record Mixing
section: Features
order: 50
status: proven
summary: The DUO mixes records in the Record Corner - Secret Bases, TV shows, the Mauville old man, trends, mail, a whole record.
---
The DUO sits in a Pokémon Center's **Record Corner** as the other player and mixes records. Everything a
Ruby or Sapphire record carries can go in; the game files it by its own rules and saves, as it would with
a friend's. The game's own record comes back to the PC.

## Proven on hardware

| What | Game | When |
|---|---|---|
| Secret Bases, both rounds; the DUO walked round a player blocking its way | English Ruby | 6 November |
| a **whole record** (Arthur's Blue Cave base), TV and the Bard's song | English Ruby | 7 November |

Emerald mixes with the DUO as a Ruby player (its own layout, `--layout emerald`, is in the simulator).

## Tutorial: give the game Secret Bases

<ol class="steps">
<li><strong>Back up your save.</strong> A GBA link cable, either way round (for a gift item the DUO's GBA must be on the master end); both GBAs off.</li>
<li>Run <code>python duo_events.py mix --base "WILLOW - Tree 1, Route 121 (ENG).sb3"</code>, switch on the DUO's GBA when asked, then the game at "Ready".</li>
<li>Pokémon Center 2F (after visiting Mauville): the <strong>RECORD CORNER</strong>, let the game save.</li>
<li>Sit at the table: the DUO walks to a seat on its side. The game mixes and saves.</li>
<li>Walk out, or wait: the DUO leaves and the game follows. The tool says which bases the game kept, by the game's own rules.</li>
</ol>

## Everything in a record

| Option | Part |
|---|---|
| `--base FILE.sb3 ...` | up to twenty Secret Bases |
| `--tv`, `--news` | TV shows, PokéNews |
| `--old-man FILE.om3` | the Mauville old man (Bard, Hipster, Trader, Storyteller, Giddy) |
| `--trend FILE.dt3` | Dewford trends |
| `--mail`, `--tower` | day-care letters, a Battle Tower trainer |
| `--record FILE.rm3` | a whole record |
| `--gift "Eon Ticket"` | a gift item (the DUO must be player 0) |

Any part you don't bring is handed back from the game's own record, so that part of the game doesn't
change. After each sitting the game's whole record is kept in `records\` and its bases in `bases\`.
`records.py predict SAVE RECORD.rm3` says beforehand what the game will keep.

## Make the parts: the Record Workshop

The [Record Workshop](workshop-guide.html) builds every part in a browser - lay out a base tile by tile,
write the Bard's song, choose TV shows - and saves the files these options take. Or write a
[base card](reference-formats.html) and run `duo_events.py base make CARD.txt`.

Detail: {{gh:docs/RECORD_MIXING.md|docs/RECORD_MIXING.md}}, formats {{gh:docs/RECORD_FORMATS.md|docs/RECORD_FORMATS.md}}.

## Watch it in the Virtual DUO

The same feature rehearsed end to end in the [Virtual DUO](virtual-duo.html): the real game in an emulator, wired to an emulated DUO running the Reckless firmware and the toolkit's own program.

{{video:ruby_record_mixing|Record Mixing in Ruby with the DUO as the other player: a Secret Base arrives.}}
