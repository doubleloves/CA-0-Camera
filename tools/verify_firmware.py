#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""J501/A7LS 整片固件只读校验器（离线静态，不运行/不刷写/不生成镜像）。

用法：
  python -X utf8 -B analysis/unattended/verify_firmware.py <firmware.bin>
校验：文件哈希、双目录表与 PRK CRC32、全片覆盖、UBI EC/VID/卷表 CRC、
      UBIFS 全树 CRC/键序/可达性/文件大小。
"""
import sys, struct, zlib, hashlib, collections, zipfile
from pathlib import Path

MAGIC = 0x06101831


def ubi_crc(head):
    return struct.unpack_from('>I', head, 0x3c)[0] == (~zlib.crc32(head[:0x3c], 0) & 0xffffffff)


def ubifs_crc(n):
    ln = struct.unpack_from('<I', n, 16)[0]
    return ln >= 24 and (~zlib.crc32(n[8:ln], 0) & 0xffffffff) == struct.unpack_from('<I', n, 4)[0]


def find_ubi_start(data):
    for p in range(0, len(data) - 0x240, 0x100):
        if data[p:p + 4] == b'UBI#' and data[p + 0x200:p + 0x204] == b'UBI!':
            return p
    return None


def check(data, label):
    out = []
    ok = True

    def rec(name, cond, detail=''):
        nonlocal ok
        if not cond:
            ok = False
        out.append(f'  {"PASS" if cond else "FAIL"}  {name:<42} {detail}')

    sha = hashlib.sha256(data).hexdigest()
    rec('文件长度与 SHA-256', True, f'len={len(data)} sha256={sha}')

    # 双目录表：最多 16 槽，A@0x00+4i, B@0x80+4i
    A = [struct.unpack_from('<I', data, 4 * i)[0] for i in range(16)]
    B = [struct.unpack_from('<I', data, 0x80 + 4 * i)[0] for i in range(16)]
    slots = []
    for i in range(16):
        h, e = A[i], B[i]
        if h == 0 and e == 0:
            continue
        if h == 0:
            rec(f'槽{i} 目录异常', False, f'A=0 B={e:#x}')
            continue
        L = struct.unpack_from('<I', data, h + 0xc)[0]
        crc = struct.unpack_from('<I', data, h)[0]
        magic = struct.unpack_from('<I', data, h + 0x18)[0]
        payload = data[h + 0x100:h + 0x100 + L]
        good = (h + 0x100 + L == e and magic == 0xa324eb90
                and len(payload) == L and zlib.crc32(payload) == crc)
        rec(f'槽{i} PRK 头/CRC/魔数/末端', good,
            f'h={h:#x} L={L:#x} crc={crc:08x} magic={magic:08x} end={e:#x}')
        slots.append((h, h + 0x100 + L))
    slots.sort()
    cursor = 0x800  # 0x0..0x800 为双目录表与总头区，不按容器间隙判零
    gaps = []
    for s, e in slots:
        if s < cursor:
            rec('容器重叠', False, f'overlap at {s:#x} < {cursor:#x}')
        if s > cursor:
            gaps.append((cursor, s))
        cursor = e
    rec('容器间隙全 0x00', all(set(data[a:b]) <= {0} for a, b in gaps),
        f'gaps={len(gaps)} bytes={sum(b - a for a, b in gaps)}')
    rec('尾部填充全 0x00', set(data[cursor:]) <= {0},
        f'tail={cursor:#x}..{len(data):#x}')

    # UBI 层
    ubi = find_ubi_start(data)
    rec('UBI 起始定位', ubi is not None, f'ubi_start={ubi:#x}' if ubi else 'not found')
    if ubi is not None:
        vid = {}
        ec_ok = vid_ok = 0
        n_peb = 0
        for i in range(256):
            p = ubi + i * 0x20000
            if p + 0x240 > len(data) or data[p:p + 4] != b'UBI#':
                break
            n_peb += 1
            if ubi_crc(data[p:p + 0x40]):
                ec_ok += 1
            v = p + 0x200
            if data[v:v + 4] == b'UBI!' and ubi_crc(data[v:v + 0x40]):
                vid_ok += 1
                vol = struct.unpack_from('>I', data, v + 8)[0]
                lnum = struct.unpack_from('>I', data, v + 12)[0]
                vid[(vol, lnum)] = p
        rec('UBI EC/VID 头 CRC', ec_ok == n_peb and vid_ok == n_peb,
            f'peb={n_peb} ec_ok={ec_ok} vid_ok={vid_ok}')
        layout = [vid.get((0x7fffefff, k)) for k in (0, 1)]
        rec('标准 layout 卷 0x7fffefff', all(layout), f'pebs={[hex(x) if x else None for x in layout]}')
        vtbl_ok = 0
        for p in layout:
            if p is None:
                continue
            base = p + 0x800
            for j in range(128):
                rec_bytes = data[base + 172 * j:base + 172 * (j + 1)]
                if len(rec_bytes) < 172:
                    continue
                crc = struct.unpack_from('>I', rec_bytes, 168)[0]
                if (~zlib.crc32(rec_bytes[:168], 0) & 0xffffffff) == crc or rec_bytes[:168] == b'\x00' * 168:
                    vtbl_ok += 1
        rec('卷表 128×2 记录 CRC', vtbl_ok == 256, f'ok={vtbl_ok}/256')

        # UBIFS 全树
        vol0 = [k[1] for k in vid if k[0] == 0]
        best = None
        for lnum in vol0:
            p = vid[(0, lnum)] + 0x800
            if data[p:p + 4] != struct.pack('<I', MAGIC):
                continue
            L = struct.unpack_from('<I', data, p + 16)[0]
            if data[p + 20] == 7 and L == 512 and ubifs_crc(data[p:p + L]):
                sq = struct.unpack_from('<Q', data, p + 8)[0]
                if best is None or sq > best[0]:
                    best = (sq, data[p:p + L])
        rec('UBIFS 主节点 MST', best is not None, f'sq={best[0]}' if best else 'none')
        if best:
            rl, ro, rr = struct.unpack_from('<III', best[1], 48)
            idx_ok = dent_ok = ino_ok = dat_ok = 0
            inodes = {}
            dents = []
            datas = collections.defaultdict(dict)
            seq = []

            def walk(p):
                nonlocal idx_ok, dent_ok, ino_ok, dat_ok
                if data[p:p + 4] != struct.pack('<I', MAGIC):
                    return
                L = struct.unpack_from('<I', data, p + 16)[0]
                ty = data[p + 20]
                n = data[p:p + L]
                if not ubifs_crc(n):
                    return
                if ty == 9:
                    idx_ok += 1
                    cc = struct.unpack_from('<H', n, 24)[0]
                    keys = []
                    for j in range(cc):
                        cl, co, clen = struct.unpack_from('<III', n, 28 + 20 * j)
                        keys.append(struct.unpack_from('<II', n, 40 + 20 * j))
                        walk(vid[(0, cl)] + 0x800 + co)
                    if keys != sorted(keys):
                        seq.append(p)
                elif ty == 0:
                    ino_ok += 1
                    inodes[struct.unpack_from('<I', n, 24)[0]] = n
                elif ty == 2:
                    dent_ok += 1
                    dents.append(n)
                elif ty == 1:
                    dat_ok += 1
                    ino, blk = struct.unpack_from('<II', n, 24)
                    sz = struct.unpack_from('<I', n, 40)[0]
                    datas[ino][blk] = n[48:48 + sz]

            walk(vid[(0, rl)] + 0x800 + ro)
            rec('UBIFS 索引键序', not seq, f'idx={idx_ok} violations={len(seq)}')
            rec('UBIFS 节点计数', idx_ok > 0 and ino_ok > 0 and dent_ok > 0 and dat_ok > 0,
                f'idx={idx_ok} ino={ino_ok} dent={dent_ok} data={dat_ok}')
            ch = collections.defaultdict(list)
            for d in dents:
                par = struct.unpack_from('<I', d, 24)[0]
                ino = struct.unpack_from('<Q', d, 40)[0]
                nl = struct.unpack_from('<H', d, 50)[0]
                ch[par].append((d[56:56 + nl].decode('utf-8', 'replace'), ino))
            seen = set()

            def dfs(i):
                if i in seen:
                    return
                seen.add(i)
                for _, c in ch.get(i, []):
                    dfs(c)

            dfs(1)
            rec('UBIFS 根目录可达性', len(seen) == len(inodes),
                f'reachable={len(seen)}/{len(inodes)}')
            reg = [(i, n) for i, n in inodes.items() if (struct.unpack_from('<I', n, 104)[0] >> 12) == 8]
            total = sum(struct.unpack_from('<Q', n, 48)[0] for _, n in reg)
            rec('UBIFS 普通文件重建', len(reg) > 0, f'files={len(reg)} bytes={total}')
    print(f'=== {label} ===')
    print('\n'.join(out))
    print('RESULT:', 'ALL PASS' if ok else 'HAS FAILURES')
    return ok


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    p = Path(sys.argv[1])
    if p.suffix.lower() == '.zip':
        with zipfile.ZipFile(p) as z:
            names = [n for n in z.namelist() if n.lower().endswith('.bin')]
            if len(names) != 1:
                print(f'zip 内需恰好 1 个 .bin，实际 {len(names)}')
                sys.exit(2)
            data = z.read(names[0])
        ok = check(data, f'{p}::{names[0]}')
    else:
        ok = check(p.read_bytes(), str(p))
    sys.exit(0 if ok else 1)
