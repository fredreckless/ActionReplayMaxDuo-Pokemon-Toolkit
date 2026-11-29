#!/usr/bin/env python3
"""ev_npc.py - the EV and Hidden Power checker: the youngster on Route 101 reads your first Pokemon's EVs
(effort values) and works out its Hidden Power type and power. English Ruby/Sapphire and Emerald.

    python3 tools/codes/ev_npc.py --test      # the program on 48 test Pokemon, against Python's answers

The same machinery as the IV Checker (iv_npc.py): a game script, text and a Thumb-1 program in the unused
end of EWRAM; the youngster's template script (Route 101's object 1) is pointed at the script while you're
on Route 101. The program decrypts the lead's Effort and Misc substructures itself (key = personality ^
OT ID; their places from personality % 24) and computes Hidden Power with the game's formula:
type = (sum of bit 0 of each IV << i) * 15 / 63, power = (sum of bit 1 << i) * 40 / 63 + 30
(i: HP, Attack, Defense, Speed, Sp. Atk, Sp. Def).
"""
import os, re, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, "tools", "probes")]
import iv_npc
from iv_npc import encode, check_thumb1, ORDERS

SCRIPT_AT, TABLES_AT, NAMES_AT, TEXT_AT, CODE_AT, OUT_AT = 0x0203FC00, 0x0203FC10, 0x0203FC50, 0x0203FCD0, 0x0203FD70, 0x0203FF00
SCRATCH = OUT_AT + 0xA0
TYPES = ["FIGHTING", "FLYING", "POISON", "GROUND", "ROCK", "BUG", "GHOST", "STEEL", "FIRE", "WATER", "GRASS",
         "ELECTRIC", "PSYCHIC", "ICE", "DRAGON", "DARK"]
TEXT = ("Let me read the training of\nyour first POKéMON…"
        "\\pEVs: HP ###  ATK ###  DEF ###\nSPA ###  SPD ###  SPE ###"
        "\\pIts Hidden Power: $$$$$$$$\nPower ##. Good luck!")
EV_LABELS = ["HP", "ATK", "DEF", "SPE", "SPA", "SPD"]               # the Effort substructure's order


def layout():
    def pre(s):
        return encode(s.replace("###", "   ").replace("##", "  ").replace("$$$$$$$$", " " * 8))[:-1]
    offs = [len(pre(TEXT[:TEXT.index(lab + " ###") + len(lab) + 1])) for lab in EV_LABELS]
    name_off = len(pre(TEXT[:TEXT.index("$$$$$$$$")]))
    power_off = len(pre(TEXT[:TEXT.index("Power ##") + 6]))
    text = encode(TEXT.replace("###", "   ").replace("##", "  ").replace("$$$$$$$$", " " * 8))
    return text, offs, name_off, power_off


def program(party):
    from keystone import Ks, KS_ARCH_ARM, KS_MODE_THUMB
    text, offs, name_off, power_off = layout()
    src = f"""
        push {{r4-r7, lr}}
        ldr  r0, ={TEXT_AT:#x}
        ldr  r1, ={OUT_AT:#x}
        movs r2, #{len(text)}
    copy:
        ldrb r3, [r0]
        strb r3, [r1]
        adds r0, #1
        adds r1, #1
        subs r2, #1
        bne  copy
        ldr  r7, ={party:#x}
        ldr  r1, [r7]
        ldr  r2, [r7, #4]
        eors r2, r1                     @ the key
        movs r3, #0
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
        ldr  r4, ={TABLES_AT:#x}
        ldrb r5, [r4, r3]               @ the Effort substructure's place
        adds r3, #24
        ldrb r6, [r4, r3]               @ the Misc substructure's place
        movs r0, #12
        muls r5, r0
        muls r6, r0
        adds r5, #0x20
        adds r6, #0x24
        ldr  r6, [r7, r6]
        eors r6, r2                     @ r6: the IV word
        ldr  r0, [r7, r5]
        eors r0, r2                     @ EVs: HP, Attack, Defense, Speed
        adds r5, #4
        ldr  r1, [r7, r5]
        eors r1, r2                     @ EVs: Sp. Atk, Sp. Def (and two condition bytes)
        ldr  r4, ={SCRATCH:#x}
        str  r0, [r4]
        str  r1, [r4, #4]
        movs r5, #0
    evs:
        ldr  r4, ={SCRATCH:#x}
        ldrb r3, [r4, r5]
        ldr  r4, ={TABLES_AT + 48:#x}
        ldrb r0, [r4, r5]
        ldr  r4, ={OUT_AT:#x}
        adds r0, r0, r4
        bl   put3
        adds r5, #1
        cmp  r5, #6
        bne  evs
        movs r1, r6                     @ Hidden Power: bit 0 and bit 1 of each IV
        movs r3, #0
        movs r7, #0
        movs r5, #0
    hp:
        movs r0, #31
        ands r0, r1
        lsrs r1, r1, #5
        movs r2, #1
        ands r2, r0
        lsls r2, r5
        orrs r3, r2
        lsrs r0, r0, #1
        movs r2, #1
        ands r2, r0
        lsls r2, r5
        orrs r7, r2
        adds r5, #1
        cmp  r5, #6
        bne  hp
        movs r0, #15
        muls r3, r0
        movs r0, #0
    tq:
        cmp  r3, #63
        blo  td
        subs r3, #63
        adds r0, #1
        b    tq
    td:
        lsls r0, r0, #3
        ldr  r1, ={NAMES_AT:#x}
        adds r1, r1, r0
        ldr  r2, ={OUT_AT + name_off:#x}
        movs r3, #8
    nc:
        ldrb r0, [r1]
        strb r0, [r2]
        adds r1, #1
        adds r2, #1
        subs r3, #1
        bne  nc
        movs r0, #40
        muls r7, r0
        movs r3, #30
    pq:
        cmp  r7, #63
        blo  pd
        subs r7, #63
        adds r3, #1
        b    pq
    pd:
        ldr  r0, ={OUT_AT + power_off:#x}
        bl   put2
        pop  {{r4-r7}}
        pop  {{r0}}
        bx   r0
    put3:                               @ r3 (0-255) at r0: three characters, blanks for leading zeros
        push {{r4, lr}}
        movs r4, #0
    h3:
        cmp  r3, #100
        blo  h3d
        subs r3, #100
        adds r4, #1
        b    h3
    h3d:
        cmp  r4, #0
        beq  h3b
        adds r4, #0xA1
        strb r4, [r0]
        adds r0, #1
        movs r2, #0xA1
        bl   twoz
        pop  {{r4}}
        pop  {{r1}}
        bx   r1
    h3b:
        strb r4, [r0]
        adds r0, #1
        bl   put2
        pop  {{r4}}
        pop  {{r1}}
        bx   r1
    put2:
        movs r2, #0
    twoz:
        push {{r4}}
        movs r4, #0
    t2:
        cmp  r3, #10
        blo  t2d
        subs r3, #10
        adds r4, #1
        b    t2
    t2d:
        cmp  r4, #0
        beq  t2b
        adds r4, #0xA1
        strb r4, [r0]
        b    t2o
    t2b:
        strb r2, [r0]
    t2o:
        adds r3, #0xA1
        strb r3, [r0, #1]
        pop  {{r4}}
        bx   lr
        .ltorg
    """
    code = bytes(Ks(KS_ARCH_ARM, KS_MODE_THUMB).asm(src, CODE_AT)[0])
    body = src.split(".ltorg")[0]
    body = re.sub(r"ldr +(r\d), =[^\n]+", r"ldr \1, [pc, #0]", body)
    check_thumb1(code[:len(Ks(KS_ARCH_ARM, KS_MODE_THUMB).asm(body, CODE_AT)[0])])
    assert len(code) <= OUT_AT - CODE_AT, hex(len(code))
    tables = bytes(o.index("E") for o in ORDERS) + bytes(o.index("M") for o in ORDERS) + bytes(offs) + bytes([name_off, power_off])
    names = b"".join(encode(t)[:-1].ljust(8, b"\0") for t in TYPES)
    script = (b"\x23" + struct.pack("<I", CODE_AT | 1) + b"\x0f\x00" + struct.pack("<I", OUT_AT) + b"\x09\x02" + b"\x02")
    assert len(text) <= CODE_AT - TEXT_AT and len(tables) <= NAMES_AT - TABLES_AT
    return script, tables, names, text, code


def hidden_power(ivs):
    t = sum((v & 1) << i for i, v in enumerate(ivs))
    p = sum(((v >> 1) & 1) << i for i, v in enumerate(ivs))
    return TYPES[t * 15 // 63], p * 40 // 63 + 30


def test():
    from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB
    from unicorn.arm_const import UC_CPU_ARM_926, UC_ARM_REG_SP, UC_ARM_REG_LR
    import ar_engine_sim as A, random
    rev = {v: k for k, v in iv_npc.CHARS.items()}
    script, tables, names, text, code = program(iv_npc.PARTY)
    rnd, ok = random.Random(11), 0
    for n in range(48):
        ivs = [rnd.randrange(32) for _ in range(6)]
        evs = [rnd.choice([0, 4, 85, 100, 252, 255]) for _ in range(6)]
        pid = rnd.randrange(1 << 32) // 24 * 24 + n % 24
        mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB); mu.ctl_set_cpu_model(UC_CPU_ARM_926)
        mu.mem_map(0x02000000, 0x40000); mu.mem_map(0x03000000, 0x8000)
        for base, blob in ((TABLES_AT, tables), (NAMES_AT, names), (TEXT_AT, text), (CODE_AT, code)):
            mu.mem_write(base, blob)
        mu.mem_write(iv_npc.PARTY, A.make_pk3(288, ivs, pid=pid, otid=0x8E2A1F3C, evs=evs))
        mu.mem_write(0x0203F000, b"\xfe\xe7")
        mu.reg_write(UC_ARM_REG_SP, 0x03007E00); mu.reg_write(UC_ARM_REG_LR, 0x0203F001)
        mu.emu_start(CODE_AT | 1, 0x0203F000, count=200000)
        out = bytes(mu.mem_read(OUT_AT, len(text)))
        shown = "".join(rev.get(b, "~") if b not in (0xFE, 0xFB, 0xFF) else {0xFE: " / ", 0xFB: " | ", 0xFF: ""}[b] for b in out)
        got = dict(re.findall(r"(HP|ATK|DEF|SPA|SPD|SPE) +(\d+)", shown))
        want = dict(zip(EV_LABELS, map(str, evs)))
        t, p = hidden_power(ivs)
        good = got == want and f"Power: {t}" in shown.replace("Hidden Power: ", "Power: ") and f"Power {p}." in shown
        ok += good
        if n < 2 or not good:
            print(("PASS " if good else "FAIL ") + shown, "| want", want, t, p)
    print(f"{ok}/48 read correctly")
    return ok == 48


ROUTE101 = {"ruby": 0x1000, "emerald": 17}           # sb1.location (group 0, map 16) / gMapHeader.mapLayoutId


def raw_codes(game):
    import codebook as B
    party = 0x020244EC if game == "emerald" else iv_npc.PARTY
    script, tables, names, text, code = program(party)
    out = (B.blob_writes(SCRIPT_AT, script) + B.blob_writes(TABLES_AT, tables) + B.blob_writes(NAMES_AT, names)
           + B.blob_writes(TEXT_AT, text) + B.blob_writes(CODE_AT, code))
    off = 0 * 0x18 + 0x10                                # Route 101's object 1 (the youngster): his script
    if game == "ruby":
        return out + [B.if_(1, 1, B.RUBY_SB1 + 4, ROUTE101["ruby"]), B.w32(B.RUBY_SB1 + 0xC20 + off, SCRIPT_AT)]
    return out + [B.if_(1, 1, B.MAP_HEADER["emerald"] + 0x12, ROUTE101["emerald"], sub=1),
                  B.e16(0xC70 + off, SCRIPT_AT & 0xFFFF), B.e16(0xC70 + off + 2, SCRIPT_AT >> 16)]


if __name__ == "__main__":
    if "--test" in sys.argv:
        sys.exit(0 if test() else 1)
    for g in ("ruby", "emerald"):
        print(g, len(raw_codes(g)), "lines")
