#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""payload_pmux.bin — 对 pin 0x27(39) 试 pinmux mode 0..4，每个 mode: 擦700 → 写页 → 读回
   结果存 0xc0110000: 每个 m 4 个 word: [erase_ret, prog_ret, read_ret, readback_first_word]
   host 先往 0xc0101000 放 0x800 图样(首字 0x41424D41 'AMBA'), 往 0xc0103000 填 0
   最后 reinit usb → 清 state → 回循环
"""
import struct
from pathlib import Path
from mk_payload_wtest import Asm, enc_bl, enc_b, enc_mov, enc_str_imm

BASE = 0xc0100000
OUT = 0xc0110000
PAGE = 0xc0101000
RB = 0xc0103000
BLK = 700
BLK_OFF = BLK * 0x20000


def build():
    a = Asm(BASE)
    a.emit(enc_bl(a.pc, 0xc0000534))
    a.emit(enc_bl(a.pc, 0xc0000578))
    a.emit(0xE10F3000); a.emit(0xE3C330C0); a.emit(0xE121F003)
    a.ldr_lit(5, OUT)                    # r5 = out ptr
    a.emit(enc_mov(4, 0))                # r4 = m
    loop = a.pc
    # 0xc0000f58(0x27, m)
    a.emit(enc_mov(0, 0x27))
    a.emit(0xE1A01004)                   # mov r1, r4
    a.emit(enc_bl(a.pc, 0xc0000f58))
    # erase(700)
    a.ldr_lit(0, BLK)
    a.emit(enc_bl(a.pc, 0xc0013a88))
    a.emit(0xE4850004)                   # str r0,[r5],#4
    # program(700,0,1,PAGE)
    a.ldr_lit(0, BLK)
    a.emit(enc_mov(1, 0)); a.emit(enc_mov(2, 1))
    a.ldr_lit(3, PAGE)
    a.emit(enc_bl(a.pc, 0xc0013f5c))
    a.emit(0xE4850004)
    # readback 0xc0014c84(RB, BLK_OFF, 0x800)
    a.ldr_lit(0, RB)
    a.ldr_lit(1, BLK_OFF)
    a.ldr_lit(2, 0x800)
    a.emit(enc_bl(a.pc, 0xc0014c84))
    a.emit(0xE4850004)
    # r5 <- first word of RB
    a.ldr_lit(1, RB)
    a.emit(0xE5910000)                   # ldr r0,[r1]
    a.emit(0xE4850004)
    a.emit(0xE2844001)                   # add r4,r4,#1
    a.ldr_lit(6, 5)
    a.emit(0xE1540006)                   # cmp r4,r6
    br = len(a.ins)
    a.emit(0)
    # reinit
    a.emit(enc_bl(a.pc, 0xc000418c))
    a.emit(enc_mov(0, 0xc))
    a.emit(enc_bl(a.pc, 0xc00010c4))
    a.ldr_lit(3, 0xc0033c48); a.emit(enc_mov(2, 1)); a.emit(0xE5832000)
    a.emit(enc_bl(a.pc, 0xc0003cdc))
    a.ldr_lit(4, 0xc0033c18); a.emit(enc_mov(0, 0)); a.emit(0xE5840000)
    a.emit(enc_b(a.pc, 0xc00049d8))
    blob, pool = a.finish()
    out = bytearray(blob)
    addr = a.ins[br][0]
    w = 0x3A000000 | (((loop - (addr + 8)) >> 2) & 0xFFFFFF)   # blo loop
    struct.pack_into('<I', out, addr - BASE, w)
    return bytes(out), pool


if __name__ == '__main__':
    blob, pool = build()
    (Path(__file__).resolve().parent / 'payload_pmux.bin').write_bytes(blob)
    print('wrote payload_pmux.bin', len(blob))
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_LITTLE_ENDIAN
    md = Cs(CS_ARCH_ARM, CS_MODE_ARM | CS_MODE_LITTLE_ENDIAN)
    for i in md.disasm(blob[:0x90], BASE):
        print('%08x: %-8s %s' % (i.address, i.mnemonic, i.op_str))
