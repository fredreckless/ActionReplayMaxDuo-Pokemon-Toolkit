# The website: plan (27 November 2026, 18:15)

**Status (27 November, evening): built in one continuous run (Fred asked to drop the half-hourly schedule).** 45 pages, every
feature with its status, tutorial, command and evidence; the save explorer's pages and the workshop's tabs screenshotted;
the explainer video re-encoded (4.3 MB); diagrams; search, themes, phone layout checked in a browser; links checked
(`python site/check_links.py`); the command reference generated (`python site/gen_reference.py`). To publish: Settings >
Pages > Source: GitHub Actions, then push. Decisions for Fred: publish the video's web copy (from `videos/`), and the
photos wanted (gallery page). Not used: `refs/` (its pictures look like reference images from the web).

A wiki-style site for the GitHub repository: the complete feature set, each feature with what it does,
which games, its status and the evidence, a step-by-step tutorial, the command, and pictures or video.
It extends the Record Workshop (the workshop becomes a live page of the site).

## Shape

- **Where:** `site/` in the repository. Plain HTML, CSS and a little JavaScript; no framework, no CDN.
  Works opened from disk and on GitHub Pages.
- **How it's made:** pages are written in Markdown (`site/content/*.md`) with a small front matter
  (title, section, status). `site/build.py` (Python + the `markdown` package) turns them into
  `site/*.html` with one template: a sidebar (wiki navigation), breadcrumbs, previous/next, a search
  box (a JSON index built at the same time), light and dark themes. The built HTML is committed, so
  Pages needs no build step.
- **Publishing:** `.github/workflows/pages.yml` uploads `site/` to GitHub Pages. Fred enables it once
  (Settings > Pages > Source: GitHub Actions) and pushes; pushing stays Fred's.
- **Status badges** on every feature: **Proven on hardware** (with the session that proved it),
  **Simulator** (tests pass, hardware not yet), **In progress**, **Planned**. One data file
  (`site/data/features.json`) feeds the badges, the catalogue and the compatibility matrix.

## Pages

| Section | Pages |
|---|---|
| Home | what it is, what you need, the status at a glance, where to start |
| Getting started | hardware, installing, the firmware (Reckless v4.2), connecting, safety and backups |
| Features (catalogue) | one page each: save backup; Mystery Gift (cable route; over the air); Mystery Event (e-Reader); trades (.pk3); Record Mixing and the Record Workshop; Union Room (card, chat, trade, Direct Corner); Mystery Gift with a friend; Colosseum battles and the battle partner; Battle Tower multi; Berry Blender; Contest; GameCube gifts (Jirachi, Berry Fix, Channel); multiboot sender; save explorer and clock setter; Wireless Adapter; the GameCube side recreated (virtual GameCube, Pokémon Box, XD/Colosseum battles); the e-Reader applications; four players |
| Compatibility | games x features matrix, from features.json |
| Tutorials | first backup; first Wonder Card; first trade; Record Mixing with the workshop; a GameCube gift by multiboot; the save explorer; the clock setter |
| Workshop | the Record Workshop (today's `secret_base_workshop.html`), live in the site, with a guide |
| How it works | the DUO and its firmware; the USB protocol; the link port and the games' link layers; wireless (librfu); the GameCube JOY Bus; the simulator and the emulator |
| Reference | every command and option (generated from the tools' own `--help`); file formats (.sav, .wc3, .me3, .pk3, .sb3, .rm3) |
| Gallery | photos, screenshots, videos |
| Evidence & history | the hardware sessions in order, what each proved, with logs and media |
| FAQ | troubleshooting, glossary |

## Pictures and videos: what goes in (and what doesn't)

- **Yes:** Fred's own photos and videos (docs/images, videos/; videos re-encoded to small web copies
  with a poster frame; the originals stay where they are); screenshots of this project's own screens
  (the save explorer and clock setter, run on synthetic saves in the emulator; the DUO's messages; the
  PC tools' output; the Record Workshop in a browser); diagrams drawn for the site (SVG).
- **No:** anything of Nintendo's or Datel's (ROMs, BIOS, extracted programs, firmware), game title
  screens or Pokémon artwork, and personal data (no real save's trainer names or IDs: synthetic saves
  only, e.g. "save #2610" never appears by name).
- **Fred decides before pushing:** his gameplay videos (`videos/`, untracked today) are prepared as web
  copies but listed for his yes in the morning summary.
- Where a hardware photo would prove a feature and none exists, the page shows a "photo wanted" box,
  and the morning summary lists them as a shot list.

## The schedule (UK time = UTC; one check-in every 30 minutes, already scheduled)

| Slot | Work |
|---|---|
| 18:40 | skeleton: folders, template (CSS, sidebar, themes), build.py, page list, home page draft |
| 19:10 | getting started, hardware (the board photos), safety |
| 19:40 | features.json from COMPATIBILITY.md; the catalogue page and the compatibility matrix |
| 20:10 | save backup page and tutorial; tool output pictures |
| 20:40 | Mystery Gift (cable route): page, tutorial, evidence (Old Sea Map, Aurora Ticket) |
| 21:10 | Mystery Event (e-Reader): page, tutorial, evidence (Eon Ticket) |
| 21:40 | trades (.pk3) and the Cable Club; Colosseum battles and the battle partner |
| 22:10 | Record Mixing and the Record Workshop: the workshop live in the site; screenshots of each tab |
| 22:40 | Union Room, Direct Corner, friend Mystery Gift, Berry Blender, Contest, Battle Tower |
| 23:10 | GameCube gifts (Jirachi, Berry Fix, Channel), the multiboot sender and catalogue |
| 23:40 | save explorer and clock setter: every page screenshotted from the emulator (synthetic saves) |
| 00:10 | Wireless Adapter: adapter-check, gift --air, air_join; diagrams |
| 00:40 | the GameCube side recreated: virtual GameCube, Pokémon Box, the battle maps; diagrams |
| 01:10 | how it works: firmware, protocol, link layers; diagrams |
| 01:40 | command reference (generated from --help) and file formats |
| 02:10 | gallery: photos, screenshots, videos (web copies and posters) |
| 02:40 | evidence and history: the hardware sessions timeline |
| 03:10 | tutorials section |
| 03:40 | FAQ, troubleshooting, glossary |
| 04:10 | search index, navigation polish (breadcrumbs, previous/next) |
| 04:40 | Pages workflow, README link, local preview |
| 05:10 | review every page in a browser (desktop and phone) and fix |
| 05:40 | link and image checker; accessibility (alt text, contrast) |
| 06:10 | accuracy pass: statuses and commands checked against the docs and the tools |
| 06:40 | more simulations for anything marked "screenshot wanted" |
| 07:10 | polish, media size budget, final commit |
| 07:40 | buffer for overruns |
| 07:55 | wrap-up: one push notification with the summary, the shot list and the decisions for Fred |

Each check-in: finish the previous slot if it ran over, do its own slot, rebuild the site, commit
(attribution lines; move .git/*.lock to .git/stale-*), reply in 2-4 sentences. No pushing, nothing sent
to the DUO, no notification except the last one (or if something needs Fred).
