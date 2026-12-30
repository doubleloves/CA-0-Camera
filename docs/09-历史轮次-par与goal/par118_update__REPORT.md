# par118-update｜A32 文件读取调用候选与 TF 升级证据缺口

**封存范围。** `task-17 / tree-3ab6506eaac7220f`（以 lead 指派为准）。只读[主片](</D:/360行车记录仪/analysis/j501_parts/A7LS-Firmware.bin>)及旧报告，只写 `analysis/par118_update`。不执行、仿真、装载或调用原片指令，不访问设备/卡，不改原片、不产出固件。主片为 48,369,664 B，SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`；这是文件散列，不是刷机资格。

**结论。** 从先前确认为 Thumb 的 OTA 消息绕开，转向 R46/R49/R50 已找到的 v214 A32 对象。现有字节内存在 `RVA 0xb5c` 的函数候选、条件调 `0x7f4` 的 PLT 入口和基于字符的循环，回指 R49 的读取上下文；不过本轮没有证明真实的 `fopen`/`fgetc` 返回值，也没有证明其路径来自 `A7LS-Firmware.bin` 或 `D:\OTA_A7LS-Firmware.bin`，更没有接入 TF 升级文件读入者或写入者。**只能作为文件读取调用的定点入口线索，不是已验证的文件读取/更新流程。**

## 1. 文件边界：拼接、CRC 与 ELF 区域分别核实

- **文件拼接更正。** 依 R15/R28/R46 的旧叶记录，五个候选节点分别在 `q=1ca3630、1ca4660、1ca5690、1ca66c0、1ca76f0`；其 `q+40` 字段是 `4096×4+288=16672` B 的数据长度。本轮按 `q+48` 起取各段，拼接后的 SHA-256 与 R46 的 `f9dc954fb0fa4c1ee872efecde52e97ef88ebb7e3eebfadc2b38cf08e494a94c` 一致。**我的首次探针把 CRC 错写成 `q+8..q+8+payload_len`，漏了节点的 40 B 元数据，不能将这种不匹配当作损坏。** 改按整节点长 `n=0x1030×4+0x150` 校验 `q+8..q+n`，五枚 `q+4` 的静态存储值与按位取反的 CRC32 全部一致；[重新核算与逐节点数据](</D:/360行车记录仪/analysis/par118_update/node_crc_check.log>)。CRC 只证这些已定位原始窗口的内部一致性，不证有效提交、已挂载路径、UBIFS 树根或运行中的对象版本；节点标号与相邻区的其它版本未逐一核。

- **地址不是加载域。** 下表 RVA 仅为对象内文件相对地址。按 ELF 程序头，`p_flags=5` 的可执行段是文件 `p_offset=0` → `p_vaddr=0x8000`、filesz/memsz `0x3a5c`，故在“此对象被该段装入且无重定位”的假设下 CPU VA 才为 `RVA+0x8000`，本报告未实际加载或分配该页。[对象类型/偏移](</D:/360行车记录仪/analysis/par118_update/relocation_check.log>)及[初始大小段](</D:/360行车记录仪/analysis/par118_update/check_relocs.py>)。第 12 个节表项 `type=1`、file offset `0x838`、size `0x1ca4`，结束在 `0x24dc`，第 13 项另从 `0x24dc` 起；不是将 `0x24dc` 或任一文件位置直接当 RVA/VA。**旧 R53 的 RVA→文件约束有冲突（lead 指出 `/tmp` 字节不等）；本次使用明确 rva/offset 的读窗，未证明此对象在运行时的地址映射，亦不以它建立完整装载。**

## 2. 实际 A32 指令、调用条件和局部地址来源

[实际窗口和静态指令](</D:/360行车记录仪/analysis/par118_update/loop_check.log>)、[对应脚本](</D:/360行车记录仪/analysis/par118_update/check_loop.py>)。以下 `rva` 是文件内对象字段/代码地址，寄存器运算非机器状态。

1. **调用者。** `0xb5c` 是 `push {fp,lr}; add fp,sp,#4; sub sp,sp,#0x18`，入口 `r0` 保存至 `[fp,-0x18]`。`0xb84..0xb90`：从 `[fp,-0x18]` 载入 `r0`，从字池 `0xe1c` 载入 `r1=0xa4fc`，`bl 0x7f0` 后存返回值在 `[fp,-0xc]`。`0xb98..0xb9c: cmp r3,#0; beq 0xbec`；非零时 `0xba0: r0=0`，`0xba4..0xba8: r1=[0xe1c]; bl 0x7f0`，`0xbb4..0xbb8: cmp r3,#0; beq 0xbec`。两次都只有非零才能继续进入 `0xbbc`，依次把结果给 `0x7b4`、以 `len+1` 调 `0x790`、保存到 `[fp,-0x1c]`；其中 `0x790` 的旧 R46 名称“malloc”未单独静态复核，故这里只列调用入口和真实运算。`0xba4` 的第二次调用与 `[fp,-0x18]` 保存后的首个调用共享字池 `0xe1c`；该池按原始字节为 `fc a4 00 00`（`0xa4fc`），**不据此将该地址定为字符串首端，也不是假定的 NUL 字串函数参数或升级路径**。(前段由 [probe_reader.log](</D:/360行车记录仪/analysis/par118_update/probe_reader.log>) 核对；`probe_reader.py` 末尾的探索曾失败，没有采用其 `relocation` 断言或任何未通过的摘录。)

2. **有字符副本、循环和条件分支的局部调用。** `0x0a8c: ldr r1,[fp,-0x24]; bl 0x7f0` 把实际返回暂放 `[fp,-0x10]`；该路径是否成立依赖上节返回值。`0xaa0` 到 `0xb2c` 的循环头部从 `[fp,-0x14]` 取索引，`0xaac` 取返回数组基址；`0xab4` 载字串指针、`0xab8: bl 0x7b4`，`0xac0..0xac8` 用长度加 1 调 `0x790`，`0xad0` 写数组项。`0xae8..0xaec` 判新项非零，否则回到 `0xb2c`；非零时 `0xb08` **`ldr r4,[r3]`**，`0xb0c: blx r4`（第三次 `array[idx]` 的读取在 `0xb00`；前后只有引用链，没有以字符串首字冒充目标）。`0xb10` 把原暂存返回值作 `r0`，`0xb14` 给 `r1`、`0xb1c` 载 `r2=[fp,-0x24]`，**`0xb20: blx 0x7fc`**；`0xb24: str [fp,-0xc]`（`b3 20 a0 e1 0c 00 0b e5`，`mov r3,r0; str`）。`0xb48: bl 0x7b4`，`0xb50` 返回若失败为零；`0xb54: cmp r0,#1; beq 0xbbc; b 0xb24`，所以 1 继续上述下一项，其它非零走后续记录路径，零退出。上述静态路径中从未看见读文件字节内容到升级检查对象，`0x7fc` 也不必然按 C 字符串 ABI 使用：GOT 尚无绑定值，其名字与字符处理语义取决于未证的装载/库绑定。

3. **GOT 符号关系与边界。** R48 的澄清不能去掉：`add ip,pc,#0,#12` 不改变 `ip` 的数值；v214 `.got` 里最末字有写入，但 PLT 的初读和写回点是两回事。[静态三字组和预读/写入目标](</D:/360行车记录仪/analysis/par118_update/plt_words_check.log>)与[选出的 `R_ARM_JUMP_SLOT` 记录](</D:/360行车记录仪/analysis/par118_update/loop_check.log>)只核关系：`0x7f4` 的 `blx` 目标为 **`0x13b70`**，固定 `.rel.plt`（本节点 `0x624` 起）有 `r_info` 符号索引 6 / 类型 22，该符号 `st_name` 指向在固定符号字节串 `0x420` 起始空间中的 `fopen`。`0x7fc` → **`0x13b74`**，符号索引 7 / 类型 22 对应 `read`；**R46 的别处静态命名是另一个证据，不能把按名字猜的 `fgetc`/`getenv` 塞进实际条目**。`0x7f0` → `0x13b70` 读点/写入点，受字面量写入与不同 PLT 常式边界限制：本轮只确认 `.rel.plt` 有此项和在对应静态字处指定地址，**无实际库绑定、无读回版本**。当前节点自述 `.dynsym` link 有异常，本检查未按链接字段自动选用别处的同名表。`0x13b70`、`0x13b74` 为 `.bss` 类未分配文件字节、不能当库函数指针或“已成功打开”的字值。全部证据是静态字节字段、对应关系的局部核验，不证明库、运行时映射、权限、返回或整个 ELF 可加载。

## 3. 未闭合证据与封存

- **TF 升级的实际读取者仍未追到。** 未从已证 SD 分支把参数、对象 `P` 或实际选中的文件传到 v214，未用字符串名/地址相似代替数据传递。R66 的 16 字头检查、R67 的前缀调用族作为已有有限证据保留；未用错误 `24d658` 的 A32/Thumb 解读或 raw pool 当代码补本链条。
- **所需下一条可核证据**是具体调用/参数搬运（路径实参、文件句柄/缓冲、返回值或其对象）与 v214 初始资格之间的实地址来源和条件，随后是应用/分区请求、设备后端与成功/失败恢复的独立收据。没有设备读回、真实文件内容到检查器、写入、回滚或整机试验，不能推出原机升级步骤、成功或需刷机。

## 4. 复算和证据散列

使用工作区指定 Python `-X utf8 -B`；`check_nodes.py`、`check_loop.py`、`check_plt_words.py` 均只读原件和 Capstone 静态解码，未调用固件函数。`check_nodes.py` 最终退出 0；`check_loop.py` 最终退出 0；`check_plt_words.py` 最终退出 0。前两份成功日志分别标识节点和准确静态指令；第三份只标识若干已验证的三字组和算出的 IP/紧邻字地址，**列表中邻近字地址不是由 `LDR pc` 的静态表槽命中**；适用表项/符号陈述来自上节固定 `.rel.plt` 的单独读取。`probe_reader.py`、`check_relocs.py` 为探索草稿，含中途失败或未验证断言（例如 `.dynsym` link/整组映射）；其未通过输出不用于结论，不作为通过测试。

- [节点 CRC 原始输出](</D:/360行车记录仪/analysis/par118_update/node_crc_check.log>)、[节点复算脚本](</D:/360行车记录仪/analysis/par118_update/check_nodes.py>)。
- [v214/A32 条件与字来源](</D:/360行车记录仪/analysis/par118_update/loop_check.log>)、[完整窗口脚本](</D:/360行车记录仪/analysis/par118_update/check_loop.py>)。
- [PLT 三字组预读/写入算式](</D:/360行车记录仪/analysis/par118_update/plt_words_check.log>)、[复算脚本](</D:/360行车记录仪/analysis/par118_update/check_plt_words.py>)。
- 已知旧证据：[R46 导入表](</D:/360行车记录仪/analysis/rewrite46_elf_static_imports/REPORT.md>)、[R49 调用上下文](</D:/360行车记录仪/analysis/rewrite49_file_access_static/REPORT.md>)、[R67 OTA 读链未闭说明](</D:/360行车记录仪/analysis/rewrite67_dataflow/REPORT.md>)。均只读，报告间冲突处以上述明确独立核验及可复查限制为准。

**封存：小调用边与地址来源，不是 TF 升级完成或固件验收。**
