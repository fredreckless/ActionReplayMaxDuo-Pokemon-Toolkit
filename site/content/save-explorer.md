---
title: Save explorer and clock setter
section: Features
order: 84
status: proven
summary: Two GBA programs sent by the DUO: a read-only explorer of everything in a save, and a clock setter for Ruby, Sapphire and Emerald.
---
Two small GBA programs for an English or European Ruby, Sapphire, Emerald, FireRed or LeafGreen. The DUO
sends them over the link cable inside **your own Berry Fix**: its loader answers the cable's handshake,
then unpacks our program in place of the original. They use the games' own font and names, taken from your
ROMs when the program is built.

## The save explorer (reads only)

```
python duo_events.py inspect --send
```

Then switch the cartridge's GBA on holding START+SELECT. L/R turn the pages; A opens details.

| Page | Shows |
|---|---|
| **Trainer** | name, gender, IDs, game, play time, money and coins, Pokédex, badges, Champion |
| **Party** | each Pokémon: level, nature, ability, HP, moves with PP, IVs, EVs, OT, where met; then held item, friendship, experience, ball, ribbons, language, Pokérus, PID |
| **Pokédex** | every National number, seen/owned |
| **Bag** | every pocket, and the PC's items |
| **Clock** (R/S/E) | the cartridge clock and its chip state, the game's own time, berry growth, the Berry glitch, the Shoal Cave tide |
| **Records** | steps, battles, catches, eggs, trades, Hall of Fame entries, link battles |
| **PC boxes** | totals, shinies, eggs; open any box and any Pokémon |
| **Day Care & world** | the Day Care and its egg, the roaming legendary, mass outbreaks, Mirage Island today |
| **Feebas** (R/S/E) | the six Route 119 spots for the current Dewford trend, on a map of the route |
| **Berry trees**, **Pokéblocks**, **Secret Bases** (R/S/E) | what's planted and when it's ripe; the case; your base and your friends' |
| **Hall of Fame**, **Battle Frontier** (E) | every team; Battle Points, streaks, symbols |
| **Events** | Champion, National Pokédex, the GameCube Jirachi, tickets, Sevii Islands, the save number and checksums |

**Proven on hardware, 26 November.** {{photo-wanted:a photo of the save explorer on a real GBA}}

## The clock setter (Ruby, Sapphire, Emerald)

```
python duo_events.py clock --send                         (offers this PC's time)
python duo_events.py clock --set "2026-12-25 09:00" --send
```

It shows the clock as it is and the new time ticking. Up/down moves a minute, left/right an hour. **A
writes the clock chip** (24-hour mode, power-loss flag cleared) and reads it back; B leaves it alone. The
save is never touched. The game's time is the clock minus an offset kept in the save, so moving the clock
moves the game's day - useful after a dead battery has been replaced.

<div class="note"><strong>On hardware (26 November)</strong> the setter ran, but the cartridge's clock chip
didn't answer at all - every byte read back as 0x65, the read command itself - because its battery was
flat. The chip on these cartridges stops when the CR1616 cell dies, even with the GBA on. The setter now
says "not answering: battery flat?" and checks the write. A new battery (the save is in flash and survives)
fixes it.</div>

## Every page

Screenshots from the emulator (the toolkit's GBA test harness), on a **synthetic** Emerald save made for the
tests - no real trainer's data. The built-in font is used here; with your ROMs the explorer uses the games'
own font.

<div class="shots"><figure><img src="media/explorer/trainer.png" alt="The save explorer's Trainer page" loading="lazy" width="480" height="320"><figcaption>Trainer</figcaption></figure><figure><img src="media/explorer/party.png" alt="The save explorer's Party page" loading="lazy" width="480" height="320"><figcaption>Party</figcaption></figure><figure><img src="media/explorer/summary.png" alt="The save explorer's A Pokémon's summary page" loading="lazy" width="480" height="320"><figcaption>A Pokémon's summary</figcaption></figure><figure><img src="media/explorer/summary2.png" alt="The save explorer's ...and its details page" loading="lazy" width="480" height="320"><figcaption>...and its details</figcaption></figure><figure><img src="media/explorer/pokedex.png" alt="The save explorer's Pokédex page" loading="lazy" width="480" height="320"><figcaption>Pokédex</figcaption></figure><figure><img src="media/explorer/bag.png" alt="The save explorer's Bag page" loading="lazy" width="480" height="320"><figcaption>Bag</figcaption></figure><figure><img src="media/explorer/clock.png" alt="The save explorer's Clock page" loading="lazy" width="480" height="320"><figcaption>Clock</figcaption></figure><figure><img src="media/explorer/records.png" alt="The save explorer's Records page" loading="lazy" width="480" height="320"><figcaption>Records</figcaption></figure><figure><img src="media/explorer/boxes.png" alt="The save explorer's PC boxes page" loading="lazy" width="480" height="320"><figcaption>PC boxes</figcaption></figure><figure><img src="media/explorer/daycare.png" alt="The save explorer's Day Care & world page" loading="lazy" width="480" height="320"><figcaption>Day Care & world</figcaption></figure><figure><img src="media/explorer/feebas.png" alt="The save explorer's Feebas tiles page" loading="lazy" width="480" height="320"><figcaption>Feebas tiles</figcaption></figure><figure><img src="media/explorer/berries.png" alt="The save explorer's Berry trees page" loading="lazy" width="480" height="320"><figcaption>Berry trees</figcaption></figure><figure><img src="media/explorer/pokeblocks.png" alt="The save explorer's Pokéblocks page" loading="lazy" width="480" height="320"><figcaption>Pokéblocks</figcaption></figure><figure><img src="media/explorer/bases.png" alt="The save explorer's Secret Bases page" loading="lazy" width="480" height="320"><figcaption>Secret Bases</figcaption></figure><figure><img src="media/explorer/hof.png" alt="The save explorer's Hall of Fame page" loading="lazy" width="480" height="320"><figcaption>Hall of Fame</figcaption></figure><figure><img src="media/explorer/frontier.png" alt="The save explorer's Battle Frontier page" loading="lazy" width="480" height="320"><figcaption>Battle Frontier</figcaption></figure><figure><img src="media/explorer/events.png" alt="The save explorer's Events page" loading="lazy" width="480" height="320"><figcaption>Events</figcaption></figure><figure><img src="media/explorer/ruby-trainer.png" alt="The save explorer's Ruby's colours page" loading="lazy" width="480" height="320"><figcaption>Ruby's colours</figcaption></figure><figure><img src="media/explorer/firered-trainer.png" alt="The save explorer's FireRed's colours page" loading="lazy" width="480" height="320"><figcaption>FireRed's colours</figcaption></figure></div>

<div class="shots"><figure><img src="media/explorer/clock-setter.png" alt="The clock setter after setting the clock" loading="lazy" width="480" height="320"><figcaption>The clock setter: set</figcaption></figure><figure><img src="media/explorer/clock-setter-flat-battery.png" alt="The clock setter reporting a clock chip that isn't answering" loading="lazy" width="480" height="320"><figcaption>...and with a flat clock battery, as met on hardware</figcaption></figure></div>

How it's built: {{gh:tools/berrytools/README.md|tools/berrytools/README.md}}.
