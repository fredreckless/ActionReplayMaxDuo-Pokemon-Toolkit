---
title: Multiboot sender
section: Features
order: 82
status: proven
summary: The DUO sends a program to a GBA over the link cable, the way Emerald's Berry Fix screen does - up to three GBAs with a hub.
---
A GBA can boot a program straight from the link cable. Emerald and FireRed/LeafGreen use this to send the
**Berry Program fix** to a Ruby or Sapphire GBA. The DUO sends any program the same way: `mbsend.c` is
the games' own multiboot library function for function, driven as the Berry Fix screen drives it, with the
transfer done by the DUO's own GBA BIOS.

```
python duo_events.py multiboot --from-rom EMERALD.gba --send     (the Berry Fix, from your own ROM)
python duo_events.py multiboot YOUR_PROGRAM.mb --send            (your own program)
```

- The DUO's GBA on the purple (master) end. The other GBA has no cartridge, or is switched on holding
  START+SELECT with one in.
- With an AGB-005 hub, up to three GBAs at once: the tool says how many answered.
- The [GameCube gifts](gamecube-gifts.html) and the [save explorer and clock setter](save-explorer.html)
  all travel this way.

Proven on hardware: the Berry Fix, and the Bonus Disc and Channel Jirachi programs. Detail:
{{gh:docs/MULTIBOOT.md|docs/MULTIBOOT.md}}.
