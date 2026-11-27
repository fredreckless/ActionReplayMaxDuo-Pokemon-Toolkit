---
title: Installing the tools
section: Getting started
order: 2
summary: Download the project, install its Python helpers and let Windows talk to the DUO with Zadig.
---
<ol class="steps">
<li><strong>Download the project.</strong> On GitHub: <strong>Code → Download ZIP</strong>, and unzip it anywhere.</li>
<li><strong>Install the helpers.</strong> Open a command prompt in the folder and run <code>pip install -r requirements.txt</code>.</li>
<li><strong>Let Windows talk to the DUO</strong> (one time only). Plug the DUO in and switch its GBA on. Open <a href="https://zadig.akeo.ie/">Zadig</a>, choose <strong>Options → List All Devices</strong>, pick the device with USB ID <strong>05FD DAAE</strong>, choose <strong>WinUSB</strong> and click <strong>Install Driver</strong>.</li>
<li><strong>Install the firmware</strong>: <a href="firmware.html">next page</a>.</li>
</ol>

<div class="note">Why Zadig? Datel's own drivers are 32-bit and unsigned, so current Windows won't load them.
The toolkit talks to the DUO through Windows' generic WinUSB driver instead (<a href="history.html">how this started</a>).</div>

## The folders beside the tools

The tools create these as you use them. None of them is ever uploaded to GitHub (`.gitignore`):

| Folder | What lands there |
|---|---|
| `saves\` | your save backups, one folder per game |
| `received\` | Pokémon and cards a game sent the DUO |
| `records\`, `bases\` | Record Mixing results: whole records and Secret Bases |
| `battles\` | the record of every link battle |
| `logs\` | what each run printed; `logs\latest.log` is the one to send if something goes wrong |
| `roms\` | your own ROMs, if you want the tools to use the games' own text and graphics |
