#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""payload_gpiosweep.bin — 逐根 GPIO(0..127) 试拉高 → 擦 block 500 → 读回首字
输出 0xc0110000 + g*4 (128 words):
  0x23494255 = 没变(UBI#) | 0xFFFFFFFF = 擦成功!! | 0xDEAD0000 = 跳过(已是输出)
"""
from pathlib import Path
from mk_payload_wtest import Asm, enc_bl, enc_b, enc_mov

BASE = 0xc0100000
OUT = 0xc0110000
RB = 0xc0103000
BLK_OFF = 500 * 0x20000


def fix_blo(a, idx, target):
    addr = a.ins[idx][0]
    a.ins[idx] = (addr, 0x3A000000 | (((target - (addr + 8)) >> 2) & 0xFFFFFF))


def fix_b(a, idx, target):
    addr = a.ins[idx][0]
    a.ins[idx] = (addr, 0xEA000000 | (((target - (addr + 8)) >> 2) & 0xFFFFFF))


def fix_beq(a, idx, target):
    addr = a.ins[idx][0]
    a.ins[idx] = (addr, 0x0A000000 | (((target - (addr + 8)) >> 2) & 0xFFFFFF))


def build():
    a = Asm(BASE)
    a.emit(enc_bl(a.pc, 0xc0000534))
    a.emit(enc_bl(a.pc, 0xc0000578))
    a.emit(0xE10F3000); a.emit(0xE3C330C0); a.emit(0xE121F003)
    a.ldr_lit(5, OUT)
    a.emit(enc_mov(4, 0))                  # g = r4
    loop = a.pc
    # bank select -> r6
    a.emit(0xE3540020)                     # cmp r4,#32
    f1 = len(a.ins); a.emit(0)             # blo use0
    a.emit(0xE3540040)                     # cmp r4,#64
    f2 = len(a.ins); a.emit(0)             # blo use1
    a.emit(0xE3540060)                     # cmp r4,#96
    f3 = len(a.ins); a.emit(0)             # blo use2
    a.ldr_lit(6, 0x7000f000)
    f4 = len(a.ins); a.emit(0)             # b have
    use0 = len(a.ins); a.ldr_lit(6, 0x70009000)
    f5 = len(a.ins); a.emit(0)
    use1 = len(a.ins); a.ldr_lit(6, 0x7000a000)
    f6 = len(a.ins); a.emit(0)
    use2 = len(a.ins); a.ldr_lit(6, 0x7000e000)
    have = len(a.ins)
    a.emit(0xE204001F)                     # and r0,r4,#31
    a.emit(0xE3A02001)                     # mov r2,#1
    a.emit(0xE1A07012)                     # lsl r7,r2,r0
    # dir check
    a.emit(0xE5963004)                     # ldr r3,[r6,#4]
    a.emit(0xE1130007)                     # tst r3,r7
    beq_drive = len(a.ins); a.emit(0)      # beq drive
    a.ldr_lit(0, 0xDEAD0000)
    a.emit(0xE4850004)                     # str r0,[r5],#4
    b_next1 = len(a.ins); a.emit(0)        # b next
    drive = len(a.ins)
    a.emit(0xE1833007)                     # orr r3,r3,r7
    a.emit(0xE5863004)                     # str r3,[r6,#4]
    a.emit(0xE5963000)                     # ldr r3,[r6]
    a.emit(0xE1833007)                     # orr r3,r3,r7
    a.emit(0xE5863000)                     # str r3,[r6]
    # erase attempt
    a.ldr_lit(0, 0x60001000); a.ldr_lit(1, 0x10); a.emit(0xE5801000)
    a.ldr_lit(0, 0x60001080); a.ldr_lit(1, 0x800000); a.emit(0xE5801000)
    a.ldr_lit(0, 0x60001120); a.ldr_lit(1, 0x03800540); a.emit(0xE5801000)
    a.ldr_lit(0, 0x60001150); a.emit(0xE3A01000); a.emit(0xE5801000)
    a.ldr_lit(0, 0x60001124); a.ldr_lit(1, BLK_OFF | 9); a.emit(0xE5801000)
    w1 = a.pc
    a.ldr_lit(0, 0x60001150); a.emit(0xE5901000)
    a.emit(0xE3110001)
    a.emit(0x0A000000 | (((w1 - (a.pc + 8)) >> 2) & 0xFFFFFF))
    a.ldr_lit(0, 0x6000108c); a.emit(0xE5901000); a.emit(0xE3A02000); a.emit(0xE5802000)
    a.ldr_lit(0, 0x60001150); a.emit(0xE5802000)
    a.ldr_lit(0, 0x60001124); a.emit(0xE3A0100C); a.emit(0xE5801000)
    w2 = a.pc
    a.ldr_lit(0, 0x60001150); a.emit(0xE5901000)
    a.emit(0xE3110001)
    a.emit(0x0A000000 | (((w2 - (a.pc + 8)) >> 2) & 0xFFFFFF))
    a.ldr_lit(0, 0x60001150); a.emit(0xE3A01000); a.emit(0xE5801000)
    # readback
    a.ldr_lit(0, RB); a.ldr_lit(1, BLK_OFF); a.ldr_lit(2, 0x10)
    a.emit(enc_bl(a.pc, 0xc0014c84))
    a.ldr_lit(1, RB); a.emit(0xE5910000)
    a.emit(0xE4850004)                     # str r0,[r5],#4
    # data low
    a.emit(0xE5963000)                     # ldr r3,[r6]
    a.emit(0xE1C33007)                     # bic r3,r3,r7
    a.emit(0xE5863000)                     # str r3,[r6]
    nxt = len(a.ins)
    b_next1_fix = b_next1
    a.emit(enc_mov(0, 0))                  # placeholder at 'nxt' — will fix b_next1 to here
    a.emit(0xE2844001)                     # add r4,r4,#1
    a.emit(0xE3540080)                     # cmp r4,#128
    bl = len(a.ins); a.emit(0)             # blo loop
    fix_blo(a, bl, loop)
    fix_blo(a, f1, use0); fix_blo(a, f2, use1); fix_blo(a, f3, use2)
    fix_b(a, f4, have); fix_b(a, f5, have); fix_b(a, f6, have)
    fix_beq(a, beq_drive, drive)
    fix_b(a, b_next1_fix, nxt)
    # usb reinit + back
    a.emit(enc_bl(a.pc, 0xc000418c))
    a.emit(enc_mov(0, 0xc))
    a.emit(enc_bl(a.pc, 0xc00010c4))
    a.ldr_lit(3, 0xc0033c48); a.emit(enc_mov(2, 1)); a.emit(0xE5832000)
    a.emit(enc_bl(a.pc, 0xc0003cdc))
    a.ldr_lit(4, 0xc0033c18); a.emit(enc_mov(0, 0)); a.emit(0xE5840000)
    a.emit(enc_b(a.pc, 0xc00049d8))
    return a.finish()


if __name__ == '__main__':
    blob, pool = build()
    (Path(__file__).resolve().parent / 'payload_gpiosweep.bin').write_bytes(blob)
    print('wrote payload_gpiosweep.bin', len(blob))
