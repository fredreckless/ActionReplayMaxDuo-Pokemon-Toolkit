# Datel's code list: every toolkit code on the DUO

`tools/codes/codelist.py upload ruby|emerald` puts every code from the codes pages into the Action Replay's
own code list, so you switch them on in Datel's menu with no PC: **ACTION REPLAY** (the inserted game is
found: `[CURRENT GAME, 32 CODES]`) **> SELECT CODES > CURRENT GAME**, tick, **START**. Ruby and Sapphire get
a list each (Pokemon Ruby, Pokemon Sapphire); Emerald gets one. Every code starts switched off except the
master code. Sending again replaces the list; nothing else on the DUO changes.

Status (29 Nov 2026): proven end to end on the Virtual DUO: the upload over USB, Datel's menu listing the
games and codes, codes switched on in the menu, the game started from the menu, and the codes working (the
IV Checker in Ruby and Emerald, the rematch code far down the Ruby list). Not yet run on a real DUO.

## How Datel keeps a code list (firmware 1.06)

- Each game's codes are a **file in Datel's storage** (DUO flash 0x30000-0x7FFFF): FAT metadata from 0x30000
  (two copies, 0x30000 and 0x32000), the directory in two banks (0x34000 and 0x3A000, 0x300 entries of 0x20
  bytes, then a sequence number at +0x5FFA and two checksums), data in 0x80-byte blocks from 0x40000 (the
  "code database" area is where the data blocks live). The menu mounts whichever bank has the higher sequence.
- A directory entry: +0 the id, +4 the name (0x17 bytes), +0x1B flags (0x10 = code list, 0x0F = users 1-4,
  0x20 = DS save), +0x1C first block and +0x1E block count, both **big-endian**.
- **The id is the cartridge's game code** as a 32-bit number ("AXVE" = 0x45565841): the menu reads header
  0xAC-0xAF at start-up (0x080010C4) and opens the list with that id as the current game. It's also what a
  game's ID code holds (Datel's Emerald ID code decrypts to 0x45455042 001DC0DE, "BPEE").
- The body (little-endian): u32 number of codes; per code a u32 (number of words | on bits << 16), a 20-byte
  name, then the words, encrypted as typed. 0xC000 = the master code, on; any non-zero high half = on.
  Captured from Datel's menu: game "q", code "(M)" = DE00AAFD 2EBD05D0 -> `01000000 020000C0 "(M)"... FDAA00DE D005BD2E`.
- START GAME WITH CODES (0x08004210): load the file (0x08002D60) into 0x02010030, TEA-decrypt the codes that
  are on (0x0800405C), hand them to 0x0800C5F8, the routine `duo_codes.py launch` uses too.
- Files are matched by id and name (0x08002FF0), so md_AddFile (0x08003138) replaces a list sent again.

## The upload

USB command 0x0B (CBW_RECV_FILE) is ReceiveFile kind 0 (0x08006CB0). It's the same exchange as the firmware
update the toolkit already sends: size -> 0x0D, CRC-32 -> 0x0D, 8-byte packets each acknowledged 0x10 with the
count, IS_FILE_GOOD -> 0x21 status 0. The data (the 0x20-byte directory entry, then the body padded to whole
blocks; at most 0x23000 bytes) lands in 0x02010030, and 0x08006B84 calls md_AddFile with it: the routine
Datel's menu uses when you type codes in. `codelist.py` reads the DUO's directory first (read-only, command
0x11), shows which code lists are there, and asks you to type YES.

## The Virtual DUO had to change

The first uploads were stored but the menu said `GAMES: 0` after a restart, and a list made in Datel's own
menu came back as DEVICE CORRUPT. The cause was the emulated flash: Datel's firmware writes its storage in
8 KB steps, erasing once per step, when the chip answers BFBF (0x0800BA2C) - which this DUO's does - so a
sector erase must clear 8 KB as the GBA sees it. The Virtual DUO cleared the datasheet's 4 KB, the second
half of each step kept stale bytes, and the directory bank's new sequence number never landed. With 8 KB
(virtual/core/duocore.c) both problems went away. This is inferred from Datel's code, not measured on the
chip; Datel's own storage works on real DUOs, which it couldn't with a 4 KB erase.

## Tests

- `python tests/test_codes.py`: the three code-list files (entry, block count, every code, master on, rest off).
- `python3 tools/codes/codelist_rehearsal.py upload GAME FLASH_IN FLASH_OUT`, then
  `... play GAME FLASH ROWS CODE_ID`: the whole round trip on the Virtual DUO, ending in a proof.py check.
