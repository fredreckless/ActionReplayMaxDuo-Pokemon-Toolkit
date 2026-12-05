---
title: Code encyclopedia
section: Features
order: 29
nav: Code encyclopedia
summary: 4059 Action Replay codes for the five Gen 3 Pokémon games, 4059 of them tested in the real game by Datel's own code engine on the Virtual DUO.
---
**4059 Action Replay codes** for the five English Gen 3 Pokémon games, **4059 of them tested** in the real game. Ordinary AR MAX / AR V3 codes: they work on any Action Replay for the GBA, not only the MAX DUO.

| Game | Version | Codes | Tested |
|---|---|---|---|
| [Ruby](codes-ruby.html) | AXVE rev 1 | 816 | 816 |
| [Sapphire](codes-sapphire.html) | AXPE rev 1 | 813 | 813 |
| [Emerald](codes-emerald.html) | BPEE rev 0 | 835 | 835 |
| [FireRed](codes-firered.html) | BPRE rev 0 | 799 | 799 |
| [LeafGreen](codes-leafgreen.html) | BPGE rev 1 | 796 | 796 |

## Wild Pokémon modifiers

Every species, in every game: choose what the wild Pokémon are. These follow a method the Action Replay community published in 2004-05 (on SuperCheats and similar sites, for Ruby, Emerald and FireRed): a master code of its own, hooked inside the routine where the game makes a Pokémon, and the species written to the place on the stack where that routine keeps it. Our Emerald, Ruby and FireRed codes come out identical to the community's. For LeafGreen v1.1 the routine sits 0x14 bytes later than in FireRed, so its master code is new. Each of the 1,930 codes was tested by walking in tall grass until a wild battle started and reading which Pokémon the game made. Because the hook is where the game makes *every* Pokémon, a trainer's or a gift Pokémon becomes that species too while the code is on.

The wild **level** modifiers (levels 1 to 100) work the same way, writing the level beside the species, as the community's 2005 Emerald level codes do. All 500 were tested in wild battles too, and they combine with a species code.

## Community codes

Well-known codes from SuperCheats, PokemonCoders and similar sites, each tested on the Virtual DUO by what it should do: walking into a wall, walking through tall grass, meeting wild Pokémon, or reading the game's memory. A code is listed (as published, with a link to where it came from) only if it passed. Some well-known ones didn't pass on our copies of the games: Emerald's fixed-address "item in the PC" codes only hit the PC while the save data happens to sit at its starting place, which is why this encyclopedia uses pointer codes instead, and a few ROM-patch codes seem to be written for a different revision of the game.

## How the other codes are made

Most are generated from the games' own layout, as pret's decompilations show it: where each game keeps its PC items, its flags, its Pokédex and the rest. Ruby and Sapphire keep their save data at fixed addresses, so their codes are plain writes. Emerald, FireRed and LeafGreen move their save data around while you play, so their codes write through the game's own pointer to it (Datel's pointer codes), and work wherever it is. Money and coins in those three are encrypted with a key that changes for every save, which no code can know, so they aren't here.

## How they're tested

Each game is started with the master code through **Datel's own start-with-codes routine** on the [Virtual DUO](virtual-duo.html), the real game in an emulated MAX DUO running Datel's firmware. The test save is continued. Then each code in turn goes into the DUO's code list, the one Datel's engine reads every frame. The game runs on, and the code's effect is read from the game's memory. The place it should change is cleared first, so a pass means the code did it, and a control run with no code shows nothing changes by itself. The encrypted lines you copy are checked to decrypt to exactly the code that was run. The hand-made codes from the [Ruby/Sapphire](ruby-codes.html) and [Emerald](emerald-codes.html) pages were each played through in the game, with a screenshot, and a few on real hardware.

*Tested* means tested on the Virtual DUO. *Real hardware* means it has also run on a real MAX DUO with a real cartridge.

The tools are in the repository: `tools/encyclopedia/build_codes.py` (the codes), `validate.py` (the tests) and `pages.py` (these pages).
