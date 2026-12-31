# CA-0 Camera

> 360 行车记录仪 **J501**（Ambarella **A7LS** / SK hynix **H27U1G8F2B** 128 MiB NAND）的固件逆向分析文档与 USB 底层工具集。
> 目标是：**在这台记录仪上读写闪存、理解它的固件与升级流程，最终能够安全地修改固件**。

> **接手 / 恢复工作请先读 [`HANDOFF.md`](HANDOFF.md)**（交接文档：现状、写保护根因与写 flash 配方、设备/环境、下一步）。

---

## 一句话看懂

这台机器原来**擦不掉、写不进 NAND**：任何擦除/编程命令都返回“成功”，但内容一个字节都不变。
经实机排查，根因是 **NAND 的写保护脚（WP#）被错误地接在了 GPIO 输出低电平上**（软件初始化把引脚的所有权从“FIO 复用功能”抢给了“普通 GPIO 输出”）。
把该引脚交回给 **FIO 的 NAND_WP# 复用功能**，并把寄存器 `FLASH_CTR` 的 `NAND_CTR_WP`（bit9）清零之后：

- **编程成功**：写入 `A5 A5 00 00 …` → 读回 `A5A50000 A5A50001 …`
- **擦除成功**：擦除后读回 `FF FF …`
- 此时状态寄存器 `SR = 0xE0`（bit7=1 = Not Protected）

> 白话详解见 [`docs/02-硬件USB与写保护/写保护问题-白话结案.md`](docs/02-硬件USB与写保护/写保护问题-白话结案.md)；
> 完整操作日志见 [`docs/02-硬件USB与写保护/HANDOFF-USB.md`](docs/02-硬件USB与写保护/HANDOFF-USB.md)（§7.11 为最终配方）。

---

## 设备档案

| 项目 | 内容 |
|---|---|
| 型号 | 360 行车记录仪 J501 |
| 主控 | Ambarella A7LS（ARMv6 / ARM11，ARM/A32 代码） |
| NAND | SK hynix H27U1G8F2BTR-BC，128 MiB（2 KB 页 × 64 页 × 1024 块），TSOP-48 |
| 芯片 ID | READID = `0xADF1001D`（ADh / F1h / 00h / 1Dh，与手册完全一致） |
| 固件 | 板上 2015-11/12 版；参考样本 `A7LS-Firmware.bin` 48,369,664 B；官方 251 包（2015-08）为同系列较旧版本 |
| 分区 | 0x0000 起 12 槽目录表，10 个有效槽（槽 5 = 升级程序，槽 6 = 内核，槽 11 = UBI） |

---

## 本阶段打通了什么

1. **USB 通道**：`BootROM (4255:0008)` → `a7l.bin`（BLD）→ `usbdl (4255:0001)`，自动恢复链一键跑通（[`tools/directusb/a7l_ddr_init.py`](tools/directusb/a7l_ddr_init.py)、[`tools/directusb/bld_run.py`](tools/directusb/bld_run.py)）。
2. **读写通道**：usbdl simple 协议（cmd0/1/2/3）实现**任意 DDR 内存读写、跳转执行、全片 flash 读取**；`payload_*.bin` 注入后在设备上跑并自动回到 usbdl（[`tools/directusb/usbdl_simple.py`](tools/directusb/usbdl_simple.py)、[`tools/directusb/run_out.py`](tools/directusb/run_out.py)）。
3. **静态分析**：容器/槽表/PRK 头 CRC、UBI/UBIFS 全树（405 文件）、升级包字段契约、升级主流程指令级反汇编（见 `docs/03`、`docs/04` 及历史轮次）。
4. **写保护根因 + 打通 NAND 擦/写**（本阶段最核心成果，见上）。

### 正确写 flash 的 4 步（实测）

```text
1) 在 payload 里调 0xc00008cc(0x27)     ; 把 pin39 交回 FIO NAND_WP# 复用功能（AFSEL|=bit, MASK&=~bit）
2) 保持 FLASH_CTR(0x60001120) 的 bit9 (NAND_CTR_WP) = 0
3) 调 BLD 函数：擦 0xc0013a88(block) / 编程 0xc0013f5c(block,page,cnt,buf)
                / 读 0xc0014c84(buf,off,len) / 高层编程 0xc0006030(buf,len,start_blk,cnt,cb,0)
4) 恢复保护：0xc0000a8c(0x27) + 0xc0000c1c(0x27)（把 pin39 改回 GPIO 输出低）
```

> 关键坑：**不要**在擦写前调用 `0xc0000a8c(0x27)`（那是把 pin39 配成 GPIO 输出，会把 FIO 的 WP 信号断开并拉低 WP#）。厂商 BLD/内核的 `gpio_set(0x27)` 流程正是之前一直擦不动的原因。

---

## 目录结构

```text
CA-0-Camera/
├── README.md                          ← 本文件（白话总览）
├── docs/                              ← 精选文档（约 50 篇）
│   ├── 01-总览与结案/                 项目交接、FINAL-SYNTHESIS、FINAL-CLOSURE、deep/E1-F3 等
│   ├── 02-硬件USB与写保护/             ★ 本阶段核心：HANDOFF-USB、SUB_A..G、写保护结案白话版、写入能力验证与 ca0tool 软件说明
│   ├── 03-升级包OTA与回写/             COMPARE-251-vs-REF、T1/T4/T5/T6、rewrite65-67、REPORT-29
│   ├── 04-固件结构容器与文件系统/       T2/T3/T7/T8、FUNCTION-INVENTORY、REWRITE-PLAN
│   ├── 05-功能与交互研究/              FUNCTION-ARCHITECTURE.svg
│   ├── 06-历史阶段文档总汇.md           ★ 原 WAIST/rewrite/static/par/goal/其它 共 415 篇合并成的一篇
│   └── _归类清单.json                  文件 → 原工作区相对路径 对应表
├── firmware/                          ← 固件与实机 dump（见 firmware/README.md）
│   ├── A7LS-Firmware-251.zip          官方升级包（2015-08）
│   ├── A7LS-Firmware-688.bin          参考固件样本（48,369,664 B）
│   ├── j501_parts/                    kconfig / bootargs / ROM 切片 / PRK BIOS
│   ├── nand_dumps/                    全片逻辑读 full_00..31、slot6 内核、slot11 UBI、cmd/probe
│   └── ubifs_extracted/               UBIFS 离线重建的文件证据（etc/、usr/ 等）
├── code/                              ← 反汇编与寄存器级代码记录
│   ├── a7l_annotated_disasm.txt       a7l.bin（BLD）34,251 条带字面量注释的反汇编
│   ├── amboot_2016_annotated_disasm.txt  2016 版 amboot 对照反汇编
│   ├── kernel_fio_disasm.txt / ...2.txt   内核 NAND/FIO 驱动反汇编
│   └── amboot_2016.bin                2016 PRK#1 对照样本
└── tools/
    ├── ca0tool.py                      ★ 主机端 NAND 读写工具：status / read / write /
    │                                     writeimg / verifyimg / flashimg / backup / erase / badblocks
    ├── verify_firmware.py              只读回归校验器（REF/251 两版 ALL PASS）
    └── directusb/                      USB 通道 + payload 生成/注入/扫描 全部脚本与 payload 小文件
```

---

## 怎么用（工具）

环境：Windows + Python 3（pyusb）+ 设备拆机进 USB BootROM（按住按键插 USB，枚举 `4255:0008`）；`4255:0001` 用 Zadig 绑 WinUSB。

```bash
cd tools/directusb

# 1) 进 usbdl
python -X utf8 -B a7l_ddr_init.py init
python -X utf8 -B bld_run.py --patch-usb-irq --patch-mode --patch-gate --load-hal --watch 15

# 2) 跑一个现成 payload（例：写保护验证 wp7）→ 读结果
python -X utf8 -B run_out.py payload_wp7.bin 12

# 3) 需要坏块/取数前先做 init_nand（脚本里调 u.init_nand()）
# 4) 逐针扫描 GPIO（掉线即停）：
python -X utf8 -B scan_gpio.py 0 128
```

写新 payload 的约定（踩过的坑）：

- payload 载入 `0xc0100000`，**输出缓冲区放 `0xc0110000`**（不要放 `0xc0100000..0xc0100800`，会被自己覆盖）。
- 动作完成后按 `HANDOFF-USB.md §6` 的 `reinit3` 配方回 usbdl（`0xc000418c → 0xc00010c4(0xc) → [0xc0033c48]=1 → 0xc0003cdc → [0xc0033c18]=0 → b 0xc00049d8`）。
- usbdl 只能读 DDR 地址，读外设地址会卡死设备（需重插电）。
- 等硬件中断的循环务必**加超时**（BLD 里的等待是无超时的死循环，容易把设备挂死）。

---

## 说明与边界

- 本仓库**已包含**作者手头的固件镜像、实机 dump、反汇编与寄存器级代码记录（见 `firmware/`、`code/`）。均为自有设备研究/维护用途；固件与镜像版权归原厂所有，仅供个人研究与修复参考，请勿商用或二次分发。
- 历史阶段文档（原 415 篇分轮报告）已合并为 [`docs/06-历史阶段文档总汇.md`](docs/06-历史阶段文档总汇.md) 一篇，避免重复上传；其中早期结论（如 UBI 卷号、UBIFS 布局）已被后续轮次纠正，以 `01-总览与结案` 的 FINAL-SYNTHESIS / FINAL-CLOSURE 为准。
- 所有实机操作均为作者自有设备上的研究/维护用途；照做有变砖风险，请自行评估。
