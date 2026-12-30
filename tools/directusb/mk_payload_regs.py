#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""payload_regs.bin — 擦+编程后把 flash 控制器寄存器抓回 mailbox
  [0xc0100800]=erase_ret  [0xc0100804]=prog_ret  [0xc0100808]=read_ret
  [0xc0100820..]=擦后寄存器快照  [0xc0100880..]=编程后寄存器快照 (各 13 个 word, 按 REGS 顺序)
REGS = 0x60001000,0x60001080,0x60001084,0x6000108c,0x60001120,0x60001124,0x60001140,0x60001150,
       0x60012300,0x60012304,0x60012308,0x6001230c,0x600123f0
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
D1 = MAILBOX + 0x20
D2 = MAILBOX + 0x80
REGS = [0x60001000, 0x60001080, 0x60001084, 0x6000108c, 0x60001120, 0x60001124,
        0x60001140, 0x60001150, 0x60012300, 0x60012304, 0x60012308, 0x6001230c, 0x600123f0]


def dump_regs(a, out_addr):
    a.ldr_lit(5, out_addr)
    for r in REGS:
        a.ldr_lit(1, r)
        a.emit(0xE5910000)          # ldr r0,[r1]
        a.emit(0xE4850004)          # str r0,[r5],#4


def build():
    a = Asm(BASE)
    a.emit(enc_bl(a.pc, 0xc0000534))
    a.emit(enc_bl(a.pc, 0xc0000578))
    a.emit(0xE10F3000)
    a.emit(0xE3C330C0)
    a.emit(0xE121F003)
    # erase
    a.ldr_lit(0, BLK)
    a.emit(enc_bl(a.pc, 0xc0013a88))
    a.ldr_lit(1, MAILBOX)
    a.emit(enc_str_imm(0, 1, 0))
    dump_regs(a, D1)
    # program
    a.ldr_lit(0, BLK)
    a.emit(enc_mov(1, 0))
    a.emit(enc_mov(2, 1))
    a.ldr_lit(3, BUF_PAGE)
    a.emit(enc_bl(a.pc, 0xc0013f5c))
    a.ldr_lit(1, MAILBOX)
    a.emit(enc_str_imm(0, 1, 4))
    dump_regs(a, D2)
    # readback
    a.ldr_lit(0, BUF_RB)
    a.ldr_lit(1, BLK_OFF)
    a.ldr_lit(2, 0x800)
    a.emit(enc_bl(a.pc, 0xc0014c84))
    a.ldr_lit(1, MAILBOX)
    a.emit(enc_str_imm(0, 1, 8))
    # usb reinit + back
    a.emit(enc_bl(a.pc, 0xc000418c))
    a.emit(enc_mov(0, 0xc))
    a.emit(enc_bl(a.pc, 0xc00010c4))
    a.ldr_lit(3, 0xc0033c48)
    a.emit(enc_mov(2, 1))
    a.emit(0xE5832000)
    a.emit(enc_bl(a.pc, 0xc0003cdc))
    a.ldr_lit(4, 0xc0033c18)
    a.emit(enc_mov(0, 0))
    a.emit(0xE5840000)
    a.emit(enc_b(a.pc, 0xc00049d8))
    return a.finish()


if __name__ == '__main__':
    blob, pool = build()
    (Path(__file__).resolve().parent / 'payload_regs.bin').write_bytes(blob)
    print('wrote payload_regs.bin', len(blob))
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_LITTLE_ENDIAN
    md = Cs(CS_ARCH_ARM, CS_MODE_ARM | CS_MODE_LITTLE_ENDIAN)
    for i in md.disasm(blob[:0x60], BASE):
        print('%08x: %-8s %s' % (i.address, i.mnemonic, i.op_str))
