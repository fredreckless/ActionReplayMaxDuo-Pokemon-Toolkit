---
title: Trades (the Cable Club)
section: Features
order: 40
status: proven
summary: The DUO sits across the Trade Center table and trades your .pk3 Pokémon into the game, up to six in one sitting.
---
Every Gen 3 Pokémon file (`.pk3`) can go to the game by trade, the way two players swap. The DUO's GBA
sits at the other side of a Pokémon Center's Trade Center and offers the Pokémon; the game checks it, asks
you, trades and saves by itself.

## Proven on hardware

| Trade | Game | Session |
|---|---|---|
| **WISHMKR Jirachi**, start to finish, leaving the room | English Ruby | 29, 30 |
| a Jirachi | Japanese Emerald | 31 |
| the **Aura Mew**, and two of four in one sitting | LeafGreen | 31 |

## Tutorial: trade a Pokémon in

<ol class="steps">
<li><strong>Back up your save.</strong> A GBA link cable, either way round; both GBAs off.</li>
<li>Run <code>python duo_events.py trade --pk3 "YOUR POKEMON.pk3"</code> (up to six files), switch on the DUO's GBA when asked, then the game at "Ready".</li>
<li>Pokémon Center 2F: choose <strong>TRADE CENTER</strong> with the Cable Club attendant and let the game save.</li>
<li>Sit at the table: the DUO walks to the other seat. Choose a Pokémon you can spare, then YES.</li>
<li>With several files the trade screen comes back with the next one on offer. Choose CANCEL when you're done: the DUO walks to the door and the game follows it out.</li>
</ol>

**Whatever you give is kept** as a `.pk3` in `received\`, named with the date, the Pokémon and what it was
traded for. The DUO's trainer card shows the event's own trainer (e.g. WISHMKR), as a distribution would.

## Good to know

- The tool says how each event was **originally** given out (by trade, multiboot, event machine or disc),
  from the project's catalogue of the gallery ({{gh:docs/PK3_EVENTS.md|docs/PK3_EVENTS.md}}); `pk3-info` says the same without a DUO.
- Emerald and FireRed/LeafGreen turn down a Mew or Deoxys without its event mark; Emerald turns down
  Pokémon outside the Hoenn Pokédex until it has the National Pokédex. The tool warns before a trade the
  game will refuse.
- The DUO's own screen shows short lines ("Offering JIRACHI", "Traded and saved") between the link's
  stages, never during one.

Detail: {{gh:docs/TRADE.md|docs/TRADE.md}}.

## Watch it in the Virtual DUO

The same feature rehearsed end to end in the [Virtual DUO](virtual-duo.html): the real game in an emulator, wired to an emulated DUO running the Reckless firmware and the toolkit's own program.

{{video:ruby_trade|Ruby trades with the DUO, which plays the other player and offers a Swellow.}}
