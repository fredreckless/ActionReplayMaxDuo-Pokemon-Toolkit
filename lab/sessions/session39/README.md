# Session 39: where does the cartridge read its keys? (queued)

Read-only. The job maps the cartridge (0x0101), reads the header (0x080000A0-0x080000BF) and
0x08000400-0x080009FF, then maps the DUO back (0x0120). `duo_codes.py`'s ReadKeys pattern finds the
master-code hook in that range for every Gen 3 ROM checked: 0x08000430 in Ruby USA rev 1, 0x08000564 in
the European versions. The cartridge here is Ruby USA rev 2, and no rev 2 ROM is on the PC. The bytes
read stay in lab_results/ (gitignored); only the hook address goes in the summary.

Status: queued. On 28 November the DUO wasn't in server mode.
