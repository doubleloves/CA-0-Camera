#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""payload_wp6.bin — pin39 mux 8码 × WP位(0/1) 16组, 这次正确交接 pad 所有权:
  每组: 写 pin39 的 mux 3 位 → 调 0xc00008cc(0x27) (AFSEL|=b, MASK&=~b, pad 交给复用功能)
        → FLASH_CTR = 0x03800540 | wp*0x200 → op 0xc → wait → 读 SR → OUT
  结束: 恢复 0xc0000a8c(0x27) (GPIO 输出) + 0xc0000c1c(0x27) (低) + mux 位清 0 → reinit
输出 @0xc0110000: idx = code*2 + wp
"""
from pathlib import Path
from mk_payload_wtest import Asm, enc_bl, enc_b, enc_mov

BASE = 0xc0100000
OUT = 0xc0110000
MUXA, MUXB, MUXC = 0x60010024, 0x60010028, 0x6001002c


def setbit7(a, reg, cond_mask):
    a.ldr_lit(1, reg)
    a.emit(0xE5913000)
    a.emit(0xE3C33080)
    a.emit(0xE3140000 | cond_mask)
    a.emit(0x13833080)
    a.emit(0xE5813000)


def op_sr(a, cfg):
    a.ldr_lit(0, 0x60001120); a.ldr_lit(1, cfg); a.emit(0xE5801000)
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
    a.ldr_lit(0, 0x60001140); a.emit(0xE5900000)


def build():
    a = Asm(BASE)
    a.emit(enc_bl(a.pc, 0xc0000534))
    a.emit(enc_bl(a.pc, 0xc0000578))
    a.emit(0xE10F3000); a.emit(0xE3C330C0); a.emit(0xE121F003)
    a.ldr_lit(5, OUT)
    a.emit(enc_mov(4, 0))
    loop = a.pc
    setbit7(a, MUXA, 4)
    setbit7(a, MUXB, 2)
    setbit7(a, MUXC, 1)
    a.emit(enc_mov(0, 0x27)); a.emit(enc_bl(a.pc, 0xc00008cc))   # pad -> alt
    for cfg in (0x03800540, 0x03800740):
        op_sr(a, cfg)
        a.emit(0xE4850004)
    a.emit(0xE2844001); a.emit(0xE3540008)
    a.emit(0x3A000000 | (((loop - (a.pc + 8)) >> 2) & 0xFFFFFF))
    # restore: GPIO output low + mux bits 0
    a.emit(enc_mov(0, 0x27)); a.emit(enc_bl(a.pc, 0xc0000a8c))
    a.emit(enc_mov(0, 0x27)); a.emit(enc_bl(a.pc, 0xc0000c1c))
    for reg in (MUXA, MUXB, MUXC):
        a.ldr_lit(1, reg); a.emit(0xE5913000); a.emit(0xE3C33080); a.emit(0xE5813000)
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
    p = Path(__file__).resolve().parent / 'payload_wp6.bin'
    p.write_bytes(blob)
    print('wrote', p.name, len(blob))
