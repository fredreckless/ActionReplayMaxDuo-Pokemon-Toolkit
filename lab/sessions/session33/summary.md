# Session 33: automatic follow-ups - summary

## Leaving ID mode with F0 at 0x5555

- before: 62 13 00 00 62 13 00 00
- after F0 at 0x5555: 00 00 00 00 00 00 00 00 (bank start) / ff ff 00 00 36 01 00 ca (32 KB in)
- verdict: **out of ID mode**

## Open bus by width

- DUO mapped, r8 at 0x08100000: 00 00 01 00 02 00 03 00
- DUO mapped, r8 at 0x08100001: 00 01 00 02 00 03 00
- DUO mapped, r16 at 0x08100000: 00 00 01 00 02 00 03 00
- DUO mapped, r32 at 0x08100000: 00 00 00 00 02 00 02 00 04 00 04 00 06 00 06 00
- DUO mapped, r8 at 0x09000000: 00 00 01 00 02 00 03 00
- DUO mapped, r8 at 0x09000001: 00 01 00 02 00 03 00
- DUO mapped, r16 at 0x09000000: 00 00 01 00 02 00 03 00
- DUO mapped, r32 at 0x09000000: 00 00 00 00 02 00 02 00 04 00 04 00 06 00 06 00
- DUO mapped, r8 at 0x09f00002: 01 00 02 00 03 00 04 00
- DUO mapped, r8 at 0x09f00003: 00 02 00 03 00 04 00
- DUO mapped, r16 at 0x09f00002: 01 00 02 00 03 00 04 00
- DUO mapped, r32 at 0x09f00002: 00 00 00 00 02 00 02 00 04 00 04 00 06 00 06 00
- game mapped, r8 at 0x08100000: data (not shown)
- game mapped, r8 at 0x08100001: data (not shown)
- game mapped, r16 at 0x08100000: data (not shown)
- game mapped, r32 at 0x08100000: data (not shown)
- game mapped, r8 at 0x09000000: 00 00 01 00 02 00 03 00
- game mapped, r8 at 0x09000001: 00 01 00 02 00 03 00
- game mapped, r16 at 0x09000000: 00 00 01 00 02 00 03 00
- game mapped, r32 at 0x09000000: 00 00 00 00 02 00 02 00 04 00 04 00 06 00 06 00
- game mapped, r8 at 0x09f00002: 01 00 02 00 03 00 04 00
- game mapped, r8 at 0x09f00003: 00 02 00 03 00 04 00
- game mapped, r16 at 0x09f00002: 01 00 02 00 03 00 04 00
- game mapped, r32 at 0x09f00002: 00 00 00 00 02 00 02 00 04 00 04 00 06 00 06 00

## The overlay in the mirror

- 0x08000020-0x9F at +0: all zero
- the same bytes at +512 KB: all zero (the overlay repeats)
- 0x0808009C reads 00 00 (0x0800009C, the mapping register, reads f0 0f)
- the rest of the first 0xC0 bytes match: True

## ID mode across remapping

- in ID mode: 62 13
- after DUO mapped and game mapped again (no ROM read yet): ff ff
- after a ROM read: 62 13
- after F0 at 0x5555: 00 00 00 00

## Scattered reads, DUO flash

0x0000 ok, 0x0004 ok, 0x0008 ok, 0x000c ok, 0x0010 ok, 0x0014 ok, 0x0018 ok, 0x001c ok, 0x4000 ok, 0x4004 ok, 0x4008 ok, 0x400c ok, 0x4010 ok, 0x4014 ok, 0x4018 ok, 0x401c ok

## Scattered reads, game ROM

0x0000 ok, 0x0004 ok, 0x0008 ok, 0x000c ok, 0x0010 ok, 0x0014 ok, 0x0018 ok, 0x001c ok, 0x4000 ok, 0x4004 ok, 0x4008 ok, 0x400c ok, 0x4010 ok, 0x4014 ok, 0x4018 ok, 0x401c ok

## Control registers over time

- 167641088: 0x0
- 167641216: 0xff0
- 167641440: 0x0
- 167641472: 0x0
- 167641504: 0x0
- 167641568: 0x2

## Header reads after three restarts

- restart 1: 0 of 16 reads differ
- restart 2: 0 of 16 reads differ
- restart 3: 0 of 16 reads differ

