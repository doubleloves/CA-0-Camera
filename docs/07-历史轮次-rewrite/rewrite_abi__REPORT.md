# J501／A7LS 全固件重写：静态 ABI、平台入口与构建取证

**范围：**原始 [A7LS-Firmware.bin](<../j501_parts/A7LS-Firmware.bin>)，48,369,664 字节，SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`。交付根 `tree-22686783e2164a4f`；写入仅 `analysis/rewrite_abi`，无子代理；已知分派未提供 task ID。本轮只按证据做静态阅读、算术、无执行译码与哈希检查。**没有装配、链接、重定位、反汇编仿真、设备操作或可刷机产物；并未完成整片重写。**

## 1. 给下一份重写规格的结论

1. **有据可用的局部执行模型**：A32 和 Thumb 混合代码、32 位 Little Endian、以 `BL`／`BX`／`BLX` 表示的相互调用。B 的八项入口跳板及真实 `BX` 切换到 Thumb 明确。原机码字面量中有 `0x70005000` 和 `0x70005014` 窗口，不能把 `0xc0xxxxxx` 一律减 `0xc0000000`；M 的普通局部参考视图与 B 的多个局部模型是**不同证物**，都不是整片实际物理存储图。
2. **已闭合的最具体外设 ABI 只到轮询输出一个桩**：实际机器码读 `UART0` 名下的 `+0x14` 的 bit6，待置位后写一个字节到 `+0`。不是已知 FCR、TX FIFO 结构、数据宽度之外的传输参数，也不是实测 UART 编号/波特率/电平/引脚。`console=ttyS1` 是原串；未有证据证明该窗口在板上映射为 Linux ttyS1。其余外设、IRQ/DMA/时钟、电源/PLL、GPIO、MTD/NAND 写入时序与启动参数位置均不能据命名字串变成硬件 ABI。
3. **不能产出整片版的链接脚本、头文件全集或可运行入口**：M/B 各段装载起点与大小、内存总图、栈起点/大小、CPSR/MMU/MPU 启动状态未闭合；ABI 的浮点/原子/系统调用细节未闭合。已有局部可验证编译通道，但缺少所需链接/分区/存储变换与重构验收条件。

## 2. 可复算证据与更正

[审计脚本](check_abi_evidence.py) 用现有 [只读 Python/Capstone 工具](<../tools/python/capstone/__init__.py>) `5.0.7`、Python `3.12.10`，以 `-I -B` 读取两个原样本与解压 GZIP 为普通数据；[机器可读证据](evidence.json)包含每个指令的起止、原始字节、反汇编与测试断言。GZIP 解出 819,200 字节，SHA-256 等于 [已解出的 BIOS](<../j501_parts/prkbios_release.bin>) 的 `1f25f1743d1efaec2305d08ca741c6ad63af150638966c22dc739688814e76f7`；原始 BIOS 头 `+0xc` 为 `0x768bb`，标准 CRC32 与 `+0` 相符。无新 BIOS 写入磁盘。

| 证据 / 文件偏移 | 已复核的机器码或原字 | 规格含义 |
|---|---|---|
| M `0x3bb0..0x3bf8` | 从 `subs ip,r0,#0` 开始的 A32 序列；`0x3bc4` 的 `ldr r2,[pc,#0x2c]` 读 **`0x3bf8`** 的原字 `00 50 00 70` = `0x70005000`；`ldrb r3,[r2,#0x14]`、`tst r3,#0x40`、条件回跳，状态位成立后 `strb r1,[r2]`；空指针或空串分支在 `0x3bf0 mov r0,#0`，正常串处理在返回前也清 `r0` | 单字节输出、读取端提供状态，`r0` 为 NUL 终止符指针；只证明代码行为，未证明实际传输成功/时钟/物理端口；不支持将 `+0x14` 当独立地址后随便替换。前报告曾将字池 `0x3bf8` 顺读成所谓 `andvc`，**仅 `0x3bb0..0x3bf7` 是此处译出的代码范围**，不存在把该池字当指令的要求。 |
| B `0x0..0x2f` | 8 条 `28 f0 9f e5` 即 A32 `ldr pc,[pc,#0x28]`，随后 4 条 `00 00 a0 e1` NOP | 连续字池 `0x30..0x4f` 是数据：`c01a9900, c01a8f5c, c01a9048, c01a911c, c01a920c, c01a90bc, c01a94a4, c01a9314`。**字池地址前应有 0x**，值为局部参考布局原字；不能把原字无区分地减定位基址读取代码 |
| B `0x50..0x5b` | `04 30 9f e5`／`03 30 8c e0`／`13 ff 2f e1`，`ldr r3,[pc,#4]; add r3,pc,r3; bx r3`；`0x5c` 原字小端读为 `0x000aa5c1` | 在该局部帧基址 `0xc01a9900` 下，A32 PC 取 `0xc01a9960`，加 `0xaa5c1` 得 `0xc0253f21`；**低位置位**，转换到 Thumb `0xc0253f20`。目标原字节 B `0x1000..0x1003` 为 `58 ff ff eb`，静态 Capstone 拒绝它作为完整 Thumb 指令；本支验证的是桥目标字节坐标及算术，未证明该候选形成完整执行的路径。前版 `c0263f24` 运算不成立：`0xaa5c1 + 0x1a9960 = 0x253f21`，不是 `0x263f25`。**以本表为可复算更正。**此目标非已验证内核实机入口；不将候选递归译成完整可运行代码分支。 |
| B `0xf65c..0xf6b1` | 37 条连续 Thumb，`70 b5` = `push {r4,r5,r6,lr}`；`0xd` 比较、`r0/r1` 保存、`f66c` `fcf7b6f8` = `bl #0xb7dc`，中间有 `BLX` 等，`f6b0` `70bd` = `pop {r4,r5,r6,pc}` | 不是把 ARM 栈编码或数据硬套 Thumb；局部字池及 BL 目标须用所选布局重新求值。旧报告给相同字节有时 `+0x20000` 的基址，是不同假设/证物，不能合成一张实际 RAM 内存表 |
| B `0x35022..0x35051` | 24 条连续 Thumb，开头 `f8b5 push {r3,r4,r5,r6,r7,lr}`，末尾 `f8bd pop {r3,r4,r5,r6,r7,pc}`；`0x35032` 读表、`0x35038` 再读一项，`0x3503c` `88 47` = **`blx r1`**；仅 `r0==1` 时把 `[r5]` 计数增一，`cmp r0,#1` 不是 `#0` | `r1` 源是两张字池指向的读值，不是从邻近 BL 可仅凭固定地址求出的目标；不把 bit0 移除当调用者已经切换成功。`r0` 的返回值约定只在该用法的局部路径实测，不能外推全片 ABIs |

## 3. 地址、平台入口与存储：哪些是运行地址

| 层 | 有依据的坐标关系 | 重写／取证含义 |
|---|---|---|
| M 外层模块 | 十个 PRK32 记载块，HDR `h` 起 256 B，Payload `h+0x100..+L`，普通 `${zlib.crc32}` 与 `u32le(h)` 相等 | 文件定位和离线核验，不证明外部升级器会接受修改后的此封装，也不证明各块按顺序装入 |
| M 局部参考 | `VA = 0xc0000000 + 文件偏移`：`0x3bb0→0xc0003bb0`，`0x37bc→0xc00037bc`；CRC 同区 `0x86fc 2eecffeb` 的 `BL` 在模型中到达前者 | 可读明确代码流，但 M 头字段 `0xc0000000`、`0xc00a0000`、`0xc0100000` 等不等于每段物理布置；**不是可寻址的整块线性 RAM 证明** |
| B 入口帧与局部重排 | 八向量池保存了 `0xc01a9900`、`0xc01a8f5c`、…；至少两种 `+0x20000` 位移在局部 PC 读取可自洽 | 不得把 B 套 M 基址，不能为整份 B 选某一模型后据此断言所有 `ldr/ldr pc/bx` 均为真实设备访问。真实物理入口、向量注入、复位值未证实 |
| BIOS GZIP 与内核配置 | 从 M 显式 GZIP 成员解出 B；`M 0xad8ec4/0xadaedd` 中的内核 Kconfig 另有单独 GZIP，不是整个应用所在段 | 可以复算 CRC/SHA，不能从解压把文件首字节认作板复位入口、真实 NAND 图或 DRAM 已初始化 |
| 高段 ELF 样对象 | M `0x198f730` 的 52 字节头在 [本轮 JSON](evidence.json)复核为 `ET_REL=1`、`mach=0x28`、`e_shoff=0x1378`、`e_shnum=23`、`e_shstrndx=20`、`e_shentsize=40`、`e_flags=0x05000000`。既有 [arm_elf 报告](<../arm_elf/README.md>) 给出候选节命名及多处错位/不闭合；[round2](<../round2_elfmap/report.md>) 的 `0x18013d0`、`0x1b635e8`、`0x2447f68` 等为有局部字段的 `ET_DYN`，其余还有 `0x2445f90` | ET_REL 头不是已提取可重定位对象；ELF 非零 `e_entry` 是对象内名义值，不能直接作为全局入口；无一张已证实的全片 relocation/loader 表 |
| 最后外 PRK／UBI 形存储 | [高段](<../upperimage_full/report.md>)、[内层](<../modules_inner/report.md>) 报告给出 190 个 EC/VID 头的 CRC 通过，但 UBIFS 样节点验证、内部重组未完成 | 只能直接证明字节形态及头校验，不等于可挂载文件树；没有足够资料给原固件 NAND 分区表、写入/回滚 ABI 或修复脚本 |

## 4. 编程模型、ABI 与混合模式规则

- **寄存器/调用约定**：样本是通用 32 位 ARM；实际调用的参数寄存器、Callee-saved 与栈保存细节按所修订目标选择。轮询桩在 `r0` 传指针，未见依据将其定义为任意固定参数带返回系统调用。现有 `a7ls/` 的 `r0/r1` 参数与 `sp+` 访问可证明片段使用，**未完整验证硬件 ABI/EABI 与所有库的调用约定**，不可写“全部符合 GCC 某 ABI”“通用 Linux syscall 编号=X”或虚构栈大小。
- **无须混淆的无符号/模式**：A32 与 Thumb 的字节与半字寻址不同，Thumb-2 BL 的 32 位编码有混位，不能当普通 32 位小端整数做加减；某条原始字既非全局 Thumb 指针，也非已验证的数据地址。A32 PC 读值为 `当前+8`，Thumb PC 读值为 `当前+4`，按实际指令访问对齐；从实际 `LDR/ADR` 计算字池/字符串，不能把地址字全片减 M 的基址。仅 `bx` 时目标 PC bit0 的清除由切换语义决定，静态 A32 `bl` 的编码位移另计，BLX 既不是 BL 也不要求将其原始字一律 `|1`。移植时用链接器/编译器的切换桩和真实目标符号，不硬编码单一布局的模式位。
- **Thumb/ARM 显式桥**：切换必须同时保证目标模式与调用者返回状态。`.thumb_func` 等属性标记是编译器/汇编器设置 Thumb 入口的接口；为间接调用正确产生/保存 bit0；尾调用需要保留返回地址的正确 T 状态，可能须 veneer 或 `bx lr` 的非叶适配。**当前未定全局内存/链接偏移，不能给出可直接使用的 veneer 机器码常量补丁**。
- **浮点/原子/同步**：未证明 FPU/VFP 存在/被 OS 保存、EABI hard-float/sysv 变体、锁/原子指令所需 CPU 版本、内存映射/缓存属性。先不要许诺可复用 FP 参数传递或用 CPU 不同版本假设替代约束。有 VFP 样指令、GCC/ARMv6 字串或 `e_flags` 时在具体对象内核对，不能推及 J501 整片。
- **中断/并发**：看到可能写状态字、复制和轮询，不等于关中断顺序、可重入、释放规则、DMA coherence 已确认；不给这些假设做依据的驱动。

## 5. 下一份规格可采的构建材料与条件

**工具链实测结果。** 现用 `python.exe -I -B` + 已有 [Capstone 5.0.7](<../tools/python/capstone/__init__.py>)、[pyelftools 0.33](<../tools/python/elftools/__init__.py>) 可重复读结构。命令检索 `arm-none-eabi-gcc`、`arm-none-eabi-as`、`clang`、`llvm-objdump` 没得到 PATH 中可用编译器；指定目录也未见 `arm-none-eabi-*`。在 `C:/msys64/mingw64/bin/` 实查到 `clang.exe` 与 `ld.lld.exe` 均报 **LLVM/LLD 22.1.8**；这两个工具默认宿主目标为 x86_64，能说明有本地 LLVM 框架，**尚未调查/验证其 ARM 目标或配套 sysroot，未进行任何构建调用**。现有 [Ghidra 压缩档](<../tools/ghidra_12.2_PUBLIC_20261016.zip>)仅作为已有文件线索，未启动/验证为可用反编译器。

- **可开始的源码工作**：数据 LE32、C/Rust 固定宽类型、CRC32 纯函数、参数结构定义、按原返回约定和逐条证据翻译函数。源代码可以作为不链接主机/设备的独立模块，为每个外部调用保留 ABI 注释。以上还未生成验证过的整片，不应把“有编译器”宣传为“已能固件编译”。
- **编译阶段待定输入**：①确认 ARM target/CPU/Thumb 指令集支持与对应运行时（不先决定 hard-float）；②目标板与版本对应的 RAM/Flash/MMU 或 bootloader 入口、装载槽、对齐与栈；③从明确的调用/装入与 relocated 字池闭合，冻结 B 的局部公式、字体/资源实际消费规则；④更新内核/应用构建的源树、符号、配置、工具链版本应有来源（仅有某些内核配置条或路径字串不足）；⑤PRK 元数据头字段映射、封装签名/鉴权、UBI 写入/回滚等真实行为尚有未知，需独立于普通 CRC 确认。当前不提供伪造 `MEMORY` 段、假链接基址或完整 `-target` 参数，避免将假设当规范。
- **后续验证准备（当前未做）**：以带缓存/模式变化的自洽静态控制流模板与链接后反汇编、检查 relocation 及模式位，核对内存图与入口、分区表并记录边界。**真实板启动、存储或外设验证本轮排除**；即使将来获准，也需先满足有据可依的部署与恢复前提，不把本地 CRC 视为安全验证或烧写许可。

## 6. 原证据索引与阅读约束

| 现有材料 | 用途与更正/限制 |
|---|---|
| [bootflow_full](<../bootflow_full/README.md>)、[主轮询清单](<../bootflow_full/R14_poll_bytes_0xc0003bb0.asm>)、[a7ls findings](<../a7ls/findings.md>) | 查真实 ARM/Thumb 局部及 CRC；Bootflow README 第 80 行以 `0xc0003bb0` 为轮询；[a7ls flow_notes](<../a7ls/flow_notes.md>) 第 122 行的 `c000bbf4`／`c000bbf8` 是偏移错写，**不得采用**；本支直接复核了 `c0003bb0`、`c0003bf0`、`c0003bf4` 等实际起始和结束；部分 `a7ls/inspect_rom.py` 是旧路径的局部探索脚本，不将其中旧基址或输出充作本轮证据 |
| [bios_full](<../bios_full/report.md>)、[trusted-ARM 源码脚本](<../trusted_arm_literals.py>) | 查已解 B 的分段与 137 路径；旧文有不同局部基址命名，重点看本支重新对齐的 8 项跳板、BX 桥、f65c、35022。旧 `0xf65c` 的长度/基址混用不用于后续链接 |
| [lowimage_full](<../lowimage_full/COVERAGE.md>)、[clarify_residual](<../clarify_residual/REPORT.md>) | M 外层 CRC 覆盖、BIOS/内核压缩成员、零尾；已注明的非标准/候选切分与非完整解包，不用作完整装载图 |
| [tasks_elf](<../tasks_elf/README.md>)、[arm_elf](<../arm_elf/README.md>)、[round2_elfmap](<../round2_elfmap/report.md>) | 139 个头仅形状分类、部分 PH/入口和错位节表分析；不等于完整对象、全局 reloc 表、独立可链接库数量 |
| [modules_core](<../modules_core/README.md>)、[modules_io](<../modules_io/report.md>)、[modules_inner](<../modules_inner/report.md>)、[upperimage_full](<../upperimage_full/report.md>) | 核心 CRC/校验、外设线索、UBI/UBIFS 形态；模块名和外设标识不强行转换为实机硬件 ABI；具体机器码及未知以上述范围为准 |
| [clarify_params](<../clarify_params/cc_binding_notes.md>)、[tasks_params](<../tasks_params/README.md>) | 明确记载固定参数数据及消费者未闭合，尚无足以推导 ISP/校准寄存器地址的跨层证据；不能用资源内数值当 MMIO |
| [打包镜像与 BIOS 材料](<../j501_parts/manifest.json>)、[已知内核配置](<../j501_parts/J501-A7LS-688.kconfig>) | 可追溯的原片、解压件及配置；按种类读取。版本、所用编译选项与实机运行配置不由文件名自动确定 |

**可复跑边界：**在本交付目录执行 `C:/Users/yp/AppData/Local/Programs/Python/Python312/python.exe -I -B check_abi_evidence.py`，只打印并静态断言；附加 `--update-evidence` 才重写本目录的 `evidence.json`。脚本只读两个样件并用于比较的普通内存解压，无构建、仿真或设备调用。前任报告里的记录保持原样；本支取证更正、证据不足和版本冲突以原物复算为准，未改动前任交付、工具链或原固件。
