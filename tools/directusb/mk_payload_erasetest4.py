#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""payload_erasetest4.bin — RCT FIO reset 后: 重写时序/重跑 init_nand 再擦 block 500
W1: RCT reset → 手写 6 个时序(0x1128..13c) → op=0x10 cfg=0x03800540 → erase(500) → 读回
W2: RCT reset → 调 init_nand 三函数(0xc0014e80/0xc001429c/0xc0005b28) → erase(500) → 读回
W3: （对照）RCT reset → 重写时序 → op=0x11 cfg=0x06e00540 → 用 0xc0013a88 的官方函数？ 不做；改: 普通 erase 0xc0013a88（不碰 op）
另每变体记录: [st1, resp, firstword(block500@0x3e80000), word(block0@0), word(block1@0x20000), word(block700@0x5780000)]
5+... 用 6 word per variant, stride 24
"""
from pathlib import Path
from mk_payload_wtest import Asm, enc_bl, enc_b, enc_mov

BASE = 0xc0100000
OUT = 0xc0110000
RB = 0xc0103000
BLK = 500
BLK_OFF = BLK * 0x20000
TIM = [0x03030403, 0x01010101, 0x03021304, 0x03021302, 0x03020c01, 0x00140501]
STRIDE = 24

VARS = ['W1_rct_timing_op10', 'W2_rct_initnand', 'W3_rct_timing_op11']


def st(a, rr):
    a.emit(0xE5860000 | (rr << 12))
    a.emit(0xE2866004)


def emit_delay(a, count=0x40000):
    a.ldr_lit(0, count)
    lp = a.pc
    a.emit(0xE2500001)
    a.emit(0x1A000000 | (((lp - (a.pc + 8)) >> 2) & 0xFFFFFF))


def emit_rct_reset(a):
    a.ldr_lit(0, 0x70170074); a.ldr_lit(1, 8); a.emit(0xE5801000)
    emit_delay(a)
    a.ldr_lit(0, 0x70170074); a.emit(0xE3A01000); a.emit(0xE5801000)
    emit_delay(a)


def emit_timings(a):
    for i, v in enumerate(TIM):
        a.ldr_lit(0, 0x60001128 + 4 * i); a.ldr_lit(1, v); a.emit(0xE5801000)


def emit_readback_to(a, addr_off, out):
    a.ldr_lit(0, RB); a.ldr_lit(1, addr_off); a.ldr_lit(2, 0x10)
    a.emit(enc_bl(a.pc, 0xc0014c84))
    a.ldr_lit(1, RB); a.emit(0xE5910000)
    st(a, 0)


def build():
    a = Asm(BASE)
    a.emit(enc_bl(a.pc, 0xc0000534))
    a.emit(enc_bl(a.pc, 0xc0000578))
    a.emit(0xE10F3000); a.emit(0xE3C330C0); a.emit(0xE121F003)
    for i, name in enumerate(VARS):
        a.ldr_lit(6, OUT + i * STRIDE)
        emit_rct_reset(a)
        if name == 'W2_rct_initnand':
            a.emit(enc_mov(0, 0))
            a.emit(enc_bl(a.pc, 0xc0014e80))
            a.emit(enc_bl(a.pc, 0xc001429c))
            a.emit(enc_bl(a.pc, 0xc0005b28))
            # then erase via official function (its own config)
            a.ldr_lit(0, BLK); a.emit(enc_bl(a.pc, 0xc0013a88))
            st(a, 0)                                     # ret -> [0]
        else:
            emit_timings(a)
            op = 0x10 if name.endswith('op10') else 0x11
            cfg = 0x03800540 if op == 0x10 else 0x06e00540
            a.ldr_lit(0, 0x60001000); a.ldr_lit(1, op); a.emit(0xE5801000)
            a.ldr_lit(0, 0x60001080); a.ldr_lit(1, 0x800000); a.emit(0xE5801000)
            a.ldr_lit(0, 0x60001120); a.ldr_lit(1, cfg); a.emit(0xE5801000)
            a.ldr_lit(0, 0x60001150); a.emit(0xE3A01000); a.emit(0xE5801000)
            a.ldr_lit(0, 0x60001124); a.ldr_lit(1, BLK_OFF | 9); a.emit(0xE5801000)
            w = a.pc
            a.ldr_lit(0, 0x60001150); a.emit(0xE5901000)
            a.emit(0xE3110001)
            a.emit(0x0A000000 | (((w - (a.pc + 8)) >> 2) & 0xFFFFFF))
            a.ldr_lit(0, 0x6000108c); a.emit(0xE5902000)
            a.emit(0xE3A01000); a.emit(0xE5801000)
            a.ldr_lit(0, 0x60001150); a.emit(0xE5801000)
            st(a, 2)                                     # st1 ->[0]
            a.ldr_lit(0, 0x60001124); a.emit(0xE3A0100C); a.emit(0xE5801000)
            w2 = a.pc
            a.ldr_lit(0, 0x60001150); a.emit(0xE5901000)
            a.emit(0xE3110001)
            a.emit(0x0A000000 | (((w2 - (a.pc + 8)) >> 2) & 0xFFFFFF))
            a.ldr_lit(0, 0x60001140); a.emit(0xE5902000)
            st(a, 2)                                     # resp ->[1]
        # readbacks (6 words total per variant after the two above)
        emit_readback_to(a, BLK_OFF, 0)      # firstword at block500 ->[2]
        emit_readback_to(a, 0, 0)            # block0 ->[3]
        emit_readback_to(a, 0x20000, 0)      # block1 ->[4]
        emit_readback_to(a, 0x5780000, 0)    # block700 ->[5]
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
    (Path(__file__).resolve().parent / 'payload_erasetest4.bin').write_bytes(blob)
    print('wrote payload_erasetest4.bin', len(blob))
