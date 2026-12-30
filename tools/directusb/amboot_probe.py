#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Amboot 里程碑探针: 在指定检查点打桩, exec Amboot, 看能否写回 marker 并返回 BootROM.

用法: python -X utf8 -B amboot_probe.py <checkpoint_va_hex>
  检查点 VA 是 Amboot 载入 0xc0000000 后的运行地址 = 0xc0000000 + (文件偏移 - 0x1900)
  例: 0xc00001f4 (file 0x1af4, 第一个 bl 之前)
"""
import sys, struct, time
import libusb_package, keystone

FW = r'D:/360行车记录仪/analysis/j501_parts/A7LS-Firmware.bin'
L = 0x21ea8
BASE = 0xc0000000
STUB1 = 0xC1000000
PROBE = 0xC1000200
SAVE_LR = 0xC1FFFFF0
MARKER = 0xC1FFFFF4


def main():
    if len(sys.argv) < 2:
        print(__doc__); return 2
    chk = int(sys.argv[2] if sys.argv[1] == '--va' else sys.argv[1], 16)
    d = libusb_package.find(idVendor=0x4255, idProduct=0x0008)
    if not d:
        print('device not found'); return 1

    def wr(a, v):
        r = d.ctrl_transfer(0x40, 0, 0, 0, struct.pack('<III', 0x30000000, a, v), timeout=1000)
        if r != 12: raise IOError('wr fail %x' % a)

    def rd(a):
        return struct.unpack('<I', bytes(d.ctrl_transfer(0xC0, 0, (a >> 16) & 0xffff, a & 0xffff, 4, timeout=1000)))[0]

    fw = open(FW, 'rb').read()
    payload = fw[0x1900:0x1900 + L]
    # 1) load payload to DDR
    nw = (len(payload) + 3) // 4
    for i in range(nw):
        ch = payload[4 * i:4 * i + 4]; ch = ch + b'\0' * (4 - len(ch))
        wr(BASE + 4 * i, struct.unpack('<I', ch)[0])
    print('payload loaded')

    ks = keystone.Ks(keystone.KS_ARCH_ARM, keystone.KS_MODE_ARM)

    # 2) entry stub: save LR, run orig 4 insns, continue at BASE+0x10
    orig = b''.join(struct.pack('<I', rd(BASE + 0x40 + 4 * i)) for i in range(4))
    p1 = bytes(ks.asm("movw r12,#0xFFF0\nmovt r12,#0xC1FF\nstr lr,[r12]\n")[0])
    p2 = bytes(ks.asm("movw r12,#0x0050\nmovt r12,#0xC000\nbx r12\n")[0])
    stub1 = p1 + orig + p2
    for i in range(0, len(stub1), 4):
        wr(STUB1 + i, struct.unpack('<I', stub1[i:i + 4])[0])
    br = 0xEA000000 | (((STUB1 - (BASE + 0x40 + 8)) >> 2) & 0xFFFFFF)
    wr(BASE + 0x40, br)
    print('entry stub + branch ok')

    # 3) probe stub: write marker=chk-id, restore LR, bx lr
    mid = 0xC0DE0000 | (chk & 0xFFFF)
    code = ("movw r12,#0xFFF4\nmovt r12,#0xC1FF\n"
            "movw r3,#0x%04x\nmovt r3,#0x%04x\n"
            "str r3,[r12]\n"
            "movw r12,#0xFFF0\nmovt r12,#0xC1FF\n"
            "ldr lr,[r12]\nbx lr\n") % (mid & 0xFFFF, (mid >> 16) & 0xFFFF)
    pstub = bytes(ks.asm(code)[0])
    for i in range(0, len(pstub), 4):
        wr(PROBE + i, struct.unpack('<I', pstub[i:i + 4])[0])
    # patch checkpoint -> probe
    b2 = 0xEA000000 | (((PROBE - (chk + 8)) >> 2) & 0xFFFFFF)
    old = rd(chk)
    wr(chk, b2)
    print('checkpoint %#x patched: %#x -> %#x (was %#x)' % (chk, b2, PROBE, old))

    # 4) exec amboot
    r = d.ctrl_transfer(0x40, 0, 0, 0, struct.pack('<III', 0x10000, BASE + 0x40, 0), timeout=1000)
    print('exec sent r=', r)

    # 5) poll marker (usb may come back after probe returns)
    res = 'NO_RETURN(timeout)'
    for k in range(15):
        time.sleep(1.0)
        dd = libusb_package.find(idVendor=0x4255, idProduct=0x0008)
        if not dd:
            continue
        try:
            v = struct.unpack('<I', bytes(dd.ctrl_transfer(0xC0, 0, 0xC1FF, 0xFFF4, 4, timeout=800)))[0]
            res = 'RETURNED marker=%#x' % v
            break
        except Exception:
            continue
    print('RESULT:', res)
    return 0


if __name__ == '__main__':
    sys.exit(main())
