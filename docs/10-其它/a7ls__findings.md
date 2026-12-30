# A7LS-Firmware.bin：只读串口分析（A7LS / J501）

样本：`C:/Users/yp/AppData/Local/Temp/firmware-readonly-vci46nf4/A7LS-Firmware.bin`，48,369,664 字节。本笔记所有偏移为十六进制文件偏移，VA 是静态映射推断，不是设备内存读数。J501C 不能替代实际 J501 验证。

## 结论

- BootROM 静态图像从文件 0x8000 映射到 **0xc0008000**，`VA = 文件偏移 + 0xc0000000`。初测的 `c0100000` 是我临时脚本使用错误基址得到的打印地址，不应作为地址映射；`c0108000` 也不被入口指令字面量支持。下面单独区分后端映像资源。
- J501 的 A7LS 中可读到唯一一处 `console=ttyS1...`，对象及字节见下表。它证明配置串存在，**不单独证明该串由哪个函数送给内核，也不证明 UART 物理引脚、电压或 Linux 最终使用了串口 1**。
- **未确认有效 UART 初始化调用链、波特率或流控。** 发现了很多 “UART”“Baudrate” 文案，但它们不是驱动生效的证据。ROM 的文件范围未经全量反汇编，不据关键字符串的字节扫描为不存在而断言绝对无驱动。
- 没有执行固件、挂载文件系统、解包到可执行文件后运行、连接设备或开展物理测试。Capstone 只解码内存中的样本字节。

## 1. 复核启动映射与 UART 字串

用 `capstone` 解码 ARM → Thumb。`reset.asm` 和 `scratch/thumb_strings.asm` 是旧假说 c0100000 / c01b6000 下的**映射反例/临时文本**，不是验证后的函数地址。以 `inspect_rom.py` 和 `rom_bootargs.asm` 中的 `c000…` 映射为准，下面直接给在文件偏移 0x8000 的原始指令。

```text
; 0x8000 -> VA c0008000, ARM LE
c0008000  0830a0e1  mov r3, r8
c0008004  0070a0e3  mov r7, #0
c0008008  0b80a0e1  mov r8, fp
c000800c  0ab0a0e1  mov fp, sl
c0008010  0ca0a0e1  mov sl, ip
c0008014  000093e5  ldr r0, [r3]
c0008018  07108ae0  add r1, sl, r7
c000801c  0420a0e1  mov r2, r4
c0008020  000089e0  add r0, sb, r0
c0008024  b5ecffeb  bl  #c0003300
```
`0x10000` 第一组异常表也独立支持 c000…：`5c009fe5` → `ldr r0, [pc,#0x5c]` 位于 VA c0010000，读取文件 0x10060 处的 `c000daf4`（此处只列原始字，实际装入段要另验）。第二个入口 `e9ceffeb` 位于 c0010004，是机器码编码的到 c000d0f4 的 BL。字面量池相邻值 `c01b7a8`, `c01b7ac`, `c01bce0`, `c01b838` 指向还待其他映像段映射的绝对地址；不可直接把 c01b7a8+0xc0000000 当文件偏移。

主段映射的进一步注意：原始偏移 0x1c8af 等未对齐半字值看起来像 0x8000，并非字面量引用目标；地址表/资源、压缩片段要按区段处理，不能把全文件按一段强制 ARM 解码。以旧基址 c0100000 在 `c01b6000` 附近得到的 `uart_init.asm` 只有 5 行且全在字符串内，**不是有效 UART 初始化函数**；`uart_before.asm` 和 `uart_boot.asm` 同样源自错误的基址。后者相应的正确加偏移反汇编顶多能作局部结构提示，不能作为驱动/调用链证据。

### 可见的配置字串

|文件偏移/当前基址所得 VA|原样内容（到 NULL）|静态解释及可信度|
|---|---|---|
|`0xadc98` / `c00b5c98`|`console=ttyS1 ubi.mtd=lnx root=ubi0:linux rootfstype=ubifs`|高置信为原始字串。仅此一处 `console=tty`，无 `console=ttyS0` 副本。该串未 4 字节对齐；假设线性映射只是文本索引，不能给这个文件偏移一个确定的独立装载/函数 VA。|
|`0x22e12` / `c002ae12`|`UART\r\nusing the XMODEM protocol\r\n`|高置信 ROM 烧录接收文案。`xmdl` 等周边词与下载参数表（疑似 ZMODEM 类别）存在，支持不是普通 Linux tty 驱动。|
|`0x22e18` / `c002ae18`|`using the XMODEM protocol\r\n`|与 0x22df8 起始的整句为同一对象，仅从第二行开始；0x1dc4a 处另有“start sending…”包含此句。0x22e12 从 UART 开始。|
|`0xb5d08` / 线性候选 `c00bd508`|`UART test enable`|启动 ROM 静态可读文案附近确有一系列 GPIO 帮助 (`Usage:` dump、SW out0) 与测试字样。非真实串口状态，不能据文案说明已启用调试输出。|
|`0xb5fe0` / 线性候选 `c00bdfe0`; `0xb600c` / 线性候选 `c00be00c`|`UART loop back test fail in the %d round\n`; `UART loop back test success\n`|回环测试脚本的可见文案。未提取出调用和参数。|
|`0xb6074` / 线性候选 `c00be074`; `0xb6098` / 线性候选 `c00be098`|`UART %d with Baudrate: %d failed.`; `UART %d with Baudrate: %d success.`|**只证明存在测试/枚举诊断字符串**，没有参数 %d 的运行值，不能报告某速率、流控、脚位。|
|`0xb6288` / 线性候选 `c00be288`; `0xb62a0` / 线性候选 `c00be2a0`|`UART%d error FC_mode\n`; `UART%d flow ctrl:%s\n`|同样只有静态格式串；不确认实测模式。|
|`0x2636958` / 不赋确定 VA|`Baudrate not supported!`|在后半镜像而非 ROM，邻近 `--patchram`、`--baudrate`，疑似升级工具/协议资源，不是可用的 bootloader 速率配置；未确认映射和执行。|

`IKCFG_ST` 位于 0xad8ec4，GZIP 从 0xad8ecc 起，`IKCFG_ED` 位于 0xadaedd。Lead 已独立解出 34,351 字节配置（不在我目录重复生成）。这证明该 GZIP 有效且带结束标志，来源不自行认定。应保持陈述：配置有 `CONFIG_SERIAL_AMBARELLA_CONSOLE=y`、`CONFIG_SERIAL_AMBARELLA=y`，`CONFIG_CMDLINE=""`，未见 `CONFIG_DEBUG_LL`；这不等同于 UART 实例、时钟、波特率、console 注册运行时状态。也未在 lead 的配置片段中据静态选通推导物理接口。

## 2. 已验证的邻近代码，不能越过证据边界

`scratch/thumb_strings.asm` 从未对齐的文件 0xb6000 起作局部分析，与原始字串 `UART loop back test success` 起点 0xb600c 不同；它揭示的是**错误偏移造成的字符串切片，不是已证实的开机调用函数**。此前的 `thumb_strings.asm` 与 `rom_driver_table_guarded` 中的 `c00b6000…` 等不能用作 UART 驱动证据；正确对齐的同偏移短函数核查见同目录 `flow_notes.md`。

文件 0xb6000 的实际 Thumb 对齐入口是 `70b5` (push {r4,r5,r6,lr})；而 `b6006` 实际为 `6e64` (`str r6,[r5,#0x44]`)，属于另一题内已核对的函数 `a7ls_flow_wrapper_1.asm` 的中点。不能把未对齐 `10b5` 字面量当有效入口，也没有充分理由把 `bl 0xc03c10e4` 解为合法 UART 驱动调用。

```text
; GPIO/UART测试文案附近可见帮助串（0xb5288.. 区域）；不用其反推输出脚。
0xb52a0: "Usage:\n" 在 0xb5288.. 之后的 `\0\0`.
之后 static 字串: "%s dump - dump the GPIO status", "%s [line] sw out0 ...".
```

XMODEM 邻域程序（文件 0x22df8..）：原始末尾 `"…memory address over UART\r\nusing the XMODEM protocol\r\n\0\0"` 后是紧凑字表（`20006001…`）；在下表定位 0x22e44 后搜索/读表，不能把这张几十个 0 与小值交替的表当代码。本地保存的 `uart_xmodem_neighborhood.txt` 是从 0x22fbe 开始而落在数据表的负例，不用它当驱动汇编。查 XMODEM 只确认传输方案，不确认上电是否自动接收或调试口配置。

## 3. 检索范围与应保留的限制

- 在整个 48MB 样本搜索 `console=tty` 仅 0xadc98；逐个扫描该串的各个起始子串的完整 32位 LE 指针，在全文件返回零匹配；多个直接 UART 字串在 ROM/数据区的精确指针也未定位（此项最初只在启动 ROM 范围检查，后扩展至全文件）。指针扫描本身不是全程序数据流证明，也不能排除地址由算术构造、重定位或在内核中由配置间接装入。
- 基于 ARM 字面量 `c000…` 证据定位了主启动 ROM 的一些内容。对 ROM 中常见波特率常量/寄存器常数尝试只是线索检索，无充分证据（如 AMBA 常见外设基址或串口初始化序列）；这不是否定，可能是地址经表/计算，或代码与数据仍在未确认区段。
- 文件后段存在不同数据/代码组织（0x36000 PRK 候选、0xad8ecc 是有效 GZIP、0xae0000 以后疑似地址表等），没有把其中所有串口相关字串或驱动映射到 ROM，也没有据混淆候选执行任何小段。Kernel `/dev/ttyS*` 默认**仅能由最终载体确认**，未提供 J501 物理测试结论。
- 我没有写入 Timeline，未修改 `analysis/.tools` 或其他样本；等待 lead 把笔记中的核对结果整合到共享 tree-e6ad3db0144689ea（uart leaf）。
- lead 的 J501 包范围：以 A7LS-Firmware.bin 为样本。J501C 另一包不能替代 J501 验证。

后续要证伪/推进：重建校验段表或引导程序的压缩/解密/重定位路径，得到 UART 驱动真实装载 VA 后定位初始化、console 参数的写入调用与时钟分频（同时验证参数来自于哪一处）。本笔记不提供未授权执行路径或硬件接法。
