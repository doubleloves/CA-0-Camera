#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""写能力验证: 空块检查 → 注入 payload_wtest → 跳转 → 等设备回来 → 读结果。

流程:
  1) 确认 usbdl 在线; 表原值; 确保 nand 已初始化 ([0xc0036d60])
  2) 空块检查: 表项槽10←700, recv(15) 看前 0x20000 字节是否全 0xFF (只读)
  3) mem_write: page 测试图样 → 0xc0101000 (2048B); payload_wtest.bin → 0xc0100000
  4) cmd0 p0=21 p2=0xc0100000 (jump): 设备收到应答后进 payload
  5) 轮询等 USB 回来 (payload 里会重初始化 USB); 成功后读:
     mailbox @0xc0100800: [0]=erase ret, [1]=program ret, [2]=readback bytes
     坏块表@0xc0102000 (1024B); 读回页@0xc0103000 (2048B)
  6) 校验读回页 == 写入图样
"""
import sys, time, struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from usbdl_simple import Usbdl

T = 0xc0033d40
T_ENTRY10 = T + 0x6c
T_UNIT = T + 0x40
BLK = 700
BLK_OFF = BLK * 0x20000
PAGE_ADDR = 0xc0101000
RB_ADDR = 0xc0103000
BB_ADDR = 0xc0102000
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


def wait_device(timeout=90, probe_addr=MB_ADDR):
    """等 usbdl 回来 (可能重新枚举), 返回可用的 Usbdl 实例"""
    t0 = time.time()
    last = ''
    while time.time() - t0 < timeout:
        try:
            u = Usbdl()
            v = u.mem_read(probe_addr)
            return u
        except Exception as e:
            last = '%s: %s' % (type(e).__name__, e)
            time.sleep(1.0)
    raise TimeoutError('device did not come back (%s)' % last)


def main():
    u = Usbdl()
    print('[1] usbdl alive; 0xc0000000 =', hex(u.mem_read(0xc0000000)))

    # nand init 确保表就绪
    if u.mem_read(0xc0036d60) == 0:
        print('    init_nand...')
        u.init_nand()
    unit = u.mem_read(T_UNIT)
    print('    unit=%#x  entry10=%d' % (unit, u.mem_read(T_ENTRY10)))
    assert unit == 0x20000

    # 2) blank check via upload trick (read-only)
    orig = u.mem_read(T_ENTRY10)
    print('[2] blank check block %d (0x%x)...' % (BLK, BLK_OFF))
    u.mem_write(T_ENTRY10, BLK)
    try:
        data, ok = u.recv(15)
    finally:
        u.mem_write(T_ENTRY10, orig)
    seg = data[0x100:0x100 + 0x20000]
    blank = all(x == 0xff for x in seg)
    print('    got %d bytes crc_ok=%s; block first 0x20000 all 0xFF: %s' % (len(data), ok, blank))
    if not blank:
        print('    head:', seg[:32].hex())
        print('ABORT: block not blank')
        return 1

    # 3) 写 page 图样 + payload 到 DDR
    pat = pattern(0x800)
    print('[3] write page buffer (%d B) -> %#x ; payload -> %#x' % (len(pat), PAGE_ADDR, CODE_ADDR))
    write_words(u, PAGE_ADDR, pat)
    blob = (HERE / 'payload_wtest.bin').read_bytes()
    write_words(u, CODE_ADDR, blob)
    back = read_words(u, CODE_ADDR, len(blob))
    print('    payload readback ok:', back == blob)
    pback = read_words(u, PAGE_ADDR, 0x40)
    print('    page buf readback ok:', pback == pat[:0x40])
    if back != blob:
        print('ABORT: payload verify fail')
        return 1

    # 4) jump
    print('[4] jump %#x ...' % CODE_ADDR)
    try:
        r = u.cmd(0, 21, 0, CODE_ADDR, 0)
        print('    jump rsp:', r)
    except Exception as e:
        print('    jump cmd exception (may be normal):', type(e).__name__, e)
    try:
        u.d._ctx.managed_close()
    except Exception:
        pass

    # 5) 等设备回 usbdl
    print('[5] waiting for usbdl to come back...')
    t0 = time.time()
    u2 = wait_device(120)
    print('    device back after %.1fs' % (time.time() - t0))

    mb = read_words(u2, MB_ADDR, 16)
    m0, m1, m2, m3 = struct.unpack_from('<IIII', mb, 0)
    print('[6] mailbox: erase_ret=%d (0x%x) program_ret=%d (0x%x) read_ret=%d (0x%x)' % (
        m0, m0 & 0xffffffff, m1, m1 & 0xffffffff, m2, m2 & 0xffffffff))
    rb = read_words(u2, RB_ADDR, 0x800)
    same = rb == pat
    print('    readback page == pattern:', same)
    print('    readback[:32]:', rb[:32].hex())
    nz = sum(1 for x in rb if x != 0xff)
    print('    readback non-FF bytes: %d / 2048' % nz)
    bb = read_words(u2, BB_ADDR, 1024)
    bad = [i for i, x in enumerate(bb) if x != 0]
    print('[7] bad block scan: %d bad blocks: %s' % (len(bad), bad[:60]))
    (HERE / 'nand_dumps' / 'badblocks_u8.bin').write_bytes(bb)
    return 0


if __name__ == '__main__':
    sys.exit(main())
