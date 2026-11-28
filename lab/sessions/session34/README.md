# Session 34 - mapping the DUO (28 November 2026, 15:33, run remotely by Claude)

Read-only, no one at the console; scripts from `tools/probes/session34.py`, results in [summary.md](summary.md).

- **Flash map** (4 KB pages): 117 used, 8 blank, 3 zero; the blank pages are inside Datel's storage area.
- **2-cycle timing at 64 spread-out pages:** no faults (session 35 then found them in other pages).
- **Wake:** the save chip answers straight after the wake read.
- **Banks:** bank 0 and bank 1 differ; the selected bank survives remapping.
- **Game mapped (0x0101, 0x0007, 0x0001):** the control registers and 0x09FE0400 read as open bus; the
  overlay still reads zeros and the mapping register F0 0F. The link was not disturbed.
