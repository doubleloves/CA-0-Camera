#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""payload_wp5.bin — FIO_CTR(0x60001000) 单比特翻转 66 组 + FLASH_CTR 写/回读验证
表 @0xc0100800: [0..1] 原值(0x105,0x100); [2..33] 0x105 翻转; [34..65] 0x100 翻转
每组: FLASH_CTR=0x03800540, FIO_CTR=val, op 0xc, 等INT(带超时), 读 SR → OUT[i]
输出 @0xc0110000 [0..65]; [66]=写0x740后FLASH_CTR回读; [67]=恢复后SR
结束: 恢复 FIO_CTR=0x105, FLASH_CTR=0x03800540 → usb reinit
"""
import struct
from pathlib import Path
from mk_payload_wtest import Asm, enc_bl, enc_b, enc_mov

BASE = 0xc0100000
TAB = BASE + 0x800
OUT = 0xc0110000

FIO_BASES = [0x105, 0x100]
VALS = []
for b in FIO_BASES:
    VALS.append(b)
    for k in range(32):
        VALS.append(b ^ (1 << k))


def op_sr(a, cfg=0x03800540):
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
    a.ldr_lit(6, TAB)
    a.ldr_lit(8, 0x60001000)
    a.ldr_lit(9, 0x60001124)
    a.ldr_lit(10, 0x60001150)
    a.ldr_lit(11, 0x60001140)
    a.ldr_lit(4, len(VALS))
    loop = a.pc
    a.emit(0xE4960004)                         # ldr r0,[r6],#4
    a.emit(0xE5880000)                         # str r0,[r8] : FIO_CTR=val
    a.ldr_lit(0, 0x60001120)
    a.ldr_lit(1, 0x03800540)
    a.emit(0xE5801000)                         # FLASH_CTR
    a.emit(0xE3A00000); a.emit(0xE58A0000)     # INT=0
    a.emit(0xE3A0000C); a.emit(0xE5890000)     # CMD=0xc
    a.ldr_lit(3, 0x8000)
    w = a.pc
    a.emit(0xE59A0000); a.emit(0xE3100001)
    b1 = len(a.ins); a.emit(0)
    a.emit(0xE2433001); a.emit(0xE3530000)
    a.emit(0x1A000000 | (((w - (a.pc + 8)) >> 2) & 0xFFFFFF))
    done = a.pc
    ad = a.ins[b1][0]
    a.ins[b1] = (ad, 0x1A000000 | (((done - (ad + 8)) >> 2) & 0xFFFFFF))
    a.emit(0xE3A00000); a.emit(0xE58A0000)
    a.emit(0xE59B0000); a.emit(0xE4850004)     # SR
    a.emit(0xE2444001); a.emit(0xE3540000)
    a.emit(0x1A000000 | (((loop - (a.pc + 8)) >> 2) & 0xFFFFFF))
    # readback FLASH_CTR after writing 0x740
    a.ldr_lit(0, 0x60001120); a.ldr_lit(1, 0x03800740); a.emit(0xE5801000)
    a.ldr_lit(0, 0x60001120); a.emit(0xE5900000); a.emit(0xE4850004)
    # restore FIO_CTR=0x105, FLASH_CTR=0x03800540, then read SR
    a.ldr_lit(0, 0x60001000); a.ldr_lit(1, 0x105); a.emit(0xE5801000)
    op_sr(a)
    a.emit(0xE4850004)
    a.emit(enc_bl(a.pc, 0xc000418c))
    a.emit(enc_mov(0, 0xc))
    a.emit(enc_bl(a.pc, 0xc00010c4))
    a.ldr_lit(3, 0xc0033c48); a.emit(enc_mov(2, 1)); a.emit(0xE5832000)
    a.emit(enc_bl(a.pc, 0xc0003cdc))
    a.ldr_lit(4, 0xc0033c18); a.emit(enc_mov(0, 0)); a.emit(0xE5840000)
    a.emit(enc_b(a.pc, 0xc00049d8))
    blob, pool = a.finish()
    code = bytearray(blob)
    code += b'\0' * (TAB - BASE - len(code))
    for v in VALS:
        code += struct.pack('<I', v)
    return bytes(code)


if __name__ == '__main__':
    blob = build()
    p = Path(__file__).resolve().parent / 'payload_wp5.bin'
    p.write_bytes(blob)
    Path(__file__).resolve().parent.joinpath('wp5_cfgs.txt').write_text(
        '\n'.join('%08x' % v for v in VALS))
    print('wrote', p.name, len(blob), len(VALS))
