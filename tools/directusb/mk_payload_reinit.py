#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 payload_reinit.bin —— 修正版“干完活回 usbdl 服务端”的 payload。

背景（2026-12-30 反汇编复核）:
  usbdl 主循环 0xc00049d8 只在 [0xc0033c18] bit0 == 1 时执行 [state+8] 的跳转目标
  （cmd0 p0=7/0x15 把 flags 原样写进 [0xc0033c18]，exec 后 state 仍为 7）。
  - payload_ret (bx lr) → 回 0xc0004a80 → pop 恢复 usbdl 入口保存的 lr → 退回 BLD CLI 调用者，USB 服务器没了。
  - payload_jumpback (b 0xc00049d8, r4=state) 没清 [state] → 立刻按 bit0/bit2 再 blx 0xc0100000 → 死循环重执行，USB 不响应。
  - 且 0xc0004a08.. 在 blx 前动过 [c0033c60+4] 指向的 USB 控制器寄存器，建议按 usbdl 入口流程重做一次
    (0xc000418c PHY 重置 → 0xc00010c4(0xc) 清挂起 → [c0033c48]=1 → 0xc0003cdc USB 重初始化)。

本 payload (装载/执行地址 0xc0100000):
  bl 0xc0000534        ; I-cache on
  bl 0xc0000578        ; D-cache on
  bl 0xc0000ed8        ; 中断控制器复位 + 开 IRQ
  bl 0xc000418c        ; USB PHY 重置/上电
  mov r0,#0xc
  bl 0xc00010c4        ; 清 USB 中断挂起位 12
  ldr r3, =0xc0033c48
  mov r2,#1
  str r2,[r3]          ; USB ISR 就绪标志
  bl 0xc0003cdc        ; usbdl 的 USB device 初始化
  ldr r4, =0xc0033c18
  mov r0,#0
  str r0,[r4]          ; ★ 清 simple-protocol state (flags=0)
  b 0xc00049d8         ; 回 usbdl 主循环 (r4=state)
  .word 0xc0033c48
  .word 0xc0033c18
"""
import struct, sys
from pathlib import Path

BASE = 0xc0100000

def bl(addr, target):
    off = (target - (addr + 8)) >> 2
    return 0xEB000000 | (off & 0xFFFFFF)

def b(addr, target):
    off = (target - (addr + 8)) >> 2
    return 0xEA000000 | (off & 0xFFFFFF)

def ldr_lit(rd, addr, lit_addr):
    off = lit_addr - (addr + 8)
    assert 0 <= off <= 0xfff, hex(off)
    return 0xE59F0000 | (rd << 12) | off

def mov_imm(rd, imm):
    return 0xE3A00000 | (rd << 12) | (imm & 0xff)

def str_reg(rd, rn):
    return 0xE5800000 | (rn << 16) | (rd << 12)

def build():
    A = BASE
    w = {}
    w[0x00] = bl(A + 0x00, 0xc0000534)
    w[0x04] = bl(A + 0x04, 0xc0000578)
    w[0x08] = bl(A + 0x08, 0xc0000ed8)
    w[0x0c] = bl(A + 0x0c, 0xc000418c)
    w[0x10] = mov_imm(0, 0xc)
    w[0x14] = bl(A + 0x14, 0xc00010c4)
    w[0x18] = ldr_lit(3, A + 0x18, A + 0x38)
    w[0x1c] = mov_imm(2, 1)
    w[0x20] = str_reg(2, 3)
    w[0x24] = bl(A + 0x24, 0xc0003cdc)
    w[0x28] = ldr_lit(4, A + 0x28, A + 0x3c)
    w[0x2c] = mov_imm(0, 0)
    w[0x30] = str_reg(0, 4)
    w[0x34] = b(A + 0x34, 0xc00049d8)
    w[0x38] = 0xc0033c48
    w[0x3c] = 0xc0033c18
    out = bytearray()
    for off in range(0, 0x40, 4):
        out += struct.pack('<I', w[off])
    return bytes(out)


if __name__ == '__main__':
    blob = build()
    p = Path(__file__).resolve().parent / 'payload_reinit.bin'
    p.write_bytes(blob)
    print('wrote', p.name, len(blob), 'bytes')
    print(blob.hex())
    try:
        from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_LITTLE_ENDIAN
        md = Cs(CS_ARCH_ARM, CS_MODE_ARM | CS_MODE_LITTLE_ENDIAN)
        for i in md.disasm(blob, BASE):
            print('%08x: %-8s %s' % (i.address, i.mnemonic, i.op_str))
    except Exception as e:
        print('capstone skip:', e)
