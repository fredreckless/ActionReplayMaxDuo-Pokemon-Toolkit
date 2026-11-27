---
title: File formats
section: Reference
order: 2
summary: The files the tools read and write - .sav, .wc3, .me3, .pk3, .sb3, .rm3 and the record parts, .mb.
---
| Extension | What it holds | Made by | Read by |
|---|---|---|---|
| `.sav` | a whole save (Flash 64/128 KB, SRAM or EEPROM), byte for byte | `maxduo_saves.py --gba-save` | emulators, PKHeX, the tools |
| `.wc3` | a Wonder Card (its CRC, the card, then the 1000-byte RAM script) | EventsGallery; `friend` keeps the game's | `gift --card`, `gift --air` |
| Wonder News | the bare news, or the save's form with its CRC in front | your own file; `friend --news` | `news --news` |
| `.me3` | a saved Mystery Event (what the game stores) | EventsGallery | `event` (wrapped in the script that stores it) |
| `.raw` | an e-Card scan (dot code) | EventsGallery | `event` (read, error-corrected, unpacked, sent as the e-Reader did) |
| `.ecb`, `.ect` | a saved Enigma Berry; a saved e-Reader trainer | EventsGallery | `event` |
| `.pk3` | one Pokémon (80-byte box form or 100-byte party form) | EventsGallery; `received\` | `trade`, `colosseum`, `tower`, `contest`, `union`, `pk3-info` |
| `.sb3` | one Secret Base: exactly the 160 bytes the game keeps | the workshop; `base make`; `bases`; Record Mixing's `bases\` | `mix --base`, the workshop |
| `.rm3` | a whole record (Ruby/Sapphire 0x...; Emerald layout 0x1444 bytes) | the workshop; Record Mixing's `records\` | `mix --record`, `records.py` |
| `.om3`, `.dt3`, TV, news, mail, tower | one part of a record (the old man, a trend, ...) | the workshop, `records.py` | `mix --old-man`, `--trend`, `--tv`, `--news`, `--mail`, `--tower` |
| `.mb` | a multiboot program | `gifts`, `inspect`, `clock`, your own | `multiboot --send` |

## A base card

`base make CARD.txt` turns a short text file into an `.sb3`; `base show FILE.sb3` turns one back.

```
owner      = WILLOW
gender     = girl
language   = English
id         = 01234
location   = Tree, room 1, Route 121          (or its ID: 162)
decoration = Heavy Desk at 3, 5               (up to 16; X, Y is the bottom-left tile)
decoration = Pikachu Doll at 4, 4             (dolls and cushions sit on a desk or a mat)
pokemon    = Swampert Lv 45 @ Leftovers : Surf, Earthquake, Protect, Rest  EV 85  nature Brave  male
```

The tool checks everything the game needs and warns about anything a real player couldn't have made (a
doll on the bare floor, a poster off the back wall, overlapping furniture, a move the Pokémon can't learn);
`--strict` refuses those.

Formats in full: {{gh:docs/SB3_FORMAT.md|docs/SB3_FORMAT.md}}, {{gh:docs/RECORD_FORMATS.md|docs/RECORD_FORMATS.md}}.
