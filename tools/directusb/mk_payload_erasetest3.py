#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""payload_erasetest3.bin — 试 FIO_CTR 的 XD 位(bit0)=0 及 RCT FIO reset 后擦除
每变体 5 word 输出(0xc0110000 + i*20): [st1, resp, firstword, FIO_STA(0x1004), FIO_ECC_RPT(0x10a4)]
V1 op=0x10 (RS, 无XD)      cfg=0x03800540
V2 op=0x14 (RS|CO, 无XD)   cfg=0x03800540
V3 op=0x00                 cfg=0x03800540
V4 op=0x04 (CO)            cfg=0x03800540
V5 op=0x10                 cfg=0x02e00140
V6 RCT FIO reset → op=0x10 cfg=0x03800540
V7 RCT FIO reset → op=0x01 cfg=0x03800540
V8 op=0x10                 cfg=0x03800540   (重复 V1 作漂移参照/无 RCT)
"""
from pathlib import Path
from mk_payload_wtest import Asm, enc_bl, enc_b, enc_mov

BASE = 0xc0100000
OUT = 0xc0110000
RB = 0xc0103000
BLK = 500
BLK_OFF = BLK * 0x20000

VARS = [
    ('op10',      0x10, 0x03800540, False),
    ('op14',      0x14, 0x03800540, False),
    ('op00',      0x00, 0x03800540, False),
    ('op04',      0x04, 0x03800540, False),
    ('op10ctx',   0x10, 0x02e00140, False),
    ('rct+op10',  0x10, 0x03800540, True),
    ('rct+op01',  0x01, 0x03800540, True),
    ('op10again', 0x10, 0x03800540, False),
]
STRIDE = 20


def st(a, rr):
    a.emit(0xE5860000 | (rr << 12))
    a.emit(0xE2866004)


def emit_delay(a, count=0x40000):
    a.ldr_lit(0, count)
    lp = a.pc
    a.emit(0xE2500001)            # subs r0,r0,#1
    a.emit(0x1A000000 | (((lp - (a.pc + 8)) >> 2) & 0xFFFFFF))


def build():
    a = Asm(BASE)
    a.emit(enc_bl(a.pc, 0xc0000534))
    a.emit(enc_bl(a.pc, 0xc0000578))
    a.emit(0xE10F3000); a.emit(0xE3C330C0); a.emit(0xE121F003)
    for i, (name, op, cfg, rct) in enumerate(VARS):
        a.ldr_lit(6, OUT + i * STRIDE)
        if rct:
            a.ldr_lit(0, 0x70170074); a.ldr_lit(1, 8); a.emit(0xE5801000)
            emit_delay(a)
            a.ldr_lit(0, 0x70170074); a.emit(0xE3A01000); a.emit(0xE5801000)
            emit_delay(a)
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
        st(a, 2)                                  # st1
        a.ldr_lit(0, 0x60001124); a.emit(0xE3A0100C); a.emit(0xE5801000)
        w2 = a.pc
        a.ldr_lit(0, 0x60001150); a.emit(0xE5901000)
        a.emit(0xE3110001)
        a.emit(0x0A000000 | (((w2 - (a.pc + 8)) >> 2) & 0xFFFFFF))
        a.ldr_lit(0, 0x60001140); a.emit(0xE5902000)
        st(a, 2)                                  # resp
        # readback
        a.ldr_lit(0, RB); a.ldr_lit(1, BLK_OFF); a.ldr_lit(2, 0x10)
        a.emit(enc_bl(a.pc, 0xc0014c84))
        a.ldr_lit(1, RB); a.emit(0xE5910000)
        st(a, 0)                                  # firstword
        a.ldr_lit(1, 0x60001004); a.emit(0xE5910000); st(a, 0)
        a.ldr_lit(1, 0x600010a4); a.emit(0xE5910000); st(a, 0)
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
    (Path(__file__).resolve().parent / 'payload_erasetest3.bin').write_bytes(blob)
    print('wrote payload_erasetest3.bin', len(blob))
