#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 amboot_2016.bin 的带字面量注释全量反汇编 (_amboot2016_ann.txt), 格式同 _a7l_ann.txt"""
import re, struct
import capstone

BIN = r'D:/360行车记录仪/analysis/unattended/directusb/amboot_2016.bin'
OUT = r'D:/360行车记录仪/analysis/unattended/directusb/_amboot2016_ann.txt'
BASE = 0xc0000000

d = open(BIN, 'rb').read()
L = len(d)
md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM)
md.skipdata = True

def s(v):
    if not (BASE <= v < BASE + L):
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

lines = []
for i in md.disasm(d, BASE):
    note = ''
    m = re.search(r'\[pc, #(-?0x[0-9a-f]+)\]', i.op_str)
    if m:
        t = i.address + 8 + int(m.group(1), 16)
        if BASE <= t < BASE + L - 3:
            w = struct.unpack_from('<I', d, t - BASE)[0]
            note = '   ; @%08x = %08x' % (t, w)
            st = s(w)
            if st:
                note += ' "%s"' % st
    lines.append('%08x: %-8s %s%s' % (i.address, i.mnemonic, i.op_str, note))
open(OUT, 'wb').write(('\n'.join(lines) + '\n').encode('utf-8'))
print('lines', len(lines))
