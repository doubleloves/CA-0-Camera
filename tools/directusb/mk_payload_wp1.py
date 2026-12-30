#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""payload_wp1.bin — WP 真值表 + READID + GPIO 全 bank 只读快照
输出 @0xc0110000 (word 顺序):
 [0] FIO_CTR 0x60001000 (原始)
 [1] FLASH_CTR 0x60001120 (原始)
 [2] FLASH_STA 0x60001140 (原始)
 [3] FIO_STA 0x60001004
 [4] FLASH_ID 0x60001144 after READID(0xa)
 [5] FLASH_STA after READID
 [6..9]   bank0 0x70009000: DATA,DIR,AFSEL,MASK
 [10..13] bank1 0x7000a000: DATA,DIR,AFSEL,MASK
 [14..17] bank2 0x7000e000: ...
 [18..21] bank3 0x7000f000: ...
 [22] SR  gpio39=low , WP=0
 [23] SR  gpio39=high, WP=0
 [24] SR  gpio39=low , WP=1
 [25] SR  gpio39=high, WP=1
结束: 恢复 gpio39 low + 原 FLASH_CTR → usb reinit → 回循环
"""
from pathlib import Path
from mk_payload_wtest import Asm, enc_bl, enc_b, enc_mov

BASE = 0xc0100000
OUT = 0xc0110000


def rd32(a, addr, tmp=1):
    """r0 = [addr]"""
    a.ldr_lit(tmp, addr)
    a.emit(0xE5900000 | (tmp << 16))          # ldr r0,[tmp]
    a.emit(0xE5900000 | (tmp << 16))          # (dup harmless)


def ldr_into0(a, addr):
    a.ldr_lit(1, addr)
    a.emit(0xE5910000)                        # ldr r0,[r1]


def st_out(a, r=0):
    a.emit(0xE4850004)                        # str r0,[r5],#4


def setcfg(a, val):
    a.ldr_lit(0, 0x60001120); a.ldr_lit(1, val); a.emit(0xE5801000)


def gpio39(a, high):
    a.emit(enc_mov(0, 0x27))
    a.emit(enc_bl(a.pc, 0xc0000b84 if high else 0xc0000c1c))


def _cmd_wait(a, op):
    """发 op 到 FLASH_CMD, 等 INT bit0 (带上限, 防挂死), 清 INT"""
    a.ldr_lit(0, 0x60001150); a.emit(0xE3A01000); a.emit(0xE5801000)
    a.ldr_lit(0, 0x60001124)
    if op <= 0xFF:
        a.emit(enc_mov(1, op))
    else:
        a.ldr_lit(1, op)
    a.emit(0xE5801000)
    a.ldr_lit(3, 0x40000)                      # timeout counter
    w = a.pc
    a.ldr_lit(0, 0x60001150); a.emit(0xE5900000)
    a.emit(0xE3100001)                         # tst r0,#1
    b1 = len(a.ins); a.emit(0)                 # bne done
    a.emit(0xE2433001)                         # sub r3,r3,#1
    a.emit(0xE3530000)                         # cmp r3,#0
    a.emit(0x1A000000 | (((w - (a.pc + 8)) >> 2) & 0xFFFFFF))  # bne w
    done = a.pc
    addr = a.ins[b1][0]
    a.ins[b1] = (addr, 0x1A000000 | (((done - (addr + 8)) >> 2) & 0xFFFFFF))
    a.ldr_lit(0, 0x60001150); a.emit(0xE3A01000); a.emit(0xE5801000)


def op_status(a):
    _cmd_wait(a, 0xc)


def op_readid(a):
    _cmd_wait(a, 0xa)


def build():
    a = Asm(BASE)
    a.emit(enc_bl(a.pc, 0xc0000534))
    a.emit(enc_bl(a.pc, 0xc0000578))
    a.emit(0xE10F3000); a.emit(0xE3C330C0); a.emit(0xE121F003)   # irq on
    a.ldr_lit(5, OUT)

    # 1) baseline regs
    for addr in (0x60001000, 0x60001120, 0x60001140, 0x60001004):
        ldr_into0(a, addr); st_out(a)

    # 2) READID
    setcfg(a, 0x03800540)
    op_readid(a)
    ldr_into0(a, 0x60001144); st_out(a)
    ldr_into0(a, 0x60001140); st_out(a)

    # 3) GPIO banks snapshot (read only)
    for bank in (0x70009000, 0x7000a000, 0x7000e000, 0x7000f000):
        for off in (0x00, 0x04, 0x18, 0x28):
            ldr_into0(a, bank + off); st_out(a)

    # 4) truth table: (gpio39, WP bit)
    combos = [(False, 0x03800540), (True, 0x03800540),
              (False, 0x03800740), (True, 0x03800740)]
    for high, cfg in combos:
        gpio39(a, high)
        setcfg(a, cfg)
        op_status(a)
        ldr_into0(a, 0x60001140); st_out(a)

    # 5) restore
    gpio39(a, False)
    a.ldr_lit(1, OUT + 4); a.emit(0xE5910000)      # original FLASH_CTR
    a.ldr_lit(2, 0x60001120); a.emit(0xE5820000)   # str r0,[r2]

    # 6) usb reinit + back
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
    p = Path(__file__).resolve().parent / 'payload_wp1.bin'
    p.write_bytes(blob)
    print('wrote', p.name, len(blob))
