# J501 / A7LS-688 静态分析记录

## 范围与样本

- 用户确认实际设备为 **J501**。主线是用户指定下载的 `A7LS-Firmware-688.zip` 内未加密的 `A7LS-Firmware.bin`（48,369,664 字节），其 SHA-256 为 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`。它与早先下载对应的 J501C 归档不是同一个样本。
- `QHJ501CSysFW.zip` 的 `AmbaSysFW.bin` 仅作 J501C 对照。J501C 的具体切片、证据与限制见 [J501C 要点](j501c/README.md)。其中不直接用可见字符串推定串口或代码地址，也不迁移给 J501。
- 这些都只是静态检查；未运行固件，未刷写，未取证本机闪存，也未认定照片中任何测试点为 UART。A7LS 来自官方服务器是来源事实，不等同于已获得实机匹配的确认。

## 主线：A7LS 中已复核的原始片段

`A7LS-Firmware.bin` 是带有 ARM 代码、只读数据和复合段的镜像，不能将其从 0 从头到尾线性反汇编。本轮中途试用的 `c0100000` 映射受 **`c0000000`** 主段证据反证，之前产出的临时 uart_init / boot / before 文本不是有效函数摘录。

- **已复核的参考映射**：主 ROM 从文件 `0x8000` 起有可逐条连续读取的 ARM/A32 代码。对主段可用 `VA = 文件偏移 + 0xc0000000` 定位，例如 `0x8000 -> 0xc0008000`。这由入口字面量与异常表交叉支持，不对其他段及未解析区段一概适用；详见 [A7LS 详细笔记](a7ls/findings.md)。
- **入口证据**：文件 `0x8000` 处有 `mov r3, r8`，其后通过字面量进行的索引读取与 ARM 编码相符；文件 `0x10000` 第一组异常表可读到 `ldr r0, [pc, #0x5c]`，对应读取文件 `0x10060` 处的 `0xc001b7ec`；紧随其后的 `bl` 实际目标为 `0xc0003bb0`。以上仅验证静态指令及局部地址，不声称执行到该处即能启动。

### 内核配置压缩段

- 文件 `0xad8ec4` 为 ASCII `IKCFG_ST`；紧邻的 `0xad8ecc` 为 GZIP，`0xadaedd` 为 `IKCFG_ED`。ZIP 内未加密不代表镜头的所有段都可直接当普通目录；但此处 ZLIB 解压成功。
- GZIP 实际压缩部分在 `0xad8ecc..0xadaedd`；`IKCFG_ED` 结束标记后有 4 字节 `0x00000000`，随后是其他复合数据。解出的配置缓冲长度为 34,351 字节，以 `# Automatically generated make` 开头。
- 实际读到 `CONFIG_ARCH_AMBARELLA=y`、`CONFIG_SERIAL_AMBARELLA=y`、`CONFIG_SERIAL_AMBARELLA_CONSOLE=y`、`CONFIG_SERIAL_AMBARELLA_HAVEUART=y`，另有 `CONFIG_SERIAL_CORE=y`、`CONFIG_SERIAL_CORE_CONSOLE=y`、`CONFIG_SYSVIPC=y`、`CONFIG_KALLSYMS=y`。该配置命令行项 `CONFIG_CMDLINE=""`，`CONFIG_DEBUG_LL` 未开。
- 这不是实机启动日志：它证明该样本含已配置的 Ambarella UART 控制台支持，不证明物理端子、引脚号、链路电平或能经 UART 导出整片闪存。GZIP 仅给出此段；不把后接复合数据误标作其余文件系统。

### 启动参数与串口字符串

- 文件 `0xadc90`（在该字符串表附近）可见启动参数字段 `boss`，`0xadc98` 为 `console=ttyS1 ubi.mtd=lnx root=ubi0:linux rootfstype=ubifs`。不能把 `ttyS1` 直接当成照片中某排焊盘的编号；具体启动路径、波特率也尚未完全复核。
- 文件 `0xb5d08` 附近可见 `UART test enable`、`uart1_test` 及回环测试、`UART %d with Baudrate: %d failed.`（`0xb6074`）、`UART %d with Baudrate: %d success.`（`0xb6098`）等字符串。它们是测试/诊断线索，不代表该测试设备上正在执行或定义了主板接口。
- 文件 `0xaf0000` 后续是高熵和不可直接当目录读取的区段。别把单独的 `115200` 等出现位置当作真实串口默认值，除非与确切的调用和配置相连。
- [A7LS 详细分析（并行任务）](a7ls/findings.md) 列出测试文案和静态反例；以已标明的已验证地址和本页为准。中间探索输出若未复核，不作为接口接线依据。J501 完整工程和整套镜像装载路径仍未取得，不以此资料给出物理接线或用户板唯一的程序入口。

## J501C：对照样本的要点

- `AmbaSysFW.bin` SHA-256 为 `525ca02845a09063af73ee20d2f1d4045630863dc3e46ca1090c8484030793cf`。头部 `0x0` 有 `BSP_CHICONY_501C`；`0x200` 是 ARM/A32 风格的复位/异常向量，和一个假设 `0xa0001000` 的基址相符。
- `0x5dd00` 与 `0x64840` 可识别为 ARM 指令片段，但不能据此闭合全局函数映射。报告找到一个含位计数循环的片段，不是串口初始化函数。
- 可见 `serial_ambarella_console_init`、`ambarella_uart.c` 等 ARM/Linux 调试符号或文字；`115200` 等只个别出现在疑似压缩块，非配置值。存在 `hsqs` 偏移处的文件系统头候选，但读取仍未闭合，不能用它当作已提取出应用文件系统。不尝试给用户板 J501 套用 J501C 结论。

## 结果怎么用于下一步

1. 可将 `console=ttyS1` 和主段/配置段的观察当作后续排查的线索，重点与用户实际 J501 的启动日志核对。
2. 物理测试点仍需同版点位图/电路确认及低风险采集验证；串口能输出不保证可任意读写闪存或修改程序。
3. 若要先保全固件，仍优先从可核实的原机读取路径取得可恢复的完整备份，不改写当前板。没有本机数据时，公开镜像和日志不能证明刷回本板可用。
