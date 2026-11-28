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
    ("flash-size", "DUO flash is 512 KB, mirrored once below 1 MB (a full copy; only the mapping register differs), open bus above", "measured (sessions 1, 32, 37b)", "checked", "p_mirror, s37_fullmirror", "duocore.c FLASH_SIZE/MIRROR_END"),
    ("flash-id", "SST 39VF400A answers ID BF/2780 in software-ID mode", "measured (October)", "modelled", "", "duocore.c FLASH_ID"),
    ("flash-cmds", "SST command set (program, sector/block/chip erase, ID)", "datasheet", "modelled", "", "duocore.c 271-330"),
    ("flash-gaps", "After the image (0x0802EAC4-0x0802FFFF) the flash holds zeros; 0x0803C000-0x0803FFFF is 99% blank", "measured (session 32)", "modelled", "p_flash", "contents come from the flash image used"),
    ("overlay", "Header 0x08000020-0x9F reads zero in every mapping and width", "measured (sessions 3, 3b)", "checked", "", "duocore.c OVERLAY_LO/HI"),
    ("mapreg-read", "0x0800009C reads F0 0F; its mirror 0x0808009C reads 00 00", "measured (sessions 3, 33)", "checked", "s33_overlay", "duocore.c MAPREG_READ"),
    ("maps", "Mapping 0x0120 = DUO; 0x0101/0x0007/0x0001 = game", "measured", "checked", "", "duocore.c mapped"),
    ("map-0067", "Mapping 0x0067 shows the AR block (DUO flash 0x08020000) at 0x09FE0000 from 0x0200 up, with LINK and 0x0180/0x01A0 still answering; switching 0x0007<->0x0067 keeps the save chip awake", "datel-code (Datel's engine runs on the model)", "modelled", "live view stage B/D", "duocore.c (AR block window)"),
    ("overlay-block", "The header overlay shows the AR block's +0x20 (the trampoline) - zeros while no codes are set", "datel-code; consistent with sessions 32-34", "modelled", "live view stage B", "duocore.c overlay"),
    ("open-bus", "Above the cartridge the GBA reads the address bits; 8- and 16-bit reads by halfword", "measured (sessions 3, 33)", "checked", "s33_openbus", "duocore.c open_bus"),
    ("open-bus-32", "A 32-bit read of open bus repeats the low halfword", "measured (session 33)", "disagrees", "s33_openbus", "duocore.c (fixed); tests/hwsim.py renders open bus as memory, so 32-bit reads there still differ"),
    ("rom-end", "Game ROM: data, FF padding to 16 MB, open bus from 16 MB (Ruby also has small non-FF islands near 13-14 MB)", "measured (sessions 3, 4, 32)", "checked", "p_busmap", "hwsim.make_game_rom"),
    ("waitcnt-game", "2-cycle first access flips a single bit (bit 1) in a few bytes of some pages; the same pages fail most passes with the same wrong result, others only sometimes; 3-cycle (0x4317) is clean", "measured (sessions 3, 32-37)", "modelled", "s35_waitfast, s37_faultrep", "duocore.c too_fast (bit 1, fixed positions: an approximation)"),
    ("waitcnt-duo", "The DUO's own flash reads correctly at every ROM wait state, prefetch on or off", "measured (sessions 32, 33)", "checked", "", "duocore.c (no fault modelled)"),
    ("save-sleep", "Save chip sleeps after every swap-in; any ROM read wakes it", "measured (early, sessions 1, 33)", "checked", "", "duocore.c awake"),
    ("save-8bit", "Save area is an 8-bit bus: 16-bit reads give each byte twice, 32-bit four times", "measured (sessions 5, 37)", "checked", "s37_save8", "duocore.c save read (flagged as a toolkit bug)"),
    ("save-mirror", "The save chip repeats every 64 KB through 0x0E000000-0x0FFFFFFF", "measured (session 37b)", "checked", "s37b_savemirror", "tests/hwsim.py save mirrors (MMIO)"),
    ("save-idle", "Left mapped, the save chip stays awake (8 s idle); only remapping puts it to sleep", "measured (session 37)", "checked", "s37_sleep", "duocore.c awake"),
    ("save-ids", "In ID mode the chip reads ID, 00, 00 repeating (Sanyo 62 13 00 00)", "measured (sessions 32, 33)", "checked", "", "duocore.c SAVE_IDS"),
    ("sanyo-exit", "Sanyo ignores AA-55-F0 (seven waits up to 0x40000) and leaves ID mode on a lone F0 at any address", "measured (test 1, sessions 32, 33)", "checked", "p_idexit, s33_reset", "duocore.c save_write"),
    ("id-persist", "ID mode survives remapping; the chip still sleeps until a ROM read", "measured (session 33)", "checked", "s33_idpersist", "duocore.c"),
    ("save-banks", "128 KB Flash banks switched with AA-55-B0 then the bank number; the bank survives remapping and a DUO restart", "measured (sessions 34, 35)", "checked", "s34_banks, s35_bank1", "duocore.c bank"),
    ("id-restart", "ID mode survives a DUO restart (the cartridge isn't power-cycled)", "measured (session 35)", "checked", "s35_idon", "duocore.c"),
    ("save-wake-now", "The save chip answers straight after the wake read, no pause needed", "measured (session 34)", "checked", "s34_wake", "duocore.c awake"),
    ("eeprom", "EEPROM saves", "-", "missing", "", "-"),
    ("link-strobes", "LINK_IN/OUT: byte in bits 0-7, strobe bit 8, strict turn-taking", "measured + datel-code", "checked", "", "duocore.c 475-520"),
    ("linkin-static", "LINK_IN doesn't flicker at rest (4,000 samples at full speed)", "measured (session 35)", "checked", "s35_linkfast", "duocore.c"),
    ("linkin-rest", "LINK_IN reads 0xF5xx at rest with the switch ON: bits 10 (button up), 12 (serial in), 13-14 (switch), 15 high", "measured (sessions 32, 33)", "checked", "p_regs, p_switch", "duocore.c LINK_IN_REST"),
    ("linkin-alias", "LINK_IN also reads at 0x09FE01C2", "measured (session 32)", "checked", "p_decode", "duocore.c"),
    ("linkout-read", "LINK_OUT reads 0x0002, not the GBA's last write", "measured (sessions 32, 33)", "checked", "p_regs, s33_ctrlwatch", "duocore.c"),
    ("usb-hold", "The USB chip holds one packet with the GBA off", "measured (session 2b, session 32 start-up)", "modelled", "", "hwsim"),
    ("usb-desc", "USB 1.1 'Datel' / 'GBA Link', bus-powered 100 mA, IN 10 ms / OUT 1 ms; string requests beyond the two it has can knock it off the bus", "measured (sessions 32, 36)", "missing", "usb, usb_deep", "- (hwsim has no USB descriptors)"),
    ("usb-timing", "~8 ms per packet each way (~16 ms round trip, Reckless); Datel's HELLO answered in ~40 ms (its main loop); ~3 s fixed per lab run", "measured (sessions 32, 36)", "missing", "usb_deep, speed_*", "- (instant)"),
    ("garble", "First bytes after a start-up garbled twice in October (of 30+); none in November: 0 of 224 header reads after 24 restarts", "measured (sessions 6-7, 32, 33, 37)", "checked", "s37_garble", "- (not modelled; not seen since)"),
    ("restart-time", "A DUO restart answers HELLO again after 0.50 s (ten of ten)", "measured (session 37)", "missing", "pc_soak", "- (instant)"),
    ("usb-soak", "1,000 version queries and 300 HELLOs with no errors; long streams repeat byte for byte", "measured (session 37)", "checked", "pc_soak, s37_stream_*", "hwsim (no errors modelled)"),
    ("variant", "0x09FE0160 reads 0 on this DUO", "measured", "checked", "p_regs", "duocore.c"),
    ("e140", "0x09FFE140 is not a readable register: it reads as open bus (0xF0A0); Datel writes 0x0FF0 to it", "measured (session 32) + datel-code", "checked", "p_decode", "duocore.c (open bus)"),
    ("reg-0080", "0x09FE0080 reads 0x0FF0 at rest", "measured (sessions 32, 33)", "checked", "p_regs", "duocore.c REG_0080"),
    ("ctrl-regs", "The other decoded registers (0x09FE0000-0x01FF) read 0 at rest and stay still", "measured (sessions 32, 33)", "checked", "p_regs, s33_ctrlwatch", "duocore.c CTRL_LO/HI"),
    ("ctrl-decode", "Only 0x09FE0000-0x09FE01FF is decoded; 0x09FE0200 up (the 'patch slots' too) reads as open bus, no mirrors", "measured (session 32)", "checked", "p_decode", "duocore.c CTRL_LO/HI"),
    ("ctrl-game", "With the game mapped (0x0101, 0x0007, 0x0001) the control registers and 0x09FE0400 read as open bus; the overlay and mapping register stay", "measured (session 34)", "checked", "s34_maps", "duocore.c (game mapped: open bus)"),
    ("at-switch", "AR switch on LINK_IN bits 13-14 (variant 0); OFF state", "datel-code", "modelled", "p_switch (needs a hand)", "duocore.c AT_SWITCH_ON"),
    ("ar-button", "AR button on LINK_IN bit 10 (clear = pressed)", "datel-code; idle state measured", "modelled", "p_switch (needs a hand)", "duocore.c LINK_IN_REST"),
    ("spi", "DS card save chip over SPI on LINK_OUT 10-12 / LINK_IN 12", "datel-code", "missing", "a DS card", "-"),
    ("patch-slots", "Six address/value ROM-patch slots (two for the hook's BL, four for ROM-patch codes), applied in mappings 0x0007/0x0067", "datel-code (Datel's engine runs on the model)", "modelled", "live view stage B/D", "duocore.c SLOTS"),
    ("bus-other", "Nothing else mapped in the 32 MB cartridge space, DUO or game mapped", "measured (session 32)", "checked", "p_busmap", "hwsim"),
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
