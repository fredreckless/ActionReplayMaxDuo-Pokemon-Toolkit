---
title: GameCube gifts without a GameCube
section: Features
order: 80
status: proven
summary: The Colosseum Bonus Disc's and Pokémon Channel's Jirachi, and the Berry Program fix, made from your own discs and sent by the DUO.
---
Some Gen 3 gifts came from a GameCube disc, which sent a small program to the GBA over the GameCube
cable. The toolkit makes those programs from **your own** disc images and cartridges and the DUO sends
them to the GBA as multiboot programs. The game's own code checks the save, writes the gift and saves,
exactly as with a GameCube.

| Gift | From (your copy) | For |
|---|---|---|
| Jirachi, OT WISHMKR, ID 20043 | Pokémon Colosseum Bonus Disc (USA) | North American Ruby/Sapphire |
| Jirachi, OT METEOR (an unused 2003 version) | the same disc | North American Ruby/Sapphire |
| ジラーチ, OT ネガイボシ (unused) | the same disc | Japanese Ruby/Sapphire |
| Jirachi, OT CHANNEL | Pokémon Channel (Europe) | Ruby/Sapphire |
| the Berry Program fix | any Emerald, FireRed or LeafGreen | Ruby/Sapphire of the same language (early revisions) |

## Tutorial

<ol class="steps">
<li>Put your disc images (<code>.ciso</code>) and cartridge dumps (<code>.gba</code>) in <code>roms\</code>. Back up the Ruby/Sapphire save.</li>
<li><code>python duo_events.py gifts</code> lists what your copies give.</li>
<li>A GBA link cable with <strong>the DUO's GBA on the purple (master) end</strong>; the Ruby or Sapphire in the second GBA, off.</li>
<li><code>python duo_events.py gifts wishmkr --send</code>, then switch the game's GBA on holding START+SELECT.</li>
<li>The game says whether it can take it ("Your party is full", "You already have been given JIRACHI"), writes the gift and saves.</li>
</ol>

**One Jirachi per cartridge, from any disc:** the game keeps one "Jirachi received" flag that Channel's and
the Bonus Disc's programs both check and set (seen on hardware, 23 November).

## The only changes

Each is the disc's or cartridge's own program. The only changes are what's needed without a GameCube:
four bytes for the Bonus Disc programs, a small stand-in for the GameCube's part for Channel, and an entry
fix where a program was made for the GameCube's loader. Nothing of Nintendo's is in the repository; the
files are made on your PC and stay there. Hashes to check your own extraction:
{{gh:docs/MULTIBOOT_CATALOGUE.md|the multiboot catalogue}}.

How the discs send them, and what else is on them: [the GameCube side](gamecube-side.html),
{{gh:docs/GAMECUBE_MULTIBOOT.md|docs/GAMECUBE_MULTIBOOT.md}}.
