#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A7L BootROM (VID 4255 PID 0008) DDR 初始化 + 读内存 (照 draminit.so 反汇编移植).

用法:
  python -X utf8 -B a7l_ddr_init.py init          # 执行 DDR 初始化(按 spieeprom_gen.bin 表)
  python -X utf8 -B a7l_ddr_init.py init --dry    # 只打印步骤不执行
  python -X utf8 -B a7l_ddr_init.py read <addr> <n_words>
"""
import sys, time, struct, os
import libusb_package

VID, PID = 0x4255, 0x0008
HERE = os.path.dirname(os.path.abspath(__file__))
TABLE_PATH = os.path.join(HERE, 'extracted', 'app', 'sv', 'a7l', 'spieeprom_gen.bin')


def find():
    for _ in range(10):
        d = libusb_package.find(idVendor=VID, idProduct=PID)
        if d:
            return d
        time.sleep(0.3)
    return None


class Dev:
    def __init__(self, d):
        self.d = d

    def rd(self, addr):
        r = self.d.ctrl_transfer(0xC0, 0, (addr >> 16) & 0xffff, addr & 0xffff, 4, timeout=1000)
        return struct.unpack('<I', bytes(r))[0]

    def wr(self, addr, val):
        buf = struct.pack('<III', 0x30000000, addr & 0xffffffff, val & 0xffffffff)
        n = self.d.ctrl_transfer(0x40, 0, 0, 0, buf, timeout=1000)
        if n != 12:
            raise IOError('write cmd returned %r' % (n,))

    def busy(self, addr, mask, expect, limit=200000):
        for i in range(limit):
            v = self.rd(addr)
            if (v & mask) == expect:
                return True
        return False


def load_table():
    t = open(TABLE_PATH, 'rb').read()
    assert len(t) == 256, len(t)
    return t


def w32(t, off):
    return struct.unpack_from('<I', t, 8 + off)[0]


def get_ops(t):
    """按 dram init 路径生成 (op, args) 序列. t = 256 字节表, dram_tableP=t+8."""
    ops = []
    def W(addr, val): ops.append(('W', addr, val))
    def B(addr, mask, exp): ops.append(('B', addr, mask, exp))
    def S(sec): ops.append(('S', sec))

    # ---- phase 1: 0x7017xxxx (系统/时钟控制?) ----
    W(0x701700dc, w32(t, 0x40))
    W(0x70170110, w32(t, 0x44))
    W(0x70170114, w32(t, 0x48))
    W(0x701700dc, w32(t, 0x40) | 1)
    W(0x701700dc, w32(t, 0x40))
    W(0x70170090, w32(t, 0x4c))
    W(0x70170094, w32(t, 0x50))
    W(0x7017023c, w32(t, 0x5c))
    W(0x70170240, w32(t, 0x60))
    W(0x70170158, w32(t, 0x6c))
    S(1)
    # ---- phase 2: DRAM controller 0xfffe08xx ----
    W(0xfffe0804, w32(t, 0x04))
    W(0xfffe0808, w32(t, 0x08))
    W(0xfffe080c, w32(t, 0x0c))
    W(0xfffe0810, w32(t, 0x10))
    W(0xfffe0820, 0xa0)
    W(0xfffe0828, 0x60)
    W(0xfffe0824, w32(t, 0x34))
    W(0xfffe0800, 8)
    S(1)
    W(0xfffe0800, 0xc)
    S(1)
    # ---- phase 3: 0xfffe0818 sequence ----
    W(0xfffe0818, w32(t, 0x24))
    B(0xfffe0818, 0x80000000, 0)
    W(0xfffe0818, w32(t, 0x28))
    B(0xfffe0818, 0x80000000, 0)
    W(0xfffe0818, w32(t, 0x20))
    B(0xfffe0818, 0x80000000, 0)
    W(0xfffe0818, w32(t, 0x1c) | 0x100)
    B(0xfffe0818, 0x80000000, 0)
    # ---- phase 4: 0xfffe0814 sequence ----
    W(0xfffe0814, 0x10)
    B(0xfffe0814, 0x10, 0)
    W(0xfffe0814, 8)
    B(0xfffe0814, 8, 0)
    W(0xfffe0800, 0xe)
    W(0xfffe0814, 0x20)
    B(0xfffe0814, 0x20, 0)
    W(0xfffe0814, 4)
    B(0xfffe0814, 4, 0)
    # ---- phase 5 ----
    W(0xfffe0820, w32(t, 0x30))
    W(0xfffe0828, w32(t, 0x38))
    W(0xfffe0800, 0xf)
    return ops


def do_init(dev, dry=False):
    t = load_table()
    ops = get_ops(t)
    print('ops:', len(ops))
    for i, op in enumerate(ops):
        if op[0] == 'W':
            _, a, v = op
            print('%2d W %08x <- %08x' % (i, a, v))
            if not dry:
                dev.wr(a, v)
        elif op[0] == 'B':
            _, a, m, e = op
            print('%2d B %08x &%08x == %08x' % (i, a, m, e))
            if not dry:
                if not dev.busy(a, m, e):
                    print('   >>> BUSY TIMEOUT at %08x' % a)
                    return False
        else:
            print('%2d S %d s' % (i, op[1]))
            if not dry:
                time.sleep(op[1])
    print('INIT DONE', 'dry' if dry else 'executed')
    return True


def main():
    if len(sys.argv) < 2:
        print(__doc__); return 2
    d = find()
    print('device:', bool(d))
    if not d:
        return 1
    dev = Dev(d)
    if sys.argv[1] == 'init':
        dry = '--dry' in sys.argv
        ok = do_init(dev, dry)
        if ok and not dry:
            # 验证 DDR 可读
            for a in (0xC0000000, 0xC0000004, 0xC0001000):
                try:
                    print('DDR[%08x] = %08x' % (a, dev.rd(a)))
                except Exception as e:
                    print('DDR[%08x] err' % a, type(e).__name__, e)
                    break
    elif sys.argv[1] == 'read':
        a = int(sys.argv[2], 0); n = int(sys.argv[3], 0)
        for i in range(n):
            print('%08x: %08x' % (a + 4 * i, dev.rd(a + 4 * i)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
