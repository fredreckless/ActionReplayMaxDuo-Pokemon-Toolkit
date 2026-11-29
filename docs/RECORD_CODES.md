# Action Replay codes for the Record Workshop

Every tab of the Record Workshop now gives its part as an Action Replay code as well as its file
(*As an Action Replay code*, under each tab's file), and the Whole record tab gives a code per part,
plus the lot as one code when it fits Datel's 200 lines. `python record_codes.py FILE GAME` does the same
from a part file or an `.rm3`. The codes are for AR MAX / AR V3 with English Ruby, Sapphire or Emerald; each
starts with the master code.

A code writes the part straight into where Record Mixing would leave it in the save, so the game has it
without mixing. Turn it on, see it, save, and it stays after the code is off.

| Part | Where it goes (SaveBlock 1 unless said) | Ruby/Sapphire | Emerald | Proven on the Virtual DUO (with a control run without the code) |
|---|---|---|---|---|
| Secret Base `.sb3` | the last of the 20 bases (+0x1A08 / +0x1A9C); never your own | 41 lines | 81 | walked into WILLOW's room at Route 116 |
| TV show `.tv3` | the mixed-show places from the 24th down (+0x2738 / +0x27CC), on the air | 10 | 19 | a TV in Oldale airs *Pokémon Today* about WILLOW's Zigzagoon |
| PokéNews `.pn3` | all 16 (+0x2ABC / +0x2B50), each "on the way" | 17 | 33 | the TV announces the Slateport news |
| Mauville old man `.om3` | the old man (+0x2D94 / +0x2E28) | 17 | 33 | the Bard sings WILLOW's song |
| Dewford trends `.dt3` | the five trends from the top (+0x2DD4 / +0x2E68), in the game's order | 3 per trend | 5 | Dewford's boy talks about "AWESOME BATTLE" |
| Day-care letters `.dm3` | the letter of each day-care Pokémon (+0x303C / +0x3030+80, +140) | 15 | 29 | take the Pokémon back: it holds WILLOW's Orange Mail |
| Battle Tower trainer `.bt3` | the last of the five mixed-in trainers (SaveBlock 2 +0x14C) | 42 | - | memory check: the record is there with a checksum the game accepts (the Tower is post-game in the test save) |

Line counts are for the sample parts in `docs/examples/record` (made-up trainer WILLOW).

## The conversions

An Emerald receiving these from a Ruby fixes a few bytes (pokeemerald record_mixing.c, tv.c
`TranslateRubyShows`, mauville_old_man.c `SanitizeReceivedRubyOldMan`); the codes do the same: the old
man's language bytes, the Battle Tower profile show's opponent language, the letter's languages, a base's
language. A Ruby Battle Tower trainer doesn't fit Emerald's Tower (as in the workshop's Emerald record), so
that one is Ruby and Sapphire only. On receipt a TV show goes on the air and news goes "on the way", so the
codes set those too.

## Things to know

- **One cheat per code.** Datel's engine takes at most 200 lines switched on at once.
- **TV and news:** while the code is on, the show stays on the air and the news never counts down; save and
  turn the code off once you've seen it.
- **Trends:** sorted as Ruby keeps them (trendiness, its maximum, then the rest); the first is what Dewford
  talks about.
- **Letters** go to the day-care Pokémon in the same place (first or second); a letter with no Mail item is
  left out.
- **The TV in the proof:** arriving by the continue-warp, the room's TV is set before the code's first write;
  the proof clears the "watched" flag that load set, as entering the room normally would.

## Checks

- `python tests/test_codes.py`: each sample's code, decrypted, rebuilds the part in the right place.
- The workshop's JavaScript (`rcRaw`, `rcRecord`) gives the same lines as `record_codes.py` for every sample
  part and for a whole record in both games (checked in a browser with Playwright).
- `tools/codes/proof.py ruby|emerald part_old_man part_trends part_tv part_news part_mail part_tower`, each
  with `--control`.
