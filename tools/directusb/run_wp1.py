#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""跑 payload_wp1.bin, 读 0xc0110000 的 26 个 word 并解码"""
import sys, time, struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from usbdl_simple import Usbdl

CODE = 0xc0100000
OUT = 0xc0110000
N = 26


def main():
    u = Usbdl()
    print('alive', hex(u.mem_read(0xc0000000)))
    blob = (HERE / 'payload_wp1.bin').read_bytes()
    for i in range(0, len(blob), 4):
        ch = blob[i:i+4].ljust(4, b'\0')
        u.mem_write(CODE + i, struct.unpack('<I', ch)[0])
    back = b''.join(struct.pack('<I', u.mem_read(CODE + i)) for i in range(0, len(blob), 4))
    print('payload ok', back == blob, len(blob))
    r = u.cmd(0, 21, 0, CODE, 0)
    print('jump err', r['err'])
    try:
        u.d._ctx.managed_close()
    except Exception:
        pass
    t0 = time.time()
    u2 = None
    while time.time() - t0 < 40:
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
    w = [u2.mem_read(OUT + 4 * i) for i in range(N)]
    names = ['FIO_CTR', 'FLASH_CTR', 'FLASH_STA', 'FIO_STA',
             'ID(after readid)', 'STA(after readid)']
    for i, n in enumerate(names):
        print('%-18s %08x' % (n, w[i]))
    gn = ['DATA', 'DIR', 'AFSEL', 'MASK']
    for b in range(4):
        base = 6 + b * 4
        print('bank%d %08x: ' % (b, 0x70009000 + b * 0x1000) +
              ' '.join('%s=%08x' % (gn[j], w[base + j]) for j in range(4)))
    tt = ['gpio39=low  WP=0', 'gpio39=high WP=0', 'gpio39=low  WP=1', 'gpio39=high WP=1']
    for i, n in enumerate(tt):
        v = w[22 + i]
        print('%-20s SR=%08x bit7=%d bit6=%d' % (n, v, (v >> 7) & 1, (v >> 6) & 1))
    try:
        u2.d._ctx.managed_close()
    except Exception:
        pass
    return 0


if __name__ == '__main__':
    sys.exit(main())
