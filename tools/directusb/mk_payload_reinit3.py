#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""payload_reinit3.bin — 修正顺序: 先开 IRQ 再调 0xc000418c

payload_reinit2 卡死原因: 0xc000418c 内部
    bl 0xc0001fe0(2) ; 读 [0xc0033c08] 标志 (由中断处理置位)
    cmp r0,#1 ; bls 循环等待 >1
而 payload 入口 IRQ 是 exec 路径屏蔽的 → 死等。
所以必须先 msr cpsr 开 IRQ, 再 418c → 10c4(0xc) → [c3c48]=1 → 3cdc → 清 state → b loop。
"""
import struct
from pathlib import Path
from mk_payload_wtest import Asm, enc_bl, enc_b, enc_mov

BASE = 0xc0100000
MARK_ADDR = 0xc00f0000
MARK_VAL = 0x1234


def build():
    a = Asm(BASE)
    a.emit(enc_bl(a.pc, 0xc0000534))     # I on
    a.emit(enc_bl(a.pc, 0xc0000578))     # D on
    a.emit(0xE10F3000)                   # mrs r3, cpsr
    a.emit(0xE3C330C0)                   # bic r3, r3, #0xc0   (IRQ+FIQ unmask)
    a.emit(0xE121F003)                   # msr cpsr_c, r3
    a.emit(enc_bl(a.pc, 0xc000418c))     # usb phy reset (needs IRQ!)
    a.emit(enc_mov(0, 0xc))
    a.emit(enc_bl(a.pc, 0xc00010c4))     # clear pending irq bit 12
    a.ldr_lit(3, 0xc0033c48)
    a.emit(enc_mov(2, 1))
    a.emit(0xE5832000)                   # str r2,[r3]  usb-isr ready
    a.emit(enc_bl(a.pc, 0xc0003cdc))     # usb device init
    a.ldr_lit(5, MARK_ADDR)
    a.ldr_lit(0, MARK_VAL)
    a.emit(0xE5850000)                   # str r0,[r5]  marker
    a.ldr_lit(4, 0xc0033c18)
    a.emit(enc_mov(0, 0))
    a.emit(0xE5840000)                   # str r0,[r4]  state=0
    a.emit(enc_b(a.pc, 0xc00049d8))      # back to usbdl loop
    blob, pool = a.finish()
    return blob, pool


if __name__ == '__main__':
    blob, pool = build()
    p = Path(__file__).resolve().parent / 'payload_reinit3.bin'
    p.write_bytes(blob)
    print('wrote', p.name, len(blob), 'bytes', blob.hex())
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_LITTLE_ENDIAN
    md = Cs(CS_ARCH_ARM, CS_MODE_ARM | CS_MODE_LITTLE_ENDIAN)
    for i in md.disasm(blob[:0x50], BASE):
        print('%08x: %-8s %s' % (i.address, i.mnemonic, i.op_str))
    print('pool:', {hex(k): hex(v) for k, v in sorted(pool.items())})
