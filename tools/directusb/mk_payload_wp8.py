#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""payload_wp8.bin — 写入能力全面测试（空闲块 896/897/898 全 FF，测完擦回 FF）
输出 @0xc0110000:
 [0] 操作前 block896 首字(期望 FFFFFFFF)
 [1] erase(896) ret
 [2] prog(896,page0,cnt1,BUF1) ret
 [3] read(896,0x800 -> RB1) ret
 [4] prog(896,page1,cnt3,BUF2) ret
 [5] read(896,0x2000 -> RB2A) ret
 [6] highprog(BUF3,0x1000,blk897,cnt1) ret   (0xc0006030)
 [7] read(897,0x2000 -> RB2B) ret
 [8] erase(896) ret
 [9] erase(897) ret
 [10] 擦后 block896 首字(期望 FFFFFFFF)
 [11] 擦后 block897 首字(期望 FFFFFFFF)
 [12] SR (cfg 0x03800540, op 0xc)
 [13] FLASH_CTR 回读
内存布局: BUF1=0xc0102000(0x800) BUF2=0xc0103000(0x1800) BUF3=0xc0105000(0x1000)
          RB1=0xc0107000(0x800) RB2A=0xc0108000(0x2000) RB2B=0xc010a000(0x2000)
结束: pin39 恢复 GPIO 输出低 → usb reinit
"""
from pathlib import Path
from mk_payload_wtest import Asm, enc_bl, enc_b, enc_mov

BASE = 0xc0100000
OUT = 0xc0110000
BUF1 = 0xc0102000
BUF2 = 0xc0103000
BUF3 = 0xc0105000
RB1 = 0xc0107000
RB2A = 0xc0108000
RB2B = 0xc010a000
P1_BASE = 0xA1000000
P2_BASE = 0xB2000000
P3_BASE = 0xC3000000
NOUT = 14


def ldr_into0(a, addr):
    a.ldr_lit(1, addr); a.emit(0xE5910000)


def st(a):
    a.emit(0xE4850004)                         # str r0,[r5],#4


def fill(a, addr, nbytes, base):
    a.ldr_lit(6, addr); a.ldr_lit(7, base); a.ldr_lit(4, nbytes // 4)
    lp = a.pc
    a.emit(0xE4867004)                         # str r7,[r6],#4
    a.emit(0xE2877001)                         # add r7,r7,#1
    a.emit(0xE2444001)                         # sub r4,r4,#1
    a.emit(0xE3540000)                         # cmp r4,#0
    a.emit(0x1A000000 | (((lp - (a.pc + 8)) >> 2) & 0xFFFFFF))


def do_erase(a, blk):
    a.ldr_lit(0, blk); a.emit(enc_bl(a.pc, 0xc0013a88)); st(a)


def do_prog(a, blk, page, cnt, buf):
    a.ldr_lit(0, blk); a.ldr_lit(1, page); a.ldr_lit(2, cnt); a.ldr_lit(3, buf)
    a.emit(enc_bl(a.pc, 0xc0013f5c)); st(a)


def do_read(a, buf, off, ln):
    a.ldr_lit(0, buf); a.ldr_lit(1, off); a.ldr_lit(2, ln)
    a.emit(enc_bl(a.pc, 0xc0014c84)); st(a)


def do_highprog(a, buf, ln, blk, cnt):
    a.emit(0xE24DD008)                         # sub sp,sp,#8
    a.emit(enc_mov(0, 0))
    a.emit(0xE58D0000); a.emit(0xE58D0004)     # [sp]=0, [sp+4]=0 (cb, arg)
    a.ldr_lit(0, buf); a.ldr_lit(1, ln); a.ldr_lit(2, blk); a.emit(enc_mov(3, cnt))
    a.emit(enc_bl(a.pc, 0xc0006030))
    a.emit(0xE28DD008)                         # add sp,sp,#8
    st(a)


def build():
    a = Asm(BASE)
    a.emit(enc_bl(a.pc, 0xc0000534))
    a.emit(enc_bl(a.pc, 0xc0000578))
    a.emit(0xE10F3000); a.emit(0xE3C330C0); a.emit(0xE121F003)
    a.ldr_lit(5, OUT)
    # 交回 WP# 复用功能
    a.emit(enc_mov(0, 0x27)); a.emit(enc_bl(a.pc, 0xc00008cc))

    ldr_into0(a, 896 * 0x20000); st(a)         # [0]
    do_erase(a, 896)                           # [1]
    fill(a, BUF1, 0x800, P1_BASE)
    do_prog(a, 896, 0, 1, BUF1)                # [2]
    do_read(a, RB1, 896 * 0x20000, 0x800)      # [3]
    fill(a, BUF2, 0x1800, P2_BASE)
    do_prog(a, 896, 1, 3, BUF2)                # [4]
    do_read(a, RB2A, 896 * 0x20000, 0x2000)    # [5]
    fill(a, BUF3, 0x1000, P3_BASE)
    do_highprog(a, BUF3, 0x1000, 897, 1)       # [6]
    do_read(a, RB2B, 897 * 0x20000, 0x2000)    # [7]
    do_erase(a, 896)                           # [8]
    do_erase(a, 897)                           # [9]
    ldr_into0(a, 896 * 0x20000); st(a)         # [10]
    ldr_into0(a, 897 * 0x20000); st(a)         # [11]
    # SR
    a.ldr_lit(0, 0x60001120); a.ldr_lit(1, 0x03800540); a.emit(0xE5801000)
    a.ldr_lit(0, 0x60001150); a.emit(0xE3A01000); a.emit(0xE5801000)
    a.ldr_lit(0, 0x60001124); a.emit(0xE3A0100C); a.emit(0xE5801000)
    a.ldr_lit(3, 0x40000)
    w = a.pc
    a.ldr_lit(0, 0x60001150); a.emit(0xE5900000); a.emit(0xE3100001)
    b1 = len(a.ins); a.emit(0)
    a.emit(0xE2433001); a.emit(0xE3530000)
    a.emit(0x1A000000 | (((w - (a.pc + 8)) >> 2) & 0xFFFFFF))
    done = a.pc
    ad = a.ins[b1][0]
    a.ins[b1] = (ad, 0x1A000000 | (((done - (ad + 8)) >> 2) & 0xFFFFFF))
    a.ldr_lit(0, 0x60001150); a.emit(0xE3A01000); a.emit(0xE5801000)
    ldr_into0(a, 0x60001140); st(a)            # [12] SR
    ldr_into0(a, 0x60001120); st(a)            # [13] FLASH_CTR
    # 恢复 pin39 GPIO 输出低
    a.emit(enc_mov(0, 0x27)); a.emit(enc_bl(a.pc, 0xc0000a8c))
    a.emit(enc_mov(0, 0x27)); a.emit(enc_bl(a.pc, 0xc0000c1c))
    # reinit + back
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
    p = Path(__file__).resolve().parent / 'payload_wp8.bin'
    p.write_bytes(blob)
    print('wrote', p.name, len(blob))
