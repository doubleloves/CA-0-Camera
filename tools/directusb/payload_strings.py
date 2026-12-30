#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""列出 Amboot 载荷里某 VA 区间的字符串(有界循环). 用法: payload_strings.py <va0> <va1>"""
import sys

FW = r'D:/360行车记录仪/analysis/j501_parts/A7LS-Firmware.bin'
BASE = 0xc0000000
OFF = 0x1900


def main():
    fw = open(FW, 'rb').read()
    va0 = int(sys.argv[1], 16)
    va1 = int(sys.argv[2], 16)
    va = va0
    while va < va1:
        o = OFF + (va - BASE)
        e = fw.find(b'\0', o, OFF + (va1 - BASE))
        if e < 0:
            break
        raw = fw[o:e]
        nxt = (e + 1 + 3) // 4 * 4
        if nxt <= va:
            nxt = va + 4
        try:
            t = raw.decode('ascii')
            ok = all(32 <= ord(c) < 127 for c in t) and len(t) > 0
        except Exception:
            ok = False
        if ok:
            print('%08x (%3d): %r' % (va, len(raw), t[:150]))
        else:
            print('%08x (%3d): <%d bytes non-ascii> %s' % (va, len(raw), len(raw), raw[:24].hex()))
        va = nxt


if __name__ == '__main__':
    main()
