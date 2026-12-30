# 第二轮：只读 ELF 局部装载字段与入口交叉验证

树 `tree-35c8fd9fd1b7ab6c / highfs-and-elf`。镜像二进制哈希（前后各读一次）均为 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`。本目录仅有脚本、字段与摘要；没有生成可执行文件、完整 ELF、重定位表、内存映像或文件系统。字段用 `<`（小端）按原 `EI_DATA=1` 读取；没有反交换操作。诊断用的字节查看不使用任何 `r_offset`。
4 个样本按原 `e_phoff=0x34`、`e_phentsize=32` 完整读出 PH (8/9/8/5 条)，没有只读前若干条。局部结论不扩展为 139 个对象的全量审计。入口反汇编仅解码已定位的小块，未模拟或跳转分支。

## 样本字段与所证明的结构

| 源文件 ELF 偏移 | 原 ELF/PH | 原入口与文件内入口 | 观察 |
|---|---|---|---|
| `0x18013d0` | e_phnum=9, e_phoff=0x34，0x18013d0..0x1801404 等原始字段 | `e_entry=0xb80`；`0x1801f50`，落入 LOAD 索引 `[3]` | Original e_phnum is 9. PT_PHDR p_filesz 0x120 with p_vaddr 0x34 and original PH at file +0x34 -> 9 items., PT_INTERP p_offset 0x2a98 is inside LOAD p_offset=0, p_vaddr=0 and reads fc2083e5542093e50120c2e3, conflicting with an interpreter path at this slice. |
| `0x2447f68` | e_phnum=8, e_phoff=0x34，0x2447f68..0x2447f9c 等原始字段 | `e_entry=0x86cc`；`0x2450634`，落入 LOAD 索引 `[3]` | Original 8-PH table 256 bytes; the separate copy at +0x1034 is byte-identical, not copied into any supposed loader memory., Entry is in first source LOAD. AT_PHDR value 0x8000 maps to the start of the raw header material, not the PH table. |
| `0x2445f90` | e_phnum=8, e_phoff=0x34，0x2445f90..0x2445fc4 等原始字段 | `e_entry=0x8800`；`0x244e790`，落入 LOAD 索引 `[3]` | The first-PH offset arithmetic creates a header/PH overlap. That is a counterfactual coherence constraint, not proof of a runtime image., DYNAMIC p_offset reads ASCII /lib/ld-linux.so.3, identical to the bytes at the other sampled program DYNAMIC window. This is not a confirmed DT_NULL-terminated dynamic list. |
| `0x1b635e8` | e_phnum=5, e_phoff=0x34，0x1b635e8..0x1b6361c 等原始字段 | `e_entry=0x504`；`0x1b63aec`，落入 LOAD 索引 `[1]` | Native code-form startup at original entry and a contiguous PHDR region in LOAD 0; not an assertion that all GNU headers are independently meaningful., PH table includes PT_PHDR. This is the most direct small-table-to-code match. |

## 对应原始字节及可证边界

### `18013d0`
- 头部与完整 PH 合计 `0x18013d0..0x1801524`，SHA-256 `eb29354ac8ff57b7c6235d8124d42e45b8eb4665f9a12d4cb18f3b20b9503d57`。每个 PH 的 32 B 原字与范围和窗口哈希在 JSON。
- 原入口字 `0xb80`，文件块 `0x1801f50`，原文 `14309fe514209fe503308fe0022093e7000052e31eff2f01c2ffffea70a40000b400000008402de938309fe538009fe5`。
- 以原文件字节起点为 ARM 条件解码前几条: `0xb80: ldr r3, [pc, #0x14]`; `0xb84: ldr r2, [pc, #0x14]`; `0xb88: add r3, pc, r3`; `0xb8c: ldr r2, [r3, r2]`。这些是字段与原字节对照，不足以单独证明有效入口或调用链。
- 声明 `2` 号段窗口 `0x1803e68..0x1803e7c`（`20` B），SHA-256 `ccca088aa6a5e0ef8c2f789c277d2a517b621baf7d85aa2137bcf6d2d6bdc960`。开头原字 `['0xe92d4008', '0xebfffee1', '0xe590304c', '0xe5d32007']`；首个 32B 行的显式十六进制见 JSON。
- 声明 `5` 号段窗口 `0x18042d0..0x18043d0`（`256` B），SHA-256 `a2e8b372b6c875d9120e7b6686394ff059f69b119c8c0c4e6e170fd8214f911f`。开头原字 `['0x0', '0x0', '0x33', '0x0']`；首个 32B 行的显式十六进制见 JSON。
- DYNAMIC 原字节符合 `push {r3, lr}`、`bl +0x2628`，同一入口样本的 PT_INTERP 也相符。这是与 PH 声明类型不一致的静态观察；这些字串可能来自共享模板，不据此排除另一种封装或映射解释。已按原 `p_offset` 实际读取的字形见 JSON，未置零、换端或补齐为清单。
- Original e_phnum is 9. PT_PHDR p_filesz 0x120 with p_vaddr 0x34 and original PH at file +0x34 -> 9 items.
- PT_INTERP p_offset 0x2a98 is inside LOAD p_offset=0, p_vaddr=0 and reads fc2083e5542093e50120c2e3, conflicting with an interpreter path at this slice.
- PT_DYNAMIC p_offset 0x2f00 is inside a LOAD, but matches instructions at the nominal table start; no DT_NULL-separated table established.
- e_entry points at code only. This does not establish a full startup vector or a call boundary.
- PHDR, EXIDX, RELRO, original payloads together are local evidence; table/overlap do not make a loadable ELF.

### `2447f68`
- 头部与完整 PH 合计 `0x2447f68..0x244809c`，SHA-256 `c8c1803a2a09d4792cc4289a3dbb53d0d90a868273a7f86a52f3e5ac5ea0fb03`。每个 PH 的 32 B 原字与范围和窗口哈希在 JSON。
- 原入口字 `0x86cc`，文件块 `0x2450634`，原文 `102083e2e4fcffebb8209de501198de20400a0e1c81081e2282082e217fdffeb200094e5818c8de2000050e31f1080e2`。
- 以原文件字节起点为 ARM 条件解码前几条: `0x86cc: add r2, r3, #0x10`; `0x86d0: bl #0x7a68`; `0x86d4: ldr r2, [sp, #0xb8]`; `0x86d8: add r1, sp, #0x4000`。这些是字段与原字节对照，不足以单独证明有效入口或调用链。
- 声明 `2` 号段窗口 `0x244809c..0x24480af`（`19` B），SHA-256 `e209438aa73012a20e11037fc2a23d6aa9233c34d993964d15a855d5802829d0`。开头原字 `['0x62696c2f', '0x2d646c2f', '0x756e696c', '0x6f732e78']`；首个 32B 行的显式十六进制见 JSON。
- 上述 19 B 的 DYNAMIC 窗口首个源行是路径字符串 `/lib/ld-linux.so.3`，不是已验证的 DYNAMIC 表。未以 `DT_STRTAB` 等值直接作文件偏移，也不以 8B 标签试算结果猜装回。
- Original 8-PH table 256 bytes; the separate copy at +0x1034 is byte-identical, not copied into any supposed loader memory.
- Entry is in first source LOAD. AT_PHDR value 0x8000 maps to the start of the raw header material, not the PH table.
- Load 0 and DYNAMIC are file-window-contained. DYNAMIC p_offset lies inside LOAD 1 as well; but exact DT content and its allocation are NOT established.
- RELRO condition is only a pointer-containment diagnostic. Out-of-range pointers are not treated as file offsets.
- Nominal shoff falls in zeros. The failing 40B section row at that source position does not imply the original ELF lacks sections.

### `2445f90`
- 头部与完整 PH 合计 `0x2445f90..0x24460c4`，SHA-256 `38dd01d0838c861737edfadd0a78a4a00a9eaa8ad603dfabe0cf14b26a695df2`。每个 PH 的 32 B 原字与范围和窗口哈希在 JSON。
- 原入口字 `0x8800`，文件块 `0x244e790`，原文 `12000000b4000000648c0000000000001200000047020000708c000000000000120000006f0200007c8c000000000000`。
- 以原文件字节起点为 ARM 条件解码前几条: `0x8800: andeq r0, r0, r2, lsl r0`; `0x8804: strheq r0, [r0], -r4`; `0x8808: andeq r8, r0, r4, ror #24`; `0x880c: andeq r0, r0, r0`。这些是字段与原字节对照，不足以单独证明有效入口或调用链。
- 声明 `2` 号段窗口 `0x24460c4..0x24460d7`（`19` B），SHA-256 `e209438aa73012a20e11037fc2a23d6aa9233c34d993964d15a855d5802829d0`。开头原字 `['0x62696c2f', '0x2d646c2f', '0x756e696c', '0x6f732e78']`；首个 32B 行的显式十六进制见 JSON。
- 上述 19 B 的 DYNAMIC 窗口首个源行是路径字符串 `/lib/ld-linux.so.3`，不是已验证的 DYNAMIC 表。未以 `DT_STRTAB` 等值直接作文件偏移，也不以 8B 标签试算结果猜装回。
- The first-PH offset arithmetic creates a header/PH overlap. That is a counterfactual coherence constraint, not proof of a runtime image.
- DYNAMIC p_offset reads ASCII /lib/ld-linux.so.3, identical to the bytes at the other sampled program DYNAMIC window. This is not a confirmed DT_NULL-terminated dynamic list.
- e_shoff if interpreted as decoded relative file offset lands in ASCII section-name material, not a table of 40-byte rows.
- Partial structural evidence is true; no proven loader layer, packing method or hypothesis of truncation is established by that alone.

### `1b635e8`
- 头部与完整 PH 合计 `0x1b635e8..0x1b636bc`，SHA-256 `65a1b4b547c726b2a2bd5830e39930e01b2fe6ddd0f042d2acf5f05e90a387f4`。每个 PH 的 32 B 原字与范围和窗口哈希在 JSON。
- 原入口字 `0x504`，文件块 `0x1b63aec`，原文 `14309fe514209fe503308fe0022093e7000052e31eff2f01f2ffffea148300001400000008402de938309fe538009fe5`。
- 以原文件字节起点为 ARM 条件解码前几条: `0x504: ldr r3, [pc, #0x14]`; `0x508: ldr r2, [pc, #0x14]`; `0x50c: add r3, pc, r3`; `0x510: ldr r2, [r3, r2]`。这些是字段与原字节对照，不足以单独证明有效入口或调用链。
- 本样本未列 DYNAMIC 窗口；入口声明不是已验证可用入口。
- Native code-form startup at original entry and a contiguous PHDR region in LOAD 0; not an assertion that all GNU headers are independently meaningful.
- PH table includes PT_PHDR. This is the most direct small-table-to-code match.
- Nominal shoff falls in zeros. No complete sections or relocations/loader state proved.

## 局部数据而非完整装载材料

- 在 `0x18013d0`，9 条 PH 恰占 `0x1801404..0x1801524`，第三条起才是 LOAD。第一条 `PT_ARM_EXIDX` 原段 `p_offset=p_vaddr=0x2b3c`、`p_filesz=0x168`；第二条 `PT_PHDR` `p_offset=p_vaddr=0x34`、`p_filesz=0x120`。旧提示的一轮只读前 3 条；`3` 是 AT_PHDR 数值，不是原 `e_phnum`。
- 在 `0x2447f68`，由原 PH 的 `p_offset` 读出的 NAME/DYNAMIC/LOAD 范围分别是 `[0x244809c,0x24480af)`、`[0x2448be8,0x2448cd8)`、`[0x2447f68,0x2448d38)`：LOAD 覆盖完整 DYNAMIC `p_offset` 文件范围；另有 LOAD `[0x2448bdc,0x2448d38)` 亦覆盖该 DYNAMIC。此时是**原 PH 描出的文件范围包含**，不是假设 `p_vaddr` 可直接查文件。第一 LOAD 的 `p_vaddr=0x8000` 的起始字节为 ELF 头 `7f454c46`；`AT_PHDR=0x8000` 指到连续源字节首，不是 PH 文件 `0x2447f9c`，不能直接证实 `AT_PHDR→原PH文件`。
- `0x2447f68` 与 `0x2445f90` 的原 DYNAMIC 窗口长度均为 `0x13`（非 8B 倍数）、字节哈希同为 `e209438aa73012a20e11037fc2a23d6aa9233c34d993964d15a855d5802829d0`，原始开头即 ASCII `/lib/ld-linux.so.3`，这是路径字符串而非合法动态清单。`0x18013d0` 的 DYNAMIC 为 256 B，原字节体现 ARM 指令形态；该样本的 PT_INTERP 原源码字节也同样如此。不能由字节形态单独确定它是否参与装载。
- 在 `0x1b635e8`，入口 `0x1b63aec` 的 `ldr r3,[pc,#0x14]` 等启动形态与 `0x1b6361c..0x1b6365c` PHDR 字节可同对读；PHDR 原始 `p_offset=0x34`、`p_vaddr=0x34`、`p_filesz=0x74`。`0x2447f68` 按自身 `p_vaddr-相对p_offset` 基址 `0x8000` 算，`AT_PHDR=0x8000` 对应 VA `0x8000`；原 `PT_PHDR.p_vaddr=0x8034`、`PT_PHDR.p_offset=0x34`，不是 `0x8034` 物理字节标记为 AT_PHDR。`18013d0` 的 AT_PHDR 对应 VA `0x34`，其 `PT_PHDR` 另有 `p_vaddr=0x34`；这只能确认该 PH 表槽，不能证明向量整体。这只是静态标签和字节位置检查，不能凭入口形态确认可用启动向量。
- 所测样本有真实的头、PH以及若干正确、可闭合的**文件范围/原字段关系**；可报告的 “局部装载描述数据” 仅指这些源片内的头/PH及字节描述的证据。不是可交付的 ELF，更不是已证实可运行的局部映像。动态表标签/最终值、节表、解析/重排步骤、ELF被实际消费/截断/封装的原因以及程序身份仍未证明。
- 只在脚本中，把各 LOAD 的**原始文件字节**按该条同字段 `p_vaddr` 作纯计数对照，不创建文件/映射/执行上下文。`2447f68` 的实际 `e_entry=0x86cc`，文件块 `a+0x86cc=0x2450634` 在 LOAD3 的源范围（`a+0..a+0xc74`），但在所声明的 VA 域 `0x86cc` 落在 LOAD3 的尾段（`0x8c74..0x8c78`，按 `p_memsz` 的零初始区对照，不据此认定真运行 `.bss`）。该对照与入口源文件字节不同；这是源 PH 域与零初始字节的张力，不证明实际装载或可执行入口可用。`0x34` 等仍未被 LOAD 字节覆盖的原情形，连同 AT_PHDR 对原 PH 槽的静态核对，也提醒不能互相代替**文件域、虚拟域与真实装入状态**。`18013d0` 的 `0x34` 和 `e_entry=0xb80` 按同段 `p_vaddr` 与 `p_offset` 可在内存字节表里取到一一对应的原始字节；这只是字段对应，未证实实际装载。
- 样本不含已核实的重定位。不把 `r_offset`、`d_ptr`、`e_entry` 一概当文件偏移；脚本的“PH 文件范围”仅用 p_offset/p_filesz，哈希和各段起点均标类型。`e_entry` 的有限源文件定位仅用于定位原字节作对照。不排除更广义解释，但未将猜出的修正方式作为事实。

