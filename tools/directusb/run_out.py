#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通用: 跑 payload, 回 usbdl 后 dump OUT(0xc0110000) 的 n 个 word
用法: run_out.py <payload.bin> <nwords> [out_addr_hex]
"""
import sys, time, struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from usbdl_simple import Usbdl

CODE = 0xc0100000


def main():
    payload = sys.argv[1]
    n = int(sys.argv[2])
    out = int(sys.argv[3], 16) if len(sys.argv) > 3 else 0xc0110000
    u = Usbdl()
    print('alive', hex(u.mem_read(0xc0000000)))
    blob = (HERE / payload).read_bytes()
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
    w = [u2.mem_read(out + 4 * i) for i in range(n)]
    for i, v in enumerate(w):
        print('[%d] %08x' % (i, v))
    try:
        u2.d._ctx.managed_close()
    except Exception:
        pass
    return 0


if __name__ == '__main__':
    sys.exit(main())
