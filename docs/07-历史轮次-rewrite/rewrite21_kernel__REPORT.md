# R21 kernel｜真实内核正文仍在，仍未找到可证明的完整映像、入口或加载者

树 `tree-22686783e2164a4f` / `boot-contract`，分配范围为 `analysis/rewrite21_kernel`（没有独立子任务 ID）。仅静态读[原片](../j501_parts/A7LS-Firmware.bin)和前轮 [R20 报告](../rewrite20_boot/REPORT.md)、[R12 报告](../rewrite12_kernel/REPORT.md)、[现有内核配置](../j501_parts/J501-A7LS-688.kconfig)，再作少量有界字节检索。未运行、仿真、加载、刷写、访问设备，也未重新提取容器、解析候选为 ELF 或生成可启动文件。独立回读原片为 48,369,664 B，SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24c4c5c677268dad`。下文的 `F+` 均是原始文件偏移，不是实板 RAM 地址。

## 1. 可带走的结论与证据

| 问题 | 实证 / 边界 |
|---|---|
| 高段是否只是几个孤立的版本字串？ | **不止**。在 R20 所述的同一大小 `F+ab0000..bd0000` 窗口，`F+ad1f00` 的以 NUL 结束版本串完整保留 2.6.38.8 构建信息；`F+ad2020` 起始含 `VFS: Mounted root (%s filesystem%s).`，`F+ad27d0` 起始 `init/initramfs.c`，`F+b53cec` 是 `Kernel panic - not syncing: %s\n`，`F+b6ee2c` 是 `<3>UBI error: %s: bad CRC at record %u: …`。各值来自限定的字节窗，参见[读数和复算证据](evidence.json)中的 `linux_strings`、`linux_start`。[R20 的另一点](../rewrite20_boot/REPORT.md#L7-L9)是窗口内确有大量连续 ARM 风格字节及内核辅助文案。**这足以把该窗口列为实际内核代码/文本有关的候选，不足以认证任一代码字节属于首次启动入口。** |
| `__ksymtab_gpl` 是否给了真实内核导出地址表？ | **未取得导出的地址/跳表。** `F+ad1f00` 之外的 `F+b57918` 确实有以 NUL 分隔的 `__ksymtab_gpl`、`__kcrctab_gpl`、`__ksymtab_gpl_future` 等 ASCII 字串；同一邻域直接可读 `Unknown symbol %s (err %li)`、`exports duplicate symbol`、`module sysfs not initialized`、`module is already loaded` 和 `unknown relocation`。`F+b4f2e4..b4f5f8` 一带同类 `__ksymtab`/`__kstrtab` 字串具有反复的 16-bit ASCII 和交错字符形态。它们与模块加载器所用的名称、错误格式和符号样式相邻，**不是一组已与内核函数地址配对的表项**。不能把紧跟字符串的字节当指针，更未证明什么模块成功加载。 |
| `F+b57728` 的 `7f454c46` 是否为内核 ELF 头？ | **不能。** 该处紧跟 ASCII `__versions`、`.modinfo`、`\0`、模块相关错误串；不满足可作内核入口依据的 ELF 结构。附近真实命中的节名和 R20 的旧核验只证明可读字串，并不给出该候选的 ELF 文件范围。未生成或载入 ELF。 |
| 是否有可验证的下一层引导？ | **没有新证据。** 只查附近完整 A32 zImage 样式的定长字魔数 `0x016f2818`：在 `F+ab0000..bd7800` 按 4 字节对齐 **零命中**；这是样式的有限阴性，不是对所有头变形或入口的排除。低段其余 GZIP 扫描沿用 R12；本轮只复看内窗字节，`F+ad8ecc` 仍为已知配置 GZIP 开头 `1f8b0800`，`F+aeadf0` 碰到 `1f8b0000`，后者的字节不满足 GZIP 的压缩方法字段。**未找到新的内核解压入口或完整内层成员。** |
| 能否用版本/initramfs/UBI 若干真实的字符串位置恢复链接基址？ | **没有闭合。** 在 `F+ab0000..bc4eac` 按全字节位置核对版本、VFS、initramfs、panic、UBI 和已知配置成员（含绝对文件偏移）以及八组简单模型前缀；这些定点字查询都无匹配，详见 [evidence.json](evidence.json) 的 `source_pointers`。只排除这些指定字和候选前缀；不能排除重定位/目标字段为相对偏移，不能据此断言内核没有被装载。把上述字符串视作局部文字样本无法反推目标 base，不用 `Kconfig` 的 `VMSPLIT`、`ZBOOT_ROM`、`AUTO_ZRELADDR` 等代替实际装载账本。 |
| 真实内核范围到哪里结束？ | **完整内核的起始与起止边界都未认证。** 高段候选从 `ab0000..bd7800` 均包含控制类样式字节、字池、位流和内核文字，本身并不等于完整内核。R12 已给 PRK 外层末端 `F+bc4eac`；从这段往外到 `bd7800` 也有位数/填充类内容，所以不能拿外层长度或者高段起点当 real `Image/zImage` 大小，更不能用配置长度或猜的入口修正它。`F+ad8ecc..adaedd` 仍是单独配置 GZIP，`IKCFG_ST/IKCFG_ED` 仅围绕配置；不是位于版本之前的传统内核 `UTS_VERSION` 或 compressed payload 的已见全貌。 |

## 2. 静态证据现在使用到哪里

- [probe.py](probe.py) 只做指定字符串和字值的字节检索、A32 样式的算术/窄窗格式位检查；不做指令仿真、ELF 装载或 decompression 输出到文件。复算入口 [verify.py](verify.py) 输出 [evidence.json](evidence.json)，其中保存精确 SHA、版本文本完整字节/阅读值、各关键起点与邻接 ASCII，以及定点指针否定。Windows Python 3.13 对两个值相同的 SHA 字符串做 `==` 曾异常为 False；脚本单独打印 `hashlib` 摘要并仅断言字节长度，原始 `Get-FileHash` 独立回读与消息一致；**此异常不是摘要或原片不一致**。验证以字节读数、明确的算术与形状匹配为主要依据。
- 来源与用途未变：原 ROM 切片不是原片高段内核副本，它只静态覆盖 `F+8000..a80000`，不能代替这里的内核装载凭据。R20 和 R12/R19 的调用边界继续适用；本轮未取得真实 `bl/blx`、解压函数跳转、主函数调度表或到达内核正文的固定加载路径。**明确的失败是：在已查的真实文字/表窗未获得地址化导出表、完整映像边界或有效装载字段，停止扩大扫描。**

## 3. 未闭项与后续最小证据门槛

仍未证明：完整内层 `Image/zImage` 或其他合法容器、ZIP/GZIP 流的输入/目的和校验、内核链接地址与实际 RAM 映射、入口 PC/CPU 模式/`r0-r2`/ATAG、重定位规则、传输入口、`start_kernel`、内核启动到 `/init` 或 VFS 的实际关系。候选中的 `Kernel text`/`Kernel data`/`Reserved`/`Video RAM` 等标签、CP15 形态和模块导出名称不是上述证据。

后续若再查原片，优先要求来自实际调用关系的数据表（含存储、变换、装入和返回）或外部硬件/启动记录；不根据新的普通文字、magic 或假定 base 自动推断。新内核可以**独立重编**并做受控测试，但本次没有授权物理加载、刷写、仿真或设备操作；没有新的可启动产物或链接脚本。本轮只在 `analysis/rewrite21_kernel` 写入报告、窄窗分析和证据，未改原片、BIOS、ROM、其他分支或设备。
