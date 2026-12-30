# 第十二轮库与导入：有限原字、供体候选与失败退出

树 `tree-4d9550d543b57650`，共享任务 `task-96`（`round12-library`）。只写本目录；只读[原片](../j501_parts/A7LS-Firmware.bin)和既有证据，未改旧证。本轮 PowerShell 取得原片 **48,369,664 B**、SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24c4c5c677268dad`；新脚本成功字与 [v14 输出](check-v14.stdout.txt)亦打印此源 SHA 和 [v14 原始退出 1](check-v14.exit.txt)。脚本失败，不能将任何一次探索输出当完整验收或最终整脚本通过。**不执行、不加载、不映射 ARM/固件，不访问设备，不写出 ELF、库或磁盘映像。**

## 1. 可供后续复用的实际槽和库名

- 读取了[第十一轮符号报告](../static_round11_symbol/REPORT.md)与[ELF边界报告](../static_round11_elf/REPORT.md)、R13、R15、R46/R48 和旧恢复依赖清单。**旧加载器本身在 JMPREL 中的符号与 R15 的 v213 读程序是不同 ELF 的不同槽。** R11 G `0x714/0x30` 的六个槽为 `0x2800c..0x28020`；按连续 8B `(r_offset,r_info)` 和 `r_info>>8` 识别，`(0x2800c,0xc16)` 对应符号 12/`__libc_memalign`，而真正 `free` 对应 `(0x28020,0x716)`、符号 7；`malloc` 是 `(0x28010,0x1616)`、符号 22。旧 G 文件初字为 `0x744`，不是库地址。对比[旧加载器实测](../static_round11_symbol/runtime-v10.stdout.txt#L50-L61)和[旧 R48 更正](../static_round8_plt/REPORT.md#L7-L10)；不要再把 `0x2800c` 叫 `free`，也不要把 `0x28008` 与 `0x28068` 混成一个槽。R13 自述源码中有 `malloc` 等入口、内部分配器及 `svc` 候选，但这既不等于 `JUMP_SLOT` 已解析，也不等于旧库文件完整或已装入。
- **v213 可用的具体 8B 记录**（R15 原字节摘录）：`(0x11e00,0x216)`→符号 2 `strcmp`；`(0x11e04,0x416)`→符号 4 `fopen`；`(0x11e08,0x516)`→符号 5 `fflush`；`(0x11e0c,0x616)`→符号 6 `free`；该文件 `.dynsym` 的同名项 `st_value`（不是供体）分别为 `0x86c8/0x86d4/0x86e0/0x86ec`，均落在同一 ELF 的 PLT 候选区域。`(0x11e54,0x1d16)` 对应符号 29 `abort`，不是所有记录都按槽序映射到相邻符号。[原表及符号摘录](../rewrite15_abi/abi_focus_stdout.txt#L6-L9)和[R15 说明](../rewrite15_abi/REPORT.md#L37-L45)可复核。R46清单为文件级数据；这些记录自身不能证明该工作簿中对应 GOT 文件字的最终值、实际动态解析与返回。
- **v214 同一槽表的局部复核**：`(0x13b70,0x616)`→符号 6/`fopen`，`(0x13b74,0x716)`→符号 7/`read`，两槽已由[R48后有限读取](../par118_update/REPORT.md#L21)与[清单](../rewrite46_elf_static_imports/imports.json)交叉支持。`(0x13b78,0x816)` 对应 `free`，不能拿 `0x13b70` 一次推导替它命名。v214 `.rel.plt` 在 `0x624/0xc8`，`.dynsym` 在 `0x230/0x1f0`；R15 记录的旧 `e_shoff` 不是新文件布局。**名字与槽号已经核对，不是已找到同库 ARM 函数体或其被调用证据。**

## 2. 两个候选供体/依赖的有限检验

1. **加载器自述的 `__tls_get_addr` 不能直接作为 v213/v214 的 TLS 供体。** R11 `G` 中 `DT_JMPREL` 项 `(0x28014,0x1416)` 的符号端由动态表可读为 `__tls_get_addr`，版本序为 2；同一份 ELF 符号表还给出一项同名定义。此前提是它们已建立，并非本轮把表写满重解。v213/v214 的 R46 `libgcc_s.so.1` 需求、`GCC_3.5` 版本标签和R18版本关系并不包含上述旧加载器六槽。**未取得同一 armhf/EABI 的动态库文件或版本导出匹配，也未读出旧 `ld` 定义项完整的 `st_info/st_other/st_value` 与版本要求闭环；不得仅凭同名，把定义地址注册给运行中另一个程序，或把 `libgcc_s.so.1` 认作 `__tls_get_addr` 提供库。** [R11报告第2–4节](../static_round11_symbol/REPORT.md#L13-L38)和[R18版本核对](../rewrite18_elf_versions.json#L4-L36)分别只支持本文件和应用程序的文件级声明。
2. **有具体 `libc.so.6`/`libgcc_s.so.1` 原片恢复线索，并不等于取得供体。** [原文依赖清单](../WAIST11-RECONSTRUCTION-DEPENDENCIES.md#L5-L10)把 inode71 的 `libc-2.17.so`（307块，1,254,532 B）与 inode137的 `libgcc_s.so.1` 分别给出；[R11 loader](../rewrite11_loader/REPORT.md#L7-L9)对 inode71另给“235个同 inode 节点、其中71个相同头长”的观察，不能直接把235块的候选值都当作同一个 `307块` 文件的字节。[原恢复说明](../WAIST10-RECOVERED-ELFS.md#L11-L21)还区别 `libutil-2.17.so`、`libnss_files-2.17.so` 自述 SONAME，前者常被依赖名为 `libutil.so.1`，另者 `libnss_files.so.2`；它们只是恢复样本。**未选定 inode71/137 的完整、版本一致的字节集，未取得它的动态导出、`st_value`、版本映射、加载基址及满足 `fopen` 或 `GCC_3.5` 的证明。** 文件名中 `2.17` 不替代 ABI 验证，不把原库恢复线索记作已验收供体。

## 3. 本轮脚本的实测结果及封存条件

[检查稿](check_library.py)只定位 r11 的33叶、r46的3叶/5叶，按原片 `+48` 原始载荷串接于内存；依此打印的 v213/214/133 长度和 SHA-256 依次为 9140/16672/134316 B 和 [v14打印的三项摘要](check-v14.stdout.txt#L5-L7)。当前脚本不是全 ELF 合规器；**最终 v14 在题头之后真实退出 1**，[stdout](check-v14.stdout.txt)显示源 SHA及 v213头字/`e_type=2,e_machine=40,e_version=1,e_flags=0x5000202`；[stderr](check-v14.stderr.txt)指向符号数组的 `unpack_from`：读址打印中的值超出当前 9,140 B 缓存。该结果是本轮主机脚本解析状态，**不据此说原片/ELF损坏，也没有用改变范围、填充零值或放绿灯的方法宣称成功**。v1 是原片引脚拼写失误；v2–v14 是脚本解析/边界/预期未过；v14仍为实测原片读入和题头局部事实，不是符号表的完整重放。此前几次只读探针出现与同次正文推导不同的字典/列表值；这些临时值未作结论。保留原日志，不再追加尝试。

按 lead 要求已停止脚本扩写、没有追绿。**尚未以新脚本重放四个 `v213/v214` 槽到短桩的最终实算，也尚未重放同一新解析内的强制等值验证。** R15/R48已有局部的槽与符号字段；它们能提示候选写槽，但不能替本轮提供成功的新端到端。未产生真实库导出成功、完整依赖闭包、目标调用/返回、新可执行件或恢复条件。新的供体与运行依据需另行有界核验。
