#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""payload_bbscan.bin — 扫描 block 680..839 的坏块标志 (0xc00057cc), 存 0xc0102000
   顺便记录 [0xc0036500] 与 0xc0013554() 到 mailbox。然后 reinit → 回循环。"""
from pathlib import Path
from mk_payload_wtest import Asm, enc_bl, enc_b, enc_mov, enc_str_imm

BASE = 0xc0100000
OUT = 0xc0102000
MAILBOX = 0xc0100800
START = 680
END = 840
N = END - START


def build():
    a = Asm(BASE)
    a.emit(enc_bl(a.pc, 0xc0000534))
    a.emit(enc_bl(a.pc, 0xc0000578))
    a.emit(0xE10F3000)                   # mrs r3,cpsr
    a.emit(0xE3C330C0)
    a.emit(0xE121F003)                   # msr
    a.ldr_lit(5, OUT)
    a.emit(enc_mov(4, 0))                # i = 0
    loop = a.pc
    a.ldr_lit(0, START)
    a.emit(0xE0800004)                   # add r0, r0, r4     ; block = START + i
    a.emit(enc_bl(a.pc, 0xc00057cc))     # is_bad_block(block)
    a.emit(0xE7C50004)                   # strb r0, [r5, r4]
    a.emit(0xE2844001)                   # add r4, r4, #1
    a.ldr_lit(6, N)
    a.emit(0xE1540006)                   # cmp r4, r6
    br_pos = len(a.ins)
    a.emit(0)                            # placeholder: blo loop
    # mailbox: 0xc0036500 value, and 0xc0013554() return
    a.ldr_lit(7, 0xc0036500)
    a.emit(0xE5970000)                   # ldr r0,[r7]
    a.ldr_lit(1, MAILBOX)
    a.emit(enc_str_imm(0, 1, 0))
    a.emit(enc_bl(a.pc, 0xc0013554))
    a.ldr_lit(1, MAILBOX)
    a.emit(enc_str_imm(0, 1, 4))
    # reinit usb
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
    blob, pool = a.finish()
    # patch blo (cond=3 LO: 0x3A) to loop
    addr = a.ins[br_pos][0]
    w = 0x3A000000 | (((loop - (addr + 8)) >> 2) & 0xFFFFFF)
    out = bytearray(blob)
    import struct
    struct.pack_into('<I', out, addr - BASE, w)
    return bytes(out), pool


if __name__ == '__main__':
    blob, pool = build()
    (Path(__file__).resolve().parent / 'payload_bbscan.bin').write_bytes(blob)
    print('wrote payload_bbscan.bin', len(blob))
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_LITTLE_ENDIAN
    md = Cs(CS_ARCH_ARM, CS_MODE_ARM | CS_MODE_LITTLE_ENDIAN)
    for i in md.disasm(blob[:0x70], BASE):
        print('%08x: %-8s %s' % (i.address, i.mnemonic, i.op_str))
    print('pool:', {hex(k): hex(v) for k, v in sorted(pool.items())})
