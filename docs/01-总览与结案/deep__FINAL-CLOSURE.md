# J501／A7LS 最终闭环总账（F1～F3 收尾）

对象：REF `analysis/j501_parts/A7LS-Firmware.bin`（48,369,664 B）与 251 对照版（47,204,352 B）。只读离线分析；未运行、加载、仿真、挂载、访问设备或生成刷写镜像。

## 0｜最终判定

**离线静态意义上的分析已全部闭环**：原片 48,369,664 字节的每一段归属、所有可执行代码的反编译边界、全部参数/资源表结构、所有校验公式与两版差异，均已追到原字并由 [verify_firmware.py](</analysis/unattended/verify_firmware.py>) 双版回归 `ALL PASS`。

**整机意义上的"全部闭环"仍未达成，且无法靠继续静态分析产生**：剩余 6 项所需数据**物理上不在原片字节里**（微码与 IQ 在外部文件/NAND、BootROM 在芯片掩膜、屏时序在原理图、运行态值在板上 RAM、备份与回退需实际操作）。详见 §3。

## 1｜F1～F3 新闭合与订正

| 报告 | 闭合内容 | 订正 |
|---|---|---|
| [F1 ROMFS 内 ISP 参数](</analysis/unattended/deep/F1-romfs-slot10.md>) | `param_*` 29 项均为裸 C 结构体镜像（首 8 B 两枚 u32：BCD 日期 `0xYYMMDD00`＋集合 ID，长度＝`sizeof(struct)`，槽 5 `AMP_init_*` 池核对版本，故 `+0x00..0x03` 不可改）；REF↔251 仅 2 项不同（804 B 的 3×256 项 10-bit 曲线、30 B 的 10×3×u16）；CC/LUT 29 与校准/FIR 7 全部解出（`dec_cc_3D` 公式 `u32[(r<<8)|(g<<4)|b]=((B[b]+g)<<16)|(G[g]+R[r])`、16³ Q14.16 3D LUT、FIR 9×28 B `(u32 head,24×i8 taps)` 抽头 4/12/24、`calib6/16` 0x6c 头＋N×0x90 i16 对块）；`bitmaps.bin` 子图 RLE 与 YUV422＋A 解码公式闭合 | `strings.bin` 字池基址为 `S+0xd24=0xe95e24`（829/829 UTF-16LE 串全解），订正 E1 的 `S+0xd30` |
| [F2 微码可解性](</analysis/unattended/deep/F2-orc-microcode.md>) | 微码加载链逐指令闭合：槽 5 `ucld.c` 从 `%c:\u_code_release\orccode.bin`/`orcme.bin` 或 `../ucode/a7la_55/*` 装入 1 MB 对齐 iDSP IMEM/SMEM（`0xdc53c/0xdc568` 对齐断言、`0x1504c95 write_idsp_smem2imem`），ARM `0x3584a0 dsp_boot.c`→`0x34ade4`→`0x34a95c` 启动 DSP；槽 10 S0/S1 为 4 B 定长私有微码（byte3 仅 78/90 种取值），S2 为 `deadbeef/11112222` 双记录＋测试数据；**原字证明不能离线反编译 ISA**（Capstone A32/Thumb 中位续解码仅 8/12 B 与 30/50 B、三段 `push/pop/bx lr` 全 0、0 ELF/符号/重定位、微码本体不在固件内） | 251 槽 10 正确平移为 `-0xdd000`（订正 E1 的 `-0xdce000`） |
| [F3 运行态标志与交接](</analysis/unattended/deep/F3-ota-runtime-closure.md>) | 全片 `0xc0*` 穷举 37,735 原字/254 前缀；**订正 D4**：`[0xc0fef4a4+4]=1` **有**唯一静态写者 `16a02e str r0,[r1,#4]`（`F_169fd0` 的 `r0==1` 分支），清零在 `16a2ca`/`16a378`，但其静态可达性未证（回调 `0xc01bced1` 唯一静态调用 `195024 blx r3` 传 `r0=0`）；`[0xc0de9de0+0x20]` 仅 1 条写 0 指令 `15c600`；`0xc05ce270` 补第 7 处 `16a018`（同处拼 `<盘符>:\A7LS-Firmware.bin` 并置 reboot 标志）；`0xf1170040+0x38` 仅 `1f661e` 诊断读取、不参与升级分支 | 改名链到 `122be8/122d0e` 无静态边，精确断在 `122c6e`/`122d2a`/`1b370a` |

## 2｜相机目标下的可落地结论

结合 F1/F2 与 D1/D2：
- **不能做**：改 ISP/DSP 微码管线、新增底层成像算法（iDSP/ORC 私有 ISA、微码外载、无 SDK/工具链，F2 原字证明）；本地屏幕 GUI（无 CONFIG_FB/DRM/GUI 栈，缺原理图与 ambfb ABI，D2）。
- **可以做（等长字节级）**：ROMFS 槽 9 内的 **ISP `param_*`、CC/LUT、FIR、曲线表、字符串表、位图资源**均具备等长可改条件；改后重算槽 9 PRK 头 `+0x00` CRC32（`0xd27a573e` 基线）并用 `verify_firmware.py` 回归全绿。这是"调相机参数／换界面资源"唯一能在当前资料下闭合的路径。
- **不能靠改固件拿到**：BLC／FPN／WB／Lens 真实校准本体在 NAND `pref`/`calib`（F1、D1），需板上只读转储。

## 3｜剩余 6 项：为什么无法靠继续分析闭环

| 项 | 所需数据在哪里 | 为什么静态不可能 |
|---|---|---|
| iDSP/ORC 像素算法 | 外部 `orccode.bin`/`orcme.bin`＋原厂 ISA/工具链 | 微码本体不在原片，ISA 无文档（F2 原字证） |
| 真实 IQ 校准本体 | NAND `pref`/`calib` | 不在固件映像内，需板上转储（D1/F1） |
| 本地屏显示能力 | 板级原理图、屏时序、`ambfb` ABI | 硬件与驱动源码不在固件里（D2） |
| 启动链最后一段 | 芯片掩膜 BootROM＋物理 PTB＋运行期 r1/r2 | 不在 flash 映像里（D3） |
| OTA 交接与运行态可达性 | 板上 RAM、复位原因寄存器、PTB 分支 | `16a02e` 有写 1 但可达性取决于运行期回调实参（F3） |
| 刷写与回退 | 同板只读备份、可用刷写通道、回退演练 | 需实际操作设备（当前 USB 只枚举无介质） |

## 4｜交付与边界

全部报告位于 `analysis/unattended/`（`FINAL-SYNTHESIS.md`、`FUNCTION-INVENTORY.md`、`FUNCTION-ARCHITECTURE.svg`、`COMPARE-251-vs-REF.md`、`REWRITE-PLAN.md`、`T1..T8`、`VERIFIER-*-.txt`、`verify_firmware.py`、`deep/D1..D6`、`deep/E1..E3`、`deep/DEEP-SYNTHESIS.md`、`deep/CLOSURE-REPORT.md`、`deep/F1..F3` 及本文件），`HANDOFF.md` 已同步。

**边界**：以上均为离线只读结论，不构成刷写、挂载或恢复依据；未运行固件、未接触设备、未生成可刷写镜像。若要把剩余 6 项闭合，下一步必须从外部输入开始：板上只读回读 + 原厂资料 + 同板备份。
