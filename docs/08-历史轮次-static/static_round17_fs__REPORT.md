# 第十七轮｜实际索引的键资格、节点长度与物理槽边界

树 `tree-4d9550d543b57650`，`r17-fs`（`task-117`），只写本目录。只读[原片](../j501_parts/A7LS-Firmware.bin)及既有源码摘录/报告。PowerShell 及主机检查复核原片 **48,369,664 B**，SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24c4c5c677268dad`。只执行定点字节/LE32、主机 CRC 与整数算术；没有加载、运行或仿真固件，没有解码/挂载/恢复、改变镜像、访问设备或修改旧证。

**结论：两组固定索引及后继各有 8 支。实际键支持一个明确反例：`0x2c4e0c0` 的 `level=0` 时，末支 type1 不能作为合格索引子引用。不能把 `0x2c417c0` 的第二支直接送叶读取器，因为它带 type0 却是子引用候选；若假定内层 index 路径，才可检查它指向的内层节点类型是否为 9。它们是给定标准路径下的资格/结构反例，不是坏块证据。索引里的 48 至 188 B 紧界适用于内层索引引用，不适用于 `ubifs_check_node()` 的物理节点长度检查。没有从索引 CRC、位域、高序列号或任何预计算地址中选取根或建立卷映射。**

## 1｜实际头、键和分支；不把假设直址当树边

四枚 **188 B 的 type9 头域 CRC**（原头 `+16=188`、`+20=9`、`+24/+26` 分别读出子数/层数 `8/0`，CRC 只在 `[p+8,p+188)` 复算）如下。每枚完整节点头及每支 20 B 均直接取原片，八个源坐标见[定点 JSON 的 `base`](checks.json)。实际 `len` 与 `offs` 原字为 LE32，键是分支 `+12..19` 原 8 字节，不是复制前一个节点的字段。在文件平铺观察下，四枚头分别落在标准 129024 B LEB 内的位置 `85760`、`85952`、`8192`、`8384`，头尾均未越过该范围内界；这不是卷/映射或提交归属的验证。

| 节点 | SQ | 存储=复算 CRC | 八支的 `len/lnum/offs` 原字 | 键的范围；标准短键解码 |
|---|---:|---:|---|---|
| `0x2c41700` | 8005 | `0xf677cfe8` | 均 4144 B；11；`0x7b80…0xecd0` | 70 号，块／hash 低 29 位 `0x04…0x0b`，type 1 |
| `0x2c417c0` | 8006 | `0x0e2a350d` | 首 2020 B，11，`0xfd00`；第二 160 B，21，`0xd728`；余 4144 B，11，`0x105d8…0x156c8` | 首 70 号块 12/type1；第二 71 号值 0/type0；后六支 71 号块 `0…5`/type1 |
| `0x2c4e000` | 8273 | `0xab8861b2` | 均 4144 B；68；`0x10300…0x17450` | 231 号，块／hash `0x49…0x50`，type 3 |
| `0x2c4e0c0` | 8274 | `0x91b5aa8e` | 前七 4144 B，68，`0x18480…0x1e5a0`；末 4144 B，69，0 | 前七 231 号块／hash `0x51…0x57`/type3；末 231 号值 `0x20000058`/type1 |

四枚实际字节的分支都未越过标准 LEB 内的 `offs+len≤129024`，且 `offs&7=0`。两个父索引及后继各末支和下一枚实际头之间均为 `ff ff ff ff`；这里仅记录此物理邻接，不认作无空隙的标准记录流、提交或版本。标准字段摘录见[24 B 节点头](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L429-L437)、[索引与分支](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L733-L758)、[键的高三比特、末 29 位](../rewrite21_ubi/refs/fs__ubifs__key.h#L25-L35)、[键读取与类型](../rewrite21_ubi/refs/fs__ubifs__key.h#L323-L331)。源码中 C 结构布局与目标版本二进制仍有独立验证边界，短键由 SB 的 `key_fmt` 条件选择，不只是从实际分支字节倒推。

为区分本题中的三个变量，假设式仅作数值对照、不作映射选择：

- `grid`：`0x1660900 + lnum×0x20000 + offs`，即物理槽公式，非标准 LEB 映射。
- `upper_arithmetic`：`0x2ca1100 + (lnum−1)×0x1f800 + offs`，另种明确算术，没有证明。
- 另把旧 R15 的 A 根例址在 P0 网格下的落点 `0x2c30ce0` 当作局部 160 B 探针，仅复核 FF；未选择 A 根。

按两个父节点的十六支逐一试读上述两式（32 次）：A 两式落点均为 FF；B 的 `grid` 八个落点 `0x1ef0c00…0x1ef7d50` 原字不是 UBIFS 魔数，但 `upper_arithmetic` 的八个目标均越过片尾。JSON 为本次最终版的 32 次尝试，其中 24 个不同文件内位置有稠密快照（其余 8 次给出越界算术地址，不是 32 个实际节点）。**这些公式自身也没有可当作已安装数据的映射证据。** 不影响本轮的键类型/长度判断，没有替换它或从结果中选根。

## 2｜键与叶资格：一个明确的分支反例

标准[`read_znode`](../rewrite21_ubi/refs/fs__ubifs__tnc_misc.c#L304-L359)先对每个分支做范围检查，再 `switch(key_type(c,&zbr->key))`。允许值 0..3；其余直接出错 **3**。只有 `znode->level==1` 时层遍历才对该分支调用 `ubifs_load_znode`；[加载函数](../rewrite21_ubi/refs/fs__ubifs__tnc_misc.c#L407-L445)将同一分支交回 `read_znode`。其它 `level` 依 TNC 的遍历走叶路径，取 `type` 并核 `c->ranges[type].len` 或 `[min_len,max_len]`。叶实际读回时，[读节点入口及长度检查](../rewrite21_ubi/refs/fs__ubifs__io.c#L781-L825)、[类型/长度/CRC 顺序](../rewrite21_ubi/refs/fs__ubifs__io.c#L104-L146)与[读后同键断言](../rewrite21_ubi/refs/fs__ubifs__tnc_misc.c#L458-L493)也不会把别的节点当作该索引子节点。

- **`0x2c4e0c0` 末支的内层资格失败：** 原字 `e7 00 00 00 58 00 00 20`，低字 231，高字 `0x20000058` 恰好 LE32 的 `>>29=1`，`0x20000058&0x1fffffff=88`（hash 88>2，非 hash 保留值）。标准 `key_type()` 不是按节点类型的 1（那是 data 的值），而是直接为 1。四个键类枚举均通过，但该支 **类型 1** 在 `read_znode` 的内层路径自行拒绝，错误 3；其根前提若是 `level=1`，也会在此拒绝，不能成为合格索引子引用。不是用 `lnum=69` 或叶长度来判错。仅认条件性**分支资格反例**，并不把原片任何读回节点断言成真正的 type1、非节点 45 或有效数据。
- **`0x2c417c0` 第二支只在“它是 inode 叶”的命题上可核：** 原字 `47 00 00 00 00 00 00 00`，高字 type=0，低字/块 71/0，长度 160，同一索引层为 0。此层路径不将该分支交叶读取器；所以上轮把 type0 直接称为“索引内允许的叶引用”的前提不对，不能据此判该节点数据 CRC 错误。若显式设置 **另外且尚未证实的** `level=2`，类型 0 会被内层路径接受，其在文件直址 `0x194e828` 的局部探针（旧的 P0 网格落点，并非已核映射）开头为 type9 的魔数；下一层索引路径仍会按类型 9 检查自己。现层0下则未选入此合格叶路径，也没有认证此坐标上的字节是根实际读取的目标。
- **标准长度边界有两层：** `fanout=8、key_len=8` 时，`ubifs_idx_node_sz(c,n)=28+(12+8)n`。作为允许的内层索引目标，`1≤n≤fanout` → 48..188 B；[边界初始化](../rewrite21_ubi/refs/fs__ubifs__super.c#L632-L647)先据 fanout 设置这两项，之后入口和 `read_znode` 先判节点，才检查 `n≤fanout`。故不能把 188 作为“实际从提交读出的索引头部不得超过”或把 48 作为 `ubifs_check_node` 的全局下界，否则会误杀 `read_znode` 自身能读取的 `n=0` 或真实多分支索引。标准物理索引节点检查允许头长在 48 B 到 `INT_MAX`（另有实际 `offs+len≤129024` 约束）；48..188 是显式 `fanout=8` 的**内层引用**界。实际分支里的 2020/4144 B 也不能仅用该 188 B 界否定。
- **160 B 的局部正/反例：** `0x2c417f0`（旧 P0 网格下把 21 号的 `offs=0xd728` 放回槽起，得到 `0x1941100+0xd728`，不是已证卷映射）只保留局部观测：类型字节位置 11，头魔数不符，无节点头且 160 B 内甚至嵌着下一分支字节，不是 type0 的 inode。160 B 与 `UBIFS_INO_NODE_SZ=160` 相容也允许索引 `[48,188]`，**但[节点上限](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L276-L301)与[范围初始化](../rewrite21_ubi/refs/fs__ubifs__super.c#L560-L570)给 inode 范围 160..4256 B，故 160 对 inode 叶又太少分支载荷的空间**；`0x1821100` 的其它固定局部 inode 长度 4144 B、CRC `0x92f82710` 也不符合 [UBIFS 读取所用的 data_len+160][super-read]，如读实际 inode 字段 4096、mode 将为 0，[模式下必拒][inode-validation]。两者都不是挂载树命中。JSON 的 `ratio_160B` 是直接对给定 160 B 的普通主机 CRC 数值，不能作为通过 UBIFS 节点读取的凭据。
- **父索引与短键类型关系：**父 A/B 的同号、分块/hash 分别连成 70:4..11、231:0x49..0x50，八支高类型都为 1、按 8 B 原始键递增。这两串原字节无 R5 名称或实际叶校验；两枚 parent 的键不能用“根只能有 dent/inode/xent 的分支”简化规则判错，因为该规则针对内层分支而非其叶节点。只有给定标准短键解释时，键范围仍不是根/卷/版本成立证书。

`offs` 及各 `len` 没有重新调整；未试图由 160 的任一邻域补成 inode，也没有变更任何分支类型或长度。

## 3｜物理槽≠逻辑 LEB：只由匹配的 UBI 头核样点

[旧 UBI 报告](../WAIST23-UBI-IDENTITY-AND-VOLUMES.md#L7-L24)、[R23 的真实头及卷表](../rewrite23_ubi_vtbl/REPORT.md#L15-L27)和本轮[定点脚本](check_round17.py)按固定 `k` 复算 EC/VID 原字。只取 11 对已由报告给出的位置，先核对 `UBI#` 在 `0x1660900+0x20000k`，`UBI!` 在 `+0x200`，数据在 `+0x800`；EC 的 vid/data offset 均分别为 `0x200/0x800`。两种头各以自身前 60 B 的 UBI CRC，末 4 B 大端为原存储值；[VID 布局](../rewrite23_ubi_vtbl/refs/drivers__mtd__ubi__ubi-media.h#L278-L295)中 `+8` 的 `vol_id`、`+12` 的 `lnum` 分开，不把物理槽号 `k` 塞入 VID。

| UBI 卷 | 该卷的实际 VID 逻辑号 | 相应物理槽 `k` | 槽数据原片起点 |
|---:|---:|---:|---|
| 0 | 0、1、11、21、68、69 | 2、3、13、23、70、71 | 每槽 `P_k+0x800`；例如 `lnum=11→k=13→0x1801100`，`lnum=69→k=71→0x1f41100` |
| 1 | 0、1、2、3、12 | 177、178、179、180、189 | 例如 `lnum=1→k=178→0x2ca1100`，`lnum=12→k=189→0x2e01100` |

因此索引 `lnum` 在标准卷语义下应查该卷的 LEB，而不是把它当物理槽号。实际 `k=0` 的 VID lnum=0 属保留卷 `0x7fffefff`，**不是卷 0 的 LEB0**；不能把首槽原字直接接到卷0的 `lnum=0`。**本轮点查能证明字段/头字段原值，不能证明完整 `ubi_read` 会成功，也不能证明 UBIFS 的已装配卷上下文。** 实际保留卷号不是标准 layout 卷号，[标准卷表查找分支][vtbl-layout] 还要求布局记录；BIOS/MTD、坏块/ECC、读取错误路径等仍未闭。没有假设 `COPY`、备用 PEB、自动重述卷表或装配转换。

## 4｜边界、产物与重放

[`check_round17.py`](check_round17.py) 的当前版仅做 4 枚固定头、32 支、11 对 UBI 头、6 个 160 B 特定位点（3 个局部对照加 B 的后继第二支）的主机检查与整数算术；[`checks.json`](checks.json) 内容为逐分支的 8 B 原始键及 LE32 字段、局部 160 B 判据、UBI 样点与有两式来源标签的 scratch 落点形状，不是映像、可挂载树、恢复件、校验过的提交或根。[真实 stdout](checks.stdout.txt)、[空 stderr](checks.stderr.txt)和 [exit 0](checks.exit.txt)属重放 JSON 的单独调用；[最终无参数检查](probe10.stdout.txt)另存 exit 0。两者都不代表原片整体语义已通过。

**失败退出保留：**[初次失败](first.stderr.txt)及 [exit 1](first.exit.txt)——Python 文件的 SHA 字面值误抄（PowerShell 与最终门禁正确）；轮内后来逐次修正，并保留 [second](second.stderr.txt)、[probe](probe.stderr.txt)、[probe2](probe2.stderr.txt)、[probe3](probe3.stderr.txt)、[probe4](probe4.stderr.txt)、[probe5](probe5.stderr.txt)、[probe6](probe6.stderr.txt)、[probe7](probe7.stderr.txt)、[probe8](probe8.stderr.txt)、[probe9](probe9.stderr.txt) 的 stderr/退出码；均为退出 1。其中初始版本在读到重定向文件时误把光标留在 EOF，有空洞的哈希断言、位宽/范围、CRC 函数宽度、分支取样、`index` 分支末支长度、二次计数拼接、长度/扇出下界/末值、与旧未核根相差的算术、scratch 键名等真实错误；**它们不是固件异常或原片校验事实。** 初次成功前错误文件名或 stdout 不构成结果的保证；没有回改失败输出或旧证；最后一次读取汇总命令的 KeyError 也为软件读出错误，不进入任何检查证据。本报告以门禁及定点 JSON 的当前版本为准，未因失败追绿删除记录。

**未闭：** 实际 A/B 提交/有效根、卷表仲裁与 LEB→PEB 映射、日志回放、完整目标节点图及键范围、有效文件版本与端头异常设备成因。当前支持的是**实际分支字节下局部的类型/枚举资格反例、长度边界澄清及物理槽与卷逻辑号分离**，不是文件系统坏块、丢失或恢复路径的证明。

[super-read]: ../rewrite21_ubi/refs/fs__ubifs__super.c#L101-L167
[inode-validation]: ../rewrite21_ubi/refs/fs__ubifs__super.c#L139-L178
[vtbl-layout]: ../rewrite23_ubi_vtbl/refs/drivers__mtd__ubi__vtbl.c#L811-L856
