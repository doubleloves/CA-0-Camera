#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""反汇编 a7l.bin (DirectUSB 自带 A7L BLD, 载入 0xC0000000), 带字面量/字符串注释.
用法: python -X utf8 -B bld_dis.py <va_start> [<va_end_or_len>]
"""
import sys, re, struct
import capstone

BLD = r'D:/360行车记录仪/analysis/unattended/directusb/extracted/app/bld/a7l.bin'
BASE = 0xc0000000


def main():
    d = open(BLD, 'rb').read()
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM)
    va0 = int(sys.argv[1], 16)
    va1 = int(sys.argv[2], 16) if len(sys.argv) > 2 else va0 + 0x100

    def s(v):
        if not (BASE <= v < BASE + len(d)):
            return None
        o = v - BASE
        e = d.find(b'\0', o, o + 80)
        if e < 0 or e - o < 2:
            return None
        b = d[o:e]
        try:
            t = b.decode('ascii')
        except Exception:
            return None
        if all(32 <= ord(c) < 127 for c in t):
            return t
        return None

    o = va0 - BASE
    for i in md.disasm(d[o:o + (va1 - va0)], va0):
        note = ''
        m = re.search(r'\[pc, #(-?0x[0-9a-f]+)\]', i.op_str)
        if m:
            t = i.address + 8 + int(m.group(1), 16)
            if BASE <= t < BASE + len(d) - 3:
                w = struct.unpack_from('<I', d, t - BASE)[0]
                note = '  @%08x = %08x' % (t, w)
                st = s(w)
                if st:
                    note += ' "%s"' % st
        print('%08x: %-8s %-6s %s%s' % (i.address, i.bytes.hex(), i.mnemonic, i.op_str, note))


if __name__ == '__main__':
    main()
