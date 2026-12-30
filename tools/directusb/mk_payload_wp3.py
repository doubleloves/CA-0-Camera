#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""payload_wp3.bin — FLASH_CTR 单比特翻转扫描 (两个基值 × 32 bits + 原值 = 66 组)
每组: FLASH_CTR=cfg → op 0xc → 等INT → 读 FLASH_STA → 写 OUT
表放在 0xc0100800, 输出 @0xc0110000 [0..65]
结束: 恢复 FLASH_CTR=0x03800540 → usb reinit → 回循环
"""
import struct
from pathlib import Path
from mk_payload_wtest import Asm, enc_bl, enc_b, enc_mov

BASE = 0xc0100000
TAB = BASE + 0x800
OUT = 0xc0110000

BASES = [0x03800540, 0x06e80540]
CFGS = []
for b in BASES:
    CFGS.append(b)
    for k in range(32):
        CFGS.append(b ^ (1 << k))


def build():
    a = Asm(BASE)
    a.emit(enc_bl(a.pc, 0xc0000534))
    a.emit(enc_bl(a.pc, 0xc0000578))
    a.emit(0xE10F3000); a.emit(0xE3C330C0); a.emit(0xE121F003)
    a.ldr_lit(5, OUT)
    a.ldr_lit(6, TAB)
    a.ldr_lit(8, 0x60001120)
    a.ldr_lit(9, 0x60001124)
    a.ldr_lit(10, 0x60001150)
    a.ldr_lit(11, 0x60001140)
    a.ldr_lit(4, len(CFGS))
    loop = a.pc
    a.emit(0xE4960004)                         # ldr r0,[r6],#4
    a.emit(0xE5880000)                         # str r0,[r8]
    a.emit(0xE3A00000)                         # mov r0,#0
    a.emit(0xE58A0000)                         # str r0,[r10]
    a.emit(0xE3A0000C)                         # mov r0,#0xc
    a.emit(0xE5890000)                         # str r0,[r9]
    a.ldr_lit(3, 0x8000)
    w = a.pc
    a.emit(0xE59A0000)                         # ldr r0,[r10]
    a.emit(0xE3100001)                         # tst r0,#1
    b1 = len(a.ins); a.emit(0)
    a.emit(0xE2433001)                         # sub r3,r3,#1
    a.emit(0xE3530000)                         # cmp r3,#0
    a.emit(0x1A000000 | (((w - (a.pc + 8)) >> 2) & 0xFFFFFF))
    done = a.pc
    ad = a.ins[b1][0]
    a.ins[b1] = (ad, 0x1A000000 | (((done - (ad + 8)) >> 2) & 0xFFFFFF))
    a.emit(0xE3A00000); a.emit(0xE58A0000)     # INT=0
    a.emit(0xE59B0000)                         # ldr r0,[r11]
    a.emit(0xE4850004)                         # str r0,[r5],#4
    a.emit(0xE2444001)                         # sub r4,r4,#1
    a.emit(0xE3540000)                         # cmp r4,#0
    a.emit(0x1A000000 | (((loop - (a.pc + 8)) >> 2) & 0xFFFFFF))
    # restore cfg
    a.ldr_lit(0, 0x60001120); a.ldr_lit(1, 0x03800540); a.emit(0xE5801000)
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
    for v in CFGS:
        code += struct.pack('<I', v)
    return bytes(code)


if __name__ == '__main__':
    blob = build()
    p = Path(__file__).resolve().parent / 'payload_wp3.bin'
    p.write_bytes(blob)
    Path(__file__).resolve().parent.joinpath('wp3_cfgs.txt').write_text(
        '\n'.join('%08x' % v for v in CFGS))
    print('wrote', p.name, len(blob), 'entries', len(CFGS))
