#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""usbdl (4255:0001 "Ambarella USB generic class") simple 协议封装.

协议(DirectUSB AMBA_USB_Simple_* 反编译):
  OUT 包 32B: <0x55434D44, cmd, p0, p1, p2, p3> + 0xFF 填充 ; Bulk EP 0x01
  IN  包 16B: <0x55525350 'PRSP', err, r0, r1>              ; Bulk EP 0x81
  cmd=0 时 p0 是操作位掩码:
     p0=8,p1=1,p2=addr           -> r0 = 读内存 [addr]
     p0=8,p1=2,p2=addr,p3=data   -> 写内存 [addr]=data
     p0=8,p1=3                   -> Init Nand
     p0=8,p1=4,p2=addr           -> ??? (带地址校验的路径)
     p0=21 (0x15), p2=addr       -> jump
  cmd=4, p0=1 -> inquiry (ARCH)
"""
import struct, time
import libusb_package, usb.util

VID, PID = 0x4255, 0x0001
MAGIC = 0x55434D44
RMAGIC = 0x55525350


class Usbdl:
    def __init__(self):
        self.d = None
        self.claim()

    def claim(self):
        d = libusb_package.find(idVendor=VID, idProduct=PID)
        if not d:
            raise IOError('usbdl 4255:0001 not found')
        self.d = d
        try:
            usb.util.claim_interface(d, 0)
        except Exception:
            pass
        return d

    def cmd(self, command, p0, p1, p2, p3, rsp=True, timeout=3000):
        buf = bytearray([0xff] * 32)
        struct.pack_into('<IIIIII', buf, 0, MAGIC, command & 0xffffffff, p0 & 0xffffffff,
                         p1 & 0xffffffff, p2 & 0xffffffff, p3 & 0xffffffff)
        self.d.write(0x01, bytes(buf), timeout=timeout)
        if not rsp:
            return None
        r = bytes(self.d.read(0x81, 16, timeout=timeout))
        if len(r) < 16:
            raise IOError('short rsp %d: %s' % (len(r), r.hex()))
        m, e, r0, r1 = struct.unpack('<IIII', r[:16])
        return dict(magic=m, err=e, r0=r0, r1=r1, raw=r.hex())

    def mem_read(self, addr):
        r = self.cmd(0, 8, 1, addr, 0)
        if r['err'] or r['magic'] != RMAGIC:
            raise IOError('mem_read %#x failed: %r' % (addr, r))
        return r['r0']

    def mem_write(self, addr, val):
        r = self.cmd(0, 8, 2, addr, val)
        if r['err'] or r['magic'] != RMAGIC:
            raise IOError('mem_write %#x failed: %r' % (addr, r))
        return r

    def jump(self, addr):
        return self.cmd(0, 21, 0, addr, 0)

    def init_nand(self):
        return self.cmd(0, 8, 3, 0, 0)

    def _send(self, command, p0, p1, p2, p3):
        buf = bytearray([0xff] * 32)
        struct.pack_into('<IIIIII', buf, 0, MAGIC, command & 0xffffffff, p0 & 0xffffffff,
                         p1 & 0xffffffff, p2 & 0xffffffff, p3 & 0xffffffff)
        self.d.write(0x01, bytes(buf), timeout=3000)

    def _read16(self, timeout=5000):
        r = bytes(self.d.read(0x81, 16, timeout=timeout))
        m, e, r0, r1 = struct.unpack('<IIII', r[:16])
        return dict(magic=m, err=e, r0=r0, r1=r1, raw=r.hex())

    def _read_bulk(self, size, timeout=5000):
        out = bytearray()
        while len(out) < size:
            chunk = bytes(self.d.read(0x81, min(512, size - len(out)), timeout=timeout))
            if not chunk:
                break
            out += chunk
        return bytes(out)

    def recv(self, cmd, p0=0, p1=0, flag=0, verbose=False):
        """设备->主机 上传: 返回 (data, crc_ok). cmd: 10..15=六个kernel文件, 16=PTB"""
        import zlib
        self._send(2, flag, cmd, p0, p1)
        r = self._read16()
        if verbose: print('  [recv] cmd', cmd, 'rsp', r)
        if r['err']:
            raise IOError('recv cmd %d err %d' % (cmd, r['err']))
        size, crc = r['r0'], r['r1']
        if size == 0:
            return b'', True
        self._send(3, 0, 0, 0, 0)
        data = self._read_bulk(size)
        r2 = self._read16()
        if verbose: print('  [recv] data', len(data), 'rsp2', r2)
        ok = (len(data) == size) and (zlib.crc32(data) & 0xffffffff) == crc
        return data, ok

    def send(self, data, flag, dst, jump, verbose=False):
        """下载数据到 dst 并(若 flag 含 0x4)执行 jump (AMBA_USB_Simple_Send 序列)"""
        import zlib
        crc = zlib.crc32(data) & 0xffffffff
        self._send(0, flag, dst, jump, 0)
        r = self._read16()
        if verbose: print('  [send] cmd0 rsp', r)
        if r['err']:
            raise IOError('send cmd0 err %d' % r['err'])
        self._send(1, crc, 0, 0, 0)
        self.d.write(0x01, bytes(data), timeout=10000)
        # wait response (device may take a while); retry a few times
        last = None
        for k in range(10):
            try:
                r2 = self._read16(timeout=3000)
            except Exception as e:
                last = type(e).__name__
                continue
            if verbose: print('  [send] data rsp', r2)
            return r2
        raise IOError('send: no response after data (%s)' % last)

    def inquiry(self, t=1):
        r = self.cmd(4, t, 0, 0, 0)
        return r


if __name__ == '__main__':
    u = Usbdl()
    print('inquiry(1):', u.inquiry(1))
    # mem read/write sanity (scratch at 0xC00F0000, well beyond a7l.bin image end 0xC002172C)
    a = 0xC00F0000
    old = u.mem_read(a)
    print('read %#x = %#x' % (a, old))
    u.mem_write(a, 0xA5A55A5A)
    v = u.mem_read(a)
    print('after write, read = %#x (want a5a55a5a)' % v)
    u.mem_write(a, old)
    print('restored ->', hex(u.mem_read(a)))
