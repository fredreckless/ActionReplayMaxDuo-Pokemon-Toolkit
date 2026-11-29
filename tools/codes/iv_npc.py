#!/usr/bin/env python3
"""iv_npc.py - the IV Checker: Professor Birch's aide tells you your first Pokemon's IVs.
Action Replay codes for English Ruby and Sapphire (every revision). docs/RUBY_CODES.md.

    python3 tools/codes/iv_npc.py            # print the codes, ready to paste: Birch's aide (the default)
    python3 tools/codes/iv_npc.py --annotated   # the same with the raw codes and what each line is for
    python3 tools/codes/iv_npc.py --emerald  # the Emerald version (Birch's aide too)
    python3 tools/codes/iv_npc.py --town     # or a new scientist outside, on the moving truck's spot
    python3 tools/codes/iv_npc.py --test     # run the IV program on test Pokemon in an emulator

How it works:
  - In the lab (an "if" code on gSaveBlock1.location: map 1.4), the aide's template (the lab's first
    object, a scientist at 9,8) gets our script: one word. Everything else about him is the game's own.
  - --town instead: Littleroot's moving-truck template (slot 5, hidden for good after the intro) is rewritten while you're
    in Littleroot (an "if" code on gSaveBlock1.location): a scientist on the truck's spot, always shown,
    whose script is ours.
  - The script, in the unused end of EWRAM: callnative IV_PROGRAM; msgbox OUT, MSGBOX_NPC; end.
  - The program (Thumb, also in EWRAM) decrypts the lead's IV word itself - the game's own scheme: key =
    personality ^ OT ID, the Misc substructure's place from personality % 24 - so it calls nothing in the
    ROM and works on every revision. It copies the message template to OUT and writes the six IVs and
    their total into it.
Addresses (pret's symbol maps, the same in all six English Ruby/Sapphire ROMs): gPlayerParty 0x03004360,
gSaveBlock1 0x02025734 (location +4, object templates +0xC20); EWRAM is unused from 0x0203A3D5.
"""
import os, re, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools", "probes")]
import duo_codes as C

PARTY = 0x03004360
SB1 = 0x02025734
LOCATION = SB1 + 4                     # mapGroup, mapNum
LITTLEROOT = 0x0900                    # group 0, map 9 (as the halfword at LOCATION)
TEMPLATE = SB1 + 0xC20 + 5 * 0x18      # Littleroot's object 6 (the moving truck)
SCRIPT_AT, TABLE_AT, TEXT_AT, CODE_AT, OUT_AT = 0x0203F800, 0x0203F810, 0x0203F830, 0x0203F900, 0x0203FA00
GFX_SCIENTIST, MOVE_FACE_DOWN = 46, 8
BIRCHS_LAB = 0x0401                    # group 1, map 4
AIDE_SCRIPT = SB1 + 0xC20 + 0 * 0x18 + 0x10   # the lab's object 1 (the aide): his script pointer

CHARS = {" ": 0x00, "é": 0x1B, "!": 0xAB, "?": 0xAC, ".": 0xAD, "-": 0xAE, "…": 0xB0, "'": 0xB4, ",": 0xB8,
         "/": 0xBA, ":": 0xF0, "\n": 0xFE}
for i in range(10): CHARS[str(i)] = 0xA1 + i
for i in range(26): CHARS[chr(65 + i)] = 0xBB + i; CHARS[chr(97 + i)] = 0xD5 + i

TEXT = ("I can see a POKéMON's hidden\npotential. Let's look at your first…"
        "\\pHP ##  ATTACK ##  DEFENSE ##\nSP.ATK ##  SP.DEF ##  SPEED ##"
        "\\pThat's ### out of 186. Come back\nany time!")
STAT_ORDER = ["HP", "ATTACK", "DEFENSE", "SPEED", "SP.ATK", "SP.DEF"]    # the order in the IV word


def encode(text):
    out, i = bytearray(), 0
    while i < len(text):
        if text[i:i + 2] == "\\p":
            out.append(0xFB); i += 2; continue
        out.append(CHARS[text[i]]); i += 1
    return bytes(out) + b"\xff"


def template_and_offsets():
    # find "##" after each label, in the order of the IV word; then "###"
    t = TEXT
    offs = []
    for name in STAT_ORDER:
        k = t.index(name + " ##")
        offs.append(len(encode_prefix(t[:k + len(name) + 1])))
    total = len(encode_prefix(t[:t.index("###")]))
    enc = encode(t.replace("###", "   ").replace("##", "  "))
    return enc, offs + [total]


def encode_prefix(s):
    return encode(s.replace("###", "   ").replace("##", "  "))[:-1]


ORDERS = ["GAEM", "GAME", "GEAM", "GEMA", "GMAE", "GMEA", "AGEM", "AGME", "AEGM", "AEMG", "AMGE", "AMEG",
          "EGAM", "EGMA", "EAGM", "EAMG", "EMGA", "EMAG", "MGAE", "MGEA", "MAGE", "MAEG", "MEGA", "MEAG"]


def program(party=PARTY):
    from keystone import Ks, KS_ARCH_ARM, KS_MODE_THUMB
    enc, offs = template_and_offsets()
    src = f"""
        push {{r4-r7, lr}}
        ldr  r0, ={TEXT_AT:#x}          @ copy the template to OUT
        ldr  r1, ={OUT_AT:#x}
        movs r2, #{len(enc)}
    copy:
        ldrb r3, [r0]
        strb r3, [r1]
        adds r0, #1
        adds r1, #1
        subs r2, #1
        bne  copy
        ldr  r0, ={party:#x}
        ldr  r1, [r0]                   @ personality
        ldr  r2, [r0, #4]               @ OT ID
        eors r2, r1                     @ the key
        movs r3, #0                     @ personality % 24, by long division
        movs r4, #32
    div:
        lsls r1, r1, #1
        adcs r3, r3
        cmp  r3, #24
        blo  nosub
        subs r3, #24
    nosub:
        subs r4, #1
        bne  div
        ldr  r5, ={TABLE_AT:#x}
        ldrb r5, [r5, r3]               @ the Misc substructure's place (0-3)
        movs r6, #12
        muls r5, r6
        adds r5, #0x24                  @ data at +0x20, the IV word at Misc +4
        ldr  r5, [r0, r5]
        eors r5, r2                     @ the IV word
        ldr  r6, ={TABLE_AT + 24:#x}    @ the digits' places in the message
        ldr  r7, ={OUT_AT:#x}
        movs r4, #0
        movs r1, #0                     @ the total
    each:
        movs r3, #31
        ands r3, r5
        adds r1, r1, r3
        lsrs r5, r5, #5
        ldrb r0, [r6, r4]
        adds r0, r0, r7
        bl   two
        adds r4, #1
        cmp  r4, #6
        bne  each
        ldrb r0, [r6, #6]               @ the total: three digits
        adds r0, r0, r7
        movs r2, #0
    hund:
        cmp  r1, #100
        blo  hdone
        subs r1, #100
        adds r2, #1
        b    hund
    hdone:
        movs r3, r1
        cmp  r2, #0
        beq  nohund
        adds r2, #0xA1
        strb r2, [r0]
        movs r2, #0xA1                  @ (a tens digit of 0 shows now: "105")
        adds r0, #1
        bl   twoz
        b    done
    nohund:
        adds r0, #1
        bl   two
    done:
        pop  {{r4-r7}}
        pop  {{r0}}
        bx   r0
    two:                                @ r3 (0-99) as two characters at r0, a blank for a leading 0
        movs r2, #0
    twoz:                               @ (enter with r2 = 0xA1 to keep a leading 0)
        push {{r4}}
        movs r4, #0
    tens:
        cmp  r3, #10
        blo  tdone
        subs r3, #10
        adds r4, #1
        b    tens
    tdone:
        cmp  r4, #0
        beq  blank
        adds r4, #0xA1
        strb r4, [r0]
        b    ones
    blank:
        strb r2, [r0]
    ones:
        adds r3, #0xA1
        strb r3, [r0, #1]
        pop  {{r4}}
        bx   lr
        .ltorg
    """
    code, _ = Ks(KS_ARCH_ARM, KS_MODE_THUMB).asm(src, CODE_AT)
    code = bytes(code)
    check_thumb1(code[:code_length(src)])
    assert len(code) <= OUT_AT - CODE_AT, len(code)
    table = bytes(o.index("M") for o in ORDERS) + bytes(offs) + b"\0"
    script = (b"\x23" + struct.pack("<I", CODE_AT | 1) + b"\x0f\x00" + struct.pack("<I", OUT_AT)
              + b"\x09\x02" + b"\x02")
    assert len(enc) <= CODE_AT - TEXT_AT and len(table) == TABLE_AT + 32 - TABLE_AT
    return script, table, enc, code


def code_length(src):
    """The instructions' length, without the literal pool after .ltorg."""
    from keystone import Ks, KS_ARCH_ARM, KS_MODE_THUMB
    body = src.split(".ltorg")[0]
    body = re.sub(r"ldr +(r\d), =[^\n]+", r"ldr \1, [pc, #0]", body)     # (same size, no pool)
    return len(Ks(KS_ARCH_ARM, KS_MODE_THUMB).asm(body, CODE_AT)[0])


def check_thumb1(code):
    """The GBA's ARM7TDMI runs Thumb-1 only: every instruction 16 bits, except the BL pair. (Keystone
    writes Thumb-2 for some two-operand forms: 'adds r1, r3' became adds.w, and the game stalled, 29 November.)"""
    i = 0
    while i < len(code):
        h = struct.unpack_from("<H", code, i)[0]
        if h >> 11 in (0x1D, 0x1E, 0x1F):
            h2 = struct.unpack_from("<H", code, i + 2)[0]
            assert h >> 11 == 0x1E and h2 >> 11 == 0x1F, f"a Thumb-2 instruction at +{i:#x}: {h:04x} {h2:04x}"
            i += 4
        else:
            i += 2


# Emerald (pret pokeemerald.sym): the party doesn't move, but gSaveBlock1 does (gSaveBlock1Ptr), so the
# aide's script pointer is two 16-bit pointer writes (Datel's engine: subtype 1, offset = 2 x the value's
# upper half), gated on gMapHeader.mapLayoutId (fixed RAM) being the lab's layout.
E_PARTY, E_SB1_PTR = 0x020244EC, 0x03005D8C
E_MAP_LAYOUT_ID, E_LAB_LAYOUT = 0x02037318 + 0x12, 58
E_AIDE_SCRIPT_OFF = 0xC70 + 0 * 0x18 + 0x10


def ptr_write16(ptr, offset, value):
    assert offset % 2 == 0 and offset < 0x20000
    return (1 << 30) | (1 << 25) | C.raw_address(ptr), ((offset // 2) << 16) | (value & 0xFFFF)


def raw_codes(where="lab", game="ruby"):
    """[(name, address word, value word)] in launch order (no master code)."""
    script, table, text, code = program(E_PARTY if game == "emerald" else PARTY)
    out = []
    for name, base, blob in (("script", SCRIPT_AT, script), ("tables", TABLE_AT, table), ("message", TEXT_AT, text),
                             ("program", CODE_AT, code)):
        blob = blob + b"\0" * (-len(blob) % 4)
        for i in range(0, len(blob), 4):
            out.append((name, *C.write_code(base + i, 2, struct.unpack_from("<I", blob, i)[0])))
    if game == "emerald":              # only in Birch's lab (subtype 1: the next two lines), the aide's script
        out.append(("in Birch's lab only", (1 << 30) | (1 << 27) | (1 << 25) | C.raw_address(E_MAP_LAYOUT_ID), E_LAB_LAYOUT))
        out.append(("the aide (low half)", *ptr_write16(E_SB1_PTR, E_AIDE_SCRIPT_OFF, SCRIPT_AT & 0xFFFF)))
        out.append(("the aide (high half)", *ptr_write16(E_SB1_PTR, E_AIDE_SCRIPT_OFF + 2, SCRIPT_AT >> 16)))
        return out
    if where == "lab":                 # only in Birch's lab (subtype 0: the next line), the aide's script
        out.append(("in Birch's lab only", (0 << 30) | (1 << 27) | (1 << 25) | C.raw_address(LOCATION), BIRCHS_LAB))
        out.append(("the aide", *C.write_code(AIDE_SCRIPT, 2, SCRIPT_AT)))
        return out
    # only in Littleroot (subtype 2: everything after it), the template
    out.append(("in Littleroot only", (2 << 30) | (1 << 27) | (1 << 25) | C.raw_address(LOCATION), LITTLEROOT))
    tmpl = struct.pack("<BBBxhhBBBxHHIHxx", 6, GFX_SCIENTIST, 0, 11, 10, 3, MOVE_FACE_DOWN, 0, 0, 0, SCRIPT_AT, 0)
    for i in range(0, 0x18, 4):
        out.append(("character", *C.write_code(TEMPLATE + i, 2, struct.unpack_from("<I", tmpl, i)[0])))
    return out


def test():
    """Run the program on test Pokemon (every personality % 24) and read the message back."""
    from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB
    from unicorn.arm_const import UC_CPU_ARM_926, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC
    import ar_engine_sim as A, duo_events as W
    script, table, text, code = program()
    rev = {v: k for k, v in CHARS.items()}
    ok = 0
    import random
    rnd = random.Random(7)
    for order in range(24):
        ivs = [rnd.randrange(32) for _ in range(6)]
        pid = rnd.randrange(1 << 32) // 24 * 24 + order
        mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        mu.ctl_set_cpu_model(UC_CPU_ARM_926)             # an ARMv5 core: no Thumb-2, like the GBA's
        mu.mem_map(0x02000000, 0x40000); mu.mem_map(0x03000000, 0x8000)
        mu.mem_write(TABLE_AT, table); mu.mem_write(TEXT_AT, text); mu.mem_write(CODE_AT, code)
        mon = A.make_pk3(288, ivs, pid=pid, otid=0x8E2A1F3C)
        assert W.parse_pk3(mon)[0]["ivs"] == ivs
        mu.mem_write(PARTY, mon)
        mu.mem_write(0x0203F000, b"\xfe\xe7")
        mu.reg_write(UC_ARM_REG_SP, 0x03007E00); mu.reg_write(UC_ARM_REG_LR, 0x0203F001)
        mu.emu_start(CODE_AT | 1, 0x0203F000, count=100000)
        out = bytes(mu.mem_read(OUT_AT, len(text)))
        shown = "".join(rev.get(b, "~") if b not in (0xFE, 0xFB, 0xFF) else {0xFE: " / ", 0xFB: " | ", 0xFF: ""}[b] for b in out)
        want = [ivs[0], ivs[1], ivs[2], ivs[4], ivs[5], ivs[3]]       # HP ATK DEF SPA SPD SPE as shown
        import re
        got = [int(x) for x in re.findall(r"(?:HP|ATTACK|DEFENSE|SP\.ATK|SP\.DEF|SPEED) +(\d+)", shown)]
        tot = int(re.search(r"That's +(\d+)", shown).group(1))
        good = got == want and tot == sum(ivs)
        ok += good
        if order < 2 or not good:
            print(("PASS " if good else "FAIL ") + shown)
    print(f"{ok}/24 personality orders read correctly")
    return ok == 24


if __name__ == "__main__":
    if "--test" in sys.argv:
        sys.exit(0 if test() else 1)
    town = "--town" in sys.argv
    game = "emerald" if "--emerald" in sys.argv else "ruby"
    rows = raw_codes("town" if town else "lab", game)
    master = (0xC4000000 | (0x080005EC if game == "emerald" else 0x08000430) & 0x1FFFFFF, C.MASTER_VALUE)
    if "--annotated" not in sys.argv:          # just the codes, ready to paste
        print("%08X %08X" % C.encrypt_pair(*master))
        for name, a, v in rows:
            print("%08X %08X" % C.encrypt_pair(a, v))
        sys.exit()
    print(f"# IV Checker ({'a new scientist in Littleroot Town' if town else 'Professor Birch' + chr(39) + 's aide'}), "
          f"{len(rows) + 1} lines with the master code")
    print("%08X %08X   # master code" % C.encrypt_pair(*master))
    for name, a, v in rows:
        print("%08X %08X   # raw %08X %08X  %s" % (*C.encrypt_pair(a, v), a, v, name))
