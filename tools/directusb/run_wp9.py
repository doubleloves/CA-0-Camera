#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_wp9.py <a|b|c> — 跑 payload_wp9<mode>.bin 并校验"""
import sys, time, struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from usbdl_simple import Usbdl

CODE = 0xc0100000
OUT = 0xc0110000
RB = 0xc0107000
P1, P2, P3 = 0xA1000000, 0xB2000000, 0xC3000000


def main():
    mode = sys.argv[1]
    payload = 'payload_wp9%s.bin' % mode
    u = Usbdl()
    print('alive', hex(u.mem_read(0xc0000000)), 'init_nand err', u.init_nand()['err'])
    blob = (HERE / payload).read_bytes()
    for i in range(0, len(blob), 4):
        u.mem_write(CODE + i, struct.unpack('<I', blob[i:i+4].ljust(4, b'\0'))[0])
    print('payload ok', len(blob), 'jump err', u.cmd(0, 21, 0, CODE, 0)['err'])
    try:
        u.d._ctx.managed_close()
    except Exception:
        pass
    t0 = time.time()
    u2 = None
    while time.time() - t0 < 60:
        try:
            u2 = Usbdl(); break
        except Exception:
            u2 = None; time.sleep(1.0)
    if u2 is None:
        print('DEVICE DID NOT COME BACK')
        return 1
    print('back %.1fs' % (time.time() - t0))
    nw = {'a': 7, 'b': 6, 'c': 6}[mode]
    out = [u2.mem_read(OUT + 4 * i) for i in range(nw)]
    print('OUT:', ' '.join('%08x' % v for v in out))
    n = {'a': 0x800, 'b': 0x2000, 'c': 0x2000}[mode] // 4
    rb = [u2.mem_read(RB + 4 * i) for i in range(n)]
    if mode == 'a':
        exp = [(P1 + i) & 0xffffffff for i in range(0x800 // 4)]
        checks = [out[0] == 0xFFFFFFFF, out[1] == 0, out[2] == 0, out[3] == 0x800,
                  out[4] == 0xE0, out[5] == 0, out[6] == 0xFFFFFFFF]
    elif mode == 'b':
        exp = [0xFFFFFFFF] * (0x800 // 4) + [(P2 + i) & 0xffffffff for i in range(0x1800 // 4)]
        checks = [out[0] == 0, out[1] == 0, out[2] == 0x2000, out[3] == 0xE0, out[4] == 0, out[5] == 0xFFFFFFFF]
    else:
        exp = [(P3 + i) & 0xffffffff for i in range(0x1000 // 4)] + [0xFFFFFFFF] * (0x1000 // 4)
        checks = [out[0] == 0xFFFFFFFF, out[1] == 0, out[2] == 0x2000, out[3] == 0xE0, out[4] == 0, out[5] == 0xFFFFFFFF]
    bad = [i for i in range(len(exp)) if rb[i] != exp[i]]
    print('RB compare:', 'OK' if not bad else 'FAIL mismatch=%d first idx %d got %08x exp %08x' % (
        len(bad), bad[0], rb[bad[0]], exp[bad[0]]))
    names = {'a': ['before=FF', 'erase=0', 'prog=0', 'read=0', 'SR=E0', 'erase2=0', 'after=FF'],
             'b': ['erase=0', 'prog3=0', 'read=0', 'SR=E0', 'erase2=0', 'after=FF'],
             'c': ['before=FF', 'highprog=0', 'read=0', 'SR=E0', 'erase=0', 'after=FF']}[mode]
    for nme, ok in zip(names, checks):
        print('  %-12s %s' % (nme, 'OK' if ok else 'FAIL'))
    allok = (not bad) and all(checks)
    print('==== %s ====' % ('PASS' if allok else 'FAIL'))
    try:
        u2.d._ctx.managed_close()
    except Exception:
        pass
    return 0 if allok else 2


if __name__ == '__main__':
    sys.exit(main())
