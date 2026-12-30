#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""payload_wp4.bin — 给 BLD 的 ctx[0](FLASH_CTR 基值 @0xc0033d40) 或上 NAND_CTR_XS(0x80),
然后调 BLD 官方擦/写函数对 空闲块 896(0x7000000, 全FF) 做 erase + program + 读回。
输出 @0xc0110000:
 [0] 操作前 block896 首字 (期望 FFFFFFFF)
 [1] erase 0xc0013a88(896) 返回值
 [2] program 0xc0013f5c(896,0,1,0xc0101000) 返回值
 [3..6] 读回首 4 word (期望 a5a5xxxx 图案)
 [7] FLASH_STA (cfg=ctx|0x80 + op0xc)
 [8] ctx[0] 原值
 [9] ctx[0] 用过的值(ctx|0x80)
结束: 恢复 ctx[0] → usb reinit → 回循环
"""
from pathlib import Path
from mk_payload_wtest import Asm, enc_bl, enc_b, enc_mov

BASE = 0xc0100000
OUT = 0xc0110000
CTX = 0xc0033d40
BUF = 0xc0101000
RB = 0xc0102000
BLK = 896
BLK_OFF = BLK * 0x20000


def ldr_into0(a, addr):
    a.ldr_lit(1, addr); a.emit(0xE5910000)


def op_status(a):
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


def build():
    a = Asm(BASE)
    a.emit(enc_bl(a.pc, 0xc0000534))
    a.emit(enc_bl(a.pc, 0xc0000578))
    a.emit(0xE10F3000); a.emit(0xE3C330C0); a.emit(0xE121F003)
    a.ldr_lit(5, OUT)

    # save ctx[0], set ctx[0] |= 0x80
    a.ldr_lit(1, CTX); a.emit(0xE5910000)      # r0 = ctx[0]
    st = lambda: a.emit(0xE4850004)
    # out[8] = orig  -> 写顺序: 先把 orig 存到 out[8]? 顺序方便: 先存 orig 到 out[8] 需要定址写.
    # 简单做法: 直接先存 orig 到 out 最后, 这里用固定地址写
    a.ldr_lit(2, OUT + 0x20); a.emit(0xE5820000)   # [OUT+0x20] = orig
    a.emit(0xE3800080)                          # orr r0,r0,#0x80
    a.ldr_lit(2, OUT + 0x24); a.emit(0xE5820000)   # [OUT+0x24] = ctx|0x80
    a.ldr_lit(1, CTX); a.emit(0xE5810000)       # *CTX = r0

    # [0] block 896 首字 (before)
    a.ldr_lit(0, RB); a.ldr_lit(1, BLK_OFF); a.ldr_lit(2, 0x10)
    a.emit(enc_bl(a.pc, 0xc0014c84))
    a.ldr_lit(1, RB); a.emit(0xE5910000); st()

    # [1] erase
    a.ldr_lit(0, BLK); a.emit(enc_bl(a.pc, 0xc0013a88)); st()

    # fill 0x800 bytes at BUF with 0xA5A50000+i
    a.ldr_lit(6, BUF); a.ldr_lit(7, 0xA5A50000); a.ldr_lit(4, 0x200)
    fl = a.pc
    a.emit(0xE4867004)                          # str r7,[r6],#4
    a.emit(0xE2877001)                          # add r7,r7,#1
    a.emit(0xE2444001); a.emit(0xE3540000)
    a.emit(0x1A000000 | (((fl - (a.pc + 8)) >> 2) & 0xFFFFFF))

    # [2] program
    a.ldr_lit(0, BLK); a.emit(enc_mov(1, 0)); a.emit(enc_mov(2, 1)); a.ldr_lit(3, BUF)
    a.emit(enc_bl(a.pc, 0xc0013f5c)); st()

    # [3..6] readback
    a.ldr_lit(0, RB); a.ldr_lit(1, BLK_OFF); a.ldr_lit(2, 0x10)
    a.emit(enc_bl(a.pc, 0xc0014c84))
    for k in range(4):
        a.ldr_lit(1, RB + 4 * k); a.emit(0xE5910000); st()

    # [7] SR with cfg = ctx|0x80
    a.ldr_lit(1, OUT + 0x24); a.emit(0xE5910000)
    a.ldr_lit(2, 0x60001120); a.emit(0xE5820000)
    op_status(a)
    ldr_into0(a, 0x60001140); st()

    # restore ctx[0]
    a.ldr_lit(1, OUT + 0x20); a.emit(0xE5910000)
    a.ldr_lit(2, CTX); a.emit(0xE5820000)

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
    p = Path(__file__).resolve().parent / 'payload_wp4.bin'
    p.write_bytes(blob)
    print('wrote', p.name, len(blob))
