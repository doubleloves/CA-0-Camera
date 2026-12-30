#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""BootROM exec 探测 v3 (A7L, VID 4255 PID 0008).

判定: 目标地址放一小段位置无关代码, 写 marker 后 `bx lr` 返回 BootROM.
  marker 地址 = addr + 0x80,  marker 写入值 = addr

已确认(2026-12-30 夜):
  * exec 后 `bx lr` 能干净返回, 设备 USB 不断 (mode=nop 已验证).
  * 句柄必须用 d._ctx.managed_close() 关闭; 句柄没关就再开 -> EACCES (errno 13),
    会误判成 DEAD.

模式 --mode:
  marker   (默认) push{r3,r12}; 写 marker; pop{r3,r12}; bx lr     <- 期望 EXEC
  nop      只放 4 字节 bx lr                                      <- 期望 ALIVE
  pushpop  push{r3,r12}; pop{r3,r12}; bx lr                       <- 期望 ALIVE
  raw      不保存寄存器直接写 marker                              (对照用, 会挂?)

用法:
  python -X utf8 -B exec_probe.py [--mode marker|nop|pushpop|raw] <addr> [...]
前置: DDR 已初始化.
"""
import sys, time, struct
import libusb_package, keystone

VID, PID = 0x4255, 0x0008
MARKER_OFF = 0x80
BX_LR = struct.pack('<I', 0xE12FFF1E)


def find_dev():
    for _ in range(5):
        d = libusb_package.find(idVendor=VID, idProduct=PID)
        if d:
            return d
        time.sleep(0.2)
    return None


def close_dev(d):
    try:
        d._ctx.managed_close()
    except Exception:
        pass


def wr(d, addr, data):
    for i in range(0, len(data), 4):
        w = struct.unpack_from('<I', data, i)[0]
        r = d.ctrl_transfer(0x40, 0, 0, 0,
                            struct.pack('<III', 0x30000000, addr + i, w), timeout=1000)
        if r != 12:
            raise IOError('write fail at %#x r=%r' % (addr + i, r))


def rd(d, addr):
    r = d.ctrl_transfer(0xC0, 0, (addr >> 16) & 0xFFFF, addr & 0xFFFF, 4, timeout=2000)
    return struct.unpack('<I', bytes(r))[0]


def asm(text):
    ks = keystone.Ks(keystone.KS_ARCH_ARM, keystone.KS_MODE_ARM)
    enc, _ = ks.asm(text)
    b = bytes(enc)
    return b + b'\0' * ((4 - len(b) % 4) % 4)


def build_stub(addr, mode):
    if mode == 'nop' or mode == 'pushpop':
        if mode == 'nop':
            return BX_LR
        return asm("push {r3, r12}\npop {r3, r12}\nbx lr\n")
    marker = addr + MARKER_OFF
    body = (
        "movw r12, #0x%04x\n"
        "movt r12, #0x%04x\n"
        "movw r3, #0x%04x\n"
        "movt r3, #0x%04x\n"
        "str r3, [r12]\n"
        "bx lr\n"
    ) % (marker & 0xFFFF, (marker >> 16) & 0xFFFF, addr & 0xFFFF, (addr >> 16) & 0xFFFF)
    if mode == 'raw':
        return asm(body)
    # marker: 保存/恢复 r3、r12 (push/pop), 不改变标志位
    return asm("push {r3, r12}\n" + body.replace("bx lr\n", "pop {r3, r12}\nbx lr\n"))


def probe(addr, mode='marker'):
    d = find_dev()
    if not d:
        print('VERDICT %#010x: NODEV' % addr)
        return 'NODEV'
    stub = build_stub(addr, mode)
    marker = addr + MARKER_OFF
    withref = mode in ('marker', 'raw')
    try:
        wr(d, addr, stub)
        back = b''.join(struct.pack('<I', rd(d, addr + i)) for i in range(0, len(stub), 4))
    except Exception as e:
        print('  write/readback err:', type(e).__name__)
        close_dev(d)
        return 'WRITE-FAIL'
    if back != stub:
        print('  writeback mismatch: got', back.hex(), 'want', stub.hex())
        close_dev(d)
        return 'WRITE-FAIL'
    if withref:
        wr(d, marker, b'\0\0\0\0')
        if rd(d, marker) != 0:
            print('  marker not cleared')
            close_dev(d)
            return 'WRITE-FAIL'
    print('  stub written & verified (%d bytes, mode=%s)' % (len(stub), mode))
    try:
        d.ctrl_transfer(0x40, 0, 0, 0, struct.pack('<III', 0x10000, addr, 0), timeout=1000)
    except Exception as e:
        print('  exec ctrl err:', type(e).__name__)
    print('  exec sent')
    close_dev(d)
    time.sleep(0.3)

    res = None
    last_err = ''
    for k in range(12):
        dd = find_dev()
        if dd:
            try:
                res = rd(dd, marker)
                close_dev(dd)
                break
            except Exception as e:
                last_err = type(e).__name__
                close_dev(dd)
        time.sleep(0.4)
    if res is None:
        print('VERDICT %#010x: DEAD (no response after exec, last=%s)' % (addr, last_err))
        return 'DEAD'
    if mode == 'nop' or mode == 'pushpop':
        print('VERDICT %#010x: ALIVE (marker read %#010x)' % (addr, res))
        return 'ALIVE'
    if res == addr:
        print('VERDICT %#010x: EXEC (marker==addr)' % addr)
        return 'EXEC'
    if res == 0:
        print('VERDICT %#010x: NO-EXEC (marker==0, alive)' % addr)
        return 'NO-EXEC'
    print('VERDICT %#010x: UNKNOWN marker=%#010x' % (addr, res))
    return 'UNKNOWN'


def main():
    argv = sys.argv[1:]
    mode = 'marker'
    if '--mode' in argv:
        i = argv.index('--mode')
        mode = argv[i + 1]
        del argv[i:i + 2]
    if not argv:
        print(__doc__)
        return 2
    addrs = [int(a, 16) for a in argv]
    for a in addrs:
        v = probe(a, mode=mode)
        if v == 'DEAD':
            break
    return 0


if __name__ == '__main__':
    sys.exit(main())
