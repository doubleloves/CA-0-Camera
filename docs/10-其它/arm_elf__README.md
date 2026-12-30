# J501 高段 ARM ELF 离线复核

任务：`tree-ac987daf40389334` / `elf-resolution`。仅读源文件 `D:/360行车记录仪/analysis/j501_parts/A7LS-Firmware.bin`，范围为半开区间 `[0x1660900, 0x2e20900)`；两端分别见 `UBI#` 和连续的 `FF`。未修改原文件，未运行、加载、重定位或导出可执行驱动。本页把**源字节中的 ELF 结构与可识别对象**与**未能闭合的节表/重定位**分开。

样本 SHA-256：`a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`。复核输出：[精简证据 JSON](elf-evidence.json)、[源信息完整输出](evidence-output.txt)、[初筛节表](triage.json)。JSON 中地址均相对于源文件起点；报告内地址也相同。

## 1. 有多少 ARM ELF 形状

对高段逐 4 字节排查，**143 个位置的 `7f454c46` 全部落在 4 字节边界**。其中 **139 个**同时有适合对应类型的可解释 ELF32 头字段：

| e_type | 含义 | 数量 | 解释程度 |
|---|---|---:|---|
| 1 | ET_REL，可重定位对象形状 | 12 | 见 CCM 节名/节候选及不闭合的反例；未还原为重定位完成对象 |
| 2 | ET_DYN，其中含 PIE 可执行形状 | 47 | 有多个 PH 表、入口代码、动态段与节名串互证的样本；不能统称共享库 |
| 3 | ET_DYN，共享库形状 | 80 | 不能据 e_type 全数认定可加载；后续节表检查有明显反例 |

计数来自 ELF32 小端、ARM `e_machine=0x28`、`e_version=1`、`e_ehsize=52`、`e_shentsize=40` 等字段，且至少有一项 `e_shoff`。故“139”是**头结构层面的候选数量**，不是139个已恢复模块。不能仅按原头声明的 `e_shoff/e_shnum` 推断文件对象边界；下表与证据 JSON 保留这个失败。

## 2. CCM 样本：真实 ELF 头、真实节名、候选 shdr 不闭合

源 `0x198f730` 的 52 字节头：`e_type=1, e_machine=0x28, e_version=1, e_entry=0, e_phoff=0, e_phnum=0, e_shoff=0x1378, e_flags=0x5000000, e_ehsize=0x34, e_shentsize=0x28, e_shnum=0x17, e_shstrndx=0x14`。`e_shoff=0x1378`，是相对对象起点的文件偏移，**不是**直接从对象起点读节表；记录这个歧义，不能把对象判成无关随机数据。

- 按 `0x198f730 + e_shoff = 0x1990aa8` 读，得到 `.build-id\0` 等节名字符串，而非空节头。
- **真源字符串锚点 `0x1990a04`**：从 NUL 起有 `.symtab`、`.strtab`、`.shstrtab`、`.rel.text`、`.rel.init.text`、`.rel.exit.text`、`.rodata`、`.modinfo`、`.rodata.str1.4`、`.data`、`.rel__verbose`、`.rel.gnu.linkonce.this_module`、`.note.gnu.build-id`、`.bss`、`.note.GNU-stack`、`.ARM.attributes` 等。
- **候选节表 `0x1990ad8..0x1990e70`**（920 B 的23条记录；`0x1990e70` 后4字节是 `00 00 07 00`，不能作为干净第24条 shdr 抹去）：候选表首项全零；后23项中以 `e_shstrndx=20`读第20项，名称字段是 `0x11`，确为 `.shstrtab`；第21项名是 `0x1`、类型 `SHT_SYMTAB`、链接22（字符串表）、`info=0x15`、`entsize=0x10`；第22项名是 `0x9`，对应 `.strtab`；末项名零，另含 `.ARM.attributes` 的 `SHT_ARM_ATTRIBUTES` `0x70000003`。**候选表起点比原声明 `e_shoff` 大 `0x30`**；此处是一个结构偏移线索，不能因此改源或宣称加载成功。
- 候选 `.text` 的名称真实、`sh_type=1/offset=0x34/size=0xcb0/align=4`。相对对象起点，数据为 `0x198f764..0x198fa14`，与 ELF 头后紧接着的代码相接。它不是 `0x1990ad8+0x34 = 0x1990b0c` 的零。该差别是**表承载位置/节数据起点不可混同**的直接反例。
- 候选 `.modinfo` 字段为 `name=0x4b,type=1,offset=0xd3c,size=0x88` 等；按表承载起点 `0x1990ad8 + 0xd3c = 0x1991814` 切片是 ARM 指令而非 modinfo。即便按**来源不同的真对象起点** `0x198f730 + 0xd3c = 0x199046c`，仍须单独复核；**不把此类字段作为已恢复字符串表地址**。
- 候选的 `.shstrtab` 在表承载起点下算到 `0x1991d7c`，实际是零窗（该区间有大量零，无法作为文本读）。故不能把候选列出的字段拼起来当全有效 ELF；反而说明不能随意把每项 `sh_offset` 当统一文件基址。这是原始排布/重排后的局部结构或索引错位问题；本报告不下“因去壳/压缩已验证”的成因结论。

这一对象周边的可见串是**独立的旁证**，不替代 shdr 合法性：名称串 `.symtab/.strtab/.shstrtab/.rel.text` 与节候选邻接；可读到 `lib80211_crypt_ccmp` 与 `lib80211_ccmp_*` 符号/描述、`description=Host AP crypt: CCMP`、`vermagic=2.6.38.8 preempt mod_unload ARMv6`、`depends=lib80211,compat` 等。`lib80211_crypt_ccmp.ko` 在初探的符号字段串中，**不作为已验证文件名**。可以高置信度说此处是 CCM 可重定位对象的结构/文本证据；不能用它声称已定位、重定位并恢复整个驱动的 `.text/.data/.rel.*`，或将 CCMP 名称映射到运行时接口。

## 3. ET_DYN：不仅是头，PH 和入口代码也更具体

下表按照源起点快照，文件名只为定位：

| 源偏移 | 类型/节数 | 入口代码旁证（Capstone 静态只读） | 字符串/结构旁证 |
|---|---|---|---|
| `0x2447f68` | ET_DYN，27 | `e_entry=0x86cc` 起是 `add r2,r3,#0x10`、`bl`、`ldr r2,[sp,#0xb8]`，可连续解码 | PH 表含 load/dynamic/got。附近 IPC 字符串（`/tmp/wifi/ipc.sock`、`connect`、`failed`、`cec_reboot` 等）提示 IPC/重启客户端；未证明与 CEC 物理实现或某执行入口唯一对应 |
| `0x2445f90` | ET_DYN，27（PIE 结构线索） | `e_entry=0x8800` 先像数据；在未确认映射时不当可执行入口 | 有 PH 表、`.dynsym/.dynstr/.interp/.dynamic/.got/.data/.bss` 串，`/lib/ld-linux.so.3`、`GLIBC_2.x`、`GCC_3.5` 等；需纠正节表或映射，不能只因 `e_entry` 失败而排除 |
| `0x1ca1130` | ET_DYN，27 | `e_entry=0x87d0` 为 `ldr pc,...`/`add` 等可读代码 | 有 load 段和动态段；早期以列头映射读取的 hash/dynsym 落到代码，需独立映射验证 |
| `0x2429790` | ET_DYN，28 | `0x9074` 起有寄存器/栈操作及 `pop {r4,r5,r6,pc}` | 多个映射和动态条目；只是 ELF PIE/库形状线索，非已证明独立应用 |
| `0x27383f8` | ET_DYN，27 | 名义入口 `0x9688` 起符号化像数据，不据此定函数 | PH load 第二项出现 `vaddr=0x112000`,`filesz=0x4f8c`,`memsz=0x28dd8`，是**映射层**可研究样本；动态标签随布局不能直接当链接器列表 |
| `0x2bf8e90` | ET_DYN，27 | `0x9094` 为 `ldr r2,[sp,#0x1e8]` 等 | 可见 `SIOCGIWSPY`、`/proc/net/`、无线地址与异常串；只能说明此处含无线相关数据/功能线索，非完成接口映射 |

以 `0x2447f68` 为例，直接读的 PH 表从 `+0x34` 开始，32 字节/条：`PT_PHDR(0x70000001)` 在文件偏移 `0xc28` 处 `vaddr=0x8c28`；`PT_LOAD` 有 `file offset 0,vaddr 0x8000` 和 `file offset 0xc74,vaddr 0x10c74`；`PT_DYNAMIC` 在文件 `0xc80`、虚拟地址 `0x10c80`、长度 `0xf0`。这些字段从同一对象附近真实原始字节可读，提示装载偏移不能默认 0。详细所有 PH/section-name 证据保存在 JSON 与文本中；没有实际上映射或运行程序。

**PIE 反例**：`0x2445f90` 名义 `e_shoff=0x127c`，文件 `+0x127c=0x244720c` 是 `.jcr/.dynamic/.got/.data/.bss/.ARM.attributes` 节的字符数据，不是 40 字节乘27项的合法 shdr 区。`0x2447f68` 的 `e_shoff=0xee4` 目标 `0x2448e4c` 开始是0，但其后也不是按 shnum×40 可闭合的完整节表。附近可见 `0x2447154` 或 `0x2448d8a` 指向 `.shstrtab/.interp/.note.ABI-tag/.hash/.dynsym/...`，以及与真实 PH 一致的 `.dynamic/.got/.data/.bss`。这些支持“有重排/错位或缺失的节元数据”，**并非整个 ET_DYN 无效**，也不足以证明压缩算法或已去壳。

## 4. 能定位与还不能说的范围

- 可以复核源文件中的若干 ELF 结构、PH、对应嵌入式数据/库名特征、CCM 的节名字符串和可重定位文件属性。可给父报告供“系统镜像内有对象与分片”的线索。
- 未形成全 139 个对象各自的正确 `(e_shoff, e_shstrndx, sh_offset origin, mappings)` 映射；初筛中只有 CCM 候选通过该不规则节的验证，且仍有小偏移疑点/重大点不一致。不能把早期 `triage` 的数字当合格对象数、函数数或驱动数量，也不能将任一头作为运行入口。
- 未验证压缩/去壳容器，未证实哪个 shdr 被删除，未恢复符号表+所有节的内容/原始边界/重定位；未证明可在 J501 上安装或加载。这里报告的是坐标、已读原字节、互证以及负证据，保留 `.ko`/驱动文件提取失败和严格 ELF 解析失败。
- 初筛 `triage.json` 的 `matched=23` 只表示“23项都能在字符串表取到名字”，不是通过全节校验的计数；`got_shdr=48` 是 `0x1990ad8 - (0x198f730 + 0x1378)` 的候选表位移，不是已证实的缺失45条或标准格式增量。其中值保留供复算。

复核脚本：`evidence.py` 打印原文/结构检查，`compact.py` 输出精简 JSON，初筛 `triage.py` 用不规则候选验证。所有脚本仅离线读取源文件；结果仅供静态分析，勿对被调用驱动做实际加载或重定位。
