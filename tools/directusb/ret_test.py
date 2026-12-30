#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""exec 返回通道测试(纯 ARMv5 指令, 不用 movw/movt):
  桩 @ addr: mov ip,#0xC0000000; orr ip,#0x1000; orr ip,#0x80 -> 0xC0001080
             mov r3,#0x77; str r3,[ip]; bx lr
  清 0xC0001080=0; exec addr; 关句柄; 重新 find; 读 0xC0001080.
  读回 0x77 且设备仍可读 -> EXEC+RETURN OK (exec 执行了并且 bx lr 干净返回)
  读回 0 且设备活着 -> NO-EXEC (这个地址没执行)
  读超时 -> HUNG (桩执行了但没回到命令循环/异常)
依次试多个候选地址(默认 0xC0100000, 0xC0010000, 0xC0400000).
"""
import sys, time, struct
import libusb_package

MARKER = 0xc0001080
STUB_WORDS = [0xE3A0C103, 0xE38CCA01, 0xE38CC080, 0xE3A03077, 0xE58C3000, 0xE12FFF1E]
ADDRS = [0xC0100000, 0xC0010000, 0xC0400000]


def main():
    if len(sys.argv) > 1:
        addrs = [int(a, 16) for a in sys.argv[1:]]
    else:
        addrs = ADDRS
    d = libusb_package.find(idVendor=0x4255, idProduct=0x0008)
    print('found:', bool(d), ' addrs:', [hex(a) for a in addrs])
    if not d:
        return 1

    def wr(a, v):
        r = d.ctrl_transfer(0x40, 0, 0, 0, struct.pack('<III', 0x30000000, a, v), timeout=1000)
        assert r == 12, r

    def rd(a):
        return struct.unpack('<I', bytes(d.ctrl_transfer(0xC0, 0, (a >> 16) & 0xffff, a & 0xffff, 4, timeout=1000)))[0]

    for addr in addrs:
        try:
            for i, w in enumerate(STUB_WORDS):
                wr(addr + 4*i, w)
            wr(MARKER, 0)
            back = rd(addr)
            if back != STUB_WORDS[0]:
                print('%#x: stub writeback mismatch %08x' % (addr, back)); continue
            print('%#x: stub ok, marker pre=%08x, exec...' % (addr, rd(MARKER)), flush=True)
            r = d.ctrl_transfer(0x40, 0, 0, 0, struct.pack('<III', 0x10000, addr, 0), timeout=1000)
            print('  exec r=%r' % r)
        except Exception as e:
            print('%#x: io err %s' % (addr, type(e).__name__)); break
        try:
            d._ctx.managed_close()
        except Exception:
            pass
        time.sleep(0.6)
        d2 = None
        for _ in range(5):
            d2 = libusb_package.find(idVendor=0x4255, idProduct=0x0008)
            if d2: break
            time.sleep(0.4)
        if not d2:
            print('  RESULT %#x: NO-DEVICE' % addr); break
        try:
            v = struct.unpack('<I', bytes(d2.ctrl_transfer(0xC0, 0, (MARKER >> 16) & 0xffff, MARKER & 0xffff, 4, timeout=1500)))[0]
        except Exception as e:
            print('  RESULT %#x: HUNG (%s)' % (addr, type(e).__name__)); break
        print('  marker after = %08x' % v)
        if v == 0x77:
            print('  RESULT %#x: EXEC+RETURN OK  <<<<' % addr)
            break
        elif v == 0:
            print('  RESULT %#x: NO-EXEC; try next' % addr)
            d = d2   # 继续用新句柄
            continue
        else:
            print('  RESULT %#x: UNKNOWN marker %08x' % (addr, v)); break
    return 0


if __name__ == '__main__':
    sys.exit(main())
