# GameCube → GBA multiboot programs: what the Pokémon discs send, and replaying them

This page is for anyone who wants to know what the Pokémon GameCube discs send to a Game Boy Advance
over the GameCube–GBA cable, how they send it, and how to run those programs without a GameCube. It
is based on our own discs, read-only, with the tools in [`tools/gcdisc/`](../tools/gcdisc). The working
notes, with every step and its evidence, are in [CISO_MULTIBOOT_PROGRESS.md](CISO_MULTIBOOT_PROGRESS.md).

Nothing extracted from a disc is in this repository (`extracted/` is git-ignored). To get the files,
run the tools on your own discs.

Status: 23 November 2026, work in progress.
- **"Emulated"** means our own GBA emulator ([`emu_client.py`](../tools/gcdisc/emu_client.py)), not hardware.
  Since 23 November it can run the owner's own copy of the real GBA BIOS.
- **Through the real BIOS:** every sendable gift has also been sent end to end, from the simulated Action
  Replay MAX DUO to an emulated GBA that boots it from Nintendo's BIOS ("End to end against Nintendo's
  real BIOS", below).
- **On hardware:** the WISHMKR variant boots and runs. It refused on the owner's two Rubies for their
  own reasons (no Pokédex; already received).

## The discs and their programs

Every program's size and hashes, to check your own extraction against: [MULTIBOOT_CATALOGUE.md](MULTIBOOT_CATALOGUE.md).

| Disc (our copy) | Program (where on the disc) | What it is | Replay without a GameCube |
|---|---|---|---|
| Colosseum Bonus Disc (USA) PC6E01 | `client.bin` in `tgc/pokedownload.tgc` (27,584 bytes, AGBJ, LZ77-packed body) | The WISHMKR Jirachi gift for N. American Ruby/Sapphire, plus the Berry Program fix. All gift and save code is inside the program | **Works with a 4-byte change** (emulated: gives Jirachi and saves correctly). Unchanged, it waits for ever for the GameCube. See below |
| | `client.2003_1112.bin`, `sample0519.bin` (same TGC; the disc never sends them) | Two unused Jirachi senders. The 2003 prototype gives **JIRACHI, OT METEOR, ID 30719** (English cartridges); `sample0519` gives **ジラーチ, OT ネガイボシ (Negaiboshi), ID 30719** (Japanese cartridges only) | Both wait at the same GameCube handshake. **With it skipped (the same 4-byte idea, [`skip_handshake.py`](../tools/gcdisc/skip_handshake.py)), both give their Jirachi and save correctly** (emulated) |
| Pokémon Box R&S (Europe) GPXP01 | `agbbin.bin` inside `gbarom.arc` / `gbaromD.arc` (RARC; the two copies are identical) | A JOY bus **command server** for the cartridge's save: Box tells it to read and write boxes | Starts, then waits for Box's commands. Nothing to do on its own. (Box's four gift Eggs, Swablu with False Swipe and so on, are made on the GameCube and withdrawn through this same server; there is no separate program for them) |
| Colosseum (USA) GC6E01 | `colbtl.bin` (game code TEST) | Unpacks itself (decompressor copied to IWRAM, BIOS LZ77/RL), then runs the same GameCube-driven JOY bus server as Channel's program: the GBA end of Colosseum's link with Ruby/Sapphire | Nothing to do alone: with no GameCube it waits about 4 s and restarts the cartridge (emulated) |
| Colosseum & XD | `coupon.bin` (59,964 bytes, identical on both; **logo left blank**, game code TEST) | Not used by either game. Accepts only Japanese Ruby/Sapphire. Probably the Japanese Colosseum Bonus Disc's Poké Coupon gift program, left behind | A GameCube-driven server like Channel's: it waits for the GameCube (emulated with Japanese Ruby). What was sent to it came from the Japanese disc |
| Colosseum & XD | `pkjb_test.bin` (6,948 bytes, identical on both) | A small "PKJoyBoot" test: it unpacks pictures from memory the GameCube fills separately | Nothing to replay (emulated: it idles on empty memory) |
| XD (Europe) GXXP01 | `maxbtl*.bin`, `maxcng*.bin` (one per language, TEST) | Unpack themselves like `colbtl.bin`, then run the same JOY bus server: the GBA ends of XD's battle ("btl") and exchange ("cng") links | Nothing to do alone: they wait for the GameCube indefinitely (emulated) |
| Channel (Europe) GPAP01 | `pokechan.bin` (TEST, not packed) | Receiver for Channel's Jirachi gift: the GameCube sends two pictures and a 4-byte header + 100-byte party Pokemon (JOY command 0x99); the program puts it in the first free party slot, sets the Pokedex flags, saves and answers 0x88. The Pokemon is not inside the GBA program | Not on its own (with no GameCube it reboots the cartridge after ~4 s). **Works standalone with a stub that supplies what the GameCube sends**, using a Jirachi made by Channel's own code (emulated); or trade that Jirachi |

**Completeness.** Every file on these five discs was searched for the cartridge header every multiboot
program starts with, including headers whose logo is left blank (the first sweep missed `coupon.bin`
for exactly that reason). That covers the files as stored, after Yaz0 unpacking, and inside all 13,602
LZSS blobs of the Colosseum and XD archives
([`gcscan.c`](../tools/gcdisc/gcscan.c), [`sweep_gba.py`](../tools/gcdisc/sweep_gba.py)). Only
Box's twenty complete Ruby/Sapphire cartridge images were left out. Nothing beyond the table above
turned up.

- Colosseum's `bg0/1/2thumbcode.bin` are not programs the GBA boots. The game picks one at random and
  queues it as a message to the already running `colbtl.bin`. Since 23 November we know more: they are
  vpk0-packed GBA code with the same packing and start stub as the e-Reader applications in Emerald and
  FR/LG (see "e-Reader applications" below). `colbtl.bin` contains no vpk0 unpacker, so it probably passes
  them on to an e-Reader on the link, for the Japanese e-Reader+ features. That last step is not confirmed.
- XD's `pkx_gba_*` archives are 3D models of the GBA games' player characters.

Other regions' discs may hold more. The Japanese Colosseum bonus discs gave the Ageto Celebi, a
Pikachu and coupon rewards.

Several programs carry the game code "TEST" and a header checksum (0xBD) that is not valid. That is
explained by how they are sent (next section): the GameCube route goes through the cartridge's own
loader, which never checks it.

The GBA BIOS does check it. We read the BIOS from our own GBA with the Action Replay
(`duo_events.py bios`; it matched the retail BIOS checksum). Its header check (Thumb code at 0x06E8)
compares the logo, then requires 0x19 plus header bytes 0xA0-0xBD to sum to 0 modulo 256. The BIOS's
multiboot receiver calls it for both the JOY bus and the link cable (0x301E, called at 0x2CE0 and
0x2D1C) and abandons the boot if it fails. So **a program with a wrong 0xBD cannot be sent over the
link cable as it is.** Every variant prepared here has a valid one.

## Quick start: a disc's Jirachi without a GameCube

Just want the Jirachi? The step-by-step guide is [GIFTS.md](GIFTS.md) (`python duo_events.py gifts`).

**All in one step:** `python tools/gcdisc/make_gifts.py ROMS_DIR` finds your Bonus Disc, Channel disc and
Emerald/FireRed/LeafGreen cartridges and writes every gift program the DUO can send into
`extracted/ready/`, with a README saying which cartridge each one is for:
- the WISHMKR, METEOR and Negaiboshi Jirachi programs (handshake skipped);
- Channel's standalone Jirachi and its .pk3;
- one Berry Fix per language.

Each file is byte-identical to the ones tested below, and each passes the DUO tool's checks and fits its
buffer. The steps it automates follow.

Everything here starts from **your own disc image** and your own cartridge. Nothing Nintendo made is
in this repository. Back up your save first, and leave a free party slot.

**1. Extract the program.** List the disc and find the GBA programs on it, then open the containers
they sit in:

```
python tools/gcdisc/ciso.py      roms/<disc>.ciso
python tools/gcdisc/scan_gba.py  roms/<disc>.ciso
```

Then use `tgc.py` for the Bonus Disc's `pokedownload.tgc`, and `getdol.py` for Channel's `main.dol`.

**2. Make the standalone program.**

| Jirachi | Cartridge | Command | Output |
|---|---|---|---|
| WISHMKR (Bonus Disc, USA) | English R/S | `python tools/gcdisc/skip_handshake.py client.bin client.skip_handshake.bin` | |
| METEOR (Bonus Disc prototype, unused) | English R/S | the same, on `client.2003_1112.bin` | |
| Negaiboshi (Bonus Disc `sample0519`, unused) | Japanese R/S | the same, on `sample0519.bin` | |
| CHANNEL (Pokémon Channel, Europe) | European R/S | `python tools/gcdisc/channel_jirachi.py main.dol --seed <any 32-bit> --lang 0 --out J.pk3`, then `python tools/gcdisc/make_pokechan_variant.py pokechan.bin main.dol J.pk3 pokechan.standalone.bin` | Or trade `J.pk3` instead |

**3. Check it in the emulator first** (optional):

```
python tools/gcdisc/emu_client.py PROGRAM.bin YOUR_ROM.gba A_COPY_OF_YOUR.sav --out AFTER.sav
```

**4. Send it to a GBA.**
- With this repository's Action Replay MAX DUO toolkit:
  `python duo_events.py multiboot PROGRAM.bin --send`. Switch the receiving GBA on holding
  START+SELECT, with the cartridge already in. The tool reports "didn't finish" because these programs
  never answer the sender's last check. That is expected; the result shows on the GBA.
- Any other GBA link-cable multiboot sender should behave the same, since nothing in these variants
  depends on the sender. That is untested.

**End to end against Nintendo's real BIOS (23 November):**
[`realbios_mb.py`](../tools/gcdisc/realbios_mb.py) connects two simulations over a simulated MultiPlay link:
- the simulated DUO (firmware v4.2 in hwsim, running the real `mbsend` sender);
- an emulated GBA switched on from the real BIOS's reset vector, with the cartridge in and START+SELECT
  held, as on hardware.

| Program | Receiving GBA | Result |
|---|---|---|
| English Berry Fix | US Ruby, copy of a real save, clock 2000-01-02 | BIOS accepts the CRC and boots it after its logo (frame 386); the program's own handshake matches, so the DUO tool says "Done". The clock is moved to 2001-01-02 and the screen reads "Your Berry Program has been updated." |
| WISHMKR variant | Same Ruby and save | Boots at frame 434. The DUO tool reports "the transfer started but didn't finish", **exactly as on Fred's hardware**, because the program never answers the last check. Meanwhile the GBA gives Jirachi (PID 6433A76F, seed 0x5790): the save is byte-identical to the stand-in emulator's run |
| English Berry Fix | No cartridge | "Unable to update the Berry Program." (correct) |
| METEOR variant | Same Ruby and save | Boots at frame 386; Jirachi (OT METEOR, PID 6433A76F) saved; the save is byte-identical to the direct-start emulator run |
| Negaiboshi variant | Japanese Ruby, blank save | Boots at frame 438 and shows "セーブデータがみつかりません" ("no save data found"), its own refusal. On the way it reads EWRAM through its 256 KB mirror (0x020A6A78), so the emulator now mirrors EWRAM as the hardware does |
| Channel standalone (rebuilt 23 Nov) | Same Ruby and save | Boots after 58,000 transfers; Channel's Jirachi picture on screen; save with Jirachi (OT CHANNEL) byte-identical to the stand-in runs. This run found that the first variant crashed: the BIOS writes 0xC4/0xC5, where pokechan.bin (made for the GameCube's loader) has code. The variant now starts with a branch to a small entry that restores those words |

**A rule for anyone replaying GameCube-era programs over the link cable:** the BIOS writes 0xC4 (boot mode)
and 0xC5 (slave number) before it jumps to 0xC0. Programs built for the cable start with a branch over
them, but programs built for the GameCube's loader may have code there. Of the disc programs, every
"TEST" image does (colbtl, coupon, maxbtl, maxcng, pokechan, the FR/LG/E Colosseum build), and so do Box's
agbbin and pkjb_test. They need an entry fix before a link-cable send. The catalogue has a column for
this, and `make_gifts.py` refuses to write a program that would break.

This also settles the two details GBATEK leaves open in the transfer: the pp/cc and hh/rr words are put
together lowest byte first, and the lower 16-bit half goes first in MultiPlay. Nintendo's receiver
accepted the CRC, so the model's choices are right. Other things seen:
- the BIOS keeps the block encrypted until its logo code decrypts it;
- it writes 0xC4 = 3 (MultiPlay) and 0xC5 = 1 (slave number);
- it turns byte 0 into a branch to 0xC0.

As of 22 November 2026, every row has been tested in emulation, also with the real GBA BIOS
(`emu_client.py --bios`, your own copy). **On hardware, the WISHMKR variant boots and runs**: so far
it has refused to give, but only by its own checks ("no Pokédex", "already received"). A full
receive is still to be seen.

Two notes on those checks:
- "Already received" is a flag the program itself sets in the save (SaveBlock1 + 0x3131, bit 0). It
  is not a Jirachi already in your party.
- The Pokédex comes from Professor Birch early in the game.

Both refusals have since been reproduced in the emulator with the real BIOS, and the screens read
(23 November; [`save_edit.py`](../tools/gcdisc/save_edit.py) makes the test copies of a save):

| Save | What the GBA shows |
|---|---|
| Room in the party, no flag | "The Game Boy Advance system is communicating with the Nintendo GameCube…", then at the bottom "You don't need to update your Berry Program." Jirachi is in the party and the save is written (the "You got JIRACHI!" message is the GameCube's to show) |
| Pokédex flag cleared (FLAG_SYS_POKEDEX_GET, SaveBlock1 + 0x1320 bit 1) | "Error / You don't have a POKéDEX. You cannot receive JIRACHI as a gift right now." Nothing written |
| Flag at SaveBlock1 + 0x3131 set | "Error / You already have been given JIRACHI as a gift. You can only receive one JIRACHI per Game Pak." Nothing written |

The bottom line is the Berry Program fix, which the Bonus Disc's program runs as well (next section).

## How the GameCube sends them: the cartridge's own loader, not the GBA BIOS

All five discs boot their GBA program **through the Pokémon cartridge**, not through the GBA BIOS:

- Ruby, Sapphire, FireRed, LeafGreen and Emerald contain `libgcnmultiboot`
  ([pret/pokeemerald `src/libgcnmultiboot.s`](https://github.com/pret/pokeemerald/blob/master/src/libgcnmultiboot.s)).
  The game runs it while it shows the copyright/title screen.
- The disc uses the SDK's GBARead/GBAWrite (JOY commands 14h/15h):
  1. It reads the game code "AXVE" and echoes it.
  2. It exchanges KeyA and KeyB.
  3. It sends the image: header in clear, the rest encrypted.
  4. It recovers KeyC by trying all 256 VCount values.
  5. It sends the boot key 0xBB000000 | CRC.

  The cartridge then jumps to 0x020000C0. The SDK's GBAJoyBoot (the BIOS JOY-bus boot) is linked into
  the discs but not called.
- We transcribed the disc's side and ran it against pret's GBA side, word for word: 200 random runs
  all pass and leave the image byte for byte ([`gcmb_model.py`](../tools/gcdisc/gcmb_model.py)).
- The protocol is therefore fully known in software. The **wire timing** (bit length, gaps, how fast
  the GBA must answer) is not. Only a capture of a real GameCube can give it.

A GBA's link hardware cannot act as the GameCube in that mode: on the JOY bus it is always the slave.
In principle a GBA could drive the line by hand from timed code. That is the other session's plan for
the unchanged program (`docs/COLOSSEUM_BONUS_DISC.md`), but it needs the wire timing measured first. So a
GBA-based device, such as the Action Replay MAX DUO this repository drives, replays these programs over
the **ordinary GBA-to-GBA link-cable multiboot** instead (BIOS SWI 25h,
[`firmware/programs/mbsend.c`](../firmware/programs/mbsend.c), `duo_events.py multiboot`). That route
has its own rules:

- The receiving GBA starts from the BIOS, not from the game. To keep the cartridge in the slot and
  still multiboot, switch it on holding **START+SELECT**.
- The program starts with the link in multiplayer mode, not JOY bus mode. Any GameCube exchange in
  the program will therefore never happen.
- The sender's final handshake (MultiBootHandShake) is answered by the received program. A
  GameCube-era program never answers it, so the tool reports "didn't finish" even though the program
  is running.

## The Bonus Disc's Jirachi in detail

- **Boot:** a LZ77 loader at 0xC0 unpacks the main program to 0x02010000.
- **The gate:** main calls a JOY bus handshake (0x020139DC) before the gift. It waits for:
  1. a reset from the GameCube;
  2. the GameCube reading "PKEG";
  3. the GameCube writing "PKEG";
  4. one more command.

  There is no timeout. The result is ignored; only completing it matters.
- **The gift (0x020134B4)** uses no link registers at all. It checks the cartridge (N. American R/S),
  the save, the Pokédex flag, party room and an "already received" flag. It then builds Jirachi
  (OT WISHMKR, ID 20043, level 5) and saves.
- **The result** is put in JOY_TRANS for the GameCube (0x1000 = success, 0x0010 = party full, and so
  on; full table in the progress notes). The disc maps it to its TV screens.
- **Our variant:** replace the call at 0x0201036C (`03 F0 36 FB`) with two Thumb NOPs (`C0 46 C0 46`).
  The header and ARM loader are unchanged; only the packed body is re-packed.
  [`pathA_client.py`](../tools/gcdisc/pathA_client.py) builds it from your own `client.bin`.
- **Emulated results** (copies of a real US Ruby save; Ruby v1.1 ROM):

  | Program | Result |
  |---|---|
  | Unchanged | Waits at the gate for all 1,200 frames; writes nothing |
  | 4-byte variant | "You got JIRACHI!" (0x1000); a new save copy with all 14 section checksums valid; Jirachi in party slot 6 |
  | 4-byte variant, party full | "Your party is full" (0x0010); writes nothing |

- **Jirachi's PID and IVs** come from the GBA's generator (PID high half, PID low half, two IV words)
  from a **16-bit seed**. In our runs the seed was always the stored checksum of **section 0 in the
  first save slot** (0x0000–0xDFFF), whichever copy is newer:
  - #2599 save with slot A holding the older copy: seed 0x5790.
  - Same save with the slots swapped: seed 0x60B3.

  This agrees with the community's finding that the WISHMKR seed comes from the save's checksum (see
  below), and pins down which checksum. So the Jirachi you get is predictable from your save.
  [`wishmaker_check.py`](../tools/gcdisc/wishmaker_check.py) checks any WISHMKR Jirachi in a save
  against this rule.
- **The other two senders:** the METEOR prototype seeds the same way (from the save). `sample0519`,
  the Japanese Negaiboshi sender, seeds from the **cartridge's real-time clock**: the game clock in
  minutes (days × 1440 + hours × 60 + minutes), folded to 16 bits by XOR-ing its two halves. It then
  makes two draws before the PID (traced in the emulator).

### Channel's Jirachi, made by Channel's own code

The Jirachi comes from the GameCube. We therefore ran Channel's own maker, the PowerPC function the
script command `JirachiStart` calls (0x8008EC50 in the European DOL), in an emulator
([`channel_jirachi.py`](../tools/gcdisc/channel_jirachi.py)). Nothing is reimplemented; only the random
seed and the language are inputs.

**What it makes:**
- JIRACHI, OT CHANNEL (female), ID 40122, a random SID.
- Sapphire origin, Poké Ball, level 5, holding Salac or Ganlon Berry, knowing Wish, Confusion and Rest.
- Six random IVs.

**How it is generated:** with the Colosseum/XD generator (state × 0x343FD + 0x269EC3), drawing the
SID, the PID's high half and its low half first.

**How it is sent:** as JOY command 0x99, a 4-byte header plus the 100-byte party Pokémon.

**Checked against genuine Pokémon:** for each of Project Pokémon's four
[CHANNEL Jirachi files](https://github.com/projectpokemon/EventsGallery) (two English shinies and two
Spanish), the seed recovered from its IDs makes Channel's code produce exactly that Pokémon, all 80
bytes. The gallery names those files by the same seeds.

**The seed on a console:** the script sets it, from the PowerPC time base when given 0 (`SetRandomSeed` calls
`OSGetTick`, a single `mftb` instruction).
Other draws come before the Jirachi, so any 32-bit state is a possible Channel Jirachi.

**Ways to replay it without a GameCube.** Both work in simulation; hardware is untested.

1. **A trade.** Give the generated Pokémon through an ordinary link trade (this repository's
   `duo_events.py trade --pk3`).
   - In the simulator the game receives exactly that Pokémon and saves
     ([`sim_trade_pk3.py`](../tools/gcdisc/sim_trade_pk3.py)).
   - Same Pokémon, different delivery.
2. **Channel's own GBA program, standalone**
   ([`make_pokechan_variant.py`](../tools/gcdisc/make_pokechan_variant.py)).
   - After boot the GameCube does four things:
     1. command 0xAA (the GBA checks the cartridge, the save and room in the party, and answers with an
        error byte);
     2. a flags word;
     3. 0x1C00 bytes of pictures in the cartridge's language;
     4. 0x99 with the Pokémon, then 0x88.
   - A 112-byte stub does the same, in the same order, inside the program. It calls the program's own
     check, leaves through the program's own exit on any error, copies the same pictures (taken from
     the DOL) and the Jirachi into the buffers the JOY handler would have filled, and sets the same
     flags. The JOY watchdog is not installed, and the header checksum is corrected.
   - Everything else is Nintendo's code: writing the party and the Pokédex, both saves, the pictures,
     the final "press A" and the return to the game.
   - **Emulated results** (English Ruby, a real save):

     | Case | Result |
     |---|---|
     | Room in the party | Jirachi written byte for byte; Pokédex marked; a valid new save; success word 0x88 |
     | Party full | Exits at once and writes nothing. The TV's explanation is of course missing |
     | French cartridge | Accepted. The GameCube would first have warned about the language; the stub does not ask |

   - Over the DUO's link-cable route (simulator), the 116 KB image arrives intact and the BIOS boots it.

**Channel, emulated with no GameCube:** the program turns the JOY bus on at frame 36, hears nothing, and
its watchdog fires 256 frames later. It then clears memory and soft-resets back to the cartridge, so the
GBA just restarts Ruby. Nothing is written.

**A note on regions:** English Ruby is a single ROM for the US and Europe (our two copies are
byte-identical). The Bonus Disc's "North American Ruby/Sapphire" check therefore accepts European English
cartridges. With French Ruby it answers "not compatible" and writes nothing (emulated).

## The Berry Program fix: in every FireRed, LeafGreen and Emerald, and on the Bonus Disc

Ruby and Sapphire's first revisions have the "Berry glitch": a clock bug that stops berries and other
daily events once a year has passed. Nintendo's fix is a small multiboot program, the **Berry Program
Update**, which FireRed, LeafGreen and Emerald send over the link cable from a menu. pret has decompiled
it ([pret/berry-fix](https://github.com/pret/berry-fix); English build, 15,348 bytes).

- **Where it is:** inside every FR/LG/E cartridge, in that cartridge's language. Your own ROMs give seven
  distinct images: English, German, French, Italian, Japanese and two Spanish ones (Emerald's and FR/LG's
  differ in packing, and once unpacked by one byte of tile graphics). `python duo_events.py multiboot --from-rom YOUR.gba` cuts it out, and the DUO
  can send it like any other program (it does answer the sender's last check, unlike the Jirachi
  programs).
- **What it does** (pret's source, confirmed in the emulator): checks the cartridge is Ruby or Sapphire
  ("POKEMON RUBYAXV"/"POKEMON SAPPAXP", maker 01) and its revision against a per-language minimum (English
  2, all others 1: revisions below need the fix); reads the cartridge clock and the save; and if the
  clock is still in 2000 moves it on a year (a day more after 29 February), or out of 2001 to 2 January
  2002 when the glitch has started. It may also reset the Pacifidlog TM day and save. It writes the
  **clock**, and the save only in that last case.
- **The Bonus Disc's Jirachi program contains the same fix.** With the clock set to 2 January 2000 the
  emulated variant moved the clock to 2 January 2001 and showed "Your Berry Program was updated." under
  its Jirachi message, even when it refused the Jirachi.

**All six languages, emulated end to end** (real BIOS, the sending GBA's last step simulated, an
emulated S-3511A clock set to 2 January 2000 12:00, a copy of a US Ruby save; each language's program
from Emerald, on the same-language Ruby and Sapphire):

| Program | Cartridge (header revision) | Result |
|---|---|---|
| English | US Ruby v1.1 (1), Europe Ruby/Sapphire Rev 1 (1) | Clock moved to 2001-01-02; "Your Berry Program has been updated." |
| German | Ruby (0) / Sapphire Rev 1 (1) | Updated ("Das Beeren-Programm wurde aktualisiert.") / "…muss nicht aktualisiert werden!" |
| French | Ruby, Sapphire Rev 1 (1) | "Le Programme Baie n'a pas besoin d'être mis à jour." |
| Italian | Ruby Rev 1 (1) / Sapphire (0) | "Non è necessario aggiornare…" / updated ("L'aggiornamento è completato.") |
| Spanish | Ruby, Sapphire Rev 1 (1) | "No hace falta actualizar el programa de bayas." |
| Japanese | Ruby, Sapphire (0) | Updated ("しゅうりを しました") |

Every case matches pret's revision table. **The save-writing path too:** with a copy of the save whose
Pacifidlog TM day (VAR_PACIFIDLOG_TM_RECEIVED_DAY, SaveBlock1 + 0x14C4) is set ahead of the clock
(0xFFFF), the English program reset it to 1 and wrote a new save (#2600, all 14 sections valid). It
showed "Your Berry Program has been updated."; the only byte change in the save data was that variable. With the clock at 2026 the same programs say no update is
needed, and with 2000-03-15 the clock moves to 2001-03-16 (the leap day). The emulator's clock is set with
`emu_client.py --rtc 'YYYY-MM-DD HH:MM'`, and it reports any date the program writes.

**Caution for real cartridges:** these programs change the cartridge's clock when it reads 2000 or 2001.
That is their purpose, but treat a send as a write to the cartridge.

## Colosseum's GBA program, carried inside FireRed, LeafGreen and Emerald

Every non-Japanese FR/LG/E cartridge also holds a second multiboot image after the Berry Fix: header
code "TEST", blank title, header checksum not valid, **92,636 bytes** (0x169DC), and the **same bytes in
all 15 cartridges** (FR/LG/E, five languages each). pret's Emerald explains it: during the intro, if the
GameCube has loaded a program whose header code is **"Gc6e"** (Colosseum, USA), the game overwrites it
with its own copy and runs that instead (`src/intro.c`, `COLOSSEUM_GAME_CODE`,
`gMultiBootProgram_PokemonColosseum_Start`).

Compared with Colosseum's own `colbtl.bin` (92,412 bytes, also "TEST"):
- The header and crt0 match; from 0x238 on the packed bodies differ.
- Both unpack themselves the same way. After 240 emulated frames (real BIOS), the unpacked EWRAM
  images are **93% word-identical once aligned** (45,654 of 49,152 words). The differences sit mostly in
  the first 0x800 bytes of the main program, plus the addresses that moved because of them.
- Both carry the same libraries (FLASH1M_V103, SIIRTC_V001) and the same Ruby/Sapphire tables: the ten
  AXV/AXP game codes and a "pokemon ruby version" table of addresses inside the Ruby ROM. Neither names
  FireRed, LeafGreen or Emerald.

So the cartridge copy is **a later build of the same program**, not a different one. Nintendo shipped the
corrected Colosseum GBA program inside the later GBA games.

**The first change found (disassembly of main at 0x020002B4 in both builds):** `colbtl.bin` always runs a
loop at the start of main that calls 0x0200E37C until it returns 5, 6, 7 or 0xB (5 and 0xB pick a mode
byte of 1 or 2). The FR/LG/E build wraps that loop in one new test: it runs the loop only when the word
at [[0x020251E8] + 4] equals 2, and otherwise goes straight on with mode 0. The rest of main is the same
code at shifted addresses: the same call with the header's game-code address 0x020000AC, which checks for
"TE…"/"Gc6e". **The state word is the game's language.** 0x020251E8 points to a 32-bit `version, language,
"pokemon … version", pointers…` record: pret's `GFRomHeader` (`src/rom_header_gf.c`), "used by Colosseum and
XD to access Pokémon graphics". FireRed, LeafGreen, Emerald and the later European Ruby/Sapphire carry this
record at 0x08000100: US Emerald {3, 2, "pokemon emerald version"}, US FireRed {4, 2, "pokemon red
version"}, German Ruby {2, 5, …}, German Emerald {3, 5, …}. US (and Japanese) Ruby/Sapphire don't, so the
program brings four records of its own, built in for English Ruby and Sapphire (version 2 / 1, language 2).
In the emulator the pointer goes to the built-in record with a US Ruby cartridge and to 0x08000100 with US
Emerald. **So the FR/LG/E build runs main's first wait loop only for English games (language 2) and skips
it for the others**, where `colbtl.bin` always runs it (emulated with German Ruby and German Emerald: 0 calls
against 7 and 1). The loop repeatedly calls a 12-state machine (0x0200E37C in `colbtl.bin`). Its first step checks the
cartridge header (maker "01" at 0x080000B0, 0x96 at 0x080000B2; otherwise result 6), and its other
states set WAITCNT and call the flash routines. So it is the program's **cartridge and save check**: the
newer build doesn't do it at start-up on non-English cartridges.

XD's GBA programs (`maxbtl`, `maxcng`) go further. Each carries 14 built-in records: Ruby and Sapphire in
every language, with language numbers 1 Japanese, 2 English (two each), 3 French, 4 Italian, 5 German and
7 Spanish. Those are pret's `LANGUAGE_*` values.
([`extracted/colo_in_gba/`](../extracted/colo_in_gba/) is git-ignored, so rebuild it from your own ROM and
disc.)

## e-Reader applications: the programs without a logo

Some programs in these games are meant for the **Nintendo e-Reader**, not for a bare GBA. They are not
BIOS multiboot images (no cartridge header, no logo), so a logo search misses them. Their mark is
Nintendo's **vpk0** compression. [`vpk0.py`](../tools/gcdisc/vpk0.py) unpacks it, written from the
format as the [tehzz/vpk0](https://crates.io/crates/vpk0) decoder describes it, and `gcscan` now reports
vpk0 blobs too.

| Where | Name | Packed → unpacked | Notes |
|---|---|---|---|
| Emerald, all six languages (identical) | "ポケモンエメラルド　カードｅ＋" (Pokémon Emerald Card e+) | 12,428 → 51,764 | 0x36-byte header (title in Shift-JIS, sizes), then vpk0. pret: `gMultiBootProgram_EReader_Start`, sent by `ereader_screen.c` over the link cable |
| FireRed and LeafGreen, all six languages (identical) | "ポケモンＦＲ・ＬＧ　カードｅ＋" (Pokémon FR·LG Card e+) | 14,101 → 71,524 | Same header layout |
| Colosseum (USA) and XD (Europe), identical on both | `bg0thumbcode.bin`, `bg1thumbcode.bin`, `bg2thumbcode.bin` | 42,648 → 64,956; 43,082 → 64,944; 46,397 → 67,856 | A 2-byte prefix, then vpk0. Japanese UI text inside ("コメント未設定", "comment not set"). The disc sends one at random to the running `colbtl.bin`, which has no vpk0 unpacker of its own. **Probably** e-Reader apps relayed onwards, but not confirmed |

- All five unpack to the same kind of start: an ARM stub (`ldr r1,[pc]; bx r1`) that jumps to Thumb code
  at 0x0200000D (the GBA games' apps) or 0x02000245 (the disc apps). So they are the e-Reader's native GBA
  applications, loaded at 0x02000000.
- They reach the e-Reader over the link cable with the e-Reader's own protocol (pret
  `ereader_helpers.c`, `EReaderHandleTransfer`), not SWI 25h. In the overseas games the menus that send
  them can't be reached; the e-Reader+ card features were Japanese only.
- **Not runnable here yet.** They need an e-Reader (its ROM provides the card scanner and the
  application's services). The DUO's GBA could in principle play the sending side of pret's protocol.
  That would only help someone who has an e-Reader+ and the Japanese cards.

## The GameCube's side of XD's trade program, recreated (25 November)

Pokémon XD sends Ruby/Sapphire a GBA program for its trades, `maxcng` (one per language,
`extracted/xd_eur/maxcng_*.bin`). On its own it does nothing: it waits for the GameCube. Reading
the program and then driving it in the emulator gave the GameCube's half of the link.
`tools/gcdisc/virtual_gamecube.py` plays that half. It works in the emulator only: it reads a save
file, and anything it changes goes to a new file.

**The protocol** (JOY Bus; evidence: the program's JOY handlers at 0x02008F5C (receive),
0x020091E0 (send done) and 0x020092F8 (reset), and its main loop at 0x02000A0C, all in the
unpacked English image):

- **Every exchange is a session.** The GameCube resets the JOY link and reads the GBA's ID word,
  "TEST". It then writes the key "TEST" (0x54534554), then a command (the top byte of a word).
  - A second key, "test", puts the GBA's JOYSTAT general flag up instead; its use is not known.
  - After one command, the next read ends the session.
- **0xAA, status.** The GBA answers 0xAA, with a halfword above it (0 here).
- **0x99, read.** The GBA answers 0x99, then 632 bytes, one word per read:
  - a header word (0x4423 with these saves; meaning not known);
  - the trainer's name (8 bytes, game text);
  - 4 bytes;
  - the trainer ID (4 bytes);
  - the party: 6 × 100 bytes, the game's own party format.

  The data is a snapshot taken when the program starts.
- **0x55, write.** The GameCube writes, in order:
  - the party slot (0-5);
  - a word whose low half is the species (for the Pokédex);
  - the 100-byte Pokémon, as 25 words;
  - 12 bytes more (zeros here).
- **0x44, continue.** Once it has the Pokémon, the GBA checks it and saves through the game's own
  save code, in two halves. Between the halves it posts a status word in JOY_TRANS: 0 means saved,
  0xFFFFFFFF means refused. After each half it waits for a 0x44 session.
- **0x60 and 0x61** end the program.
- The program must be past its "Link standby..." start (about 5 seconds) before a write counts.
  Before that, the Pokémon arrives but nothing happens.

**Results in the emulator** (US Ruby v1.1 ROM, copies of Fred's saves):

- `read` lists exactly the party the save explorer shows for the same save. For the champion save
  #2610 that is Castform, Salamence, Aggron, Registeel and two WISHMKR Jirachi.
- `trade --slot 4 --pk3 <Channel's Jirachi>` on save #2610 writes a full save:
  - 14 sectors erased and programmed;
  - the save counter goes from 2610 to 2611, and all 14 sections are valid;
  - slot 4 is now the Jirachi.
- The same trade into Arthur (no National Pokédex) is **refused**: status 0xFFFFFFFF, and nothing
  is written. The check behind it calls 0x02008C34 and tests flag 0x801 (0x02008A9A).
  Interpretation, not yet confirmed: this is the game's rule that XD trades need the National
  Pokédex.

So the GameCube's side of XD's trades now exists outside a GameCube. The JOY Bus master can't be a
GBA (the GameCube is always the master), so on real hardware this needs a GameCube-side device.
Here, the emulated GameCube is driven by Python.

**Colosseum's battle program (`colbtl`), first map (25 November, emulator).** It uses the same
sessions (key "TEST"; its state block is at 0x02025090). Its watchdog returns the GBA to the
cartridge after 256 quiet frames, so the virtual GameCube starts its sessions at frame 60.

What each command sets up, read from the state block after the command:

| Command | Data | Direction (interpretation, from the reads) |
|---|---|---|
| 0xAA | status | GBA to GameCube |
| 0x99 | 632 bytes from 0x02023DF0 | GBA to GameCube: the trainer and party, as in XD's programs |
| 0x88 | 0x780 bytes to 0x02024070 | GameCube to GBA. 0x780 is 1920 bytes, for example the other side's teams |
| 0x77 | 0x780 bytes, the same buffer | the other direction, or a second team |
| 0x66 | 0x24 bytes to 0x02024800 | GameCube to GBA, 36 bytes a time (a turn's choices?) |
| 0x55 | 0x24 bytes, the same buffer | as 0x66 |
| 0x33 | 0x32 bytes from 0x02031F58 | GBA to GameCube, 50 bytes; the first words were 0, 0, 0x10, 0x60032 |
| 0x22 | 0x32 bytes | as 0x33 |
| 0x44 | none (back to idle) | |

So `colbtl` looks like the GBA's half of a link battle run move by move between Colosseum and a
GBA game. Recreating it means the battle exchange itself, not just a read; that is left for later.

**The battle's first steps, driven (26 November;** `tools/gcdisc/colbtl_probe.py`**).** colbtl is
the older build of XD's `maxbtl`: the same JOY handler (0x0200D2B8, unpacked EWRAM in
`extracted/colosseum_usa/disasm/colbtl_thumb.txt`), with S2 = 0x02024800.

1. **0x77, the rules:** one word, two bytes. S2+0x858 = word >> 24 (1 single, 2 double battle) and
   S2+0x859 = word & 0xFF (how many to choose). S2+0x878 = 1 marks them received. XD adds a third
   byte.
2. **0x88, 1920 bytes** (0x02024070), then opens the selection with the cartridge's own party:
   **"Please select 3 POKéMON."** Unlike XD's, the message gives the number from the rules.
3. **The choice.** Picking slots 0, 1 and 2 and OK returns to "Link standby...". The order is left at
   **0x02025080** as nibbles (`10 02`: 0, 1, 2), and the rules' count is cleared. Battle structures
   around 0x02022900-0x02022B20 are filled in at the same moment, for example 0x012C (300) values.
   The 0x99 snapshot does not change.
4. **0x55, the opponent's team in the GBA's own format.** It is a multi-part message: after a
   36-byte first part the GBA asks for **100-byte** parts (struct Pokemon, the GBA's party format)
   into 0x02022D94, and later a 12-byte part into S2+0x85C; flags go to S2+0x84C. That is the
   counterpart of XD's 0x66, whose records are 340 bytes (XD's own format).
5. **0x44** sets S2+0x84C bits 2 and 3 (continue). **0x33/0x22** have the GBA send its 50-byte
   records from a 16-byte header at 0x02025068 in stages (sub-states 0-4). The first words are the
   same before and after the choice: 0, 0, 0x10, 0x60032, 0x1005e...

Next: send a real team through 0x55 (six 100-byte party Pokémon from a save copy), then see
whether the GBA starts the battle scene and what its 0x33 records carry per turn.

**XD's battle program (`maxbtl`), its other commands (26 November).** Read from its code (the
unpacked EWRAM, `extracted/xd_eur/disasm/maxbtl_thumb.txt`; JOY handler at 0x0200F928, state block
J = 0x0202BB90), then driven in the emulator (`tools/gcdisc/maxbtl_probe.py`). S2 is 0x0202B2D0.
Each command is a "TEST" session like the trade program's.

| Command | Data | What it is |
|---|---|---|
| 0x99 | the GBA streams 632 bytes from 0x0202A8C0 | the trainer and party snapshot, as in the trade program |
| 0x77 | one word from the GameCube | the battle's **rules**: S2+0x888 = word >> 24 (**1 single, 2 double battle**: the selection screen lays out one or two leads), S2+0x889 = word & 0xFF (**how many Pokémon to choose**, capped at the party size; 0 = no selection), S2+0x88A = (word >> 8) & 0xFF (a third rule passed to the screen; level 50 showed no difference). S2+0x8A8 bit 0 = rules received |
| 0x88 | 0x780 bytes (1920 = 6 × 320) from the GameCube into 0x0202AB40 | flag 0x0202B2C0 cleared, then set when the block is complete. With the rules set, the block **opens the party selection**: "Please select a POKéMON", the cartridge's own party, "No. 1, 2..." as you choose, and OK. Its contents aren't shown on that screen (zeros work as well); six 320-byte records are probably the opponent's team for the battle itself |
| 0x66 | a three-part message from the GameCube | 1) 36 bytes into S2: its first word's low 24 bits are six 4-bit party slots (0xF = none), and their count goes to S2+0x8A9; 2) that many **340-byte records** into S2+0x24; 3) S2[7] × 24 bytes into 0x0202BAEC; then S2+0x8AA is set. The other side's chosen team and its per-turn data, presumably |
| 0x60 / 0x61 | none | end the program (interrupts off, then back to the cartridge or a reset) |

**The selection's result.** Choosing three (party slots 0, 1, 2) and OK returns to "Link standby..."
and leaves the order at **0x0202BB80** as `10 F2 FF`, that is slots 0, 1, 2, then 0xF ×3. That is the
same six-nibble form as 0x66's first word, so each side tells the other its order the same way. The
632-byte 0x99 snapshot doesn't change, and the 0xAA status stays 0x000000AA. How the GameCube
collects the order is the next thing to find, probably the GBA's half of the 0x66 exchange.

**Pokémon Box's program (`agbbin.bin`) in the emulator (25 November, unfinished).** Started on
its own, it returns the GBA to the cartridge after about 13 frames (RegisterRamReset 0xE0, then
SoftReset).

Its main loop (0x020003EA) counts frames in S+2 (S = 0x0201DA80). Past 10 it re-initialises the
JOY port (0x02000F4C) and resets. So it expects the GameCube to be talking from the moment it
boots, within about a sixth of a second.

Its JOY port is set up at 0x020003DC, but with interrupts still off (IE and IME 0) in this start.
The interpretation is that the cartridge's own libgcnmultiboot leaves interrupts enabled when it
hands over. Starting it in that state is the next step for a virtual Pokémon Box.

Its commands are the low byte of each word (0xAA, 0x55, 0xCC, 0xEE, 0x88, 0x77, 0x33), after a
key at S+0x10. This is a different scheme from the XD/Colosseum programs' "TEST" sessions.

**The opening, found at 21:00** (`tools/gcdisc/box_probe.py`). The program turns its own JOY port
and interrupts on at about frame 9. From then on:

1. **One JOY reset only.** A second reset while the handshake is open sends it back to the
   cartridge (0x02000F18). That is what ended the earlier attempts.
2. **The reset's reply** is the cartridge's game code, "AXVE".
3. **The key** is the word at S+0x10: 0 here. Writing it authenticates the GameCube (JOYSTAT
   0x30).
4. **Commands** go in the low byte, and the reply comes on the next read. 0x55 returns the
   cartridge's word at 0x08000100 (0xEAFFFFF2 on US Ruby).
5. **0xAA (status)** keeps answering a plain 0xAA. Its full status waits for the program's
   ready flag (0x0200AF10 + 2), which hadn't come after 150 frames. That is the next thing to find.

**The ready flag, traced at 22:00.** The program's main loop (0x020003EA) calls a mode dispatcher
at 0x0200185C every frame. It switches on 0x0200AF10[0] (jump table at 0x0200194C):

| Mode | Handler | What it does |
|---|---|---|
| 0 | 0x02001960 | an on-screen status print |
| 1 | 0x020011CC | loads the save, including the Hall of Fame sectors 0x1C and 0x1D, then sets the ready flag (+2) and goes back to mode 0 (0x02001298) |
| 2 | 0x020019AA | |
| 3 | 0x020019C2 | |
| 4 | 0x020019C8 | |

The GameCube's key puts it in mode 1 (0x02000926), and modes 2 and 4 come from 0xEE and 0x88. In
the emulator, mode 1 is set, yet 0x020011CC is never reached after the key. So the main loop stops
reaching the dispatcher once the GameCube is talking. Finding where it waits is next.

The GBA shows Box's title screen (the Spanish-language disc's logo, "RUBÍ y ZAFIRO") all the way
through.

**The virtual Pokémon Box, working at 23:30** (`tools/gcdisc/virtual_box.py`,
`tests/test_virtual_box.py`). The dispatcher was never starved for good: it needs **idle frames**
between exchanges. With four quiet frames before each 0xAA, mode 1 loads the save within a few polls.
Box's own program then reads every box of a copy of save #2610 and deposits a Pokémon into it,
and the result is a save Box's program loads back cleanly.

| Step | GameCube | GBA program |
|---|---|---|
| connect | JOY reset, read, write the key (0) | answers the game code ("AXVE"), then loads the save in the gaps |
| status | 0xAA, then reads | 0xAA while loading, then the **save counter** in the top half (0x0A32 = 2610) and the load result below (0 fine, 1 one half of the flash damaged, 2-4 other results) |
| read | keep reading | the loaded save, one big-endian word per read, from offset 0 of one address space: SaveBlock2 (0x890) \| SaveBlock1 (0x3AC0) \| PC boxes (0x83D0), 0xC720 bytes in all |
| write | 0xCC, then (start << 16 \| end), then the words | stored straight into the loaded save at those offsets (word 0 instead opens a 12-byte parameter block) |
| reconnect | a read ends the write state, so reset, read, key again | the loaded save stays in RAM |
| save | 0xEE, then reads | writes all 14 sectors into the other half of the flash, all but one byte: 0x22 busy, then 0x11 written (0xFF failed) |
| commit | 0x99 | writes the last sector's signature byte (the 0x25 of 0x08012025); only now does the new save count. 0x44 instead abandons it, and the old save stays the one loaded |

The commit step is the game's two-phase link save, and leaving it out gives a save that both the
game and Box treat as damaged. The first deposit hit exactly that (status flag 1 on reloading). The
regression test checks the read against the save's own sections and the deposit byte for byte.
It also checks the counter step (2610 to 2611), all 28 checksums and signatures, and that Box
reloads the new save with 44 Pokémon in the PC.

Still open: what 0x88 and 0x77 (the parameter-block reads) are for, and which of modes 2-4 handle
the Hall of Fame.


## Related projects: similarities, differences, and what is new here

Links marked † were found by search but not opened.

**Earlier dumps of these programs**
- [TCRF: Pokémon Colosseum/Bonus Discs](https://new.tcrf.net/Pok%C3%A9mon_Colosseum/Bonus_Discs)
  - *What it says:* the US disc's WISHMKR program has disabled support for FireRed/LeafGreen and
    Japanese games, re-enabled by NOPing game-code checks at 0x020134CC and 0x020134D4 (credited to
    ShinyQuagsire).
  - *Same idea as ours:* a NOP patch to the unpacked program.
  - *Different:* that patch widens the cartridge check; ours removes the GameCube gate. Their
    addresses are inside our gift function.
- [Project Pokémon: "several new gen 3 Jirachi events found"](https://projectpokemon.org/home/forums/topic/40430-announcement-several-new-gen-3-jirachi-events-found-by-me)
  - *What it says:* the same files (`client.2003_1112.bin`, `sample0519.bin`) were extracted with
    tgcToGCM and sent from a Wii/GameCube and in emulators, but only reached a white screen.
  - *Our explanation, now tested in emulation:* both programs wait at the same GameCube handshake
    as `client.bin`, which looks exactly like a white screen. With that one call skipped, the prototype
    gives an English METEOR Jirachi and `sample0519` a Japanese Negaiboshi Jirachi. That confirms what
    the thread suspected about the two files.
  - *Different:* we read the .ciso and the TGC directly, without converting the disc.
- [Bulbapedia: Colosseum Bonus Disc](https://bulbapedia.bulbagarden.net/wiki/Pokemon_Colosseum_Bonus_Disk)
  - *What it gives:* user-facing facts (English R/S, a free party slot, WISHMKR / 20043). They match
    the checks we found in the code.

**WISHMKR seed research**
- [Project Pokémon: how to change the seed for WISHMKR Jirachi](https://projectpokemon.org/home/forums/topic/44978-how-to-change-the-seed-for-wishmkr-jirachi)
  and [zaksabeast's script](https://gist.github.com/zaksabeast/600fdd9579aaa4dde5b93f7207ea6550)
  - *What they say:* the seed is tied to the save-block checksum.
  - *Our addition:* we confirm this by running the real program in emulation, and show it is the first
    slot's section-0 checksum regardless of which copy is current.

**The GameCube side and the receiving library**
- [pret/pokeemerald libgcnmultiboot.s](https://github.com/pret/pokeemerald/blob/master/src/libgcnmultiboot.s)
  - *What it is:* the GBA half of the protocol. We used it as the reference.
  - *Our addition:* the disc half, transcribed from the Bonus Disc's `__main.dol`, plus a model of
    both ends.
- [pret/colosseum-mb](https://github.com/pret/colosseum-mb)
  - *What it is:* a decompilation of the "Colosseum multiboot image" stored inside FireRed/LeafGreen/Emerald.
  - *Relevance:* compare with Colosseum's `colbtl.bin` (game code TEST).
  - *The [Glitch City thread](https://archives.glitchcity.info/forums/board-10/thread-7187/page-0.html)
    reports:* when those games receive an image for US Colosseum, they run their own built-in copy
    instead. Still to be checked against our dumps.
- [TeamOrre/xd-decomp](https://github.com/TeamOrre/xd-decomp)
  - *What it is:* a matching decompilation of XD. Its README says nothing about the GBA link.
  - *Relevance:* a likely source for how XD sends `maxbtl`/`maxcng`.
- StarsMmd's Colosseum/XD tools and .fsys/LZSS notes
  ([tutorial](https://projectpokemon.org/home/tutorials/rom/stars-pok%C3%A9mon-colosseum-and-xd-hacking-tutorial/)†)
  - *Relevance:* for opening the .fsys archives we have not yet looked inside.

**Acting as the GameCube (JOY bus master)**
- [FIX94 gba-link-cable-rom-sender](https://github.com/FIX94/gba-link-cable-rom-sender)
  ([WiiBrew](https://www.wiibrew.org/wiki/GBA_Link_Cable_ROM_Sender))
  - *What it does:* GameCube/Wii homebrew that sends a multiboot ROM to a GBA. It uses the BIOS's JOY
    boot, so the GBA needs no cartridge.
  - *Different from the discs:* they use the cartridge's libgcnmultiboot and its "AXVE"/KeyC exchange.
    So FIX94's sender can deliver these programs, but they then run without the game's loader state
    and without the PKEG handshake.
- [Dolphin: Integrated GBA](https://dolphin-emu.org/blog/68)
  - *What it is:* Dolphin with mGBA built in. The Colosseum/XD bonus-disc links work there.
  - *Relevance:* the easiest way to capture a full GameCube-side exchange in emulation.
- [stack-teapot/libjoybus](https://github.com/stack-teapot/libjoybus)
  - *What it is:* a JOY bus host/device library for RP2040/RP2350 (it does not mention the GBA).
  - *Relevance:* a possible base for a microcontroller that plays the GameCube's part, which would
    allow the **unchanged** programs. It would still need a timing capture.
- [Poké Transporter GB](https://github.com/Starport75/Pokemon_Mirror)
  - *Relevance:* a precedent for delivering a Pokémon multiboot program through FIX94's sender.

**GBA link-cable multiboot senders (what our replay uses)**
- [afska/gba-link-connection](https://github.com/afska/gba-link-connection)
  - *What it is:* LinkCableMultiboot (a GBA as master, sending 448 B–256 KiB images to up to three
    GBAs), plus a JOY bus slave library (LinkCube).
  - *Closest to:* the DUO's `mbsend.c`, which follows pret's `multiboot.c` function for function.
- [AlexApps99's SWI 25h notes](https://gist.github.com/AlexApps99/9e7707b87a2f81c64421b76cfd5d0733)
  and [GBATEK](https://problemkaputt.de/gbatek.htm)
  - *Relevance:* the BIOS multiboot protocol our simulator model follows.

**What is new here** (as far as we could find, 22 Nov 2026):

- **Tools:** read-only extraction straight from .ciso images, including the embedded TGC.
- **The protocol:** the disc side of the GameCube→cartridge boot, transcribed and modelled against
  pret.
- **The gate:** identifying the PKEG handshake as the only reason the Jirachi program needs a
  GameCube.
- **The Jirachi:** a working 4-byte variant, tested in emulation with real saves; and the exact seed
  rule.
- **Box and Channel:** the first descriptions of their GBA programs (a save-command server; a
  delivery server for a Pokémon made by the GameCube).
- **Channel's Jirachi:** made by running the disc's own PowerPC code, and verified byte for byte
  against genuine Pokémon.
- **Replay:** replaying GameCube-era programs from a GBA-based device (Action Replay MAX DUO) over the
  link-cable BIOS route.

- **GBA-ROM programs** (23 Nov): every Berry Program fix, in seven versions, emulated to its end in all
  six languages, including the clock writes and the save write. Colosseum's GBA program inside FR/LG/E,
  shown to be a later build of `colbtl.bin`, and its first change read. Five e-Reader applications found
  by their vpk0 compression (Emerald, FR/LG, and Colosseum/XD's `bg0-2thumbcode.bin`).
- **Emulator:** the real GBA BIOS, an S-3511A clock, the sending GBA's last step, cartridge hot-plug and
  screenshots, enough to read every program's screens.

No public analysis of the Box, Channel, `maxbtl`/`maxcng` or `pkjb_test` programs turned up.

An assessment of how much of the Action Replay MAX DUO itself this work uses (RAM, flash, USB) is in
[DUO_RESOURCES.md](DUO_RESOURCES.md).

## Open questions

- The GameCube's wire timing. It needs a capture, and is only needed for a JOY bus master replay
  (unchanged programs).
- Hardware confirmation of a full Jirachi receive (prepared; to be run by the owner). Its two refusals
  have been seen on hardware and match the emulator's screens.
- The Berry Program fix on hardware, on a cartridge whose clock is still in 2000.
- What the five e-Reader applications do, in detail (they need an e-Reader to run).
- What the FR/LG/E build of Colosseum's GBA program changes against `colbtl.bin`, and whether the disc
  writes "Gc6e" into the header it sends (`colbtl.bin` itself says "TEST").

## Reproducing

You need your own disc images (.ciso or plain) and, for the emulator, your own cartridge ROM and save.
The tools only read them.

```
python tools/gcdisc/ciso.py      roms/<disc>.ciso                  # list the disc
python tools/gcdisc/scan_gba.py  roms/<disc>.ciso                  # find GBA headers anywhere on it
python tools/gcdisc/sweep_gba.py roms/<disc>.ciso OUT_DIR          # ... also inside Yaz0 and LZSS (.fsys) archives
python tools/gcdisc/tgc.py / rarc.py / u8.py / lz10.py ...         # open the containers
python tools/gcdisc/pathA_client.py                                # Jirachi: checks, 4-byte variant, link simulation
python tools/gcdisc/emu_client.py IMAGE ROM.gba SAVE.sav --out AFTER.sav   # run a program on an emulated GBA
python tools/gcdisc/wishmaker_check.py SAVE.sav                    # check a WISHMKR Jirachi's PID/IVs/seed
python tools/gcdisc/channel_jirachi.py Channel.main.dol --seed 0x3B03D5CF --lang 0 --out J.pk3   # Channel's Jirachi, by the disc's code
python tools/gcdisc/mbcheck.py                                     # the DUO's header checks over all programs
```
