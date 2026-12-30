# task-81｜v214 的声明节表落点、程序头与边界

共享任务 `task-81`，树 `tree-5c4af7b5fd846cce`。仅读[原片](../j501_parts/A7LS-Firmware.bin)并写本目录；独立 PowerShell `Get-FileHash`、Win32 `FileStream` 读到 48,369,664 B、`a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24c4c5c677268dad`。已读[第八轮纠偏](../static_round8_boot/REPORT.md#L3)的固定窗和撤回[段落](../static_round8_boot/REPORT.md#L9-L10)及[第七轮 ELF](../static_round7_elf/REPORT.md)。以下 `P=0x1ca3660` 只是原片坐标；没有目标执行、加载、重定位或仿真。

**首要结论。** 头内 `e_shoff=0x3ce8` 按载荷起点读落 `P+0x3ce8=0x1ca7348`。该处原字 `64 79 6e 00 2e 72 65 6c 2e…` 是 `dyn\0.rel…` 的节名字符素材；解释成 `sh_name=0x6e7964` 时，数值虽在 `0x1b` 个字节范围内，但落处没有正常区名，它也不是 26（0..26）的节号；后续字还落在 `.rel.plt` 等名字上。按题述末项起点 `0x1ca7760` 初读 `type=5, addr=0, offset=4`，不是正常末节的字段组合；末四字 `08 00 00 00` 所对应的类型 8 也须有实际项边界。这些读法不产生一张可证实可用的 ELF 节表。有限定长窗口也不足以筛选全片其他候选表。

## 1｜真实坐标与字段

- [字段原字](static-windows.readable.txt#L2-L5)：`e_ehsize=52`，`e_phentsize=32, e_phnum=8, e_shentsize=40, e_shnum=27, e_shstrndx=26`，`e_entry=0x8838, e_phoff=0x34, e_shoff=0x3ce8`。固定窗中 `P+0x34..P+0x134` 为 8 个 32 B 的表项字节窗；第 0、1 条以 `PT_LOAD` 值 `1` 开头，分别写 `p_offset,p_vaddr,p_paddr,p_filesz,p_memsz,p_flags,p_align` 为 `(0,0x8000,0x8000,0x3a5c,0x3a5c,5,0x8000)` 和 `(0x3a5c,0x13a5c,0x13a5c,0x178,0x17c,6,0x8000)`。`e_phoff=0x34` 落在 ELF 头内，8 条固定项又都确实有可读原字；这既不证明任何装载行为，也不单凭非零 `p_offset` 排除相对基址的解释。
- **另外的表落点反例。** `e_shoff + e_shnum×e_shentsize = 0x3ce8+27×40=0x4120`；与真实 `P` 相加，末尾是 `P+0x4120=0x1ca7780`。那是下一节点的非零字头 `03 00 00 00 58 3b 01…`（[尾部实际字节](static-windows.readable.txt#L8)），不是空的节表终止窗；按同起点 `0x1ca7760` 初读的末项为 `type=5, offset=4, sh_name=0x3a68`，也不是占 88 B 文本窗的节名素材。即便假定“表全在载荷”，有效源也只够 `(0x4120-0x3ce8)/40 = 14` 项（含余 `0x240` B）。先见文本反例，不把剩余字节、跨节点字节或被截短的项目当其他节表；该算术不决定真实 Flash 上如何映射。
- **五叶仍可按已知节点读，未据此拼出正确节表。** 按前述固定五叶边界，`P+0x1000×k` 的五段各取 `4096 B` 原片窗，末四字节分别为 `0xebfffde0, 0xebfff9ec, 0x662f3c2e, 0x70000001, 0x000000e8`；其中首两句分别是 `ldr lr,[pc,#0x23c]; bl #…` 与 `ldr lr,[pc,#0x23c]; bl #…` 的字节形态，不是通常的 CRC32 尾字段（仅静态识码）。直接只读 `zlib.crc32` 对每叶前 4092 B 得 `0xbc952677, 0x08d29b2b, 0xf3acc6ee, 0x8603d5f9, 0x36475554`，五项都不等。这只是把旧的末四字节会话语境作对照，不能换成不同叶界的 CRC，更不把它断为原片损坏。`P=0x1ca3660` 起点 `7f 45 4c 46` 亦已直接读到。

## 2｜有边界的有限反例

- **跨证据的偏移反例。** 若把旧 ELF 的 `p_offset=0xc74` 当作 v214 内偏移，落 `P+0xc74=0x1ca42d4` 的窗 `00 10 91 e5 00 30 a0 e3…`，与该处旧报告所指真实 `P+0x3a5c`（`fc ff ff 0a 04 10 41 e2…`）不同。旧 `0x2450c4c` 是原片中旧 ELF 表与代码混合区的字 `07 30 c5 e5…`；不从它补出 v214 节表，也不重挑 SELF 假说。`P+0x4120` 与下一节点分界是本次判定“表越界”的依据；`P+0x4120` 至 `P+0x1000` 之间的非零字节（例如 `0x1ca7a40` 的 `03 00 28 00…`）不得因空余容量而并入载荷。
- **有界 Python 日志保留失败，不当作原片损坏。** 最后一跑 [stdout 确实列出原片 SHA](crc-inspect.stdout.readable.txt#L1)，而脚本内引用比较失败、[stderr 仍为 KeyError: 9210692](crc-inspect.stderr.readable.txt#L8-L17)，[真实退出 1](crc-inspect.exit.txt)；较早的[末次字段尝试](verify.v4.stdout.readable.txt)有真摘要但错误地记了 `False`，[退出失败](verify.v4.stderr.readable.txt)，更早[运行](observed.stdout.readable.txt)也实退 [1](observed.exit.txt)。它们是主机读回、断言与偏移检查的实现问题，未当作损坏证据；本报告字段先由独立的定长原片读窗确认，未将脚本失败归并成通过。
- **读取没有作动态性推断。** [这个定格原字窗](static-windows.readable.txt#L19-L34)含 `0x1cab660` 的 `07 00 53 e1 f7 ff ff 3a…` 与 `0x1cb70bc` 的 `04 10 95 e5 18 20 8d e5…`，同时有文本及记录字节；不是一概“像指令”即代码或装载器。没有提供到真实读取器、按节点解析/搬移的调用证据，也没有据此制作可执行对象。

给主线：`e_shoff` 读法可作确定的布局反例；“声明节表越五叶”不裁定实际装载、损坏或另一修复步骤。仍需已证装载入口/调用链；其余旧证不变。
