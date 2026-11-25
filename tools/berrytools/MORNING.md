# Tests for Fred (berry tools)

## On the PC (nothing is sent)

Run these on the PC first:

1. `python tools/berrytools/berry_tools.py inspect`
   - It should say: "Assets from your ROMs: font, species, moves, items, baseinfo, route119".
   - If any of these is missing, paste the output. That table wasn't found in the ROMs and needs a
     look.

## On the GBA (read only)

For each cartridge you'd like to check (Ruby first, then Emerald, FireRed, LeafGreen):

2. Put the cartridge in the GBA and link it to the DUO.
3. Run `python tools/berrytools/berry_tools.py inspect --send`.
4. Switch the GBA on holding START+SELECT.
5. Turn the pages with L/R.

Please check:

- **TRAINER:** the name, ID, money and badges match the game's trainer card.
- **PARTY:** the summaries (A, then A again) match the game's summary pages.
- **POKÉDEX:** your owned and seen Pokémon.
- **FEEBAS (Ruby, Emerald):** a map should appear under the spot numbers.
- **EVENTS:** the last line should say "14/14 ok".

The explorer only reads the save, so nothing on the cartridge changes.

## The clock setter (writes the clock chip)

Only when you're happy to change the clock. It writes the clock only after you press A on the
GBA, and it never touches the save.

6. Run `python tools/berrytools/berry_tools.py clock --send`.
7. Adjust the time with the D-pad if you like, then press A to set it, or B to leave it.
