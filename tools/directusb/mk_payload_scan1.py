#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mk_payload_scan1.py <pin> — 单根 GPIO 扫描 payload:
  保存 bank 的 DATA/DIR/AFSEL/MASK → 把该 pin 设成输出并拉高 → 发 op0xc 读 SR → 输出 → 原样恢复
输出 @0xc0110000: [0]=SR, [1]=DATA(驱动时), [2]=DIR(驱动时), [3]=pin
"""
import sys
from pathlib import Path
from mk_payload_wtest import Asm, enc_bl, enc_b, enc_mov

BASE = 0xc0100000
OUT = 0xc0110000


def bank_of(pin):
    if pin < 32:
        return 0x70009000
    if pin < 64:
        return 0x7000a000
    if pin < 96:
        return 0x7000e000
    return 0x7001e000


def build(pin):
    bank = bank_of(pin)
    bit = 1 << (pin & 31)
    a = Asm(BASE)
    a.emit(enc_bl(a.pc, 0xc0000534))
    a.emit(enc_bl(a.pc, 0xc0000578))
    a.emit(0xE10F3000); a.emit(0xE3C330C0); a.emit(0xE121F003)
    a.ldr_lit(5, OUT)
    a.ldr_lit(1, bank)
    a.emit(0xE5918000)                          # r8  = DATA
    a.emit(0xE5919004)                          # r9  = DIR
    a.emit(0xE591a018)                          # r10 = AFSEL
    a.emit(0xE591b028)                          # r11 = MASK
    a.ldr_lit(2, bit)
    a.emit(0xE1890002); a.emit(0xE5810004)      # DIR  |= bit
    a.emit(0xE1CA0002); a.emit(0xE5810018)      # AFSEL &= ~bit
    a.emit(0xE18B0002); a.emit(0xE5810028)      # MASK |= bit
    a.emit(0xE1880002); a.emit(0xE5810000)      # DATA |= bit (DIR 设好后再写)
    # cfg + op 0xc
    a.ldr_lit(0, 0x60001120); a.ldr_lit(1, 0x03800540); a.emit(0xE5801000)
    a.ldr_lit(0, 0x60001150); a.emit(0xE3A01000); a.emit(0xE5801000)
    a.ldr_lit(0, 0x60001124); a.emit(0xE3A0100C); a.emit(0xE5801000)
    a.ldr_lit(3, 0x40000)
    w = a.pc
    a.ldr_lit(0, 0x60001150); a.emit(0xE5900000)
    a.emit(0xE3100001)
    b1 = len(a.ins); a.emit(0)
    a.emit(0xE2433001); a.emit(0xE3530000)
    a.emit(0x1A000000 | (((w - (a.pc + 8)) >> 2) & 0xFFFFFF))
    done = a.pc
    ad = a.ins[b1][0]
    a.ins[b1] = (ad, 0x1A000000 | (((done - (ad + 8)) >> 2) & 0xFFFFFF))
    a.ldr_lit(0, 0x60001150); a.emit(0xE3A01000); a.emit(0xE5801000)
    a.ldr_lit(0, 0x60001140); a.emit(0xE5900000); a.emit(0xE4850004)   # [0]=SR
    a.ldr_lit(1, bank)
    a.emit(0xE5910000); a.emit(0xE4850004)                             # [1]=DATA
    a.emit(0xE5910004); a.emit(0xE4850004)                             # [2]=DIR
    a.ldr_lit(0, pin); a.emit(0xE4850004)                              # [3]=pin
    # restore bank regs
    a.ldr_lit(1, bank)
    a.emit(0xE5818000); a.emit(0xE5819004); a.emit(0xE581a018); a.emit(0xE581b028)
    # reinit + back
    a.emit(enc_bl(a.pc, 0xc000418c))
    a.emit(enc_mov(0, 0xc))
    a.emit(enc_bl(a.pc, 0xc00010c4))
    a.ldr_lit(3, 0xc0033c48); a.emit(enc_mov(2, 1)); a.emit(0xE5832000)
    a.emit(enc_bl(a.pc, 0xc0003cdc))
    a.ldr_lit(4, 0xc0033c18); a.emit(enc_mov(0, 0)); a.emit(0xE5840000)
    a.emit(enc_b(a.pc, 0xc00049d8))
    return a.finish()


if __name__ == '__main__':
    pin = int(sys.argv[1])
    blob, pool = build(pin)
    p = Path(__file__).resolve().parent / ('payload_scan1_%d.bin' % pin)
    p.write_bytes(blob)
    print('wrote', p.name, len(blob))
