#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""payload_in39.bin — GPIO39 三种状态下的 SR:
  [0] 输入(高阻)   [1] 输出低   [2] 输出高   [3] DIR 回读(输入时)  [4] DATA 回读(输入时)
"""
from pathlib import Path
from mk_payload_wtest import Asm, enc_bl, enc_b, enc_mov

BASE = 0xc0100000
OUT = 0xc0110000
BANK = 0x7000a000
BIT = 0x80


def op_sr(a):
    """cfg=0x03800540, op 0xc, 等 INT, 读 SR -> r0"""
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
    a.ldr_lit(0, 0x60001140); a.emit(0xE5900000)


def build():
    a = Asm(BASE)
    a.emit(enc_bl(a.pc, 0xc0000534))
    a.emit(enc_bl(a.pc, 0xc0000578))
    a.emit(0xE10F3000); a.emit(0xE3C330C0); a.emit(0xE121F003)
    a.ldr_lit(5, OUT)
    a.ldr_lit(1, BANK); a.ldr_lit(2, BIT)
    # 输入: DIR&=~bit
    a.emit(0xE5910004); a.emit(0xE1C00002); a.emit(0xE5810004)
    op_sr(a); a.emit(0xE4850004)               # [0] SR input
    # 输出低: DIR|=bit, DATA&=~bit
    a.ldr_lit(1, BANK); a.ldr_lit(2, BIT)
    a.emit(0xE5910004); a.emit(0xE1800002); a.emit(0xE5810004)
    a.emit(0xE5910000); a.emit(0xE1C00002); a.emit(0xE5810000)
    op_sr(a); a.emit(0xE4850004)               # [2] SR out low
    # 输出高: DATA|=bit
    a.ldr_lit(1, BANK); a.ldr_lit(2, BIT)
    a.emit(0xE5910000); a.emit(0xE1800002); a.emit(0xE5810000)
    op_sr(a); a.emit(0xE4850004)               # [3] SR out high
    # 收尾: 输出高保持? 还原为初始(输出低)
    a.ldr_lit(1, BANK); a.ldr_lit(2, BIT)
    a.emit(0xE5910000); a.emit(0xE1C00002); a.emit(0xE5810000)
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
    p = Path(__file__).resolve().parent / 'payload_in39.bin'
    p.write_bytes(blob)
    print('wrote', p.name, len(blob))
