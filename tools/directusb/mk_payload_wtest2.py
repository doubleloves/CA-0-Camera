#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""payload_wtest2.bin — 擦/写/读回 block 700，然后重初始化 USB 回 usbdl。

顺序参考 payload_reinit3（先开 IRQ 再 418c，已实测成功）：
  1) 0534/0578 cache on
  2) msr cpsr 开 IRQ
  3) 0xc0013a88(700)               擦除 → mailbox[0]
  4) 0xc0013f5c(700,0,1,0xc0101000) 编页  → mailbox[1]
  5) 0xc0014c84(0xc0103000, 0x5780000, 0x800) 读回 → mailbox[2]
  6) 418c → 10c4(0xc) → [c3c48]=1 → 3cdc  (USB 重初始化)
  7) [0xc0033c18]=0 → b 0xc00049d8

mailbox @0xc0100800: [0]=erase, [1]=program, [2]=read_ret(bytes)
page 数据 @0xc0101000; 读回 @0xc0103000
"""
import struct
from pathlib import Path
from mk_payload_wtest import Asm, enc_bl, enc_b, enc_mov, enc_str_imm

BASE = 0xc0100000
BLK = 700
BLK_OFF = BLK * 0x20000
BUF_PAGE = 0xc0101000
BUF_RB = 0xc0103000
MAILBOX = 0xc0100800


def build():
    a = Asm(BASE)
    a.emit(enc_bl(a.pc, 0xc0000534))     # I on
    a.emit(enc_bl(a.pc, 0xc0000578))     # D on
    a.emit(0xE10F3000)                   # mrs r3, cpsr
    a.emit(0xE3C330C0)                   # bic r3,r3,#0xc0
    a.emit(0xE121F003)                   # msr cpsr_c, r3   (IRQ/FIQ unmask)
    # erase
    a.ldr_lit(0, BLK)
    a.emit(enc_bl(a.pc, 0xc0013a88))
    a.ldr_lit(1, MAILBOX)
    a.emit(enc_str_imm(0, 1, 0))         # mailbox[0]
    # program page 0
    a.ldr_lit(0, BLK)
    a.emit(enc_mov(1, 0))
    a.emit(enc_mov(2, 1))
    a.ldr_lit(3, BUF_PAGE)
    a.emit(enc_bl(a.pc, 0xc0013f5c))
    a.ldr_lit(1, MAILBOX)
    a.emit(enc_str_imm(0, 1, 4))         # mailbox[1]
    # readback
    a.ldr_lit(0, BUF_RB)
    a.ldr_lit(1, BLK_OFF)
    a.ldr_lit(2, 0x800)
    a.emit(enc_bl(a.pc, 0xc0014c84))
    a.ldr_lit(1, MAILBOX)
    a.emit(enc_str_imm(0, 1, 8))         # mailbox[2]
    # usb reinit (success order)
    a.emit(enc_bl(a.pc, 0xc000418c))
    a.emit(enc_mov(0, 0xc))
    a.emit(enc_bl(a.pc, 0xc00010c4))
    a.ldr_lit(3, 0xc0033c48)
    a.emit(enc_mov(2, 1))
    a.emit(0xE5832000)                   # str r2,[r3]
    a.emit(enc_bl(a.pc, 0xc0003cdc))
    # clear state, back to loop
    a.ldr_lit(4, 0xc0033c18)
    a.emit(enc_mov(0, 0))
    a.emit(0xE5840000)                   # str r0,[r4]
    a.emit(enc_b(a.pc, 0xc00049d8))
    return a.finish()


if __name__ == '__main__':
    blob, pool = build()
    p = Path(__file__).resolve().parent / 'payload_wtest2.bin'
    p.write_bytes(blob)
    print('wrote', p.name, len(blob), 'bytes')
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_LITTLE_ENDIAN
    md = Cs(CS_ARCH_ARM, CS_MODE_ARM | CS_MODE_LITTLE_ENDIAN)
    for i in md.disasm(blob[:0x80], BASE):
        print('%08x: %-8s %s' % (i.address, i.mnemonic, i.op_str))
    print('pool:', {hex(k): hex(v) for k, v in sorted(pool.items())})
