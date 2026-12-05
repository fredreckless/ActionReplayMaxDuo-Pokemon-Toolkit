# The Pokémon Centre lobby

A small program of our own for a GBA with **no cartridge**. The DUO sends it over the link cable (multiboot), and the GBA wakes up inside a Pokémon Centre it can't leave: the doors are sealed. There's a nurse, a PC and the Cable Club. The Cable Club's clerk takes you to the **Trade Center**, where you trade with **English Ruby or Sapphire** on the other GBA, over the same cable.

![The lobby: the welcome, the sealed doors, choosing what to offer, and waiting for the other GBA](images/lobby.png)

- **Your team** is chosen when you build the program: one to six `.pk3` files, baked in. A Pokémon traded in stays until the GBA is switched off. Nothing is saved, because there is no cartridge to save to.
- **The nurse** heals the team (HP and status). **The PC** and START show the team.
- **The clerk** asks which Pokémon you'll offer, then waits for the other GBA. On the other GBA, talk to the Trade Center's attendant as usual. When the other player offers a Pokémon, the lobby shows both and asks **Trade? A: yes, B: no**. One trade a visit; talk to the clerk again for another.
- **The doors** at the bottom won't let you out.

All the pictures are this project's own ([`lobby_assets.py`](../firmware/programs/lobby_assets.py)); the font is rendered from DejaVu Sans Mono (free to embed). Nothing from a game is inside the program except Nintendo's logo in its header, which every multiboot program must carry: the build copies it from **your own** ROM file, and the built `.mb` stays on your PC (it's in `.gitignore`).

## Build and send

```
python lobby.py --pk3 A.pk3 B.pk3 C.pk3 --logo-from RUBY.gba
python duo_events.py multiboot lobby.mb --send
```

(`--send` on the first command does both.) It needs LLVM (clang, ld.lld), as the toolkit's other GBA programs do. The program is about 21 KB, so the send takes about the same time as the Bonus Disc's Jirachi program.

## On hardware

1. Back up the other cartridge's save first (`python maxduo_saves.py --gba-save`): a trade changes it, as any trade does.
2. Link cable: the DUO's GBA on the **purple** end, a GBA with **no cartridge** on the other.
3. Switch the empty GBA on (it shows the Nintendo logo and waits), then run the commands above. The lobby appears.
4. On the DUO's GBA, start Ruby or Sapphire from the DUO's menu (no codes needed). The same cable now joins the two GBAs.
5. In the lobby, talk to the clerk and choose a Pokémon. In Ruby, go to a Pokémon Centre's upstairs Cable Club, talk to the **Trade Center** attendant (the middle one) and save when it asks.

Either GBA can be on either end of the cable: the lobby plays whichever side it's given.

## How it works

The lobby is [`lobby.c`](../firmware/programs/lobby.c), with the trade link engine from [`trade.c`](../firmware/programs/trade.c). That's the same code that plays the trade partner from the DUO's GBA (docs/TRADE.md), tested on hardware there. Built with `-DLOBBY`, the engine changes in three ways:

- the team is baked into the program, not loaded from the PC;
- there's one trade per visit;
- the yes or no comes from the player.

What it says on the wire is unchanged. Built without `-DLOBBY`, `trade.c` gives exactly the same bytes as before, which we checked. Between visits, the engine's variables are put back as they were built, and the team as it is now ([`lobby.ld`](../firmware/programs/lobby.ld): `__snap_start`..`__snap_end`).

The program runs from `0x02000000`, where the BIOS puts a multiboot program. Started from a cartridge slot instead (an emulator, a flash cart, or the Virtual DUO's slot), it first copies itself there.

## Tested

On the Virtual DUO with English Ruby (a copy of a real save, kept in memory only), using [`virtual/rehearsals/lobby.py`](../virtual/rehearsals/lobby.py):

| Run | Result |
|---|---|
| The lobby as the slave (Ruby on the master end) | Linked, seated, swapped teams, the lobby asked; **A**: traded (Pikachu for Sceptile), both games left the room, link closed |
| The lobby as the master | The same, from the other end |
| Three visits in one sitting: yes, no, yes | Traded; then "The trade has been canceled." in Ruby and nothing changed; then traded back. The link closed cleanly after each visit |

Not yet run: the lobby on real hardware, and the send through the GBA BIOS in simulation (`duo_events.py multiboot` accepts the file's header; the lobby itself was started from a cartridge slot in these runs). It's on [the hardware queue](HARDWARE_QUEUE.md).
