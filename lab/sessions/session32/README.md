# Session 32 - read-only hardware probes (planned 28 November 2026; not run yet)

**Why.** Reading Datel's firmware offline (`tools/probes/fw_regscan.py`, written up in
[docs/REGISTERS.md](../../../docs/REGISTERS.md)) showed 24 control registers, an AR button on LINK_IN
bit 10, a bit-banged SPI port on LINK_OUT bits 10-12 (the DS card's save chip), four write-only slots
that look like ROM-patch hardware, and a code window at 0x09FE0400. None of it has been read on the
real DUO except LINK_IN/OUT, 0x09FE0160 and 0x09FFE140.

**Set-up.** Firmware v4.2, any GBA cartridge in the slot, USB SERVER MODE. For `p_switch`, be at the
console: during its ~20 s, flip the AR switch OFF and back ON, press the AR button, and (if you have
one) push in and pull out a DS card.

**Run** (only after Fred's yes): `python lab_runner.py` runs the queue in `lab_job.json` (these six
scripts), then `python tools/probes/duo_probes.py usb`, then `python tools/probes/duo_probes.py report`
writes `summary.md` here.

| Script | Question | Reads | Writes |
|---|---|---|---|
| p_regs.json | Do Datel's write-only registers read back? What do all 24 hold at rest? | 49 | mapping 0x0120 (restore) |
| p_decode.json | Which address bits does the Actel decode? Anything Datel never touches? | 171 | mapping 0x0120 |
| p_window.json | What reads at 0x09FE0400 with the DUO's own mapping? (summary only) | 1 KB | mapping 0x0120 |
| p_flash.json | Are the two undescribed stretches of the DUO's flash blank? (summary only) | 21 KB | mapping 0x0120 |
| p_busmap.json | Is anything else mapped in the cartridge space, DUO and game mapped? | 70 | mapping 0x0101, then 0x0120 |
| p_switch.json | Which LINK_IN bits follow the switch, the button and a DS card? | 2,000 samples | mapping 0x0120 |

**Safety.** Reads, samples and delays only; the only writes are the mapping register (Datel's own
values) and WAITCNT, which the PC and the GBA both enforce. All six were run against the simulated
DUO first (`tests/test_probes.py`: all pass). A read can at worst upset the link (cure: power cycle);
none can write the DUO's flash or the cartridge.
