# J501 PRK BIOS 有界交叉校验

输入：`D:/360行车记录仪/analysis/j501_parts/prkbios_release.bin`，**J501 样本，不是 J501C**，819,200 字节，SHA-256 `1f25f1743d1efaec2305d08ca741c6ad63af150638966c22dc739688814e76f7`。只读静态反汇编，未执行、未仿真、未写样本。所用目录为 `analysis/tools/python`（不存在 `python.exe`）回退到既有系统 Python 3.12 + `analysis/.tools` 中 Capstone；没有改工具目录。

地址下文的 `C01A9900` 是按文件头字面量和图像前段匹配采用的 **载入 VA 模型**；偏移到 VA 的核验式是 `VA = 0xC01A9900 + (0x20000 + file)`（模型将 0x20000 个前导字算入图像；裸偏移与 VA 不能直接相减）；未对实物 RAM 或链接器 Map 测试。实际字节以文件偏移为准。

## 1. 0x0 ARM、0xf65c Thumb 及地址自洽范围

| 文件偏移 | 原始字节 / 模型 VA | Capstone 指令 | 可支持的结论 |
|---|---|---|---|
| `0x0` | `28 f0 9f e5` / `C01A9900` | ARM `ldr pc,[pc,#0x28]` | `0x0..0x1c` 8 条相同，均读各自的固定 literal：`(VA + 8 + 0x28)` 为 `0x30,0x34,...0x4c` |
| `0x20..0x2c` | `00 00 a0 e1` | ARM `mov r0,r0` | 四条 NOP，不是可调用函数边界；普通 ARM A32 LE 连续有效 |
| `0x30`、`0x34` | 原始字 `C01A9900`、`C01A8F5C` | 不执行 | 向量跳板表第 1、2 项，第二项正是 `C01A8F5C`；不是 `C01A9900` 加原始文件偏移 |
| `0x50..0x58` | `04 30 9f e5` / `03 30 8f e0` / `13 ff 2f e1` | A32 `ldr r3,[pc,#4]; add r3,pc,r3; bx r3` | 跳到由两字面量算出的 Thumb 后继。`0x5c` 的 `0x000aa5c1` 在 VA `C01A995C` 的读地址为 `C01A9964`；加法结果 `C0263F25`，Thumb 地址即 `C0263F24`。属于内部固定跳板，不是通向 UART/MMU 的证据。 |
| `0xf65c` | `70 b5` / `C01B8F5C` | Thumb `push {r4,r5,r6,lr}` | 采用该载入模型，从 `0xf65c` 开始**正常 Thumb 函数序言与连续体**，非仅猜测半字。 |

**`0xf65c` 的实际可证参数与产物**（不是重命名成 UART 或 MMU；没有设备行为验证）：

```text
file 0xf65c  VA c01b8f5c  70b5       push {r4,r5,r6,lr}
file 0xf65e  VA c01b8f5e  0d28       cmp  r0,#0xd
file 0xf660  VA c01b8f60  0446       mov  r4,r0
file 0xf662  VA c01b8f62  0d46       mov  r5,r1
file 0xf664  VA c01b8f64  0bdb       blt  #c01b8f7e
file 0xf666  VA c01b8f66  eb49       ldr  r1,[pc,#0x3ac]
file 0xf668  VA c01b8f68  7d22       movs r2,#0x7d
file 0xf66a  VA c01b8f6a  eba0       adr  r0,#0x3ac
file 0xf66c  VA c01b8f6c  fcf7b6f8   bl   #c01b46dc
```

- `r0` 进入后作为有符号比较值（`cmp r0,#13`、`blt`/`bge` 分路），同值保存至 `r4`。若 `r0 < 13`，后段有 `lsls r0,r4,#2` 后作为数组索引，并保存 `r5`（原 `r1`）的低 32 位到索引位置；没有在该路径再次写入 `r1`，故 `0xf67e..0xf684` 可见实际 `r1` 的数组写入。能否取 `<0` 索引、整个索引范围、`r1` 的类型/含义及该函数是否从 PRK/ROM 外部调用，都不能仅据此判定。
- `r0 >= 13` 路径先设置诊断调用参数，然后调用 `c01b46dc`、`c01b4644`、`c01b1eec`，之后回到返回块；这不是发现了一个新 MMU/串口入口。`r0=0..12` 的保存路径可读到 `0xf6b0` 的 `pop {r4,r5,r6,pc}`，早于该函数返回的 `movs r0,#0` 路径也可见。未做运行时测试。
- `0xf63c` 及 `0xf654` 在移位中间不是 Thumb 指令边界；`0xf63c..0xf65b` 的可见内容实际上可表现为从更早的 Thumb `bl` 尾部到 `0xf640` 新函数开头。单独以 `0xf65c - 0xf63c = 0x20` 推定“一命令 /四字”等不可靠。0xf654 起误作 Thumb 会成 `strh.w`，不能据此当新函数。
- `0xf666` 为 Thumb `LDR literal`。`Align(VA_of_next_pc,4)+0x3ac = C01B8F68+0x3ac = C01B9314`，对应 **file `0xfa14`**，原始 LE `e8 de 1a c0`（`0xc01adee8`），不能取同一带偏移表里下一字 `0xfa18` 的 ASCII。`0xfa14` 位于文件 `0x20000` 前缀之后，模型图像内偏移为 `0x2fa14`，其中 **加 0x20000** 是换算锚点。
- 同函数的 `0xf688`/`0xf690` 是指向 `0xfa38`/`0xfa40` 的两个 `ldr`。`0xfa40` 原始读数是 `5c 4f 33 c0`（`c0334f5c`），相邻字有小表 `c0334f5c, c0334f3c, 0x4040, c010f6b3`；`0xfa38` 是 `3c 0f 33 c0`（`c0330f3c`），附近另有 `0x4020`，并紧邻普通 ASCII `nftl init stg partition fail`。这至少说明字面量有绝对地址/带 0x20000 偏移的表项。该表地址与已模型化的 BIOS VA `C01A9900..C0270000` **不相交**，没有有效加载/重定位证据，不能武断换算这些表地址到本二进制，更不能把 `0x4020` 等读成某个外设寄存器。**局部常数池只在采信该 VA 模型时自洽；全局指针闭合未证实。**

结论：0x0 是 A32 低地址跳转/向量表，0xf65c 是有条件两参 Thumb 例程的强结构证据；首段固定 literal 自洽，后接字面量也有可识别指针现象，但两者不证明用户设备在此处运行、代码入口、外设寄存器或真实固件加载布局。

## 2. MMU/UART 源码路径：有真实诊断文字，未能闭合到具体例程

**原串不一致提示**：以下路径只有 `\src\init\mmu.c` 和 `\src\peripheral\uart.c` 的裸形若用 `/` 简化，它们不是样本里直接逐字节连续的 `/src/...` 路径（全文件 `/src/` 仅有 6 处；对应此处是 `\src\`）。长前缀包括 `...\build\prebuild_pba\pba\..\..\..\src\init\mmu.c` 和 `...\build\prebuild_pba\peripheral\..\..\..\src\peripheral\uart.c`；发现的是路径表，并非已经对应到具体错误输出或初始化逻辑。

| 文件偏移 | 实际诊断路径片段 / 字节证据 | 可证实范围 |
|---|---|---|
| `0xad641`（尾 `mmu.c` 在 `0xad657`） | `...\J501_PBA_system\build\prebuild_pba\pba\..\..\..\src\init\mmu.c` | 原始文件有 MMU 源码路径及此前 `_check_mem_attrib`/`check_mem_attrib`、数条代码/大小元数据；属汇编/模块的源码诊断材料，不是执行到 MMU 初始化的证据。 |
| `0xaf4ab`（尾 `uart.c` 在 `0xaf53f`） | `...\J501_PBA_system\build\prebuild_pba\peripheral\..\..\..\src\peripheral\uart.c` | 原始文件有 UART 源码路径；邻近 `peripheral\idc.c`、同表还有 `hal.c`、`log_uart_on(): This is invalid mode.` 等诊断串。看得到 `uart.c` 不代表实际串口初始化、波特率或默认控制台。 |

两个 tail 字符串各只有一处完整匹配；此前未找到直接的 4 字节指针指向两个字符串地址（按线性和 2 字节对齐也未见）。观察到的两处都有字符串、路径上下文和外部诊断调用证据；**没有追到从入口到某个非空 MMU/UART 例程的可靠边**，不能把该路径归属为已经验证的函数引用。即使函数建立/调试宏确实引用这两串，也不能说明是“由这些文件定义的具体运行函数”。仅报告字符串及相邻资料，不给出软硬件引脚、寄存器或运行时行为结论。
