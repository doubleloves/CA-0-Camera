# J501／A7LS 字节级全流程总报告（无人值守并行分析汇总）

对象：`analysis/j501_parts/A7LS-Firmware.bin`，48,369,664 B（`0x2e21000`），SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`（每轮子任务均复核一致）。
方法：只读原片 + 离线 Thumb/A32 逐指令反汇编 + CRC/整数算术 + UBIFS 线格式重建；**未运行、加载、仿真固件或 ARM（含未执行提取出的 ELF），未挂载、访问设备、刷写或生成整片镜像**。所有 `F+` 为文件偏移，非板上运行地址；`0xc0xxxxxx` 类为运行时虚拟地址（VA）常量。

## 0｜总判定

**静态字节层面：整片容器结构、UBI/UBIFS 文件系统树（含 405 个文件的实际字节）、升级包字段契约与升级主流程 874 条指令，已全部逐字节解出并交叉校验通过。**
**仍未闭环：Linux 用户态下载完成到 Bootloader 烧录的交接、插卡/菜单原始触发、实机 attach/启动/挂载、真实同版升级包字段对照与回退方案。**

也就是说：现在看的不是"猜流程"，而是**把固件拆到字节、把代码逐条读懂**；剩下的是"真机怎么交接、真包长什么样"这两类必须有外部证据才能补的环。

## 1｜全片字节地图（[T8](</analysis/unattended/T8-bytemap.md>)）

| 文件偏移（半开） | 字节数 | 结构 | 校验 |
|---|---:|---|---|
| `0x0000..0x00ac` | 172 | 12 槽双目录表：`A[i]`@`0x00+4i` = PRK 头偏移，`B[i]`@`0x80+4i` = 载荷末端 | 10 个有效槽，`h+0x100+L==B[i]` 且头 `+0x00` CRC32 覆盖载荷，10/10 通过 |
| `0x0100..0x0800` | 1,792 | `0x33219fbd` 总头（升级包侧魔数，与 `d9568` 检查一致） | 原字 `bd 9f 21 33` |
| `0x0800..0x2e20900` | 48,347,904 | 10 个 256 B PRK 头 + 载荷，间全为 `0x00` | 10/10 CRC32 自洽，全片无未计字节空档 |
| `0x2e20900..0x2e21000` | 1,792 | 尾填充 `0x00` | 与 `B[11]=0x2e20900` 闭合 |

PRK 头 256 B 逐字段：`+0x00 CRC32`、`+0x04 ver_num`、`+0x08 ver_date(0xYYYYMMDD)`、`+0x0c 载荷长度 L`、`+0x10 装入地址提示`、`+0x14 flag`、`+0x18 魔数 0xa324eb90`、`+0x1c..0xff` 全零（仅 `0x800` 槽 `+0x1c=01`）。**`0xa324eb90` 同时是 10 个 PRK 头 `+0x18` 与升级分区映像头 `+0x18` 的魔数**（全片 `90 eb 24 a3` 共 13 处），此处只作字节事实对照。

**虚拟地址映射（[T2](</analysis/unattended/T2-load-address.md>)、T8）**：规则 A：`0x1800` 段 `VA = 文件偏移 + 0xbfffe700`；规则 B：`0xad000` 段 `VA = 文件偏移 + 0xc0052f00`（域文件 `[0xad100,0x7d5104)` ↔ VA `[0xc0100000,0xc0828004)`，由 8 条向量池字与日志格式串交叉证实）；低段 `+0xc0000000`。`0xc05c0078 → 文件 0x56d178` 是 37+1 项分区名/升级状态表（`bst, ptb, …, program ok`）。11 个具名 `0xc0db*` 运行态槽超出已声明装入域，外推字节被反证，属运行时全局结构与函数指针槽。

## 2｜UBI/UBIFS：完整可校验文件系统树（[T3](</analysis/unattended/T3-ubifs.md>)、[T7](</analysis/unattended/T7-ubifs-files.md>)）

两处旧算术错误是解开全树的关键：`UBI_LAYOUT_VOLUME_ID = 0x7FFFFFFF-4096 = 0x7fffefff`（正是片上保留卷号，旧报告误写 `0x7ffff000`）；卷 0 的 `LEB→PEBidx = LEB+2`（卷 1 为 `+177`，旧报告当恒等映射故读偏 0x40000 看到 `0xFF`）。

- UBI：190 个 EC/VID 头 CRC 全通过；layout 卷两份 128×172 B 卷表 CRC 全通过，卷 `linux`(175 LEB)、`pref`(13 LEB)。
- UBIFS：卷 0 超级块 `0x16a1100`、主节点 A 组 `0x16e1100` 指向根 `0x2c70ce0`；**1,011 个索引节点、942 inode、941 DENT、5,171 data 节点，CRC/键序/分隔键/R5 哈希/父子关系零错误，942 inode 全部从根 1 可达**（126 目录、405 普通文件、411 符号链接）。
- **405 个普通文件按 20,059,407 B 精确重建**（含 `/bin/busybox` 937,400 B ELF、`/etc/passwd` 596 B、`/lib/libc-2.17.so` 1,254,532 B；仅 2 个稀疏文件共 8 个零洞块）。T7 独立复现总量与哈希完全一致，并筛出 59 个升级/启动/配置关键文件、写出 15 个只读证据副本到 `analysis/unattended/extracted/`（**离线只读重建证据，非可刷写镜像**）。
- 边界：卷 1 SB 几何 `leb_cnt=13 < validate_sb` 的 19；A 组 MST 五数多 7,648 B；`min_io_size` 与真实 MTD 一致性和实机 attach/挂载未证。

## 3｜整个升级流程（字节级串链）

### 3.1 Linux 用户态：OTA 下载与解包（[T7](</analysis/unattended/T7-ubifs-files.md>) §2–3）

| 步骤 | 证据落点 | 字节级内容 |
|---|---|---|
| 触发者 | `/usr/bin/cec_wifi_ipc` `0x4bf0..0x4c8c` | `sprintf "fwup %d %s %s &"` → `system@plt`；`handler_fwup_request` / `ITRON_SETUP_FWUPGRADE` 邻域 |
| Web 上传 | `/usr/share/cgi/cgi` `CGI_FirmwareUpdate` | 上传写至 `/tmp/fuse_d/OTA_A7LS-Firmware.bin.tar.gz` |
| 下载与解包 | `/usr/bin/fwup` `.rodata 0x367a/0x37da/0x3969`，`system@plt` `0x19d4/0x1b7c` | `vipfwus.wivideo.net` → `/FWUpgrade/%s%s_OTA_A7LS-Firmware.bin.tar.gz` → `/tmp/fuse_d/OTA_A7LS-Firmware.bin.tar.gz` → `tar -zxvf ... -C /tmp/fuse_d`，含 `<GZIPSIZE>`/`<BINSIZE>` 校验 |

UBIFS 405 个文件内容中 `fw_upgrade`、`fw_upgrade_complete`、`0xA324EB90`、`J501`、`enforce_update` **0 命中**；139 个 ELF 动态符号中升级/固件/OTA/bst/nand 相关 **0 项**。这证实**包校验与 NAND 烧录不在 Linux rootfs，而在 Bootloader PRK `0xad000` 层**。

### 3.2 Bootloader PRK `0xad000`：校验与烧录（[T6](</analysis/unattended/T6-bytecode-disasm.md>)、[T1](</analysis/unattended/T1-trigger-chain.md>)、[T5](</analysis/unattended/T5-package-fields.md>)、[REPORT-28/29](</analysis/static_analysis_after24/REPORT-29.md>)）

`d9478..d9e18` 单一主流程函数，**874 条真实指令 + 2 段字面量池/字符串区（518 B）**，1,839 条 `F+地址: hex | 指令 | 语义` 记录与原片逐字节比对、与 Capstone 5.0.7 逐条比对 **0 误差**：

1. **入口与调用者**：仅 `F+0x122ca6: b6f7e7fb bl #0xd9478`、`F+0x122d4e: b6f793fb bl #0xd9478` 两处；之前分别由 `122c7a`／`122d32` 的 `25649c(path,"r")` 打开文件，入口 `r0`=FILE 句柄、`r2`=模式（`0x100/0x200/0x400/0x800`，bit31=fail-safe，bits8..11=型号名门控）、`r3`=进度回调。
2. **读总头**：三次 `24d448` 分配 `0x800 / 0x1000 / 0x800` 栈槽；`d94f2 BL 0x25671a` 读 0x800 总头并比较返回 `0x800`（不等 `-9`，`can't read firmware file!`）。
3. **型号与头部门**：`d951a BL 0xd83f0` 核 `+0x624` 型号名与 `sp+0x198`（不符 `-15`，`firmware header is illegal!`）；`d83f0` 另要求 `+0x00..+0xbb` 的 30 个 u32 每项 `≤0x10000000` 且前缀非递减；总头 `+0x100 = 0x33219fbd`，`+0x104+i*4` 为 20 个 u32。
4. **15 组 code 检查**：`d96bc BL 0xd84b2` 核 `A[i]=总头+i*4`（起始偏移）、`B[i]=总头+0x80+i*4`（结束偏移）、`D[i]=B[i]-A[i]`；仅 `D[i]≤0xff` 才打印 `%s code is not correct!` 并计错，故 `r6>=0` 要求命中项 `D[i]>0xff`。
5. **20 项分区循环**：按 `0xc0db2258[i]` 类型 `1/4` 与 `2/5` 分流，后者算 `ceil(V[i]/U)`，填表并走 `d9622 tst r0,#0x202` 标志门。
6. **逐项 CRC 与魔数**：`d9736 BL 0x25671a` 读每项 0x100 字节分区头；`+0x18 == 0xA324EB90`（否则 `-1`）、`+0x00 == 13be6a` 算出的 CRC（否则 `-3`，`verifying image crc ... 0x%x != 0x%x failed!`）、`+0x0c == D[i]-0x100`（否则 `-2`）、`+0x04/+0x08` 非零（`-4/-5`）。`d9784` 要求 `D[i]>0x100`，与上一步 `D[i]>0xff` **相容而非互斥**（T6 按 `d8512: ff28 / d8514: 05d8 bhi` 纠正 T5 §2.6 的方向误读）。
7. **错误汇总与 fail-safe**：`[sp+0x1b0]` 错误位图；bit31 fail-safe 允许跳过 `{0,2,4,7}` 分区（`Fail-safe: Skip %s partition!`）。
8. **烧录**：`d9aa2 BL 0xd8934`、`d99aa BL 0xd8934`（[REPORT-28](</analysis/static_analysis_after24/REPORT-28.md>)）：CRC32、2048 字节上限（`%s length over 2048 bytes`）、PROM/NAND/SDMMC 分派，NAND 路径含 `program failed / read failed / check failed <block %d, page %d, pages %d>` 写-读-校验三步；负返回置位错误，成功打印 `%s: programmed success!`。

### 3.3 断环（整个流程唯一的大空白）

`fwup` 解包出的 `/tmp/fuse_d/OTA_A7LS-Firmware.bin.tar.gz` / `OTA_A7LS-Firmware.bin` 与 `122c7a`／`122d32` 打开的 `path` **尚未在字节层接上**。T1 中出现的 `D:\OTA_A7LS-Firmware.bin`（`1290b4`、`141e14`）、`D:\A7LS-Firmware.bin`（`14d12c`、`28f1e8`）是固件内字面，但运行期实际传入 `25649c` 的路径与"下载完成→重启→进入 Bootloader"的交接机制（重启命令、标志位、分区标记）仍**未证**。

## 4｜相对旧报告的实质纠偏

| 旧结论 | 本轮原字级结论 |
|---|---|
| `WAIST23`：无标准 UBI layout 卷（把常量算成 `0x7ffff000`） | `0x7fffefff` 就是标准 `UBI_LAYOUT_VOLUME_ID`，OC/VID 与两份卷表 CRC 全对（T3） |
| `WAIST25/26` / `static_round24`：无有效根、20 B 分组失效、普通节/文件未闭合 | LEB→PEB 为 `+2`；根 `0x2c70ce0`，全树 1,011 索引 + 405 文件字节重建闭合（T3、T7） |
| `rewrite23_dent_layout`：DENT 非标准布局；旧 `+40` 父边树 | 标准布局 `+49 type/+50 nlen/+56 name`，`+24` 父键、`+40` 目标 inum；941/941 相符（T3） |
| T5 §2.6：`d84b2` 与 CRC 循环"静态互斥" | `bhi` 方向误读，实际互补相容（`D[i]>0xff` vs `D[i]>0x100`）（T6） |
| 隐含假设"升级逻辑在 Linux 文件系统里" | OTA 下载/解包在 UBIFS 用户态，包校验/烧录在 Bootloader PRK `0xad000`，两者地址空间不重叠（T7） |

## 5｜证据清单与仍须外部证据的项

**已交付 8 份子报告**（`analysis/unattended/`）：T1 触发链、T2 装入地址、T3 UBIFS 树、T4 启动链、T5 包字段、T6 字节级反编译（140 KB / 2,233 行）、T7 UBIFS 文件内容（111 KB / 1,062 行 + `extracted/` 15 个证据副本）、T8 字节结构总图（501 行）。

**仍须外部证据，纯静态不能再推进**：
1. 同版真实升级包 → 填 [REPORT-29](</analysis/static_analysis_after24/REPORT-29.md>) 对照表右半边并复算 CRC/魔数。
2. 板上只读回读（PTB/运行态全局槽 `0xc0db*`、重启标志）→ 补下载到烧录的交接与运行态地址。
3. 实机 attach/启动/MTD/ECC 验证、硬件触发入口（插卡/按键/Web 具体流程）、同板备份与可验证回退方案。

**操作边界不变**：以上均为离线静态结论，不构成刷写、挂载或恢复依据；不运行固件、不接触设备、不生成可刷写镜像。
