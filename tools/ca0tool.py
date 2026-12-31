#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ca0tool.py — CA-0 Camera (360 J501 / Ambarella A7LS) NAND 读写工具（主机端）
依赖: 设备处于 usbdl (4255:0001)，Windows + Python3 + pyusb；同目录需要 usbdl_simple.py。

用法:
  python ca0tool.py status
  python ca0tool.py erase <block> [--no-protect]
  python ca0tool.py read <byte_offset> <length> <out_file>
  python ca0tool.py write <block> <page> <file> [--protect]     # 从 page 起连续写 file 内容
  python ca0tool.py protect on|off

说明:
  - 写 flash 前会自动把 pin39 交给 FIO 的 NAND_WP# 复用功能（解除写保护），结束恢复 GPIO 输出低（保护）。
  - payload 跑在 0xc0100000；数据缓冲 0xc0108000；读回缓冲 0xc010a000；结果 OUT=0xc0110000。
  - 关键地址/配方见 HANDOFF.md 与 docs/02-硬件USB与写保护/写保护问题-白话结案.md。
"""
import sys, os, struct, time, zlib
import usb.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
try:
    from usbdl_simple import Usbdl
except Exception as e:  # pragma: no cover
    print('import usbdl_simple failed:', e); raise

CODE = 0xc0100000
OUT = 0xc0110000
BUF = 0xc0800000   # 用从未被 payload/CPU 碰过的 DDR 区，避免 D-cache 里残留旧行把主机写入的数据盖回去
RB = 0xc010a000
PEEK = 0xc0106000
BBMAP = 0xc0102000   # 1024 字节坏块表（1=坏）
BLK_SIZE = 0x20000
PAGE_SIZE = 0x800
PAGES_PER_BLOCK = 64

# usbdl / BLD 函数地址
F_ICACHE = 0xc0000534
F_DCACHE = 0xc0000578
F_CLEAN = 0xc0000744          # clean_d_cache(buf, len)
F_GPIO_SET = 0xc0000b84       # DATA |= bit
F_GPIO_CLR = 0xc0000c1c       # DATA &= ~bit
F_GPIO_OUT = 0xc0000a8c       # DIR|=, AFSEL&=~, MASK|= (GPIO 输出, 抢 pad)
F_GPIO_ALT = 0xc00008cc       # AFSEL|=, MASK&=~ (复用功能, 交出 pad)
F_ERASE = 0xc0013a88          # erase(block)
F_PROG = 0xc0013f5c           # program(block, page, count, buf)
F_READ = 0xc0014c84           # read(buf, off, len)
F_USB_REINIT1 = 0xc000418c
F_USB_REINIT2 = 0xc00010c4
F_USB_REINIT3 = 0xc0003cdc
F_USB_LOOP = 0xc00049d8


def enc_bl(addr, target):
    return 0xEB000000 | (((target - (addr + 8)) >> 2) & 0xFFFFFF)


def enc_b(addr, target):
    return 0xEA000000 | (((target - (addr + 8)) >> 2) & 0xFFFFFF)


class Asm:
    def __init__(self, base=CODE):
        self.base = base; self.pc = base; self.ins = []; self.fix = []

    def emit(self, w):
        self.ins.append((self.pc, w & 0xFFFFFFFF)); self.pc += 4; return self.pc - 4

    def ldr(self, rd, value):
        self.fix.append((len(self.ins), rd, value)); self.emit(0)

    def mov(self, rd, imm):
        assert 0 <= imm <= 0xFF
        self.emit(0xE3A00000 | (rd << 12) | imm)

    def finish(self):
        end = self.pc; pool = (end + 7) & ~7
        seen = {}; cur = pool
        for _, rd, v in self.fix:
            if v not in seen:
                seen[v] = cur; cur += 4
        out = bytearray()
        for idx, (a, w) in enumerate(self.ins):
            out += struct.pack('<I', w)
        # patch literals
        blob = bytearray(out)
        for ins_idx, rd, v in self.fix:
            a = self.ins[ins_idx][0]
            off = seen[v] - (a + 8)
            assert 0 <= off <= 0xFFF, hex(off)
            word = 0xE59F0000 | (rd << 12) | off
            struct.pack_into('<I', blob, a - self.base, word)
        while len(blob) < pool - self.base:
            blob.append(0)
        # 字面量池必须按“地址”顺序输出（之前按值排序导致 ldr 取错常量！）
        for addr, val in sorted((ad, v) for v, ad in seen.items()):
            blob += struct.pack('<I', val)
        return bytes(blob)


def prologue(a, alloc_sp=False):
    a.emit(enc_bl(a.pc, F_ICACHE))
    a.emit(enc_bl(a.pc, F_DCACHE))
    a.emit(0xE10F3000); a.emit(0xE3C330C0); a.emit(0xE121F003)   # irq on
    a.ldr(5, OUT)
    # 释放写保护：pin39 → 复用功能
    a.mov(0, 0x27); a.emit(enc_bl(a.pc, F_GPIO_ALT))


def epilogue(a):
    # 恢复保护：pin39 → GPIO 输出低
    a.mov(0, 0x27); a.emit(enc_bl(a.pc, F_GPIO_OUT))
    a.mov(0, 0x27); a.emit(enc_bl(a.pc, F_GPIO_CLR))
    # USB reinit 回 usbdl 循环
    a.emit(enc_bl(a.pc, F_USB_REINIT1))
    a.mov(0, 0xc); a.emit(enc_bl(a.pc, F_USB_REINIT2))
    a.ldr(3, 0xc0033c48); a.mov(2, 1); a.emit(0xE5832000)
    a.emit(enc_bl(a.pc, F_USB_REINIT3))
    a.ldr(4, 0xc0033c18); a.mov(0, 0); a.emit(0xE5840000)
    a.emit(enc_b(a.pc, F_USB_LOOP))


def st(a):
    a.emit(0xE4850004)   # str r0,[r5],#4


def do_clean(a, addr, ln):
    a.ldr(0, addr); a.ldr(1, ln); a.emit(enc_bl(a.pc, F_CLEAN))


def do_read(a, buf, off, ln, store_ret=True):
    a.ldr(0, buf); a.ldr(1, off); a.ldr(2, ln)
    a.emit(enc_bl(a.pc, F_READ))
    if store_ret: st(a)
    do_clean(a, buf, ln)


def do_sr(a, cfg=0x03800540):
    a.ldr(0, 0x60001120); a.ldr(1, cfg); a.emit(0xE5801000)
    a.ldr(0, 0x60001150); a.mov(1, 0); a.emit(0xE5801000)
    a.ldr(0, 0x60001124); a.mov(1, 0xC); a.emit(0xE5801000)
    a.ldr(3, 0x40000)
    w = a.pc
    a.ldr(0, 0x60001150); a.emit(0xE5900000); a.emit(0xE3100001)
    b1 = len(a.ins); a.emit(0)
    a.emit(0xE2433001); a.emit(0xE3530000)
    a.emit(0x1A000000 | (((w - (a.pc + 8)) >> 2) & 0xFFFFFF))
    done = a.pc
    a.ins[b1] = (a.ins[b1][0], 0x1A000000 | (((done - (a.ins[b1][0] + 8)) >> 2) & 0xFFFFFF))
    a.ldr(0, 0x60001150); a.mov(1, 0); a.emit(0xE5801000)
    a.ldr(1, 0x60001140); a.emit(0xE5910000)


def _movl(a, rd, rm, sh):          # mov rd, rm, lsl #sh
    a.emit(0xE1A00000 | (rd << 12) | (sh << 7) | rm)


def _addl(a, rd, rn, rm, sh):      # add rd, rn, rm, lsl #sh
    a.emit(0xE0800000 | (rn << 16) | (rd << 12) | (sh << 7) | rm)


def _b(a, cond, target_idx, addr_of_branch):
    """patch branch at list index target_idx... (caller passes placeholder index)"""
    pass


def payload_write(block, page, npages):
    """写 payload:
       alt → SR → erase(block) → 逐页 prog(cnt=1) → 逐页读回 (RB) 在设备端 compare → SR
       OUT: [0]sr_before [1]erase_ret [2]last_prog_ret [3]mismatch_words
            [4]first_mismatch_word_idx (or FFFFFFFF) [5]last_read_ret [6]sr_after"""
    a = Asm()
    prologue(a)
    do_sr(a); st(a)                                          # [0]
    a.ldr(0, block); a.emit(enc_bl(a.pc, F_ERASE)); st(a)    # [1]

    def patch_cond(idx, cond, target):
        ad = a.ins[idx][0]
        a.ins[idx] = (ad, (cond << 24) | (((target - (ad + 8)) >> 2) & 0xFFFFFF))

    # ---- prog loop: r4 = 0..npages-1 ----
    a.mov(4, 0); a.mov(6, 0)
    lp = a.pc
    a.ldr(0, block)
    a.ldr(1, page); a.emit(0xE0811004)                       # add r1,r1,r4
    a.mov(2, 1)
    a.ldr(3, BUF); _addl(a, 3, 3, 4, 11)                     # r3 = BUF + r4*0x800
    a.emit(enc_bl(a.pc, F_PROG))
    a.emit(0xE1A06000)                                       # mov r6,r0
    a.emit(0xE2844001)                                       # add r4,r4,#1
    a.ldr(7, npages); a.emit(0xE1540007)                     # cmp r4,r7
    a.emit(0x3A000000 | (((lp - (a.pc + 8)) >> 2) & 0xFFFFFF))
    a.emit(0xE1A00006); st(a)                                # [2] last prog ret

    # ---- verify loop: r4 = 0..npages-1 ----
    a.mov(4, 0); a.mov(8, 0)                                 # mismatch count
    a.ldr(10, 0xFFFFFFFF)                                    # first mismatch idx
    vp = a.pc
    # read page -> RB
    a.ldr(0, RB)
    a.ldr(1, block * BLK_SIZE + page * PAGE_SIZE); _addl(a, 1, 1, 4, 11)
    a.ldr(2, PAGE_SIZE)
    a.emit(enc_bl(a.pc, F_READ))
    a.emit(0xE1A0B000)                                       # mov r11,r0 (read ret)
    # compare 512 words
    a.ldr(6, RB)
    a.ldr(7, BUF); _addl(a, 7, 7, 4, 11)
    a.ldr(9, 512)
    _movl(a, 12, 4, 9)                                       # r12 = r4*512
    ip = a.pc
    a.emit(0xE4960004)                                       # ldr r0,[r6],#4
    a.emit(0xE4971004)                                       # ldr r1,[r7],#4
    a.emit(0xE1500001)                                       # cmp r0,r1
    b_eq = len(a.ins); a.emit(0)                             # beq skip
    a.ldr(2, 0xFFFFFFFF); a.emit(0xE15A0002)                 # cmp r10,r2
    b_set = len(a.ins); a.emit(0)                            # bne skip_set
    a.ldr(2, 512); a.emit(0xE0422009)                        # sub r2,r2,r9 -> idx in page
    a.emit(0xE082A00C)                                       # add r10,r2,r12
    set_addr = a.pc
    patch_cond(b_set, 0x1A, set_addr)                        # bne skip_set
    a.emit(0xE2888001)                                       # add r8,r8,#1
    skip_addr = a.pc
    patch_cond(b_eq, 0x0A, skip_addr)                        # beq skip
    a.emit(0xE2499001)                                       # sub r9,r9,#1
    a.emit(0xE3590000)                                       # cmp r9,#0
    a.emit(0x1A000000 | (((ip - (a.pc + 8)) >> 2) & 0xFFFFFF))
    a.emit(0xE2844001)                                       # add r4,r4,#1
    a.ldr(7, npages); a.emit(0xE1540007)
    a.emit(0x3A000000 | (((vp - (a.pc + 8)) >> 2) & 0xFFFFFF))
    a.emit(0xE1A00008); st(a)                                # [3] mismatch count
    a.emit(0xE1A0000A); st(a)                                # [4] first mismatch idx
    a.emit(0xE1A0000B); st(a)                                # [5] last read ret
    do_sr(a); st(a)                                          # [6] sr_after
    epilogue(a)
    return a.finish()


def payload_erase(block):
    a = Asm()
    prologue(a)
    do_sr(a); st(a)                                     # [0]
    a.ldr(0, block); a.emit(enc_bl(a.pc, F_ERASE)); st(a)   # [1]
    do_read(a, RB, block * BLK_SIZE, 0x10)              # [2] ret
    ldr_peek = a.ldr  # noop
    a.ldr(1, RB); a.emit(0xE5910000); st(a)             # [3] first word after erase
    epilogue(a)
    return a.finish()


def payload_read(off, ln):
    a = Asm()
    prologue(a)
    do_read(a, RB, off, ln)                             # [0] ret
    epilogue(a)
    return a.finish()


def payload_status():
    """一个 payload 内给出: 保护态 SR/AFSEL/MASK → alt → 解锁态 SR/AFSEL/MASK → 恢复保护 → 保护 SR"""
    a = Asm()
    a.emit(enc_bl(a.pc, F_ICACHE)); a.emit(enc_bl(a.pc, F_DCACHE))
    a.emit(0xE10F3000); a.emit(0xE3C330C0); a.emit(0xE121F003)
    a.ldr(5, OUT)
    do_sr(a); st(a)                                      # [0] SR (protected)
    a.ldr(1, 0x7000a018); a.emit(0xE5910000); st(a)      # [1] AFSEL
    a.ldr(1, 0x7000a028); a.emit(0xE5910000); st(a)      # [2] MASK
    a.mov(0, 0x27); a.emit(enc_bl(a.pc, F_GPIO_ALT))
    do_sr(a); st(a)                                      # [3] SR (unlocked)
    a.ldr(1, 0x7000a018); a.emit(0xE5910000); st(a)      # [4] AFSEL
    a.ldr(1, 0x7000a028); a.emit(0xE5910000); st(a)      # [5] MASK
    a.mov(0, 0x27); a.emit(enc_bl(a.pc, F_GPIO_OUT))
    a.mov(0, 0x27); a.emit(enc_bl(a.pc, F_GPIO_CLR))
    do_sr(a); st(a)                                      # [6] SR (protected again)
    epilogue(a)
    return a.finish()


def payload_protect(on):
    """on=True → 只恢复 GPIO 保护; on=False → 释放(alt)后直接回"""
    a = Asm()
    a.emit(enc_bl(a.pc, F_ICACHE)); a.emit(enc_bl(a.pc, F_DCACHE))
    a.emit(0xE10F3000); a.emit(0xE3C330C0); a.emit(0xE121F003)
    a.ldr(5, OUT)
    if not on:
        a.mov(0, 0x27); a.emit(enc_bl(a.pc, F_GPIO_ALT))
    do_sr(a); st(a)                                      # [0] SR
    a.ldr(1, 0x7000a018); a.emit(0xE5910000); st(a)     # [1] AFSEL bank1
    a.ldr(1, 0x7000a028); a.emit(0xE5910000); st(a)     # [2] MASK bank1
    if on:
        a.mov(0, 0x27); a.emit(enc_bl(a.pc, F_GPIO_OUT))
        a.mov(0, 0x27); a.emit(enc_bl(a.pc, F_GPIO_CLR))
        do_sr(a); st(a)                                  # [3] SR after
    epilogue(a)
    return a.finish()


def wake_payload():
    """把设备从 usbdl 里拉起来跑 payload 并等待它回来"""
    pass


def run_payload(u, blob, nwords, wait=30):
    for i in range(0, len(blob), 4):
        u.mem_write(CODE + i, struct.unpack('<I', blob[i:i+4].ljust(4, b'\0'))[0])
    try:
        u.cmd(0, 21, 0, CODE, 0)
    except Exception:
        pass
    try:
        usb.util.dispose_resources(u.d)
    except Exception:
        pass
    try:
        u.d._ctx.managed_close()
    except Exception:
        pass
    t0 = time.time(); u2 = None
    while time.time() - t0 < wait:
        try:
            u2 = Usbdl(); break
        except Exception:
            u2 = None; time.sleep(0.5)
    if u2 is None:
        raise IOError('设备没有回来（可能挂死，需要按键插电）')
    w = [u2.mem_read(OUT + 4 * i) for i in range(nwords)]
    return u2, w


def rd_words(u, addr, n):
    return [u.mem_read(addr + 4 * i) for i in range(n)]


def wr_words(u, addr, data):
    d = bytes(data) + b'\0' * 3
    for i in range(0, len(d) - (len(d) % 4), 4):
        u.mem_write(addr + i, struct.unpack_from('<I', d, i)[0])


def close_usb(u):
    try:
        usb.util.dispose_resources(u.d)
    except Exception:
        pass
    try:
        u.d._ctx.managed_close()
    except Exception:
        pass


def bulk_download(u, data, dst):
    """把 data 下载到 DDR dst。BLD 的 bulk 数据阶段是“一轮一个 transfer”：
       每轮 cmd0(flag=2,dst+off) → 应答 → cmd1(crc) → 一次 bulk(≤8KB) → [ZLP] → 应答。
       单次 8KB 已验证 OK；大于 8KB 拆成多轮（每轮独立）。"""
    CH = 0x2000
    total = len(data)
    for off in range(0, total, CH):
        chunk = bytes(data[off:off + CH])
        crc = zlib.crc32(chunk) & 0xffffffff
        u._send(0, 2, dst + off, 0, 0)
        r = u._read16()
        if r['err']:
            raise IOError('bulk cmd0 @%#x err %d' % (off, r['err']))
        u._send(1, crc, 0, 0, 0)
        u.d.write(0x01, chunk, timeout=5000)
        if len(chunk) % 512 == 0:
            u.d.write(0x01, b'', timeout=1000)    # ZLP：通知数据结束
        r2 = u._read16(timeout=3000)
        if r2['err']:
            raise IOError('bulk data @%#x err %d' % (off, r2['err']))
    return total


def cmd_status():
    u = Usbdl()
    try:
        u2, w = run_payload(u, payload_status(), 7)
        print('protected: SR=%08x (bit7=%d) AFSEL=%08x MASK=%08x' % (w[0], (w[0] >> 7) & 1, w[1], w[2]))
        print('unlocked : SR=%08x (bit7=%d) AFSEL=%08x MASK=%08x' % (w[3], (w[3] >> 7) & 1, w[4], w[5]))
        print('restored : SR=%08x (bit7=%d)' % (w[6], (w[6] >> 7) & 1))
        close_usb(u2)
    finally:
        pass


def cmd_erase(block):
    u = Usbdl(); u.init_nand()
    u2, w = run_payload(u, payload_erase(block), 4)
    close_usb(u2)
    print('erase(%d): SR_before=%08x ret=%08x read_ret=%08x first=%08x' % (block, w[0], w[1], w[2], w[3]))
    return w[3] == 0xFFFFFFFF


def cmd_read(off, ln, out_file):
    u = Usbdl(); u.init_nand()
    buf = bytearray()
    while ln > 0:
        chunk = min(ln, 0x2000)
        u2, w = run_payload(u, payload_read(off, chunk), 1)
        words = rd_words(u2, RB, chunk // 4)
        close_usb(u2)
        buf += b''.join(struct.pack('<I', v) for v in words)
        off += chunk; ln -= chunk
        u = u2
        print('read ret=%08x chunk=%x' % (w[0], chunk))
    Path(out_file).write_bytes(bytes(buf))
    print('wrote', out_file, len(buf))


def cmd_write(block, page, file):
    data = Path(file).read_bytes()
    ndata = len(data)
    if ndata == 0 or ndata % 4:
        raise SystemExit('data must be non-empty multiple of 4 bytes')
    npages = (ndata + PAGE_SIZE - 1) // PAGE_SIZE
    if page + npages > PAGES_PER_BLOCK:
        raise SystemExit('exceeds block')
    u = Usbdl(); u.init_nand()
    padded = data + b'\xd5' * (npages * PAGE_SIZE - ndata)
    bulk_download(u, padded, BUF)
    u2, w = run_payload(u, payload_write(block, page, npages), 7, wait=180)
    close_usb(u2)
    print('write: sr_before=%08x erase_ret=%08x prog_ret=%08x mism=%d first_bad=%08x read_ret=%08x sr_after=%08x' %
          (w[0], w[1], w[2], w[3], w[4], w[5], w[6]))
    ok = (w[1] == 0 and w[2] == 0 and w[3] == 0)
    if not ok:
        if w[3]:
            idx = w[4]
            print(' first bad word idx=%d byte=0x%x' % (idx, idx * 4))
    print('verify:', 'OK' if ok else 'FAIL', '(%d bytes, %d pages)' % (ndata, npages))
    return ok


def payload_bbmap():
    """for blk in 0..1023: [BBMAP+blk] = 0xc00057cc(blk)"""
    a = Asm()
    a.emit(enc_bl(a.pc, F_ICACHE)); a.emit(enc_bl(a.pc, F_DCACHE))
    a.emit(0xE10F3000); a.emit(0xE3C330C0); a.emit(0xE121F003)
    a.mov(4, 0)
    a.ldr(6, BBMAP)
    lp = a.pc
    a.emit(0xE1A00004)                       # mov r0,r4
    a.emit(enc_bl(a.pc, 0xc00057cc))
    a.emit(0xE7C60004)                       # strb r0,[r6,r4]
    a.emit(0xE2844001)                       # add r4,r4,#1
    a.ldr(7, 1024)
    a.emit(0xE1540007)                       # cmp r4,r7
    a.emit(0x3A000000 | (((lp - (a.pc + 8)) >> 2) & 0xFFFFFF))
    epilogue(a)
    return a.finish()


def payload_cmp(block, page, npages):
    """只读回并比对（不擦不写）：OUT [0]mism [1]first_bad [2]last_read_ret"""
    a = Asm()
    prologue(a)
    a.mov(4, 0); a.mov(8, 0)
    a.ldr(10, 0xFFFFFFFF)
    vp = a.pc
    a.ldr(0, RB)
    a.ldr(1, block * BLK_SIZE + page * PAGE_SIZE); _addl(a, 1, 1, 4, 11)
    a.ldr(2, PAGE_SIZE)
    a.emit(enc_bl(a.pc, F_READ))
    a.emit(0xE1A0B000)
    a.ldr(6, RB)
    a.ldr(7, BUF); _addl(a, 7, 7, 4, 11)
    a.ldr(9, 512)
    _movl(a, 12, 4, 9)
    ip = a.pc
    a.emit(0xE4960004); a.emit(0xE4971004)
    a.emit(0xE1500001)
    b_eq = len(a.ins); a.emit(0)
    a.ldr(2, 0xFFFFFFFF); a.emit(0xE15A0002)
    b_set = len(a.ins); a.emit(0)
    a.ldr(2, 512); a.emit(0xE0422009)
    a.emit(0xE082A00C)
    set_addr = a.pc
    ad = a.ins[b_set][0]
    a.ins[b_set] = (ad, 0x1A000000 | (((set_addr - (ad + 8)) >> 2) & 0xFFFFFF))
    a.emit(0xE2888001)
    skip_addr = a.pc
    ad = a.ins[b_eq][0]
    a.ins[b_eq] = (ad, 0x0A000000 | (((skip_addr - (ad + 8)) >> 2) & 0xFFFFFF))
    a.emit(0xE2499001); a.emit(0xE3590000)
    a.emit(0x1A000000 | (((ip - (a.pc + 8)) >> 2) & 0xFFFFFF))
    a.emit(0xE2844001)
    a.ldr(7, npages); a.emit(0xE1540007)
    a.emit(0x3A000000 | (((vp - (a.pc + 8)) >> 2) & 0xFFFFFF))
    a.emit(0xE1A00008); st(a)                # [0]
    a.emit(0xE1A0000A); st(a)                # [1]
    a.emit(0xE1A0000B); st(a)                # [2]
    epilogue(a)
    return a.finish()


def get_badblocks(u):
    u2, _ = run_payload(u, payload_bbmap(), 0)
    words = [u2.mem_read(BBMAP + 4 * i) for i in range(256)]
    bb = bytearray()
    for w in words:
        bb += struct.pack('<I', w)
    return u2, [1 if b else 0 for b in bb[:1024]]


def cmd_badblocks():
    u = Usbdl(); u.init_nand()
    u2, bb = get_badblocks(u)
    close_usb(u2)
    bad = [i for i, v in enumerate(bb) if v]
    print('bad blocks total %d:' % len(bad), bad)


def cmd_writeimg(start, file):
    data = Path(file).read_bytes()
    if not data or len(data) % 4:
        raise SystemExit('bad file size')
    nblocks = (len(data) + BLK_SIZE - 1) // BLK_SIZE
    u = Usbdl(); u.init_nand()
    u, bb = get_badblocks(u)
    blk = start
    allok = True
    mapping = []
    for i in range(nblocks):
        while blk < 1024 and bb[blk]:
            print('  skip bad block %d' % blk); blk += 1
        if blk >= 1024:
            raise SystemExit('ran out of blocks (requested %d, got only %d)' % (nblocks, i))
        chunk = data[i * BLK_SIZE:(i + 1) * BLK_SIZE]
        npages = (len(chunk) + PAGE_SIZE - 1) // PAGE_SIZE
        padded = chunk + b'\xd5' * (npages * PAGE_SIZE - len(chunk))
        bulk_download(u, padded, BUF)
        u2, w = run_payload(u, payload_write(blk, 0, npages), 7, wait=180); u = u2
        ok = (w[1] == 0 and w[2] == 0 and w[3] == 0)
        print('  imgblk %d -> flash blk %d pages %d : %s mism=%d' %
              (i, blk, npages, 'OK' if ok else 'FAIL', w[3]))
        mapping.append((i, blk))
        allok &= ok
        blk += 1
    close_usb(u)
    print('writeimg:', 'OK' if allok else 'FAIL', '(%d blocks, %d bytes)' % (nblocks, len(data)))
    return allok


def cmd_verifyimg(start, file):
    data = Path(file).read_bytes()
    nblocks = (len(data) + BLK_SIZE - 1) // BLK_SIZE
    u = Usbdl(); u.init_nand()
    u, bb = get_badblocks(u)
    blk = start
    allok = True
    for i in range(nblocks):
        while blk < 1024 and bb[blk]:
            blk += 1
        chunk = data[i * BLK_SIZE:(i + 1) * BLK_SIZE]
        npages = (len(chunk) + PAGE_SIZE - 1) // PAGE_SIZE
        padded = chunk + b'\xd5' * (npages * PAGE_SIZE - len(chunk))
        bulk_download(u, padded, BUF)
        u2, w = run_payload(u, payload_cmp(blk, 0, npages), 3, wait=120); u = u2
        ok = (w[0] == 0)
        print('  imgblk %d vs flash blk %d : %s mism=%d first_bad=%08x' %
              (i, blk, 'OK' if ok else 'FAIL', w[0], w[1]))
        allok &= ok
        blk += 1
    close_usb(u)
    print('verifyimg:', 'OK' if allok else 'FAIL')
    return allok


# ---------------- 备份 (槽表取数法) ----------------
T_TBL = 0xc0033d40
UNIT_OFF = 0x40
CHUNK_SLOT = 10
CHUNK_CODE = 15
CHUNK_LEN = 0x419000
HDR = 0x100


def _tbl_entry_off(i):
    return (i + 0x11) * 4


def cmd_backup(prefix, start=0, end=32):
    """整片备份：改槽10表项为 k*32 块，recv(15) 拉 4MB/块；剥掉 0x100 描述符头。
       可选 start/end 块序号（32 块 = 全片 128MB）。"""
    import hashlib
    u = Usbdl(); u.init_nand()
    unit = u.mem_read(T_TBL + UNIT_OFF)
    addr = T_TBL + _tbl_entry_off(CHUNK_SLOT)
    orig = u.mem_read(addr)
    step_blocks = CHUNK_LEN // unit              # =32 (unit=0x20000)
    print('unit=%#x step=%d blocks, orig_entry=%d' % (unit, step_blocks, orig))
    manifest = {'unit': unit, 'chunk_len': CHUNK_LEN, 'step_blocks': step_blocks, 'chunks': []}
    t0 = time.time()
    try:
        for k in range(start, end):
            entry = k * step_blocks
            u.mem_write(addr, entry)
            if u.mem_read(addr) != entry:
                raise IOError('table write failed @%#x' % addr)
            data, ok = u.recv(CHUNK_CODE)
            if not ok:
                raise IOError('recv chunk %d crc fail' % k)
            body = data[HDR:]
            fn = '%s_%02d.bin' % (prefix, k)
            Path(fn).write_bytes(body)
            h = hashlib.sha256(body).hexdigest()
            manifest['chunks'].append({'file': fn, 'entry': entry, 'size': len(body), 'sha256': h})
            print('  [%d] %s %d bytes crc_ok sha=%s… (%.0fs)' % (k, fn, len(body), h[:12], time.time() - t0), flush=True)
    finally:
        u.mem_write(addr, orig)
        back = u.mem_read(addr)
        print('restore slot10 entry ->', back, 'ok' if back == orig else 'FAIL')
        close_usb(u)
    Path(prefix + '_manifest.json').write_text(__import__('json').dumps(manifest, indent=1), encoding='utf-8')
    print('backup done in %.0fs' % (time.time() - t0))


def cmd_flashimg(start, file):
    """差分写：与现有 flash 内容比较，相同块跳过，只写不同的块（每块写后即校验）。"""
    data = Path(file).read_bytes()
    if not data or len(data) % 4:
        raise SystemExit('bad file size')
    nblocks = (len(data) + BLK_SIZE - 1) // BLK_SIZE
    u = Usbdl(); u.init_nand()
    u, bb = get_badblocks(u)
    blk = start
    allok = True
    written = skipped = 0
    for i in range(nblocks):
        while blk < 1024 and bb[blk]:
            print('  skip bad block %d' % blk); blk += 1
        chunk = data[i * BLK_SIZE:(i + 1) * BLK_SIZE]
        npages = (len(chunk) + PAGE_SIZE - 1) // PAGE_SIZE
        padded = chunk + b'\xd5' * (npages * PAGE_SIZE - len(chunk))
        bulk_download(u, padded, BUF)
        u2, c = run_payload(u, payload_cmp(blk, 0, npages), 3, wait=120); u = u2
        if c[0] == 0:
            print('  imgblk %d == flash blk %d : SAME, skip' % (i, blk))
            skipped += 1
        else:
            u2, w = run_payload(u, payload_write(blk, 0, npages), 7, wait=180); u = u2
            ok = (w[1] == 0 and w[2] == 0 and w[3] == 0)
            print('  imgblk %d -> flash blk %d : write %s mism=%d' % (i, blk, 'OK' if ok else 'FAIL', w[3]))
            allok &= ok
            written += 1
        blk += 1
    close_usb(u)
    print('flashimg: %s (written=%d skipped=%d)' % ('OK' if allok else 'FAIL', written, skipped))
    return allok


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__); return
    c = args[0]
    if c == 'status':
        cmd_status()
    elif c == 'erase':
        sys.exit(0 if cmd_erase(int(args[1], 0)) else 1)
    elif c == 'read':
        cmd_read(int(args[1], 0), int(args[2], 0), args[3])
    elif c == 'write':
        sys.exit(0 if cmd_write(int(args[1], 0), int(args[2], 0), args[3]) else 1)
    elif c == 'badblocks':
        cmd_badblocks()
    elif c == 'writeimg':
        sys.exit(0 if cmd_writeimg(int(args[1], 0), args[2]) else 1)
    elif c == 'verifyimg':
        sys.exit(0 if cmd_verifyimg(int(args[1], 0), args[2]) else 1)
    elif c == 'backup':
        st = int(args[2]) if len(args) > 2 else 0
        en = int(args[3]) if len(args) > 3 else 32
        cmd_backup(args[1], st, en)
    elif c == 'flashimg':
        sys.exit(0 if cmd_flashimg(int(args[1], 0), args[2]) else 1)
    elif c == 'protect':
        u = Usbdl()
        on = (args[1] == 'on')
        u2, w = run_payload(u, payload_protect(on), 4)
        print('protect %s -> SR=%08x AFSEL=%08x MASK=%08x' % (args[1], w[0], w[1], w[2]))
    else:
        print(__doc__)


if __name__ == '__main__':
    main()
