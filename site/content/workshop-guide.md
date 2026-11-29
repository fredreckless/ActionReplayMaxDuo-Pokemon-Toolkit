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

**New: every tab as an Action Replay code.** Under each tab's file there's now *As an Action Replay code*:
choose Ruby/Sapphire or Emerald and copy the code (master code first) or save it as a .txt. The Whole record
tab gives a code for each part, and the whole record as one code when it fits Datel's 200 lines. A code puts
the part straight where Record Mixing would leave it, so you don't need the DUO's mixing at all: turn it on,
see it, save. `python record_codes.py FILE GAME` (and `secret_bases.py code` for a base) prints the same codes.
Each was tested on the [Virtual DUO](virtual-duo.html) through Datel's own code engine, with a run without the
code to compare ({{gh:docs/RECORD_CODES.md|docs/RECORD_CODES.md}} has the details):

| Tab | What you'll see | Ruby/Sapphire | Emerald |
|---|---|---|---|
| Secret Bases | the base's entrance opens; walk in | tested | tested |
| Old man | the Bard sings your song | tested | tested |
| Trends | Dewford's boy talks about your phrase | tested | tested |
| TV | any TV airs your show | tested | tested |
| PokéNews | the TV announces your news | tested | tested |
| Mail | take your day-care Pokémon back: it holds the letter | tested | tested |
| Battle Tower | the trainer joins the Tower's mixed-in trainers | memory check | (a Ruby trainer doesn't fit Emerald's Tower) |

<div class="shots"><figure><img src="media/codes/ruby/secret_base_code.png" alt="Inside WILLOW's Secret Base in Ruby, put there by the code" width="480" height="320" loading="lazy"><figcaption>A Secret Base: walked in at Route 116</figcaption></figure><figure><img src="media/codes/ruby/part_old_man.png" alt="The Bard singing WILLOW's song" width="480" height="320" loading="lazy"><figcaption>The old man: the Bard sings WILLOW's song</figcaption></figure><figure><img src="media/codes/ruby/part_trends.png" alt="Dewford's boy talking about AWESOME BATTLE" width="480" height="320" loading="lazy"><figcaption>Trends: "AWESOME BATTLE" in Dewford</figcaption></figure><figure><img src="media/codes/ruby/part_tv.png" alt="A TV airing Pokémon Today about WILLOW's Zigzagoon" width="480" height="320" loading="lazy"><figcaption>TV: WILLOW's show on the air</figcaption></figure><figure><img src="media/codes/ruby/part_news.png" alt="The TV announcing the Slateport news" width="480" height="320" loading="lazy"><figcaption>PokéNews: the Slateport news</figcaption></figure><figure><img src="media/codes/emerald/part_old_man.png" alt="The Bard in Emerald singing WILLOW's song" width="480" height="320" loading="lazy"><figcaption>Emerald: the same song</figcaption></figure></div>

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
