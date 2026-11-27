---
title: FAQ
section: Help
order: 1
summary: Common questions - Datel's software, which games, languages, emulators, safety, the GameCube.
---
**Does this need Datel's software or drivers?** No. The PC talks to the DUO through Windows' WinUSB driver
(set up once with Zadig). You need Datel's 1.06 *update file* only to build the firmware from it.

**Which games?** Pokémon Ruby, Sapphire, Emerald, FireRed and LeafGreen, in every language. Save backups
work with GBA games with a Flash or SRAM save (the type is read from the game's own save library). [Compatibility](compatibility.html) shows
each feature against each game.

**Is my save safe?** The backup tool only reads. For events, the *game* saves what it receives, as it would
at a real distribution - so back up first. [Is it safe?](safety.html)

**Where do I get event files?** None are included. [Project Pokémon's EventsGallery](https://github.com/projectpokemon/EventsGallery)
has every Gen 3 distribution: `.wc3`, `.me3`, `.pk3`, e-Card `.raw` and more.

**Does it work with an emulator instead of a GBA?** The tools drive real hardware. For rehearsing, the
project has the Virtual DUO - an emulated DUO in mGBA (Linux/WSL2) - and backups open in any emulator.

**Why does Mystery Gift need a Game Boy Color cable?** The DUO plays a Wireless Adapter, which uses a
cross-wired link; GBA cables aren't cross-wired. Mystery Event, trades and the rest need a GBA cable for
its SD line. [Which cable](getting-started.html#which-cable-for-which-feature).

**Can the DUO be a GameCube?** Not as it stands: on the GameCube cable the GameCube always speaks first, and
the GBA's link port can only answer in hardware. The GameCube's side is recreated in the emulator, and a
timed-code probe is planned. [The GameCube side](gamecube-side.html).

**Can I use real Wireless Adapters?** Yes - [over the air](wireless-adapter.html) - but the DUO's GBA needs
a GBA SP or a Game Boy Player so the DUO and the adapter don't collide.

**Is it affiliated with Datel or Nintendo?** No. Nothing of theirs is in the repository or on this site;
the tools work with your own files.

**Who made it?** fredreckless, working with Claude (Anthropic), with thanks to Parasyte (Kodewerx),
kirschju's gameshark-gba-tooling, GBATEK, pret, mGBA and others ({{gh:README.md|credits}}).
