# rewrite14_device：硬件事实窄查收尾

树 `tree-22686783e2164a4f`，分配 key `platform-contract`；子任务 ID 未知，本报告是 **platform-contract 的下属交接材料，不是树完成状态**。唯一读取来源是输入[原片](../j501_parts/A7LS-Firmware.bin)，48,369,664 B，2026-12-29 00:45–00:47 +08:00 的多次独立读取得到 SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24c4c5c677268dad`。只在静态内存／只读命令里查字节、候选字段和字符串，只写本目录。[静态复算草稿](check_static.py)仅重读原片检查这些字节、CRC 与表项，未运行或加载固件，不是硬件驱动实现或自动鉴定器。**没有输出 ELF、解包模块、执行/加载/仿真/挂载、写原片或接触设备。所查硬件支持仍属固件内含材料，不是已观测的本机初始化。**

## 1. 范围与可下硬件结论

先读[互联报告](../modules_io/report.md)、[Boot/ROM 外设合同](../rewrite8_io/REPORT.md)、[Wi‑Fi 模块报告](../rewrite11_kmod/REPORT.md)，辅以[实际 109 模块 ABI 复核](../rewrite13_module/REPORT.md)和[高段数据边界](../rewrite10_data/REPORT.md)，并对照[解出的内核配置](../j501_parts/J501-A7LS-688.kconfig)。原片本身优先于旧报告或供应商的芯片表；未沿用错误复合 inode 字段、未沿用旧的未核寄存器结论。

**可证的是驱动候选里的专有 ID、参数名、固件字节和内核编译项；未证任何独占该片的外部 SDIO/TF 主控、产品 Wi‑Fi 芯片、SD 卡总容量／模式、NAND 芯片、NAND 引脚或时钟树。** 这一栏不能提供“已核准 NAND 硬件寄存器访问”；没有查到可以新增的芯片寄存器安全读写序列、真实基址定时、数据宽度或断电恢复边界。

## 2. brcmfmac：特定 SDIO ID 与实际参数条目，但尚无硬件绑定

### 2.1 有真结构校验的 ELF 头，和明确没核成的节表

- 在 `0x198f730` 读到 ELF32 头形态：magic `7f454c46 01010100`，`e_type=1`、`e_machine=40`、`e_entry=0`、`e_phoff=0`、`e_ehsize=52`、`e_phentsize=0`、`e_phnum=0`、`e_shentsize=40`、`e_shnum=23`、`e_shstrndx=20`。**严格十六进制是 `e_flags=0x00000000`、`e_shoff=0x00000005`**（`0x198f758..0x198f760` 为 `05 34 00 00 00 00 00 28`）。这些字段不能正确落在本段可见文件的节表／节名表上，不能沿用草稿中把后续字符串处的 `0x1378` 当 `e_shoff`、低字节 `02 00 00 05` 当 flags 的读法。保留此真实头、节头声明和异常不作最终装载结论。
- 真实 type 1 索引 `0x1975988`：common `0x06101831`，`n=0x1030`，包内描述类型 `1`，key 低值 `0x1f2`、inode `111`、flags/块字 `0x20000000`、数据长 `0x1000`、`p+44=0`，`crc32(B[p+8:p+n]) ^ LE32(p+4)` 得 `0xffffffff`。这说明这里有实际的模块内容节点；**索引与头正确不证明后部当前可解析**。
- 不能把邻近的 `0x198f761…` 节名字符串直接接到该头 `e_shoff+e_shstrndx*e_shentsize` 的位置。后者算得 `0x198f730+5+20×40 = 0x198fc05`；`0x198f761` 是另一处字符串位置。未找到与头实际指针、完整节表共同闭合的证据，不能从两处拼接出已验证的符号表、完整 `.modinfo` 或可链接件。这里只保留 ELF 起始头形态、真索引与独立 `modinfo=` 内容原址，不称其为已解析的 brcmfmac 文件。
- `0x198f6c8` 附近确有 `modules.dep`，其后 `0x198f730` 的记录为 `inode 111` 的头；模块依赖文本与文件内容是两个不同的证据层。命中的完整字节 `brcmfmac` 别名信息在下述独立可读字符串串中，不从两条相近位置强拼成员。

### 2.2 已逐条读到的 Vendor/Device 别名

原片 `0x26ee05b…0x26ee2b4` 为 `key=value\0` 字符串带，和上述 ELF 不是同一个已解析节。实际有 10 条以 `alias=sdio:` 开头的条目，厂商部段均为十六进制 `02D0`（不是从现代内核 ID 数据库抄入）：

```text
alias=sdio:c00v*d*
alias=sdio:c*v02D0dA8E7*
alias=sdio:c*v02D0d4324*
alias=sdio:c*v02D0d4334*
alias=sdio:c*v02D0d4330*
alias=sdio:c*v02D0d4319*
alias=sdio:c*v02D0d4329*
alias=sdio:c*v02D0d0493*
alias=sdio:c*v02D0d0492*
alias=sdio:c*v02D0d0000*
```

首条为类 `0x00`、空厂商/设备通配，其余各条是各自独立的静态匹配串，并非 9 个同时存在的硬件。**没有板端 SDIO 枚举记录、主控/mux 选择或实际调用该 probe 的证据，更无基频、总线和分频读回。** 这支持“备有这些 SDIO 匹配材料”，不支持“J501 的主 Wi‑Fi 或 TF 卡是 ID…的芯片”。

同段真实 `modinfo` 型条目的参数名为 `sd_f2_blocksize`、`sd_hiok`、`sd_sdmode`、`sd_divisor`、`sd_clock`、`sd_power`、`sd_msglevel`、`clockoverride`；`clockoverride` 后原文的说明是 `SDIO card clock override`。还有 `amba_initmac:charp` 与 `dhd_doflow` 等条目；`dhd_sdio.c`、`bcmsdh_sdmmc_probe`、`sdio_register_driver` 在邻近冷字节中可读。**参数默认值、应用时单位、分频表、入口和设置时机未闭合，因此没有可复刻的工作 SDIO 时钟（MHz）或 PLL 配方。** `clockoverride` 的意图说明≠实际 clock；`CONFIG_AMBA_SDIO_CLK_LIMIT=48000000` 也不是已设置的硬件时钟（Kconfig L367）。

### 2.3 其他命中只是边界旁证

- `0x26f5e5c…` 出现 `sd_blockmode`、`sd_dma`、`sd_clock`、`sd_highspeed`、`sd_rxchain` 等冷串；有这些名只显式表明候选内有对应配置名，不是某模式实际使能。
- `0x27070ea`、`0x27070fe` 有 `bcmsdh_sdmmc_remove` / `bcmsdh_sdmmc_probe` 串；本段 `.modinfo`、`.strtab`、`.shstrtab`、`.symtab`、`.ARM.attributes` 可读，但未建立完整节头开始边界、模块组成/补丁、有效重定位或 ABI 接入，不拿它作符号调用结果。
- 同段确实出现 `platform_driver`、`ambarella_wow_hook`、`amba_initmac`、`si_corereg_addr`、`sdio_readw` 等；记录为串命中（部分还可作已读的字段条目），不宣称实际绑定厂商钩子、访问芯片内部寄存器或使用 Pi 的专用平台后端。未证某一种 SDHCI/DW 主控、专用内部寄存器/配置含产品码，或任何 J501 产品 ID 表与这些命中相连。
- 另在 `0x2726cf8` 和 `0x27383f8` 找到以 ELF-header 形态出现的两段（均 `e_type=2`、ELF32/ARM、`e_shoff=0x10e88`／`0x1070a0`）。按字段偏移算出的最末节头位置并不给出可一致核对的节名表开始边界，不能确认这两段是可变载的无线模块或有效提交。前者附近的 `nvram.txt` 与后续 `0x...` 字节只说明相邻内容有 NVRAM 格式文本；**不能作为本机 NVRAM。** 此处只列名不转写任何频点、功率、安全或芯片手册参数。

综上，本支未发现通过硬件存在性证明的 SDIO（包括无线或 TF）、实际主控型号、实际时钟或产品码。不能据此选新内核 `mmc` 平台控制器、附加 SDIO mux、HSIC/SDIO 桥或初始化顺序；`brcmfmac` 的 load/init 与否未由任何串或 Kconfig 证明。

## 3. TF/OS 框架层：配置线索没有补上硬件总线或排他归属

- 解出配置中有 [MMC 平台项](../j501_parts/J501-A7LS-688.kconfig#L1045)、[排除 SDHCI 与 DW 编译项](../j501_parts/J501-A7LS-688.kconfig#L1049-L1050)、[SDIO 平台选项](../j501_parts/J501-A7LS-688.kconfig#L386)、[SDIO 检测脚号和限速](../j501_parts/J501-A7LS-688.kconfig#L367-L369)及 `CONFIG_PM_STD_PARTITION="/dev/mmcblk0p1"`（[L541](../j501_parts/J501-A7LS-688.kconfig#L541)）。编译配置不是设备树、驱动注册或挂载表。
- 原片 `0xb71ae0` 附近可读 `mmc_core`、`kmmcd`，以及带 `CMD%u`、完成状态、字节计数格式的处理提示；`0x2707c..` 等还有 SDIO 标号。**未建立本支新查得的调用入口与寄存器写、模块内存在性、BSP 实际控制器选择或开槽 pinctrl 的闭合链**，不按内核模块字符串承诺实测 TF 槽。平台无 PCI 编译项也不足以否定任何片外互连或生产板的其它方案；不能替代已核准硬件资料。

## 4. NAND：芯片名称表不是探测结果或可操作的寄存器计划

在 `0x561af0…0x561dac` 前后可直读多芯片厂牌名表；从 `HYNIX HY27UF08…` 到包含 `TOSHIBA TC58DVM82A_32MB_PG512`、TOSHIBA TC58NV…、Micron、MXIC、Winbond、Spansion 等数十条。另有 `DVM82A_32MB_PG512` 在 `0x204e4`，`0x561db6` 为带厂商字样的一条。**重复提及不是芯片实例数，表内声明容量/页长也不是已读到实物 NAND 的 ID、容量、geom 或调用默认值。** Boot 稿的参数区保留为候选，未将 `DVM82A` 的名称复制为 J501 的芯片型号。

- `0x1a1ab80…` 附近为一串 `kernel/drivers/mtd/.../ambarella_nand.ko`、`nand_ids.ko`、`ubi.ko` 等静态模块路径文本；在 `0x26ee1a5` 一带命中的 `nand_ids.ko` 已定位为类似候选模块依赖文字。**包内有路径、工厂名表、配置中的 AMB NAND 支持，都缺芯片实际读取/写回、控制器实例或装载关系。**
- 未将上述原片字节作为已验证操作目标。现有 `rewrite8_io` 对 `0x60001000/0x60012000` 等有真实局部寄存器和 CFI 风格命令的证据，也有未闭的映射、数据宽度、DMA/所有权、归属问题。不是已核准的板级 NAND 硬件寄存器计划；不能从若干器件具有页/平面名直接跨到 NAND 读写脚位、超时、坏块布局或擦写恢复。未新增任何执行、探测或烧写授权。

## 5. 新内核最低硬件事实与证据缺口

| 决策/实现 | 当前足额证据 | 缺什么可下结论 |
|---|---|---|
| 核架构与内核选配 | ARMv6 / preempt / mod_unload 的静态模块与配置支持；实际 ELF 与选择表可复核 | 装载基址、映射、ABI 结构/重定位及完整目标内核定义；不是本支主要硬件支点。 |
| SDIO 候选 | 原片实际 ID 别名、特定函数/参数串及头部 | 目标芯片/BSP、SDIO 主控/mux 的寄存器和实际初始化调用、供电、IRQ、功能号与操作宽度。无该实际装配，不能用以锁定 TF 或无线配置。 |
| TF/存储 | MMC 配置、静态驱动字符串、真实已知卷索引的块数据 | 是否为 J501 的外置 TF 主机控制器、CD 电气与极性/中断、实际卡模式与接口、时钟及 DMA 的读回/实测；不能把配置 48 MHz 上限、pin 75 当成设置后的实值。 |
| NAND/恢复 | 对应宏可定义 NAND 控制器、芯片名称表/UBI 结构、早段局部不完整命令 | 实装芯片的 ID/接通说明，经授权/手册可应用的寄存器位表、地址/数据脚、ECC/页/块/时序、擦写、失败状态。现有材料不足以形成完整新内核驱动或保护后烧写解。 |

**无法在本目录补齐的关键条件**：对实物的识别/读取必须由已获授权的设备阶段提供，不靠本目录凭空写推测值；而不触设备的驱动实现所缺的可核硬件资料、原厂构建/链接配置、经匹配的 BSP、芯片手册和产品原理图若不在允许的数据路径，需负责者另行提供同是 J501/A7LS 的明确版本资料。不能拿其它产品数据验证或补填。本支未发现经核准的同机硬件寄存器定义或设备读回的可用替代证据；此限制与文件写权限无直接冲突，是静态字节内缺少可下结论的证明材料。

**交接：** 将本支的“有静态匹配，不支持硬件存在/初始化/时钟已证”带入 `platform-contract` 的未闭清单。只关闭了本窄查、不是整个平台合同关闭；新内核现在仍无可直接采用的 SDIO/TF/NAND 板级位表或实机时钟答案。相机/谷歌算法尚未开始，未改任何代码或原片。
