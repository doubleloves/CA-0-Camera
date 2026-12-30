#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""jumpback 测试: 写 payload_min 到 0xc0100000 → jump → 等设备回 usbdl → 读 marker 0xc00f0000"""
import sys, time, struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from usbdl_simple import Usbdl

MARK = 0xc00f0000
CODE = 0xc0100000


def write_words(u, addr, data):
    if len(data) % 4:
        data += b'\0' * (4 - len(data) % 4)
    for i in range(0, len(data), 4):
        u.mem_write(addr + i, struct.unpack_from('<I', data, i)[0])


def wait_back(timeout=90, probe=MARK):
    t0 = time.time()
    last = ''
    while time.time() - t0 < timeout:
        try:
            u = Usbdl()
            v = u.mem_read(probe)
            return u, v
        except Exception as e:
            last = '%s %s' % (type(e).__name__, e)
            time.sleep(1.0)
    raise TimeoutError('not back: ' + last)


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else 'payload_min.bin'
    u = Usbdl()
    print('alive: 0xc0000000=%#x' % u.mem_read(0xc0000000))
    blob = (HERE / name).read_bytes()
    write_words(u, CODE, blob)
    back = b''.join(struct.pack('<I', u.mem_read(CODE + i)) for i in range(0, len(blob), 4))
    print('payload readback ok:', back == blob)
    if back != blob:
        return 1
    u.mem_write(MARK, 0)
    print('marker cleared:', hex(u.mem_read(MARK)))
    try:
        r = u.cmd(0, 21, 0, CODE, 0)
        print('jump rsp:', r)
    except Exception as e:
        print('jump exc:', type(e).__name__, e)
    try:
        u.d._ctx.managed_close()
    except Exception:
        pass
    print('waiting for usbdl to come back...')
    try:
        u2, mark = wait_back(90)
    except Exception as e:
        print('FAILED:', e)
        return 1
    print('device back! marker [%#x] = %#x (want 0x1234)' % (MARK, mark))
    print('alive check: 0xc0000000=%#x' % u2.mem_read(0xc0000000))
    return 0


if __name__ == '__main__':
    sys.exit(main())
