# Catalogue: every GBA program found in the Pokémon discs and cartridges

Hashes only, no Nintendo data. Use this to check your own extraction. Regenerate it with
`python tools/gcdisc/catalogue.py extracted > docs/MULTIBOOT_CATALOGUE.md` (see
[GAMECUBE_MULTIBOOT.md](GAMECUBE_MULTIBOOT.md) for what each program is and how it was found).

Sources (the owner's own copies): Colosseum (USA) and its Bonus Disc, XD (Europe), Pokémon Box R&S
(Europe), Pokémon Channel (Europe); Emerald, FireRed and LeafGreen in six languages each.

- **0xBD complement:** the GBA BIOS refuses a header whose complement byte is wrong on the link cable
  (BIOS 0x06E8), so the "invalid" ones can't be sent as they are. The GameCube's own loader doesn't check
  it.
- **Logo "blank":** the GameCube fills in the logo when sending.
- **Entry at 0xC0:** the link-cable BIOS writes the boot mode and slave number to 0xC4/0xC5 before it
  jumps to 0xC0. A program that starts with a branch, or with zeros, survives that. One with code there
  (made for the GameCube's loader) needs an entry fix, as `make_pokechan_variant.py` does for Channel.
- **e-Reader apps:** sent to an e-Reader with its own protocol, not booted by the BIOS.
- **Not listed:** our variants (`*skip_handshake*`, `pokechan.standalone_en.bin`), which are made from
  these by the tools.

| File(s) | Bytes | CRC-32 | MD5 | Header code | 0xBD complement | Logo | Entry at 0xC0 |
|---|---|---|---|---|---|---|---|
| `berry_fix/Berry Fix (from your Emerald, D).mb`<br>`berry_fix/Berry Fix (from your FireRed, D).mb`<br>`berry_fix/Berry Fix (from your LeafGreen, D).mb` | 16980 | 154CD7CA | `cc94a4cdd230039659b1d15209e918fd` | AGBJ | valid | yes | zeros (safe) |
| `berry_fix/Berry Fix (from your Emerald, E).mb`<br>`berry_fix/Berry Fix (from your FireRed, E).mb`<br>`berry_fix/Berry Fix (from your LeafGreen, E).mb` | 15348 | D57903A5 | `7b8da5b8dcddccc88696c9a546d1e5e3` | AGBJ | valid | yes | zeros (safe) |
| `berry_fix/Berry Fix (from your Emerald, F).mb`<br>`berry_fix/Berry Fix (from your FireRed, F).mb`<br>`berry_fix/Berry Fix (from your LeafGreen, F).mb` | 16680 | 137091A0 | `1c4c2213a0bdf436f103a3001e2f12c8` | AGBJ | valid | yes | zeros (safe) |
| `berry_fix/Berry Fix (from your Emerald, I).mb`<br>`berry_fix/Berry Fix (from your FireRed, I).mb`<br>`berry_fix/Berry Fix (from your LeafGreen, I).mb` | 16460 | B9618AE1 | `68c59a07d44d365af9ebcbf7310db8bc` | AGBJ | valid | yes | zeros (safe) |
| `berry_fix/Berry Fix (from your Emerald, J).mb`<br>`berry_fix/Berry Fix (from your FireRed, J).mb`<br>`berry_fix/Berry Fix (from your LeafGreen, J).mb` | 13452 | 7998E6EB | `0064d63cd5abb2f80ad10aa6e87be20c` | AGBJ | valid | yes | zeros (safe) |
| `berry_fix/Berry Fix (from your Emerald, S).mb` | 16664 | D4A83181 | `7c53eb27fba5a767f85d7d392d3829a7` | AGBJ | valid | yes | zeros (safe) |
| `berry_fix/Berry Fix (from your FireRed, S).mb`<br>`berry_fix/Berry Fix (from your LeafGreen, S).mb` | 16672 | B4917F17 | `0143e06b1832b2bda1cf800ffebfb93f` | AGBJ | valid | yes | zeros (safe) |
| `box_eur/gbarom/gbarom/agbbin.bin`<br>`box_eur/gbaromD/gbaromd/agbbin.bin` | 44740 | 86F1982E | `f45402a417935754d4c7c62d5039b6fe` | (blank) | valid | yes | code at 0xC4 (needs an entry fix) |
| `channel_eur/pokechan.bin` | 70236 | 2D9B3099 | `70b99d33657ce95d98f297b094b9ac78` | TEST | invalid | yes | code at 0xC4 (needs an entry fix) |
| `colo_in_gba/emerald_colosseum.bin` | 92636 | 3C45F74A | `945379c7b35e518d30e78191d1fe0d60` | TEST | invalid | yes | code at 0xC4 (needs an entry fix) |
| `colosseum_bonus_usa/pokedownload/client.2003_1112.bin` | 24364 | D9C282C5 | `c927a63666d517f878f6dffbaba89e43` | AGBJ | valid | yes | branch (safe) |
| `colosseum_bonus_usa/pokedownload/client.bin` | 27584 | 0CDD8F06 | `75c057d7b378076b7796c9074bdeddf4` | AGBJ | valid | yes | branch (safe) |
| `colosseum_bonus_usa/pokedownload/sample0519.bin` | 71400 | 33D7963C | `27390cabc408533a635df8d9890790d1` | (blank) | valid | yes | branch (safe) |
| `colosseum_usa/colbtl.bin` | 92412 | C7998BA7 | `347460e80d19db9b763af3860579b276` | TEST | invalid | yes | code at 0xC4 (needs an entry fix) |
| `colosseum_usa/coupon.bin` | 59964 | 9AD1B072 | `cffc69945e4f9f26a4256f224b502a5a` | TEST | invalid | blank | code at 0xC4 (needs an entry fix) |
| `colosseum_usa/pkjb_test.bin`<br>`xd_eur/pkjb_test.bin` | 6948 | F41ED030 | `e1c8ef53c4a466f0f878917a77883371` | (blank) | valid | yes | code at 0xC4 (needs an entry fix) |
| `colosseum_usa/thumbcode/bg0thumbcode.bin`<br>`ereader/colosseum_usa_bg0thumbcode.bin`<br>`ereader/xd_eur_bg0thumbcode.bin` | 42650 | 9949A527 | `416f323e84e34b7a632fe996863518d6` | vpk0 (e-Reader app) | - | - | - |
| `colosseum_usa/thumbcode/bg1thumbcode.bin`<br>`ereader/colosseum_usa_bg1thumbcode.bin`<br>`ereader/xd_eur_bg1thumbcode.bin` | 43084 | 82AC29F7 | `5894536524be343078e5b7181c8b68de` | vpk0 (e-Reader app) | - | - | - |
| `colosseum_usa/thumbcode/bg2thumbcode.bin`<br>`ereader/colosseum_usa_bg2thumbcode.bin`<br>`ereader/xd_eur_bg2thumbcode.bin` | 46399 | 2CF8C3E0 | `eaf0229c13346d313b8511385df32369` | vpk0 (e-Reader app) | - | - | - |
| `ereader/Emerald_ereader_app.bin` | 51764 | 3CF0482F | `29e1a1758ad9cd236475e28e1f917c26` | e-Reader app (unpacked) | - | - | - |
| `ereader/Firered_ereader_app.bin` | 71524 | 90DBE2C3 | `b0c211e24cf345d187f8fda97f2c0626` | e-Reader app (unpacked) | - | - | - |
| `xd_eur/maxbtl.bin` | 98944 | 3638DD7F | `0d428e87f38d6b2a742e7458bd5116a4` | TEST | invalid | yes | code at 0xC4 (needs an entry fix) |
| `xd_eur/maxbtl_english.bin` | 107328 | E6BA41E6 | `2ead4496b865739e0e3fbe0838378f0c` | TEST | invalid | yes | code at 0xC4 (needs an entry fix) |
| `xd_eur/maxbtl_france.bin` | 107296 | A527C4D9 | `9c92e68e582431d4a0f4464d78716d04` | TEST | invalid | yes | code at 0xC4 (needs an entry fix) |
| `xd_eur/maxbtl_germany.bin` | 106848 | 9C83A207 | `d413bf4151d803645ef8985a934d530e` | TEST | invalid | yes | code at 0xC4 (needs an entry fix) |
| `xd_eur/maxbtl_italy.bin` | 107200 | 0290D0E4 | `d2fad25d196628692fafb3a852be763a` | TEST | invalid | yes | code at 0xC4 (needs an entry fix) |
| `xd_eur/maxbtl_spain.bin` | 106624 | 05F73C08 | `229573bad1cbe09a0eadafeb248c3b5e` | TEST | invalid | yes | code at 0xC4 (needs an entry fix) |
| `xd_eur/maxcng.bin` | 65184 | 11EE2589 | `566ef74687436a1dfc9b72f88bb77bd1` | TEST | invalid | yes | code at 0xC4 (needs an entry fix) |
| `xd_eur/maxcng_english.bin` | 72736 | 9A3C3EED | `20cfc21773200b6869b6ada8cde380d0` | TEST | invalid | yes | code at 0xC4 (needs an entry fix) |
| `xd_eur/maxcng_france.bin` | 72704 | D3EB54AF | `145726be28d1319b81f14f34a1af1f0a` | TEST | invalid | yes | code at 0xC4 (needs an entry fix) |
| `xd_eur/maxcng_germany.bin` | 72384 | 6660CDCA | `9952a5d84753fa068377d6e7b1b1caab` | TEST | invalid | yes | code at 0xC4 (needs an entry fix) |
| `xd_eur/maxcng_italy.bin` | 72608 | 0E8D1A58 | `5cac553ada8b5b43baa482d1ad4de131` | TEST | invalid | yes | code at 0xC4 (needs an entry fix) |
| `xd_eur/maxcng_spain.bin` | 72480 | B804A595 | `d70d724de7b2499ee18537d63b1c9a76` | TEST | invalid | yes | code at 0xC4 (needs an entry fix) |

33 distinct programs.
