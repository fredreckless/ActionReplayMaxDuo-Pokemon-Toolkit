"""apply_multiboot.py - give mGBA 0.10.5's built-in BIOS a multiboot, both halves, for the Virtual DUO.

    python3 apply_multiboot.py path/to/mgba-0.10.5

mGBA's own BIOS (hle-bios.c, used when no BIOS file is loaded) stubs SWI 25h, MultiBoot, and with no
cartridge it has nothing to wait for. This compiles multiboot_bios.c (clang, as the toolkit's GBA programs
are) for 0x3000 in that BIOS and puts it there, then points two things at it:
  - SWI 25h: src/gba/bios.c hands it to the BIOS's own SWI handler (as mGBA already does for
    SoundDriverGetJumpList), whose table entry 0x25 now leads to 0x3000;
  - the reset vector (BIOS 0x0000) leads to 0x3004, which starts a cartridge as before and otherwise
    waits for a program over the cable. Games with a cartridge still skip the BIOS (mGBA's skipBios),
    so they never see the difference.
Nothing of Nintendo's is involved: hle-bios.c is mGBA's own (MPL 2.0), and the added code is ours.
Run again after changing multiboot_bios.c: it starts from the copy of hle-bios.c it kept the first time.
"""
import os, re, shutil, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
root = sys.argv[1]
AT = 0x3000                                     # (mGBA's own code ends at 0x390; the BIOS is 16 KB)
SWI_TABLE, RESET_VECTOR = 0xD4, 0x0             # hle-bios.s swiTable (0x2B words), and "b resetBase"

# SWI 25h to the BIOS's handler
p = os.path.join(root, "src/gba/bios.c")
s = open(p).read()
if "GBA_SWI_MULTI_BOOT" not in s:
    old = "\tcase GBA_SWI_SOUND_DRIVER_GET_JUMP_LIST:\n\t\tARMRaiseSWI(cpu);\n\t\treturn;\n"
    assert old in s, "unexpected bios.c (not mGBA 0.10.5?)"
    s = s.replace(old, old + "\tcase GBA_SWI_MULTI_BOOT:   /* (Virtual DUO) the code at 0x3000: virtual/mgba/multiboot_bios.c */\n"
                            "\t\tARMRaiseSWI(cpu);\n\t\treturn;\n")
    open(p, "w").write(s)

# the code, built for 0x3000
with tempfile.TemporaryDirectory() as w:
    open(w + "/l.ld", "w").write("ENTRY(_entries)\nSECTIONS { . = 0x%X; .text : { KEEP(*(.start)) *(.text .text.*) "
                                 "*(.rodata .rodata.*) } /DISCARD/ : { *(.ARM.exidx*) *(.ARM.attributes) *(.comment) } }\n" % AT)
    subprocess.run(["clang", "--target=armv4t-none-eabi", "-mcpu=arm7tdmi", "-marm", "-O2", "-ffreestanding",
                    "-fno-builtin", "-nostdlib", "-c", os.path.join(HERE, "multiboot_bios.c"), "-o", w + "/m.o"], check=True)
    subprocess.run(["ld.lld", "-T", w + "/l.ld", w + "/m.o", "-o", w + "/m.elf"], check=True)
    out = subprocess.run(["llvm-objdump", "-h", w + "/m.elf"], capture_output=True, text=True).stdout
    assert ".data" not in out and ".bss" not in out, "multiboot_bios.c must have no globals (it runs from ROM)"
    subprocess.run(["llvm-objcopy", "-O", "binary", w + "/m.elf", w + "/m.bin"], check=True)
    code = open(w + "/m.bin", "rb").read()
assert AT + len(code) <= 0x4000

# into the built-in BIOS
p = os.path.join(root, "src/gba/hle-bios.c")
orig = p + ".orig"
if not os.path.exists(orig):
    shutil.copy(p, orig)
src = open(orig).read()
head, body = src.split("{", 1)
bios = bytearray(int(x, 16) for x in re.findall(r"0x([0-9a-fA-F]{2})", body))
assert len(bios) < AT and struct.unpack_from("<I", bios, RESET_VECTOR)[0] >> 24 == 0xEA
assert struct.unpack_from("<I", bios, SWI_TABLE + 4 * 0x25)[0] == struct.unpack_from("<I", bios, SWI_TABLE)[0], \
    "unexpected hle-bios.c: SWI 25h isn't with the other stubs"
bios += bytes(AT - len(bios)) + code
struct.pack_into("<I", bios, SWI_TABLE + 4 * 0x25, AT)
struct.pack_into("<I", bios, RESET_VECTOR, 0xEA000000 | ((AT + 4 - RESET_VECTOR - 8) >> 2))
lines = ["\t" + ", ".join("0x%02x" % b for b in bios[i:i + 12]) + "," for i in range(0, len(bios), 12)]
text = head + "{\n" + "\n".join(lines) + "\n};\n"
if open(p).read() != text:                       # (only when it changed: the build remakes mGBA after it)
    open(p, "w").write(text)
print(f"multiboot in mGBA's BIOS: {len(code)} bytes at 0x{AT:X}")
