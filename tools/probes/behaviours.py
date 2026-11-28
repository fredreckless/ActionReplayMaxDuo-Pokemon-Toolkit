#!/usr/bin/env python3
"""Every behaviour the simulated DUO models (or should), where the knowledge comes from, and whether
the simulator has been checked against the real DUO on it.

    python tools/probes/behaviours.py            # the table and the score
    python tools/probes/behaviours.py --write    # also docs/SIMULATOR_ACCURACY.md (with lab/sim_accuracy.md)

source:  measured (a lab session read it on the real DUO) | datel-code (Datel's firmware plainly does
         it) | guess (our assumption)
status:  checked (sim_vs_hw or a test compares the model with hardware results, and they agree)
         disagrees (hardware results contradict the model) | modelled (in the model, not yet checked
         against hardware) | missing (not in the model)
probe:   the session-32 probe that settles it, if any
"""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

B = [
    # id, behaviour, source, status, probe, where in the model
    ("flash-size", "DUO flash is 512 KB, mirrored once below 1 MB, open bus above", "measured (session 1)", "modelled", "p_mirror", "duocore.c FLASH_SIZE/MIRROR_END"),
    ("flash-id", "SST 39VF400A answers ID BF/2780 in software-ID mode", "measured", "modelled", "", "duocore.c FLASH_ID"),
    ("flash-cmds", "SST command set (program, sector/block/chip erase, ID)", "datasheet", "modelled", "", "duocore.c 271-330"),
    ("overlay", "Header 0x08000020-0x9F reads zero in every mapping and width", "measured (sessions 3, 3b)", "checked", "", "duocore.c OVERLAY_LO/HI"),
    ("mapreg-read", "0x0800009C reads F0 0F", "measured", "checked", "", "duocore.c MAPREG_READ"),
    ("overlay-mirror", "Does the overlay repeat in the flash's mirror at 0x08080000?", "guess (model says no)", "modelled", "p_mirror", "duocore.c"),
    ("maps", "Mapping 0x0120 = DUO; 0x0101/0x0007/0x0001 = game", "measured", "checked", "", "duocore.c mapped"),
    ("map-0067", "Mapping 0x0067 opens a code window at 0x09FE0400", "datel-code", "missing", "p_window (read side)", "-"),
    ("open-bus", "Above the cartridge the GBA reads the address bits (open bus)", "measured (session 3)", "checked", "p_busmap", "hwsim.open_bus"),
    ("rom-end", "Game ROM: data, FF padding to 16 MB, open bus from 16 MB", "measured (sessions 3, 4)", "checked", "p_mirror", "hwsim.make_game_rom"),
    ("waitcnt-game", "2-cycle first access corrupts game ROM reads (Ruby)", "measured (session 3)", "modelled", "p_waitcnt", "duocore.c too_fast"),
    ("waitcnt-duo", "Which wait states the DUO's own flash tolerates", "unknown", "missing", "p_waitcnt", "-"),
    ("save-sleep", "Save chip sleeps after every swap-in; any ROM read wakes it", "measured (early, session 1)", "checked", "", "duocore.c awake"),
    ("save-8bit", "Save area is an 8-bit bus: wide reads repeat the byte", "measured (session 5)", "modelled", "", "duocore.c save read"),
    ("save-ids", "Sanyo 62/13, Macronix C2/09, SST BF/D4 IDs in ID mode", "measured (Sanyo)", "checked", "", "duocore.c SAVE_IDS"),
    ("sanyo-exit", "Sanyo leaves ID mode on a single F0; AA-55-F0 did not within a 0x400 wait", "measured (lab probe, test 1)", "disagrees", "p_idexit", "duocore.c 396-422 (exits at once)"),
    ("save-banks", "128 KB Flash banks switched with AA-55-B0 then the bank number", "datasheet + games", "modelled", "", "duocore.c bank"),
    ("eeprom", "EEPROM saves", "-", "missing", "", "-"),
    ("link-strobes", "LINK_IN/OUT: byte in bits 0-7, strobe bit 8, strict turn-taking", "measured + datel-code", "checked", "", "duocore.c 475-520"),
    ("usb-hold", "The USB chip holds one packet with the GBA off", "measured (session 2b)", "modelled", "", "hwsim"),
    ("usb-timing", "~9 ms per packet; 2.6 s fixed per run", "measured (session 9)", "missing", "usb, speed_*", "- (instant)"),
    ("garble", "First bytes after a start-up occasionally garbled (2 of 30+)", "measured (sessions 6-7)", "missing", "p_garble", "-"),
    ("variant", "0x09FE0160 reads 0 on this DUO", "measured", "checked", "p_regs", "duocore.c REG_0160"),
    ("e140", "0x09FFE140 reads 0xF0A0; Datel writes 0x0FF0", "measured + datel-code", "checked", "p_regs", "duocore.c REG_E140"),
    ("at-switch", "AR switch on LINK_IN bits 13-14 (variant 0)", "datel-code + seen on hardware", "modelled", "p_switch", "duocore.c AT_SWITCH_ON"),
    ("ar-button", "AR button on LINK_IN bit 10 (clear = pressed)", "datel-code", "missing", "p_switch", "-"),
    ("spi", "DS card save chip over SPI on LINK_OUT 10-12 / LINK_IN 12", "datel-code", "missing", "p_switch (DS card in/out)", "-"),
    ("ctrl-regs", "The other 20 control registers: read-back values", "unknown", "missing", "p_regs", "- (reads 0)"),
    ("ctrl-decode", "Which address bits the Actel decodes in 0x09FE0000-0x09FFFFFF", "unknown", "missing", "p_decode", "-"),
    ("patch-slots", "Four address/value slots (ROM patch hardware?)", "datel-code (interpretation)", "missing", "p_regs (read side only)", "-"),
    ("flash-gaps", "0x0802EAC4-0x0802FFFF and 0x0803C000-0x0803FFFF contents", "unknown", "missing", "p_flash", "-"),
    ("bus-other", "Nothing else mapped in the cartridge space", "partly measured (session 3)", "modelled", "p_busmap", "hwsim"),
]


def table():
    from collections import Counter
    c = Counter(b[3] for b in B)
    lines = ["| Behaviour | Source | Status | Settled by |", "|---|---|---|---|"]
    order = {"disagrees": 0, "missing": 1, "modelled": 2, "checked": 3}
    for b in sorted(B, key=lambda b: (order[b[3]], b[0])):
        lines.append(f"| {b[1]} | {b[2]} | **{b[3]}** | {b[4] or '-'} |")
    score = (f"{len(B)} behaviours: {c['checked']} checked against hardware, {c['modelled']} modelled but not yet "
             f"checked, {c['missing']} missing, {c['disagrees']} where hardware disagrees with the model.")
    return score, "\n".join(lines)


def main():
    score, tab = table()
    print(score + "\n\n" + tab)
    if "--write" in sys.argv:
        acc = os.path.join(ROOT, "lab", "sim_accuracy.md")
        replay = open(acc, encoding="utf-8").read().split("\n", 2)[2] if os.path.exists(acc) else "_run tools/probes/sim_vs_hw.py --write_\n"
        doc = ("# How accurate is the simulated DUO?\n\n"
               "The simulator (`virtual/core/duocore.c`, driven by `tests/hwsim.py` and the Virtual DUO) is only as good as\n"
               "the hardware facts behind it. This page keeps score: every behaviour, where the knowledge comes from, and\n"
               "whether the model has been compared with the real DUO. Made by `tools/probes/behaviours.py --write`.\n\n"
               f"**{score}**\n\n{tab}\n\n"
               "## Replaying the real lab results\n\n" + replay +
               "\n## What the hardware runs will change\n\n"
               "Session 32 (`tools/probes/README.md`) is aimed at every *missing*, *modelled* and *disagrees* line with a probe\n"
               "named above. Once it has run, `sim_vs_hw.py` replays its results too, the model is corrected where they\n"
               "differ, and the corrected lines move to *checked*.\n")
        open(os.path.join(ROOT, "docs", "SIMULATOR_ACCURACY.md"), "w", encoding="utf-8").write(doc)
        print("\n-> docs/SIMULATOR_ACCURACY.md")


if __name__ == "__main__":
    main()
