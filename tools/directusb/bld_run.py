#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DirectUSB 官方 A7L BLD (a7l.bin) 直跑: 载入 0xC0000000 -> exec 0xC0000040 -> 看 USB.

根据对 a7l.bin 的静态分析(2026-12-30 夜):
  它的 CLI 在 waitkey 超时后把 [r4+0x3a0]=2 (usbdl_mode 默认 2, 不是固件槽2 的 0) -> 走 0xc0004984
  "Entered USB download mode" 服务器, 即设计成"DirectUSB 下载完 BL D 后自动进入 USB 下载模式".
  不依赖固件槽2的 HAL 检查(无 "HAL is not present" / 无 "Ambarella" 引用).

用法:
  python -X utf8 -B bld_run.py [--watch 60] [--nobrun]
前置: 设备在 4255:0008 (BootROM 模式), 且 DDR 已 init (a7l_ddr_init.py init)
"""
import sys, os, time, struct
import libusb_package

HERE = os.path.dirname(os.path.abspath(__file__))
BLD = os.path.join(HERE, 'extracted', 'app', 'bld', 'a7l.bin')
BASE = 0xc0000000
ENTRY = 0xc0000040


GATE_BRANCH = 0xc0013818   # beq 0xc001368c (skip usbdl if gate==0)
NOP = 0xE1A00000
MODE_HANG = 0xc00097b4     # b .  (unrecognized boot mode -> infinite loop)
MODE_HANG_FIX = 0xEAFFFFFF # b 0xc00097b8 (treat as mode 1 -> continue)
ROM_SETUP_BL = 0xc001364c  # bl 0xc000a88c (ROM API / MMU table setup; touches 0xFEE00000)
NOP = 0xE1A00000
USB_ISR_EARLY = 0xc0004db8   # add sp,sp,#4  (USB ISR "not inited" early return, no ack)
USB_ACK_STUB = 0xc0021640    # zero padding area in a7l.bin image
USB_ACK_WORDS = [0xE3A00004, 0xEBFF7E9E, 0xE28DD004, 0xE8BD8010]  # mov r0,#4; bl c00010c4; add sp,sp,#4; pop {r4,pc}
USB_ISR_BR = 0xEA007220      # b 0xc0021640
EXTOSC_CHK = 0xc00041c8      # ldr r3,[r3]  (读 [0xc0033c10] ext-osc 标志)
EXTOSC_FORCE = 0xE3A03001    # mov r3,#1 -> 强制走 ext-osc 分支
FW = r'D:/360行车记录仪/analysis/j501_parts/A7LS-Firmware.bin'
HAL_FILE_OFF = 0x23900
HAL_LEN = 0x120a8
HAL_VA = 0xc00a0000


def main():
    watch = 60
    if '--watch' in sys.argv:
        watch = int(sys.argv[sys.argv.index('--watch') + 1])
    patch_gate = '--patch-gate' in sys.argv
    patch_mode = '--patch-mode' in sys.argv
    patch_norom = '--patch-norom' in sys.argv
    patch_usbirq = '--patch-usb-irq' in sys.argv
    patch_extosc = '--patch-extosc' in sys.argv
    load_hal = '--load-hal' in sys.argv
    d = libusb_package.find(idVendor=0x4255, idProduct=0x0008)
    print('bootrom device:', bool(d))
    if not d:
        return 1
    data = open(BLD, 'rb').read()
    nw = (len(data) + 3) // 4
    print('a7l.bin: %d bytes (%d words)' % (len(data), nw))
    t0 = time.time()
    for i in range(nw):
        ch = data[4*i:4*i+4]
        if len(ch) < 4:
            ch += b'\0' * (4 - len(ch))
        r = d.ctrl_transfer(0x40, 0, 0, 0, struct.pack('<III', 0x30000000, BASE + 4*i, struct.unpack('<I', ch)[0]), timeout=1000)
        if r != 12:
            print('write fail @ %#x r=%r' % (BASE + 4*i, r)); return 1
        if i and i % 8000 == 0:
            print('  %d/%d (%.1fs)' % (i, nw, time.time() - t0), flush=True)
    print('loaded in %.1fs' % (time.time() - t0))
    if load_hal:
        fw = open(FW, 'rb').read()
        hal = fw[HAL_FILE_OFF:HAL_FILE_OFF + HAL_LEN]
        print('loading HAL %d bytes @ %#x ...' % (len(hal), HAL_VA))
        nwh = (len(hal) + 3) // 4
        for i in range(nwh):
            ch = hal[4*i:4*i+4]
            if len(ch) < 4:
                ch += b'\0' * (4 - len(ch))
            d.ctrl_transfer(0x40, 0, 0, 0, struct.pack('<III', 0x30000000, HAL_VA + 4*i, struct.unpack('<I', ch)[0]), timeout=1000)
        print('HAL loaded; first word=%08x' % struct.unpack('<I', bytes(d.ctrl_transfer(0xC0, 0, (HAL_VA >> 16) & 0xffff, HAL_VA & 0xffff, 4, timeout=1000)))[0])
    # verify first/last words
    def rd(a):
        return struct.unpack('<I', bytes(d.ctrl_transfer(0xC0, 0, (a >> 16) & 0xffff, a & 0xffff, 4, timeout=1000)))[0]
    w0 = rd(BASE); w0exp = struct.unpack('<I', data[:4])[0]
    wl = rd(BASE + 4*(nw-1)); wlexp = struct.unpack('<I', data[-4:])[0]
    print('verify: first %08x (want %08x) last %08x (want %08x)' % (w0, w0exp, wl, wlexp))
    if w0 != w0exp or wl != wlexp:
        print('verify FAIL'); return 1
    if patch_mode:
        origm = rd(MODE_HANG)
        print('mode-hang @%#x orig=%08x' % (MODE_HANG, origm))
        if origm != 0xEAFFFFFE:
            print('unexpected mode-hang word; abort'); return 1
        d.ctrl_transfer(0x40, 0, 0, 0, struct.pack('<III', 0x30000000, MODE_HANG, MODE_HANG_FIX), timeout=1000)
        backm = rd(MODE_HANG)
        print('patched mode-hang -> %08x readback %08x' % (MODE_HANG_FIX, backm))
        if backm != MODE_HANG_FIX:
            print('patch mode FAIL'); return 1
    if patch_extosc:
        orige = rd(EXTOSC_CHK)
        print('ext-osc check @%#x orig=%08x' % (EXTOSC_CHK, orige))
        if orige != 0xE5933000:
            print('unexpected extosc word; abort'); return 1
        d.ctrl_transfer(0x40, 0, 0, 0, struct.pack('<III', 0x30000000, EXTOSC_CHK, EXTOSC_FORCE), timeout=1000)
        print('  ext-osc forced readback %08x' % rd(EXTOSC_CHK))
    if patch_usbirq:
        print('installing USB-ISR ack stub @%#x' % USB_ACK_STUB)
        for i, w in enumerate(USB_ACK_WORDS):
            cur = rd(USB_ACK_STUB + 4*i)
            if cur != 0:
                print('  ! %#x not zero (%08x); abort' % (USB_ACK_STUB + 4*i, cur)); return 1
            d.ctrl_transfer(0x40, 0, 0, 0, struct.pack('<III', 0x30000000, USB_ACK_STUB + 4*i, w), timeout=1000)
        origi = rd(USB_ISR_EARLY)
        print('usb-isr early-return @%#x orig=%08x' % (USB_ISR_EARLY, origi))
        if origi != 0xE28DD004:
            print('unexpected isr word; abort'); return 1
        d.ctrl_transfer(0x40, 0, 0, 0, struct.pack('<III', 0x30000000, USB_ISR_EARLY, USB_ISR_BR), timeout=1000)
        print('  isr branch readback %08x; stub[0]=%08x' % (rd(USB_ISR_EARLY), rd(USB_ACK_STUB)))
    if patch_norom:
        origr = rd(ROM_SETUP_BL)
        print('rom-setup bl @%#x orig=%08x' % (ROM_SETUP_BL, origr))
        if origr != 0xEBFFDC8E:
            print('unexpected rom-setup word; abort'); return 1
        d.ctrl_transfer(0x40, 0, 0, 0, struct.pack('<III', 0x30000000, ROM_SETUP_BL, NOP), timeout=1000)
        backr = rd(ROM_SETUP_BL)
        print('patched rom-setup bl -> %08x readback %08x' % (NOP, backr))
        if backr != NOP:
            print('patch norom FAIL'); return 1
    if patch_gate:
        orig = rd(GATE_BRANCH)
        print('gate branch @%#x orig=%08x' % (GATE_BRANCH, orig))
        if orig != 0x0AFFFF9B:
            print('unexpected gate-branch word; abort'); return 1
        d.ctrl_transfer(0x40, 0, 0, 0, struct.pack('<III', 0x30000000, GATE_BRANCH, NOP), timeout=1000)
        back = rd(GATE_BRANCH)
        print('patched gate branch -> %08x readback %08x' % (NOP, back))
        if back != NOP:
            print('patch verify FAIL'); return 1
    # exec
    print('exec %#x ...' % ENTRY)
    try:
        print('exec r=%r' % (d.ctrl_transfer(0x40, 0, 0, 0, struct.pack('<III', 0x10000, ENTRY, 0), timeout=1000),))
    except Exception as e:
        print('exec err', type(e).__name__, e)
    try:
        d._ctx.managed_close()
    except Exception:
        pass
    # watch USB
    import usb.core
    be = libusb_package.get_libusb1_backend()
    last = None
    t0 = time.time()
    while time.time() - t0 < watch:
        cur = sorted((x.idVendor, x.idProduct) for x in usb.core.find(find_all=True, backend=be))
        if cur != last:
            print('[%.1fs] USB: %s' % (time.time() - t0, ' '.join('%04x:%04x' % t for t in cur)), flush=True)
            last = cur
        if any(v == 0x4255 and p != 0x0008 for v, p in cur):
            print('>>> 4255 device appeared!')
            break
        time.sleep(0.05)
    return 0


if __name__ == '__main__':
    sys.exit(main())
