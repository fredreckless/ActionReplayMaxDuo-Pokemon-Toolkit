# Session 32 - read-only hardware probes (planned 28 November 2026; not run yet)

**Why.** Reading Datel's firmware offline (`tools/probes/fw_regscan.py`, written up in
[docs/REGISTERS.md](../../../docs/REGISTERS.md)) showed 24 control registers, an AR button on LINK_IN
bit 10, a bit-banged SPI port on LINK_OUT bits 10-12 (the DS card's save chip), four write-only slots
that look like ROM-patch hardware, and a code window at 0x09FE0400. None of it has been read on the
real DUO except LINK_IN/OUT, 0x09FE0160 and 0x09FFE140.

**Set-up.** Firmware v4.2, any GBA cartridge in the slot, USB SERVER MODE. For `p_switch`, be at the
console: during its ~20 s, flip the AR switch OFF and back ON, press the AR button, and (if you have
one) push in and pull out a DS card.

**Run** (only after Fred's yes): see [tools/probes/README.md](../../../tools/probes/README.md). In short:
`python lab_runner.py` runs the 17 queued jobs (core probes, a restart then the garble hunt, five timed
speed reads, the save-chip ID probe and the cartridge report; about five minutes), then the console
probe `p_switch`, the USB check, and `duo_probes.py report`, which writes `summary.md` here.

| Probe | Question |
|---|---|
| p_regs | Do Datel's write-only registers read back? What do all 24 hold at rest? |
| p_decode | Which address bits does the Actel decode? Anything Datel never touches? |
| p_window | What reads at 0x09FE0400 with the DUO's own mapping? (summary only) |
| p_flash | Are the two undescribed stretches of the DUO's flash blank? (summary only) |
| p_busmap | Is anything else mapped in the cartridge space, DUO and game mapped? |
| p_waitcnt | Which ROM wait states can the DUO's flash and the game keep up with? |
| p_mirror | Where do the flash and the game mirror; does the header overlay repeat in the mirror? |
| p_idexit | How does the Sanyo save chip leave ID mode? (October's probe contradicts the simulator) |
| p_garble | Straight after a restart, are the first bytes ever garbled? |
| speed_* (5) | How long do 1, 16 and 64 KB take, compressible and not? (refits the speed model) |
| p_switch | Which LINK_IN bits follow the switch, the button and a DS card? (at the console) |

**Safety.** Reads, samples and delays only; the only writes are the mapping register (Datel's own
values) and WAITCNT, which the PC and the GBA both enforce. Every probe was run against the simulated
DUO first (`tests/test_probes.py`: all pass). A read can at worst upset the link (cure: power cycle);
none can write the DUO's flash or the cartridge.
