# The GameCube discs' Jirachi (and the Berry Fix) without a GameCube

This page goes from "I have these discs and cartridges" to "the Jirachi is on my Ruby", using the
Action Replay MAX DUO as the sending GBA. The research behind it is in
[GAMECUBE_MULTIBOOT.md](GAMECUBE_MULTIBOOT.md).

## What you can get

| Gift | Comes from (your own copy) | For |
|---|---|---|
| Jirachi, OT WISHMKR, ID 20043 | Pokémon Colosseum Bonus Disc (USA) | North American Ruby or Sapphire |
| Jirachi, OT METEOR (an unused 2003 version) | the same disc | North American Ruby or Sapphire |
| ジラーチ, OT ネガイボシ (Negaiboshi, unused) | the same disc | Japanese Ruby or Sapphire |
| Jirachi, OT CHANNEL | Pokémon Channel (Europe) | Ruby or Sapphire |
| The Berry Program fix | any Emerald, FireRed or LeafGreen, in that cartridge's language | Ruby or Sapphire of the same language (early revisions) |

Each is the disc's or cartridge's own program, run on the GBA. The game's own code checks your save,
writes the gift and saves, exactly as with a GameCube. The only changes are what is needed to run without
the GameCube: four bytes for the Bonus Disc programs, and a small stand-in for the GameCube's part for
Channel. Nothing from Nintendo is in this repository: the tools make the files from your copies, and the
files stay on your PC.

## You need

- The DUO with this project's firmware, the PC tools working (see the main README's quick start), and a
  GBA link cable with **the DUO's GBA on the purple (master) end**.
- A second GBA with the Ruby or Sapphire cartridge.
- Your disc images (`.ciso`) and/or cartridge dumps (`.gba`) in a folder, by default `roms/` beside the
  tools.
- For a Jirachi: a save that has the Pokédex, at most five Pokémon in the party, and hasn't received
  a GameCube Jirachi before. **One per cartridge, from any disc:** the game keeps one "Jirachi received"
  flag, and Channel's and the Bonus Disc's programs both check it and set it (seen on hardware, 23 November). The game refuses otherwise ("You don't have a POKéDEX", "Your party is full", "You
  already have been given JIRACHI").

## Steps

1. See what your copies give:

       python duo_events.py gifts

   This makes every gift into `extracted/ready/` (read only on your files; nothing is sent) and
   numbers them.
2. Back up the save of the cartridge that will receive. Put it in the DUO's slot with both GBAs off,
   then:

       python maxduo_saves.py --gba-save

3. Put the cartridge back in the second GBA, still switched off. Connect the cable, with the DUO's GBA on
   the purple end.
4. Send, by number or by part of the name:

       python duo_events.py gifts wishmkr --send

5. When the tool says **Ready**, switch the second GBA on **holding START and SELECT** until the
   Nintendo logo has gone. The program arrives during the logo and starts after it.
6. Watch the second GBA's screen. The program sends itself over the cable in 3 to 25 seconds, depending
   on the gift. Then:
   - **Jirachi:** the program checks the save and writes the Jirachi. The tool will usually end with
     "the transfer started but didn't finish". That is expected: these programs were written for a
     GameCube and never answer the sender's last check.
   - **Berry Fix:** the tool says "Done", and the GBA says whether the fix was needed.
7. Switch off, and back up again to keep the result.

## Good to know

- **What has been tested:** every gift has been sent end to end in simulation, from the DUO's real
  sending program to an emulated GBA running the real GBA BIOS, with real saves (all results are in
  GAMECUBE_MULTIBOOT.md). On hardware, the WISHMKR program boots and runs, and has given both of its
  refusals.
- **Your Jirachi is predictable:** the WISHMKR and METEOR Jirachi come from a seed taken from your save,
  so the same save always gives the same Jirachi. `python tools/gcdisc/wishmaker_check.py SAVE.sav` checks
  one.
- **The Berry Fix changes the cartridge's clock** if it reads 2000 or 2001, and may reset the Pacifidlog
  TM day. That is its purpose, but treat it as a write to the cartridge.
- **Channel's Jirachi can also be traded:** `make_gifts.py` also writes its `.pk3`, so
  `python duo_events.py trade --pk3 "extracted/ready/CHANNEL Jirachi (English, seed 0x2dd9e1b).pk3"`
  works too (Cable Club).

## If something goes wrong

| What you see | What it means / what to do |
|---|---|
| "The DUO's GBA isn't on the cable's master end (the purple plug): swap the ends." | The cable is the wrong way round. Swap its ends and try again |
| The second GBA starts its game normally | START and SELECT weren't held while the logo showed, or it was already on. Switch it off, wait for **Ready**, switch on holding both |
| "The transfer started but didn't finish" | For the Jirachi programs, this is normal: look at the second GBA's screen for the result. For the Berry Fix, switch the second GBA off and on, and send again |
| "You don't have a POKéDEX" | The save hasn't reached Professor Birch's Pokédex yet. Play on a little and save |
| "Your party is full" | Leave a party slot free (at most five Pokémon) and save |
| "You already have been given JIRACHI as a gift" | This cartridge has already received a GameCube Jirachi (from any of these discs). The game keeps a note in the save, even if the Jirachi has since been traded or released |
| "セーブデータがみつかりません" (Negaiboshi) | No Japanese save on the cartridge |
| "Unable to update the Berry Program" | The cartridge isn't a Ruby/Sapphire this Berry Fix knows (check the language), or the second GBA had no cartridge in |
| The tool waits a long time at "sending the program" | Normal for the bigger gifts (about 23 s for Channel's). During the send the DUO can't answer the PC |
| "The Action Replay stopped answering" | Check the DUO's batteries and that USB SERVER MODE is still showing. Then start again from step 4 (nothing on the cartridge has changed unless the second GBA showed a result) |
