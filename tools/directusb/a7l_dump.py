#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用 BootROM usb 读命令 dump 一段地址空间.

用法: python -X utf8 -B a7l_dump.py <addr_hex> <len_dec_or_0xhex> <out_file> [--check]
  --check  只读前 16 个字并打印, 确认可读后再 dump 全部

注意: 读无效地址可能把设备卡死(只能拔插). 已知可读: DDR 0xC0000000..0xC7FFFFFF (需先 init DDR).
"""
import sys, struct, time
import libusb_package

VID, PID = 0x4255, 0x0008


def main():
    if len(sys.argv) < 4:
        print(__doc__); return 2
    addr = int(sys.argv[1], 16)
    ln = int(sys.argv[2], 0)
    out = sys.argv[3]
    check = '--check' in sys.argv
    d = libusb_package.find(idVendor=VID, idProduct=PID)
    if not d:
        print('device not found'); return 1

    def rd(a):
        r = d.ctrl_transfer(0xC0, 0, (a >> 16) & 0xffff, a & 0xffff, 4, timeout=500)
        return struct.unpack('<I', bytes(r))[0]

    if check:
        for i in range(16):
            try:
                print('%08x: %08x' % (addr + 4*i, rd(addr + 4*i)))
            except Exception as e:
                print('%08x ERR %s' % (addr + 4*i, type(e).__name__))
                return 1
        return 0

    n = (ln + 3) // 4
    t0 = time.time()
    with open(out, 'wb') as f:
        for i in range(n):
            try:
                v = rd(addr + 4*i)
            except Exception as e:
                print('READ FAIL at %#x: %s (got %d/%d words)' % (addr + 4*i, type(e).__name__, i, n))
                break
            f.write(struct.pack('<I', v))
            if i % 4096 == 0 and i:
                print('  %d/%d (%.1fs)' % (i, n, time.time() - t0), flush=True)
    print('done -> %s (%.1fs)' % (out, time.time() - t0))
    return 0


if __name__ == '__main__':
    sys.exit(main())
