# R25｜按标准 MST 契约复核原四枚 type 7

树 `tree-22686783e2164a4f/fs-contract`；未获独立子任务 ID。只写本目录。原片 SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`，48,369,664 B。仅主机 CPU 只读固定原片及既有引用，没有加载、仿真、挂载、UBI attach、解出镜像、修复、写回或访问设备。

## 结论与更正

**四枚是真的 MST 线格式，不是 SQ 索引。** **标准 MST 逻辑／结构长度是 512 B；wire 对齐到 2,048 B。** 不是 R25 初始分配的 4,096 B，也非另一份头内若有重复 padding 就叠加 sizeof。R21 保存的[packed 成员](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L683-L714)中的重复成员不得逐项累加：如按同名键、偏移各计两次得 696 B 后再加头 24 B 得 720 B（不是 944 B），**都不是线上 size**。不要按该头作者对同名重复键、偏移的排列算线上大小；此版本标准以提供者实际常量、`BUILD_BUG_ON` 和写入长度为准。头由 `ubifs_ch(24)` 加内部 MST 字段 `488` 得 `512`，不能拿重复成员解读这层地址。[标准提供者显式检查](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__super.c#L2168-L2172) `BUILD_BUG_ON(UBIFS_MST_NODE_SZ !=512)`，[写入](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__master.c#L360-L395) `len=512`，每写区为按 `min_io_size` 对齐长度，[读校验](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__super.c#L546-L558)要求严格等长。故关于原四枚逻辑长度不合格的判断撤回；本稿不援引 R25 早期 4096 口径。

## 1｜逐枚原始字段、真实 CRC、独立结构检查

实际 span `0x16c1100/16e1100/2ca1100/2cc1100` 均 `magic=0x06101831`、`type=7`、`group=0`、头 padding 为 0、sqnum 分别 9008/9009/5/6。按 raw `len=512`、`B+8..B+512` 和初值 `0xffffffff`、最终异或 `0xffffffff` 计算 CRC，四枚均等于各头存值。这不是按索引取 short CRC 或加零。写后面物理续界为 `+0x200`，四枚边界各有一枚清楚可读的 28 B type5 padding（`crc=0xee0edeef`, `sqnum=0`, `pad_len=0x5e4`），不可把其误作 MST 数据或把后一零区拼进来。另有[头、CRC 规则](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__io.c#L97-L148)，[MST 长度与区域](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__master.c#L36-L89)。

下列二十项均为 32 位数值，顺序对应标准主节点的 `+24/+32/+40/+44/+48/+52/+56/+60/+64/+68/+72/+76/+80/+84/+132/+136/+140/+144/+148/+152`。版本实际格式的 `magic/crc/sqnum/len/type/group/pad` 完整保留于[第一份最小字段样本](checks.json)；其中 `as_mst4096` 仅为误用 4096 窗口重算时的键名，不是对长度的声明，**应对照本表的 512 B 口径**。

| 标准成员 | A1 / A2 (`0x16c1100 / 0x16e1100`) | B1 / B2 (`0x2ca1100 / 0x2cc1100`) |
|---|---:|---:|
| highest_inum | 1005 | 64 |
| cmt_no | 0 | 0 |
| flags / log_lnum / gc_lnum | 2 / 3 / 172 | 2 / 3 / 11 |
| root_lnum / root_offs / root_len | 174 / 64480 (`0xfbe0`) / 68 | 12 / 0 / 48 |
| ihead_lnum / ihead_offs | 174 / 65536 | 12 / 2048 |
| index_size | 193576 | 48 |
| total_free / dirty / used / dead / dark | 348160 / 117920 / 20500280 / 79088 / 122136 | 382976 / 3888 / 160 / 0 / 12288 |
| lpt_lnum / lpt_offs | 8 / 889 | 7 / 29 |
| nhead_lnum / nhead_offs | 8 / 2048 | 7 / 2048 |
| ltab_lnum / ltab_offs | 8 / 901 | 7 / 41 |
| lsave_lnum / lsave_offs | 0 / 0 | 0 / 0 |
| lscan_lnum | 11 | 10 |
| empty_lebs / idx_lebs / leb_cnt | 1 / 2 / 175 | 1 / 1 / 13 |

- **内部计数与范围不是索引字段的替身。** A 的 `root_len=68=28+20×2`、B 的 `48=28+20×1`，在普通 8 B key 下符合索引节点算术；A `ihead_offs-root_offs=1056`、B `2048`，两个均 32/8 对齐；主数据与索引计数及分段实算一致。`sqnum` 不为 0，`cmt_no=0<sqnum`，`highest_inum` 最低合法、不超过 inum 水位；`flags=2` 是 NO_ORPHS 而非 DIRTY=1，不能把 `cmt_no=0` 或 README 概念上的“挂载”误读为 dirty。A 的 `lpt/nhead` 同级同号及交错偏移、B 的分别偏移与四对齐级联可解释在常见小 LPT 布局下，**未镜像或验证整棵 LPT**；保守 raw `ltab_offs+4` 与 `lpt_offs+28` 都在 LEB 内。两边 `lsave=0` 在 SB flag 未设置 BIGLPT 时不是范围无效。按 A 的 SB 字段、B 的 SB 字段和 B `max_leb_cnt=35` 范围分别代入 [validate_master 对应约束](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__master.c#L98-L245)后没见其余每项边界矛盾。不能把按 SB 推算的范围当作 LEB 物理映射或设备实测卷大小。A 的 `max_leb_cnt=2048`、A 的旧 SB `max_bud_bytes` 仍有历史缺项，本轮不选卷/选提交。
- **普通标准 type 是单字节 +20**，头 `+24` 为 8 字节 `highest_inum`（A 的 `0x3ed=1005`，B `0x40=64`），随后 8 字节 `cmt_no=0` 与 `flags=2`。R9/R20 的 `child_cnt=1005/64`、`level=0`、`branch.lnum=0`、`branch.offs=0`、首 branch 的 `len=68/48` 原来全把 `highest_inum/cmt_no/flags` 等 MST 成员误拆为 SQ 索引。标准索引须 type=9，[头字段与索引](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L750-L758)、[索引长度](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__misc.h#L258-L261)，四枚按索引口径原算的 CRC 也不符，不能以“更像 MST”偷偷当成功索引。

## 2｜所有值不是唯一提交；根/索引头有原字节反证

[全片实扫与数值样本](checks.json)：偏移 `0/8/16/24/32` 子空间各 **8,247** 个裸 magic；仅 `0`、`8` 空间 type7 计数均 0，`16/24/32` 各有 2（共 4 个同一物理 raw 值计数，后者不另计重复位置）。**标准 type7 的 4 枚恰落在 8 对齐，完整可用且 512 B CRC 有效；其余 16/24/32 的别类样点不能充作 MST。** 未扫非对齐 magic；raw magic ≠ 有效节点。不存在另一个 512B type7 需作为“多个版本”给四枚之外增补。两个 A/B 组分别有同内容的两副本，彼此并非相同拷贝：A/B 范围、UUID（[R21 SB](/D:/360行车记录仪/analysis/rewrite21_ubi/REPORT.md#L32-L45)）以及 sqnum/commit 代次不同。**4 枚不等于 4 种提交，也不据此宣称已选定某个最旧/最新可用系统。**

直接查四枚树引用整数，**按原始 LEB 号×本组声明 129024 + offs 的独立文件寻址**，不假定块表：

| 字段 | 四枚所指原始文件位置 | 实读 | 后果 |
|---|---|---|---|
| A root 174:64480 | `0x2c30ce0` | `ff` 起，覆盖声明 68 B 及周边 | 此处不是 type9 索引外框；无法从此获有效子指针 |
| B root 12:0 | `0x17e1100` | `ff` 起，覆盖声明 48 B 及周边 | 此处不是 type9 索引外框；无法从此获有效子指针 |
| A ihead 174:65536 | `0x2c31000` | `ff` 起，所查 2048 B 区域未见已填索引头节点 | 不声称整个 LEB 空白或根映射不存在 |
| B ihead 12:2048 | `0x17e1900` | `ff` 起 | 同上 |

主线程还独立读取了实际根候选。两块 MST 各可对应一个 `root_len` 算术相称的“候选根”；**它们是头部和边界可过、引用目标却显为擦除态的矛盾，不是认证可用的提交根**。`ihead` 和 `root` 是两个不同字段，A 两者头号相同、偏移不同；MST 的 `lnum/offs/len` 是读取选择，不是 root 的 type9 身份或已存在证明。四枚 +0x200 的 type5 不能被当成标准索引。R21 [把零计数字段误做索引](/D:/360行车记录仪/analysis/rewrite21_ubi/REPORT.md#L47-L53)已在本轮纠正；保留它正确的外框/CRC 实值，不保留误分类。

## 3｜`root_len=0`、挂载与 UBI 卷边界、保留工作

- **已取标准源的 `validate_master` 中，`root_len` 没有特判零。** 先检查 root_lnum、root_offs；再要求 `root_len` 在有效索引节点的 `[min_len,max_len]`。所以以当前[提取源码](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__master.c#L126-L136)为准，零不是有效索引长度，不因同刻可能空树而获豁免。未做真实挂载，不能声称某错误码。本轮已得四枚实际 MST 分别 68/48，不是零；结论不靠编造空根。
- [UBIFS mount 入口](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__super.c#L2049-L2098)按 UBI 设备/卷打开，然后读取 SB、建立范围、读 MST、校验、初始化 LPT、回放日志、读 root inode。已有 [R21](/D:/360行车记录仪/analysis/rewrite21_ubi/REPORT.md#L45)实际读到两份旧 SB 的校验/预算疑点；它们不能由“四枚强 MST 内层结构”掩盖。对已 mounted UBI 卷，标准 UBI 使用运行时卷对象 `writers/exclusive/readers` 占用，[打开卷时的 EBUSY 分支](/D:/360行车记录仪/analysis/rewrite23_ubi_vtbl/refs/drivers__mtd__ubi__kapi.c#L168-L189)与[UBIFS 已在挂载时的判断](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__super.c#L2074-L2088)应区分。`root_len=0` 不会供给满足这些打开语义的“已挂”标志。历史挂载状态和这组 bytes 能否通过不等于同件事；不假称取得固件内 `is_mounted` 的定义或现场状态证据，不据一处命名断言 UBIFS 挂载成功。
- **缺的是卷—LEB 的验证入口与完整一致性**：四枚只提供标准 boot-file 定位；UBI attach 及 PEB→LEB 映射、有效 VID/EC、声明 LEB 长度、实际 root/ihead/LPT 的字节、SB 完整校验、提交重放、已挂/EOF 状态未获证明。四枚所指被直接查到擦除态是局部反证，**不证明**物理盘缺卷、具体坏块、根曾被删除，或设备尝试挂载时的真实结果。不使用其它 LEB 的 FF/普通数据来替本组 root 做映射，不猜偏移，不改 MST，不补 CRC、表、空根或伪造 type9；不加卷、格式化或写回。可交付仅是严格标准字段和原始实值，不能作为可挂载镜像、恢复验收或修复依据。

复现材料：[MST 和 magic 只读脚本](check_master.py)、[对应数值 JSON](checks.json)。同目录 `check_context.py` 的校验中间稿未验收；如未产出 `context.json`，不做结论来源（本报告根引用以主机逐点原始读取为准，不依赖该文件的断言或派生状态）。未新增外网下载。
