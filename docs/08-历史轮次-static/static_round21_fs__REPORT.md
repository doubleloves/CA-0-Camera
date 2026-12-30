# 第二十一轮｜固定 A/B 索引的原字与两路资格

`tree-4d9550d543b57650 / r21-fs / task-133`。仅写本目录；只读[原片](../j501_parts/A7LS-Firmware.bin)及 R19/R20 fs/report、相关已存标准源码摘录。PowerShell 独立复核 **48,369,664 B**、SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24c4c5c677268dad`，此前工具摘要与 R20 同值。没有执行/加载/仿真目标固件、ARM 或设备操作；没有文件系统解析器、镜像、恢复件或对旧证的编辑。末尾所列主机失败只是读字脚本自身问题，不改原片或标准。

## 1｜重读四头与 32 支：数字复现，收紧资格解释

读回全部四枚 188 B **普通 type9 头**及 32 个**实际定长 20 B 分支记录**（[逐支原字、字面/算术字段和坐标](words-5.stdout.txt)，[实际机器退出](words-5.exit.txt)；该次 stderr 为空，未另存空 stderr 文件）。四个起点是给定 A/B 父与后继，不从魔数、SQ、CRC 或映射选择根。标准[公共头](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L429-L437)、[分支](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L733-L758)与[长度式](../rewrite21_ubi/refs/fs__ubifs__misc.h#L253-L261)给 `28+(12+8)×8=188`；四头读取的 `child_cnt=8`、`level=0` 与各组表项一致。[独立同域 CRC 对六段边界内记录](crc-short-2.stdout.txt)：初值全一，位流与**去掉末尾异或的主机 CRC**同域，四个头的存储与复算数相同；初版 `probe_words.py` 中半成品 CRC 域断言不是原字或完整头失败。CRC 只验收这些局部数目，不判根或提交。

**两路资格要分开执行**。标准 [`read_znode` 的层分支和范围](../rewrite21_ubi/refs/fs__ubifs__tnc_misc.c#L304-L359)对 `level=0` 的每个有效分支先做范围、再作 `continue`，不在这次索引读操作内部递归求普通叶；[叶的读取门 `try_read_node`](../rewrite21_ubi/refs/fs__ubifs__tnc.c#L453-L487)另核魔数、头类型、长度、CRC；[TNC 普通读取](../rewrite21_ubi/refs/fs__ubifs__tnc_misc.c#L458-L493)由传入键求类型调用读器，再要求读后节点键相等。R19 的“因层0不送叶路径，因此 type0 支已被拒绝”与“内层路径因 type1 拒绝，因而叶 type1 也不行”不能混为同一路。

| 重读实际索引 | 层/子数 | 十六支中的精确例外（其余为 type1、4144 B） | 标准格式条件后的剩余资格 |
|---|---:|---|---|
| A 后继 `0x2c417c0` | 0 / 8 | 第二支原片 `0x2c417f0`：`15000000 28d70000 a0000000 47000000 00000000`。lnum 21，offs `0xd728`，len 160，键低字 71、高字 0 | 索引内范围通过；若作为普通 inode 叶，键类型=头类型0、160..4256 的 inode 范围也通过。**字段只通过这两条资格门，不代表实体或目标通过。** |
| B 后继 `0x2c4e0c0` | 0 / 8 | 末支原片 `0x2c4e168`（同 `[0x2c4e614,0x2c4e628)`）：`45000000 00000000 30100000 e7000000 58000020`。lnum 69，offs 0，len 4144，键低字 231、高字 `0x20000058` | `key_type = (u32(0x20000058) >> 29) = 1`；索引内范围通过；叶范围为 40..4128（0..4096 的 data 载荷＋48 B 头），**4144 小于端界但超过上界**。即使假定目标是 type1，长度也不符；不是按 lnum 或当成 type9 判错。 |

- **[类型、位宽与源字段](../rewrite21_ubi/refs/fs__ubifs__key.h#L23-L34)**不是从节点尾字节猜；键高字低 29 位分别为 `0`/`0x58`。[data 读器](../rewrite21_ubi/refs/fs__ubifs__tnc.c#L469-L485)要求 `ch->node_type==1`，由 [ubifs_check_node](../rewrite21_ubi/refs/fs__ubifs__io.c#L123-L132)和[范围初始化](../rewrite21_ubi/refs/fs__ubifs__super.c#L553-L580)在 CRC 前先检 40..4128，故即使假定目标确为 type1，也不能仅因类型同号而通过长度门。标准 [data 结构](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L539-L558) 有 48 B 头；对 type0 inode，结构 160 B 再加 `data_len`、最大 4096 B，[范围与读取后加载](../rewrite21_ubi/refs/fs__ubifs__super.c#L141-L178)。48..188 是假设 `fanout=8, key_len=8` 的**内层索引目标**边界；4144 的 type1 不能在这个内层检查误用作界限来否定。
- **原片 32 支无标准范围算术上的例外**：逐支原 `lnum` 均 ≥5、`offs % 8 = 0`、`offs % 129024 + len <= 129024`；这只验字段。真实 `main_first`、映射、树内容、叶键匹配及读取结果未由假定标准格式证明。[扫描函数](../rewrite21_ubi/refs/fs__ubifs__scan.c#L199-L224)只让 type0..3 进入公共键位置，索引 type9 不走普通节点的 `ino->key` 读取。不能把索引头后 `+24` 的子数、或 [inode `data_len` 的偏移](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L488-L512) 挪作 B 的叶键；也不拿同号 231 的索引支来替代。
- 普通 [`ubifs_tnc_locate`](../rewrite21_ubi/refs/fs__ubifs__tnc.c#L1443-L1495) 是已存源码里的查找路径，不是本片挂载成功证据。[type1 快速读器](../rewrite21_ubi/refs/fs__ubifs__tnc.c#L469-L485)与上层读取门按既存条件解释，未实际调用。若从 R17 明定的 A 公式 `0x2ca1100+(21-1)×0x1f800+0xd728` 落至 `0x194e828`（**仅为物理显式算术核点**），该处为普通 type9、189（`0xbd`）号、188 B。“`0xbd` 的 type1键低字 0xbd=`189` 不相等”和“头 type9≠分支键type0”是两个独立反例；同号不能补这两个字段。

## 2｜有区分力的普通节点实值、反例与 CRC

- **固定控制 `0x194e828` 的 24 B 为** `31181006 c7999dcc 57010000 00000000 a0000000 00 00 0000`（[原字输出](words-5.stdout.txt)，“R19_given_ordinary_candidate”）。当按标准 inode 解释原始字时：SQ 343、len 160、type0、`data_len` 在 `p+132`，该短控制实际落盘 `data_len=0`；[CRC 跨核](crc-short-2.stdout.txt) `crc32(p+8,p+160)−xor = 0xcc9d99c7` 与存储相等。`160+0=160`、`data_len≤4096` 与 inode 最小长度相容，但只有静态字段校验，无模式/父子目录、同键读取成功、内容或提交证据。A 第二支的“假定直接 P0 算术”检查 `0x194e108`（R17 公式 `0x1941100+0xd728`）24 B 为零；因中间存在差异，**不能拿这个落点的零字断言原分支在真实映射中读失败**（两者相差 `0x720`）。
- **普通短头跨类型反例 `0x2ca1100`**（k178,+0x800）：`31181006 4347661a 05000000 00000000 00020000 07 00 0000`，SQ 5、len 512、type7；[独立 CRC](crc-short-2.stdout.txt) `0x1a664743` 与存储一致。[同域 `0x2c81100`](crc-short-2.stdout.txt)（k177,+0x800）是 SQ 4、len 4096、type6、存储/复算 `0x7f97cd6d`；`+0x7b80` 两处均为 FF。直接 `0x1660900+k×0x20000+0` 在上述样点的开头均为 `UBI#`，故“异槽同头”并非这里的 `+0x800` 与 `+0x20000` 所复现，也未以其它偏角逐项解释。标准字段 `vol_id/lnum` 分列见[VID 布局](../rewrite23_ubi_vtbl/refs/drivers__mtd__ubi__ubi-media.h#L278-L295)。**对固定点仅见原字与数值一致，不把任何一种算术升格为逻辑卷映射。**
- R18 的独立点 `0x1821100` 头实际 type1（不是 type0），SQ 50、len 4144、CRC `0x92f82710`；边界后 `0x1821080` 是 FF，`0x1821180` 出现 ASCII `fsent\0__isalnum_l\0tdestr`。4160 B 读取的前 160 B 没有另一枚内部节点头，不能从这里制造 R19 的“160 B局部普通类型0”。R19 局部 `0x2cb3728` 重读 160 B 为 FF，对应当前 A 假定落点则见上一段；未把这些局部字变作成棵树的桥。

## 3｜把“映射候选”收窄为一个可复算的候选，不当作边

只追 A 后继第二支的 **P0-直址假定 `0x194e828`**（旧 P0 公式、非卷号和分支的组合本可计算）：它**数字上**有匹配魔数/声明长度/CRC的 type0 普通头，且其初始 `data_len=0`。但键头和数值不证明这条映射、分支到叶的匹配或普通节点可挂载。反过来，以同支、`lnum=21` 的 [R17 给定 UBI 物理样点 k=23 的数据起址](../static_round17_fs/REPORT.md#L44-L49)做一次已知坐标对照，`0x1941100+0xd728=0x194e828` 碰巧回到了同一点；只是文件算术，**不是** R17 那种由该物理槽直接观测的 UBI 卷逻辑 `lnum=23` 得证，更不证明同 `lnum=21` 的 UBI 槽 `k=23`、也不证明 `0x1941100` 的普通 header 与 A/B 有父子关系。本片此处可见的 header 和候选与独立普通节点对照，不能连接树的内容；固定点之外不搜索其他偏移，也不替换公式来挑绿。

## 4｜主机核对真实失败、适用范围与未闭

- [原字输出](words-5.stdout.txt) 与 [CRC 核验](crc-short-2.stdout.txt) 各有 exit 0、空 stderr。原字输出覆盖 4×188 B 与 32×20 B；CRC 仅复读 4×188 B、两枚短对照 160/512 B（含合成域自检）。没有运行或安装 Capstone/原码/FS 解析器；未做范围外扫描，也未从原片提取镜像、内容或恢复件。
- 如实保留手动捕获/输出：[words-1 早期捕获重复失败](words-1.stderr.txt) 是 `TypeError` 重复开文件（[退出](../words-1.exit.txt)）；首次手动启动 exit 1 见[launch-fail-1.exit.txt](launch-fail-1.exit.txt)。[words-2.stderr.txt](words-2.stderr.txt)、[words-3.stderr.txt](words-3.stderr.txt) 是摘要字面误抄，退出同为 1；[words-4.stderr.txt](words-4.stderr.txt) 是中间精简脚本仍引用既有辅助名 `NameError`；[words-final.stderr.txt](words-final.stderr.txt) 是删去全片摘要定义后仍引用 `SOURCE` 的 `NameError`。该全片摘要由 PowerShell 独立重读；脚本最终版只读取有限样本，不声称它自行复算全片。
- [selftest 早期失败](selftest.stderr.txt) 为合成门表的预期值写错，随后数版也保留相应[退出](selftest-7.exit.txt)/[stderr](selftest-7.stderr.txt)。最终版仍因一处合成表预期写成 false 而在最后一条断言 exit 1，[已有输出](selftest-7.stdout.txt) 不删；该断言没有修改实现或真实 CRC，不可记成通过。修正该表的最后一次独立字节算术 exit 0 只用于核对数值。已跑成功的是 [CRC 自检及短记录](crc-short-2.stdout.txt)；[最初 CRC 自检](crc-short.stderr.txt) 因把赋值表达式误用于 `assert` 为 `SyntaxError`。失败日志与后续版本分别保留，未以改名或回写历史伪装通过。
- [R20 的原始失败](../static_round20_fs/REPORT.md#L16) 继续保留。这里只纠正 **本轮的静态资格用语**，不改旧文件、不把实际读取、坏块、坏卷、厂商缺陷变 Green。**根、可信提交、UBI→PEB桥、合格普通叶边、键匹配与文件内容均未闭；现有静态片不能证明挂载或恢复。**
