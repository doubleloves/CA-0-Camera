#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""盯 USB 设备变化(按 4255 过滤): 方便试"按键插电"组合时看设备枚举成什么 PID.

用法: python -X utf8 -B usb_watch.py [秒数, 默认 40]
说明: 输出里 4255:0008 = BootROM 命令模式(现在用的); 4255:0001 可能是 usbdl/Amba Simple Class;
      看到别的 4255:xxxx 立刻告诉我。
"""
import sys, time
import libusb_package, usb.core

secs = int(sys.argv[1]) if len(sys.argv) > 1 else 40
step = float(sys.argv[2]) if len(sys.argv) > 2 else 0.05
be = libusb_package.get_libusb1_backend()
last = None
t0 = time.time()
while time.time() - t0 < secs:
    cur = sorted((x.idVendor, x.idProduct) for x in usb.core.find(find_all=True, backend=be))
    if cur != last:
        s = ' '.join('%04x:%04x' % t for t in cur)
        hit = ['%04x' % p for v, p in cur if v == 0x4255]
        print('[%4.1fs] %s   | 4255: %s' % (time.time() - t0, s, hit if hit else '-'), flush=True)
        last = cur
    time.sleep(step)
print('done')
