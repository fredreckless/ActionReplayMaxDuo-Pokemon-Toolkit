# Berry tools: overnight log (23-24 Nov 2026)

Fred's PC was offline all night, so everything here was built and tested in the cloud
emulator harness only. Nothing has been sent to the DUO or written to a cartridge.

## 22:50 UTC: all five games
- The inspector now reads Ruby, Sapphire, Emerald, FireRed and LeafGreen (English and
  European versions). Layouts come from pret: pokeruby, pokeemerald and pokefirered.
- Emerald, FireRed and LeafGreen encrypt money, coins, game stats and bag quantities with
  SaveBlock2's key. All of these decode correctly. PC item quantities are not encrypted.
- Section checksums now use each game's real block sizes (SAVEBLOCK_CHUNK).
- Each game has its own colours: Ruby red, Sapphire blue, Emerald teal, FireRed orange,
  LeafGreen green.
- New pages:
  - Bag: six pockets including PC items; up/down changes pocket, A shows the next page.
  - Day Care & World: both Day Care Pokémon with their steps and whether an egg is waiting.
    Also the FR/LG Route 5 Day Care, the roaming legend (species, level, HP, IVs, nature,
    shiny), the mass outbreak, and Mirage Island (party PID against VAR_MIRAGE_RND_H).
  - Feebas (R/S/E): the six Route 119 spot numbers from the Dewford trend seed. Checked
    against an independent Python version of FeebasRandom.
  - Berry trees (R/S/E): planted and ripe counts, then berry, stage, hours to the next
    stage, and yield.
  - Events: a list per game (E ships and Frontier Pass; FR/LG Sevii, Tanoby, Navel Rock
    and Birth Island).
- Clock page (R/S/E only; FR/LG have no clock) gains Shoal Cave tide and VAR_DAYS.
- Fix: the background stripes missed the right-hand few pixels, so old text could show
  through there.
- Tests:
  - Fred's real Ruby save (Arthur, #341).
  - Synthetic saves for R/S, E, FR and LG (bttest/mk_save.py). These use known values,
    rotated sections, and an older second copy. All 14 checksums pass and the newest copy
    is chosen.
  - Flash data writes: 0 in every run.
- PC side: item names now come from the longest table found (Emerald 377 / FR-LG 375 /
  R-S 349). Table sizes are taken from what was found.
- Payload is 24.4 KB; with assets about 43 KB, under the 48 KB limit before the save
  buffers.

Still needs Fred's PC (unverified):
- the font and name-table search on real ROMs;
- the FR/LG item-table count (375);
- the Berry Fix loader on the real ROM.

## 23:40 UTC: Hall of Fame, box browser, Battle Frontier
- PC still offline (checked twice).
- Hall of Fame page (all five games):
  - Reads flash sectors 28-29, which hold up to 50 teams.
  - Opens on the latest team; up/down steps through older ones.
  - Shows nickname, species, level, and a star for shiny Pokémon.
  - Arthur's real save correctly shows "No Hall of Fame entries yet". The synthetic saves'
    3 teams read back correctly.
- Box browser:
  - On PC Boxes, up/down picks a box and A opens it.
  - All 30 places show in three columns (species, EGG, star for shiny; red if the
    Pokémon's checksum is bad).
  - Up/down moves between boxes, B goes back.
- Battle Frontier page (Emerald only):
  - Battle Points (current, and the total earned that the trainer card shows).
  - Each facility's best singles streak (the higher of Lv50 and Open).
  - Silver and Gold symbols.
- Size: payload 26.9 KB; about 45 KB with assets, still under the 48 KB limit.
  Next time: move the storage buffer up to make room.
- Untested on hardware: the HoF sector layout for R/S. It follows pokeemerald/pokefirered,
  which both use sectors 28-29.

## 00:50 UTC: memory, box Pokémon details, levels and genders
- PC still offline (checked twice).
- Memory: sections are now copied straight into their blocks; the 56 KB staging copy is gone.
  The program and its assets may now use 0x02010000-0x0201FFFF (64 KB, was 48 KB).
  The save sits above that, and all buffers are cleared before reading.
- Box Pokémon details:
  - In a box, the D-pad moves a cursor over the 30 places, L/R changes box, A opens the
    same two summary pages as the party, and B returns to the box.
- Levels and genders:
  - New asset "baseinfo": each species' growth rate and gender ratio, found in the
    owner's ROM's base stats table by Bulbasaur's entry and checked against Charmander's.
  - Box Pokémon now show their level, worked out from experience with the game's six
    curves (pokeemerald experience_tables.h).
  - Party and summary pages show ♂/♀ from the personality value and the species' ratio.
  - Checked: Treecko 219 exp gives Lv6 and Jirachi 156 exp gives Lv5, both matching the
    party's stored levels. Treecko PID ..53 is male, as it should be.
- Box list layout: the selection mark no longer runs into the first column's counts.
- Payload 27.7 KB.
- Unverified until the PC is back: the base-stats search on real ROMs.

## 01:55 UTC: Pokédex, clock guard, README
- PC still offline (checked twice).
- Pokédex page:
  - All 386 National numbers, 18 per screen, with a Poké Ball for owned and a grey ring for
    seen.
  - Names come from the National-to-species table found in the owner's ROM (by 1..251 in order
    and Treecko as 252).
  - Up/down scrolls; A jumps 90.
  - Checked on Arthur's real save: Treecko owned, Torchic seen, Jirachi owned (385).
- "baseinfo" is now 4 bytes per species: growth rate, gender ratio, National number.
- Clock setter on a FireRed/LeafGreen cartridge now says there is no clock and changes nothing.
  Before, it would have shown nonsense and written to a chip that isn't there.
- README rewritten for all five games and every page.
- Payload 29.0 KB.

## 02:58 UTC: the Feebas map
- PC still offline (checked twice).
- The Feebas page now draws Route 119 on its side (north/Fortree on the left, 1.5 px a tile) with
  the six Feebas tiles marked in gold.
- New asset "route119" (1402 bytes: width, height, 2 bits a tile for land / fishing spot / other
  water). berry_tools.find_route119 finds it in the owner's R/S/E ROM:
  - It looks for a layout of 40×140 tiles.
  - It follows the pointers to the blocks and to both tilesets' metatile attributes.
  - It sorts each tile with the surfable behaviours from pokeemerald.
  - It accepts the layout only if the three sections hold exactly 131, 167 and 149 fishing
    spots, the numbers the game's spot numbering assumes. A wrong match therefore can't slip
    through.
- Test: a fake ROM built from pret's map.bin and the General/Fortree attribute files, plus a
  decoy layout with the wrong blocks. Only the real layout is accepted, and the counts match
  (bttest/fake_rom_r119.py).
- On the GBA, spots are numbered left to right and top to bottom within each section, as
  GetFeebasFishingSpotId does.
- Unverified until the PC is back: the search on the real ROMs, and whether R/S's Route 119
  matches Emerald's. The 131/167/149 check will reject a different layout rather than mislabel.
- Payload 29.6 KB.

## 04:00 UTC: Secret Bases, integration patch, morning tests
- PC still offline (checked twice).
- Secret Bases page (R/S/E):
  - Your base's kind (red/brown/blue/yellow cave, tree, shrub), spot number and decoration count.
  - The friends' bases from mixing records, with the owner's name in gender colour, the kind of
    base, and × for registered ones.
  - Tested on the synthetic R/S and E saves; Arthur's save shows "none made yet".
- berry_tools.main() now takes argv. INTEGRATION.md gives the patch to wire `duo_events.py inspect` and
  `duo_events.py clock`: a few lines at the top of main() plus two help entries, kept small so they
  apply to the current file. The cloud copy of duo_events.py is from 22 Nov, so the patch has not
  been applied anywhere.
- MORNING.md: the hardware checks for Fred. First the assets line on the PC, then the read-only
  inspector on each cartridge, with what to compare; the clock setter only when he chooses.
- README gains the Secret Bases page. Payload 30.3 KB.

## 05:05 UTC: damaged and unusual saves
- PC still offline (checked twice).
- Edge cases and fuzzing (bttest/edge.py). All runs pressed every key across every page for about 380
  frames with no CPU fault, no hang and 0 flash writes. The inputs:
  - blank flash;
  - a Japanese code (BPEJ);
  - an unknown game code;
  - a save with one damaged section;
  - six saves (E, R/S, FR) with half of every sector's bytes randomised and the checksums made
    valid again.
- Pokémon whose own checksum fails now show as "BAD EGG", as the games do: in the party list (with
  "(data damaged)"), in the box view, and on the summary.
- A save with damaged sections says so on the TRAINER page ("save damaged: 13/14 sections ok").
- The "not a game this reads" message no longer runs off its window.
- Payload 30.5 KB.

## 06:12 UTC: Pokéblocks
- PC still offline (checked twice).
- Pokéblocks page (R/S/E):
  - The case's count out of 40.
  - Up to 14 blocks by colour (Gold in gold), level (the strongest flavour) and feel.
  - The Berry Blender's record speeds for 2, 3 and 4 players.
  - The case holds 40 entries at an 8-byte stride (pret's offsets: pokeblocks at 0x7F8 R/S /
    0x848 E, records at 0x96C / 0x9BC).
- README gains the page. Payload 31.3 KB.

## 07:15 UTC: wrap-up
- PC still offline (checked twice). The overnight check-ins stop here.
- edge.py rerun: 10 of 10 runs clean (no fault, no hang, 0 flash writes).
- Contact sheet of the pages (berry_tools_all_pages.png):
  - synthetic Emerald (first 14 of its 15 pages);
  - Fred's real Ruby save (first 13 of 14);
  - synthetic FireRed (all 9).
  Some tiles were captured mid-redraw, which is a quirk of the emulator's timing.
- Ready: the explorer for R/S/E/FR/LG and the clock setter. Next steps are in MORNING.md and
  INTEGRATION.md.
- Still to verify on the PC and hardware:
  - the asset searches in the real ROMs (font, names, baseinfo, Route 119);
  - the Berry Fix loader from the real ROM;
  - R/S Hall of Fame sectors 28-29;
  - Route 119 on R/S (the 131/167/149 check guards against a mismatch);
  - the FR/LG item table count (375).
