---
title: Is it safe?
section: Getting started
order: 5
summary: Saves are only ever read; the games save events themselves; every change is tested before it reaches hardware.
---
- **Your save is only ever read** by the backup tool. The PC can only send USB commands on an allow-list;
  the GBA side refuses the commands that would erase or write a save chip, and the PC checks the same rules
  before sending anything.
- **Datel's own delete and overwrite commands are blocked outright**, including DeleteFile (0x1C), which
  another Action Replay tool sends at start-up.
- **Events are saved by the game itself.** For every link feature the DUO is just the other side of the
  link; the game decides, asks you, and saves, as it would with a real distribution or a friend. That is
  why the tools ask you to **back up first**.
- **The firmware update is the one step that writes**, and only to the DUO. It asks you to type `UPDATE`,
  uses Datel's own update process, and can be reversed the same way.
- **Everything is tested before hardware**: a simulator runs Datel's real firmware in an ARM emulator
  inside a model of the DUO's hardware, with hundreds of tests and *planted bugs* that check the tests
  catch mistakes ([how it's tested](how-testing.html)). Every hardware failure so far ended in a refusal
  or a timeout, never a damaged save.
- **The save explorer only reads; the clock setter writes only the clock chip**, never the save, and only
  after you press A on the GBA.

<div class="warn"><strong>Always switch the GBA off before swapping cartridges.</strong></div>
