# Berry tools: a save explorer and a clock setter for the Gen 3 Pokémon games

Two small GBA programs for an English or European Ruby, Sapphire, Emerald, FireRed or LeafGreen
cartridge, sent by the Action Replay MAX DUO over the link cable.

They travel inside **your own Berry Fix**, the program that every Emerald, FireRed and LeafGreen carries:

- Its loader answers the cable's handshake, so the tool says "Done".
- It then unpacks our payload in place of the original one.

Nothing of Nintendo's is in this folder.

## The save explorer (reads only)

It only ever reads the save chip. L/R (or left/right) turn the pages; each game shows the pages it has.

- **TRAINER**: name and gender, IDs, game, play time, money and coins, Pokédex seen/owned, badges,
  Champion.
- **PARTY**:
  - A opens a summary: gender, level, nature, ability, HP, moves with PP, IVs, EVs, original trainer
    and where it was met.
  - A again shows the held item, friendship, experience, ball, ribbons, language, Pokérus and PID.
- **POKÉDEX**: every National number with seen/owned marks and names. Up/down scrolls; A jumps
  ahead 90.
- **BAG**: Items, Key Items, Poké Balls, TMs & HMs, Berries and the PC's items. Up/down changes
  pocket; A shows more.
- **CLOCK** (R/S/E): the cartridge clock and its chip state, the game's own day and time, berry
  growth, the Berry glitch (R/S), the Shoal Cave tide, and the day counter.
- **RECORDS**: steps, battles (wild/trainer), catches, eggs, evolutions, trades, Hall of Fame
  entries, link battles and more.
- **PC BOXES**:
  - Totals, shinies, eggs, and each box by name.
  - Up/down picks a box and A opens it: 30 places with a cursor, L/R for other boxes.
  - A on a Pokémon shows the same summary as the party, with its level worked out from its
    experience.
- **DAY CARE & WORLD**:
  - The Day Care Pokémon and their steps, and whether an egg is waiting. FR/LG show Route 5's as
    well.
  - The roaming legendary (level, HP, IVs, nature, shiny).
  - Any mass outbreak.
  - Whether Mirage Island can be seen today (R/S/E).
- **FEEBAS** (R/S/E): the six Route 119 fishing spots where Feebas lives for the current Dewford
  trend, and a map of the route (from your ROM) with those tiles marked in gold.
- **BERRY TREES** (R/S/E): what is planted where, its stage, hours to the next stage, and ripe
  yields.
- **POKÉBLOCKS** (R/S/E): the case's blocks by colour, level and feel, and the Berry Blender's
  record speeds for 2, 3 and 4 players.
- **SECRET BASES** (R/S/E): your base (kind, spot and decorations) and the friends' bases you have
  from mixing records, registered ones marked.
- **HALL OF FAME**: every team, newest first (up/down for older ones).
- **BATTLE FRONTIER** (Emerald): Battle Points, each facility's best streak, Silver and Gold
  symbols.
- **EVENTS**: Champion, National Pokédex, the GameCube Jirachi, event tickets and ships, Sevii
  Islands, and more, plus the save number and its checksums.

## The clock setter (Ruby, Sapphire, Emerald)

- It shows the clock as it is now, and the time from the PC, ticking.
- The D-pad adjusts the new time: up/down by one minute, left/right by one hour.
- A writes it to the clock chip (24-hour mode, power-loss flag cleared). B leaves it alone.
- The save is not touched.
- The game's own time is the clock minus an offset kept in the save, so moving the clock moves the
  game's day too. This is useful after a dead battery.
- FireRed and LeafGreen have no clock, and the tool says so.

## Using them

With one of your English Gen 3 ROMs in `roms/`, the screens use **the games' own font**. They also show
species, move and item names, levels and genders. All of this is taken from your ROMs when the program
is built (`berry_tools.py` finds the tables by their contents). Without one, a built-in font and numbers
are used.

```
python tools/berrytools/berry_tools.py inspect --send
python tools/berrytools/berry_tools.py clock --send            # offers "now"; adjust on the GBA
python tools/berrytools/berry_tools.py clock --set "2026-12-25 09:00" --send
```

Then switch the cartridge's GBA on holding START+SELECT, as for the other gifts.

## Building and testing

You don't need to build anything to use the tools: `payload.bin` is included.

- To rebuild the payload: `sh build.sh` (needs clang 18 and ld.lld).
- `make_font.py` remakes the built-in font from DejaVu Sans.
- `harness.py` runs the payload on a minimal emulated GBA with a save file and takes screenshots,
  for development. It has a flash chip with bank switching, the S-3511A clock, and scripted keys.
- `mk_save.py` makes synthetic saves for each game to test against.

The save layouts come from pret's decompilations: pokeruby, pokeemerald and pokefirered.
