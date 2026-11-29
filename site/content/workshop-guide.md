---
title: The Record Workshop
section: Workshop
order: 1
summary: A browser workshop for everything a Record Mixing partner can hand over - Secret Bases, TV, the old man, trends, mail, the Tower, whole records.
---
<p><a class="card" href="workshop.html" style="display:inline-flex;max-width:420px"><span class="card-title">Open the Record Workshop →</span><span class="card-sum">One page, works offline; nothing is uploaded anywhere.</span></a></p>

The workshop grew out of the Secret Base Workshop. Each tab makes one part of a Ruby or Sapphire record,
checks it the way the game will, shows what the game will do with it, and saves the file
[Record Mixing](record-mixing.html) sends.

| Tab | You make | It shows |
|---|---|---|
| **Secret Bases** | a room, tile by tile, or **Generate** for a themed base that follows the game's rules (a clear way from the door to the owner and the PC); owner, team | the room; where it is in Hoenn, with directions |
| **Old man** | the Bard's six-word song, the Hipster's word, the Trader's decorations, the Storyteller's tales, Giddy's words | Mauville's old man and his speech |
| **Trends** | up to five two-word phrases and their trendiness | Dewford's townsfolk; the top five after mixing |
| **TV** | a show and its fields | the TV screen with the show's lines, played as the game plays it ("Another take" for its random choices) |
| **PokéNews** | the sixteen items | which events will be on, where |
| **Mail** | a day-care letter | the letter on its stationery |
| **Battle Tower** | a trainer, a greeting, a team | the trainer card the Tower shows |
| **Record** | load a `.rm3` or a save backup; choose the parts; Ruby or Emerald layout; a gift item | the record part by part, and what the game will keep |

**New: an Action Replay code for any base.** Under *The file*, the Secret Bases tab also gives the base as
an AR MAX / AR V3 code for English Ruby, Sapphire or Emerald (choose the game; the master code comes first),
so you don't need the DUO's Record Mixing to visit it: turn the code on, go to the spot and walk in. The
code puts the base in the last of the game's twenty places for other players' bases, never in your own.
`python secret_bases.py code FILE.sb3 Ruby` prints the same code. Tested on the [Virtual DUO](virtual-duo.html)
through Datel's own code engine with WILLOW's sample base moved to Route 116: the entrance opens and you
walk into her room (below, Ruby and Emerald); without the code the cave wall stays shut.

<div class="shots"><figure><img src="media/codes/ruby/secret_base_code.png" alt="Inside WILLOW's Secret Base in Ruby, put there by the Action Replay code" width="480" height="320" loading="lazy"><figcaption>Ruby: walked in at Route 116</figcaption></figure><figure><img src="media/codes/emerald/secret_base_code.png" alt="Inside WILLOW's Secret Base in Emerald, put there by the Action Replay code" width="480" height="320" loading="lazy"><figcaption>Emerald: the same base</figcaption></figure></div>

## Your own ROM's words and pictures

Load your own Ruby, Sapphire or Emerald (`duo_rom.py` copies just the parts needed from a cartridge in the
DUO) and the workshop shows the game's own text - each TV show, the Bard's song, Dewford's talk - and draws
rooms with the game's own graphics. Nothing of the ROM leaves your browser.

## The tabs

Screenshots of the workshop in a browser, without a ROM loaded (with one, rooms are drawn with the game's
own pictures and the TV plays the game's own lines).

<div class="shots"><figure><a href="media/workshop/workshop-overview.jpg"><img src="media/workshop/workshop-overview.jpg" alt="Record Workshop: The workshop, with its guide open" loading="lazy" width="1000" height="703"></a><figcaption>The workshop, with its guide open</figcaption></figure><figure><a href="media/workshop/workshop-bases.jpg"><img src="media/workshop/workshop-bases.jpg" alt="Record Workshop: Secret Bases: a generated base" loading="lazy" width="1000" height="703"></a><figcaption>Secret Bases: a generated base</figcaption></figure><figure><a href="media/workshop/workshop-oldman.jpg"><img src="media/workshop/workshop-oldman.jpg" alt="Record Workshop: The Mauville old man" loading="lazy" width="1000" height="703"></a><figcaption>The Mauville old man</figcaption></figure><figure><a href="media/workshop/workshop-trends.jpg"><img src="media/workshop/workshop-trends.jpg" alt="Record Workshop: Dewford trends" loading="lazy" width="1000" height="703"></a><figcaption>Dewford trends</figcaption></figure><figure><a href="media/workshop/workshop-tv.jpg"><img src="media/workshop/workshop-tv.jpg" alt="Record Workshop: TV shows" loading="lazy" width="1000" height="703"></a><figcaption>TV shows</figcaption></figure><figure><a href="media/workshop/workshop-news.jpg"><img src="media/workshop/workshop-news.jpg" alt="Record Workshop: PokéNews" loading="lazy" width="1000" height="703"></a><figcaption>PokéNews</figcaption></figure><figure><a href="media/workshop/workshop-mail.jpg"><img src="media/workshop/workshop-mail.jpg" alt="Record Workshop: Day-care letters" loading="lazy" width="1000" height="703"></a><figcaption>Day-care letters</figcaption></figure><figure><a href="media/workshop/workshop-tower.jpg"><img src="media/workshop/workshop-tower.jpg" alt="Record Workshop: Battle Tower" loading="lazy" width="1000" height="703"></a><figcaption>Battle Tower</figcaption></figure><figure><a href="media/workshop/workshop-record.jpg"><img src="media/workshop/workshop-record.jpg" alt="Record Workshop: The whole record" loading="lazy" width="1000" height="703"></a><figcaption>The whole record</figcaption></figure></div>

The workshop's own guide is at the top of the page ("How to use the workshop"). Its plan and status:
{{gh:docs/RECORD_WORKSHOP.md|docs/RECORD_WORKSHOP.md}}.
