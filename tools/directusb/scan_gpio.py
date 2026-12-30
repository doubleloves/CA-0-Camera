#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scan_gpio.py <start> <end> — 逐针扫描 GPIO: 每针一个 payload(见 mk_payload_scan1.py)
  - 驱动该针输出高 → 读 SR(0xc) → 打印 → 恢复
  - 若某针后设备掉线/不回 → 打印并停止(该针存疑)
"""
import sys, time, struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mk_payload_scan1 as G
from usbdl_simple import Usbdl

CODE = 0xc0100000
OUT = 0xc0110000


def run_one(pin):
    blob, _ = G.build(pin)
    u = Usbdl()
    for i in range(0, len(blob), 4):
        u.mem_write(CODE + i, struct.unpack('<I', blob[i:i+4].ljust(4, b'\0'))[0])
    try:
        u.cmd(0, 21, 0, CODE, 0)
    except Exception:
        pass
    try:
        u.d._ctx.managed_close()
    except Exception:
        pass
    t0 = time.time()
    while time.time() - t0 < 15:
        try:
            u2 = Usbdl()
            w = [u2.mem_read(OUT + 4 * i) for i in range(4)]
            try:
                u2.d._ctx.managed_close()
            except Exception:
                pass
            return w
        except Exception:
            time.sleep(0.5)
    return None


def main():
    start = int(sys.argv[1]); end = int(sys.argv[2])
    for pin in range(start, end):
        try:
            w = run_one(pin)
        except Exception as e:
            print('pin %d: LOST (%s %s)' % (pin, type(e).__name__, e))
            return 2
        if w is None:
            print('pin %d: NO RESPONSE (device dropped)' % pin)
            return 2
        sr = w[0]
        print('pin %3d: SR=%08x b7=%d  DATA=%08x DIR=%08x%s' % (
            pin, sr, (sr >> 7) & 1, w[1], w[2], '   <<<<<< !!!' if (sr >> 7) & 1 else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main())
