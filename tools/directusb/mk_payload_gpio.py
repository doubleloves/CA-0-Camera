#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""payload_gpio.bin — GPIO39 / pinmux / 控制器寄存器快照(只读 + 手动拉放GPIO)

分段存 mailbox @0xc0100800, 每段 NREG 个 word:
  S0: 进入时(任何操作前)
  S1: 调 0xc0000a8c(0x27) 之后   (init 对 GPIO39 的配置: dir/afsel/mask)
  S2: 调 0xc0000b84(0x27) 之后   (写前拉高 data bit7)
  S3: 调 0xc0000c1c(0x27) 之后   (拉低)
  S4: 擦除 0xc0013a88(700) 之后
  S5: 编程 0xc0013f5c(700,0,1,0xc0101000) 之后
  -> 然后 USB reinit → 清 state → 回循环
"""
import struct
from pathlib import Path
from mk_payload_wtest import Asm, enc_bl, enc_b, enc_mov, enc_str_imm

BASE = 0xc0100000
MB = 0xc0110000   # 快照输出(避开 0xc0100000..0xc0100900 的 payload 本体!)
NREG = 24
STAGES = 6
PAGE = 0xc0101000

REG = [
    0x7000a000, 0x7000a004, 0x7000a018, 0x7000a028, 0x7000a02c,   # GPIO bank 32..63 (bit7 = gpio39)
    0x70009000, 0x70009004,                                        # bank0
    0x7000e000, 0x7000f000,                                        # other banks
    0x60010024, 0x60010028, 0x6001002c,                            # pinmux block 0x60010000 +24/28/2c
    0x60003024, 0x60003028, 0x6000302c,                            # pinmux block 0x60003000 +24/28/2c
    0x6000b04c,                                                    # interface cfg
    0x60001000, 0x60001080, 0x60001084, 0x6000108c, 0x60001120, 0x60001124, 0x60001140, 0x60001144,
]


def snap(a, out_addr):
    a.ldr_lit(5, out_addr)
    for r in REG:
        a.ldr_lit(1, r)
        a.emit(0xE5910000)      # ldr r0,[r1]
        a.emit(0xE4850004)      # str r0,[r5],#4


def build():
    a = Asm(BASE)
    a.emit(enc_bl(a.pc, 0xc0000534))
    a.emit(enc_bl(a.pc, 0xc0000578))
    a.emit(0xE10F3000); a.emit(0xE3C330C0); a.emit(0xE121F003)
    snap(a, MB + 0 * NREG * 4)
    # S1: a8c(0x27)
    a.emit(enc_mov(0, 0x27))
    a.emit(enc_bl(a.pc, 0xc0000a8c))
    snap(a, MB + 1 * NREG * 4)
    # S2: b84(0x27)
    a.emit(enc_mov(0, 0x27))
    a.emit(enc_bl(a.pc, 0xc0000b84))
    snap(a, MB + 2 * NREG * 4)
    # S3: c1c(0x27)
    a.emit(enc_mov(0, 0x27))
    a.emit(enc_bl(a.pc, 0xc0000c1c))
    snap(a, MB + 3 * NREG * 4)
    # S4: erase 700
    a.ldr_lit(0, 700)
    a.emit(enc_bl(a.pc, 0xc0013a88))
    snap(a, MB + 4 * NREG * 4)
    # S5: program page
    a.ldr_lit(0, 700); a.emit(enc_mov(1, 0)); a.emit(enc_mov(2, 1))
    a.ldr_lit(3, PAGE)
    a.emit(enc_bl(a.pc, 0xc0013f5c))
    snap(a, MB + 5 * NREG * 4)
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
    (Path(__file__).resolve().parent / 'payload_gpio.bin').write_bytes(blob)
    print('wrote payload_gpio.bin', len(blob), 'bytes')
