---
title: Link battles and the battle partner
section: Features
order: 60
status: proven
summary: The DUO is your Colosseum opponent with a team of your .pk3s; the PC chooses its moves at five levels, up to "impossible".
---
The DUO sits in the Cable Club Colosseum as your link-battle opponent. Its team is a set of your `.pk3`
files and the PC chooses its moves. Single and double battles, with Ruby, Sapphire, Emerald, FireRed or
LeafGreen.

## Proven on hardware

- **7 November:** the first link battle - a single battle against English Ruby, to the end and out of the room.
- **12 November:** the first checklist results, including double battles (a garbling of the double battle
  traced to the link-player id being the spot sat on, and fixed).

## Tutorial: a battle

<ol class="steps">
<li>A GBA link cable; both GBAs off. Run <code>python duo_events.py colosseum --pk3 "mine\SWAMPERT.pk3" "mine\MANECTRIC.pk3"</code>.</li>
<li>Switch on the DUO's GBA, then the game at "Ready". Talk to the Cable Club attendant for the COLOSSEUM, choose SINGLE or DOUBLE BATTLE.</li>
<li>Stand on a spot by the table. The DUO takes the other. Battle.</li>
<li>Keep the DUO's GBA on until the tool says it's safe. The whole battle is kept in <code>battles\</code> (a readable <code>.txt</code> and a <code>.bin</code>).</li>
</ol>

## The levels

| Level | How it plays |
|---|---|
| **easy** | a sensible young trainer: never a move that can't work, not stupidly easy |
| **medium** (default) | a good player: expected damage, knock-outs, switching out of a bad match-up |
| **elite** | plays each choice out in imagined copies of the battle, guessing what it can't see |
| **impossible** | sees your whole team (the game sends both parties at the start) and waits for your choice each turn, which also reaches the DUO, before making its own - but only ever does what the game allows |
| **simple** | the first move with PP (the original probe) |

Every `.pk3` is checked against the game's rules first (effort values, PP, stats for its species, level
and nature, real items and moves), so even "impossible" plays fair; `--allow-unchecked` overrides. If the
PC goes quiet, the DUO chooses by itself after 15 seconds.

The thinking half runs on its own too: `python duo_battle.py --demo`, or `--tournament 40 --level medium --opponent easy`.

Detail: {{gh:docs/BATTLE.md|docs/BATTLE.md}}.

## Watch it in the Virtual DUO

The same feature rehearsed end to end in the [Virtual DUO](virtual-duo.html): the real game in an emulator, wired to an emulated DUO running the Reckless firmware and the toolkit's own program.

{{video:ruby_colosseum_single|A single link battle in Ruby's Colosseum against the DUO.}}

{{video:ruby_colosseum_double|A double battle: two of the DUO's Pokémon at once.}}
