#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""跑 payload_wp8.bin 并校验写入结果（DDR 缓冲区逐字对比）"""
import sys, time, struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from usbdl_simple import Usbdl

CODE = 0xc0100000
OUT = 0xc0110000
BUF1, BUF2, BUF3 = 0xc0102000, 0xc0103000, 0xc0105000
RB1, RB2A, RB2B = 0xc0107000, 0xc0108000, 0xc010a000
P1, P2, P3 = 0xA1000000, 0xB2000000, 0xC3000000


def rd_block(u, addr, nwords):
    return [u.mem_read(addr + 4 * i) for i in range(nwords)]


def p1(i): return (P1 + i) & 0xffffffff
def p2(i): return (P2 + i) & 0xffffffff
def p3(i): return (P3 + i) & 0xffffffff


def cmp_buf(name, got, exp):
    n = min(len(got), len(exp))
    bad = [i for i in range(n) if got[i] != exp[i]]
    ok = (len(got) == len(exp) and not bad)
    print('%-6s %s  words=%d  mismatch=%d' % (name, 'OK ' if ok else 'FAIL', n, len(bad)))
    if bad:
        i = bad[0]
        print('   first mismatch idx %d: got %08x exp %08x' % (i, got[i], exp[i]))
    return ok


def main():
    u = Usbdl()
    print('alive', hex(u.mem_read(0xc0000000)))
    try:
        print('init_nand err', u.init_nand()['err'])
    except Exception as e:
        print('init_nand exc', e)
    blob = (HERE / 'payload_wp8.bin').read_bytes()
    for i in range(0, len(blob), 4):
        u.mem_write(CODE + i, struct.unpack('<I', blob[i:i+4].ljust(4, b'\0'))[0])
    ok = all(u.mem_read(CODE + i) == struct.unpack('<I', blob[i:i+4].ljust(4, b'\0'))[0]
             for i in range(0, len(blob), 4))
    print('payload ok', ok, len(blob))
    print('jump err', u.cmd(0, 21, 0, CODE, 0)['err'])
    try:
        u.d._ctx.managed_close()
    except Exception:
        pass
    t0 = time.time()
    u2 = None
    while time.time() - t0 < 120:
        try:
            u2 = Usbdl()
            break
        except Exception:
            u2 = None
            time.sleep(1.0)
    if u2 is None:
        print('device did not come back')
        return 1
    print('back %.1fs' % (time.time() - t0))

    labels = ['before896', 'erase896', 'prog1', 'read1', 'prog2', 'read2',
              'highprog', 'read3', 'erase896b', 'erase897b',
              'after896', 'after897', 'SR', 'FLASH_CTR']
    w = rd_block(u2, OUT, len(labels))
    for k, v in zip(labels, w):
        print('%-10s %08x' % (k, v))

    allok = True
    # RB1: page0 = P1
    rb1 = rd_block(u2, RB1, 0x800 // 4)
    allok &= cmp_buf('RB1', rb1, [p1(i) for i in range(512)])
    # RB2A (0x2000 @896): page0=P1, pages1..3=P2
    rb2a = rd_block(u2, RB2A, 0x2000 // 4)
    expA = [p1(i) for i in range(512)] + [p2(i) for i in range(0x1800 // 4)]
    allok &= cmp_buf('RB2A', rb2a, expA)
    # RB2B (0x2000 @897): 0x1000 = P3(2页), 其余 FF
    rb2b = rd_block(u2, RB2B, 0x2000 // 4)
    expB = [p3(i) for i in range(0x1000 // 4)] + [0xFFFFFFFF] * (0x1000 // 4)
    allok &= cmp_buf('RB2B', rb2b, expB)

    checks = {
        'before896==FF': w[0] == 0xFFFFFFFF,
        'erase896 ret==0': w[1] == 0,
        'prog1 ret==0': w[2] == 0,
        'read1 ret==0': w[3] == 0,
        'prog2 ret==0': w[4] == 0,
        'read2 ret==0': w[5] == 0,
        'highprog ret==0': w[6] == 0,
        'read3 ret==0': w[7] == 0,
        'erase896b ret==0': w[8] == 0,
        'erase897b ret==0': w[9] == 0,
        'after896==FF': w[10] == 0xFFFFFFFF,
        'after897==FF': w[11] == 0xFFFFFFFF,
        'SR==0xE0': w[12] == 0xE0,
    }
    for k, v in checks.items():
        print('%-20s %s' % (k, 'OK' if v else 'FAIL'))
        allok &= bool(v)
    print('==== ALL %s ====' % ('PASS' if allok else 'FAIL'))
    try:
        u2.d._ctx.managed_close()
    except Exception:
        pass
    return 0 if allok else 2


if __name__ == '__main__':
    sys.exit(main())
