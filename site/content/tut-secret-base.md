---
title: Design a Secret Base and send it
section: Tutorials
order: 2
summary: Lay out a base in the Record Workshop, save the .sb3, and mix it into Ruby or Sapphire.
---
<ol class="steps">
<li>Open the <a href="workshop.html">Record Workshop</a> (it works offline too: <code>secret_base_workshop.html</code> in the project folder).</li>
<li>On <strong>Secret Bases</strong>, choose a location (the sketch of Hoenn shows where it is), then place decorations tile by tile - or press <strong>Generate</strong> for a themed base with a clear way from the door to the owner and the PC.</li>
<li>Set the owner, gender, language, ID and team. The checks below the room turn red for anything the game won't take and amber for anything a real player couldn't have made.</li>
<li><strong>Save the .sb3.</strong></li>
<li>Back up the game. A GBA link cable; both GBAs off.</li>
<li><code>python duo_events.py mix --base "YOUR BASE.sb3"</code>; DUO's GBA on, then the game at Ready.</li>
<li>Pokémon Center 2F → RECORD CORNER; sit at the table; the game mixes and saves.</li>
<li>Visit the location: your base is there, with its owner to battle (after the Champion).</li>
</ol>

The game only takes bases once the player has **Secret Power**, and turns away a base at the player's own
spot, at a spot where the player registered one, or with the player's own name and IDs. The tool says which
bases were kept.
