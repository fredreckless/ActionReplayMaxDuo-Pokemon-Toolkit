#!/usr/bin/env python3
"""Write site/content/reference-commands.md from the tools' own --help (run from the repository root:
python site/gen_reference.py), so the reference can't drift from the tools."""
import os, re, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def helptext(*args):
    r = subprocess.run([sys.executable, *args, "--help"], cwd=ROOT, capture_output=True, text=True, timeout=60,
                       env=dict(os.environ, ACTIONREPLAY_NO_LOG="1", COLUMNS="100"))
    return (r.stdout or r.stderr).rstrip()


def main():
    top = helptext("duo_events.py")
    cmds = re.findall(r"^    ([a-z0-9-]+)\s{2,}", top, re.M)
    out = ["---", "title: Command reference", "section: Reference", "order: 1",
           "summary: Every command and option of the tools, from their own --help.", "---",
           "Generated from the tools' own `--help` (`python site/gen_reference.py`), so it matches the code.", "",
           "## maxduo_saves.py (save backup)", "", "```", helptext("maxduo_saves.py"), "```", "",
           "## duo_events.py (events and link features)", "", "```", top, "```", ""]
    for c in cmds:
        text = helptext("duo_events.py", c) if c not in ("inspect", "clock") else helptext("tools/berrytools/berry_tools.py")
        out += [f"### {c}", "", "```", text, "```", ""]
    for tool, title in (("records.py", "records.py (Record Mixing files)"), ("duo_battle.py", "duo_battle.py (the battle partner on its own)"),
                        ("duo_rom.py", "duo_rom.py (your ROM's parts for the workshop)")):
        if os.path.exists(os.path.join(ROOT, tool)):
            out += [f"## {title}", "", "```", helptext(tool), "```", ""]
    text = "\n".join(out)
    text = re.sub(r"/sessions/[^\s\"']+/mnt/ActionReplay/", "", text)
    open(os.path.join(ROOT, "site", "content", "reference-commands.md"), "w", encoding="utf-8").write(text + "\n")
    print(len(cmds), "duo_events commands")


if __name__ == "__main__":
    main()
