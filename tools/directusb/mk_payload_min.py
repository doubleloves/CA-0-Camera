#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""payload_min.bin — 最小 jumpback: 开 cache → 开 IRQ(cpsr) → 写 marker → 清 state → b 0xc00049d8

不碰 NAND、不做 USB PHY/设备重初始化，只验证“payload 执行完能回到 usbdl 循环并被主机重新找到”。
marker: [0xc00f0000] = 0x1234  (和 payload_ret 实验一致的观测点)
"""
import struct
from pathlib import Path
from mk_payload_wtest import Asm, enc_bl, enc_b, enc_mov

BASE = 0xc0100000
MARK_ADDR = 0xc00f0000
MARK_VAL = 0x1234


def build():
    a = Asm(BASE)
    a.emit(enc_bl(a.pc, 0xc0000534))        # I-cache on
    a.emit(enc_bl(a.pc, 0xc0000578))        # D-cache on
    a.emit(0xE10F3000)                      # mrs r3, cpsr
    a.emit(0xE3C330C0)                      # bic r3, r3, #0xc0
    a.emit(0xE121F003)                      # msr cpsr_c, r3   (unmask I/F)
    a.ldr_lit(5, MARK_ADDR)                 # r5 = 0xc00f0000
    a.ldr_lit(0, MARK_VAL)                  # r0 = 0x1234
    a.emit(0xE5850000)                      # str r0,[r5]
    a.ldr_lit(4, 0xc0033c18)                # r4 = state
    a.emit(enc_mov(0, 0))
    a.emit(0xE5840000)                      # str r0,[r4]  state=0
    a.emit(enc_b(a.pc, 0xc00049d8))         # back to usbdl main loop
    blob, pool = a.finish()
    return blob, pool


if __name__ == '__main__':
    blob, pool = build()
    p = Path(__file__).resolve().parent / 'payload_min.bin'
    p.write_bytes(blob)
    print('wrote', p.name, len(blob), 'bytes', blob.hex())
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_LITTLE_ENDIAN
    md = Cs(CS_ARCH_ARM, CS_MODE_ARM | CS_MODE_LITTLE_ENDIAN)
    for i in md.disasm(blob[:0x30], BASE):
        print('%08x: %-8s %s' % (i.address, i.mnemonic, i.op_str))
    print('pool:', {hex(k): hex(v) for k, v in sorted(pool.items())})
