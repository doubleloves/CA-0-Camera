#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""payload_dump2.bin — 只读 dump: GPIO bank 全块 + 0x6000b000 块 + 两个 mux 块
输出 @0xc0110000 顺序:
  [0..63]   0x7000a000 .. +0xfc   (bank1: gpio32..63)
  [64..127] 0x70009000 .. +0xfc   (bank0: gpio0..31)
  [128..191] 0x6000b000 .. +0xfc
  [192..207] 0x60010000 .. +0x3c
  [208..223] 0x60003000 .. +0x3c
不改任何寄存器, 直接 reinit 回 usbdl。
"""
from pathlib import Path
from mk_payload_wtest import Asm, enc_bl, enc_b, enc_mov

BASE = 0xc0100000
OUT = 0xc0110000


def build():
    a = Asm(BASE)
    a.emit(enc_bl(a.pc, 0xc0000534))
    a.emit(enc_bl(a.pc, 0xc0000578))
    a.emit(0xE10F3000); a.emit(0xE3C330C0); a.emit(0xE121F003)
    a.ldr_lit(5, OUT)
    a.ldr_lit(3, 0x40000)                      # timeout-ish waste not needed
    blocks = [(0x7000a000, 64), (0x70009000, 64), (0x6000b000, 64),
              (0x60010000, 16), (0x60003000, 16)]
    for base, n in blocks:
        a.ldr_lit(1, base)
        a.ldr_lit(2, n)
        loop = a.pc
        a.emit(0xE5910000)                     # ldr r0,[r1]
        a.emit(0xE4850004)                     # str r0,[r5],#4
        a.emit(0xE2811004)                     # add r1,r1,#4
        a.emit(0xE2422001)                     # sub r2,r2,#1
        a.emit(0xE3520000)                     # cmp r2,#0
        a.emit(0x1A000000 | (((loop - (a.pc + 8)) >> 2) & 0xFFFFFF))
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
    p = Path(__file__).resolve().parent / 'payload_dump2.bin'
    p.write_bytes(blob)
    print('wrote', p.name, len(blob))
