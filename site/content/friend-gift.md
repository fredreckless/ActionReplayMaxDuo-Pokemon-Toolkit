---
title: Mystery Gift with a friend
section: Features
order: 72
status: simulator
summary: The game SENDs its own Wonder Card or News to the DUO, which keeps it as a .wc3 on the PC.
---
Emerald can **send** a Wonder Card it may share to a friend ("SEND" on the card's view). Here the game
hosts and the DUO joins its group as the friend, receives the card and its RAM script (or Wonder News),
answers as a real game would, and the PC writes a `.wc3` the tools can read back.

```
python duo_events.py friend
```

<ol class="steps">
<li>A Game Boy / Game Boy Color cable (the DUO plays the adapter); back up the save.</li>
<li>Run the command, switch on the DUO's GBA, then the game at "Ready".</li>
<li>In the game open the Wonder Card, choose SEND. DUO appears in the list: choose YES.</li>
<li>The game says the card was sent; the tool keeps a <code>.wc3</code> in <code>received\</code>.</li>
</ol>

Status: the whole exchange - the game accepting the DUO's serial and name, link_rfu_2 with the game as
parent, the game's Mystery Gift server checking the DUO's game data (FireRed's own way too), the card and
script, the close - passes in the simulator (stages H1-H3 of
{{gh:docs/WIRELESS_HOST.md|docs/WIRELESS_HOST.md}}). Hardware test 18 is queued. Over two real adapters
the same exchange gets the card across but doesn't close yet ([wireless](wireless-adapter.html)).
