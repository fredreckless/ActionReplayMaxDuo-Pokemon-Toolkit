---
title: Code encyclopedia
section: Features
order: 29
nav: Code encyclopedia
summary: 4298 Action Replay codes for the five Gen 3 Pokémon games, 4298 of them tested in the real game by Datel's own code engine on the Virtual DUO.
---
**4298 Action Replay codes** for the five English Gen 3 Pokémon games, **4298 of them tested** in the real game. Ordinary AR MAX / AR V3 codes: they work on any Action Replay for the GBA, not only the MAX DUO.

| Game | Versions tested | Codes | Tested |
|---|---|---|---|
| [Ruby](codes-ruby.html) | v1.0, v1.1, v1.2 | 866 | 866 |
| [Sapphire](codes-sapphire.html) | v1.0, v1.1, v1.2 | 861 | 861 |
| [Emerald](codes-emerald.html) | v1.0 | 881 | 881 |
| [FireRed](codes-firered.html) | v1.0, v1.1 | 846 | 846 |
| [LeafGreen](codes-leafgreen.html) | v1.0, v1.1 | 844 | 844 |

## Which version of the game?

Some games came out in more than one version: Ruby and Sapphire as v1.0, v1.1 and v1.2, FireRed and LeafGreen as v1.0 and v1.1 (Emerald only once, in English). The versions fix small bugs, and the fixes can move the game's program around in the cartridge. An Action Replay code that touches the program (every master code, and the codes that patch the game) is tied to where things are, so we checked each version.

To do it, we rebuilt every English version from [pret](https://github.com/pret)'s source: their builds of our own cartridges' versions match them byte for byte, which shows the rebuilds are faithful. Comparing them: **Ruby and Sapphire** keep everything in the same place in all three versions, so one set of codes, master code included, serves every version. **FireRed and LeafGreen** keep the game's memory in the same place in both versions, so every code works on both, but v1.1's program sits 0x14 bytes later, so **each version needs its own master code** (and its own wild-modifier master code). Each game page has both, and a version picker.

Then we tested: every generated code again on every other version, in the rebuilt game on the Virtual DUO, the same way as on our own copies. As a check of the test, v1.0's master code on FireRed v1.1 makes nothing happen, as it should. Each code says which versions it passed on. The rebuilt games are only used for testing and are never published.

## Wild Pokémon modifiers

Every species, in every game: choose what the wild Pokémon are. These follow a method the Action Replay community published in 2004-05 (on SuperCheats and similar sites, for Ruby, Emerald and FireRed): a master code of its own, hooked inside the routine where the game makes a Pokémon, and the species written to the place on the stack where that routine keeps it. Our Emerald, Ruby and FireRed codes come out identical to the community's. For FireRed and LeafGreen v1.1 the routine sits 0x14 bytes later, so their v1.1 master code is new. Each of the 1,930 codes was tested by walking in tall grass until a wild battle started and reading which Pokémon the game made. Because the hook is where the game makes *every* Pokémon, a trainer's or a gift Pokémon becomes that species too while the code is on.

The wild **level** modifiers (levels 1 to 100) work the same way, writing the level beside the species, as the community's 2005 Emerald level codes do. All 500 were tested in wild battles too, and they combine with a species code.

The wild **IV** modifiers (0 to 31, so 31 is perfect) set the game's own "fixed IVs" argument in the same routine, the one it uses for some gift Pokémon. Each was tested by reading the six IVs of the Pokémon met.

## Field, battle and Frontier codes

**Walk through walls** patches one instruction in the routine that asks "is this tile solid?", so the answer is always no. The instruction sits in a slightly different place in some versions (Ruby and Sapphire v1.0, FireRed and LeafGreen v1.1), so those get their own code; each was tested by standing the player under a wall, checking they can't step up without it, and that they walk through with it. **Battle codes** (infinite PP, opponents at 1 HP, your stats raised to the maximum) were tested in a wild battle by reading the battlers' data. **Fly to every town**, **Safari Zone**, **ash**, **Battle Points**, **party stats** and **every TM and HM** were tested in memory like the rest. Emerald has no "fly to every town" code: its town flags share a byte with the Champion flag, and a code that follows Emerald's moving save data can't set single bits, so it would make you Champion too.

## Community codes

Well-known codes from SuperCheats, PokemonCoders and similar sites, each tested on the Virtual DUO by what it should do: walking into a wall, walking through tall grass, meeting wild Pokémon, or reading the game's memory. A code is listed (as published, with a link to where it came from) only if it passed. Some well-known ones didn't pass on our copies of the games: Emerald's fixed-address "item in the PC" codes only hit the PC while the save data happens to sit at its starting place, which is why this encyclopedia uses pointer codes instead. Codes that patch the game's program are tied to one version: Ruby's Gen 1 and level ROM patches work on v1.0 only, FireRed's Walk Through Walls and No Wild Encounters on v1.0 only, and each says so.

## How the other codes are made

Most are generated from the games' own layout, as pret's decompilations show it: where each game keeps its PC items, its flags, its Pokédex and the rest. Ruby and Sapphire keep their save data at fixed addresses, so their codes are plain writes. Emerald, FireRed and LeafGreen move their save data around while you play, so their codes write through the game's own pointer to it (Datel's pointer codes), and work wherever it is. Money and coins in those three are encrypted with a key that changes for every save, which no code can know, so they aren't here.

## How they're tested

Each game is started with the master code through **Datel's own start-with-codes routine** on the [Virtual DUO](virtual-duo.html), the real game in an emulated MAX DUO running Datel's firmware. The test save is continued. Then each code in turn goes into the DUO's code list, the one Datel's engine reads every frame. The game runs on, and the code's effect is read from the game's memory. The place it should change is cleared first, so a pass means the code did it, and a control run with no code shows nothing changes by itself. The encrypted lines you copy are checked to decrypt to exactly the code that was run. The hand-made codes from the [Ruby/Sapphire](ruby-codes.html) and [Emerald](emerald-codes.html) pages were each played through in the game, with a screenshot, and a few on real hardware.

*Tested* means tested on the Virtual DUO. *Real hardware* means it has also run on a real MAX DUO with a real cartridge.

The tools are in the repository: `tools/encyclopedia/build_codes.py` (the codes), `validate.py` (the tests) and `pages.py` (these pages).
