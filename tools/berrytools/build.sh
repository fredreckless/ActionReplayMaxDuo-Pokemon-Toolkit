#!/bin/sh
set -e
CF="--target=armv4t-none-eabi -mthumb -mcpu=arm7tdmi -Os -ffreestanding -fno-builtin -nostdlib -fno-pic -Wall -Wno-unused-function"
clang $CF -c main.c -o main.o
clang $CF -c font_builtin.c -o font.o
clang --target=armv4t-none-eabi -mcpu=arm7tdmi -c crt0.s -o crt0.o
ld.lld -T link.ld crt0.o main.o font.o -o payload.elf
llvm-objcopy -O binary --only-section=.text --only-section=.data payload.elf payload.bin
llvm-nm payload.elf | grep -E " (params|__payload_end|main)$"
ls -la payload.bin
