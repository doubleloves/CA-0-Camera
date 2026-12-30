#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""运行 payload_gpio.bin 并打印 6 段寄存器快照表 (输出在 0xc0110000)"""
import sys, time, struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from usbdl_simple import Usbdl

CODE = 0xc0100000
OUT = 0xc0110000
NREG = 24
STAGES = 6
NAMES = ['a000', 'a004', 'a018', 'a028', 'a02c', '9000', '9004', 'e000', 'f000',
         '60010024', '60010028', '6001002c', '60003024', '60003028', '6000302c', 'b04c',
         '1000', '1080', '1084', '108c', '1120', '1124', '1140', '1144']
SL = ['S0 init前', 'S1 a8c后', 'S2 b84后', 'S3 c1c后', 'S4 erase后', 'S5 prog后']


def ww(u, addr, data):
    for i in range(0, len(data), 4):
        c = data[i:i+4]; c = c + b'\0' * (4 - len(c))
        u.mem_write(addr + i, struct.unpack('<I', c)[0])


def rw(u, addr, n):
    return b''.join(struct.pack('<I', u.mem_read(addr + i)) for i in range(0, n, 4))


def main():
    u = Usbdl()
    print('alive', hex(u.mem_read(0xc0000000)))
    if u.mem_read(0xc0036d60) == 0:
        u.init_nand(); print('init_nand done')
    blob = (HERE / 'payload_gpio.bin').read_bytes()
    ww(u, CODE, blob)
    print('payload ok', rw(u, CODE, len(blob)) == blob, 'len', len(blob))
    ww(u, 0xc0101000, bytes((i * 13 + 7) & 0xff for i in range(0x800)))  # page 图样
    ww(u, OUT, b'\0' * (STAGES * NREG * 4))
    print('jump err', u.cmd(0, 21, 0, CODE, 0)['err'])
    try:
        u.d._ctx.managed_close()
    except Exception:
        pass
    t0 = time.time(); u2 = None
    while time.time() - t0 < 60:
        try:
            u2 = Usbdl(); u2.mem_read(OUT); break
        except Exception:
            u2 = None; time.sleep(1)
    if not u2:
        print('no return'); return 1
    print('back %.1fs' % (time.time() - t0))
    raw = rw(u2, OUT, STAGES * NREG * 4)
    snaps = [struct.unpack_from('<%dI' % NREG, raw, s * NREG * 4) for s in range(STAGES)]
    print('%-10s' % 'reg', ' '.join('%-10s' % x for x in SL))
    for i, nm in enumerate(NAMES):
        print('%-10s' % nm, ' '.join('%-10.8x' % snaps[s][i] for s in range(STAGES)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
