#!/usr/bin/env python3
"""Simulator only: the DUO's trade program (firmware v4.2 in hwsim) trades a .pk3 to the simulated Ruby
of tests/trade_game_model.py, and we check the game received exactly that Pokemon and saved.

    python tools/gcdisc/sim_trade_pk3.py FILE.pk3
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "tests"))
import test_v4 as T

data = open(sys.argv[1], "rb").read()
fields, problems = T.W.parse_pk3(data)
print(f"{os.path.basename(sys.argv[1])}: {fields['name']} OT {fields['ot']} ID {fields['tid']} PID {fields['pid']:08X} "
      f"item {fields['item']} IVs {fields['ivs']} shiny {fields['shiny']}; problems: {problems or 'none'}")
hw, game, report, event, path = T.trade_run(master=True, event=data)
res = game.result
same = res["received"] == T.W.pk3_party_form(data)
print("  link finished:", hw.lg_done, "error:", hw.lg_error)
print("  the game received exactly this Pokemon:", same)
print("  the game saved:", res["saved"])
print("  DUO report:", {k: report.get(k) for k in ("traded", "bad_checksums")})
sys.exit(0 if same and res["saved"] and hw.lg_done else 1)
