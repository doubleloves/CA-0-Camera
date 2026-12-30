# J501／A7LS 闭环状态总账（含 E1～E3 与只读校验器）

对象：REF `analysis/j501_parts/A7LS-Firmware.bin`（48,369,664 B）与 251 对照版（47,204,352 B）。只读离线分析；未运行、加载、仿真、挂载、访问设备或生成刷写镜像。

## 0｜直接回答"所有都闭环了么"

**没有全部闭环，但静态层面能查的已全部查清并闭合。**
剩余未闭合项全部是**必须外部证据**才能拿到的：原厂 A7LS SDK／ORC 微码工具链、板级原理图与屏时序、同板只读回读（PTB、NAND `pref/calib`、运行态 RAM、串口日志）、真实同版 OTA 包与备份／回退方案。继续静态扫原片不会再产生新结论。

## 1｜本轮新闭合（E1～E3）

| 报告 | 闭合内容 |
|---|---|
| [E1 ROMFS 与槽10](</analysis/unattended/deep/E1-romfs-slot10.md>) | ROMFS 137 项按 12 类逐字节归完（合计 6,547,943 B：JPEG 11、PCM 26、AAC/AC-3 各 6、TTF 1、YUV/A 3、位图集 1、字符串表 1、ISP `param_*` 29、CC/LUT 29、校准/FIR 7、空项 17）；`bitmaps.bin@0xbe6900` 248/248 闭合、`strings.bin@0xe95100` 829 项 UTF-16LE 偏移闭合、`08_cc_reg_l4c_edge.bin@0x123e900` 144×u32 寄存器地址闭合；槽 10 三条 16 B 描述符 CRC 全对，三段子映像与间隙精确合 `0x419000`（子段 0 内发现 Thumb-2 ROMFS 代码岛 `0x12e770..0x12eb5c`） |
| [E2 槽0/2/3/7、BIOS、BOSS](</analysis/unattended/deep/E2-slots-bios-boss.md>) | 槽 0 `0x900..0x1100` 全量反编译为 BST 硬件初始化库（remap、参数表写、DDR 训练），`0x9b4/0x9bc` 确无读取者；槽 2 为 Amboot USB 下载/诊断程序（23 项 CLI：`diag/erase/show/reboot`）；槽 3/7 为 A7LS HAL PIC 库（151 项 API 跳表）；槽 4 gzip 解压为 819,200 B PBA（73 命令名池、`firmfl/bbt/ptb/hotboot`、两条升级路径）；槽 5 BOSS `0x56d274` 80 项 `ambsh` 命令表全解，`0x1b370c` 链至 `d9478` |
| [E3 UBI/文件头/尾记录](</analysis/unattended/deep/E3-ubi-header-tail.md>) | `0xad..0xb0` 与 251 `0xb1..0xb4` 是目录表第 13 槽缩放字段（实际存在 `A[12]`@`0x30`、`B[12]`@`0xb0`）；13 个全 0xFF LEB 与 2 个 LPT LEB 全部对应 log/LPT/orphan/GC；卷 1 `leb_cnt=13<19` 由 `sb.c` 自动扩容至 33 静态闭合；A 组 MST「+7,648 B」是口径错误，正确三数和未超界且余量等于 `index_size=193,576`；251 `0x2d04000` 28 B 为第 13 槽标准 PRK（全零载荷 CRC `efb5af2e` 相符） |

## 2｜只读校验器（回归安全网，已落地）

`analysis/unattended/verify_firmware.py` —— 对任意整片 .bin（或内含单个 .bin 的 .zip）离线校验：
- 文件长度与 SHA-256；
- 12/13 槽双目录表 `A[i]/B[i]`、PRK 头 CRC32、魔数 `0xa324eb90`、载荷末端一致性、容器间隙与尾部全零、无重叠；
- UBI EC/VID 头 CRC（190/188）、layout 卷 `0x7fffefff`、卷表 128×2 记录 CRC；
- UBIFS MST、索引键序 `(u32[0],u32[1])`、节点计数、根可达性、普通文件数与总字节。

**回归实测（两版全绿）**：
- REF：10 槽 CRC 全对、PEB 190/190、卷表 256/256、索引 1,010 键序 0 违例、942 inode 全可达、405 文件 20,059,407 B → `ALL PASS`（`VERIFIER-REF.txt`）
- 251：9+1 槽 CRC 全对、PEB 188/188、卷表 256/256、索引 949 键序 0 违例、790 inode 全可达、301 文件 19,930,428 B → `ALL PASS`（`VERIFIER-251.txt`）

用法（只读、不产生镜像）：
```bash
python -X utf8 -B analysis/unattended/verify_firmware.py analysis/j501_parts/A7LS-Firmware.bin
python -X utf8 -B analysis/unattended/verify_firmware.py "A7LS-Firmware-251 (1).zip"
```

## 3｜静态已闭环的完整清单

1. 整片容器与全片字节归属（无未计空档／重叠），10+9+1 个 PRK 容器 CRC 与魔数。
2. UBI 标准 layout 卷、两份卷表、EC/VID、LEB→PEB 映射；UBIFS 全树（索引、DENT、inode、data、键序、R5 哈希、根可达）与 405／301 文件内容。
3. ROMFS 137 项结构与内容分类、槽 0/2/3/4/5/7/10 的主要功能与大量反编译结果。
4. 升级主流程 `d9478` 874 条指令逐字节解码、包字段契约（0x800 总头、0x100 分区头、魔数 `0xA324EB90`、CRC、17 条错误码）、`d8934` 烧录分发器。
5. ISP/DSP 形态（ARM 控制+校准可解，像素在 iDSP/ORC 微码域，IQ 本体不在固件内）、显示栈形态（有 vout/ambfb 底层，无 CONFIG_FB/DRM/GUI）。
6. 两版差异对照、252 个 `0xc0db*` 运行态 VA、启动向量与 `0x7d5a14` 闭合。

## 4｜仍须外部证据（静态到头）

| 缺口 | 必须的外部证据 |
|---|---|
| ISP/DSP 像素算法与 IQ 本体 | Ambarella A7LS 原厂 SDK、ORC 微码 ISA/工具链；板上读 NAND `pref`/`calib` |
| 本地屏幕 GUI | 板级原理图、屏时序、`ambfb` 用户态 ABI 与驱动源码、运行态 `/dev/fb*` 证据 |
| 启动链最后一段 | 芯片掩膜 BootROM、物理 PTB、运行期 r1/r2 ATAG 参数（串口/回读） |
| OTA 交接 | 改名后路径传入 `122be8/122d0e` 的 `r0`、`[0xc0fef4a4+4]`、复位原因寄存器与 PTB 分支 |
| 运行态 RAM 值 | 板上只读回读 `0xc0db*` 全局块、函数指针实际指向 |
| 工程前提 | 真实同版 OTA 包、同板只读备份、刷写通道实测与可验证回退方案 |

**边界**：校验器与全部报告仅做离线只读验证，不构成刷写、挂载或恢复依据。
