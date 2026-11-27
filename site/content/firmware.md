---
title: The firmware
section: Getting started
order: 3
summary: Reckless v4.2 - built on your PC from Datel's own 1.06 update, installed with Datel's own update process.
---
The DUO needs a firmware update before the tools can use it. It is **built on your PC from Datel's own
update file**, so nothing of Datel's is ever in this repository, and it is installed through Datel's own
update process, so you can go back to the official firmware the same way.

## Build it

```
python firmware/build_firmware.py PATH\TO\DATELS_1.06_UPDATE_FILE
```

It checks the input (CRC-32 `1767E827`), says `matches the released v4.1`, and also builds
**`duo_1.06_reckless_v4.2.bin`** (update CRC `DD59ED8A`). The build is reproducible: the same input always
gives the same bytes.

## Install it

Put the DUO in **USB SERVER MODE** from its menu, then:

```
python maxduo_saves.py --update firmware/build/duo_1.06_reckless_v4.2.bin
```

Type `UPDATE` when asked and wait about 30 seconds. **Don't unplug anything while it writes.** Then switch
the GBA off and on. The USB screen now says **RECKLESS V4 - READY**, and System Test shows **V1.06 RM4**.

## What's in it

| Version | Adds |
|---|---|
| v1-v2 | a GBA save read command (it read nothing: see the [wake read](history.html)) |
| v3, v3.1 | fast, compressed, checksummed backups; strict turn-taking on the DUO's internal link |
| v4, v4.1 | restart from the PC, Datel's original look, a known-games list, the cartridge report, byte-wide save checksums |
| **v4.2** | runs this project's programs from the GBA's RAM (CRC-checked; the PC only runs programs built from this repository) - every link feature is one of these programs |

The GBA code is ARM7 Thumb, written into an unused padding area of Datel's image. How the DUO works inside:
[the DUO and its firmware](how-firmware.html).
