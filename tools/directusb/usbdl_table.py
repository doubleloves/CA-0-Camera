#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""usbdl 数据层取数（零代码执行）: 改 0xc0033d40 槽起始表 → 复用既有 upload 码

静态依据（a7l.bin，本次反汇编复核 2026-12-30）:
  - cmd2 的 upload 码 10..15 → 槽 0,2,5,8,9,10（槽号写死在 0xc0003170 的跳转表里）,
    code 16/17 → 直接回 0x1000 字节 PTB 缓冲。
  - 槽 10 (code 15) 的 PTB 描述符 len = 0x419000（最大且无附加检查）
  - 0xc000af20(index, buf=0xc3d00100, len, flag):
        offset = [0xc0033d40+0x40] * [0xc0033d40 + (index+0x11)*4]
        bl 0xc0014c84(buf, offset, len)   # 按字节偏移直读 flash
  - 0xc0013a00(1, index): index != 5 直接返回 2 → af20 放行；index==5 才走额外校验。
  - 因此只要改槽 10 的表项（0xc0033d40 + (10+0x11)*4 = 0xc0033d40+0x6c），
    cmd2/15 就会从任意 槽起始 读取 0x419000(+0x100) 字节。
  全部写的是 DDR（掉电即失），不碰 flash；每步用 mem_read 回读校验，结束恢复原值。

用法:
  python -X utf8 -B usbdl_table.py table                 # 读表 + 打印各槽换算
  python -X utf8 -B usbdl_table.py selftest              # 槽10表项←槽9表项, 对比 cmd14.bin
  python -X utf8 -B usbdl_table.py slot 6 nand_dumps/slot6.bin
  python -X utf8 -B usbdl_table.py chunk 11 0x17a0000 nand_dumps/ubi     # 槽11 分块全拉
"""
import sys, struct, time, zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from usbdl_simple import Usbdl

T = 0xc0033d40
UNIT_OFF = 0x40           # [T+0x40] = 字节单位
CHUNK_SLOT = 10           # 借槽 10 (code 15) 当读头
CHUNK_CODE = 15
CHUNK_LEN = 0x419000      # 槽10 描述符 len（+0x100 头由 handler 加）


def entry_off(i):
    """槽 i 的表项在 T 内的字节偏移: T + (i+0x11)*4"""
    return (i + 0x11) * 4


def get_unit(u):
    return u.mem_read(T + UNIT_OFF)


def get_entry(u, i):
    return u.mem_read(T + entry_off(i))


def set_entry(u, i, val):
    addr = T + entry_off(i)
    u.mem_write(addr, val)
    back = u.mem_read(addr)
    if back != val:
        raise IOError('table write verify fail: [%#x]=%#x want %#x' % (addr, back, val))
    return back


def cmd_table(u):
    unit = get_unit(u)
    print('unit [T+0x40] = %#x (%d bytes)' % (unit, unit))
    lens = {0: 0x800, 2: 0x21ea8, 3: 0x120a8, 4: 0x768bb, 5: 0x726004,
            6: 0x3ef5ac, 7: 0x120a8, 9: 0x65b000, 10: 0x419000, 11: 0x17a0000}
    print('slot  entry(raw)  offset(bytes)  预计len        备注')
    for i in range(16):
        e = get_entry(u, i)
        off = (unit * e) & 0xffffffffffffffff
        note = ''
        if i in lens:
            note = 'PTB len %#x' % lens[i]
        if e == 0:
            note = '空/未用'
        print(' %2d   %10d  0x%08x     %s  %s' % (i, e, off, note, ''))
    return unit


def upload(u, code, verbose=True):
    """recv 一个 upload 码, 返回 (data, ok)"""
    t0 = time.time()
    data, ok = u.recv(code)
    if verbose:
        print('  recv(%d): %d bytes crc_ok=%s (%.1fs)' % (code, len(data), ok, time.time() - t0))
    return data, ok


def dump_from_entry(u, entry_val, code, out_path, verbose=True):
    """临时把槽10表项设为 entry_val, 拉一次 code, 恢复原值"""
    orig = get_entry(u, CHUNK_SLOT)
    set_entry(u, CHUNK_SLOT, entry_val)
    try:
        data, ok = upload(u, code, verbose)
    finally:
        set_entry(u, CHUNK_SLOT, orig)
    if out_path:
        Path(out_path).write_bytes(data)
        if verbose:
            print('  saved %s (%d bytes)' % (out_path, len(data)))
    return data, ok


def cmd_selftest(u):
    unit = get_unit(u)
    e9 = get_entry(u, 9)
    e10 = get_entry(u, 10)
    print('unit=%#x e9=%d e10=%d' % (unit, e9, e10))
    data, ok = dump_from_entry(u, e9, CHUNK_CODE, None)
    ref = (HERE / 'nand_dumps' / 'cmd14.bin').read_bytes()
    hdr = 0x100
    n = min(len(data), len(ref), CHUNK_LEN + hdr)
    same = data[hdr:n] == ref[hdr:n]
    print('数据前 %#x 字节(跳过0x100描述符头) 与 cmd14.bin(槽9) 相同: %s' % (n - hdr, same))
    print('  got  @0x100:', data[hdr:hdr+32].hex())
    print('  want @0x100:', ref[hdr:hdr+32].hex())
    if not same:
        for k in range(hdr, n, 0x10000):
            if data[k:k+0x10000] != ref[k:k+0x10000]:
                print('  首个不同块 @ %#x' % k)
                print('   got :', data[k:k+32].hex())
                print('   want:', ref[k:k+32].hex())
                break
    return same


def cmd_slot(u, idx, out):
    unit = get_unit(u)
    e = get_entry(u, idx)
    print('slot %d entry=%d offset=%#x -> %s' % (idx, e, unit * e, out))
    data, ok = dump_from_entry(u, e, CHUNK_CODE, out)
    print('done: %d bytes, crc_ok=%s' % (len(data), ok))


def cmd_chunk(u, idx, total, outprefix):
    unit = get_unit(u)
    e0 = get_entry(u, idx)
    step = CHUNK_LEN // unit
    print('slot %d entry0=%d unit=%#x step=%#x chunk=%#x total=%#x' % (idx, e0, unit, step, CHUNK_LEN, total))
    nch = (total + CHUNK_LEN - 1) // CHUNK_LEN
    for k in range(nch):
        e = e0 + k * step
        out = '%s_%02d.bin' % (outprefix, k)
        start = k * step * unit
        print('[%d/%d] entry=%d rel_off=%#x -> %s' % (k + 1, nch, e, start, out))
        dump_from_entry(u, e, CHUNK_CODE, out)
    print('all chunks done')


def cmd_flashall(u, outprefix):
    """全片备份: 从 block 0 起每 32 block (4MB) 一块, 覆盖 128MB (共 32 块)"""
    unit = get_unit(u)
    step = CHUNK_LEN // unit
    total = 0x8000000
    nch = total // (step * unit)
    print('flashall: unit=%#x step=%d blocks, %d chunks of %#x bytes' % (unit, step, nch, CHUNK_LEN), flush=True)
    for k in range(nch):
        e = k * step
        out = '%s_%02d.bin' % (outprefix, k)
        print('[%d/%d] entry=%d -> %s' % (k + 1, nch, e, out), flush=True)
        data, ok = dump_from_entry(u, e, CHUNK_CODE, None)
        Path(out).write_bytes(data[0x100:])
    print('flashall done: %d chunks' % nch, flush=True)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    cmd = sys.argv[1]
    u = Usbdl()
    if cmd == 'table':
        cmd_table(u)
    elif cmd == 'selftest':
        print('SELFTEST:', 'PASS' if cmd_selftest(u) else 'FAIL')
    elif cmd == 'slot':
        cmd_slot(u, int(sys.argv[2]), sys.argv[3])
    elif cmd == 'chunk':
        cmd_chunk(u, int(sys.argv[2]), int(sys.argv[3], 0), sys.argv[4])
    elif cmd == 'flashall':
        cmd_flashall(u, sys.argv[2])
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
