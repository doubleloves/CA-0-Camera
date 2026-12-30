#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""payload_pmux3.bin — pin39 的 pinmux 3位做 8 组合扫描, 用 FLASH_STA bit7(WP) 反馈

对 code i=0..7: 把 0x60010024/28/2c 的 bit7 设成 (b24,b28,b2c) = (i>>2&1, i>>1&1, i&1)
   → gpio39 high (0xc0000b84(0x27)) → op=0x10 cfg=0x03800540 → [0x1124]=0x3E80009 → wait
   → st=[0x108c] → 0xc readstatus → sr=[0x1140]（此时 gpio 仍 high!）→ 读回 block500 首字
   → gpio39 low (0xc0000c1c(0x27))
每 code 3 words: [st, sr, firstword]; 输出 0xc0110000; stride 12
结束: 恢复 pin39 mux 全 0 → usb reinit → 回循环
"""
from pathlib import Path
from mk_payload_wtest import Asm, enc_bl, enc_b, enc_mov

BASE = 0xc0100000
OUT = 0xc0110000
RB = 0xc0103000
BLK_OFF = 500 * 0x20000


def st(a, rr):
    a.emit(0xE5860000 | (rr << 12))
    a.emit(0xE2866004)


def setbit7(a, reg, cond_mask):
    """r4=i: if r4 & cond_mask: set bit7 of [reg] else clear bit7"""
    a.ldr_lit(1, reg)
    a.emit(0xE5913000)                       # ldr r3,[r1]
    a.emit(0xE3C33080)                       # bic r3,r3,#0x80
    # tst r4,#mask → orrne r3,r3,#0x80
    a.emit(0xE3140000 | cond_mask)           # tst r4,#mask
    a.emit(0x13833080)                       # orrne r3,r3,#0x80
    a.emit(0xE5813000)                       # str r3,[r1]


def build():
    a = Asm(BASE)
    a.emit(enc_bl(a.pc, 0xc0000534))
    a.emit(enc_bl(a.pc, 0xc0000578))
    a.emit(0xE10F3000); a.emit(0xE3C330C0); a.emit(0xE121F003)
    a.ldr_lit(5, OUT)
    a.emit(enc_mov(4, 0))                    # i=0
    loop = a.pc
    a.ldr_lit(6, OUT)                        # r6 用作写指针? 用 r5?  简化：显式计算 out addr
    # 为了简单：把 r5 固定为 OUT，然后每 code 写 3 个 word：用 r7 = OUT + i*12
    # 计算 r7 = OUT + i*12 = OUT + i*8 + i*4
    a.emit(0xE1A07104)                       # lsl r7, r4, #2  → i*4
    a.emit(0xE0877087)                       # add r7, r7, r7, lsl #1 → i*12
    a.ldr_lit(6, OUT)
    a.emit(0xE0867007)                       # add r7, r6, r7 → out addr
    a.emit(0xE1A06007)                       # mov r6, r7  (r6 = cursor)
    # set pinmux bits
    setbit7(a, 0x60010024, 4)
    setbit7(a, 0x60010028, 2)
    setbit7(a, 0x6001002c, 1)
    # gpio high
    a.emit(enc_mov(0, 0x27)); a.emit(enc_bl(a.pc, 0xc0000b84))
    # erase seq
    a.ldr_lit(0, 0x60001000); a.ldr_lit(1, 0x10); a.emit(0xE5801000)
    a.ldr_lit(0, 0x60001080); a.ldr_lit(1, 0x800000); a.emit(0xE5801000)
    a.ldr_lit(0, 0x60001120); a.ldr_lit(1, 0x03800540); a.emit(0xE5801000)
    a.ldr_lit(0, 0x60001150); a.emit(0xE3A01000); a.emit(0xE5801000)
    a.ldr_lit(0, 0x60001124); a.ldr_lit(1, BLK_OFF | 9); a.emit(0xE5801000)
    w = a.pc
    a.ldr_lit(0, 0x60001150); a.emit(0xE5901000)
    a.emit(0xE3110001)
    a.emit(0x0A000000 | (((w - (a.pc + 8)) >> 2) & 0xFFFFFF))
    a.ldr_lit(0, 0x6000108c); a.emit(0xE5902000)
    a.emit(0xE3A01000); a.emit(0xE5801000)
    a.ldr_lit(0, 0x60001150); a.emit(0xE5801000)
    st(a, 2)                                # st
    # readstatus while gpio high
    a.ldr_lit(0, 0x60001124); a.emit(0xE3A0100C); a.emit(0xE5801000)
    w2 = a.pc
    a.ldr_lit(0, 0x60001150); a.emit(0xE5901000)
    a.emit(0xE3110001)
    a.emit(0x0A000000 | (((w2 - (a.pc + 8)) >> 2) & 0xFFFFFF))
    a.ldr_lit(0, 0x60001140); a.emit(0xE5902000)
    st(a, 2)                                # sr
    a.ldr_lit(0, 0x60001150); a.emit(0xE3A01000); a.emit(0xE5801000)
    # readback
    a.ldr_lit(0, RB); a.ldr_lit(1, BLK_OFF); a.ldr_lit(2, 0x10)
    a.emit(enc_bl(a.pc, 0xc0014c84))
    a.ldr_lit(1, RB); a.emit(0xE5910000)
    st(a, 0)                                # firstword
    # gpio low
    a.emit(enc_mov(0, 0x27)); a.emit(enc_bl(a.pc, 0xc0000c1c))
    # i++, loop
    a.emit(0xE2844001)                      # add r4,#1
    a.emit(0xE3540008)                      # cmp r4,#8
    a.emit(0x3A000000 | (((loop - (a.pc + 8)) >> 2) & 0xFFFFFF))   # blo loop
    # restore pin39 mux: clear bit7 of the 3 regs
    for reg in (0x60010024, 0x60010028, 0x6001002c):
        a.ldr_lit(1, reg); a.emit(0xE5913000); a.emit(0xE3C33080); a.emit(0xE5813000)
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
    (Path(__file__).resolve().parent / 'payload_pmux3.bin').write_bytes(blob)
    print('wrote payload_pmux3.bin', len(blob))
