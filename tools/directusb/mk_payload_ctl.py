#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""payload_ctl.bin — 把 flash 控制器寄存器块整段抓回 DDR
   0x60001000..0x60001160 (0x160 B) -> 0xc0110000
   0x60012000..0x60012400 (0x400 B) -> 0xc0110400
   然后 usb reinit → 清 state → 回循环
"""
from pathlib import Path
from mk_payload_wtest import Asm, enc_bl, enc_b, enc_mov

BASE = 0xc0100000


def copyblk(a, src, dst, size):
    a.ldr_lit(1, src)
    a.ldr_lit(2, dst)
    a.ldr_lit(3, size)
    lp = a.pc
    a.emit(0xE4910004)      # ldr r0,[r1],#4
    a.emit(0xE4820004)      # str r0,[r2],#4
    a.emit(0xE2533004)      # subs r3,r3,#4
    a.emit(0x1A000000 | (((lp - (a.pc + 8)) >> 2) & 0xFFFFFF))  # bne lp


def build():
    a = Asm(BASE)
    a.emit(enc_bl(a.pc, 0xc0000534))
    a.emit(enc_bl(a.pc, 0xc0000578))
    a.emit(0xE10F3000); a.emit(0xE3C330C0); a.emit(0xE121F003)
    copyblk(a, 0x60001000, 0xc0110000, 0x160)
    copyblk(a, 0x60012000, 0xc0110400, 0x400)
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
    (Path(__file__).resolve().parent / 'payload_ctl.bin').write_bytes(blob)
    print('wrote payload_ctl.bin', len(blob))
