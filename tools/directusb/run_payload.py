#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通用: 注入 payload → jump → 等设备回 usbdl → 读 mailbox / 指定 DDR 缓冲"""
import sys, time, struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from usbdl_simple import Usbdl

CODE = 0xc0100000
MB = 0xc0100800


def write_words(u, addr, data):
    for i in range(0, len(data), 4):
        chunk = data[i:i+4]
        if len(chunk) < 4:
            chunk = chunk + b'\0' * (4 - len(chunk))
        u.mem_write(addr + i, struct.unpack('<I', chunk)[0])


def read_words(u, addr, n):
    out = bytearray()
    for i in range(0, n, 4):
        out += struct.pack('<I', u.mem_read(addr + i))
    return bytes(out)


def main():
    payload = sys.argv[1]
    u = Usbdl()
    print('alive:', hex(u.mem_read(0xc0000000)))
    blob = (HERE / payload).read_bytes()
    write_words(u, CODE, blob)
    back = read_words(u, CODE, len(blob))
    print('payload write ok:', back == blob)
    write_words(u, MB, b'\0' * 32)
    try:
        r = u.cmd(0, 21, 0, CODE, 0)
        print('jump rsp err=%d' % r['err'])
    except Exception as e:
        print('jump exc:', type(e).__name__, e)
    try:
        u.d._ctx.managed_close()
    except Exception:
        pass
    t0 = time.time()
    u2 = None
    while time.time() - t0 < 60:
        try:
            u2 = Usbdl()
            u2.mem_read(MB)
            break
        except Exception as e:
            u2 = None
            time.sleep(1.0)
    if u2 is None:
        print('device did not come back')
        return 1
    print('back after %.1fs' % (time.time() - t0))
    mb = read_words(u2, MB, 32)
    print('mailbox:', [hex(x) for x in struct.unpack('<8I', mb)])
    if payload == 'payload_bbscan.bin':
        seg = read_words(u2, 0xc0102000, 160)
        bad = [680 + i for i, v in enumerate(seg) if v != 0]
        print('680..839 bad blocks:', bad)
        print('nonzero detail:', [(680+i, seg[i]) for i in range(len(seg)) if seg[i] not in (0,)][:40])
    return 0


if __name__ == '__main__':
    sys.exit(main())
