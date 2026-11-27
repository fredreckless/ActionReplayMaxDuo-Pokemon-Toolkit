---
title: "Your first evening: a backup, then a Wonder Card"
section: Tutorials
order: 1
summary: From a fresh download to a Wonder Card saved in your game.
---
**You need:** the DUO and a GBA, a second GBA with Emerald, FireRed or LeafGreen, a Nintendo MGB-010 (or
another Game Boy Color cable that fits the GBA), a Windows PC, Datel's 1.06 update file, and a `.wc3` for
your game and language.

## 1. Set up (once)

<ol class="steps">
<li><a href="install.html">Install the tools</a> and the WinUSB driver with Zadig.</li>
<li><a href="firmware.html">Build and install the firmware</a>. The USB screen should say <strong>RECKLESS V4 - READY</strong>.</li>
</ol>

## 2. Back up the game

<ol class="steps">
<li>GBA off; your game in the DUO's slot.</li>
<li><code>python maxduo_saves.py --gba-save</code>, switch the GBA on when asked.</li>
<li>Check the line it prints: trainer, play time, <em>14/14 sections valid</em>. The file is in <code>saves\</code>.</li>
</ol>

## 3. Unlock Mystery Gift

In any Poké Mart, answer the questionnaire with **LINK TOGETHER WITH ALL**, save and restart. MYSTERY GIFT
is on the title menu. (Other languages: [the phrases](unlocking.html).)

## 4. Receive the card

<ol class="steps">
<li>Both GBAs off. Game cartridge into the second GBA; the MGB-010 between the two.</li>
<li><code>python duo_events.py gift --card "YOUR CARD.wc3"</code>; switch on the DUO's GBA when asked.</li>
<li>Wait for <strong>Ready</strong>, then switch the game on: MYSTERY GIFT → WONDER CARDS → WIRELESS COMMUNICATION.</li>
<li>The game finds the distributor, downloads the card and saves. The tool stops by itself.</li>
<li>Collect the item as the card says - in Emerald, from the deliveryman upstairs in any Pokémon Center.</li>
</ol>

<figure><video controls preload="none" poster="media/mystic-ticket-explainer-poster.jpg" width="540"><source src="media/mystic-ticket-explainer.mp4" type="video/mp4"></video>
<figcaption>The same steps, animated: the Mystic Ticket to LeafGreen.</figcaption></figure>

**If the game never finds the distributor:** run `gift --sweep-serial` (about six minutes) and tell the
project which serial your game accepted.
