# R45｜两份 ELF 的文件级表项和未解析接口（静态）

归属 `tree-22686783e2164a4f/platform-contract`。只读[原片](../j501_parts/A7LS-Firmware.bin)；不改写、运行、装载、仿真或刷写，不接触设备。原片 48,369,664 B，PowerShell SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24c4c5c677268dad`。本目录的未完成脚本和试验不是装载器、构建件或通过验收的程序；以下均是由原片独立读取的静态文件数据。

## 1｜确认文件范围与格式，但不可把文件级重定位称为运行状态

沿用[原片节点定位](../rewrite10_elf/REPORT.md)和[两个文件的实际脚本体](../rewrite16_app/REPORT.md)。八个 type 1 块各以 F+`q` 节点的 `q+48` 为内容，载荷长 **从 `q+40` 读**；节点总长 `N` 从 `q+16` 读，是头起点到下一节点边界的长度，CRC 对整个 `[q+8, q+N)`，不是 `q+8+N`。核对后，213 的三块在 F+`1ca1100/1ca2130/1ca3160`，9140 B；214 的五块在 F+`1ca3630/1ca4660/1ca5690/1ca66c0/1ca76f0`，16672 B。这是有限八个原片节点的静态读取，不证明任何有效挂载或运行过程。原片内容哈希与两对象块关联见[前轮完整读入记录](../rewrite16_app/REPORT.md)；本节重算的是 ELF 文件字节、节表边界和字段。

按已定位的 **文件内偏移**，两文件均为 32 位小端 ARM `ET_EXEC`，入口 213 为 `0x87d0`、214 为 `0x8838`，有各 8 个程序头、27 个节头（索引0为空节，25为 ARM attributes，26为节名字符串表）。两节表有 `.shstrtab`、`.dynsym/.dynstr`、`.hash/.gnu.version`、`.rel.dyn/.rel.plt`、`.dynamic`、`.got` 等。可读程序头的候选装载段为 `0x8000` 起可读可执行文件区及 `0x11cf8`/`0x13a5c` 起的可读写区；这仍是 **ELF 声明**，不是已分配内存、CPU 入口或重定位执行证明。例如 v213 的 `.got` 节自 `0x11df4` 起长104 B，文件区 `0x1df4..1e5b`；文件区在 `0x1e5c` 之后转入 BSS 等，并不存在把 `.got` 整段按原字节直接等长读入的“整个 GOT 初值表”。214 的 `.got` 从 `0x13b58` 起长116 B，同样不能以整表内存读取取代文件节区。

## 2｜符号、版本需求和重定位列出明确的功能接口

用节头的文件偏移、符号表链接和 `sh_entsize=16` 读取具名符号；版本索引节按16位条目读取。`.rel.plt` 共48项，其中45项有非零符号索引；v213共22项、21项非零，v214共25项、24项非零。两者的 `.rel.dyn` 各一项，均为对 `__gmon_start__` 的弱符号条件引用。以独立读取的符号名和记录为准，不把节总数误当条目数。

- **v213**：`strcmp`、`fopen`、`fflush`、`free`、`signal`、`ftell`、`readlink`、`fwrite`、`usleep`、`strcpy`、`fread`、`getenv`、`malloc`、`__libc_start_main`、`strlen`、`memset`、`fclose`、`sprintf`、`atoi`、`fseek`、`abort`。另有两项文件重定位：`stdin` 指向 `0x11e68`，`stdout` 指向 `0x11e6c`，符号表中分别索引19和22，构成可分别观察的数据位置，不是普通函数跳板。动态符号表有30项，除空项和有索引的项外，也可见 `__aeabi_unwind_cpp_pr0/1`、`_ITM_deregisterTMCloneTable`、`_Jv_RegisterClasses`、`_ITM_registerTMCloneTable` 等零值符号；可见索引计数不等于全系统已决定其解析值。
- **v214**：`strstr`、`strcmp`、`printf`、`fopen`、`read`、`free`、`fgets`、`strcpy`、`gettimeofday`、`getenv`、`puts`、`malloc`、`__libc_start_main`、`strlen`、`__isoc99_sscanf`、`strncpy`、`write`、`fclose`、`strtok`、`atoi`、`socket`、`abort`、`close`、`connect`。动态符号表31项，另有带索引的**弱 `__gmon_start__`**16处条件引用。

`.rel.dyn` 非零符号项的重定位类型为20（`R_ARM_COPY`），`.rel.plt` 非零符号项为22（`R_ARM_JUMP_SLOT`）；同表的弱项分别为21（`R_ARM_GLOB_DAT`）和22。它们的**文件值**常是模块内 PLT 槽、零或数据说明；不等于 Linux 运行地址。v213 `fopen` 的槽 `0x11e04`、v214 `fopen` 槽 `0x13b70` 与[上轮已验证的 PLT/GOT 读取](../rewrite16_app/REPORT.md)相符，符号需在运行时解析到各自库实现；`strcmp` 也是 v213 槽 `0x11e00`、v214 槽 `0x13b68`，不共享单对象假设。214 的 `stdin/stdout` 未列入这两张重定位表的具名非零记录，不能据 v213 的布局为它新增文件槽。

动态段的 `DT_NEEDED` 给出的二名都需要：`libc.so.6`，`libgcc_s.so.1`（两程序该段各240 B；分别按该文件的 `DT_NULL` 结束解释，不把标记后的原始字当成活动条目）。版本需求表按两节存放：**GLIBC_2.4** 对 v213 基础符号、**GLIBC_2.7/2.4** 对 v214，后者 `__isoc99_sscanf` 的版本索引是4而非普通基础3；**GCC_3.5** 对两者的 libgcc 版本约束。版本需求表记录的文件内库名依次为 `libc.so.6`（213：`GLIBC_2.4`；214：`GLIBC_2.7`和`GLIBC_2.4`），以及 `libgcc_s.so.1`（`GCC_3.5`）。这些是原片文件中的字段，哈希和标记值不称作运行时指针。这些名称和约束是文件接口要求，无法由此断言库文件在本固件中存在、被实际选中或 ABI 兼容。

## 3｜这些发现对完整固件仍意味着什么

两份文件是真实静态入口、接口与节布局材料；接口中的 `socket/connect/read/write` 与实际中某个控制流是否执行网络操作是两件事，**不能仅从导入清单证明有可用网卡/无线驱动或存在实际网络操作**。用户态重写可按真实的路径、格式、同步/资源边界另定合同，不能把单符号名称或一处字节复制当成完整再现功能。文件内符号值、PLT 候选跳转、动态段和可执行声明仍未构成完整装载链；ATAG识别、页表及候选FDT等歧义也未因本轮改变。

本目录[ELF表项提取脚本](check_tables.py)及其试验记录未验收，不据此声称已生成可复用解析器、完整依赖清单或个人可执行文件；[另一读取草稿](table_read.py)、[审计草稿](audit.py)也不计为验收产物。上面的具体数字和表项由对原片各块的独立偏移读取、节头和重定位字段交叉确认；对表范围、依赖闭包、内存布局和记录库实现的未闭不省略。有效根、驱动绑定、启动装载及恢复条件仍未证。原片只读，当前没有可刷写的整机新固件；相机框架和 Google 算法接入尚未开始。
