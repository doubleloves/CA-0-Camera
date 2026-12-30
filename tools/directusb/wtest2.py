#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""写测试 v2: 用 payload_wtest2 (擦 700 → 编程 page0 → 读回 → reinit → 回循环)"""
import sys, time, struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from usbdl_simple import Usbdl

T = 0xc0033d40
BLK = 700
PAGE_ADDR = 0xc0101000
RB_ADDR = 0xc0103000
MB_ADDR = 0xc0100800
CODE_ADDR = 0xc0100000


def pattern(n=0x800):
    head = b'AMBA-WTEST-0123456789ABCDEF'
    body = bytes(((i * 7 + 3) & 0xff) for i in range(n - len(head)))
    return head + body


def write_words(u, addr, data):
    if len(data) % 4:
        data += b'\0' * (4 - len(data) % 4)
    for i in range(0, len(data), 4):
        u.mem_write(addr + i, struct.unpack_from('<I', data, i)[0])


def read_words(u, addr, n):
    out = bytearray()
    for i in range(0, n, 4):
        out += struct.pack('<I', u.mem_read(addr + i))
    return bytes(out)


def wait_device(timeout=90, probe=MB_ADDR):
    t0 = time.time()
    last = ''
    while time.time() - t0 < timeout:
        try:
            u = Usbdl()
            v = u.mem_read(probe)
            return u
        except Exception as e:
            last = '%s: %s' % (type(e).__name__, e)
            time.sleep(1.0)
    raise TimeoutError('device did not come back (%s)' % last)


def main():
    u = Usbdl()
    print('[1] alive:', hex(u.mem_read(0xc0000000)))
    if u.mem_read(0xc0036d60) == 0:
        print('    init_nand...')
        u.init_nand()
    unit = u.mem_read(T + 0x40)
    print('    nand inited; unit=%#x entry10=%d' % (unit, u.mem_read(T + 0x6c)))
    assert unit == 0x20000

    pat = pattern(0x800)
    payload_name = sys.argv[1] if len(sys.argv) > 1 else 'payload_wtest2.bin'
    print('[2] write page buffer -> %#x (512 words); payload=%s' % (PAGE_ADDR, payload_name))
    write_words(u, PAGE_ADDR, pat)
    blob = (HERE / payload_name).read_bytes()
    write_words(u, CODE_ADDR, blob)
    back = read_words(u, CODE_ADDR, len(blob))
    print('    payload readback ok:', back == blob)
    print('    pagebuf readback ok:', read_words(u, PAGE_ADDR, 0x40) == pat[:0x40])
    write_words(u, MB_ADDR, b'\0' * 16)
    write_words(u, RB_ADDR, b'\xff' * 0x800)   # 先填 FF 便于区分
    if back != blob:
        print('ABORT verify fail'); return 1

    print('[3] jump %#x ...' % CODE_ADDR)
    try:
        r = u.cmd(0, 21, 0, CODE_ADDR, 0)
        print('    jump rsp:', r)
    except Exception as e:
        print('    jump exc:', type(e).__name__, e)
    try:
        u.d._ctx.managed_close()
    except Exception:
        pass
    print('[4] waiting device...')
    t0 = time.time()
    u2 = wait_device(120)
    print('    device back after %.1fs' % (time.time() - t0))
    m = read_words(u2, MB_ADDR, 12)
    m0, m1, m2 = struct.unpack_from('<iii', m, 0)
    print('[5] mailbox: erase_ret=%d program_ret=%d read_ret=%d' % (m0, m1, m2))
    rb = read_words(u2, RB_ADDR, 0x800)
    same = rb == pat
    print('    readback == pattern:', same)
    print('    readback[:48]:', rb[:48].hex())
    print('    non-FF bytes in readback: %d / 2048' % sum(1 for x in rb if x != 0xff))
    return 0


if __name__ == '__main__':
    sys.exit(main())
