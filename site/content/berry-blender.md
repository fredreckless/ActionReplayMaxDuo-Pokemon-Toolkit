---
title: Berry Blender
section: Features
order: 64
status: simulator
summary: The DUO blends berries with you at a link Berry Blender, pressing A as its arrow passes.
---
At a link Berry Blender in Ruby, Sapphire or Emerald (Lilycove City), the DUO blends with you, pressing A
as its arrow passes. Afterwards the tool says which Pokéblock you made.

```
python duo_events.py blender --blends 2
python duo_events.py blender --berry "Pecha Berry" --skill expert
```

- Either way round on the cable: whichever GBA is on the master end leads the blend.
- By default it brings an Oran Berry (or a Sitrus, if you bring an Oran): ten of every flavour, so your
  Pokéblock's flavours stay as they are and only its speed goes up.
- `--skill expert|good|casual` sets how well it presses.

Status: simulator, two players. A second blend stuck on Japanese Emerald; the fix is in the simulator.
Detail: {{gh:docs/BLENDER.md|docs/BLENDER.md}}.

## Watch it in the Virtual DUO

The same feature rehearsed end to end in the [Virtual DUO](virtual-duo.html): the real game in an emulator, wired to an emulated DUO running the Reckless firmware and the toolkit's own program.

{{video:ruby_berry_blender|The Berry Blender in Ruby, with the DUO spinning for the other players.}}
