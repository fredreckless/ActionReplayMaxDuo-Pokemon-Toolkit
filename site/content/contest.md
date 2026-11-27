---
title: Link Contests (Emerald)
section: Features
order: 66
status: simulator
summary: The DUO enters a Pokémon of its own in Emerald's link Contest against yours, planning its moves as the contest goes.
---
The DUO can enter a Pokémon in Emerald's link Contest (E MODE, at the Contest Lobby's link counter)
against yours.

```
python duo_events.py contest --pk3 "mine\SKITTY.pk3" --category cute
```

The game runs the contest. The PC plans the DUO's five moves from their contest effects - combos, the
crowd, no repeats - then picks each round's as it goes, following the applause meter and the turn order
(`--order` to choose them yourself). The tool says where each of you came.

- Either way round on the cable; with the DUO on the master end, give it `--rivals A.pk3 B.pk3` for the
  other two contestants.
- Ruby and Sapphire's link contests need four players: [the four-player experiment](roadmap.html).

Detail: {{gh:docs/CONTEST.md|docs/CONTEST.md}}.

## Watch it in the Virtual DUO

The same feature rehearsed end to end in the [Virtual DUO](virtual-duo.html): the real game in an emulator, wired to an emulated DUO running the Reckless firmware and the toolkit's own program.

{{video:emerald_link_contest|An Emerald link contest with the DUO's entrants.}}
