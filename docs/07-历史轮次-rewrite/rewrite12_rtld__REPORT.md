# rewrite12_rtld｜动态 ELF 的实际结构、入口与静态边界

归属 `tree-22686783e2164a4f`，key `platform-contract`，只写本目录。只读[原片](D:/360行车记录仪/analysis/j501_parts/A7LS-Firmware.bin)、做字节拼接、ELF 结构与 Capstone 反汇编；无联网、文件系统挂载、ELF 导入/加载、程序/内核 Stub 执行、仿真、刷写和设备访问；未设计相机或谷歌算法。**加载器候选字节结构可达，不等同于 J501 已运行或本恢复件可执行。**

## 1. 正确定位与身份

原片 48,369,664 B，SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24c4c5c677268dad`。取文件物理偏移 `p` 的真实 type1 记录（`+20`），以 `+24` 的 LE32 ino133 与 `+28` 低 24 位块号匹配；`+28` 高字节不是上一轮试读误用的全字常量。`+16` 是 4144 B 的节点总长；`+32` 原始值为零，不应据此切片。`+40` 为实际文件块长；`+48` 起为该块字节，不包含下一节点或节头副本。前 32 块各 4096 B，尾块 3244 B，33 块拼接恰为 **134,316 B**，ELF SHA-256 `4a7b36b943f56c46931eecb0bda2af695686ebf86899eb3ccd7a2bb6d2ac77e1`。首个物理节点 `0x1ac8d90`，首块内容 `0x1ac8dc0`；尾节点 `0x1aea2b0`，尾块内容 `0x1aea2e0`。这里不重新导出可运行文件，节点逐条数值及内容摘要见[结构证据](ELF-STRUCTURE.json)；[静态脚本](rtld_static.py)只返回内存字节、写证据 JSON。

`ld-2.17.so` 是目录定位线索。ELF **自述**包含 DT_SONAME `ld-linux.so.3`，`.gnu.version_d` 名为 `GLIBC_PRIVATE`、`GLIBC_2.4`，`.gnu.version_r` 需要 `GLIBC_2.4`、名 `ld-linux.so.3`（不是这一份文件另列的外部共享库依赖）。静态版本有 2.4，不单凭目录 `2.17` 或同一上游的推测替代 ABI 证明。

对 33 个完整节点尝试以 `zlib.crc32(f[p+8 : 下一已匹配节点起点−4])` 对 `p+4` 复算，得到 0/33 匹配；其中前块观察到附加下一节点头长，也不断言这是全部 CRC 规则。本轮未恢复可证明的全片校验语义，故原字节可读、拼装结果字节身份确定，**不等于已通过 UBIFS 内容校验/提交验证**。所有块的 `+44` 为 0，与各自实际内容 CRC32 不同，不能该字段作内容校验值或认定坏块。

## 2. 程序头、节表与自述动态信息

- ELF32 LE，`EI_CLASS=1`、`EI_DATA=1`、`EI_VERSION=1`、ABI 0；`e_type=3` ET_DYN，`e_machine=40` ARM，`e_version=1`，`e_entry=0xe30`（低位 0，Thumb ELF 入口采用奇数标记的通常约定与此处字面值不同，未把它直接注释为 A32 函数），`e_phoff=0x34`，`e_shoff=0x20964`，`e_flags=0x05000202`（EABI4/soft-float 标记），`e_ehsize=52`、`e_phentsize=32`、`e_phnum=6`、`e_shentsize=40`、`e_shnum=21`、`e_shstrndx=20`。
- 6 个程序头位于文件 `0x34..0xf3`：PT_ARM_EXIDX（0x70000001）、PT_LOAD（flags=5 RX，文件/虚拟 0，大小 `0x1f7cc`，对齐 `0x8000`）、PT_LOAD（flags=6 RW，文件偏移 `0x1fd48`、虚拟 `0x27d48`、文件大小 `0x788`、内存大小 `0x1598`、对齐 `0x8000`）、PT_DYNAMIC（文件 `0x1ff44`、虚拟 `0x27f44`、`0xb8` 字节、align 4）、PT_GNU_STACK（flags=6）、PT_GNU_RELRO（文件 `0x1fd48`、虚拟 `0x27d48`、`0x2b8` 字节）。这些值是**文件声明**；只做边界与表跨度阅读，未实际重定位或作内核加载证明。
- 有效节表内已读到 .dynsym（文件 `0x288`，`0x1c0` B，29 项，每项 16 B）、.dynstr（`0x448`，`0x185` B）、.gnu.version（`0x5ce`，`0x38` B）、.gnu.version_d（`0x608`，`0x5c` B）、.gnu.version_r（`0x6a8`，`0x14` B）、.rel.dyn（`0x664`，`0xb0` B，22 项）、.rel.plt（`0x714`，`0x30` B，6 项）、.plt（`0x744`，`0x5c` B）、.text（`0x7a0`，`0x1ad30` B，16 B 对齐）、.rodata（`0x1b4d0`，`0x3c58` B）、.ARM.extab/.ARM.exidx（`0x1f128`，0x144 B / `0x1f26c`，0x560 B）、.data.rel.ro（`0x1fd48`）、.dynamic（`0x1ff44`）、.got（`0x20000`）、.data（`0x20058`，0x830 B）、.bss（`0x20888`，0xd8 B，NOBITS）、.ARM.attributes（文件 `0`，`0x20888`，0x2d B）。完整数值见 [ELF-STRUCTURE.json](ELF-STRUCTURE.json)，而非用扁平二进制偏移替代虚拟地址。
- **边界缺口**：最后一节头从文件偏移 `0x20c84` 开始，文件末尾仅到 `0x20ca3`，对该处完整 40 B 表项不足一行；`0x20c88` 起能看到 `.shstrtab` 字样与部分节名字符串，且 `.shstrtab` 的偏移引用不落在本件完整字节范围内。可确认表目、名称和索引至前 20 项；不能声称全 21 项节表、末节头或字符串表已成功恢复。它不否定此前表项和两个 ELF 头的读取，不证明真实文件损坏或未完成恢复；可能是 UBIFS 文件体积字段、压缩/稀疏或附加状态，未证实任一原因。

## 3. 可从文件支持的接线、结构与代码

1. **不依赖加载器操作的自述导出**：动态符号表 `.dynsym`（文件 `0x288`）27 个导出，另有 `GLIBC_PRIVATE`/`GLIBC_2.4` 两个未定义版本占位项（这里仅计记录，不当作已解析绑定）。例如 `_dl_debug_state` 位 `0x1010c`（st_value 只给位，不擅自设加载基址），`_dl_mcount` `0x11770`，`_dl_rtld_di_serinfo` `0x909c`；`_dl_allocate_tls`、`_dl_tls_setup`、`_rtld_global`、`_dl_make_stack_executable`、`__tls_get_addr` 的名称来自实际 `.dynstr`，不只是字符串巧合。可见导出用于动态链接器与线程 API 接线，未据此声称哪一个符号在目标板成功绑定。
2. **标准动态元数据与 GOT/PLT 指向**：`DT_SYMTAB=0x288`、`DT_STRTAB=0x448`、`DT_GNU_HASH=0x1b0`、`DT_PLTGOT=0x28000`、`DT_JMPREL=0x714`、`DT_PLTRELSZ=0x30`、`DT_PLTREL=17`（R_ARM 相对重定位）、`DT_REL=0x664`、`DT_RELSZ=0xb0`、`DT_RELENT=8`、`DT_VERSYM=0x5ce`、`DT_VERDEF=0x608`、`DT_VERDEFNUM=3`、`DT_VERNEED=0x6a8`、`DT_VERNEEDNUM=1`。在 `.dynstr` 可读 `GLIBC_2.4`、`GLIBC_PRIVATE`。`.rel.dyn` 22 项含 19 个 R_ARM_RELATIVE（类型 23）、2 个 R_ARM_GLOB_DAT（类型 21）、1 个 R_ARM_ABS32（类型 2）；`.rel.plt` 有 6 个 R_ARM_JUMP_SLOT（类型 22），对应 .got 高位区（如 `0x28020` 到 `.dynsym[7]`，解码为针对 `malloc` 的 JUMP_SLOT，`0x2800c` 到 `_dl_mcount`）。这是按 R_ARM 现场编码的标准表结构，**不是已写入、成功解析或可执行**。
3. **真实 Thumb 入口分支**：Capstone 在 RVA `0xe30` 解码 4 B：`e30 adr r0, #0x250`、`e32 b #0x974`；后者 Thumb-2 编码 `b.w` 到达 RVA `0x974`。真实文件偏移同样为 `0xe30`（典型约 4 KiB 内代码），这处字节在 `.text` 的可读范围内。`0x974` 的独立 Capstone Thumb 解码显示 `ldr r4,[pc,#0x64]`、`add r5,pc,r5`、`add r4,pc,r4`、`mov r0,#2`、`mov r1,r5`、`mov r2,r4`、`bl 0x10700`，随后是异常入口附近的 `mov r0,#0x7f` 指令；指向**系统调用桥**而不是可称已执行的 `_dl_map_object`。`0x10700` 的**系统调用桥概念**可由标准前导代码和数字 2 对应 `write` 佐证，但本轮未核对该系统调用目标的完整指令，因此不把这部分仅以反汇编命名。此处也不负责推导内核 stub、AT_* 的实值、环境或本次调用的参数内容。
4. **PLT 探路**：文件偏移 `0x744..0x79f` 可读 PLT 桩（第一项有 PUSH/PC 加载间接读 GOT，后续若干桩加 PC + GOT 大偏移后 `ldr pc`）。仅是标准桩结构与 `.rel.plt` 静态链接表，足以解释靠 GOT 接续下一层的设计；动态加载器实际何时、以哪条路径反写那些表项，没有静态运行结果。

## 4. 未闭合问题与下一步可验证范围

- 未证明 Linux/UBIFS 权威提交与版本选择、CRC 范围、ET_DYN 的运行基址、映射、写入 GOT、调用 `PT_DYNAMIC` 初始化/导出。
- 未用同一 ROM 调用的加载器输出、进程状态或板测日志；本件自述加载器身份、ABI 标志、动态表与入口存在，不证明实际 J501 内核使用了它。入口反汇编说明某处可以到达的桥式指令，**不是已观察 J501 执行或标准动态链接完成**。
- 下一步若继续恢复，应取得完整与 CRC 一致的索引版本、核对末尾节表及名称表体积/存储模式，再独立验证桥到内核参数和后续控制流；不能用其它版本 glibc 对全段补写以闭合本案。当前不改写固件、不从头重写完整 ELF，不扩展到依赖或相机/算法。

证据：[ELF-STRUCTURE.json](ELF-STRUCTURE.json) 保存块摘要、跨度、程序头、已读节表与各自地址；[rtld_static.py](rtld_static.py) 只作静态分析/证据写出，非可执行恢复工具或完整加载器实现。
