# rewrite13_module：109/122 的真实模块 ABI 与重写合同

范围：`tree-22686783e2164a4f` / `platform-contract`，未另得 task ID。静态只读[原片](../j501_parts/A7LS-Firmware.bin)，48,369,664 B，独立 SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24c4c5c677268dad`。仅写 `analysis/rewrite13_module`，没有ELF/可加载产物落盘、没有运行、仿真、加载、链接、刷写或设备操作；日志中的解析诊断不是模块有效性的结论。

## 判定摘要

- **已取得实际的 brcmutil ELF 节表与符号，不再停在旧报告所说的候选。** 正确 type 1 节点索引字段：`+24 ino=109`，`+40` 是数据长，**对数据体而言以 `+48` 起算，不以节点起点或 `+48+4` 起算**；`+28` 的低 24 位是块号。`0x19745b8` 首节点 `+28=0x20000000`，`+40=0x1000`，读 `0x19745e8` 起 4096 B；`0x19755e8` 尾节点 `+28=0x20000001,+40=0x19c`，**只读其 `+48=0x1975618` 起 412 B**。避开 `0x1975618` 前尾节点的多路记录/控制字节。按节点先后拼出 4508 B 后 ELF 字节、节名、符号表、重定位表与字符串实际互相闭合，可作 ABI 研究样本。
- **不能用“连续 ELF 魔数”的视角取代上述拼接。** `0x19759b8` 是 RAW 中另一处 `7fELF` 字串，早期分析把它当完整模块会得到不同错位头：其字节不完整对应实际节的 `.text`/`.modinfo`/`.symtab`；例如其 RAW-relative `+0x61c` 指向 ARM 码，非 modinfo；它的 `.symtab` 与 `.modinfo` 字段也不能互相确认。它只能作为 RAW 局部字符串/错误解析旁证，不把不同基址的字节混为同一个 ELF，也不输出该错位视图的符号/节名。真实模块由上述验证的 4096+412 B 构成；跨块体身份以节点/结构校验为准。
- **brcmutil 的构建字符串可取、可证；较旧的“未闭合版本表”不等于该模块必然不可编译或不能兼容。** 实际 `.modinfo` 给出 `vermagic=2.6.38.8 preempt mod_unload ARMv6 `，没有在已读的模块 sections 中检出 `__versions`。**MODVERSIONS 的导出 CRC/内核 struct module 大小及所有运行条件没有核对**；若新内核启用该机制必须补齐真实版本记录，不能补造或由缺失推断关闭。

## 109：真实节布局与导入/导出

以下 ELF 文件偏移以拼接的 4508 B 映像开头（首节点数据 `0x19745e8`）为 0；物理处仅在有证据时标注。17 个节，节名字符串节为 14，`e_shoff=0x9f4`，`e_shstrndx=14`；ELF32/EM_ARM/ET_REL，`e_entry=0,e_phoff=0`。.symtab 有 36 个 16 B 条目，并非只看到字符串或猜名。

| 节 | 类型 | 文件范围（十六进制，长度） | 证据 |
|---|---|---|---|
| `.text` | PROGBITS | `0x34 + 0x1fc` | ARM 小节，实体是首块 `0x34..` |
| `.rel.text` | REL | `0x428 + 0x54` | link=15；条目诊断，不把超表尾字节臆补为第 11 条重定位 |
| `__ksymtab_strings` | PROGBITS | `0x53c + 0xdf` | 12 个零结尾导出名；位于首个真实节点的 body，而非 RAW `0x19759b8` 视角 |
| `.modinfo` | PROGBITS | `0x61c + 0xa8` | GPL/vermagic/depends，直接读得 |
| `.rodata.str1.4` | PROGBITS | `0x6c4 + 0x9c` | 可读消息与 `brcmutil/utils.c` 线索 |
| `__ksymtab` | PROGBITS | `0x760 + 0x60` | 12 条，每条 8 B，含相对值 + name 指针，经 `.rel__ksymtab` 挂钩 |
| `.rel__ksymtab` | REL | `0x10dc + 0xc0` | link=15；在末块数据里，搬运超首块长度时需用串联体 |
| `.gnu.linkonce.this_module` | PROGBITS | `0x7c0 + 0x12c` | 字段内可读模块名 `brcmutil`，是布局材料并非结构/装载已核 |
| `.note.gnu.build-id` | NOTE | `0x8ec + 0x24` | 既有模块身份材料 |
| `.ARM.attributes` | ARM_ATTR | `0x910 + 0x2c` | ARM 构建属性 |
| `.shstrtab` | STRTAB | `0x93c + 0xb5` | 17 个节名（含 null） |
| `.symtab` | SYMTAB | `0xc9c + 0x240`，link=16 | 36 条；可直接解析链接使用名称 |
| `.strtab` | STRTAB | `0xedc + 0x185` | 末块 412 B 串接后包含导入及导出名称 |
| `.data` / `.bss` / `.note.GNU-stack` | PROGBITS / NOBITS / PROGBITS | 读得 size 均为 0 | 体积为零，不意味着其队列语义为空 |

`.modinfo` 实读：`license=Dual BSD/GPL`；`description=Broadcom 802.11n wireless LAN driver utilities.`；`author=Broadcom Corporation`；**`depends=` 为空**；`vermagic=2.6.38.8 preempt mod_unload ARMv6 `。可见该小模块没有硬编码的模块间依赖，须通过 API 与外部调用者/内核配合。kconfig 的模组支持与上述版本线可核；这是原版合同，不是新内核产物。

**已从 `__ksymtab_strings` 读到 12 个导出名**：`brcmu_pktq_mdeq`、`brcmu_pktq_mlen`、`brcmu_pktq_peek_tail`、`brcmu_pktq_init`、`brcmu_pktq_flush`、`brcmu_pktq_pflush`、`brcmu_pktq_pdeq_tail`、`brcmu_pktq_pdeq`、`brcmu_pktq_penq_head`、`brcmu_pktq_penq`、`brcmu_pkt_buf_free_skb`、`brcmu_pkt_buf_get_skb`。从正确拼接后的 `.symtab`/`.strtab` 已可定位 `dev_kfree_skb_any`（`.symtab` 索引 12，`st_shndx=SHN_UNDEF`，`st_value` 低 16 位为 1、`st_size=64`；不把索引与值混写）以及 `__this_module`、`skb_put`、`consume_skb`、`skb_dequeue`、`skb_queue_tail`、`warn_slowpath_null`、`dev_alloc_skb`、`__memzero`、`skb_dequeue_tail`、`skb_unlink` 等模块相关符号；它们可作队列/skb 接口映射的线索。**未取得闭合全量重定位表之前，不把全部名称都列为已证必然参与的链接 imports，也不把任何新增名称/地址视作目标内核已导出。原始 `.symtab` 中大量条目存在重复/不寻常的 st_name、st_info 和地址组合；应以该实际记录表验证、而不是宣称为编译器已过的链接产物。** `dev_kfree_skb_any` 是明确可定位的内核接口；其他内核/API 实际绑定需按真实 Symtab/REL 语义及调用图核定。

## 与 brcmfmac、compat 的关系和新内核合同

1. **原版依赖不等于可原样复用。** 原片侧 `brcmfmac` 声明有 `cfg80211,brcmutil,compat`。实际实现可重建 brcmutil 的队列、skb 操作语义，为新内核匹配 `dev_kfree_skb_any` 和所需 API 供给及布局条件；**不能只凭 modinfo 版本字符串复制而省略版本/结构布局匹配**。全量 brcmfmac 调用者、其导出/导入列表及结构耦合未在本段逐一解析，需要在目标配置中另核。
2. **compat inode 122 不能用 `rewrite12_abi` 的错位表。** 122 是单独 ELF、有主流程确认而需在正确块体重组的模块；本段 109 的节表和导出名不能代填 compat。应逐项核对 `init_module`、`cleanup_module`、`crc8_populate_lsb`、`compat_ida_simple_remove` 等真实符号、`__versions`、内核导入及导出供给，决定保留接口重建还是自实现兼容包装。`tree` 任务未泛化到全量兼容代码，未给未经核实的兼容性徽章。
3. **版本与构建。** 在目标新内核启用 MODVERSIONS 时，为可复用导出符号生成与**新内核**一致的版本描述/CRC、struct module 布局、GPL-only/许可等；在禁用时可省该版本表但仍须其它接口/装载相容。把正确的 ARM EABI、调用惯例、布局及独立模块依赖编译成新产物，通过 ELF/节/重定位/生成接口检查再测试；不为旧二进制打补丁、冒充链接后的目标产物。**该证据支持设计接口，不支持直接加载原件/把原件当新内核模块。**

## 复核与边界

- 本报告采用按节点提取的实际 ELF 字节：第一节点数据从 `0x19745e8`，第二节点选择**数据从 `0x1975618`**，长度分别 4096、412；最终范围 `25025768..25030276`（0x19745e8..0x1975784）之外不属于拼接的后 412 B。4508 B 拼接后能从共用 ELF header 定位节表，同一视图中读取到 `.modinfo`、`__ksymtab_strings`、`.symtab/.strtab`；当前尚未将这些视图全部复原成完整 ELF 对象，节名的应用/重定位闭包是余下验证项。早期命令直接读 `0x19759b8+...` 或混用两个起点的诊断均已撤回，其二进制噪声串和空查询不能作为模块证据。`rewrite12_abi` 报的 `H+0x11c00` 同样不用于任何结论。
- [直接证据日志](abidata_verified.txt) 是由正确节点拼体后的只读结果；[早期诊断](parse_probe.txt)、[解析器开发稿](inspect_kmod.py) 保留查找/撤回的痕迹，不是自动完整 ELF/ABI 验证器。未继续扩搜、未生成可运行物。需要补做：确认 full `.symtab/.rel.*`、全局变量/重定位与全部真实未定义内核导入；对 122 compat 和 brcmfmac 做同等级解析；结合目标内核 kconfig/编译头核对版本/CONFIG_MODVERSIONS/GPL-only，再做新构建和受控验证。相机和谷歌算法规划在本任务外。
