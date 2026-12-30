# J501C 独立静态分析（仅作对照，非用户实际设备 J501）

输入（只读、未改名、未解压、未运行）：`C:/Users/yp/AppData/Local/Temp/firmware-readonly-vci46nf4/AmbaSysFW.bin`。
49,843,616 字节；SHA-256 `525ca02845a09063af73ee20d2f1d4045630863dc3e46ca1090c8484030793cf`，本次重算一致。

> 用户实际设备为 **J501**。此报告中的地址、字符串、ROM/init 线索及应用功能只属于 **J501C** 的这份样本。不得将其固件基线、波特率、console 参数、寄存器定义、业务映射、物理接口或不兼容性移用于 J501；也不代表对 J501 的分析失败。

## 1. 结果

- **已证实**：这是含真实 A32 代码的 ChaCha 引擎实现，并含 Bootloader/native SDK 与 ARM/Linux 相关的数据及字符串；BSP/构建资料不能当作 J501C 实机行为。ARM 入口指示为 `0xa0001000`。内部地址转换、段装载以及哪些字节使用什么处理，尚未闭环，因此不能把整份文件当普通 A32 ELF、普通压缩包或已确认加密的容器。
- **已证实能怎样反汇编**：按文件偏移对齐读取 A32，下方三个短窗口可原生、连续、非随机地反汇编。这只证明该偏移的逐字指令可解读，不证明 `file = VA - 0x9fffab80`，也不证明存在由入口到该处的有效执行路径。
- **未证实**：UART controller 初始化、寄存器写入、UART clock source/输入频、divisor、波特率或默认启用 console 的输出端点。没有充分的调用链证据能从任一候选片段追到上述行为。没有把字符串 `115200` 当作配置证据，因它只在疑似压缩块中的孤立字节串出现。检索 `9600/57600/115200/230400/460800/921600` 的普通 ASCII 形式，仅在 `0x2586b9a` 发现一个孤立的 `115200`，周围不是正常串口配置、命令行或初始化文本。

## 2. 可复核的最小证据（原生小端 A32）

下面均为**固件文件偏移**和**假设基址+偏移的 Capstone VA**，而非已知物理地址或实际设备寄存器映射。

### 头与入口

| 文件偏移 | 原始 hex（LE字读法） | 解读 |
|---|---|---|
| `0x0` | ASCII `BSP_CHICONY_501C` | 文件本身写有产品标识，并在 `0x4ae6d0..` 等附近另有应用资料；不用于推断当前 J501 |
| `0x24` | `00 10 00 a0` | LE `0xa0001000` |
| `0x10c` | `00 10 00 a0` | 同一值再现，不能替代装载表验证 |
| `0x1fc` | `40 00 00 ea` | LE跳转 `b #0xa0001100`；若从映射入口理解，仅说明前移4字节处的相对目标，不自动将文件 `0x1fc` 定义为实际入口 |
| `0x200..0x217` | `05 00 00 ea / 15 00 00 ea / 15 00 00 ea / 25 00 00 ea / fe ff ff ea / 34 00 00 ea` | 可连续解码为向量形式的 A32 分支，后跟 LDR PC 风格片段 |
| `0x200` | `05 00 00 ea` | `b #0xa000101c`（假设文件映射入口 `0xa0001000`） |
| `0x218` | `dc f0 9f e5` | `ldr pc, [pc, #0xdc]`；候选literal地址 `0x2fc`，不是已确认重定位值 |
| `0x21c` | `c0 00 0c f1` | `cpsid if`；后接 `ldr sp, [pc,#0x1ec]`、寄存器/栈保存等 reset 风格代码 |
| `0x238` | `0e 10 a0 e1` | `mov r1, lr`；`0x240` 恢复状态；尚未追到控制台逻辑 |

这是 ARMv7-A 风格的复位/异常向量代码（`cpsid if`、`mrs`/`msr`、`spsr`）；仅凭这些不能唯一识别主 SoC，更不能推断用户主板的芯片。

### 片段 A：`0x5dd00` 附近

取假设 VA `0xa05afd00`；这只是将文件偏移线性对应到该基址的**试验基址**。证据证明所取偏移的指令及相对分支字段，不证明全局映射。

```text
file 0x5dd00  VA a05afd00  e58d402c  str   r4, [sp, #0x2c]
file 0x5dd04  VA a05afd04  e58de030  str   lr, [sp, #0x30]
file 0x5dd08  VA a05afd08  e58dc034  str   ip, [sp, #0x34]
file 0x5dd0c  VA a05afd0c  e58d0038  str   r0, [sp, #0x38]
file 0x5dd10  VA a05afd10  e58d103c  str   r1, [sp, #0x3c]
file 0x5dd14  VA a05afd14  e58d2040  str   r2, [sp, #0x40]
file 0x5dd18  VA a05afd18  e58d3044  str   r3, [sp, #0x44]
file 0x5dd1c  VA a05afd1c  1500000a  beq   #a05afd78
```

附近还有可取连续小段核对的有序整数内容：`0x5e0f0` 为 `0b 0a 00 e3`（`movw r0,#0xa0b`），`0x5e0f4` 为 `05 10 a0 e1`（`mov r1,r5`），`0x5e0f8` 为 `05 20 a0 e3`（`mov r2,#5`）。多项常规 ARM 编码出现，但不能等同于得到了整个函数边界。

### 片段 B：`0x64840` 附近

此片段是**包含大量普通 ARM 字且形似位图计数**的函数窗口，未显示与串口的连接。假设布局起址 `0xa0065640`，因为 `file 0x64840 = 0xa0065640 - 0xa0001000 + 0x200`。

```text
file 0x64840  VA a0065640  e34a30a3  movt  r3, #0xa0a3
file 0x64844  VA a0065644  e0832200  add   r2, r3, r0, lsl #4
file 0x64848  VA a0065648  e592c024  ldr   ip, [r2, #0x24]
file 0x6484c  VA a006564c  e1b0c18c  lsls  ip, ip, #3
file 0x64850  VA a0065650  0a00000c  beq   #a0065688
file 0x64854  VA a0065654  e92d4010  push  {r4, lr}
file 0x6485c  VA a006565c  e592401c  ldr   r4, [r2, #0x1c]
file 0x64868  VA a0065668  e7d411a3  ldrb  r1, [r4, r3, lsr #3]
file 0x6486c  VA a006566c  e2032007  and   r2, r3, #7
file 0x64870  VA a0065670  e2833001  add   r3, r3, #1
file 0x64874  VA a0065674  e011221e  ands  r2, r1, lr, lsl r2
file 0x64878  VA a0065678  12800001  addne r0, r0, #1
file 0x6487c  VA a006567c  e153000c  cmp   r3, ip
file 0x64880  VA a0065680  1afffff8  bne   #a0065668
file 0x64884  VA a0065684  e8bd8010  pop   {r4, pc}
```

可复核控制流：暂设入口 `0x64854`，上述分支/循环落到 `0x64868`，`pop {r4,pc}`。只能据此辨认位循环，不能从它得出 UART 初始化、波特率或默认 console。标志 `0x64850` 后恰用 `0x64854` 为入口，暗示序列不是单纯统一对齐；不要以“看起来连续”修复字节。

## 3. 与 UART/console 直接相关的静态证据

| 文件偏移 | 证据（原始文件可读，偏移为起点） | 能支持的结论 |
|---|---|---|
| `0x2054a83` | ASCII `ambarella_console_init`，实际可执行符号名前缀 `serial_` 位于 `0x2054a7c` | ARM/Linux serial 符号或调试符号名存在，且紧邻 `serial_ambarella_receive_chars`、`serial_ambarella_irq` 等名称；非运行证明 |
| `0x20548a4` 附近 | ASCII `serial_ambarella_resume`、`serial_ambarella_suspend` 等相邻串 | 参考 ELF 调试名称的样本；未证实完整 ELF 可直接加载或字符串表稳定 |
| `0x20eebfb` | 完整 ASCII 路径 `/linux/drivers/tty/serial/ambarella_uart.c` 的尾部；源码路径起点 `0x20eebfb - len('/linux/drivers/tty/serial/ambarella_uart.c') = 0x20eea15`；该完整路径包含 `/media/.../A25_release_build/ambalink_sdk_3_10/linux/drivers/tty/serial/ambarella_uart.c` | 出现的源码资料为 AmbaLink SDK 3.10；不用于推断 J501 的芯片/构建 |
| `0x20f2f53` | `serial/ambarella_uart.c` 和 `0x20f2f5a` `ambarella-uart`；附近有 UART remove/no mem/no irq/Invalid uart ID 等文字 | 支持内有串口驱动字符串，而不是单一偶然关键字 |
| `0x20f2fd6` | `serial/serial_core.c`；`0x20f324c` 串有 `serial_core`，`custom_divisor`、`uartclk`、`iomem_base` 等标志 | 存在串口驱动参考材料，并非已解析的 SoC 寄存器/分频公式 |
| `0x20c5d4c` | `console`、`earlycon` 字样与相邻启动/`Linux Kernel Cmdline: %s`、`AmbaLink: cmdline: %s` | 参考构建中有大量内核和 Ambalink 输出文本；**未发现实际 commandline 的具体值、串口号或波特率** |
| `0x5a4d7b` | ASCII 日期 `(Wed, 11 Nov 2015)`，同处有 `ARM C/C++ Compiler` | 可交叉证实旧编译资料，非当前 J501 日期或版本 |
| `0x4ba04c` | `Uart:\t\t%d` | 仅一个状态/调试显示串，没有值、类型或关联调用链 |
| `0x2586b9a` | 高熵区内 `115200`；邻接 `magic` 等非配置片段 | 不作为波特率或默认 console 依据 |

在本次全文件 ASCII 检索中，上述 `serial/ambarella_uart.c`、`serial/ambarella_receive_chars` 等位于约 2 MiB 处；普通文本不足证明原文件尾部 SquashFS、内核、驱动版本各自完整或被真正加载。**本报告不对解压、哈希/解密算法、寄存器或端口下结论。**

## 4. 映射和片段可信度如何分级

1. **已证实**：样本 SHA-256；`0x0` 标识；header 的 `0xa0001000` 值；`0x200` 处可连续反汇编的 ARM vector/reset 风格代码。入口的 raw byte 解释默认是 LE；简单把同一小端读数在 BE 解码因谓词地址位可能偶然相同，不能据此得出字节序。
2. **强候选、未闭合**：由 `0x200` 线性对应一个 ARM 空间；可读指令、常见 `mov r?, #imm`/load-store 宽度及 `0x63840` 附近连续样例与 ARM 相符，但映射未由 loader 证实。简单 `file + 0xa0001000 - 0x200` **不**能把已见的候选串口/应用引用的 `0xa0...` 值大范围准确回指可读字符串，因此不能靠它称定所有符号或调用关系。不能推断页、分段、对齐或未见的地址转换。
3. **不能闭合的控制流**：首个片段 `0x5dd1c beq #0xa05af5a4` 的目标位置不对应上述线性关系的整字地址；返回值、循环、节边界、字重排均未充分核实，不能标为“主启动入口”“已恢复函数”或将其调用图表当作可靠启动路径。
4. **未证实**：高熵区与可见字符串之间的算法归属。扫描存在短魔数但不足以从样本中选择唯一解码器；不把“魔数出现”视作可成功解包、加密或解密成功的证据。文件原始证据仅做静态读取，未解包或执行。

## 5. 已保存的独立复核材料

- `verify_notes.py` / `verify_notes.log`：从上述绝对路径的原始二进制逐字读取、核验指定 SHA-256，输出小端头数据、入口从 `0xa0001000` 的 A32 反汇编，以及 `0x5dd00`、`0x64840` 两片段的原字节、VA、助记符和操作数。标记 `-> VA` 的跳目标是线性试验基址下由 ARM 指令位域计算出的值，不是已知文件偏移或已验证装载目标。
- `headers.json` / `headers.log` / `strings.tsv`：头字段、哈希校验、1 MiB 分块信息熵、直接 ASCII 串清单（含邻接偏移及内容；不是“全部为有效文本”的声明）。
- `inspect_headers.py` 和其他 `scan/check/static` 脚本为探索过程与负结果留档，不能替代最终 `verify_notes`；早期尝试猜测字重排但未获得全局可校准映射，不计为结论。

Capstone 5.0.9 仅作为静态反汇编器。复核入口与代码字时用明确的读文件偏移和给定 VA，未加载可执行镜像、未启动虚拟执行器、未刷写、未连接设备、未从报告得出物理引脚接法。
