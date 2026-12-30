#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""payload_erasetest2.bin — 用 kernel 的精确 FLASH_CTR 值试擦 block 500
变体（记 4 word：st1, resp, 0, firstword; 擦成功=>FFFFFFFF）:
  V1 cfg=0x03800540, FIO_CTR=0x11, 1080=0x800000
  V2 cfg=0x03800540, FIO_CTR=0x15, 1080=0x800000
  V3 cfg=0x03800540, 不写 FIO_CTR, 不写 1080   (纯 kernel 式)
  V4 cfg=0x02800540, FIO_CTR=0x11, 1080=0x800000
  V5 cfg=0x03c00540, FIO_CTR=0x11, 1080=0x800000
  V6 cfg=0x02c00540, FIO_CTR=0x11, 1080=0x800000
  V7 cfg=0x03800740 (|WP 0x200), FIO_CTR=0x11, 1080=0x800000
  V8 cfg=0x03800540 + 先不写 1000 也不写 1080, 但 FIO_CTR 用 0x105 复位到 read 态
"""
import struct
from pathlib import Path
from mk_payload_wtest import Asm, enc_bl, enc_b, enc_mov

BASE = 0xc0100000
OUT = 0xc0110000
RB = 0xc0103000
BLK = 500
BLK_OFF = BLK * 0x20000

VARS = [
    ('03800540 op11', 0x11, 0x800000, 0x03800540),
    ('03800540 op15', 0x15, 0x800000, 0x03800540),
    ('03800540 none', None, None, 0x03800540),
    ('02800540 op11', 0x11, 0x800000, 0x02800540),
    ('03c00540 op11', 0x11, 0x800000, 0x03c00540),
    ('02c00540 op11', 0x11, 0x800000, 0x02c00540),
    ('03800740(WP) op11', 0x11, 0x800000, 0x03800740),
    ('03800540 op105', 0x105, 0x800000, 0x03800540),
]


def st(a, rr):
    a.emit(0xE5860000 | (rr << 12))
    a.emit(0xE2866004)


def emit_readback(a):
    a.ldr_lit(0, RB); a.ldr_lit(1, BLK_OFF); a.ldr_lit(2, 0x10)
    a.emit(enc_bl(a.pc, 0xc0014c84))
    a.ldr_lit(1, RB); a.emit(0xE5910000)


def build():
    a = Asm(BASE)
    a.emit(enc_bl(a.pc, 0xc0000534))
    a.emit(enc_bl(a.pc, 0xc0000578))
    a.emit(0xE10F3000); a.emit(0xE3C330C0); a.emit(0xE121F003)
    for i, (name, op, d80, cfg) in enumerate(VARS):
        a.ldr_lit(6, OUT + i * 16)
        if op is not None:
            a.ldr_lit(0, 0x60001000); a.ldr_lit(1, op); a.emit(0xE5801000)
        if d80 is not None:
            a.ldr_lit(0, 0x60001080); a.ldr_lit(1, d80); a.emit(0xE5801000)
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
        st(a, 2)
        a.ldr_lit(0, 0x60001124); a.emit(0xE3A0100C); a.emit(0xE5801000)
        w2 = a.pc
        a.ldr_lit(0, 0x60001150); a.emit(0xE5901000)
        a.emit(0xE3110001)
        a.emit(0x0A000000 | (((w2 - (a.pc + 8)) >> 2) & 0xFFFFFF))
        a.ldr_lit(0, 0x60001140); a.emit(0xE5902000)
        st(a, 2)
        a.emit(enc_mov(0, 0)); st(a, 0)
        emit_readback(a); st(a, 0)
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
    (Path(__file__).resolve().parent / 'payload_erasetest2.bin').write_bytes(blob)
    print('wrote payload_erasetest2.bin', len(blob))
