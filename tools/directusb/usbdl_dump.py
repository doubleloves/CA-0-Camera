#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通过 usbdl upload 请求码把设备里的映像/PTB 拉下来并存盘.

用法: python -X utf8 -B usbdl_dump.py [--only 10,11,...] [--out nand_dumps]
"""
import os, sys, time, hashlib
from usbdl_simple import Usbdl

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'nand_dumps')
CMDS = [16, 10, 11, 12, 13, 14, 15, 17]


def main():
    cmds = CMDS
    if '--only' in sys.argv:
        cmds = [int(x) for x in sys.argv[sys.argv.index('--only') + 1].split(',')]
    os.makedirs(OUT, exist_ok=True)
    u = Usbdl()
    for c in cmds:
        t0 = time.time()
        try:
            data, ok = u.recv(c)
        except Exception as e:
            print('cmd %2d FAILED: %s %s' % (c, type(e).__name__, e)); continue
        if not data:
            print('cmd %2d: empty' % c); continue
        p = os.path.join(OUT, 'cmd%02d.bin' % c)
        open(p, 'wb').write(data)
        print('cmd %2d: %8d bytes  crc-ok=%s  %.1fs  sha256=%s' % (
            c, len(data), ok, time.time() - t0, hashlib.sha256(data).hexdigest()[:16]))
        print('        head:', data[:32].hex())
    return 0


if __name__ == '__main__':
    sys.exit(main())
