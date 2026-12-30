#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""payload_wp7.bin — 突破后验证: pin39 交回复用功能(AFSEL|=, MASK&=~) → BLD 编程 block896 → 读回 → 擦除 → 读回
输出 @0xc0110000:
 [0] AFSEL(bank1)   [1] MASK(bank1)   [2] DATA(bank1)
 [3] program ret (0xc0013f5c)
 [4..7] 读回前 4 word (期望 a5a5xxxx)
 [8] erase ret (0xc0013a88)
 [9] 擦后读回首 word (期望 ffffffff)
 [10] SR (op0xc, cfg 0x03800540)
 [11] FLASH_CTR 回读
结束: pin39 恢复 GPIO 输出低 → reinit
"""
from pathlib import Path
from mk_payload_wtest import Asm, enc_bl, enc_b, enc_mov

BASE = 0xc0100000
OUT = 0xc0110000
BANK = 0x7000a000
BUF = 0xc0101000
RB = 0xc0102000
BLK = 896
BLK_OFF = BLK * 0x20000


def ldr_into0(a, addr):
    a.ldr_lit(1, addr); a.emit(0xE5910000)


def build():
    a = Asm(BASE)
    a.emit(enc_bl(a.pc, 0xc0000534))
    a.emit(enc_bl(a.pc, 0xc0000578))
    a.emit(0xE10F3000); a.emit(0xE3C330C0); a.emit(0xE121F003)
    a.ldr_lit(5, OUT)

    # pin39 -> alt function
    a.emit(enc_mov(0, 0x27)); a.emit(enc_bl(a.pc, 0xc00008cc))
    ldr_into0(a, BANK + 0x18); a.emit(0xE4850004)   # [0] AFSEL
    ldr_into0(a, BANK + 0x28); a.emit(0xE4850004)   # [1] MASK
    ldr_into0(a, BANK + 0x00); a.emit(0xE4850004)   # [2] DATA

    # fill pattern
    a.ldr_lit(6, BUF); a.ldr_lit(7, 0xA5A50000); a.ldr_lit(4, 0x200)
    fl = a.pc
    a.emit(0xE4867004)
    a.emit(0xE2877001)
    a.emit(0xE2444001); a.emit(0xE3540000)
    a.emit(0x1A000000 | (((fl - (a.pc + 8)) >> 2) & 0xFFFFFF))

    # program page 0 of block 896
    a.ldr_lit(0, BLK); a.emit(enc_mov(1, 0)); a.emit(enc_mov(2, 1)); a.ldr_lit(3, BUF)
    a.emit(enc_bl(a.pc, 0xc0013f5c)); a.emit(0xE4850004)   # [3] ret

    # readback
    a.ldr_lit(0, RB); a.ldr_lit(1, BLK_OFF); a.ldr_lit(2, 0x10)
    a.emit(enc_bl(a.pc, 0xc0014c84))
    for k in range(4):
        a.ldr_lit(1, RB + 4 * k); a.emit(0xE5910000); a.emit(0xE4850004)  # [4..7]

    # erase
    a.ldr_lit(0, BLK); a.emit(enc_bl(a.pc, 0xc0013a88)); a.emit(0xE4850004)  # [8] ret

    # readback after erase
    a.ldr_lit(0, RB); a.ldr_lit(1, BLK_OFF); a.ldr_lit(2, 0x10)
    a.emit(enc_bl(a.pc, 0xc0014c84))
    a.ldr_lit(1, RB); a.emit(0xE5910000); a.emit(0xE4850004)   # [9]

    # SR + FLASH_CTR
    a.ldr_lit(0, 0x60001120); a.ldr_lit(1, 0x03800540); a.emit(0xE5801000)
    a.ldr_lit(0, 0x60001150); a.emit(0xE3A01000); a.emit(0xE5801000)
    a.ldr_lit(0, 0x60001124); a.emit(0xE3A0100C); a.emit(0xE5801000)
    a.ldr_lit(3, 0x40000)
    w = a.pc
    a.ldr_lit(0, 0x60001150); a.emit(0xE5900000); a.emit(0xE3100001)
    b1 = len(a.ins); a.emit(0)
    a.emit(0xE2433001); a.emit(0xE3530000)
    a.emit(0x1A000000 | (((w - (a.pc + 8)) >> 2) & 0xFFFFFF))
    done = a.pc
    ad = a.ins[b1][0]
    a.ins[b1] = (ad, 0x1A000000 | (((done - (ad + 8)) >> 2) & 0xFFFFFF))
    a.ldr_lit(0, 0x60001150); a.emit(0xE3A01000); a.emit(0xE5801000)
    ldr_into0(a, 0x60001140); a.emit(0xE4850004)   # [10] SR
    ldr_into0(a, 0x60001120); a.emit(0xE4850004)   # [11] FLASH_CTR

    # restore pin39 -> GPIO output low
    a.emit(enc_mov(0, 0x27)); a.emit(enc_bl(a.pc, 0xc0000a8c))
    a.emit(enc_mov(0, 0x27)); a.emit(enc_bl(a.pc, 0xc0000c1c))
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
    p = Path(__file__).resolve().parent / 'payload_wp7.bin'
    p.write_bytes(blob)
    print('wrote', p.name, len(blob))
