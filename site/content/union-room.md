---
title: Union Room
section: Features
order: 70
status: simulator
summary: The DUO stands in the Union Room as a trainer called DUO - greetings and its trainer card, chat, a trading-board trade, the Direct Corner.
---
In Emerald, FireRed and LeafGreen the **Union Room** (Pokémon Center 2F, the Union Room attendant) is
the wireless lobby. The DUO plays the Wireless Adapter over a cable and appears in the room as a trainer
called **DUO**.

| You can | What happens |
|---|---|
| **Greetings** | walk up, press A: the DUO's trainer card shows ("DUO") |
| **Chat** | the DUO joins, says hello, and says back what you type (the PC prints it) |
| **Trade from the trading board** | the board shows the DUO's offer (a `.pk3`, species, type, level); choose one of yours of the wanted type; the two cross, the game saves, yours is kept in `received\` |
| **Direct Corner** | step 1: the DUO leads a group (`--corner`) |

```
python duo_events.py union
python duo_events.py union --pk3 "mine\PIKACHU.pk3" --want normal
```

<div class="warn"><strong>Status:</strong> all of this works in the simulator against a port of the game's
Union Room code, including a chat with every seventh packet lost. On real hardware over the cable the room
froze when A was pressed on the DUO (hardware test 16). With two real Wireless Adapters the DUO can now
<a href="wireless-adapter.html">join a game over the air</a> in the simulator.</div>

Detail: {{gh:docs/UNION_ROOM.md|docs/UNION_ROOM.md}}, {{gh:docs/DIRECT_CORNER.md|docs/DIRECT_CORNER.md}}.
