---
title: How the wireless link works
section: How it works
order: 4
summary: The Wireless Adapter, recreated - Sio32ID, 2 MHz commands with a ready handshake, the clock swap, the first-bit fix.
---
<svg class="diagram" viewBox="0 0 640 210" role="img" aria-label="Two ways to Mystery Gift: on the cable route the DUO plays the adapter and distributor; over the air the DUO drives a real adapter that reaches the game's own adapter">
<text x="10" y="20">Cable route (proven)</text>
<rect class="hl" x="10" y="32" width="200" height="56" rx="10"/><text x="110" y="56" text-anchor="middle">GBA + DUO</text><text class="small" x="110" y="74" text-anchor="middle">plays adapter + distributor</text>
<rect class="box" x="430" y="32" width="200" height="56" rx="10"/><text x="530" y="56" text-anchor="middle">GBA: the game</text><text class="small" x="530" y="74" text-anchor="middle">librfu, its own Mystery Gift</text>
<path class="wire" d="M210 60 L430 60"/><text class="small" x="262" y="52">MGB-010 cable, 2 MHz words</text>
<text x="10" y="122">Over the air (simulator; hardware tests 21-23)</text>
<rect class="hl" x="10" y="134" width="150" height="56" rx="10"/><text x="85" y="158" text-anchor="middle">GBA + DUO</text><text class="small" x="85" y="176" text-anchor="middle">plays the game side</text>
<rect class="box" x="190" y="140" width="80" height="44" rx="8"/><text class="small" x="230" y="166" text-anchor="middle">adapter</text>
<rect class="box" x="370" y="140" width="80" height="44" rx="8"/><text class="small" x="410" y="166" text-anchor="middle">adapter</text>
<rect class="box" x="480" y="134" width="150" height="56" rx="10"/><text x="555" y="158" text-anchor="middle">GBA: the game</text><text class="small" x="555" y="176" text-anchor="middle">its own Mystery Gift</text>
<path class="wire" d="M160 162 L190 162"/><path class="wire" d="M450 162 L480 162"/><path class="air" d="M270 162 C300 130 340 130 370 162"/><text class="small" x="292" y="128">radio</text>
</svg>

## The adapter, as librfu sees it

1. **ID exchange (Sio32ID):** the game clocks 32-bit words at 256 kHz until both sides have spelled
   NINTENDO and the adapter has given its ID, **0x8001**.
2. **Commands** at 2 MHz: `0x9966LLCC` and LL words from the game, then the adapter's answer
   `0x9966LL(CC+0x80)` and its words. After every word both sides signal ready on their SO lines.
3. **The clock swap:** after "send then wait" (0x25) or "wait" (0x27) the game becomes clock slave, and the
   adapter clocks a command back - 0x28 *data ready*, 0x27 *nothing happened*, 0x29 *disconnected*.
4. **Data:** a parent's packets carry 3-byte-headed sub-frames, a child's 2-byte ones; NI for reliable
   transfers (names, cards), UNI for the per-frame command tables.

## What real hardware taught (lab sessions 10-23)

| Session | Finding |
|---|---|
| 10 | a real Japanese Emerald accepts the DUO as adapter 0x8001 |
| 11-12 | only the **first bit** of each 2 MHz answer arrives late; holding SO at the word's top bit fixes it (359/359) |
| 13-17 | the "ready" flick must briefly disarm; arming from resting high keeps SO high |
| 18-19 | Japanese Emerald's distributor serial is **0x7F7F**, not the decomps' 0x7F7D; then every Mystery Gift step ran |
| 20 | **the Old Sea Map arrives** |
| 23 | English LeafGreen, serial 0x7F7D, the Aurora Ticket first time |

## Over the air

With real adapters the DUO's GBA plays the *game* side (librfu's master code), and the simulator gained an
air model: each game with its own adapter, relaying broadcasts, joins and data one packet a frame each way.
The swap timeout follows the game's 0x17 config (32 frames for Emerald). [Wireless Adapter](wireless-adapter.html).

Full detail: {{gh:docs/WIRELESS.md|docs/WIRELESS.md}}, {{gh:docs/DISTRIBUTOR.md|docs/DISTRIBUTOR.md}},
{{gh:docs/WIRELESS_HOST.md|docs/WIRELESS_HOST.md}}.
