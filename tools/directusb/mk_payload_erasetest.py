#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""payload_erasetest.bin — 8 个擦除变体(目标 block 500, 首字 0x23494255 'UBI#')

输出 0xc0110000, 每变体 4 个 word:
  a = std: erase 返回值 | op: st1(0x6000108c 清前值)
  b = std: 0            | op: resp(0x60001140)
  c = 0
  d = 读回 0x3E80000 首字 (擦成功 => FFFFFFFF)
"""
import struct
from pathlib import Path
from mk_payload_wtest import Asm, enc_bl, enc_b, enc_mov

BASE = 0xc0100000
OUT = 0xc0110000
RB = 0xc0103000
BLK = 500
BLK_OFF = BLK * 0x20000
CFG = 0x02e00140

VARS = [
    ('std|cfg|0x04000000', 'std', CFG | 0x04000000),
    ('std|cfg|0x00040000', 'std', CFG | 0x00040000),
    ('std|cfg|0x00080000', 'std', CFG | 0x00080000),
    ('std|cfg|0x00000400', 'std', CFG | 0x00000400),
    ('op=0x11 cfg=orig', 'op', (0x11, CFG)),
    ('op=0x15 cfg=orig', 'op', (0x15, CFG)),
    ('op=0x11 cfg|0x4000000', 'op', (0x11, CFG | 0x04000000)),
    ('op=0x15 cfg|0x4000000', 'op', (0x15, CFG | 0x04000000)),
]


def st(a, rr):
    """str rr,[r6]; add r6,r6,#4"""
    a.emit(0xE5860000 | (rr << 12))   # str rX,[r6]
    a.emit(0xE2866004)            # add r6,r6,#4


def emit_readback(a):
    a.ldr_lit(0, RB); a.ldr_lit(1, BLK_OFF); a.ldr_lit(2, 0x10)
    a.emit(enc_bl(a.pc, 0xc0014c84))
    a.ldr_lit(1, RB); a.emit(0xE5910000)      # r0 = first word


def build():
    a = Asm(BASE)
    a.emit(enc_bl(a.pc, 0xc0000534))
    a.emit(enc_bl(a.pc, 0xc0000578))
    a.emit(0xE10F3000); a.emit(0xE3C330C0); a.emit(0xE121F003)
    for i, (name, kind, arg) in enumerate(VARS):
        a.ldr_lit(6, OUT + i * 16)
        if kind == 'std':
            cfg = arg
            a.ldr_lit(0, 0xc0033d40); a.ldr_lit(1, cfg); a.emit(0xE5801000)
            a.ldr_lit(0, BLK); a.emit(enc_bl(a.pc, 0xc0013a88))
            a.ldr_lit(2, 0xc0033d40); a.ldr_lit(1, CFG); a.emit(0xE5821000)
            st(a, 0)                      # ret
            a.emit(enc_mov(0, 0)); st(a, 0)
            a.emit(enc_mov(0, 0)); st(a, 0)
        else:
            op, cfg = arg
            a.emit(enc_mov(0, 0x27)); a.emit(enc_bl(a.pc, 0xc0000b84))   # GPIO high
            a.ldr_lit(0, 0x60001080); a.ldr_lit(1, 0x800000); a.emit(0xE5801000)
            a.ldr_lit(0, 0x60001000); a.ldr_lit(1, op); a.emit(0xE5801000)
            a.ldr_lit(0, 0x60001120); a.ldr_lit(1, cfg); a.emit(0xE5801000)
            a.ldr_lit(0, 0x60001150); a.emit(0xE3A01000); a.emit(0xE5801000)
            a.ldr_lit(0, 0x60001124); a.ldr_lit(1, BLK_OFF | 9); a.emit(0xE5801000)
            w = a.pc
            a.ldr_lit(0, 0x60001150); a.emit(0xE5901000)
            a.emit(0xE3110001)
            a.emit(0x0A000000 | (((w - (a.pc + 8)) >> 2) & 0xFFFFFF))   # beq w
            a.ldr_lit(0, 0x6000108c); a.emit(0xE5902000)                  # ldr r2,[0x108c]
            a.emit(0xE3A01000); a.emit(0xE5801000)                        # clear 0x108c
            a.ldr_lit(0, 0x60001150); a.emit(0xE5801000)                  # clear 0x1150
            st(a, 2)                                                       # st1
            a.ldr_lit(0, 0x60001124); a.emit(0xE3A0100C); a.emit(0xE5801000)  # cmd 0xc
            w2 = a.pc
            a.ldr_lit(0, 0x60001150); a.emit(0xE5901000)
            a.emit(0xE3110001)
            a.emit(0x0A000000 | (((w2 - (a.pc + 8)) >> 2) & 0xFFFFFF))
            a.ldr_lit(0, 0x60001140); a.emit(0xE5902000)                  # resp
            st(a, 2)
            a.emit(enc_mov(0, 0)); st(a, 0)
            a.emit(enc_mov(0, 0x27)); a.emit(enc_bl(a.pc, 0xc0000c1c))   # GPIO low
        emit_readback(a)
        st(a, 0)
    # reinit usb + back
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
    (Path(__file__).resolve().parent / 'payload_erasetest.bin').write_bytes(blob)
    print('wrote payload_erasetest.bin', len(blob), 'bytes; pool', len(pool))
