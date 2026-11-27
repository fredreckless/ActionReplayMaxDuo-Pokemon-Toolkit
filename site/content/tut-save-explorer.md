---
title: Look inside a save
section: Tutorials
order: 3
summary: Send the save explorer to a GBA and page through everything in the cartridge's save.
---
<ol class="steps">
<li>Put an English Emerald, FireRed or LeafGreen ROM (your own dump) in <code>roms\</code> - the explorer is carried by its Berry Fix, and uses the games' font and names.</li>
<li>A GBA link cable, the purple plug in the DUO's GBA. The cartridge to look at goes in the other GBA, switched off.</li>
<li>DUO's GBA on, then <code>python duo_events.py inspect --send</code>.</li>
<li>When the tool is ready, switch the cartridge's GBA on <strong>holding START+SELECT</strong>.</li>
<li>L/R turn the pages; on Party and PC Boxes, A opens a Pokémon; B goes back.</li>
</ol>

It only ever reads the save. Every page: [save explorer](save-explorer.html).
