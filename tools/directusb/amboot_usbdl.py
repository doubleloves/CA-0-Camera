#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把"打补丁的 Amboot"灌进 DDR 并 exec 它, 目标是让 Amboot 一启动就进 usbdl (USB 服务器).

用法:
  python -X utf8 -B amboot_usbdl.py load [--exec]      # 载入补丁版 + (可选) exec 0xC0000040
  python -X utf8 -B amboot_usbdl.py exec [addr]        # 只 exec
  python -X utf8 -B amboot_usbdl.py verify             # 只打印补丁后的桩/补丁字反汇编

补丁版本 (--variant, 默认 v2):
  v1: 桩在 0xC0021F00 (镜像外, 疑似会被堆/初始化区覆盖), 经命令分发器 0xc000c6f4 调 "usbdl"
  v2: 桩在镜像内 0xC00214C4 (覆盖 xmdl 帮助文本的一小段), 直接调 usbdl handler 0xc000fc94(argc=1,argv=0)
  两者都把 CLI 主循环首条指令 0xC0013914 换成 B 到桩.
"""
import sys, time, struct
import libusb_package, keystone, capstone

FW = r'D:/360行车记录仪/analysis/j501_parts/A7LS-Firmware.bin'
BASE = 0xc0000000
PAY_OFF = 0x1900
PAY_LEN = 0x21ea8
CLI_LOOP = 0xc0013914

STUB_V1 = 0xc0021f00
STR_V1 = 0xc0021f80
DISPATCH = 0xc000c6f4

STUB_V2 = 0xc00214c4
USBDL_HANDLER = 0xc000fc94

ENTRY = 0xc0000040

# HAL: 固件 PRK#2 载荷 (file 0x23900..0x359a8, len 0x120a8), mem_addr=0xC00A0000
HAL_FILE_OFF = 0x23900
HAL_LEN = 0x120a8
HAL_VA = 0xc00a0000
FORCE_KEYPAD = 0xc00137cc   # cmp r0,#0 -> 改成 mov r0,#1: 强制走"按键打断"分支
MOV_R0_1 = 0xE3A00001


def b_word(src, dst):
    off = dst - (src + 8)
    assert off % 4 == 0
    return 0xEA000000 | ((off >> 2) & 0xFFFFFF)


def bl_word(src, dst):
    off = dst - (src + 8)
    assert off % 4 == 0
    return 0xEB000000 | ((off >> 2) & 0xFFFFFF)


def build_v1():
    ks = keystone.Ks(keystone.KS_ARCH_ARM, keystone.KS_MODE_ARM)
    enc, _ = ks.asm("movw r0, #0x%04x\nmovt r0, #0x%04x\n" % (STR_V1 & 0xFFFF, (STR_V1 >> 16) & 0xFFFF))
    w = list(struct.unpack('<II', bytes(enc)))
    w.append(bl_word(STUB_V1 + 8, DISPATCH))
    w.append(b_word(STUB_V1 + 12, CLI_LOOP))
    return STUB_V1, w, [(STR_V1, b'usbdl\0')]


def build_v2():
    w = [
        0xE3A00001,                 # mov r0, #1   (argc)
        0xE3A01000,                 # mov r1, #0   (argv)
        bl_word(STUB_V2 + 8, USBDL_HANDLER),
        0xEAFFFFFE,                 # b .
    ]
    return STUB_V2, w, []


def build_beacon():
    """CLI 点上调用 Amboot 的 reboot(0xc0001430): 若设备复位并正常启动,
    主机应能看到 4255:1000 (AMBA Storage). 用来证明 CLI 主循环确实被走到."""
    w = [
        0xE3A00000,                 # mov r0, #0
        bl_word(STUB_V2 + 4, 0xc0001430),
        b_word(STUB_V2 + 8, STUB_V2),   # 复位没成功就再试
    ]
    return STUB_V2, w, []


def variant():
    if '--variant' in sys.argv:
        return sys.argv[sys.argv.index('--variant') + 1]
    return 'v2'


def find_bootrom():
    return libusb_package.find(idVendor=0x4255, idProduct=0x0008)


class Dev:
    def __init__(self, d):
        self.d = d

    def wr(self, addr, val):
        r = self.d.ctrl_transfer(0x40, 0, 0, 0,
            struct.pack('<III', 0x30000000, addr & 0xffffffff, val & 0xffffffff), timeout=1000)
        if r != 12:
            raise IOError('wr fail %#x r=%r' % (addr, r))

    def rd(self, addr):
        r = self.d.ctrl_transfer(0xC0, 0, (addr >> 16) & 0xffff, addr & 0xffff, 4, timeout=1000)
        return struct.unpack('<I', bytes(r))[0]

    def exec(self, addr):
        return self.d.ctrl_transfer(0x40, 0, 0, 0, struct.pack('<III', 0x10000, addr, 0), timeout=1000)


def build_for(v):
    if v == 'v1':
        return build_v1()
    if v in ('beacon', 'v4beacon'):
        return build_beacon()
    return build_v2()


def patches_for(v, stub_va):
    ps = {CLI_LOOP: b_word(CLI_LOOP, stub_va)}
    if v in ('v4', 'v5', 'v4beacon'):
        ps[FORCE_KEYPAD] = MOV_R0_1
    return ps


def verify_print(v):
    va, words, extras = build_for(v)
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM)
    b = b''.join(struct.pack('<I', w) for w in words)
    print('--- stub @ %#x ---' % va)
    for i in md.disasm(b, va):
        print('  %08x: %-8s %s %s' % (i.address, i.bytes.hex(), i.mnemonic, i.op_str))
    pw = b_word(CLI_LOOP, va)
    print('patch @ %#x: %08x' % (CLI_LOOP, pw))
    for i in md.disasm(struct.pack('<I', pw), CLI_LOOP):
        print('  %08x: %-8s %s %s' % (i.address, i.bytes.hex(), i.mnemonic, i.op_str))


def load_region(dev, base, data, tag):
    nw = (len(data) + 3) // 4
    t0 = time.time()
    for i in range(nw):
        ch = data[4*i:4*i+4]
        if len(ch) < 4:
            ch = ch + b'\0' * (4 - len(ch))
        dev.wr(base + 4*i, struct.unpack('<I', ch)[0])
        if i % 8000 == 0 and i:
            print('  %s %d/%d (%.0fs)' % (tag, i, nw, time.time() - t0), flush=True)
    print('%s loaded: %d words @ %#x, %.1fs' % (tag, nw, base, time.time() - t0))


def do_load(dev, v):
    fw = open(FW, 'rb').read()
    payload = fw[PAY_OFF:PAY_OFF + PAY_LEN]
    assert len(payload) == PAY_LEN
    load_region(dev, BASE, payload, 'amboot')

    if v in ('v4', 'v5', 'v4beacon'):
        hal = fw[HAL_FILE_OFF:HAL_FILE_OFF + HAL_LEN]
        assert len(hal) == HAL_LEN and hal[:9] == b'Ambarella', hal[:16]
        load_region(dev, HAL_VA, hal, 'hal')
        # 验证 HAL 头
        w0 = dev.rd(HAL_VA)
        print('HAL first word: %08x (expect %08x)' % (w0, struct.unpack('<I', hal[:4])[0]))
        assert w0 == struct.unpack('<I', hal[:4])[0]

    va, words, extras = build_for(v)
    for i, w in enumerate(words):
        dev.wr(va + 4*i, w)
    for sva, sdata in extras:
        s = sdata + b'\0' * ((4 - len(sdata) % 4) % 4)
        for i in range(0, len(s), 4):
            dev.wr(sva + i, struct.unpack('<I', s[i:i+4])[0])

    pws = patches_for(v, va)
    for a, w in pws.items():
        dev.wr(a, w)

    ok = True
    for i, w in enumerate(words):
        got = dev.rd(va + 4*i)
        if got != w:
            print('  ! stub verify fail @ %#x got %#x want %#x' % (va + 4*i, got, w))
            ok = False
    for a, w in pws.items():
        got = dev.rd(a)
        print('patch %#x readback: %#x (want %#x)' % (a, got, w))
        ok = ok and (got == w)
    if not ok:
        raise RuntimeError('patch verify failed')
    print('patch + stub verified OK (variant %s, stub @ %#x)' % (v, va))


def show_usb_for(secs):
    import libusb_package as lp, usb.core
    be = lp.get_libusb1_backend()
    t0 = time.time()
    last = None
    while time.time() - t0 < secs:
        ds = list(usb.core.find(find_all=True, backend=be))
        cur = sorted((x.idVendor, x.idProduct) for x in ds)
        if cur != last:
            print('  [%.1fs] USB: %s' % (time.time() - t0,
                  ' '.join('%04x:%04x' % t for t in cur)))
            last = cur
        if any(v == 0x4255 and p == 0x0001 for v, p in cur):
            print('  >>> 4255:0001 appeared!')
            break
        time.sleep(0.5)


def main():
    argv = sys.argv[1:]
    if not argv:
        print(__doc__); return 2
    v = variant()
    if argv[0] == 'verify':
        verify_print(v); return 0
    d = find_bootrom()
    print('bootrom device:', bool(d))
    if not d:
        return 1
    dev = Dev(d)
    if argv[0] == 'load':
        do_load(dev, v)
        if '--exec' in argv:
            print('exec %#x ...' % ENTRY)
            try:
                print('exec r=%r' % (dev.exec(ENTRY),))
            except Exception as e:
                print('exec err:', type(e).__name__, e)
            try:
                d._ctx.managed_close()
            except Exception:
                pass
            print('watching USB for 90s ...')
            show_usb_for(90)
        return 0
    if argv[0] == 'exec':
        addr = int(argv[1], 16) if len(argv) > 1 else ENTRY
        print('exec %#x' % addr)
        try:
            print('exec r=%r' % (dev.exec(addr),))
        except Exception as e:
            print('exec err:', type(e).__name__, e)
        show_usb_for(10)
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main())
