#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Amboot 载荷反汇编小工具(带字符串/文字池注释).

用法: python -X utf8 -B amb_dis.py <va_start_hex> [<va_end_hex>]
      不给 end 则反汇编 0x100 字节.
"""
import sys, re, struct
import capstone

FW = r'D:/360行车记录仪/analysis/j501_parts/A7LS-Firmware.bin'
BASE = 0xc0000000
OFF = 0x1900
L = 0x21ea8


def main():
    fw = open(FW, 'rb').read()
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM)
    va0 = int(sys.argv[1], 16)
    va1 = int(sys.argv[2], 16) if len(sys.argv) > 2 else va0 + 0x100

    def rdw(va):
        return struct.unpack_from('<I', fw, OFF + (va - BASE))[0]

    def s(va):
        if not (BASE <= va < BASE + L):
            return None
        o = OFF + (va - BASE)
        e = fw.find(b'\0', o)
        if e < 0 or e - o > 120:
            return None
        b = fw[o:e]
        if not b:
            return None
        try:
            t = b.decode('ascii')
        except Exception:
            return None
        if any(ord(c) < 9 or (13 < ord(c) < 32) or ord(c) > 126 for c in t):
            return None
        return t

    fo = OFF + (va0 - BASE)
    for i in md.disasm(fw[fo:fo + (va1 - va0)], va0):
        note = ''
        m = re.search(r'\[pc, #(-?0x[0-9a-f]+)\]', i.op_str)
        if m:
            tgt = i.address + 8 + int(m.group(1), 16)
            if BASE <= tgt < BASE + L:
                w = rdw(tgt)
                st = s(w)
                note = '  @%08x = %08x' % (tgt, w) + (' "%s"' % st if st else '')
        elif i.mnemonic in ('b', 'bl') and i.op_str.startswith('#0x'):
            note = ''
        print('%08x: %-8s %s %s%s' % (i.address, i.bytes.hex(), i.mnemonic, i.op_str, note))


if __name__ == '__main__':
    main()
