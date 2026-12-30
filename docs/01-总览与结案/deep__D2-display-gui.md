# D2：本地显示输出（HDMI／vout／framebuffer）与 GUI 可行性反编译核查

**对象**：`D:/360行车记录仪/analysis/j501_parts/A7LS-Firmware.bin`，48,369,664 B（`0x2e21000`），SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`（本次实算复核）。
**对照版**：`A7LS-Firmware-251 (1).zip` 内 `A7LS-Firmware.bin`，47,204,352 B，SHA-256 `b41fb92bc2a11fa3e3a17293f545077ed830040e52abe1f7e1596ad1d79a1374`。
**方法**：只读原片字节、离线 Capstone 5.0.7 A32/Thumb 反汇编、gzip/UBIFS 线格式离线重建；**未运行、加载、仿真任何固件或 ARM 指令（含未执行提取出的 ELF），未挂载、访问设备、刷写或生成镜像，未修改任何既有文件**。所有 `F+` 为原片文件偏移，`VA` 为条件地址模型推导值。输出仅本文件。

---

## 0｜判定速览（已证／条件／未证）

| 结论 | 级别 | 核心依据 |
|---|---|---|
| 固件内**存在完整的 Ambarella A7LS 显示输出底座**：Bootloader/SDK 侧 `vout`/`hdmi`/`lcd` 驱动、HAL 时钟 API、HDMI 寄存器位诊断与 OSD 资源；Linux 内核侧 `CONFIG_AMBARELLA_VOUT=y`、`ambarella-fb` 平台驱动、VOUT 时钟初始化、HDMI extpower/LCD GPIO 板级配置 | **已证（字节＋反汇编）** | §2–§4 |
| Linux 内核**未编译标准 fbdev／fbcon／DRM**（`# CONFIG_FB is not set`、`# CONFIG_DRM is not set`、`CONFIG_DUMMY_CONSOLE=y`；全片 `fbcon`/`framebuffer`/`register_framebuffer`/`/dev/fb` 内核串 0 命中）。`/dev/fb0` 全片仅 2 处，全在 UBIFS 用户态工具 `/usr/bin/bandwidth-arm` 与 `/bin/busybox`（fbset）中，**不证明内核创建了 `/dev/fb0`** | **已证（否定标准 framebuffer 底座）** | §2、§4.1、§4.3、§5 |
| UBIFS 405 文件（20,059,407 B）中 `framebuffer/hdmi/vout/osd/DirectFB` 均 0 命中；无任何 GUI 库（Qt/GTK/DirectFB/SDL/freetype 均无），`/lib/modules/2.6.38.8/modules.builtin` 77 行内建模块中 fb/con/vout/hdmi/lcd 相关 **0 项** | **已证（0 命中）** | §5、§6.1 |
| 现有硬件资料＋固件**不足以直接实现设备本地屏幕 GUI**：缺板级原理图与屏时序、HDMI/LCD 驱动源码与 `ambfb`/VOUT 用户态 ABI、可验证的 `/dev/fb0` 或等效显示节点是否真被创建、输入设备绑定 | **已证（缺口）** | §6 |
| 反编译可推进的上限：定位显示驱动/寄存器地址/时钟常量/字符串表/内核导出符号与板级配置参数，构造静态“显示能力清单”；**不能**在无硬件与源码条件下凭空生成可用 GUI 栈或确认屏幕上电点亮 | **已证（边界）** | §6.3 |

> **一句话**：这块板子的固件**有 HDMI/vout/LCD 显示输出的底层驱动与硬件访问证据**（主要是 Ambarella SDK/Bootloader 侧及内核 VOUT 板级支持），但**没有 Linux 标准 framebuffer 控制台底座，也没有任何用户态 GUI 栈**；在“当前固件＋现有资料”下做本地 GUI 不可直接落地，必须先补齐硬件资料与驱动/ABI 证据。

---

## 1｜槽位与地址映射口径（避免与既有报告编号混淆）

`0x0000..0x002c` 为 12×u32 PRK 头偏移表 `A[i]`，`0x0080..0x00b0` 为 12×u32 载荷末端表 `B[i]`（T4 写 `0xac` 为 44 B 笔误，实际 12 项需至 `0xb0`）。10 个有效槽的 CRC32 全部自洽。本任务语境的「槽9 0xbd7800、槽6 0x7d5800」采用 `COMPARE-251-vs-REF.md` 的 **0 基目录表索引**；T4 使用 **1 基 PRK 编号**。对照如下：

| 目录索引 i（本报告） | PRK 头 h | 载荷 `h+0x100..B[i]` | `+0x10` | T4 编号 | 内容判定 |
|---:|---|---|---:|---:|---|
| 0 | `0x800` | `0x900..0x1100` | `0` | #0 | 总头/参数表 |
| 2 | `0x1800` | `0x1900..0x237a8` | `0xc0000000` | #1 | BST/USB 下载与诊断程序 |
| 3 | `0x23800` | `0x23900..0x359a8` | `0xc00a0000` | #2 | Ambarella HAL 代码＋151 个 `amb_*` API 名池（与槽7 全字节相同） |
| 4 | `0x36000` | `0x36100..0xac9bb` | `0xc0100000` | #3 | gzip BIOS（819,200 B） |
| 5 | `0xad000` | `0xad100..0x7d5104` | `0xc0100000` | #4 | BOSS/SDK 大映像：ATAG 构造＋Ambarella SDK/HAL/DSP/HDMI/vout 驱动与诊断 CLI |
| 6 | `0x7d5800` | `0x7d5900..0xbc4eac` | `0xcd608000` | #5 | **Linux 2.6.38.8 内核**（含 IKCFG 内嵌配置 gzip） |
| 7 | `0xbc5000` | `0xbc5100..0xbd71a8` | `0xc00a0000` | #6 | 与槽3 逐字节相同 |
| 9 | `0xbd7800` | `0xbd7900..0x1246900` | `0` | #7 | **137 项紧凑 ROMFS 资源容器**（`0x89`＋`0x66fc328a`），非 Linux rootfs |
| 10 | `0x1247000` | `0x1247100..0x1660100` | `0xc67fffb0` | #8 | 3 段 CRC 子映像（DSP ucode/媒体解码日志） |
| 11 | `0x1660800` | `0x1660900..0x2e20900` | `0` | #9 | UBI/UBIFS：**真正的 Linux rootfs**（405 文件／20,059,407 B） |

**条件地址模型**（仅用于把 PC 相对指令换算成文件偏移，非实机 MMU 证明）：
- 槽5（BOSS/SDK）：`VA = F + 0xc0052f00`（`F+0xad100 → 0xc0100000`），与 T2 规则 B 一致。
- 槽6（Linux 内核）：`VA = F + 0x7f832700`（`F+0x7d5900 → 0x80008000`），由 `__ksymtab` 名指针反推，与 `CONFIG_PAGE_OFFSET=0x80000000` 及内核内 `0x8038xxxx/0x803bxxxx/0x803dxxxx` 指针族吻合；物理装入提示 `ZRELADDR=0xCD608000` 见 IKCFG 配置第 349 行。
- 槽3/7（HAL）：`VA = F + 0xc007c700`（`F+0x23900 → 0xc00a0000`），**条件**。
- UBI 用户态 ELF：`/usr/bin/bandwidth-arm` 与 `/bin/busybox` 均为 `ET_EXEC`，`PT_LOAD` 基址 `0x8000`（`VA = 文件内偏移 + 0x8000`）。

---

## 2｜全片字符串定位与归属（大小写敏感，逐字统计）

| 关键词 | 全片命中 | 槽3 | 槽5 | 槽6 | 槽7 | 槽10 | 槽11 | 备注 |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `hdmi` | **37** | 2 | 22 | 11 | 2 | 0 | 0 | 首 `0x2c0a4`、`0xaf9b4`、`0xb9c84` |
| `vout` | **561** | 6 | 177 | 13 | 6 | 359 | 0 | 首 `0x2b424`、`0xaf920`、`0xb9c7c` |
| `/dev/fb0` | **2** | 0 | 0 | 0 | 0 | 0 | 2 | `0x243ed1c`、`0x2bad4b1`（均在 UBIFS 用户态 ELF） |
| `fb0` | 4 | 0 | 0 | 1(`&ambarella_platform_fb0.lock`) | 0 | 0 | 2 | 另有槽6 `0xb52fc0` |
| `fbcon` / `framebuffer` / `fbmem` / `DirectFB` / `CONFIG_FB` | **0** | 0 | 0 | 0 | 0 | 0 | 0 | 全片 0 命中 |
| `display` | 319 | 0 | 53 | 0 | 0 | 170 | 96 | 槽11 为 `ld.so` 的 `LD_DEBUG=display` 与 glib `g_filename_display_name`，非 GUI |
| `lcd` | 100 | 6 | 37 | 22 | 6 | 27 | 2 | 槽6 22 处为 `ambarella_config.board_lcd_*` 板级 GPIO 参数 |
| `osd` | 299 | 0 | 107 | 0 | 0 | 190 | 0 | 槽10＝DSP 多场景 OSD 日志；槽5＝SDK OSD API |
| `frame buffer`（带空格） | 6 | 0 | 0 | 0 | 0 | 6 | 0 | 槽10 DSP 解码帧缓存（`hdec_fbufs.c`/`RequestFBuf`），**非 Linux fbdev** |

### 2.1 按容器与函数的归属结论

1. **槽3/槽7（HAL 符号名池，非可执行日志）**：`0x2b04c..0x2c0dd` 共 151 个 4 字节对齐的 `amb_*` API 名，含 LCD/VOUT/HDMI 时钟 API：`amb_set_lcd_clock_source` @`0x2b368`、`amb_set_lcd_clock_frequency` @`0x2b384`、`amb_set_vout_clock_source` @`0x2b41c`、`amb_set_vout_clock_frequency` @`0x2b438`、`amb_get_hdmi_clock_frequency` @`0x2c0a4`（首 `hdmi`）、`amb_enable_hdmi_clock_observation` @`0x2c0bc`。**已证**：它们是 Ambarella HAL 导出 API 名池；**未证**：未发现指向这些串的 PC 相对 `ADR`/字面量引用（扫描全片 VA 与槽3 A32 `add/ldr` 均 0 命中），故只能证明“HAL 含 HDMI/vout/LCD 时钟 API”，不能证明运行时调用序列。
2. **槽5（Bootloader/SDK 初始化与诊断，非内核、非 Linux 用户态）**：
   - `0xaf910..0xaf9cc`：**18 组 `(函数指针, 模块名)` 注册表**，含 `vout` @`0xaf920`（配对 `0xc0107979 → F+0xb4a79`）、`hdmi` @`0xaf9b4`（配对 `0xc010d28d → F+0xba38d`），另有 `sensor/adc/gpio/pwm/uart/ddr/sr` 等；由 `F+0xaf870` 循环调用 `F+0xae2cc` 分配 16 B 链表节点注册。属 **SDK/HAL 初始化**。
   - `0xb4ca8..0xb4d28`：`t vout` 诊断 CLI 参数与帮助串（`Vout (TV) CHAN%d Frequency: %d`、`Vout (LCD) CHAN%d Frequency: %d`、`set_clk/lcd/shutdown/config_dev/flip`、`Usage: t vout lcd ...` @`0x51453c` 由 `F+0xb4c58` 加载）；属 **Bootloader/SDK 诊断命令**。
   - `0xb9c7c..0xb9d7c`：`vout` @`0xb9c7c`、`hdmi` @`0xb9c84`、`HDMI clock gate is disable\r\n` @`0xb9c94`、`HDMI operation is disable\r\n` @`0xb9cb4`、`HDMI clock gate is disable`、`H_total/H_active/H_sync...` 等寄存器转储提示；由 `F+0xb9b80..0xb9bcc` 直接引用，读取 MMIO 常量 `0xf001300c`/`0xf0013008` 并测 bit31/bit30；属 **SDK 硬件寄存器诊断**。
   - `0x3be17c "hdmi_drv_init_amb : cannot create mutex"`、`0x3bc510 "hdmi cable Error code = 0x%x"`、`0x40545c "hdmi unknown mode"`、`0x405474 "lcd unknown mode"`、`0x3bfee4 "Enter app_lcd_register_ili9342c"`：HDMI/LCD 驱动初始化与错误路径；`0x502947`、`0x5094c7`、`0x51e3ef`、`0x51e45f` 等为编译期 `__FILE__` 路径 `Z:\media\CarDv\...\build\a7lsdk_camera\peripheral\...\src\peripheral\vout\{hdmi_drv.c,hdmi_drv_amb.c,hdmi_edid.c,hdmi_drv_amb_tx.c,dvout_drv.c}`，证明 **HDMI/vout 驱动源码被编入槽5 SDK**。
3. **槽6（Linux 内核驱动与板级配置，非内核启动日志）**：
   - `0xad4dc0/0xad4df4/0xad4e28`：`ambarella_config.board_hdmi_extpower_{active_delay,active_level,gpio_id}`；`0xad5188..0xad520b`：`board_vin_hdmi_hpd_*`；`0xad559f..0xad584b`：`board_lcd_{spi_cs_id,spi_bus_id,backlight_*,reset_*,power_*,irq_*}`（22 处 `lcd`）。板级参数表项见 `0xb99c40..0xb99c9c`（16 B/项，含 `0x803074c0 → 0xad4dc0`）。
   - `0xb52708/0xb52730/0xb52758/0xb52780/0xb5279c`：`amb_set_vout_clock_frequency() failed`、`amb_set_lcd_clock_frequency() failed`、`rct_set_vout_clk_src() failed`、`amb_set_vout_clock_source() failed` 等内核时钟初始化错误串。
   - `0xb52f70..0xb53050`：`&ambarella_platform_fb0.lock`、`&ambarella_platform_fb1.lock`、`ambfb`、`arch/arm/plat-ambarella/misc/ambfb.c`、`ambarella-fb`、`Ambarella FB` @`0xba4144`/`0xba4684`；`0xb89961..0xb89a5c`：`rct_set_hdmi_clk_src`、`rct_set_vout2_*`、`rct_set_vout_*` 等内核导出符号名；`0xb89dcb/0xb89de5`：`ambarella_fb_set_iav_info`、`ambarella_fb_get_platform_info`；`0xad3ab0`：`ambarella_fb_update_info`；`0xb92894..0xb928c0`：`fb_notifier_call_chain`/`fb_unregister_client`/`fb_register_client`；`0xba1c48 "ambhdmi ddc"`（I2C DDC 适配器名）；`0xb52191 "HDMI:\t\t%s\n"`、`0xb521fd "VOUT:\t\t%u Hz\n\tVOUT2:\t\t%u Hz\n"`（时钟转储格式串）。
4. **槽10（DSP ucode/媒体解码日志，非 framebuffer）**：`0x15a60f1 "MULTISCENE_DISPLAY_ADV:: freeze TV output, the last frame buffer is invalid"`、`0x15b143c "InitFBuffers: No enough frame buffer size"`（源码路径 `/ucode/cc/ccliug/orccode/hdec_fbufs.c`）、`POSTP_PAINT_BUFFER` 等 6 处 `frame buffer` 与 359 处 `vout` 均属 DSP 视频帧缓冲/多场景 OSD 处理日志，与 Linux `/dev/fb0` 无关。
5. **槽9 ROMFS（资源，非驱动）**：137 项清单中 `hdmi/vout/lcd/osd/fb/display` 名称 **0 命中**；存在 `bitmaps.bin`、`strings.bin`、`cour.ttf`、`logo.y/uv/a`、`logo.jpg`、`app_logo.jpg`、`bkg_black.jpg`、`bkg_time_set.jpg`、`pcba_logo.jpg` 等 **Ambarella SDK OSD/开机 Logo/字体位图资源**. 载荷内同样 0 命中显示驱动名。
6. **槽11 UBIFS（用户态工具，非显示底座）**：`/dev/fb0` 仅 2 处：
   - `F+0x243ed1c` → `/usr/bin/bandwidth-arm`（ino 268，data 节点 `0x243dd60` block 5，文件内偏移 `0x5f8c`，相邻 `/dev/fb/0` @`0x243ed25`）；
   - `F+0x2bad4b1` → `/bin/busybox`（ino 791，data 节点 `0x2bad340` block 206，文件内偏移 `0xce141`，相邻 `FBIOPUTCMAP` @`0xce135`、`FBIOGET_VSCREENINFO` @`0xce168`，busybox `fbset` applet）。

---

## 3｜引用显示字符串的 ARM 核心块（原字节＋指令）

### 3.1 槽5：HAL 模块注册表 `F+0xaf870..0xaf908`（VA `0xc0102770`，Thumb）

`0xaf874` 空指针门控后，循环 18 次把 `ldr r1,[pc,#...]`（表内函数指针）与 `adr r0`（模块名）交给 `bl #0xc01011cc`（`F+0xae2cc`）。关键三行（含 `vout` 与 `hdmi`）：

```
0af880  26 49        ldr r1, [pc, #0x98]   ; F+0xaf910 = 0xc010b7a9 -> F+0xb88a9 ("sensor" 配对)
0af882  27 a0        adr r0, #0x9c         ; -> F+0xaf91c "sensor"
0af884  fe f7 22 fd  bl #0xc01011cc        ; F+0xae2cc
...
0af8f0  2f 49        ldr r1, [pc, #0xbc]   ; F+0xaf9b0 = 0xc010d28d -> F+0xba38d ("hdmi" 配对)
0af8f2  30 a0        adr r0, #0xc0         ; -> F+0xaf9b4 "hdmi"
0af8f4  fe f7 ea fc  bl #0xc01011cc
0af8f8  30 49        ldr r1, [pc, #0xc0]   ; F+0xaf9bc = 0xc01f4a21 ("ddr" 配对)
0af8fa  31 a0        adr r0, #0xc4         ; -> F+0xaf9c8 "sr"
0af8fc  fe f7 e6 fc  bl #0xc01011cc
0af908  10 bd        pop {r4, pc}
```
`vout` 对应 `F+0xaf880..0xaf884` 的下一组：`27 a0 adr r0,#0x9c → F+0xaf920 "vout"`，函数指针 `0xc0107979 → F+0xb4a79`。
被调 `F+0xae2cc`（VA `0xc01011cc`）：
```
0ae2cc  f3 b5           push {r0, r1, r4, r5, r6, r7, lr}
0ae2d0  0c 46           mov r4, r1            ; r4=函数指针
0ae2d4  83 4e           ldr r6, [pc, #0x20c]  ; 链表头全局
0ae2f8  10 21           movs r1, #0x10        ; 16 B 节点
0ae2fa  01 20           movs r0, #1
0ae2fe  9f f1 a3 f8     bl #0xc02a0348        ; 分配节点
0ae30a  07 60           str r7, [r0]          ; 写入链表/名字串指针
```
**判定**：Bootloader/SDK 的 HAL 模块初始化代码，不是内核 probe，也不是 Linux 用户态。

### 3.2 槽5：`t vout` 诊断 CLI `F+0xb4b80..0xb4c80`（VA `0xc0107a80`，Thumb）

```
0b4b80  60 68           ldr r0, [r4, #4]
0b4b82  5b a1           adr r1, #0x16c        ; -> F+0xb4cf0 "set_clk"
0b4b84  98 f1 68 ed     blx #0xc02a0558       ; strcmp
0b4b88  00 28           cmp r0, #0
0b4b8a  2d d1           bne #0xc0107ae8
...
0b4bb6  34 4b           ldr r3, [pc, #0xd0]   ; 栈帧常量
0b4bb8  3b a1           adr r1, #0xec         ; -> F+0xb4ca8 "Vout (TV) CHAN%d Frequency: %d \n"
0b4bc4  9d f1 30 fa     bl #0xc02a4f28        ; printf 族输出
...
0b4bd6  3d a1           adr r1, #0xf4         ; -> F+0xb4ccc "Vout (LCD) CHAN%d Frequency: %d \n"
0b4be2  9d f1 21 fa     bl #0xc02a4f28
0b4be8  60 68           ldr r0, [r4, #4]
0b4bea  43 a1           adr r1, #0x10c        ; -> F+0xb4cf8 "lcd"
0b4bf6  41 a1           adr r1, #0x104        ; -> F+0xb4cfc "shutdown"
0b4c10  3e a1           adr r1, #0xf8         ; -> F+0xb4d0c "config_dev"
0b4c36  38 a1           adr r1, #0xe0         ; -> F+0xb4d18 "flip"
0b4c58  31 49           ldr r1, [pc, #0xc4]   ; F+0xb4d20 = 0xc056743c -> F+0x51453c "Usage: t vout lcd ..."
0b4c5e  9d f1 e3 f9     bl #0xc02a4f28        ; 打印用法
```
**判定**：Ambarella SDK 内置 `t vout` 测试/诊断 CLI（含 TV/LCD 两路频率打印），属 Bootloader/SDK 初始化诊断，非 Linux 用户程序。

### 3.3 槽5：HDMI clock gate / operation 寄存器诊断 `F+0xb9b80..0xb9bcc`（VA `0xc010ca80`，Thumb）

```
0b9b84  a0 68           ldr r0, [r4, #8]
0b9b86  3d a1           adr r1, #0xf4         ; -> F+0xb9c7c "vout"
0b9b88  93 f1 66 ed     blx #0xc02a0558       ; strcmp
0b9b98  a0 68           ldr r0, [r4, #8]
0b9b9a  3a a1           adr r1, #0xe8         ; -> F+0xb9c84 "hdmi"
0b9b9c  93 f1 5c ed     blx #0xc02a0558       ; strcmp
0b9baa  38 48           ldr r0, [pc, #0xe0]   ; F+0xb9c8c = 0xf001300c (MMIO 寄存器地址)
0b9bac  01 a9           add r1, sp, #4
0b9bae  14 f3 ad f8     bl #0xc0420c0c        ; 读 [r0] 存 [r1]（F+0x3cdd0c: ldr r0,[r0]; str r0,[r1]）
0b9bb2  37 48           ldr r0, [pc, #0xdc]   ; F+0xb9c90 = 0xf0013008 (MMIO 寄存器地址)
0b9bb4  69 46           mov r1, sp
0b9bb6  14 f3 a9 f8     bl #0xc0420c0c
0b9bba  01 98           ldr r0, [sp, #4]
0b9bbc  c0 07           lsls r0, r0, #0x1f    ; bit31 = HDMI clock gate
0b9bbe  01 d1           bne #0xc010cac4
0b9bc0  34 a0           adr r0, #0xd0         ; -> F+0xb9c94 "HDMI clock gate is disable\r\n"
0b9bc2  11 e1           b #0xc010cce8
0b9bc4  00 98           ldr r0, [sp]
0b9bc6  80 07           lsls r0, r0, #0x1e    ; bit30 = HDMI operation
0b9bc8  01 d4           bmi #0xc010cace
0b9bca  3a a0           adr r0, #0xe8         ; -> F+0xb9cb4 "HDMI operation is disable\r\n"
```
**判定**：SDK 诊断代码直接访问 `0xf0013008/0xf001300c` 硬件寄存器并判定位域，**已证**存在 HDMI 寄存器级初始化/状态检测逻辑；非内核日志、非用户态。

### 3.4 槽5：`hdmi_drv_init_amb` 互斥锁失败路径 `F+0x3be030..0x3be056`（VA `0xc0410f30`，Thumb）

```
3be030  18 80           strh r0, [r3]
3be032  58 80           strh r0, [r3, #2]
3be034  68 46           mov r0, sp
3be036  8a f7 3d fa     bl #0xc039b3b4        ; 初始化 hdmi_drv 结构体
3be03a  20 ab           add r3, sp, #0x80
3be03c  00 28           cmp r0, #0
3be03e  98 86           strh r0, [r3, #0x34]
3be040  02 dc           bgt #0xc0410f48
3be042  4e a0           adr r0, #0x138        ; -> F+0x3be17c "hdmi_drv_init_amb : cannot create mutex"
3be044  8d f6 ac fa     bl #0xc029e4a0        ; SDK printf 族输出（F+0x24b5a0）
3be048  11 f0 26 f8     bl #0xc0421f98
```
**判定**：HDMI 驱动初始化错误日志（`hdmi_drv_init_amb` 创建 mutex 失败），属 SDK 驱动初始化代码。

### 3.5 槽6：Linux 内核 VOUT 时钟初始化 `F+0x8023b0..0x8023dc`（VA `0x80034ab0`，A32）

```
8023b0  01 20 a0 e1     mov r2, r1
8023b4  10 c3 90 e5     ldr ip, [r0, #0x310]   ; HAL 函数指针表项（amb_set_vout_clock_frequency）
8023b8  00 30 a0 e1     mov r3, r0
8023bc  0c c0 83 e0     add ip, r3, ip
8023c0  04 00 a0 e1     mov r0, r4
8023c4  01 30 a0 e1     mov r3, r1
8023c8  3c ff 2f e1     blx ip                 ; 设置 VOUT 时钟频率
8023cc  00 00 50 e3     cmp r0, #0
8023d0  18 a8 9d 08     ldmeq sp, {r3, r4, fp, sp, pc}
8023d4  04 00 9f e5     ldr r0, [pc, #4]       ; F+0x8023e0 = 0x80384e08 -> F+0xb52708
                                               ; "amb_set_vout_clock_frequency() failed"
8023d8  ea 28 0b eb     bl #0x802fee88         ; 内核日志输出函数（F+0xacc788，printk 族）
8023dc  18 a8 9d e8     ldm sp, {r3, r4, fp, sp, pc}
```
同类内核错误路径：`F+0x8025d0`（`ldr r0,[pc,#0xc] → 0x80384e58 → F+0xb52758 "rct_set_vout_clk_src() failed"`；`bl #0x802fee88`）、`F+0x8026d8`（`→ F+0xb5279c "amb_set_vout_clock_source() failed"`）。
**判定**：**Linux 内核**在早期板级初始化时调用 HAL 设置 VOUT/LCD 时钟；失败时打内核日志。这是内核侧最直接的显示输出初始化证据。

### 3.6 槽6：内核 `ambarella-fb`／HDMI 导出符号与平台设备数据（静态数据表＋引用）

- `F+0xba4b18` 与 `F+0xba4be0`：原字 `44 57 38 80` = `0x80385744 → F+0xb53044 "ambarella-fb"`，各带 `id=1`/`id=0`（`01 00 00 00`），即**两路 `ambarella-fb` 平台设备实例**；对应 `F+0xb52fac "&ambarella_platform_fb0.lock"`、`F+0xb52fcc "&ambarella_platform_fb1.lock"`、`F+0xb53011 "arch/arm/plat-ambarella/misc/ambfb.c"`、`F+0xba4144/0xba4684 "Ambarella FB"`（两组 `fb_info` 风格结构，含调色板数组 `00 80 80 01 ...`）。
- `F+0x7ddfc4`：`ac 56 38 80` = `0x803856ac` → `F+0xb52fac "&ambarella_platform_fb0.lock"`（在内核符号导出表邻域）；`F+0x7ddfcc`：`cc 56 38 80` → `F+0xb52fcc "…fb1.lock"`。
- `F+0xb81da0..0xb81dd8`：成对 `__ksymtab` 记录，如 `5c 48 03 80 | 1d c0 3b 80` = `(0x8003485c, "rct_set_hdmi_clk_src")`、`74 7b 3f 80 | 3f c0 3b 80` = `(rct_rescale_vout2_clk_freq_hz)`、`e4 47 03 80 | 61 c0 3b 80` = `(rct_set_hdmi_clk_src)` 等；`F+0xb0b864`/`F+0xb81f5c` 指向 `F+0xb89dcb "ambarella_fb_set_iav_info"`。
- **关键限定**：尽管存在 `ambfb.c`/`ambarella-fb` 平台驱动及 `fb_register_client`/`fb_notifier_call_chain` 等符号，内核中 **`register_framebuffer`、`fb_info`、`fbcon`、`/dev/fb`、`fb%d`、`FBIO*` 全部 0 命中**，且 IKCFG `# CONFIG_FB is not set`。因此 `ambarella-fb` 是 Ambarella BSP 自有的 VOUT 帧缓冲/iAV 协同驱动，**不是 Linux fbdev 子系统，不能据此推定 `/dev/fb0` 被创建**。

### 3.7 槽11：用户态 `/dev/fb0`（`/usr/bin/bandwidth-arm` 与 `/bin/busybox`）

`/usr/bin/bandwidth-arm`（ino 268，34792 B，SHA-256 `6fce73da...15c481` 与 T7 一致；`ET_EXEC` 基址 `0x8000`）：
```
文件内 0x2e3c  VA 0xae3c  (A32)
2e3c  30 40 2d e9    push {r4, r5, lr}
2e40  02 10 a0 e3    mov r1, #2              ; O_RDWR
2e44  14 d0 4d e2    sub sp, sp, #0x14
2e48  98 01 9f e5    ldr r0, [pc, #0x198]    ; F+0x2fe8 = 0xdf8c -> 文件内 0x5f8c "/dev/fb0"
2e4c  9c f7 ff eb    bl #0x8cc4              ; open64@plt（PLT 经 GOT 0x1015c = open64）
2e50  00 40 50 e2    subs r4, r0, #0
2e54  05 00 00 aa    bge #0xae70
2e58  8c 01 9f e5    ldr r0, [pc, #0x18c]    ; F+0x2fec = 0xdf95 -> "/dev/fb/0" 回退路径
2e5c  02 10 a0 e3    mov r1, #2
2e60  97 f7 ff eb    bl #0x8cc4              ; open64@plt
```
**判定**：**Linux 用户态带宽基准测试工具**，尝试以 `O_RDWR` 打开 `/dev/fb0`（失败则 `/dev/fb/0`），随后 `mmap64/ioctl` 测带宽；它是测试程序，不构成 GUI 栈，也不证明 `/dev/fb0` 实际存在。
`/bin/busybox`（ino 791，937400 B，SHA `7aaf664f...045b1` 与 T7 一致）：`/dev/fb0` @文件内 `0xce141`、VA `0xbe141`，与 `FBIOPUTCMAP` @`0xce135`、`fbset` @`0xcc0a5` 同属 busybox `fbset` applet；A32 字面量引用位于文件内 `0xf874: 00 34 9f e5`（→ `0xfc7c`）与 `0x69234: b4 94 9f e5`（→ `0x696f0`）。**判定**：静态编入 busybox 的通用 Linux 显示工具代码。

---

## 4｜内核区与 ROMFS 深度核查

### 4.1 内核映像头与配置（槽6 `0x7d5900..0xbc4eac`）

- **已证**：全片 `0x016f2818`（ARM zImage magic）与 `0x27051956`（uImage magic）均 **0 命中**。槽6 不是标准 zImage/uImage；`0x7d5900` 为 `e321f0d3 ee109f10 eb00623f`（`msr cpsr_c,#0xd3` 等早期启动台），`F+0x7ef714..0x7ef8f4` 有 4 项最小 cpio（`dev`、`dev/console`、`root`、`TRAILER!!!`），无 `/init`。
- **已证**：`IKCFG_ST` @`0xad8ec4`，gzip 成员 `0xad8ecc..0xadaedd`（8,209 B），解压为 34,351 B `J501-A7LS-688.kconfig`（SHA-256 `81aab550...27875`，与 `analysis/j501_parts/J501-A7LS-688.kconfig` 逐字节一致），`IKCFG_ED\0` @`0xadaedd`；Linux 版本串 `F+0xad1f00` `"Linux version 2.6.38.8 ... #1 PREEMPT Mon Jan 11 01:54:32 PST 2016"`。
- **显示相关配置原字**（行号按该 kconfig）：
  - L388 `CONFIG_AMBARELLA_VOUT=y`（**唯一为 y 的显示输出驱动配置**）
  - L404 `# CONFIG_LCD_AMBARELLA_1P3831 is not set`（具体 LCD 屏驱动未启用）
  - L915/917/919 `CONFIG_VT=y`、`CONFIG_VT_CONSOLE=y`、`CONFIG_HW_CONSOLE=y`，但 L1024 `CONFIG_DUMMY_CONSOLE=y`
  - L1010 `# CONFIG_DRM is not set`、L1012 `# CONFIG_VIDEO_OUTPUT_CONTROL is not set`、L1013 `# CONFIG_FB is not set`、L1014 `# CONFIG_BACKLIGHT_LCD_SUPPORT is not set`、L1019 `# CONFIG_DISPLAY_SUPPORT is not set`
  - L349 `CONFIG_AMBARELLA_ZRELADDR=0xCD608000`、L351 `CONFIG_AMBARELLA_PARAMS_PHYS=0xCD600000`、L352 `CONFIG_AMBARELLA_INITRD_PHYS=0xC0800000`、L472 `CONFIG_PAGE_OFFSET=0x80000000`、L376 `CONFIG_MACH_BOSS=y`、L502 `CONFIG_CMDLINE=""`、L1144 `CONFIG_UBIFS_FS=y`
- **ATAG/DTB**：槽6 `F+0x7f0708` 静态模板仅 `ATAG_CORE`（size 5, `0x54410001`, flags 1, pagesize 0x1000, rootdev 0xff）+ `ATAG_MEM`（size 4, `0x54410002`, 0x01000000=16 MiB, start `0xcd600000`）+ `ATAG_NONE`，**无 ATAG_CMDLINE/INITRD2**；槽5 有 ATAG_CORE/MEM/CMDLINE 构造逻辑（`0xc7c8..0xc86c`、字池 `0x54410001/0x54410002/0x54410009`）与 `0xadc98 "console=ttyS1 ubi.mtd=lnx root=ubi0:linux rootfstype=ubifs"`；**未检出标准大端 FDT/DTB 魔数**。运行期实际 ATAG r2 来源、machine id、命令行传入值均**未证**（沿用 T4 断环结论）。
- **结论**：内核**编译了 Ambarella VOUT 驱动与 `ambfb.c` 板级帧缓冲支持，但未编译 Linux 标准 fbdev/fbcon/DRM**；没有屏驱动（`CONFIG_LCD_AMBARELLA_1P3831` 未选），也没有可证明的 `/dev/fb0` 创建路径。

### 4.2 ROMFS（槽9 `0xbd7900..0x1246900`）

- **已证**：`F+0xbd7900` 原字 `89 00 00 00 8a 32 fc 66`，表 `0xbd8100` 起 137×128 B（116 B 名称 + u32 相对偏移 + u32 长度 + 固定 tag `0x2387ab76`），数据基 `0xbd9300`；末项 `A7L_high_iso/35_alpha_unity.bin`（偏移 `0x66e800`、长 `0x200`）越过 PRK 载荷止点 `0x1246900` 共 `0x1400` B，落入槽10（T4 已证）。
- 资源分类：82 `.bin`（ISP/AAA/颜色校正/效果参数）、26 `.pcm`、11 `.jpg`、6 `.aac`、6 `.ac3`、`cour.ttf`、`logo.y/uv/a`、`bitmaps.bin`、`strings.bin`。**hdmi/vout/lcd/osd/fb/display 字符串 0 命中**；属 SDK 校准参数与 OSD 位图/字体/音效，**不是 Linux 根文件系统，也不是显示驱动**。

### 4.3 用户态（槽11 UBIFS）核查

按 T3/T7 几何独立重建（EC/VID 190 槽、卷0 `LEB→PEBidx=LEB+2`、8 字节对齐扫描节点并逐节点 CRC 校验）：**942 inode、941 DENT、5,171 data、1,010+1 索引节点、405 普通文件、20,059,407 B**，与 T3/T7 完全一致。405 文件内容中 `framebuffer/hdmi/vout/osd/DirectFB` **0 命中**；图形库仅 `libz.so.1.2.5`、`libzbar.so.0.2.0`，无 Qt/GTK/DirectFB/SDL/freetype/cairo。`/dev/fb0` 仅 §3.7 两处。

---

## 5｜`/lib/modules/2.6.38.8/modules.builtin` 完整内容

**重建与校验（注意 block 0）**：UBIFS data 节点 `+28` 的 key 为 `(1<<29)|block`（`compr_type=0`，载荷自 `+48` 起）。`/lib/modules/2.6.38.8/modules.builtin`（ino 126，2,273 B）由**单个 data 节点**给出：
- 原片节点 `F+0x1a1a608`：原字头 `31 18 10 06 5e d2 21 10 cd 02 00 00 00 00 00 00 11 09 00 00 01 00 00 00 7e 00 00 00 00 00 00 20 00 00 00 00 00 00 00 00 e1 08 00 00 00 00 00 00`
- `+24 inum=126`、`+28 key=0x20000000`（**block 0**）、`+40 size=2273`、`+44 compr=0`；节点长 `0x911=2321`，CRC `~crc32(node[8:0x911])=0x1021d25e` 匹配。
- 载荷 `F+0x1a1a638..0x1a1b499`（2,273 B），SHA-256 `9117cff720b21b9f1d59580e7049908187c9eb007d6529d769239b7727e3ba93`，与 T7 附录 A 完全一致。**若从 block 1 开始拼接会整文件漏掉，故 block 0 必须包含**。

**全文（77 行，逐行原样）**：

```
kernel/kernel/configs.ko
kernel/fs/autofs4/autofs4.ko
kernel/fs/configfs/configfs.ko
kernel/fs/fat/fat.ko
kernel/fs/fat/vfat.ko
kernel/fs/fuse/fuse.ko
kernel/fs/lockd/lockd.ko
kernel/fs/nfs/nfs.ko
kernel/fs/nls/nls_base.ko
kernel/fs/nls/nls_cp437.ko
kernel/fs/nls/nls_iso8859-1.ko
kernel/fs/nls/nls_utf8.ko
kernel/fs/ubifs/ubifs.ko
kernel/crypto/crypto.ko
kernel/crypto/crypto_wq.ko
kernel/crypto/crypto_algapi.ko
kernel/crypto/aead.ko
kernel/crypto/crypto_blkcipher.ko
kernel/crypto/chainiv.ko
kernel/crypto/eseqiv.ko
kernel/crypto/crypto_hash.ko
kernel/crypto/pcompress.ko
kernel/crypto/cryptomgr.ko
kernel/crypto/hmac.ko
kernel/crypto/md4.ko
kernel/crypto/md5.ko
kernel/crypto/sha256_generic.ko
kernel/crypto/ecb.ko
kernel/crypto/des_generic.ko
kernel/crypto/aes_generic.ko
kernel/crypto/arc4.ko
kernel/crypto/deflate.ko
kernel/crypto/lzo.ko
kernel/crypto/rng.ko
kernel/crypto/krng.ko
kernel/block/deadline-iosched.ko
kernel/block/cfq-iosched.ko
kernel/drivers/base/firmware_class.ko
kernel/drivers/block/brd.ko
kernel/drivers/block/loop.ko
kernel/drivers/char/hw_random/rng-core.ko
kernel/drivers/connector/cn.ko
kernel/drivers/input/input-core.ko
kernel/drivers/input/mousedev.ko
kernel/drivers/input/misc/ambarella_general_input.ko
kernel/drivers/mmc/card/mmc_block.ko
kernel/drivers/mmc/core/mmc_core.ko
kernel/drivers/mmc/host/ambarella_sd.ko
kernel/drivers/mtd/mtd.ko
kernel/drivers/mtd/mtdchar.ko
kernel/drivers/mtd/mtd_blkdevs.ko
kernel/drivers/mtd/mtdblock.ko
kernel/drivers/mtd/chips/chipreg.ko
kernel/drivers/mtd/nand/nand.ko
kernel/drivers/mtd/nand/nand_ecc.ko
kernel/drivers/mtd/nand/nand_ids.ko
kernel/drivers/mtd/nand/ambarella_nand.ko
kernel/drivers/mtd/ubi/ubi.ko
kernel/drivers/rtc/rtc-lib.ko
kernel/drivers/switch/switch_class.ko
kernel/drivers/switch/switch_gpio.ko
kernel/drivers/tty/serial/ambarella_uart.ko
kernel/drivers/tty/serial/serial_core.ko
kernel/net/bluetooth/bluetooth.ko
kernel/net/ipv4/tcp_cubic.ko
kernel/net/packet/af_packet.ko
kernel/net/sunrpc/sunrpc.ko
kernel/net/unix/unix.ko
kernel/lib/bitrev.ko
kernel/lib/crc-ccitt.ko
kernel/lib/crc16.ko
kernel/lib/crc32.ko
kernel/lib/lzo/lzo_compress.ko
kernel/lib/lzo/lzo_decompress.ko
kernel/lib/xz/xz_dec.ko
kernel/lib/zlib_deflate/zlib_deflate.ko
kernel/lib/zlib_inflate/zlib_inflate.ko
```

**判定**：77 项中 `fb`/`fbcon`/`vout`/`hdmi`/`lcd`/`display`/`video`/`drm`/`backlight`/`panel` 相关 **0 项**（`con` 子串仅命中 `configs`、`configfs`、`connector`）；Ambarella 专属内建仅 4 项：`ambarella_general_input.ko`、`ambarella_sd.ko`、`ambarella_nand.ko`、`ambarella_uart.ko`。
同目录另有 29 个文件（`modules.builtin.bin` 2,923 B、`modules.dep` 895 B、`modules.symbols` 9,011 B 等）与 11 个外部 `.ko`（全为 `compat`/`mac80211`/`cfg80211`/`brcmfmac`/`brcmutil`/`lib80211*` WiFi 栈）；`modules.symbols` 200 行中 `fb/vout/hdmi/lcd/display/ambarella` 符号均 **0 项**。显示驱动是**直接编进内核映像**（§3.5–3.6），而非可加载模块。

---

## 6｜设备本地屏幕 GUI 可行性判定与缺口

### 6.1 现有底座分层（已证）

| 层 | 有什么 | 缺什么 |
|---|---|---|
| 硬件/寄存器访问 | 槽5 `0xf0013008/0xf001300c` HDMI clock gate/operation 位；HAL `amb_set_vout_clock_*`、`amb_get_hdmi_clock_frequency` 等 151 个 API 名 | 物理寄存器手册、时钟树/时序、屏接口（LVDS/RGB/MIPI/HDMI）实际接线 |
| Bootloader/SDK | `vout`/`hdmi`/`lcd` 驱动源码路径与初始化错误串、`t vout` 诊断 CLI、18 模块注册表、ROMFS OSD 位图/字体资源 | 驱动源码、SDK 私有 API 文档、OSD 画布/图层与显示缓冲区 ABI |
| Linux 内核 | `CONFIG_AMBARELLA_VOUT=y`、`ambfb.c`、`ambarella-fb`×2、VOUT 时钟初始化、HDMI extpower/LCD GPIO 板级配置、`ambhdmi ddc` | `CONFIG_FB`/`fbcon`/`DRM` 未编译；具体 LCD 屏驱动未选；`/dev/fb0` 是否创建未证；无 DTB/运行期 ATAG |
| Linux 用户态 | `/usr/bin/bandwidth-arm` 与 `/bin/busybox fbset` 打开 `/dev/fb0` 的代码 | 无 framebuffer 设备节点证据、无 GUI 工具包/字体渲染/输入抽象、无显示服务守护进程 |

### 6.2 明确判定

**在当前固件＋现有硬件资料下，设备本地屏幕 GUI 不可直接实现。**
理由（已证）：① 内核明确关闭 Linux 标准 framebuffer 与 DRM（`CONFIG_FB`/`CONFIG_DRM` not set、`CONFIG_DUMMY_CONSOLE=y`），因此常规 `open("/dev/fb0")` + mmap 的 GUI 路径没有内核底座；② 全片 `/dev/fb0` 仅出现在两个通用测试/工具 ELF 中，不构成设备节点存在证据；③ UBIFS 405 文件无任何 GUI 栈或图形库；④ 显示输出能力集中在 Ambarella SDK/BOOT 私有 HAL 与 `ambfb.c`，其用户态 ABI 未在本片中给出；⑤ 没有板级原理图与屏时序，无法判定 HDMI 是否实际接出、LCD 屏型号与初始化序列。

### 6.3 缺什么

1. **板级原理图/硬件资料**：HDMI 是否引出、`board_hdmi_extpower_gpio_id` 对应 GPIO、LCD 屏接口与背光/复位/电源 GPIO、触摸/按键输入通路。
2. **屏时序与屏驱动**：`CONFIG_LCD_AMBARELLA_1P3831` 未启用；需屏 datasheet、timing 参数与panel 初始化代码。
3. **驱动源码与 ABI**：`arch/arm/plat-ambarella/misc/ambfb.c`、`src/peripheral/vout/{hdmi_drv.c,hdmi_drv_amb.c,hdmi_edid.c,dvout_drv.c}`、HAL `amb_*` 私有 ioctl/共享内存协议； `# CONFIG_FB is not set` 下 `ambarella-fb` 如何向用户态暴露缓冲区。
4. **运行态设备证据**：`/dev/fb0`（或 `/dev/ambfb` 等替代节点）是否真被 mdev 创建、内核 `CONFIG_FB` 是否与运行内核一致（IKCFG 配置与内核二进制显示选项自洽，但实机启动未证）、OSD/VOUT 实际分辨率与图层格式。
5. **GUI 工具链**：若走 Linux fbdev 路线需重编内核打开 `CONFIG_FB`/`fbcon` 并移植轻量 GUI；若走 Ambarella OSD 路线需 SDK 私有 OSD/HDMI API 与源码。

### 6.4 只靠反编译能推进到哪一步（上限，已证）

- **能**：给出完整显示相关字符串→容器→函数映射；确认 HDMI/vout/LCD 驱动被编入槽5 SDK 与槽6 内核；恢复 HAL 模块注册表（18 项）、`t vout` 诊断命令、HDMI 寄存器地址 `0xf0013008/0xf001300c` 与状态位（bit31/30）、内核 VOUT 时钟调用点与内核导出符号表、`ambarella-fb` 两实例与 22 项 LCD 板级 GPIO 参数、ROMFS OSD 资源清单、`modules.builtin` 77 项内建模块；对 251 版做同样静态对齐。
- **不能**：证明实机上电后 HDMI/LCD 实际输出、`/dev/fb0` 是否创建、OSD 缓冲区的用户态访问方式；不能凭反编译生成可运行 GUI 或可刷写镜像；不能替代硬件原理图与驱动源码。任何“本地 GUI 可行”的实机结论都必须由板上只读回读（`/dev`、`dmesg`、寄存器/时钟）与硬件资料共同闭合。

---

## 7｜251 对照版交叉验证（已证）

251 版槽位整体前移（槽5 `0x36000`、槽6 `0x756800`、槽9 `0xb44000`、槽10 `0x116a000`、槽11 `0x1583800`），但显示结论完全一致：
- `hdmi` 35 处（槽3:2、槽5:22、槽6:11）、`vout` 554 处（槽3:6、槽5:176、槽6:13、槽10:359），分布与 2016 版几乎相同；
- `/dev/fb0` 2 处（槽11 `0x29060ec`、`0x2ad55a1`），`fbcon`/`framebuffer`/`register_framebuffer` 0 命中；
- `IKCFG_ST` @`0xa59e44`，解压 34,351 B 配置（SHA `5c9fda99...`；与 REF 配置有别但显示选项一致：`CONFIG_AMBARELLA_VOUT=y`、`# CONFIG_LCD_AMBARELLA_1P3831 is not set`、`# CONFIG_VIDEO_OUTPUT_CONTROL is not set`、`# CONFIG_FB is not set`、`# CONFIG_DISPLAY_SUPPORT is not set`、`CONFIG_DUMMY_CONSOLE=y`）；
- 内核 `ambarella-fb` @`0xad3fc4`。两版相隔约 11 个月，均**无 Linux fbdev/GUI 底座**。

---

## 8｜操作边界与复现说明

- 全程只读：`A7LS-Firmware.bin` 与 ZIP 内对照版仅以只读字节读取；反汇编使用本地 Capstone 5.0.7（Python 3.13.14）；UBIFS/gzip 解压在内存中完成；未执行固件或任何提取 ELF，未挂载、访问设备、刷写、生成镜像，未修改原片、HANDOFF.md 或任何既有报告。
- 复现要点：PRK 目录 `A[0:12]`@`0x0`、`B[0:12]`@`0x80`；UBIFS 节点须按 `(n+7)&~7` 8 字节对齐步进，CRC 为 `~zlib.crc32(node[8:n],0)&0xffffffff`；data 节点 `+28` 低 29 位为 block 号，**block 0 不可漏**；Thumb16 `ADR`/`LDR literal` 目标为 `Align(A+4,4)+4*(h&0xff)`，A32 `LDR literal` 为 `A+8±imm12`，据此换算原片偏移并在 Capstone 中解码。
- 输出文件仅：`D:/360行车记录仪/analysis/unattended/deep/D2-display-gui.md`。
