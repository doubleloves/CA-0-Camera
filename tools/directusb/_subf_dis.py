#!/usr/bin/env python3
# SUB_F helper: annotated linear disassembly of slot6_kernel.bin
# usage: python -X utf8 -B _subf_dis.py <start_va> <end_va> [--raw]
import sys, struct, re
from capstone import *

IMG = 'nand_dumps/slot6_kernel.bin'
BASE = 0x80008000
DATA = open(IMG, 'rb').read()
END = BASE + len(DATA)

def read_cstr(va):
    off = va - BASE
    if off < 0 or off >= len(DATA): return None
    e = DATA.find(b'\0', off, min(len(DATA), off + 160))
    if e < 0 or e - off < 3: return None
    s = DATA[off:e]
    if all(32 <= c < 127 or c in (9, 10, 13) for c in s):
        return s.decode('latin1')
    return None

def fmt(v):
    s = read_cstr(v)
    if s: return '%08x "%s"' % (v, s.replace('\n', '\\n'))
    return '%08x' % v

def dis(start, end):
    md = Cs(CS_ARCH_ARM, CS_MODE_ARM | CS_MODE_LITTLE_ENDIAN)
    md.skipdata = True
    md.detail = False
    code = DATA[start - BASE:end - BASE]
    out = []
    for i in md.disasm(code, start):
        line = '%08x: %-8s %s' % (i.address, i.mnemonic, i.op_str)
        # annotate pc-relative ldr
        m = re.search(r'\[pc, #(0x[0-9a-f]+|\d+)\]', i.op_str)
        if m and i.mnemonic.startswith('ldr'):
            off = int(m.group(1), 0)
            lit = i.address + 8 + off
            lo = lit - BASE
            if 0 <= lo <= len(DATA) - 4:
                val = struct.unpack_from('<I', DATA, lo)[0]
                line += '    ; @%08x = %s' % (lit, fmt(val))
            else:
                line += '    ; @%08x = <oob>' % lit
        # annotate literal address operands (e.g. ldr r0, [pc] handled above; movw/movt none)
        if i.mnemonic.startswith('b') and i.op_str.startswith('#0x'):
            pass
        out.append(line)
    return out

if __name__ == '__main__':
    s = int(sys.argv[1], 16); e = int(sys.argv[2], 16)
    for l in dis(s, e):
        print(l)
