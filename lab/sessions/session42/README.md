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

## 5. Four more codes in one launch, 21:15

With Fred's yes: master code, Littleroot healer, rematches whenever you like, roaming Mew on Route 101 and
Feebas fixed (56 lines, `--game AXVE --rev 1 --write-block`).

- **Healer: pass.** He healed the party.
- **Rematches: pass.** A youngster already beaten battled again with a Lv 28 Swellow and a Lv 30 Linoone.
- **Roaming Mew: not seen.** No Mew on Route 101. This save has already caught its Latios. Still to
  find out: how many wild battles, and whether a Repel was on. The code passed on the Virtual DUO alone
  (a test save that never had a roamer: Mew after 25 steps).
- **Feebas:** not tried.

### 5b. The Mew on its own, 21:23

With Fred's yes: only the master code and the Mew code (7 lines). **Mew appeared on the 5th wild battle on
Route 101: pass.** So the code works on this save (Latios already caught), and the failure in step 5 came from
the combination.

**Leading suspect:** the healer's last two lines are "if the map is Littleroot (0x02025738 == 0x0900), then
the next line". `codebook.py` takes subtype 0 to mean "only the next line". If Datel's engine instead skips
everything after a false conditional (or starts the list again), then outside Littleroot none of the codes
after the healer ran. That fits all three results: the Mew record's "active" written while in Littleroot stays
in the save, but its location isn't held on Route 101, so the game moves it on; and the rematch bytes, set
while in Littleroot, stay set in the save until each trainer is beaten. The Virtual DUO proofs ran every code
alone, so they couldn't show this.

### 5c. The same two codes, the other way round, 21:27

With Fred's yes: master code, then the Mew, then the healer. **Mew on the first wild battle on Route 101.**

## Afterwards: the conditional idea checked, and not borne out (21:35-)

At the console the three results looked like "codes after a false conditional don't run". Checked offline
afterwards, that doesn't hold up:

- **Datel's engine** (firmware 1.06, the 0x5B4-byte engine at 0x09FE0400, disassembled): a false conditional
  adds `1 << subtype` to the code index (subtype 0: skip the next line; 1: the next two), subtype 2 skips the
  rest of this pass, and subtype 3 steps back one. The healer's conditional is subtype 0, so on false the engine
  skips only the healer's last line. The index lives in the DUO's register 0x09FE0180 between calls.
- **The Virtual DUO** (built fresh, `tools/codes/combo_proof.py`): with step 5's exact list (healer,
  rematches, Mew, Feebas: 55 lines plus the master code) the Mew came after 6 steps on Route 101; with the Mew
  and the healer either way round, after 11 and 6; rematches then Mew, after 7.

So the order doesn't explain step 5. What's left: chance (no Mew in 15 battles at one in four is about 1 in
75), something about the way Fred reached Route 101 that the Virtual DUO's proof doesn't repeat (it starts on
Route 101 by the continue-warp; Fred walked there from Littleroot via other routes), or something only the
real DUO does. An attempt to repeat the walk from Littleroot on the Virtual DUO stopped at the test save's
"need a Pokemon" trigger at Littleroot's north exit. **Next on hardware:** step 5's list again, straight to
Route 101's grass, 20 battles; if the Mew comes, step 5 was chance.
