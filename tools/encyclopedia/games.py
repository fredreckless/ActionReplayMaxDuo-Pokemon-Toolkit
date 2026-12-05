"""The five English Gen 3 games as the encyclopedia sees them: where the Action Replay hooks in, where the save
blocks are, and the offsets inside them (pret's pokeruby, pokeemerald and pokefirered: include/global.h,
include/constants/flags.h and vars.h, src/event_data.c). Addresses only; nothing of the games' data."""

GAMES = {
    "ruby":      dict(title="Ruby", code="AXVE", rev=1, hook=0x08000430, family="rs"),
    "sapphire":  dict(title="Sapphire", code="AXPE", rev=1, hook=0x08000430, family="rs"),
    "emerald":   dict(title="Emerald", code="BPEE", rev=0, hook=0x080005EC, family="e"),
    "firered":   dict(title="FireRed", code="BPRE", rev=0, hook=0x080005F0, family="frlg"),
    "leafgreen": dict(title="LeafGreen", code="BPGE", rev=1, hook=0x08000604, family="frlg"),
}

FAMILY = {
    # Ruby and Sapphire: save blocks at fixed addresses, nothing encrypted
    "rs": dict(sb1=0x02025734, sb2=0x02024EA4, sb1_ptr=None, sb2_ptr=None,
               money=0x490, coins=0x494, pc_items=0x498, pc_slots=50, flags=0x1220, vars=0x1340,
               seen_copies=(0x938, 0x3A8C), dex=0x18, sys_flags=0x800, badge1=0x807,
               national=dict(magic_off=0x02, magic=0xDA, var=0x4046, var_value=0x302, flag=0x836),
               repel_var=0x4021, encrypted_money=False),
    # Emerald: save blocks move (gSaveBlock1Ptr, gSaveBlock2Ptr); money and bag quantities encrypted
    "e": dict(sb1=None, sb2=None, sb1_ptr=0x03005D8C, sb2_ptr=0x03005D90,
              money=0x490, coins=0x494, pc_items=0x498, pc_slots=50, flags=0x1270, vars=0x139C,
              seen_copies=(0x988, 0x3B24), dex=0x18, sys_flags=0x860, badge1=0x867,
              national=dict(magic_off=0x02, magic=0xDA, var=0x4046, var_value=0x302, flag=0x896),
              repel_var=0x4021, encrypted_money=True),
    # FireRed and LeafGreen: as Emerald, other offsets
    "frlg": dict(sb1=None, sb2=None, sb1_ptr=0x03005008, sb2_ptr=0x0300500C,
                 money=0x290, coins=0x294, pc_items=0x298, pc_slots=30, flags=0xEE0, vars=0x1000,
                 seen_copies=(0x5F8, 0x3A18), dex=0x18, sys_flags=0x800, badge1=0x820,
                 national=dict(magic_off=0x03, magic=0xB9, var=0x404E, var_value=0x6258, flag=0x840),
                 repel_var=0x4020, encrypted_money=True),
}

DEX_BYTES = 52           # (386 + 1 bits, rounded up to whole bytes: pret's DEX_FLAGS_NO / NUM_DEX_FLAG_BYTES)
