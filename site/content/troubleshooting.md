---
title: Troubleshooting
section: Help
order: 2
summary: What the messages mean and what to try.
---
| Message or problem | Try this |
|---|---|
| "pyusb is missing" | `pip install -r requirements.txt` |
| The DUO isn't found | redo the Zadig step (WinUSB for 05FD DAAE), check the cable and the DUO's switch |
| "The Action Replay stopped answering" | check the batteries, make sure the screen shows USB SERVER MODE, or run `--restart` |
| "The header's checksum doesn't match… reading it again" | harmless: it re-reads. If it keeps happening, clean the cartridge contacts |
| "bank N gave different data twice – not saving it" | nothing was saved or changed. Clean the contacts, reseat the cartridge with the GBA off, try again |
| The game never finds the distributor | `gift --sweep-serial` (about 6 minutes), then `gift --serial XXXX` |
| Japanese Emerald shows ふしぎな もらいもの (the e-Reader) | the game was switched on too early: switch it off, wait for "Ready", switch it on again |
| "The DUO came up as player 0" (Mystery Event) | the game must be master: both GBAs off, swap the cable's ends |
| Mystery Gift isn't on the title menu | [unlock it](unlocking.html) |
| The clock setter says "not answering" | the cartridge's clock battery is flat; a new CR1616 fixes it (the save survives) |
| Anything else | send `logs\latest.log` - it holds what the tool printed, no save data |

<div class="warn"><strong>Always switch the GBA off before swapping cartridges.</strong></div>
