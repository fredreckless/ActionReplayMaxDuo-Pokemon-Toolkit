---
title: Battle Tower multi (Emerald)
section: Features
order: 62
status: simulator
summary: The DUO is your partner in Emerald's Battle Tower link multi battle, two Pokémon each, up to seven battles.
---
In Emerald's Battle Tower the DUO can be your partner for the **LINK MULTI BATTLE**: two Pokémon each,
against the Tower's trainers, up to seven battles in a row.

```
python duo_events.py tower --pk3 "mine\METAGROSS.pk3" "mine\SALAMENCE.pk3" --level elite
```

<ol class="steps">
<li>A GBA link cable, either way round: the game always runs the battles. With the DUO's GBA on the master end, the DUO also asks for the trainer cards and decides "carry on?" from both your choices.</li>
<li>Talk to the attendant for the LINK MULTI BATTLE and choose two Pokémon of other species than the DUO's.</li>
<li><code>--retire-after N</code> has the DUO retire after battle N.</li>
</ol>

The Battle Frontier's own rules are checked before the Tower accepts a team (no Mew, Mewtwo, Lugia, Ho-Oh,
Celebi, the weather trio, Jirachi or Deoxys; no shared items; level 50 rules).

**On hardware** (Japanese Emerald) the battles ran - with the roles swapped: with the DUO as player 0 the
game gives player 0's Pokémon the battle master's slots, so you commanded the DUO's team and it yours.
That is the game's own rule (battle_main.c), so the tool now checks which end of the cable it's on before
the game is even switched on. A retest with the game's GBA on the purple end is queued.

## Watch it in the Virtual DUO

The same feature rehearsed end to end in the [Virtual DUO](virtual-duo.html): the real game in an emulator, wired to an emulated DUO running the Reckless firmware and the toolkit's own program.

{{video:emerald_battle_tower|Emerald's Battle Tower multi battle with the DUO as the partner.}}
