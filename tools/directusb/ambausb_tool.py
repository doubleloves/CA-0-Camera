#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ambarella A7L USB (VID 4255 PID 0008) 只读探测工具（自写，不用 DirectUSB）。

用法：
  python -X utf8 -B ambausb_tool.py info
  python -X utf8 -B ambausb_tool.py simple <addr_hex>        # 32B bulk simple 命令
  python -X utf8 -B ambausb_tool.py boot <addr_hex>          # control 0xC0 读寄存器
  python -X utf8 -B ambausb_tool.py frame16 <addr_hex>       # 16B 帧协议
  python -X utf8 -B ambausb_tool.py read <addr_hex> <n_bytes> # 用 simple 连续读内存(若通)

一次只做一件事；若某方法超时，设备可能卡住，需要重新插拔后再试下一种。
"""
import sys, time, struct
import libusb_package
import usb.util

VID, PID = 0x4255, 0x0008
SIMPLE_MAGIC = 0x55434D44  # 1430474052 from DirectUSB decompile
FRAME16_MAGIC = 0x67023A45
FRAME16_TRAILER = 0x98FDC5BA


def find():
    for _ in range(15):
        d = libusb_package.find(idVendor=VID, idProduct=PID)
        if d:
            return d
        time.sleep(0.3)
    return None


def print_info(d):
    print("bus=%s addr=%s" % (d.bus, d.address))
    print("bcdUSB=%04x bcdDevice=%04x class=%02x/%02x/%02x maxpkt0=%d" % (
        d.bcdUSB, d.bcdDevice, d.bDeviceClass, d.bDeviceSubClass,
        d.bDeviceProtocol, d.bMaxPacketSize0))
    for idx in (1, 2, 3):
        try:
            r = d.ctrl_transfer(0x80, 6, (3 << 8) | idx, 0x0409, 64, timeout=800)
            raw = bytes(r)
            s = raw[2:].decode('utf-16le', errors='replace').strip('\x00')
            print("string[%d] = %r" % (idx, s))
        except Exception as e:
            print("string[%d] err %s" % (idx, type(e).__name__))
    try:
        dd = bytes(d.ctrl_transfer(0x80, 6, 0x0100, 0, 18, timeout=800))
        print("devdesc:", dd.hex(' '))
    except Exception as e:
        print("devdesc err", type(e).__name__)


def claim(d):
    try:
        usb.util.claim_interface(d, 0)
    except Exception as e:
        print("claim_interface:", type(e).__name__, str(e)[:80])


def cmd_simple(handle, cmd, p0, p1, p2, p3):
    buf = bytearray([0xff] * 32)
    struct.pack_into('<IIIIII', buf, 0, SIMPLE_MAGIC, cmd, p0, p1, p2, p3)
    n = handle.write(0x01, bytes(buf), timeout=2000)
    return n, bytes(buf)


def cmd_simple_read(handle, addr):
    """DirectUSB: Simple_Command(0, 8, 1, address, 0) -> Response r0"""
    cmd_simple(handle, 0, 8, 1, addr, 0)
    r = bytes(handle.read(0x81, 16, timeout=2000))
    if len(r) >= 16:
        magic, err, r0, r1 = struct.unpack_from('<IIII', r, 0)
        return dict(raw=r.hex(' '), magic=hex(magic), err=err, r0=hex(r0), r1=hex(r1))
    return dict(raw=r.hex(' '))


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    op = sys.argv[1]
    d = find()
    print("device:", "found" if d else "NOT FOUND")
    if not d:
        return 1

    if op == 'info':
        print_info(d)
        return 0

    claim(d)

    if op == 'boot':
        addr = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0
        try:
            r = d.ctrl_transfer(0xC0, 0, (addr >> 16) & 0xffff, addr & 0xffff, 4, timeout=1200)
            v = struct.unpack('<I', bytes(r))[0]
            print("boot_read[%#x] = %#x (%s)" % (addr, v, bytes(r).hex(' ')))
        except Exception as e:
            print("boot_read err:", type(e).__name__, str(e)[:80])
        return 0

    if op == 'simple':
        addr = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0
        try:
            print("resp:", cmd_simple_read(d, addr))
        except Exception as e:
            print("simple err:", type(e).__name__, str(e)[:80])
        return 0

    if op == 'frame16':
        addr = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0
        try:
            fr = struct.pack('<IIII', FRAME16_MAGIC, 0x123, 0x20, FRAME16_TRAILER)
            n = d.write(0x01, fr, timeout=1500)
            r = bytes(d.read(0x81, 512, timeout=1500))
            print("frame16 write=%d resp(%d)=%s" % (n, len(r), r[:64].hex(' ')))
        except Exception as e:
            print("frame16 err:", type(e).__name__, str(e)[:80])
        return 0

    if op == 'read':
        addr = int(sys.argv[2], 0)
        n = int(sys.argv[3], 0)
        out = bytearray()
        for i in range(0, n, 4):
            try:
                r = cmd_simple_read(d, addr + i)
                if 'r0' not in r:
                    print("unexpected resp at %#x: %s" % (addr + i, r)); break
                out += struct.pack('<I', int(r['r0'], 16))
            except Exception as e:
                print("read err at %#x: %s %s" % (addr + i, type(e).__name__, str(e)[:60])); break
        print("read %d bytes" % len(out), out[:64].hex(' '))
        return 0

    print("unknown op", op)
    return 2


if __name__ == '__main__':
    sys.exit(main())
