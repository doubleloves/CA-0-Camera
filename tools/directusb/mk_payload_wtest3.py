#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""payload_wtest3.bin — 改调 Amboot 高层编程函数 0xc0006030

  0xc0006030(buf, len_bytes, start_block, block_count, cb, 0)
    内部: 擦块 → 循环每页 0xc0013f5c 编程 → 0xc0014740 读回校验 → 坏块处理; 返回 0 成功
  (cb=0 跳过进度回调; 栈上两字)

 payload: caches on → msr 开 IRQ → sb=0 → bl 0xc0006030 → mailbox[0]=ret
          → 0xc0014c84 读回 0xc0103000 → mailbox[1]=read_ret
          → USB reinit(成功顺序) → 清 state → b 0xc00049d8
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
    a.emit(0xE121F003)                   # msr cpsr_c, r3
    # stack args: [sp]=cb=0, [sp+4]=0
    a.emit(0xE24DD008)                   # sub sp, sp, #8
    a.emit(enc_mov(0, 0))
    a.emit(0xE58D0000)                   # str r0,[sp]
    a.emit(0xE58D0004)                   # str r0,[sp,#4]
    a.ldr_lit(0, BUF_PAGE)
    a.ldr_lit(1, 0x800)
    a.ldr_lit(2, BLK)
    a.emit(enc_mov(3, 1))
    a.emit(enc_bl(a.pc, 0xc0006030))
    a.emit(0xE28DD008)                   # add sp, sp, #8
    a.ldr_lit(1, MAILBOX)
    a.emit(enc_str_imm(0, 1, 0))         # mailbox[0] = ret
    # readback
    a.ldr_lit(0, BUF_RB)
    a.ldr_lit(1, BLK_OFF)
    a.ldr_lit(2, 0x800)
    a.emit(enc_bl(a.pc, 0xc0014c84))
    a.ldr_lit(1, MAILBOX)
    a.emit(enc_str_imm(0, 1, 4))         # mailbox[1] = read_ret
    # usb reinit (success order)
    a.emit(enc_bl(a.pc, 0xc000418c))
    a.emit(enc_mov(0, 0xc))
    a.emit(enc_bl(a.pc, 0xc00010c4))
    a.ldr_lit(3, 0xc0033c48)
    a.emit(enc_mov(2, 1))
    a.emit(0xE5832000)                   # str r2,[r3]
    a.emit(enc_bl(a.pc, 0xc0003cdc))
    a.ldr_lit(4, 0xc0033c18)
    a.emit(enc_mov(0, 0))
    a.emit(0xE5840000)                   # str r0,[r4]
    a.emit(enc_b(a.pc, 0xc00049d8))
    return a.finish()


if __name__ == '__main__':
    blob, pool = build()
    p = Path(__file__).resolve().parent / 'payload_wtest3.bin'
    p.write_bytes(blob)
    print('wrote', p.name, len(blob), 'bytes')
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_LITTLE_ENDIAN
    md = Cs(CS_ARCH_ARM, CS_MODE_ARM | CS_MODE_LITTLE_ENDIAN)
    for i in md.disasm(blob[:0x80], BASE):
        print('%08x: %-8s %s' % (i.address, i.mnemonic, i.op_str))
    print('pool:', {hex(k): hex(v) for k, v in sorted(pool.items())})
