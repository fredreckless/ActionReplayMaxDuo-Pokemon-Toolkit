# Session 37 - ten follow-up questions (28 November 2026, 15:54-16:09, run remotely by Claude)

All read-only, no one at the console. Scripts from `tools/probes/session37.py`, plus `pc_soak.py`; results in
[summary.md](summary.md) and [pc_soak.txt](pc_soak.txt). 52 jobs, then two follow-ups (37b).

1. **8-bit save bus confirmed:** 16-bit reads give each byte twice, 32-bit reads four times.
2. **The save chip mirrors every 64 KB** through 0x0E000000-0x0FFFFFFF (37b, checked at a place with data).
3. **No idle sleep:** left mapped, the save chip was still awake after ~1, ~4 and ~8 s. Only remapping sends it to sleep.
4. **2-cycle faults:** at 0x0018, pages 0x12, 0x29 and 0x2B were wrong in all five passes, 0x1B in four,
   0x27 in two, 0x11 in none; each failing page always gave the same wrong checksum. A byte dump of page
   0x29 showed 0 and then 1 wrong byte, with bit 1 flipped: a marginal, mostly repeatable single-bit fault.
5. **The flash's mirror is a full copy;** the only difference is the mapping register (F0 0F vs 00 00).
6. **RAM map** after a save backup: 110 KB of EWRAM and 10 KB of IWRAM non-zero. Not conclusive about free
   space: the GBA's RAM isn't zero at power-on (the blocks show repeating power-on patterns), so "non-zero"
   doesn't mean "used".
7. **Datel's storage directory:** 2 entries (names not reproduced).
8. **Garble:** 20 restarts, 160 header reads, none garbled (0 of 224 across sessions 32-37).
9. **Endurance:** 64 KB and 124 KB streamed reads repeated byte for byte (132 s and 106 s each); 1,000
   version queries (median 16 ms, 99% 24 ms) and 300 HELLOs (median 48 ms) with no errors.
10. **Restart:** 0.50 s from the command to HELLO answered, ten times out of ten.

Simulator changes: the save mirrors (tests/hwsim.py), the fault flips bit 1. sim_vs_hw: 1,808 of 1,813 agree.
