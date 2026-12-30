#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 payload_wtest.bin — 在设备上验证 NAND 擦/写能力 + 回 usbdl。

拉框 (载入 0xc0100000):
  1) bl 0xc0000534 / 0xc0000578   I/D cache on   (IRQ 仍 masked, exec 路径留下的状态)
  2) 坏块扫描: for blk in 0..1023: u8 [0xc0102000+blk] = 0xc00057cc(blk)   (0=好)
  3) 擦除 block 700 (0xc0013a88(blk)) → mailbox[0]
  4) 编程 page0 1 页, 数据在 0xc0101000 (0xc0013f5c(blk,0,1,buf)) → mailbox[1]
  5) 读回: 0xc0014c84(0xc0103000, 700*0x20000, 0x800) → mailbox[2]
  6) USB 重初始化: 0xc000418c → 0xc00010c4(0xc) → [0xc0033c48]=1 → 0xc0003cdc → 0xc0000ed8
     清 [0xc0033c18]=0 → b 0xc00049d8  (r4=state)

mailbox @0xc0100800: [0] erase ret, [1] program ret, [2] read ret
坏块表 @0xc0102000 (1024B)
page 数据缓冲 @0xc0101000 (2048B)
读回缓冲 @0xc0103000 (2048B)
测试块 BLK=700 (offset 0x5780000): 全片备份里该块在 100% 0xFF 区
"""
import struct, sys
from pathlib import Path

BASE = 0xc0100000
BLK = 700
BLK_OFF = BLK * 0x20000
BUF_PAGE = 0xc0101000
BUF_RB = 0xc0103000
BB_ARRAY = 0xc0102000
MAILBOX = 0xc0100800


def enc_bl(addr, target):
    return 0xEB000000 | (((target - (addr + 8)) >> 2) & 0xFFFFFF)


def enc_b(addr, target):
    return 0xEA000000 | (((target - (addr + 8)) >> 2) & 0xFFFFFF)


def enc_ldr_lit(rd, addr, lit):
    off = lit - (addr + 8)
    assert 0 <= off <= 0xFFF, hex(off)
    return 0xE59F0000 | (rd << 12) | off


def enc_mov(rd, imm):
    # only 8-bit immediate (with optional rotate not needed)
    assert 0 <= imm <= 0xFF
    return 0xE3A00000 | (rd << 12) | imm


def enc_str_imm(rd, rn, imm):
    return 0xE5800000 | (rn << 16) | (rd << 12) | (imm & 0xFFF)


def enc_strb_reg(rd, rn, rm):
    return 0xE7C00000 | (rn << 16) | (rd << 12) | rm


def enc_add_imm(rd, rn, imm):
    assert 0 <= imm <= 0xFF
    return 0xE2800000 | (rn << 16) | (rd << 12) | imm


def enc_cmp_imm(rn, imm):
    assert 0 <= imm <= 0xFF
    return 0xE3500000 | (rn << 16) | imm


def enc_blx_reg(rm):
    return 0xE12FFF30 | rm


class Asm:
    def __init__(self, base):
        self.base = base
        self.ins = []      # (addr, word)
        self.lits = []     # (addr, value)
        self.pc = base
        self.lit_fixups = []

    def emit(self, w):
        self.ins.append((self.pc, w & 0xFFFFFFFF))
        self.pc += 4

    def ldr_lit(self, rd, value):
        self.lit_fixups.append((len(self.ins), rd, value))
        self.emit(0)  # placeholder

    def finish(self):
        code_end = self.pc
        pool_addr = (code_end + 7) & ~7
        pool = {}
        seen = {}
        cur = pool_addr
        for (idx, rd, value) in self.lit_fixups:
            if value not in seen:
                seen[value] = cur
                pool[cur] = value
                cur += 4
        for (idx, rd, value) in self.lit_fixups:
            addr = self.ins[idx][0]
            self.ins[idx] = (addr, enc_ldr_lit(rd, addr, seen[value]))
        out = bytearray()
        for (a, w) in self.ins:
            out += struct.pack('<I', w)
        while len(out) < pool_addr - self.base:
            out += b'\0\0\0\0'
        for a, v in sorted(pool.items()):
            out += struct.pack('<I', v)
        return bytes(out), seen


def build():
    a = Asm(BASE)
    # 1) caches on
    a.emit(enc_bl(a.pc, 0xc0000534))
    a.emit(enc_bl(a.pc, 0xc0000578))
    # 2) bad block scan
    a.ldr_lit(5, BB_ARRAY)          # r5 = BB_ARRAY
    a.emit(enc_mov(6, 0))           # r6 = block = 0
    loop_addr = a.pc
    a.emit(0xE1A00006)              # mov r0, r6
    a.emit(enc_bl(a.pc, 0xc00057cc))  # is_bad(block)
    a.emit(enc_strb_reg(0, 5, 6))   # strb r0,[r5,r6]
    a.emit(enc_add_imm(6, 6, 1))    # add r6,r6,#1
    a.ldr_lit(7, 0x400)             # r7 = 1024
    a.emit(0xE1560007)              # cmp r6, r7
    a.emit(enc_b(a.base + 0, 0))    # placeholder blo
    # patch blo target after
    blo_idx = len(a.ins) - 1
    # 3) erase
    a.ldr_lit(0, BLK)
    a.emit(enc_bl(a.pc, 0xc0013a88))
    a.ldr_lit(1, MAILBOX)
    a.emit(enc_str_imm(0, 1, 0))    # str r0,[r1]  mailbox[0]
    # 4) program page0
    a.ldr_lit(0, BLK)
    a.emit(enc_mov(1, 0))           # page 0
    a.emit(enc_mov(2, 1))           # count 1
    a.ldr_lit(3, BUF_PAGE)
    a.emit(enc_bl(a.pc, 0xc0013f5c))
    a.ldr_lit(1, MAILBOX)
    a.emit(enc_str_imm(0, 1, 4))    # mailbox[1]
    # 5) read back
    a.ldr_lit(0, BUF_RB)
    a.ldr_lit(1, BLK_OFF)
    a.ldr_lit(2, 0x800)
    a.emit(enc_bl(a.pc, 0xc0014c84))
    a.ldr_lit(1, MAILBOX)
    a.emit(enc_str_imm(0, 1, 8))    # mailbox[2]
    # 6) USB re-init
    a.emit(enc_bl(a.pc, 0xc000418c))
    a.emit(enc_mov(0, 0xc))
    a.emit(enc_bl(a.pc, 0xc00010c4))
    a.ldr_lit(3, 0xc0033c48)
    a.emit(enc_mov(2, 1))
    a.emit(0xE5832000)              # str r2,[r3]
    a.emit(enc_bl(a.pc, 0xc0003cdc))
    a.emit(enc_bl(a.pc, 0xc0000ed8))
    a.ldr_lit(4, 0xc0033c18)
    a.emit(enc_mov(0, 0))
    a.emit(0xE5840000)              # str r0,[r4]
    a.emit(enc_b(a.pc, 0xc00049d8))

    blob, pool = a.finish()
    # patch blo (cond=3, 0x3A) at blo_idx to loop_addr
    addr = a.ins[blo_idx][0]
    w = 0x3A000000 | (((loop_addr - (addr + 8)) >> 2) & 0xFFFFFF)
    out = bytearray(blob)
    struct.pack_into('<I', out, addr - BASE, w)
    return bytes(out), pool


if __name__ == '__main__':
    blob, pool = build()
    p = Path(__file__).resolve().parent / 'payload_wtest.bin'
    p.write_bytes(blob)
    print('wrote', p.name, len(blob), 'bytes; layout:')
    print('  code %#x..%#x' % (BASE, BASE + 0x120))
    print('  literals:', {hex(k): hex(v) for k, v in sorted(pool.items())})
    try:
        from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_LITTLE_ENDIAN
        md = Cs(CS_ARCH_ARM, CS_MODE_ARM | CS_MODE_LITTLE_ENDIAN)
        for i in md.disasm(blob[:0x98], BASE):
            print('%08x: %-8s %s' % (i.address, i.mnemonic, i.op_str))
    except Exception as e:
        print('capstone skip', e)
