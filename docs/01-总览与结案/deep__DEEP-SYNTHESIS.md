# J501／A7LS 深度反编译总汇：所有未闭合点的原字级结论

对象：REF `analysis/j501_parts/A7LS-Firmware.bin`（48,369,664 B，SHA-256 `a83df5f9...268dad`）与 251 对照版（`A7LS-Firmware-251 (1).zip` 内 47,204,352 B，`b41fb92b...a1374`）。全程只读原片与离线反汇编；未运行、加载、仿真、挂载、访问设备或生成镜像。

六份专项报告：[D1 ISP/DSP](</analysis/unattended/deep/D1-isp-dsp-disasm.md>)、[D2 显示/GUI](</analysis/unattended/deep/D2-display-gui.md>)、[D3 启动链](</analysis/unattended/deep/D3-boot-chain.md>)、[D4 OTA 交接](</analysis/unattended/deep/D4-ota-handoff.md>)、[D5 运行态槽](</analysis/unattended/deep/D5-runtime-slots.md>)、[D6 全片覆盖](</analysis/unattended/deep/D6-bytecoverage-audit.md>)。

## 0｜总判定

**所有能用静态字节回答的问题，现在都追到了原字；剩下的全部是"必须板上回读或原厂资料"才能闭合的项。** 其中与你目标最相关的两条已经明确：ISP/DSP 像素管线是**独立 iDSP/ORC 微码域**，不是可反编译改写的 ARM 代码；本地屏幕 GUI 虽有 A7LS 显示输出底层，但**没有 Linux framebuffer/fbcon/DRM 底座与 GUI 栈**。

## 1｜六个核心问题的答案

### 1.1 ISP／DSP 到底能不能反编译改算法（[D1](</analysis/unattended/deep/D1-isp-dsp-disasm.md>)）

- **ARM 侧控制与校准可以反编译**：所有 ISP/DSP/BLC/FPN/AWB 线索都落在槽 5（PRK `0xad000`，载荷 `0xad100..0x7d5104`）；`DSP_LOG` 2,312 条连续串在 `0x16f9ec..0x18f890`。已逐字节核对 96 处引用，反汇编了 `0x23b306`、`0x1646a8..0x164846`（BLC 计算）、`0x164848..0x164874` 等核心块。
- **像素处理不在 ARM**：在独立 **iDSP/ORC 微码域**，通过邮箱 `mbx_id0/1/ext`、`write_idsp_smem2imem` 通信，外载 `orccode.bin` / `orcme.bin` 镜像；槽 10 是 iDSP/ORC ucode 调试串与数据域。Capstone **不能**反汇编槽 10 与 `DSP_LOG` 串池。
- **参数表**：定位 20×48 B 校准站点描述符表 `0x589158..0x589518`（名称/RAM 地址/3 指针/使能/ID/大小/版本日期，251 版同构）；**实际 IQ／校准数据本体在 NAND 的 `pref`/`calib`，不在固件映像里**；未发现 gamma/demosaic 数值 LUT。
- **三档结论**：① ARM 侧定位与反汇编已证可行；② 等长补丁需重算 PRK/UBIFS CRC，但改不到 IQ 本体；③ **自研完整 ISP 算法不可行**——缺微码 ISA、ORC 镜像、工具链与 sensor/时序契约。

### 1.2 本地屏幕 GUI 有没有底座（[D2](</analysis/unattended/deep/D2-display-gui.md>)）

- **底层有**：槽 5 SDK/Bootloader 含 `vout`/`hdmi`/`lcd` 驱动与 HAL 注册表、HDMI 寄存器 `0xf0013008/0xf001300c` 诊断；槽 6 内核有 `CONFIG_AMBARELLA_VOUT=y`、`ambfb.c`/`ambarella-fb`、VOUT 时钟与 HDMI/LCD GPIO 配置。
- **标准显示栈没有**：`# CONFIG_FB is not set`、`CONFIG_DUMMY_CONSOLE=y`，`fbcon`/`register_framebuffer`/`/dev/fb` 内核串 0 命中；`modules.builtin` 完整 77 行中 fb/con/vout/hdmi/lcd 模块 0 项；UBIFS 405 文件无 GUI 栈或图形库。`/dev/fb0` 仅 2 处，属 `bandwidth-arm` 与 busybox `fbset`。
- **判定**：现有固件+资料下**本地 GUI 不可直接落地**，缺板级原理图/屏时序、`ambfb` 用户态 ABI 与驱动源码、运行态设备节点证据。251 版交叉一致。

### 1.3 启动链断在哪（[D3](</analysis/unattended/deep/D3-boot-chain.md>)）

- 三段向量/启动台逐字节解出：`F+0x1900` 复位 `0xc0000040`（`F+0x1940`）；`F+0xad100` 复位 `0xc04b5e24`（`F+0x462f24`）；`F+0x7d5900` 实为 Linux 2.6.38 `stext→__create_page_tables→__enable_mmu→__mmap_switched`。
- **`0x7d5a14 mov pc,r3` 已闭合**：`r3 = sp = 0x800081a0` ← `F+0x7d5934`，按 `VA 0x80000000→PA 0xcd600000` 映射对应 `F+0x7d5aa0` 的 `__mmap_switched`，字节完全吻合；`F+0x7d5930 mov pc,sp` 旁证。
- **仍断**：芯片掩膜 BootROM＋物理 PTB、跨段静态跳转边（BOSS `0x466684 blx r3` 为运行期指针）、运行期 r1/r2 启动参数（ATAG 仅构造器与静态模板）；无 DTB/FDT。251 交叉验证结构一致，差异仅 14/10/7 字节。**不能证明"上电→内核启动"完整链。**

### 1.4 OTA 下载到烧录怎么交接（[D4](</analysis/unattended/deep/D4-ota-handoff.md>)）

- `122c70`/`122d2e` 传给 `25649c` 的路径是 `F_122be8`/`F_122d0e` 的入口 `r0`，非全局槽；`0xc05ce270` 按规则 B 映射 `F+0x57b370 = "A7LS-Firmware.bin"`，与 `D:\OTA_A7LS-Firmware.bin → D:\A7LS-Firmware.bin` 改名链（`128f58`/`141cdc`）和 `/tmp/fuse_d ↔ D:\` 映射闭合。
- 重启命令已证三条：`25048e` 硬件复位（`10ae26` CLI `reboot`、`14d28a` enforce）、`32071a(3,1)`（`14d634`、`16a2c0`）；`fwup` 本身不发 reboot。
- `15d9ac` 仅 `d83f0` 头检查，与 `122ca6/122d4e` 平行无调用边；`1b370c → 334e8a → 122be8` 有边但 `r0` 来自回调槽 `[0xc0de9de0+0x20]`。
- **仍断**：改名后路径如何传入 `122be8/122d0e` 的 `r0`；`[0xc0fef4a4+4]=1` 无静态写 1；复位原因与 PTB 分支。需板上只读回读 PTB、`0xf1170040+0x38`、全局槽与串口日志。

### 1.5 运行态全局槽与版本字段（[D5](</analysis/unattended/deep/D5-runtime-slots.md>)）

- REF 穷举 **252 个不同 `0xc0db*` VA、2,602 条字面量加载**；251 有 87 个、456 条。两版升级运行态全局块主基址由 `0xc0db0000` 平移至 `0xc0da8000`（**−0x8000**），函数指针子块净 −0x8800；结构体偏移与引用序列固定。
- `0xc0db2258`（20 字类型表）、`0xc0db23b0`（NAND 几何 `memset 0xe8`、`+0x34×+0x3c`）、`0xc0db2498/256c/2570/25f0` 的字段与算法由原字闭合；`F+0x11e7a6`/`F+0xa954a` 各 32 条 `str` 给出函数指针槽静态初值。
- **`0x9b4`=`0x18→0x10`、`0x9bc`=`0x03→0x02`** 恒满足 `+0xb4 = 8×(+0xbc)`，两版与 BIOS 均无静态读取者，**不能认定为 PRK 槽数 10→8**，字段名须板上回读。

### 1.6 全片字节覆盖与盲区（[D6](</analysis/unattended/deep/D6-bytecoverage-audit.md>)）

- **槽 9 ROMFS 逐字节闭合**：头 2,048 B + 137×128 B 表 + 896 B 对齐 + 137 项文件 6,547,943 B + 177,689 B 尾填 = 6,746,112 B（`0x66f000`），零重叠；数据基 **`0xbd7900`**（纠正 T4 §1.3 的 `0xbd9300`）；条目 `+0x7c` 恒为 `0x2387ab76` 常量标签，非逐文件 CRC。属 Ambarella SDK（`a7lsdk_camera`/BOSS/ambsh）资源卷，非 Linux rootfs。
- **内核区**：REF 仅两处 gzip——槽 4 `0x36100` → 819,200 B Persistent BIOS，槽 6 `0xad8ecc` → 34,351 B kconfig；槽 6 主体为未压缩 ARM Linux Image（`0x7d5900` stext、2.6.38.8 banner、`ZRELADDR=0xcd608000`），无 zImage/uImage/DTB。
- **全片核算**：REF/251 逐字节无未计空档、无重叠，CRC 10/10 与 8/8 全对。251 尾部 `0x2d04000` 另有 28 B PRK 式记录（magic `0xa324eb90`、CRC `0xefb5af2e`、1,024 B 零载荷）。

## 2｜本轮纠正的前期误判（以原字为准）

| 前期说法 | 本轮原字结论 |
|---|---|
| `COMPARE-251`/`REWRITE-PLAN`：「`0x900` 起是文件头双目录表副本」 | `F+0x900..0x1044` 实为 Ambarella 寄存器初始化代码（D3、D6）；双目录表只在 `0x0..0xac`，勿再按"副本"同步改写 |
| `T4 §1.3`：ROMFS 数据基 `0xbd9300`、末项越界 0x1400 B | 数据基 `0xbd7900`，137 项总长精确闭合、末项不越界（D6） |
| 旧推测：`0x9b4`/`0x9bc` 是 PRK 槽数 10→8 | 仅满足 `+0xb4=8×+0xbc` 的倍数关系，无静态读取者，字段名未证（D5） |

## 3｜最终剩余盲区（静态已到头，必须外部证据）

1. ISP/DSP 微码 ISA、ORC 镜像与 IQ 本体（在 NAND `pref`/`calib`，需原厂 SDK 与板上回读）。
2. 板级显示输出：原理图、屏时序、`ambfb` 用户态 ABI、运行态 `/dev/fb*` 是否存在。
3. 芯片掩膜 BootROM 与物理 PTB、跨段跳转与运行期 r1/r2 启动参数。
4. OTA 改名后路径传入 `122be8/122d0e` 的交接、`[0xc0fef4a4+4]` 与复位原因分支。
5. `0xac..0x100`、slot0/2/3/7 内部、BIOS 与 BOSS 除升级主流程外的代码、槽 10 三段子映像、ROMFS 137 项内容格式、UBI 空白 LEB 与卷 1 几何差异、251 尾记录（详见 D6 §4 共 12 项）。
6. 运行态 RAM 中 `0xc0db*` 全局槽实际值。

**边界**：以上均为离线静态结论，不构成刷写、挂载或恢复依据；不运行固件、不接触设备、不生成可刷写镜像。
