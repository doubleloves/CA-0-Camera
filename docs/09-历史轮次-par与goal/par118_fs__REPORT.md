# task-19／tree-7ca354cbdfc4639a：目录项定位的已证局部事实

**未闭合，不宣称有效挂载、目录枚举或文件恢复。** 只读[原片](../j501_parts/A7LS-Firmware.bin)（48,369,664 B，SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24c4c5c677268dad`）及旧报告/公开标准，仅写本目录。未执行、加载、仿真固件或设备/卡；没有挂载、解压磁盘取内容、填 pad、重排、构建或输出可执行成品。字段证据见 [fields.json](fields.json)，本支线只读校验脚本 [check_par118.py](check_par118.py) 的最终运行已产出 JSON。初次试跑/占位预期失败不是固件事实；该脚本也只覆盖下方列明的标题与邻近数据。

## 1. 真实索引落点为何没有子项枚举结果

按旧 [par117 已核局部链](../par117_fs/REPORT.md#L22-L26) 核对原片：`0x2e01100` 是 type9、len48、CRC `0x7532a597` 通过的索引。其 `+16` 分支数为1、`+18` 层级0；每支20 B，**+24 为 lnum=10，+28 为 offs=0，+32 为 len=160，+36 起才是 key**。`+40` 等不是分支个数。`0x2dc1100` 是该支所指向的原片数据位置，也是 type0、len160、CRC `0x5986f66a` 通过的 inode；标准偏移 `+48 size=160`、`+92 nlink=2`、`+104 mode=040755`、`+108 flags=1`、`+124 data_len=0`、`+128 xattr_cnt=0`、`+132 xattr_size=0`、`+140 xattr_names=0`。见 [IXH/INH 布局](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L417-L512) 和 `fields.json.idx_and_inode`。未猜测 inode 布局的新偏移，也用不到任何“idx16”或重排地址。

[flags 定义](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L303-L324) 把 `1` 写作 `UBIFS_COMPR_FL`；[inode 装载](../rewrite21_ubi/refs/fs__ubifs__super.c#L144-L186) 分别读取大小、flags、内嵌数据长度；所在目录为内嵌 `data_len != 0` 报错、正常目录内容由目录项承载。[DENT 键](../rewrite21_ubi/refs/fs__ubifs__key.h#L152-L197) 第一 u32 为父 inode 号，第二 u32 的类型为目录项才可作为目录索引；[目录项字段](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L514-L537) `inum` 目标 inode 在写入位置 `+40`，而非 `+32` 的 `nlen`。因此 **flags=1 不能当子项数，size=160 也不直接是 DENT 载荷或可提取文件大小**。我在这两枚有 CRC 的局部节点中虽能解出目录属性与零内嵌数据，未有可由它们直接枚举的一串 DENT。

## 2. 两个实际 DENT 原片位置校验失败，不冒充真实 DENT

原片 `0x1c011a0`、`0x1c01280` 的起始字节分别 `91ffffea 90ffffea 8fffffea 8effffea`、`f0feffea effeffea fefeffea 1c0000ea`，均非标准魔数 `0x06101831`（`31 08 10 06`）。`fields.json.reported_offsets_do_not_have_standard_DENT_magic` 与 `actual_magic_near_old_offsets` 记录精确窗口 `±0x200`；两窗口没有魔数，不能把这些字节填成 DENT，也不能把它们 ARM 样式代码算作目录名。

**邻近的原片 `0x1c01100`** 则有 type1、len4144、sqnum1437、CRC `0x2355bd02`（再算一致）；按 [DATA 布局](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L539-L558)，`+40` 为解码后大小4096，`+44` 为 compr_type0，`+48` 起为4096 B 原始负载。该区的字节只有完整性/位置证据；**没有解压，亦不是 DENT（type2）或已恢复文件**。负载即 `0x1c01130..0x1c0222f`，SHA-256 见 JSON。旧“0x1c011a0/0x1c01280 为已核 DENT”不能作为继续查该处 `key/inum/nlen/name` 或 CRC 的授权；我能确认的是这里无合法头，不是凭该处结果判断整个 UBIFS 无目录项。

## 3. 标准定义补核：SB 给出的查键条件与 UBI 层间限制

对原片两份 SB（`0x16a1100`/`0x2c81100`）按 [SB 布局](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L598-L647) 解字段：分别 len4096、CRC `0x041cbf2d`/`0x7f97cd6d` 再算一致；`key_hash=0`、`key_fmt=0`、`min_io_size=2048`、`leb_size=0x1f800`（129024 B）、`fmt_version=4`；[哈希开关](../rewrite21_ubi/refs/fs__ubifs__sb.c#L576-L593) 对应 R5/简单键。[R5](../rewrite21_ubi/refs/fs__ubifs__key.h#L43-L74) 屏蔽至29位的哈希 `0/1/2` 会协调成 `+3`。真实的 DATA 键可高，不能因此冒充目录项键或判哈希异常；须按 DENT 键结构独立检验。这些只能为未来正确目录项提供检验条件，不授权从某错偏移虚构其字段。

| SB | key_hash/key_fmt | leb_cnt/max_leb_cnt | max_bud_bytes | log/lpt/orph 各 LEB | default_compr | 局部含义 |
|---|---|---|---|---|---:|---|
| `0x16a1100` | `0` / `0` | 175 / 2048 | 8388608 | 5 / 2 / 1 | 0 | 开关为无压缩；非 inode 的最终压缩策略 |
| `0x2c81100` | `0` / `0` | 13 / 35 | 516096 | 4 / 2 / 1 | 1 | 开关为 LZO；未用此开关解压任何数据 |

四份 [MST 的固定 512 B 范围](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L680-L714) 及同页重复仍只有旧有校验，未证明主提交。局部连接中，我的有界原字节查询核对匹配的 UBI EC/VID：`0x2ca0900→DATA 0x2ca1100`（slot178: vol_id1/lnum1），`0x2cc0900→0x2cc1100`（179: 1/2），`0x2dc0900→0x2dc1100`（187: 1/10），`0x2e00900→0x2e01100`（189: 1/12）。各64 B EC/VID CRC及偏移可重算。四枚对应卷首的 [UBIFS 头](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L620-L647) 确在匹配的 `VID data_offset + 0x1f800*lnum`；这是有原头的定位关系，**没有任何镜像重排**。旧 [R23](../rewrite23_ubi_vtbl/REPORT.md#L39-L47) 可作为卷层读数参照；我用原片只读复算其 `index1` 的 `reserved_pebs=33`、`flags=1 (AUTORESIZE)`、卷记录 CRC，VID动态/copy_flag=0/data_size字段0，只说明**已有卷表和尚未接入**；不可把卷名或自动扩容预作为本任务的映射。我未核得这两路 UBI/UBIFS 在设备上完整装配/提交的链路。

## 4. 封存：后续需要的是什么，而不是继续给标签

- **已证**：上述局部 idx→inode、落点 UBI 身份、SB 读取条件及各头 CRC；正确 inode 的内嵌零数据与目录标志含义；`0x1c01100` 为校验通过邻近数据节点，非 DENT；非法源位置在已读窗口外没有取得可依标准定位的 DENT 链。
- **未证**：当前真实主提交、完整目录索引子项、属于该目录的实际 DENT、目录树/目标 inode、文件名、数据块、代码在片内的真实写入/交付或任意解压流。**全文没有完成子项证明≠证明根目录真无子项**；我只封存“这轮能定位并认证的局部不给出那串子项”。
- **缺口**：要从证明完成的主提交给定位、沿合法 TOC/索引分支找 `parent=1,DENT,type2,inum/name一致且 CRC通过` 的 DENT；再核 DENT 指向的 inode、数据键与压缩类型，才可恢复内容。下一轮若权限仍只读，可从大 SB 的标准 LEB 限界枚举，但应追踪真实提交状态，不借卷表、索引、文件名或截图替代；不能宣称全片扫描已做。不提供可执行挂载或恢复产物。

参考为本地 [Linux v2.6.38 UBIFS 字段与校验](../rewrite21_ubi/refs/github-tag-v2.6.38.json)：[CRC 原始规则](../rewrite21_ubi/refs/fs__ubifs__io.c#L123-L146)、[UBIFS 原始码元/尺寸](../rewrite21_ubi/refs/fs__ubifs__super.c#L2168-L2180)；[UBI 保留 ID 与布局卷](../rewrite23_ubi_vtbl/refs/drivers__mtd__ubi__ubi-media.h#L297-L313)、[VID及动态卷](../rewrite23_ubi_vtbl/refs/drivers__mtd__ubi__ubi-media.h#L254-L295)、[UBI 卷表范围/布局卷查找](../rewrite23_ubi_vtbl/refs/drivers__mtd__ubi__vtbl.c#L730-L818)。这里读的是参考源和固定原字节；未编译或执行这些源。
