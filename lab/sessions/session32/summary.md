# Session 32: read-only hardware probes - summary

Made by `tools/probes/duo_probes.py report` from lab_results/ (raw data stays there).

## p_regs: Can Datel's write-only registers be read back? What do they hold at rest?

| Register | Datel | 1st read | 2nd read | Note |
|---|---|---|---|---|
| 0x09fe0000 | W | 0x0000 | 0x0000 | an address in halfwords, low half (routine 0x0800C750 and others) |
| 0x09fe0020 | W | 0x0000 | 0x0000 | the same address, high half (base + 0x20) |
| 0x09fe0040 | W | 0x0000 | 0x0000 | a 16-bit value written with it |
| 0x09fe0060 | W | 0x0000 | 0x0000 | slot A value (the 4-way routine at 0x0802E700) |
| 0x09fe0080 | W | 0x0ff0 | 0x0ff0 | a second address, low half |
| 0x09fe00a0 | W | 0x0000 | 0x0000 | the second address, high half (base + 0x20) |
| 0x09fe00c0 | W | 0x0000 | 0x0000 | written after it |
| 0x09fe00e0 | W | 0x0000 | 0x0000 | slot B value |
| 0x09fe0100 | W | 0x0000 | 0x0000 | slot A address, low half |
| 0x09fe0120 | W | 0x0000 | 0x0000 | slot A address, high half |
| 0x09fe0160 | R | 0x0000 | 0x0000 | variant: 0 on this DUO; chooses how the AT switch is read |
| 0x09fe0180 | RW | 0x0000 | 0x0000 | read, and cleared to 0, by the same routines |
| 0x09fe01a0 | RW | 0x0000 | 0x0000 | read and written by the same routines |
| 0x09fe01c0 | R | 0xf530 | 0xf530 | LINK_IN: USB byte, strobe bit 8; AT switch bits 9/13/14; inputs bits 10 and 12 |
| 0x09fe01e0 | W | 0x0002 | 0x0002 | LINK_OUT: GBA byte, strobe bit 8; bit-banged serial on bits 10-12 |
| 0x09fe0200 | W | 0x0100 | 0x0100 | slot B address, low half |
| 0x09fe0220 | W | 0x0110 | 0x0110 | slot B address, high half |
| 0x09fe0240 | W | 0x0120 | 0x0120 | slot C value |
| 0x09fe0260 | W | 0x0130 | 0x0130 | slot D value |
| 0x09fe0280 | W | 0x0140 | 0x0140 | slot C address, low half |
| 0x09fe02a0 | W | 0x0150 | 0x0150 | slot C address, high half |
| 0x09fe02c0 | W | 0x0160 | 0x0160 | slot D address, low half |
| 0x09fe02e0 | W | 0x0170 | 0x0170 | slot D address, high half |
| 0x09ffe140 | W | 0xf0a0 | 0xf0a0 | written 0x0FF0 with the DUO mapping; reads 0xF0A0 (22 Oct) |

LINK_IN over 64 samples: ['0xf530']

## p_decode: Which address bits does the Actel decode? Are there registers Datel never touches?

Most common value (background): 0x0000. Addresses that differ:
- 0x09fe0080: 0x0ff0
- 0x09fe01c0: 0xf5c7
- 0x09fe01e0: 0x0002
- 0x09fe0200: 0x0100
- 0x09fe0220: 0x0110
- 0x09fe0240: 0x0120
- 0x09fe0260: 0x0130
- 0x09fe0280: 0x0140
- 0x09fe02a0: 0x0150
- 0x09fe02c0: 0x0160
- 0x09fe02e0: 0x0170
- 0x09fe0300: 0x0180
- 0x09fe0320: 0x0190
- 0x09fe0340: 0x01a0
- 0x09fe0360: 0x01b0
- 0x09fe0380: 0x01c0
- 0x09fe03a0: 0x01d0
- 0x09fe03c0: 0x01e0
- 0x09fe03e0: 0x01f0
- 0x09fe0400: 0x0200
- 0x09fe0420: 0x0210
- 0x09fe0440: 0x0220
- 0x09fe0460: 0x0230
- 0x09fe0480: 0x0240
- 0x09fe04a0: 0x0250
- 0x09fe04c0: 0x0260
- 0x09fe04e0: 0x0270
- 0x09fe0500: 0x0280
- 0x09fe0520: 0x0290
- 0x09fe0540: 0x02a0
- 0x09fe0560: 0x02b0
- 0x09fe0580: 0x02c0
- 0x09fe05a0: 0x02d0
- 0x09fe05c0: 0x02e0
- 0x09fe05e0: 0x02f0
- 0x09fe0600: 0x0300
- 0x09fe0620: 0x0310
- 0x09fe0640: 0x0320
- 0x09fe0660: 0x0330
- 0x09fe0680: 0x0340
- 0x09fe06a0: 0x0350
- 0x09fe06c0: 0x0360
- 0x09fe06e0: 0x0370
- 0x09fe0700: 0x0380
- 0x09fe0720: 0x0390
- 0x09fe0740: 0x03a0
- 0x09fe0760: 0x03b0
- 0x09fe0780: 0x03c0
- 0x09fe07a0: 0x03d0
- 0x09fe07c0: 0x03e0
- 0x09fe07e0: 0x03f0
- 0x09fe0800: 0x0400
- 0x09fe0820: 0x0410
- 0x09fe0840: 0x0420
- 0x09fe0860: 0x0430
- 0x09fe0880: 0x0440
- 0x09fe08a0: 0x0450
- 0x09fe08c0: 0x0460
- 0x09fe08e0: 0x0470
- 0x09fe0900: 0x0480
- 0x09fe0920: 0x0490
- 0x09fe0940: 0x04a0
- 0x09fe0960: 0x04b0
- 0x09fe0980: 0x04c0
- 0x09fe09a0: 0x04d0
- 0x09fe09c0: 0x04e0
- 0x09fe09e0: 0x04f0
- 0x09fe0a00: 0x0500
- 0x09fe0a20: 0x0510
- 0x09fe0a40: 0x0520
- 0x09fe0a60: 0x0530
- 0x09fe0a80: 0x0540
- 0x09fe0aa0: 0x0550
- 0x09fe0ac0: 0x0560
- 0x09fe0ae0: 0x0570
- 0x09fe0b00: 0x0580
- 0x09fe0b20: 0x0590
- 0x09fe0b40: 0x05a0
- 0x09fe0b60: 0x05b0
- 0x09fe0b80: 0x05c0
- 0x09fe0ba0: 0x05d0
- 0x09fe0bc0: 0x05e0
- 0x09fe0be0: 0x05f0
- 0x09fe0c00: 0x0600
- 0x09fe0c20: 0x0610
- 0x09fe0c40: 0x0620
- 0x09fe0c60: 0x0630
- 0x09fe0c80: 0x0640
- 0x09fe0ca0: 0x0650
- 0x09fe0cc0: 0x0660
- 0x09fe0ce0: 0x0670
- 0x09fe0d00: 0x0680
- 0x09fe0d20: 0x0690
- 0x09fe0d40: 0x06a0
- 0x09fe0d60: 0x06b0
- 0x09fe0d80: 0x06c0
- 0x09fe0da0: 0x06d0
- 0x09fe0dc0: 0x06e0
- 0x09fe0de0: 0x06f0
- 0x09fe0e00: 0x0700
- 0x09fe0e20: 0x0710
- 0x09fe0e40: 0x0720
- 0x09fe0e60: 0x0730
- 0x09fe0e80: 0x0740
- 0x09fe0ea0: 0x0750
- 0x09fe0ec0: 0x0760
- 0x09fe0ee0: 0x0770
- 0x09fe0f00: 0x0780
- 0x09fe0f20: 0x0790
- 0x09fe0f40: 0x07a0
- 0x09fe0f60: 0x07b0
- 0x09fe0f80: 0x07c0
- 0x09fe0fa0: 0x07d0
- 0x09fe0fc0: 0x07e0
- 0x09fe0fe0: 0x07f0
- 0x09fe01c2: 0xf5c7
- 0x09fe05c0: 0x02e0
- 0x09fe09c0: 0x04e0
- 0x09fe11c0: 0x08e0
- 0x09fe21c0: 0x10e0
- 0x09fe41c0: 0x20e0
- 0x09fe81c0: 0x40e0
- 0x09ff01c0: 0x80e0
- 0x09ff81c0: 0xc0e0
- 0x09fe0560: 0x02b0
- 0x09fe0960: 0x04b0
- 0x09fe1160: 0x08b0
- 0x09fe2160: 0x10b0
- 0x09fe4160: 0x20b0
- 0x09fe8160: 0x40b0
- 0x09ff0160: 0x80b0
- 0x09ff8160: 0xc0b0
- 0x09fee140: 0x70a0
- 0x09ff6140: 0xb0a0
- 0x09ffd140: 0xe8a0
- 0x09ffe040: 0xf020
- 0x09ffe100: 0xf080
- 0x09ffe142: 0xf0a1
- 0x09ffe160: 0xf0b0
- 0x09ffe240: 0xf120
- 0x09fff140: 0xf8a0
- 0x09ff0000: 0x8000
- 0x09ff1000: 0x8800
- 0x09ff2000: 0x9000
- 0x09ff3000: 0x9800
- 0x09ff4000: 0xa000
- 0x09ff5000: 0xa800
- 0x09ff6000: 0xb000
- 0x09ff7000: 0xb800
- 0x09ff8000: 0xc000
- 0x09ff9000: 0xc800
- 0x09ffa000: 0xd000
- 0x09ffb000: 0xd800
- 0x09ffc000: 0xe000
- 0x09ffd000: 0xe800
- 0x09ffe000: 0xf000
- 0x09fff000: 0xf800

## p_window: Is anything visible at 0x09FE0400, the code window, under the DUO's mapping?

- 0x09fe0400 + 0x400: 0% 0xFF, 0% 0x00, 256 distinct byte values, crc 1F15E38A

## p_flash: Are 0x0802EAC4-0x0802FFFF and 0x0803C000-0x0803FFFF blank?

- 0x0802eac4 + 0x153c: 0% 0xFF, 100% 0x00, 1 distinct byte values, crc 222423A7
- 0x0803c000 + 0x4000: 99% 0xFF, 0% 0x00, 7 distinct byte values, crc DD7D18EE

## p_busmap: Is anything else mapped in the cartridge space?

- 0x08001000: data
- 0x08101000: open bus (address bits)
- 0x08201000: open bus (address bits)
- 0x08301000: open bus (address bits)
- 0x08401000: open bus (address bits)
- 0x08501000: open bus (address bits)
- 0x08601000: open bus (address bits)
- 0x08701000: open bus (address bits)
- 0x08801000: open bus (address bits)
- 0x08901000: open bus (address bits)
- 0x08a01000: open bus (address bits)
- 0x08b01000: open bus (address bits)
- 0x08c01000: open bus (address bits)
- 0x08d01000: open bus (address bits)
- 0x08e01000: open bus (address bits)
- 0x08f01000: open bus (address bits)
- 0x09001000: open bus (address bits)
- 0x09101000: open bus (address bits)
- 0x09201000: open bus (address bits)
- 0x09301000: open bus (address bits)
- 0x09401000: open bus (address bits)
- 0x09501000: open bus (address bits)
- 0x09601000: open bus (address bits)
- 0x09701000: open bus (address bits)
- 0x09801000: open bus (address bits)
- 0x09901000: open bus (address bits)
- 0x09a01000: open bus (address bits)
- 0x09b01000: open bus (address bits)
- 0x09c01000: open bus (address bits)
- 0x09d01000: open bus (address bits)
- 0x09e01000: open bus (address bits)
- 0x09f00000: open bus (address bits)
- 0x09fc0000: open bus (address bits)
- 0x09fd0000: open bus (address bits)
- 0x09fdfff0: open bus (address bits)
- 0x08001000: data
- 0x08101000: data
- 0x08201000: 0000
- 0x08301000: data
- 0x08401000: data
- 0x08501000: data
- 0x08601000: data
- 0x08701000: ffff (blank)
- 0x08801000: ffff (blank)
- 0x08901000: ffff (blank)
- 0x08a01000: ffff (blank)
- 0x08b01000: ffff (blank)
- 0x08c01000: ffff (blank)
- 0x08d01000: 0000
- 0x08e01000: data
- 0x08f01000: ffff (blank)
- 0x09001000: open bus (address bits)
- 0x09101000: open bus (address bits)
- 0x09201000: open bus (address bits)
- 0x09301000: open bus (address bits)
- 0x09401000: open bus (address bits)
- 0x09501000: open bus (address bits)
- 0x09601000: open bus (address bits)
- 0x09701000: open bus (address bits)
- 0x09801000: open bus (address bits)
- 0x09901000: open bus (address bits)
- 0x09a01000: open bus (address bits)
- 0x09b01000: open bus (address bits)
- 0x09c01000: open bus (address bits)
- 0x09d01000: open bus (address bits)
- 0x09e01000: open bus (address bits)
- 0x09f00000: open bus (address bits)
- 0x09fc0000: open bus (address bits)
- 0x09fd0000: open bus (address bits)
- 0x09fdfff0: open bus (address bits)

## p_waitcnt: Which ROM wait states can the DUO's flash, and the game, keep up with?

DUO flash: 0x0000 ok, 0x0004 ok, 0x0008 ok, 0x000c ok, 0x0010 ok, 0x0014 ok, 0x0018 ok, 0x001c ok, 0x4000 ok, 0x4004 ok, 0x4008 ok, 0x400c ok, 0x4010 ok, 0x4014 ok, 0x4018 ok, 0x401c ok
game ROM: 0x0000 ok, 0x0004 ok, 0x0008 ok, 0x000c ok, 0x0010 ok, 0x0014 ok, 0x0018 ok, 0x001c ok, 0x4000 ok, 0x4004 ok, 0x4008 ok, 0x400c ok, 0x4010 ok, 0x4014 ok, 0x4018 ok, 0x401c ok

## p_mirror: Where do the DUO's flash and the game's ROM mirror, and where is open bus?

DUO: +0 27ecd664, +512K cd24c345, +1M 904e048a, +16M 904e048a
game: +0 458c266b, +8M 0a6754f1, +16M 904e048a, +31M 904e048a

## p_idexit: How does the Sanyo save chip leave ID mode: AA-55-F0 after how long, or a single F0?

- AA-55-F0, wait 0x0: ID 62 13 -> after 62 13 00 00  (still in ID mode)
- AA-55-F0, wait 0x100: ID 62 13 -> after 62 13 00 00  (still in ID mode)
- AA-55-F0, wait 0x400: ID 62 13 -> after 62 13 00 00  (still in ID mode)
- AA-55-F0, wait 0x1000: ID 62 13 -> after 62 13 00 00  (still in ID mode)
- AA-55-F0, wait 0x4000: ID 62 13 -> after 62 13 00 00  (still in ID mode)
- AA-55-F0, wait 0x10000: ID 62 13 -> after 62 13 00 00  (still in ID mode)
- AA-55-F0, wait 0x40000: ID 62 13 -> after 62 13 00 00  (still in ID mode)
- single F0, wait 0x0: after 00 00 00 00
- single F0, wait 0x400: after 00 00 00 00

## p_garble: Straight after a restart, are the first bytes read ever garbled?

16 reads of the header; 0 differ from the rest

## speed_ff_1k: Speed: 1 KB that compresses well (blank flash)

1,024 bytes read; 0% 0xFF; crc EFB5AF2E

Time for the whole job (lab_runner): 2.04 s

## speed_ff_64k: Speed: 64 KB of Datel's storage area (mostly blank on most DUOs)

65,536 bytes read; 84% 0xFF; crc 16384784

Time for the whole job (lab_runner): 5.05 s

## speed_code_1k: Speed: 1 KB that compresses badly (program)

1,024 bytes read; 2% 0xFF; crc 5390BC47

Time for the whole job (lab_runner): 4.16 s

## speed_code_16k: Speed: 16 KB that compresses badly

16,384 bytes read; 2% 0xFF; crc 749FE29B

Time for the whole job (lab_runner): 36.91 s

## speed_code_64k: Speed: 64 KB that compresses badly

65,536 bytes read; 2% 0xFF; crc 96C35912

Time for the whole job (lab_runner): 132.50 s

## p_switch: Which LINK_IN bits follow the AR switch, the AR button and a DS card?

1 runs; bits that changed: 0x0000 -> []
- from sample 0: 0xf538

## Speed model

Incompressible reads: about 3.15 s fixed + 15.83 ms per 8 bytes (0.49 KB/s). Compare the October model: 2.6 s + 18 ms per packet pair.
