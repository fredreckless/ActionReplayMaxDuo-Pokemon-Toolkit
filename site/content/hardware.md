---
title: The MAX DUO
section: Getting started
order: 4
summary: Inside Datel's Action Replay MAX DUO - the board, the chips and how the GBA and the PC talk.
---
The MAX DUO plugs into a GBA's cartridge slot, takes your GBA (or DS) game in its own slot, and talks to a
PC over USB. Datel sold it for DS saves; for the GBA it only ever offered cheat codes.

<div class="shots">
<figure><img src="media/board-front.jpg" alt="The MAX DUO's circuit board, front, with its chips labelled in the text" loading="lazy"><figcaption>The board, front</figcaption></figure>
<figure><img src="media/board-back.jpg" alt="The MAX DUO's circuit board, back" loading="lazy"><figcaption>The board, back</figcaption></figure>
<figure><img src="media/usb-chip-under-slot.jpg" alt="The USB controller chip, under the cartridge slot" loading="lazy"><figcaption>The USB chip, under the slot</figcaption></figure>
</div>

## How the parts fit

- **The GBA's CPU runs the DUO's firmware** from the DUO's flash. That is where all the toolkit's GBA code
  runs, and where its link-feature programs are loaded into RAM.
- **A mapping register** swaps your game into the GBA's address space and back. Reading a save is: swap
  the game in, read the game's header (the *wake read*), read the save, swap back.
- **A USB controller** connects to the GBA through a single byte-wide channel. Every transfer strictly
  takes turns - a rule found the hard way ([history](history.html)).
- **The GBA's link port** is free for the link features: the second GBA, a Wireless Adapter, or a
  GameCube cable plug in there.

Full detail, chip by chip: [docs/HARDWARE.md](https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/docs/HARDWARE.md).

{{photo-wanted:the DUO in a GBA, connected to a second GBA by the MGB-010 cable, with the PC tool running}}
