---
title: Action Replay codes for Ruby and Sapphire
section: Features
order: 30
nav: Ruby/Sapphire codes
summary: New Action Replay codes for Pokémon Ruby and Sapphire, each with a copy button and a screenshot of it working, including characters who tell you your Pokémon's hidden IVs, EVs and Hidden Power.
---
New Action Replay codes for **Pokémon Ruby and Sapphire**: ordinary AR MAX / AR V3 codes, made from what the decompilation of the game shows. They work on every English Ruby and Sapphire (v1.0, v1.1 and v1.2). Every code has a copy button and a screenshot of it working in the game. **Playing Emerald?** [The Emerald codes are here](emerald-codes.html).

<div class="codes-intro">
<div class="step"><b>1. Add the master code</b>Make it its own cheat and keep it on. It's in the first box below.</div>
<div class="step"><b>2. Add the codes you want</b>Each code is one cheat. Press <i>Copy</i> and paste, or type the lines in.</div>
<div class="step"><b>3. Play</b>Each card says where to go to see it work.</div>
</div>

<p class="codes-duo"><b>Got a MAX DUO?</b> Put every code on it in one go: run <code>python tools/codes/codelist.py upload ruby</code> from the repository, with the DUO in USB server mode. They go into the Action Replay's own code list, named and switched off, so you tick the ones you want on the GBA: <i>ACTION REPLAY &gt; SELECT CODES &gt; CURRENT GAME</i>, then START. (Proven end to end on the Virtual DUO; Datel allows 200 lines switched on at once.)</p>

<nav class="codelist" aria-label="All the codes"><p class="label">All the codes</p><ul><li><a href="#master">Master code</a></li><li><a href="#iv_checker">IV Checker: Professor Birch's aide</a></li><li><a href="#ev_hp_checker">EV and Hidden Power checker: the youngster on Route 101</a></li><li><a href="#weather_snow">Weather anywhere</a> (<a href="#weather_snow">snow</a>, <a href="#weather_volcanic_ash">volcanic ash</a>, <a href="#weather_sandstorm">sandstorm</a>, <a href="#weather_downpour">downpour</a>, <a href="#weather_drought">drought</a>, <a href="#weather_fog">thick fog</a>)</li><li><a href="#new_day">New day on demand</a></li><li><a href="#instant_egg">Instant Day-Care egg, your choice of gender</a></li><li><a href="#daycare_lv100">Day-Care to Lv 100</a></li><li><a href="#roamer_route101">Latios/Latias on Route 101</a></li><li><a href="#mass_outbreak">Mass outbreak of a rare Pokémon on Route 101</a></li><li><a href="#caves_lit">Dark caves lit without Flash</a></li><li><a href="#bike_run_indoors">Bike and run indoors</a></li><li><a href="#day_and_night">Day and night</a></li><li><a href="#littleroot_healer">A healer in Littleroot Town</a></li><li><a href="#lottery_jackpot">Win the lottery jackpot (your own code)</a></li><li><a href="#roaming_legendary">A roaming legendary of your choice on Route 101</a></li><li><a href="#rematch_anytime">Trainer rematches whenever you like</a></li><li><a href="#feebas_fixed">Feebas on six known tiles of Route 119</a></li></ul></nav>

<div class="codecard" id="master"><div><h3>Master code (must be on)</h3><p class="sum">Every other code on this page needs it. It hooks the game where it reads the buttons.</p><div class="codebox"><p class="label">Code</p><button class="copy" type="button">Copy</button><pre class="codes">DE00AAFD 2EBD05D0</pre><div class="count">1 line · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/master_code.txt">plain file</a></div></div></div><div></div></div>

## The checker characters

Characters who tell you what the game keeps hidden. Each is a long code: add it as one cheat, on its own, next to the master code.
<div class="codecard featured" id="iv_checker"><div><h3>IV Checker: Professor Birch&#x27;s aide<span class="tested">tested</span><span class="tested" title="3 December 2026, Ruby USA rev 1 (lab session 42): the aide&#x27;s IVs matched the live view&#x27;s">on real hardware</span></h3><p class="sum">Talk to the scientist in Professor Birch&#x27;s lab and he tells you your first Pokémon&#x27;s IVs and their total: the hidden stats the game never shows.</p><div class="codebox"><p class="label">Code</p><button class="copy" type="button">Copy</button><pre class="codes">835EB613 5E871724
4B37B3B7 C6B6F1AA
CCE54930 E04479DB
3588FDD2 D84EDF32
1E865D5E 91FE5740
4F8A750D A12C8563
1D2ABDBF AF6B1E9D
B1D5FACD 7E99F90B
28CF6E5D 441B9668
5ED93AB0 EF21FD6C
886BE50C E56DFC91
F7BB2391 185A5748
0CE42147 026DEDB2
3C038C48 0208B784
AABA7A4A 967A7499
3A771351 7B3C7C09
8AD38477 ABCB17E8
33679872 8A0F9A47
BB519E88 9288DF08
F70253EE C3D0A1A5
E035A3FD 4BF4382C
9D5FB152 1A90CA6A
FF1335DB 3C8AA049
D27199A6 32C5CCAB
5644D94D DF436C80
A23F4CC2 EE7BBB07
134AAB9D 3F2CA0B3
1E3D14D3 25321152
E6FB9C7F 1BD48378
AFF1EBE0 B5F4AC31
BD7AC669 84781CEF
D0102F65 4168E663
CE71D531 52383166
7F7FE1BB ECCA0B5B
986EB666 3F962790
A736142E C6DFF8A3
977EA238 3A5B5E37
2FC56E34 7152B65F
54414824 CB83B0E2
C39FEF61 0C41E07D
4E51CEB5 BA0626FB
B07F6044 3C9953F3
0D40A9E9 F5BBBBF9
E8251220 E224280A
681E46A1 8DA50EFD
D738ADB0 11F6E5AF
700BCE40 C3554525
AF683732 EBE9694B
714AC271 30903F1A
62C4228B 0EADC108
16489934 041B7350
D760399E 858E4A9E
FB3BB6A7 4C79C764
72D69E8B 277B7622
95864A32 5FC224A5
AFC7A071 95D27CF5
D505C7F6 15A0BA39
914B353A 39817B1E
6CF1251E 95C1321E
A7FE5ECD 93201101
41060277 2FBBF6EB
01144E5E 818D31BD
378829C3 764276FD
7C0845BC 5BE8BB0F
C2BB85EC 9F779414
58F34CA6 39D76C11
73419D11 9514A4DB
A67232A4 5ACF1CD1
9A5EF007 8271CF34
09A1AA2D B5D424CF
0A8765CF 3C6A3F16
56D24C74 402A6FB1
F4DFCAA8 E437A799
D7F8D092 25D97A0A
6409EC7D 5F80EBB0
4F3CFAAF FD2540E6
6524C6CB EAA4E894
2F597EB4 773E9144
6623DD62 1A0C79DA
244C156E D5261DE3
07D5D623 FC74D08E
C73E4EAB 9BDD2F66
D1D83059 85887730
70F964C6 4EFCDF3E
4C105CDA 38F94854
68DDE977 341E4067
F6F984CC FAA91FB4
52049AAE 724C646C
EFB4679D 72ADBCF7
53615AF8 6D019DCD
DD204E90 D193A41E
34DA001A 75513FE7
131E1BDB C015C875
E7C26249 0ED9C3B6
65D5B022 0B82EFAA
870973ED EBC17A6D
F746AAB7 C0B7DB5C
37A283B7 0DE93B9A
2172E8DB 12A03C1C
44E009C6 9312ACA8
E1BDD003 FCDEAF47
4A38A35B CADF3AC4
26CBDFC5 3BD9BC99
9397766E E70AAA4D
8B186CE4 15713EF4
E3F992E0 C7BDB289
CA439820 3E18CC1B</pre><div class="count">107 lines · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/iv_checker.txt">plain file</a></div></div><ul><li>It&#x27;s long: add it as one cheat next to the master code. Paste it, or send it from the PC with the toolkit.</li><li>While it&#x27;s on, the aide gives the IV check instead of his usual lines. Turn it off and he&#x27;s back to normal.</li><li>It only reads your Pokémon. Nothing in your save changes.</li></ul><p class="how"><b>How it works:</b> A small native program, kept in memory the game never uses, decrypts your lead&#x27;s IVs with the game&#x27;s own scheme. The aide&#x27;s script is pointed at it while you&#x27;re in the lab.</p></div><figure><img src="media/codes/ruby/iv_checker.png" alt="IV Checker: Professor Birch&#x27;s aide: the proof screenshot" width="480" height="320" loading="lazy"><figcaption>Birch&#x27;s aide reading a test Mudkip&#x27;s IVs (IVs 31/4/19/27/8/13).</figcaption></figure></div>
<div class="codecard featured" id="ev_hp_checker"><div><h3>EV and Hidden Power checker: the youngster on Route 101<span class="tested">tested</span></h3><p class="sum">Talk to the youngster on Route 101 and he reads your first Pokémon&#x27;s EVs (the training it&#x27;s had) and tells you its Hidden Power type and power.</p><div class="codebox"><p class="label">Code</p><button class="copy" type="button">Copy</button><pre class="codes">534DA565 5B960BA7
2BEFB972 E3D2CB60
A0D99ECA 38150BB4
229E4C1A 2DBC5381
38506CA8 1C079741
D2554999 E6B7C695
735566C1 AB6F3ECE
6760D322 4226B594
7745F314 EBAA0E33
E87B4899 B064CE86
F2BC30BF 8A223C5B
26B8C62C EC24CDA6
D72DBD72 0AF504AA
47CB19EC 6F02B437
F74050AB 62B78ADB
1D2A029D 189353F3
8F201ED9 820A54D8
243B4FE0 D54A9921
29D11ED2 89DEDE25
C9254B50 951C177B
6A1C7F71 FC42E886
5407576E BA96106D
D7E9A903 54FCF2DB
60BB2A9B 07385FA6
64FE7E79 A9041F36
69578842 242FD8AD
99B76EBD 2409D404
0C618C32 5A34B2FB
5DCA9D10 35501E06
C3B68C5C 1C2FDED9
6533988E BB75A8F7
773514C0 D1B0F64F
AD3BA745 408270B2
14750FE5 86A9234A
DCDEA45C B285E99D
1ECD6D28 0E45FA89
FCC9C3F7 B62EE5F0
54F5F5AE 9059F512
442E6207 2D713EB4
79C5E398 773309FD
C977E3AE 0DC98179
5B2FC598 414DA289
1D4E54CA D9B38822
1F5BEE95 E1B4B90A
2963841D D6ABA96A
1E662ED6 13351932
DB9EBCD6 9C6F5B09
1D478837 1846E4D3
9EB2C37A 66769560
A5D43CFD 0CD0AAD3
0DC65D43 F4DB0CDF
701D8E4B C8B4D28C
3299CAF7 FD28D9D3
1C9138DF EF031B96
89D112B2 0A6EE5C1
EABBB577 19AEE14C
489071FA 4DBF23BB
1FCBC326 F669B81C
B38725AD E6DC7043
A824865E 60906442
2E3E707E B7E78CF2
8039C8D5 83243533
0EA81E71 30550EE5
0ED10EE2 11F14B35
4EAF44CC E5CC6790
10E298C2 2832AF36
B7BAD472 CDE368E3
E95751D1 BB614950
704C7F13 33AD4ABF
DED9E39A C1427612
7DD585D1 788501AB
AD600F33 6795A33C
6C4620A3 2A3028C6
A8EE4D6F FA532CB5
2C8D509B 406FA9C1
EB645517 A89430AD
BC65F357 DF79B032
86BA3F77 AE43C5D8
CA8C60D2 797FEF71
93067C6E A9F69DD0
43FB08CA CB9B86DF
EB83E988 C4733CA3
4DBD4D6B F0814E9A
F7CC25AE 399E8ED5
AFDFA405 C93DAA98
27E4DDD4 C7329AE7
ADAA7CBB B5736196
4E06D759 1C070F91
4F9B002D 8CE05793
AA22EFBC FF79D61E
F866487E 34F594C5
C949DD60 4D5210C2
23E9D3F5 461FE226
98F61BEF 8C3A7D4F
B3400A22 FFBBF356
AB910A7D E938C56A
6D76E20A D53B9D49
9E82818E A1A4DE0A
ACE3B76A 64D57875
12B7EB7F 93E43A39
CDD41638 37DB1FDB
869662CC 37959EF6
12086CD8 EB150791
FE26A54D 6D76E360
621850A6 33E0646A
CABA88DD 6D1CFB30
CE9C7B44 777313B6
938A44A1 B343999F
386A6EEC F48C6CFA
AB53FFCC ABF0F947
3DE581F5 7F9E240D
FAC3A792 802CCC37
C0A61FA0 D9E0787B
F7563C95 1AE2E943
FAAF98CF 5A6B0891
C9F292AF F52E161F
3C008EAD EF53D109
7B26431E 8EEEA3C0
7817B0A0 70AEE805
5BE9DA83 49A8E0A7
4C62D6B4 C416A78F
8A5DE55E A6ED5F37
1D83457B 4691763C
08262D5A EB68F59B
0E94325C 3896650C
BF01AB22 2156DFFD
72B85482 C863FA53
40B99BC6 E4A32712
0A33D965 9C85041A
22E56ED6 BF9C0510
924C1EFB 773480F5
2ADACE3A 45F77F54
5B9E1E47 5128FD2D
695F421D 3393561F
F1248EC0 F52D772A
6B4EF583 5C8C06F8
075072C4 B4783962
C652BD7F 5C9EB8B0
14707564 26376A09
EEF7EDE2 C4A6F900
6A8DA299 F6C3FFF4
CBC2AE7C EBFDDCF1
5E7448E5 2B3CFDD3
718E6AF4 E8A662E6
24F83C74 47E93063
699B99F9 09E4CDA1
474B7CF5 299D39E5
A97D44EE 7EB4AB1D
CC4EB91A 7AC4687A
F3374171 5DFD4108
8FF8D6C5 CBD19C5C
EE5D1769 25A49C8E
5CA7519C 6CCF5653
D2540E1E 49668E08
17B19646 65460D03
59554865 126EE633
FEDBD2B5 26C0A08E
AEDE8929 D0131127
FE4F4A9F 49A67AA9
696881EB 1139EC6E
4275DE63 585D0DB1
1FE704D3 F29A0C8F
9961D322 15A1862E
19E00D4D 4392E950
A7BE58AE 312769B5
7370D8EF 89432AAA
108FA5C3 8BFC9A52
58C1506F 968B187B
91A7B561 A9E80E53
70C887CD 555DD4F4
9C7B3E2A 6DD090C2
3D338755 68D291C4
02C85409 3E9F677B
9437AF5A 0CB5C237
9489D5A6 341ED662
81814246 9FEDF314</pre><div class="count">176 lines · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/ev_hp_checker.txt">plain file</a></div></div><ul><li>It&#x27;s long: add it as one cheat next to the master code, on its own. With the master code it fits in one launch from a MAX DUO.</li><li>While it&#x27;s on, the youngster gives the reading instead of his usual line.</li><li>It only reads your Pokémon. Nothing in your save changes.</li></ul><p class="how"><b>How it works:</b> The same idea as the IV Checker: a program in memory the game never uses decrypts the lead&#x27;s Effort and IV data, then works out Hidden Power with the game&#x27;s own formula (bits 0 and 1 of each IV).</p></div><figure><img src="media/codes/ruby/ev_hp_checker.png" alt="EV and Hidden Power checker: the youngster on Route 101: the proof screenshot" width="480" height="320" loading="lazy"><figcaption>The youngster reading a test Ralts trained in HP and Speed. Next box: its Hidden Power, Grass, power 70, as the formula says.</figcaption></figure></div>
<figure><video controls preload="none" poster="media/codes/iv_checker_poster.jpg" width="640"><source src="media/codes/iv_checker.mp4" type="video/mp4"></video><figcaption>The IV Checker in 30 seconds.</figcaption></figure>

## More codes

### Weather anywhere
<div class="codecard" id="weather_snow"><div><h3>Weather: snow<span class="tested">tested</span></h3><p class="sum">Snow falls outdoors on every map.</p><div class="codebox"><p class="label">Code</p><button class="copy" type="button">Copy</button><pre class="codes">6D8C247E 19864429</pre><div class="count">1 line · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/weather_snow.txt">plain file</a></div></div><ul><li>Use one weather code at a time.</li></ul><p class="how"><b>How it works:</b> Sets the weather the game is changing to (gWeather.nextWeather). Battles take rain, sun and sandstorm from the overworld weather.</p></div><figure><img src="media/codes/ruby/weather_snow.png" alt="Weather: snow: the proof screenshot" width="480" height="320" loading="lazy"><figcaption>With the code on, in Littleroot Town.</figcaption></figure></div>
<div class="codecard" id="weather_volcanic_ash"><div><h3>Weather: volcanic ash<span class="tested">tested</span></h3><p class="sum">Ash falls everywhere, as on Route 113.</p><div class="codebox"><p class="label">Code</p><button class="copy" type="button">Copy</button><pre class="codes">E56AE096 495960EE</pre><div class="count">1 line · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/weather_volcanic_ash.txt">plain file</a></div></div><ul><li>Use one weather code at a time.</li></ul><p class="how"><b>How it works:</b> Sets the weather the game is changing to (gWeather.nextWeather). Battles take rain, sun and sandstorm from the overworld weather.</p></div><figure><img src="media/codes/ruby/weather_volcanic_ash.png" alt="Weather: volcanic ash: the proof screenshot" width="480" height="320" loading="lazy"><figcaption>With the code on, in Littleroot Town.</figcaption></figure></div>
<div class="codecard" id="weather_sandstorm"><div><h3>Weather: sandstorm<span class="tested">tested</span></h3><p class="sum">A sandstorm everywhere, and a permanent sandstorm in every battle.</p><div class="codebox"><p class="label">Code</p><button class="copy" type="button">Copy</button><pre class="codes">36ED3BBE 8EE336DA</pre><div class="count">1 line · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/weather_sandstorm.txt">plain file</a></div></div><ul><li>Use one weather code at a time.</li></ul><p class="how"><b>How it works:</b> Sets the weather the game is changing to (gWeather.nextWeather). Battles take rain, sun and sandstorm from the overworld weather.</p></div><figure><img src="media/codes/ruby/weather_sandstorm.png" alt="Weather: sandstorm: the proof screenshot" width="480" height="320" loading="lazy"><figcaption>With the code on, in Littleroot Town.</figcaption></figure></div>
<div class="codecard" id="weather_downpour"><div><h3>Weather: downpour<span class="tested">tested</span></h3><p class="sum">Heavy rain everywhere, and permanent rain in every battle.</p><div class="codebox"><p class="label">Code</p><button class="copy" type="button">Copy</button><pre class="codes">1D1C83F6 4E59B881</pre><div class="count">1 line · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/weather_downpour.txt">plain file</a></div></div><ul><li>Use one weather code at a time.</li></ul><p class="how"><b>How it works:</b> Sets the weather the game is changing to (gWeather.nextWeather). Battles take rain, sun and sandstorm from the overworld weather.</p></div><figure><img src="media/codes/ruby/weather_downpour.png" alt="Weather: downpour: the proof screenshot" width="480" height="320" loading="lazy"><figcaption>With the code on, in Littleroot Town.</figcaption></figure></div>
<div class="codecard" id="weather_drought"><div><h3>Weather: drought<span class="tested">tested</span></h3><p class="sum">Harsh sun everywhere, and permanent sun in every battle.</p><div class="codebox"><p class="label">Code</p><button class="copy" type="button">Copy</button><pre class="codes">F270F9F4 2411AE18</pre><div class="count">1 line · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/weather_drought.txt">plain file</a></div></div><ul><li>Use one weather code at a time.</li></ul><p class="how"><b>How it works:</b> Sets the weather the game is changing to (gWeather.nextWeather). Battles take rain, sun and sandstorm from the overworld weather.</p></div><figure><img src="media/codes/ruby/weather_drought.png" alt="Weather: drought: the proof screenshot" width="480" height="320" loading="lazy"><figcaption>With the code on, in Littleroot Town.</figcaption></figure></div>
<div class="codecard" id="weather_fog"><div><h3>Weather: thick fog<span class="tested">tested</span></h3><p class="sum">Fog everywhere.</p><div class="codebox"><p class="label">Code</p><button class="copy" type="button">Copy</button><pre class="codes">9A5291D3 A9F9F35A</pre><div class="count">1 line · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/weather_fog.txt">plain file</a></div></div><ul><li>Use one weather code at a time.</li></ul><p class="how"><b>How it works:</b> Sets the weather the game is changing to (gWeather.nextWeather). Battles take rain, sun and sandstorm from the overworld weather.</p></div><figure><img src="media/codes/ruby/weather_fog.png" alt="Weather: thick fog: the proof screenshot" width="480" height="320" loading="lazy"><figcaption>With the code on, in Littleroot Town.</figcaption></figure></div>
<div class="codecard" id="new_day"><div><h3>New day on demand<span class="tested">tested</span></h3><p class="sum">Each time the game checks the clock (going through a door, for example), a new day begins: a new lottery number and another ticket, a new Mirage Island roll, the Shoal Cave items back, the daily berry gifts again.</p><div class="codebox"><p class="label">Code</p><button class="copy" type="button">Copy</button><pre class="codes">AD079B7C E460F818</pre><div class="count">1 line · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/new_day.txt">plain file</a></div></div><ul><li>Needs a working clock: the game must think at least a day has passed since you started.</li><li>Each new day counts all the time since the start, so Pokérus wears off (its stat boost stays).</li><li>Leave it off when you don&#x27;t need it: it keeps rerolling.</li></ul><p class="how"><b>How it works:</b> Holds the game&#x27;s day counter (VAR_DAYS) at zero, so the clock is always a day or more ahead of it and the day-change routine runs.</p></div><figure><img src="media/codes/ruby/new_day.png" alt="New day on demand: the proof screenshot" width="480" height="320" loading="lazy"><figcaption>Today&#x27;s ticket was already drawn, yet the clerk offers another draw: a new day has begun. Without the code she says &quot;Please come back tomorrow.&quot;</figcaption></figure></div>
<div class="codecard" id="instant_egg"><div><h3>Instant Day-Care egg, your choice of gender<span class="tested">tested</span></h3><p class="sum">The Day-Care Man always has an egg ready, and you choose its gender. On Ruby/Sapphire you also choose the ability; on Emerald, the nature too.</p><div class="codebox"><p class="label">Male, first ability</p><button class="copy" type="button">Copy</button><pre class="codes">73074786 05F5DD69</pre><div class="count">1 line · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/instant_egg_male_first_ability.txt">plain file</a></div></div><div class="codebox"><p class="label">Male, second ability</p><button class="copy" type="button">Copy</button><pre class="codes">ECB5D73A CD72D136</pre><div class="count">1 line · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/instant_egg_male_second_ability.txt">plain file</a></div></div><div class="codebox"><p class="label">Female, first ability</p><button class="copy" type="button">Copy</button><pre class="codes">43AA81F2 063BEA18</pre><div class="count">1 line · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/instant_egg_female_first_ability.txt">plain file</a></div></div><div class="codebox"><p class="label">Female, second ability</p><button class="copy" type="button">Copy</button><pre class="codes">8F12A8CA 81967F07</pre><div class="count">1 line · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/instant_egg_female_second_ability.txt">plain file</a></div></div><ul><li>You need two compatible Pokémon in the Day-Care.</li><li>Use one egg code at a time.</li><li>Ruby/Sapphire: nature and shininess come from a random half the code can&#x27;t touch.</li></ul><p class="how"><b>How it works:</b> Sets the Day-Care&#x27;s pending-egg personality. Ruby/Sapphire keep the low half (gender in the low byte, ability in bit 0); Emerald keeps all of it, nature included.</p></div><figure><img src="media/codes/ruby/instant_egg.png" alt="Instant Day-Care egg, your choice of gender: the proof screenshot" width="480" height="320" loading="lazy"><figcaption>The Day-Care Man hands over the egg. Its personality says male, first ability, as the code asks.</figcaption></figure></div>
<div class="codecard" id="daycare_lv100"><div><h3>Day-Care to Lv 100<span class="tested">tested</span></h3><p class="sum">Both Pokémon in the Day-Care come out at Lv 100, learning their moves on the way.</p><div class="codebox"><p class="label">Code</p><button class="copy" type="button">Copy</button><pre class="codes">4D106990 BCF20C55
13B7BE26 88EBDDE8</pre><div class="count">2 lines · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/daycare_lv100.txt">plain file</a></div></div><ul><li>The Day-Care charges for the levels: about ¥9,600 from Lv 5.</li></ul><p class="how"><b>How it works:</b> Sets both step counters to 1,640,000, the most experience any Pokémon needs for Lv 100. The game adds the steps as experience when you take them back.</p></div><figure><img src="media/codes/ruby/daycare_lv100.png" alt="Day-Care to Lv 100: the proof screenshot" width="480" height="320" loading="lazy"><figcaption>The Day-Care lady: a Lv 5 Zigzagoon &quot;has grown by 95&quot; levels.</figcaption></figure></div>
<div class="codecard" id="roamer_route101"><div><h3>Latios/Latias on Route 101<span class="tested">tested</span></h3><p class="sum">The roaming legendary stays on Route 101, where it turns up in about one wild encounter in four.</p><div class="codebox"><p class="label">Code</p><button class="copy" type="button">Copy</button><pre class="codes">BB774561 B5CD2DFD</pre><div class="count">1 line · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/roamer_route101.txt">plain file</a></div></div><ul><li>It must already be roaming (after the Elite Four and the TV news).</li></ul><p class="how"><b>How it works:</b> Holds the roamer&#x27;s location (map group 0, map 16) on Route 101; the game moves it every time you change maps.</p></div><figure><img src="media/codes/ruby/roamer_route101.png" alt="Latios/Latias on Route 101: the proof screenshot" width="480" height="320" loading="lazy"><figcaption>A wild Latios on Route 101.</figcaption></figure></div>
<div class="codecard" id="mass_outbreak"><div><h3>Mass outbreak of a rare Pokémon on Route 101<span class="tested">tested</span></h3><p class="sum">Start a mass outbreak (the kind the TV announces) of a Pokémon you&#x27;d never normally find, with moves you choose: every wild encounter on Route 101 becomes it.</p><div class="codebox"><p class="label">Eevee</p><button class="copy" type="button">Copy</button><pre class="codes">4DA2AF0A E32A8C6E
E3A178D8 6615B64C
CC0B3A88 140BB867
2D408DF1 69ED5371
3BDDAAD4 5DEBE3DC
D836006C 905D3703
0DC0B440 9E56A46A
41ABAB7C FC2FE80D
667C7399 95BBFCC8</pre><div class="count">9 lines · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/mass_outbreak_eevee.txt">plain file</a></div></div><div class="codebox"><p class="label">Bagon that knows Dragon Dance</p><button class="copy" type="button">Copy</button><pre class="codes">1005305A A2FA54D1
E3A178D8 6615B64C
CC0B3A88 140BB867
CEB8B8C3 2083CAC4
60B02E29 FDF031ED
4FBA0219 883AE35F
9C80B9C3 9384CE8A
41ABAB7C FC2FE80D
667C7399 95BBFCC8</pre><div class="count">9 lines · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/mass_outbreak_bagon_that_knows_dragon_dance.txt">plain file</a></div></div><div class="codebox"><p class="label">Beldum</p><button class="copy" type="button">Copy</button><pre class="codes">19279E15 39227E3A
E3A178D8 6615B64C
CC0B3A88 140BB867
4807E978 01BD8F70
4709467F 53046001
4D293CCB 1EE72571
C9D70595 239B916D
41ABAB7C FC2FE80D
667C7399 95BBFCC8</pre><div class="count">9 lines · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/mass_outbreak_beldum.txt">plain file</a></div></div><div class="codebox"><p class="label">Larvitar that knows Dragon Dance</p><button class="copy" type="button">Copy</button><pre class="codes">971CB0F0 46D476DA
E3A178D8 6615B64C
CC0B3A88 140BB867
F26EF690 1E7F251B
39428DA3 F55B1FE3
E0D390FC F4050E0F
624163AF F670D90C
41ABAB7C FC2FE80D
667C7399 95BBFCC8</pre><div class="count">9 lines · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/mass_outbreak_larvitar_that_knows_dragon_dance.txt">plain file</a></div></div><ul><li>Use one outbreak code at a time.</li><li>They&#x27;re Lv 5, so they&#x27;re easy to catch with your first Poké Balls.</li><li>Bagon and Larvitar already know Dragon Dance, which they&#x27;d normally only get by breeding.</li></ul><p class="how"><b>How it works:</b> Writes the game&#x27;s own mass-outbreak record: species, map, level, four moves, the chance per encounter (100%) and a day left. The game&#x27;s wild-encounter code does the rest.</p></div><figure><img src="media/codes/ruby/mass_outbreak.png" alt="Mass outbreak of a rare Pokémon on Route 101: the proof screenshot" width="480" height="320" loading="lazy"><figcaption>The first wild Pokémon on Route 101 with the Eevee code: an Eevee, with the moves the code gave it.</figcaption></figure></div>
<div class="codecard" id="caves_lit"><div><h3>Dark caves lit without Flash<span class="tested">tested</span></h3><p class="sum">Dark caves like Granite Cave are lit as if you&#x27;d used Flash, without needing the HM or a Pokémon to carry it.</p><div class="codebox"><p class="label">Code</p><button class="copy" type="button">Copy</button><pre class="codes">36474AA5 D44D5072
FE10AEB8 A6F14F93</pre><div class="count">2 lines · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/caves_lit.txt">plain file</a></div></div><ul><li>It only acts on cave maps.</li></ul><p class="how"><b>How it works:</b> A dark cave is drawn with a window: inside the light circle every layer shows, outside it only a black one. On cave maps (the map header&#x27;s cave flag) the code sets the outside of the window (WINOUT) to show every layer too. Just holding the save&#x27;s flash level at 0 isn&#x27;t enough: the darkness is set up as the map loads.</p></div><figure><img src="media/codes/ruby/caves_lit.png" alt="Dark caves lit without Flash: the proof screenshot" width="480" height="320" loading="lazy"><figcaption>Granite Cave B1F, which is pitch black without Flash (95% of the screen; 0% with the code).</figcaption></figure></div>
<div class="codecard" id="bike_run_indoors"><div><h3>Bike and run indoors<span class="tested">tested</span></h3><p class="sum">Ride your bike and use the Running Shoes inside buildings: Pokémon Centers, the Department Store, gyms.</p><div class="codebox"><p class="label">Code</p><button class="copy" type="button">Copy</button><pre class="codes">AEDBDB49 80B64D08
60FE0F0B 57C51C5C</pre><div class="count">2 lines · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/bike_run_indoors.txt">plain file</a></div></div><ul><li>Ruby/Sapphire: the game treats buildings like towns while it&#x27;s on, so Fly and Dig work indoors too.</li></ul><p class="how"><b>How it works:</b> Ruby/Sapphire only ban the bike and running shoes on maps of the indoor type, so the code makes indoor maps count as towns. Emerald has a permission byte in its map header (bike, escape, running), which the code sets on indoor maps.</p></div><figure><img src="media/codes/ruby/bike_run_indoors.png" alt="Bike and run indoors: the proof screenshot" width="480" height="320" loading="lazy"><figcaption>On the Mach Bike inside Professor Birch&#x27;s lab. Without the code the game won&#x27;t let you get on.</figcaption></figure></div>
<div class="codecard" id="day_and_night"><div><h3>Day and night<span class="tested">tested</span></h3><p class="sum">Ruby, Sapphire and Emerald have a real-time clock but no day and night. With this code the world grows dark from 7 pm to 6 am, by the game&#x27;s own clock.</p><div class="codebox"><p class="label">Code</p><button class="copy" type="button">Copy</button><pre class="codes">8EA680A8 F7B1B417
AC61E9EC 3D3D18CB
A3210252 A0C01289
1CC001A6 E87B1198
7F87E5B7 B4976B64
0AE21363 7B495C81
AC61E9EC 3D3D18CB
A3210252 A0C01289
88849D68 F45A6EA6
7F87E5B7 B4976B64</pre><div class="count">10 lines · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/day_and_night.txt">plain file</a></div></div><ul><li>Text boxes stay bright, so you can still read everything.</li><li>It dims everything at night, indoors too, and some battle effects look different at night.</li></ul><p class="how"><b>How it works:</b> Reads the hour from the game&#x27;s clock (gLocalTime). After 18:59 or before 06:00 it sets the GBA&#x27;s blending to darken (BLDCNT, BLDY 7 of 16) and lets effects show inside the overworld&#x27;s windows (WININ), every frame.</p></div><figure><img src="media/codes/ruby/day_and_night.png" alt="Day and night: the proof screenshot" width="480" height="320" loading="lazy"><figcaption>Littleroot Town at 22:00 by the game&#x27;s clock. Without the code it looks the same as at noon.</figcaption></figure></div>
<div class="codecard" id="littleroot_healer"><div><h3>A healer in Littleroot Town<span class="tested">tested</span><span class="tested" title="3 December 2026, Ruby USA rev 1 (lab session 42): he healed the party">on real hardware</span></h3><p class="sum">The boy who walks about outside Professor Birch&#x27;s lab in Littleroot Town heals your whole team, like a Pokémon Center, whenever you talk to him.</p><div class="codebox"><p class="label">Code</p><button class="copy" type="button">Copy</button><pre class="codes">8BB42CCB ACED96CA
544BCCE8 7D218199
1BA51CE4 763AFC62
BEB5A547 B9E2C8B1
2B205EB8 45AED0B4
8EFFC62D 9E09D47A
68EDCD35 EFC4570C
C2946947 89422BFA
DE8C2F34 3A4815B7
AF529DB9 A6726CE2
D97D8247 3B613E38
8554F88F B18B1920
D3E2B03A 186D3CD3
26D446DC B170C273
81DBFF77 AE079978
D0D5FC42 35CC938A
D3411F5C 086ADD38
DAFBDBC1 5303F0D4
0B5F48CE 4E22167B
D8FF6FD4 AFEBDB10
F7BF9D81 79122E7A
6EAAD21A 3AD72509
041EA37C 73E5DCE4
F814FC3C E0D2F8F6
0F3D2BD9 B455BBAB
1B6423B9 EDAA769A
A09A2387 461ACAEB
BFF9FF6D 63469BA6
D39EB6A1 32873840
AF635D3A 9B7C8807
FEA1B217 2E20FE0B
1BF59F64 67F8AED3
D52D2512 16DDFCF2</pre><div class="count">33 lines · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/littleroot_healer.txt">plain file</a></div></div><ul><li>Littleroot is one Fly away from almost anywhere once you have Fly.</li><li>While it&#x27;s on, he heals instead of his usual line.</li></ul><p class="how"><b>How it works:</b> A short game script in memory the game never uses: two messages around the game&#x27;s own HealPlayerParty special. The boy&#x27;s script is pointed at it while you&#x27;re in Littleroot.</p></div><figure><img src="media/codes/ruby/littleroot_healer.png" alt="A healer in Littleroot Town: the proof screenshot" width="480" height="320" loading="lazy"><figcaption>The boy has just healed a team whose lead was down to 1 HP: it&#x27;s back to full.</figcaption></figure></div>
<div class="codecard" id="lottery_jackpot"><div><h3>Win the lottery jackpot (your own code)<span class="tested">tested</span></h3><p class="sum">The Lilycove lottery&#x27;s ticket number becomes your Trainer ID, so every Pokémon you caught yourself matches all five digits: the jackpot, a Master Ball, every time you draw.</p><div class="codebox gen" data-addr="02226B0A" data-base="00000000"><label for="tid_ruby_lottery_jackpot">Your Trainer ID</label><input id="tid_ruby_lottery_jackpot" inputmode="numeric" maxlength="5" placeholder="e.g. 12345"><p class="genmsg"></p><p class="label">Your code</p><button class="copy" type="button" style="top:auto;margin-top:-30px">Copy</button><pre class="codes">(type your Trainer ID above)</pre><div class="count">1 line, made in your browser</div></div><ul><li>Type your Trainer ID (IDNo. on your Trainer Card) to make your code.</li><li>One draw a day: add the New day code to draw again straight away.</li></ul><p class="how"><b>How it works:</b> The lottery compares the last digits of its number (VAR_LOTTERY_RND_L) with each of your Pokémon&#x27;s OT ID. The code sets the number to your ID.</p></div><figure><img src="media/codes/ruby/lottery_jackpot.png" alt="Win the lottery jackpot (your own code): the proof screenshot" width="480" height="320" loading="lazy"><figcaption>With the code made from TESTER&#x27;s Trainer ID, the lottery clerk: all five digits matched, the jackpot.</figcaption></figure></div>
<div class="codecard" id="roaming_legendary"><div><h3>A roaming legendary of your choice on Route 101<span class="tested">tested</span><span class="tested" title="3 December 2026, Ruby USA rev 1 (lab session 42): Mew on the 5th battle on Route 101 (the code on its own)">on real hardware</span></h3><p class="sum">Turn the roaming-Pokémon slot on from the very start and fill it with a Pokémon you can&#x27;t normally find in the game: Mew, Celebi, Jirachi, Deoxys, Lugia or Ho-Oh, roaming Route 101 at Lv 30.</p><div class="codebox"><p class="label">Mew</p><button class="copy" type="button">Copy</button><pre class="codes">53CE2794 9A59146D
C820E270 63EE0789
1AAEF43D 37EAAC67
4A90896A 636F8E89
5D71FA1E 45F21769
BB774561 B5CD2DFD</pre><div class="count">6 lines · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/roaming_legendary_mew.txt">plain file</a></div></div><div class="codebox"><p class="label">Celebi</p><button class="copy" type="button">Copy</button><pre class="codes">53CE2794 9A59146D
C820E270 63EE0789
9C3F061C 89E7E7BD
4A90896A 636F8E89
5D71FA1E 45F21769
BB774561 B5CD2DFD</pre><div class="count">6 lines · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/roaming_legendary_celebi.txt">plain file</a></div></div><div class="codebox"><p class="label">Jirachi</p><button class="copy" type="button">Copy</button><pre class="codes">53CE2794 9A59146D
C820E270 63EE0789
9341700A 8480CBCE
4A90896A 636F8E89
5D71FA1E 45F21769
BB774561 B5CD2DFD</pre><div class="count">6 lines · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/roaming_legendary_jirachi.txt">plain file</a></div></div><div class="codebox"><p class="label">Deoxys</p><button class="copy" type="button">Copy</button><pre class="codes">53CE2794 9A59146D
C820E270 63EE0789
B23CB3E2 090051D3
4A90896A 636F8E89
5D71FA1E 45F21769
BB774561 B5CD2DFD</pre><div class="count">6 lines · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/roaming_legendary_deoxys.txt">plain file</a></div></div><div class="codebox"><p class="label">Lugia</p><button class="copy" type="button">Copy</button><pre class="codes">53CE2794 9A59146D
C820E270 63EE0789
E8851740 07A84094
4A90896A 636F8E89
5D71FA1E 45F21769
BB774561 B5CD2DFD</pre><div class="count">6 lines · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/roaming_legendary_lugia.txt">plain file</a></div></div><div class="codebox"><p class="label">Ho-Oh</p><button class="copy" type="button">Copy</button><pre class="codes">53CE2794 9A59146D
C820E270 63EE0789
11CDD8ED 45DDBA51
4A90896A 636F8E89
5D71FA1E 45F21769
BB774561 B5CD2DFD</pre><div class="count">6 lines · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/roaming_legendary_ho_oh.txt">plain file</a></div></div><ul><li>Use one at a time. Don&#x27;t use it together with the Latios/Latias code: they share the same slot.</li><li>It turns up in about one wild encounter in four on Route 101. Bring Poké Balls.</li><li>If you catch it, the code brings it straight back, so turn it off once you have what you wanted.</li><li>Replaces the real roaming Latios or Latias while it&#x27;s on.</li></ul><p class="how"><b>How it works:</b> Writes the game&#x27;s own roamer record (species, level, IVs, personality, HP, &#x27;active&#x27;) and holds its location on Route 101. The game creates the wild Pokémon from that record.</p></div><figure><img src="media/codes/ruby/roaming_legendary.png" alt="A roaming legendary of your choice on Route 101: the proof screenshot" width="480" height="320" loading="lazy"><figcaption>The Mew code: a wild Mew, Lv 30 at full HP, on Route 101 in a brand-new game.</figcaption></figure></div>
<div class="codecard" id="rematch_anytime"><div><h3>Trainer rematches whenever you like<span class="tested">tested</span><span class="tested" title="3 December 2026, Ruby USA rev 1 (lab session 42): a beaten youngster battled again with his Lv 28-30 rematch team">on real hardware</span></h3><p class="sum">Every trainer who has a rematch team is always ready for one: talk to a trainer you&#x27;ve already beaten and they battle you again with their next, stronger team.</p><div class="codebox"><p class="label">Code</p><button class="copy" type="button">Copy</button><pre class="codes">2320057D BA7E838A
2CE269D5 F7951779
2B5492C2 F31B87D7
997EB46E 0A331587
96E56B4B 710F8716
FF48E7F6 DDA6E2F5
E2B6AD0F B27E7934
9A5E796D EDE74BFA
935E82E9 49AEF8A0
9DFC0DDA 371DF1A5
21737425 9CE3B742
8650704F F35DDDC3
F18B6EA8 AB77B1E7
4DF69841 E5127276
5A81E1B4 267AF711</pre><div class="count">15 lines · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/rematch_anytime.txt">plain file</a></div></div><ul><li>They move up a team each time you beat them, the same way the game&#x27;s own rematches do, up to their fifth and strongest team.</li><li>Good for EXP and prize money, and for seeing trainers&#x27; late-game teams early.</li><li>Gym leaders and the Elite Four aren&#x27;t affected.</li></ul><p class="how"><b>How it works:</b> The save keeps one &#x27;wants a rematch&#x27; byte per trainer in the rematch table (the one the PokéNav&#x27;s Trainer&#x27;s Eye or Match Call reads). Normally the game sets one at random now and then as you walk; the code keeps them all set, so the trainer&#x27;s own script always goes down its rematch branch.</p></div><figure><img src="media/codes/ruby/rematch_anytime.png" alt="Trainer rematches whenever you like: the proof screenshot" width="480" height="320" loading="lazy"><figcaption>Youngster Calvin on Route 102, already beaten, battles again with his second team. Without the code he just says you should have told him you were strong.</figcaption></figure></div>
<div class="codecard" id="feebas_fixed"><div><h3>Feebas on six known tiles of Route 119<span class="tested">tested</span></h3><p class="sum">Feebas only lives on six water tiles of Route 119, and normally nobody knows which. This code fixes them to the six marked on the map below, every one of which you can fish from the riverbank: no Surf needed.</p><div class="codebox"><p class="label">Code</p><button class="copy" type="button">Copy</button><pre class="codes">65889614 CFB2745C</pre><div class="count">1 line · <a href="https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/codes/ruby_sapphire/feebas_fixed.txt">plain file</a></div></div><ul><li>Any rod works. On a marked tile about half your bites are Feebas (the game&#x27;s own odds); the rest are the route&#x27;s usual fish.</li><li>Stand on the bank square shown for each tile and face the water. The tiles are the same in Ruby, Sapphire and Emerald.</li><li>Feebas evolves into Milotic when its Beauty is high: feed it dry Pokéblocks (Blue ones help).</li></ul><p class="how"><b>How it works:</b> The game works out Feebas&#x27;s tiles from a seed: the random number stored with Dewford Town&#x27;s trendy phrase, which changes whenever the phrase does. The code holds that number at one we picked by running the game&#x27;s own tile algorithm on Route 119&#x27;s map for every possible seed, so the six tiles never move.</p><figure class="map"><img src="media/codes/ruby/feebas_fixed_map.png" width="1120" height="320" alt="Route 119 with the six Feebas tiles marked" loading="lazy"><figcaption>Route 119 on its side: north (towards Fortree) on the left, south (Route 118) on the right. Red: the six Feebas tiles, numbered north to south. White: the bank square to stand on, facing the red tile next to it.</figcaption></figure></div><figure><img src="media/codes/ruby/feebas_fixed.png" alt="Feebas on six known tiles of Route 119: the proof screenshot" width="480" height="320" loading="lazy"><figcaption>Tile 1, fished with the Old Rod from the bank. Without the code: nine bites there, all Magikarp and Tentacool.</figcaption></figure></div>

## How these were tested

Each code was run the way you'd run it, on the [Virtual DUO](virtual-duo.html): the real game in an emulated MAX DUO, started with the encrypted code through **Datel's own code engine**. The test save (trainer TESTER) is continued right where the code matters, and the test does what a player would: walk up, talk, choose, battle. It checks the game's memory, then keeps the screenshot you see. A code gets the *tested* badge only when that check passes. Where something could happen without the code, like a real new day, there's also a control run without it.

A code marked *on real hardware* has also run on a real MAX DUO with a real cartridge; hover over the badge for when and how. The rest are tested on the Virtual DUO only so far.

The tools are in the repository: `tools/codes/codebook.py` (every code), `proof.py` (the tests) and `pages.py` (this page). The plain code files are in [codes/ruby_sapphire](https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/tree/main/codes/ruby_sapphire). With a MAX DUO, `python duo_codes.py launch FILE --write-block` starts the game with any of them from the PC.
