#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""payload_wp2.bin — pin39 mux(3bit, 8码) × FLASH_CTR.WP(bit9, 0/1) 16 组合, 每组合读 SR
输出 @0xc0110000:
 [0..15]  SR for code=c (0..7), wp=0 then wp=1 → idx = c*2 + wp
 [16..18] 0x60010024/28/2c 回读(code=7 之后)
 [19]     SR 复原后(code=0,wp=0)
结束: 恢复 mux bits=0, FLASH_CTR 原值, gpio39 low → usb reinit → 回循环
"""
from pathlib import Path
from mk_payload_wtest import Asm, enc_bl, enc_b, enc_mov

BASE = 0xc0100000
OUT = 0xc0110000
MUXA, MUXB, MUXC = 0x60010024, 0x60010028, 0x6001002c


def ldr_into0(a, addr):
    a.ldr_lit(1, addr); a.emit(0xE5910000)


def st_out(a):
    a.emit(0xE4850004)


def setcfg(a, val):
    a.ldr_lit(0, 0x60001120); a.ldr_lit(1, val); a.emit(0xE5801000)


def op_status(a):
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
    addr = a.ins[b1][0]
    a.ins[b1] = (addr, 0x1A000000 | (((done - (addr + 8)) >> 2) & 0xFFFFFF))
    a.ldr_lit(0, 0x60001150); a.emit(0xE3A01000); a.emit(0xE5801000)


def setbit7(a, reg, cond_mask):
    a.ldr_lit(1, reg)
    a.emit(0xE5913000)
    a.emit(0xE3C33080)
    a.emit(0xE3140000 | cond_mask)
    a.emit(0x13833080)
    a.emit(0xE5813000)


def gpio39_low(a):
    a.emit(enc_mov(0, 0x27)); a.emit(enc_bl(a.pc, 0xc0000c1c))


def build():
    a = Asm(BASE)
    a.emit(enc_bl(a.pc, 0xc0000534))
    a.emit(enc_bl(a.pc, 0xc0000578))
    a.emit(0xE10F3000); a.emit(0xE3C330C0); a.emit(0xE121F003)
    a.ldr_lit(5, OUT)
    a.emit(enc_mov(4, 0))                      # i = code 0..7

    loop = a.pc
    # set mux bits from r4
    setbit7(a, MUXA, 4)
    setbit7(a, MUXB, 2)
    setbit7(a, MUXC, 1)
    # wp=0
    setcfg(a, 0x03800540)
    op_status(a)
    ldr_into0(a, 0x60001140); st_out(a)
    # wp=1
    setcfg(a, 0x03800740)
    op_status(a)
    ldr_into0(a, 0x60001140); st_out(a)
    a.emit(0xE2844001)
    a.emit(0xE3540008)
    a.emit(0x3A000000 | (((loop - (a.pc + 8)) >> 2) & 0xFFFFFF))

    # readback mux regs (currently code=7)
    ldr_into0(a, MUXA); st_out(a)
    ldr_into0(a, MUXB); st_out(a)
    ldr_into0(a, MUXC); st_out(a)
    # restore mux bits 0 + cfg wp=0 and read SR baseline
    for reg in (MUXA, MUXB, MUXC):
        a.ldr_lit(1, reg); a.emit(0xE5913000); a.emit(0xE3C33080); a.emit(0xE5813000)
    setcfg(a, 0x03800540)
    op_status(a)
    ldr_into0(a, 0x60001140); st_out(a)
    gpio39_low(a)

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
    p = Path(__file__).resolve().parent / 'payload_wp2.bin'
    p.write_bytes(blob)
    print('wrote', p.name, len(blob))
