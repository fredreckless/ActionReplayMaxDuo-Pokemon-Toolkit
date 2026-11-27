---
title: What you need
section: Getting started
order: 1
summary: The DUO, two GBAs, the right cable for each feature, a Windows PC and your own files.
---
## The short list

| You need | For | Notes |
|---|---|---|
| **Action Replay MAX DUO** | everything | the silver GBA/DS model, USB ID `05FD:DAAE`, with its USB cable |
| **A Game Boy Advance** for the DUO | everything | the DUO sits in its cartridge slot; this GBA runs the toolkit's firmware |
| **A second GBA** with your game | every link feature | the game runs here, exactly as it would with a friend |
| **A Windows 10 or 11 PC** | everything | with [Python 3.10 or newer](https://www.python.org/downloads/) ("Add Python to PATH") |
| **Datel's 1.06 firmware update file** | installing the firmware | from Datel's support page; never included here (CRC-32 `1767E827`) |
| **Your own event files** | gifts and events | `.wc3`, `.me3`, `.pk3`... e.g. [Project Pokémon's EventsGallery](https://github.com/projectpokemon/EventsGallery) |

Save backups need only the DUO and one GBA. Everything else uses a second GBA and a cable.

## Which cable for which feature

The cable matters: the features use different link modes.

| Feature | Cable | Why |
|---|---|---|
| [Mystery Gift (cable route)](mystery-gift.html), [Union Room](union-room.html), [friend gift](friend-gift.html) | a **Game Boy / Game Boy Color** cable that fits the GBA, e.g. Nintendo **MGB-010** | the DUO plays the Wireless Adapter, which needs a cross-wired cable; GBA cables aren't |
| [Mystery Event](mystery-event.html), [trades](trade.html), [Record Mixing](record-mixing.html), [battles](battles.html), [Blender](berry-blender.html), [Contest](contest.html), [multiboot gifts](gamecube-gifts.html) | a **GBA link cable** | these need the SD line, which Game Boy cables lack |
| [Over the air](wireless-adapter.html) | **two GBA Wireless Adapters**, no cable | one adapter goes in the DUO's GBA link port; that needs a GBA SP or a Game Boy Player, because on an original GBA the DUO and the adapter collide |

On Nintendo's GBA cable the small purple plug makes its GBA the link's master. Each page says which
end goes where when it matters, and the tool tells you if the ends are the wrong way round.

## Next

1. [Install the tools](install.html)
2. [Install the firmware](firmware.html)
3. [Back up a save](save-backup.html) - the first thing to do, and before every event
