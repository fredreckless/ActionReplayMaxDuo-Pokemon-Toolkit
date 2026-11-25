# Wiring berry tools into duo_events.py

This patch was written while Fred's PC was offline, against the 22 Nov copy of `duo_events.py`. It is
small on purpose, so that it applies to the current file.

1. Copy this folder's files to `tools/berrytools/`: berry_tools.py, payload.bin, main.c, gba.h, crt0.s,
   link.ld, build.sh, make_font.py, font_builtin.c, harness.py, README.md.
2. In `duo_events.py`, add these lines at the top of `main()`, straight after `argv = list(...)`:

```python
    if argv and argv[0] in ("inspect", "clock"):      # the berry tools (tools/berrytools/README.md)
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools", "berrytools"))
        import berry_tools
        return berry_tools.main(argv)
```

3. In `parser()`, add two entries so `--help` lists the commands. They are never parsed, because the
   lines above return first:

```python
    sub.add_parser("inspect", help="the save explorer: sent to a GBA in the owner's Berry Fix, it reads the "
                   "cartridge's save and shows everything in it (reads only); add --send")
    sub.add_parser("clock", help="set a Ruby/Sapphire/Emerald cartridge's clock from this PC's time "
                   "(--set 'YYYY-MM-DD HH:MM'); add --send")
```

4. In docs/GIFTS.md (or the README), link tools/berrytools/README.md.

5. Check:
   - `python duo_events.py inspect` builds `extracted/ready/Save inspector.mb`. It should list the
     assets found: font, species, moves, items, baseinfo, route119.
   - `python duo_events.py clock` builds `Clock setter.mb`.
   - Neither sends anything without `--send`.
