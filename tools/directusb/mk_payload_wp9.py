#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mk_payload_wp9.py <mode> — wp8 拆分后的分步写入测试
 mode a: alt → 读896首字 → erase(896) → 写 page0(cnt=1) → 读回0x800 → SR → erase → 读首字 → 恢复
 mode b: alt → erase(896) → 写 page1..3(cnt=3) → 读回0x2000 → SR → erase → 读首字 → 恢复
 mode c: alt → 读897首字 → 高层编程 0xc0006030(0x1000,blk=897,cnt=1) → 读回0x2000 → erase → 读首字 → 恢复
输出 @0xc0110000 见各 mode 注释（word 顺序）; 缓冲区: BUF1 0xc0102000 BUF2 0xc0103000 BUF3 0xc0105000
RB 0xc0107000 (0x2000)
"""
import sys
from pathlib import Path
from mk_payload_wtest import Asm, enc_bl, enc_b, enc_mov

BASE = 0xc0100000
OUT = 0xc0110000
BUF1 = 0xc0102000
BUF2 = 0xc0103000
BUF3 = 0xc0105000
RB = 0xc0107000
PEEK = 0xc0106000
P1, P2, P3 = 0xA1000000, 0xB2000000, 0xC3000000


def ldr_into0(a, addr):
    a.ldr_lit(1, addr); a.emit(0xE5910000)


def st(a):
    a.emit(0xE4850004)


def fill(a, addr, nbytes, base):
    a.ldr_lit(6, addr); a.ldr_lit(7, base); a.ldr_lit(4, nbytes // 4)
    lp = a.pc
    a.emit(0xE4867004); a.emit(0xE2877001)
    a.emit(0xE2444001); a.emit(0xE3540000)
    a.emit(0x1A000000 | (((lp - (a.pc + 8)) >> 2) & 0xFFFFFF))


def do_erase(a, blk):
    a.ldr_lit(0, blk); a.emit(enc_bl(a.pc, 0xc0013a88)); st(a)


def do_prog(a, blk, page, cnt, buf):
    a.ldr_lit(0, blk); a.ldr_lit(1, page); a.ldr_lit(2, cnt); a.ldr_lit(3, buf)
    a.emit(enc_bl(a.pc, 0xc0013f5c)); st(a)


def do_clean(a, buf, ln):
    a.ldr_lit(0, buf); a.ldr_lit(1, ln); a.emit(enc_bl(a.pc, 0xc0000744))


def do_read(a, buf, off, ln):
    a.ldr_lit(0, buf); a.ldr_lit(1, off); a.ldr_lit(2, ln)
    a.emit(enc_bl(a.pc, 0xc0014c84)); st(a)
    do_clean(a, buf, ln)          # 把 CPU cache 里的数据刷回 DDR，否则 usbdl 读到旧值


def do_sr(a):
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
    ldr_into0(a, 0x60001140)



def do_peek(a, blk):
    """用 0xc0014c84 读块首 16 字节到 RB, flush, 再取 RB 首字 → st()"""
    a.ldr_lit(0, PEEK); a.ldr_lit(1, blk * 0x20000); a.ldr_lit(2, 0x10)
    a.emit(enc_bl(a.pc, 0xc0014c84))
    do_clean(a, PEEK, 0x10)
    ldr_into0(a, PEEK); st(a)


def build(mode):
    a = Asm(BASE)
    a.emit(enc_bl(a.pc, 0xc0000534))
    a.emit(enc_bl(a.pc, 0xc0000578))
    a.emit(0xE10F3000); a.emit(0xE3C330C0); a.emit(0xE121F003)
    a.ldr_lit(5, OUT)
    a.emit(enc_mov(0, 0x27)); a.emit(enc_bl(a.pc, 0xc00008cc))   # 释放 WP
    if mode == 'a':
        do_peek(a, 896)                              # [0] before
        do_erase(a, 896)                            # [1]
        fill(a, BUF1, 0x800, P1)
        do_prog(a, 896, 0, 1, BUF1)                 # [2]
        do_read(a, RB, 896 * 0x20000, 0x800)        # [3] 读回 0x800 @RB
        do_sr(a); st(a)                             # [4] SR
        do_erase(a, 896)                            # [5]
        do_peek(a, 896)                              # [6] after
    elif mode == 'b':
        do_erase(a, 896)                            # [0]
        fill(a, BUF2, 0x1800, P2)
        do_prog(a, 896, 1, 3, BUF2)                 # [1]
        do_read(a, RB, 896 * 0x20000, 0x2000)       # [2] 读回 0x2000 @RB
        do_sr(a); st(a)                             # [3] SR
        do_erase(a, 896)                            # [4]
        do_peek(a, 896)                              # [5] after
    elif mode == 'c':
        do_peek(a, 897)                              # [0] before
        a.emit(0xE24DD008); a.emit(enc_mov(0, 0))
        a.emit(0xE58D0000); a.emit(0xE58D0004)
        fill(a, BUF3, 0x1000, P3)
        a.ldr_lit(0, BUF3); a.ldr_lit(1, 0x1000); a.ldr_lit(2, 897); a.emit(enc_mov(3, 1))
        a.emit(enc_bl(a.pc, 0xc0006030))
        a.emit(0xE28DD008)
        st(a)                                       # [1] highprog ret
        do_read(a, RB, 897 * 0x20000, 0x2000)       # [2] read
        do_sr(a); st(a)                             # [3] SR
        do_erase(a, 897)                            # [4]
        do_peek(a, 897)                              # [5] after
    # 恢复 pin39 GPIO 输出低
    a.emit(enc_mov(0, 0x27)); a.emit(enc_bl(a.pc, 0xc0000a8c))
    a.emit(enc_mov(0, 0x27)); a.emit(enc_bl(a.pc, 0xc0000c1c))
    a.emit(enc_bl(a.pc, 0xc000418c))
    a.emit(enc_mov(0, 0xc))
    a.emit(enc_bl(a.pc, 0xc00010c4))
    a.ldr_lit(3, 0xc0033c48); a.emit(enc_mov(2, 1)); a.emit(0xE5832000)
    a.emit(enc_bl(a.pc, 0xc0003cdc))
    a.ldr_lit(4, 0xc0033c18); a.emit(enc_mov(0, 0)); a.emit(0xE5840000)
    a.emit(enc_b(a.pc, 0xc00049d8))
    return a.finish()


if __name__ == '__main__':
    mode = sys.argv[1]
    blob, pool = build(mode)
    p = Path(__file__).resolve().parent / ('payload_wp9%s.bin' % mode)
    p.write_bytes(blob)
    print('wrote', p.name, len(blob))
