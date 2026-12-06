# The Pokémon Centre lobby

A small program of our own for a GBA with **no cartridge**. The DUO sends it over the link cable (multiboot), and the GBA wakes up inside a Pokémon Centre it can't leave: the doors are sealed. There's a nurse and the Cable Club, with all three of its rooms: the **Trade Center**, the **Record Corner** and the **Colosseum**, each played with **English Ruby or Sapphire** on the other GBA, over the same cable.

It comes in two looks:

- **The real Pokémon Centre** (`--graphics-from RUBY.gba`): the build reads Oldale's Pokémon Centre, its upstairs Cable Club, and the people (you as Brendan or May, the nurse, the visitors, the three Cable Club attendants) from **your own** Ruby or Sapphire ROM. You walk upstairs as in the game: the left attendant is the Colosseum, the middle one the Trade Center, the right one the Record Corner. Those pictures go only into the program you build, which stays on your PC.
- **The lobby's own drawings** (without `--graphics-from`): one room drawn for this project, shown below.

With the real look, the text is the game's too: its font (each letter as wide as the game draws it, with its shadow), the field's dialogue frame and the menus' frame, read from your ROM like the rest.

![The lobby: the welcome, the sealed doors, choosing what to offer, and waiting for the other GBA](images/lobby.png)

- **Your team** is chosen when you build the program: one to six `.pk3` files, baked in. A Pokémon traded in stays until the GBA is switched off. Nothing is saved, because there is no cartridge to save to.
- **The nurse** heals the team (HP and status).
- **START** opens a menu: your POKéMON (each with its icon; choose one for its SUMMARY, or to SWITCH places) and what's in the PC.
- **The summary** has the game's three pages: INFO (the Pokémon's picture, its trainer and ID, item, nature and ability), SKILLS (its stats and experience) and MOVES (with their PP). The pictures of the Pokémon you build it with come from your ROM; one traded in shows its icon.
- **The PC** (in the corner downstairs) holds up to 30 more Pokémon that you choose when you build it (`--box`): WITHDRAW and DEPOSIT, so you can bring more than six to swap between trades. Like the team, the boxes last until the GBA is switched off. The visitors chat.
- **The Record Corner** (the right-hand attendant upstairs; in the lobby's own room, the clerk asks which room): mix records with the other GBA. You bring the Secret Bases you build it with (`--base FILE.sb3`, up to 20), and the lobby tells you whose base you saw. Nothing else in the other game changes: its own TV shows, news and so on go back to it as they were.
- **The Colosseum** (the left-hand attendant upstairs; in the lobby's own room, the clerk asks which room): a single or double battle against the other GBA, chosen there. The lobby heals a copy of your team for the battle and shows it as the game does in words and pictures, more simply drawn: each side's Pokémon with its icon, name, level and HP bar (your own with its HP in numbers), and the game's own battle messages ("Foe SCEPTILE used LEAF BLADE!", "It's super effective!"). You choose FIGHT or POKéMON, the move (with its PP), which foe in a double battle, and who goes in when one faints. At the end it tells you whether you won.
- **The Trade Center's clerk** asks which Pokémon you'll offer, then waits for the other GBA. On the other GBA, talk to the Trade Center's attendant as usual. When the other player offers a Pokémon, the lobby shows both and asks **Trade? A: yes, B: no**. One trade a visit; talk to the clerk again for another.
- **The doors** at the bottom won't let you out.

What's committed is only this project's own: the drawings ([`lobby_assets.py`](../firmware/programs/lobby_assets.py)), the font (rendered from DejaVu Sans Mono, free to embed), and, for the real look, **where** pret's source puts the two maps, the people's pictures and their palettes in each English Ruby and Sapphire (v1.0 to v1.2; [`lobby_pack.py`](../firmware/programs/lobby_pack.py)). The pictures themselves are read from your ROM when you build. So is Nintendo's logo, which every multiboot program's header must carry. The built `.mb` stays on your PC (it's in `.gitignore`).

## Build and send

```
python lobby.py --pk3 A.pk3 B.pk3 C.pk3 --logo-from RUBY.gba --graphics-from RUBY.gba [--player may] [--base MINE.sb3] [--box D.pk3 E.pk3 ...]
python duo_events.py multiboot lobby.mb --send
```

(`--send` on the first command does both.) It needs LLVM (clang, ld.lld), as the toolkit's other GBA programs do. With the real Pokémon Centre and everything above the program is about 200 KB (the rooms' tiles, the 411 icons and the game's names and battle text are most of it); with the lobby's own drawings, about 81 KB. Either is inside the 256 KB a multiboot program may be, with room left for what it needs while it runs.

## On hardware

1. Back up the other cartridge's save first (`python maxduo_saves.py --gba-save`): a trade changes it, as any trade does.
2. Link cable: the DUO's GBA on the **purple** end, a GBA with **no cartridge** on the other.
3. Switch the empty GBA on (it shows the Nintendo logo and waits), then run the commands above. The lobby appears.
4. On the DUO's GBA, start Ruby or Sapphire from the DUO's menu (no codes needed). The same cable now joins the two GBAs.
5. In the lobby, go upstairs (with the real look) and talk to the attendant for the room you want. In Ruby, go to a Pokémon Centre's upstairs Cable Club, talk to the same attendant there (left: Colosseum, middle: Trade Center, right: Record Corner) and save when it asks. For the Colosseum, Ruby asks SINGLE or DOUBLE; then walk to your place at the table, as usual.

Either GBA can be on either end of the cable: the lobby plays whichever side it's given.

## How it works

The lobby is [`lobby.c`](../firmware/programs/lobby.c), with the trade link engine from [`trade.c`](../firmware/programs/trade.c). That's the same code that plays the trade partner from the DUO's GBA (docs/TRADE.md), tested on hardware there. Built with `-DLOBBY`, the engine changes in three ways:

- the team is baked into the program, not loaded from the PC;
- there's one trade per visit;
- the yes or no comes from the player.

What it says on the wire is unchanged. Built without `-DLOBBY`, `trade.c` gives exactly the same bytes as before, which we checked. Between visits, the engine's variables are put back as they were built, and the team as it is now ([`lobby.ld`](../firmware/programs/lobby.ld): `__snap_start`..`__snap_end`).

The rooms and people are a "pack" appended after the program: palettes, tiles, the people's pictures, and per map its three background layers, which cells are solid, counters or the sealed doors, who stands where and does what, and the stairs. From a ROM, the build follows the two map headers to their layouts, tilesets (unpacking the LZ77-packed tiles), metatiles and object events, and draws each metatile into the game's three layers by its layer type, as `field_camera.c` does. Your character and the walking frames come from the game's object graphics table. The program shows whichever pack it's given.

The Record Corner is [`mix.c`](../firmware/programs/mix.c), the program that plays the other player in the Record Corner from the DUO's GBA (docs/RECORD_MIXING.md), built with `-DLOBBY` as its own object file: the record baked in, no PC, and a loop that touches the screen only between link sessions (nothing needs the player once linked: our side walks itself to its seat). The normal build of `mix.c` is byte-identical.

The Colosseum is [`colosseum.c`](../firmware/programs/colosseum.c), the DUO's own Colosseum player (docs/BATTLE.md), built with `-DLOBBY` as a third object file. As in every Gen 3 link battle, the game on the master end runs the battle and sends each battler's commands; the lobby always takes the other part (its handshake says so), so Ruby does the battle's arithmetic and the lobby only has to show it and answer for its own Pokémon. In the serial interrupt, the engine hands the lobby a copy of each command worth showing (who's sent out, HP changes, faints, messages), and the lobby's loop draws them one at a time. The messages are the game's own: the build copies Ruby's battle text table (from string 12 on) and the type names into the pack, and the lobby fills in the placeholders (the attacker's name, the move, the ability, "Foe " for theirs) from what each message block carries. When the lobby is the master end of the cable, a timer interrupt every 13 lines starts its transfers, so drawing never holds the link up. The normal build of `colosseum.c` is byte-identical.

The menus read each Pokémon's own data, as the game keeps it: the four encrypted parts unscrambled (personality XOR trainer ID, in the order personality mod 24 gives), and the party's plain stats. With `--graphics-from`, the build also brings the species, move, item, ability and nature names, each species' abilities, each move's PP, every species' icon, and the front pictures of the Pokémon you bring. The 411 icons are packed with DEFLATE in chunks of 16 (52 KB instead of 206; [`inflate.c`](../firmware/programs/inflate.c) unpacks one when it's needed, into memory above the program), and the pictures stay in the game's own LZ77, which the GBA's BIOS unpacks.

The text is drawn as the game draws it: a canvas of tiles that each letter is painted into, at its own width. Because painting text takes longer than the gap between two link transfers, the lobby answers the link in the serial interrupt (a small ARM handler in [`lobby_crt0.s`](../firmware/programs/lobby_crt0.s) that switches to the main stack), and does the rest of `trade.c`'s work in its loop with interrupts off, so the two never meet halfway through.

The program runs from `0x02000000`, where the BIOS puts a multiboot program. Started from a cartridge slot instead (an emulator, a flash cart, or the Virtual DUO's slot), it first copies itself there.

## Tested

On the Virtual DUO with English Ruby (a copy of a real save, kept in memory only), using [`virtual/rehearsals/lobby.py`](../virtual/rehearsals/lobby.py):

| Run | Result |
|---|---|
| The lobby as the slave (Ruby on the master end) | Linked, seated, swapped teams, the lobby asked; **A**: traded (Pikachu for Sceptile), both games left the room, link closed |
| The lobby as the master | The same, from the other end |
| Three visits in one sitting: yes, no, yes | Traded; then "The trade has been canceled." in Ruby and nothing changed; then traded back. The link closed cleanly after each visit |
| The real look, read from Ruby v1.1 | Round the visitors, up the stairs, to the middle attendant; the same three visits (yes, no, yes) as the slave, and a trade as the master: all passed |
| The game's font and frames (both looks), the link answered in the interrupt | A trade and a "no" as the slave with each look, and a trade as the master: passed |
| The Record Corner, with the WILLOW sample base (both looks; the lobby as slave and as master) | All 24 rounds each way, no bad checksums, the link closed, and WILLOW's base filed in Ruby's Secret Bases. (Ruby keeps bases it receives only once it has Secret Power, so the rehearsal gives the save, in memory, that flag first) |
| START menu, party with icons, the three summary pages, the PC (withdraw, deposit, switch) | Drawn and working in the Virtual DUO; a trade, a "no" and the Record Corner rehearsed again afterwards, and a trade with the lobby's own look as the master |
| The Colosseum (the real look): a single battle and a double battle, with the lobby as slave and as master | All four played to the end: the lobby chose FIGHT, moves, a foe in the double battle and the next Pokémon after each faint, from its own menus; Ruby's Lv 50 team won each time ("You lost the battle..."), no bad checksums, the link closed. Before the timer, the lobby as master lost the link while it drew; with it, both master runs passed |
| The Colosseum (the lobby's own look) | A single battle as the slave: passed (with the lobby's own look the battle text is only the lobby's own lines, since the game's text comes from the ROM) |
| After the Colosseum's changes | A trade and a "no" as the slave, a trade as the master, and the Record Corner: passed again |
| The real look from Sapphire v1.1, as May | The rooms and May drawn and walking; not traded (the same program and pack format) |

Not yet run: the lobby on real hardware, and the send through the GBA BIOS in simulation (`duo_events.py multiboot` accepts the file's header; the lobby itself was started from a cartridge slot in these runs). It's on [the hardware queue](HARDWARE_QUEUE.md).
