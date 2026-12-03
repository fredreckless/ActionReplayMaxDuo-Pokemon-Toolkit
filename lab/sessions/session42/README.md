# Session 42: the real-hardware test session (3 December 2026, from 20:15)

Fred at the console, with two GBAs, two Ruby cartridges (USA rev 1 and rev 2), the link cable and a Game
Boy Color cable. Each step that sent anything to the DUO had his yes in chat first.

## 1. Save backup (read-only), 20:24

`python maxduo_saves.py --gba-save` with Ruby USA rev 1 in the DUO: 128 KB in 51 s, CRC 101E6C0E,
14/14 sections valid. **Pass.**

## 2. `duo_rom.py` and the workshop (read-only), 20:26-20:48: first run on hardware

- **Read:** 586 KB in 1,296 s (just under 22 minutes, 0.45 KB/s), every batch matching the GBA's own CRC,
  no re-reads. Each of the 646 pieces matches a Ruby 1.1 ROM file on the PC byte for byte.
- **Workshop:** the file loaded with "Use my ROM's graphics…"; the rooms, decorations and dolls drew in the
  game's art. **Pass.**
- **Wrong estimate, fixed:** the tool said about two minutes at 3 KB/s. Game data hardly compresses, so every
  8-byte packet costs the full ~18 ms (session 9's speed model: ROM code 151 s per 64 KB). The docstring and
  messages now say about 22 minutes, and about ten hours for `--whole`.
- **Workshop bug, fixed:** in Firefox the old man's word suggestions all read "GREETINGS". Each suggestion had
  the word as its value and the group as its label, and Firefox shows only the label. The label is now
  "word · group".

## 3. Link test with the live engine, 20:55-21:08

- **Launch** (with Fred's yes): `duo_live.py launch --game AXVE --rev 1 --write-block` wrote the 8 KB block
  with the live engine and started Ruby rev 1. Hook 0x08000430 worked for rev 1 as for rev 2.
- **First run:** 400 reads out of 400 over 88 s while playing (menus, a battle), then one timeout at the
  game's save, and no answer after it. The save completed and the game ran on; `duo_live.py party` then read
  the party in 1.3 s, so the engine was fine.
- **Cause (PC side):** while the game saves it doesn't call the hook for a moment, so the engine answers
  late. The link test gave up after 500 ms and sent a new request, but the USB link strictly takes turns: the
  late answer was still waiting in the chip, so every later request was refused and nothing read it.
  `LiveLink.read8` (party, soak, battle) asked again in the same way, and could also have taken a late answer
  as the answer for the next address. This is also the likeliest explanation of session 41's stuck first try.
- **Fixed:** `read8` now waits for its answer (up to 6 s) instead of asking again, and clears the chip if a
  request is refused; the link test takes a late answer after a failure. Checked against a stand-in for the
  chip that takes strict turns, with stalls of 0-20 timeouts: every read correct, no extra requests.
- **Retest:** linktest, two saves: each gave one timeout, then the next read was fine 0.2 s later (365 ok,
  2 failed). Soak, 120 s: 28 party reads, 0 failed, median 1.29 s, max 1.56 s. **Pass.**

## 4. The IV Checker on a real cartridge, 21:10

With Fred's yes: `duo_codes.py launch` with the master code and `codes/ruby_sapphire/iv_checker.txt` (108
lines; the tool's check: "Looks right"), `--game AXVE --rev 1 --write-block`. In Professor Birch's lab the
aide read out the lead's IVs, and they matched the live view's reading of the same Rayquaza (24/1/31/0/25/30),
two independent tools agreeing. **Pass.** The Ruby codes page now marks it "on real hardware".
