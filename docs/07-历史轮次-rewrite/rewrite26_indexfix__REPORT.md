# R26｜索引直址、坏块替代与主节点补救边界

树 `tree-22686783e2164a4f/fs-contract`；未查到独立子任务 ID，仅写 `analysis/rewrite26_indexfix`。原片仅以固定[原片](<../j501_parts/A7LS-Firmware.bin>) SHA `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24c4c5c677268dad` 核对，未执行/加载/仿真固件、未挂载或写回、未解包或重建镜像，未新增外网资料。仅读了[标准参考源码](<../rewrite21_ubi/refs>)与[R25 报告](<../rewrite25_master/REPORT.md>)。**原片 R25 的两个直址 `FF` 是可复核的局部事实，不等于说设备盘上无该逻辑块；本轮没有得到可采用的替代根。**

## 1｜坏块映射是待证条件，不是 FF 的原因结论

UBIFS 对根、MST 调用的是**逻辑 LEB 号**：`ubifs_scan` → `ubi_read(c->ubi, lnum, …)`，节点读取同样以 `lnum/offs` 取数（[scan.c:135–162](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__scan.c#L135-L162)；[io.c:781–818](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__io.c#L781-L818)）。故**不能把 `lnum×129024＋offs` 宣称为 UBIFS 定位规则或物理 PEB 地址。** R25 的 `.bin` 文件直址只是固定文件上的复核，需有效卷、UBI attach、可核对的 PEB→LEB 表、该 LEB 的 VID/有效版本及 `ubi_read` 返回内容才能落实运行时读点。标准 UBIFS 不凭直址 `FF` 自动寻找替代块；映射、卷大小和校验失败不能由主机坐标代补。

作为条件反例：若证据确实表明 `174/12` 对应目前标记为坏或已被合法替换的 PEB，**UBI 卷映射可在避免该物理块时令多数或全部访问继续成功**，当然不能再由原始固定文件中那个 PEB 的 `FF` 推出逻辑块为空。这是标准分层下的**可能机制**，不是已经发生的映射或根迁移证据；本次没有 attach，也没有读完整 UBI 扫描/EB/VID 表，不能用其它 UBI 卷的映射替代。`root_offs=0`、声明两端对齐、`root_len` 合理都不自证地址存在或有效。可保留的筛选目标是：**同一逻辑 `(lnum,offs,len)` 条件下，经完整树校验可充当根索引的读候选。** 目前两种证据均未拿到。

## 2｜标准挂载先决、`index_size` 与 `ihead` 不是根指针

[挂载调用顺序](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__super.c#L1146-L1325)：开卷、UBI 信息及容量/几何；读并验证 SB；设置简单键与 fanout（读数 fanout=8、每分支 20 B）；读取/验证 MST；初始化 LPT（可由 LPT 扫描准备）；校验占用、回放日志及需要时孤儿恢复；最后 [fill_super](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__super.c#L2012-L2024) 才 `ubifs_iget(sb, UBIFS_ROOT_INO)`，后者 [查 TNC 的根 inode 键](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__super.c#L101-L130)。不是先按 `index_size` 任选最后一个索引即可挂载。标称映射状态、读根诊断、可挂装成功是不同命题。

[读 MST](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__master.c#L279-L308) 把 `root_* → zroot`，`ihead_*` 单独保存，`index_size → old_idx_sz` 且 `calc_idx_sz=old_idx_sz`。`index_size` **是索引空间账，不是长度窗口或起始定位字段**。`ihead` 是索引写入头；`validate_master` 只管其别号/对齐/边界，不查指针是否指向某个有效 type 9，也不检验它与 root 的父子关系。`zroot` 才被解析为根分支。实测 A root 174:64480 len68，ihead 174:65536；B root 12:0 len48，ihead 12:2048。二者不能相互替代。没有发现标准路径允许用 `index_size` / `ihead` 的算术关系修复目前不解析的 root。历史旧索引也不是自动后备：[TNC 节点读取](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__tnc_misc.c#L458-L491)仍依给定分支和类型读，并校验键；已提交但未被当前树引用的历史节点不会仅因自洽而成为替代根。

**更正 R25 对 `validate_master` 全约束的表述范围。** 共享参考中的[主节点校验](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__master.c#L126-L174)对 root 有数值边界；(因 R21 源目录未保留 `sb.c`，此处只引用 [R21 SB 检查说明](../rewrite21_ubi/REPORT.md#L45)) 约束 `main_lebs`，不能在失败 SB 下只凭 MST 判完整通过。按 R25 的 MST 数值及主线程复核：A 每枚 `total_free+dirty+used=20,966,360`，**少于** `main_sz=(175-17)×129024=21,159,936`，不是三数违反；加总上述 five-accounting 字节得 A **21,167,584**，超 main_sz **7,648**，但前两校验未直接使用 `dead+dark` 实现这一五数和限。B 的 free+dirty+used 合计 `387,024`、五数和 `399,312`；B 的 13 卷标称先验不通过，不得把负 `main_sz`当成合法卷大小。**上述是实际字段的算术关系，既不是坏块成因，也不是运行态实测。本轮 checks 的派生大小字段受误分类/误读影响，不采用。** 

## 3｜带坏块与 `scan`：坏节点的跳过/修补不是同一件事

[scan.c:69–124](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__scan.c#L69-L124) 对 `FF` 返回空区；magic 不符时仅试看 0x20 对齐字节；节点调用 CRC/长度等核验，失败返回 corrupt。随后 [scan.c:279–356](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__scan.c#L279-L356) 对 corrupt 清理扫描对象并报 `-EUCLEAN`，不把跳过处当成有效索引，也不自动在另一个块找等价指针修复。`ubi_read == -EBADMSG` 只被记作 `ecc` 后继续检缓冲区（[scan.c:151–160](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__scan.c#L151-L160)）；这不能让空区或 CRC 失败的节点通过 `ubifs_check_node`。

即便走 UBIFS 自身恢复分支，[recover_leb](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__recovery.c#L565-L712) 识别坏块扫描偏移并可在受控条件下清理尾部或组，仍可对根本损坏返回错误，不是“遇到任意坏块就查找替代根”。[节点读](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__io.c#L781-L825) 在 type或长度以及校验不符时失败。**UBI遇坏PEB而改读映射、UBIFS扫描跳过一段、以及根引用重定向是三件事；前两者不能推出第三者，恢复过程也不交付索引重构。** 卷打开确有 `vol->corrupted` 分支（[UBI kapi:195–213](/D:/360行车记录仪/analysis/rewrite23_ubi_vtbl/refs/drivers__mtd__ubi__kapi.c#L195-L213)），UBIFS 对应转只读条件（[super:496–501](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__super.c#L496-L501)），这不是修复索引的证据。

## 4｜小范围固定头检查：存在真 type 9，不等于找到替代根

[固定头字节、20 B分支公式、CRC范围](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L429-L437)（type 在 +20，索引长 `28+20×child_cnt`；先验校验 `len/type` 与完整 CRC）、[min/max 的索引长度](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__super.c#L641-L647)、[子项解析](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__tnc_misc.c#L273-L359)。主机仅对固定原片和所读对应逻辑范围的字节作核验：**初筛只覆盖 magic=0x06101831、+20 type9、+21 group0、+22..23 零、+24 小端 u16 子项数、+26 u16 层数、+16 逻辑长度 `28+20×子项数`，且声明范围内 CRC 相符；未将初筛的计数/层数独立认定为目标实测 fanout/树深，也未把完整 TNC 键类型、分支边界及树连接标记为通过。首筛记录为 8,088 个有 CRC 的固定头，按全部所报字段去重为 1,011 个字节样式；这些量仅描述本轮初筛，不混同物理记录、可挂载索引或提交数，未通过该初筛的其他 magic 单列在外。** 例如 `0x2c41100` 实际读得 type9、len188、child_cnt=8、level=0、sqnum7997、CRC `b18920e4`；`0x2c99ec0` 实际读得 type9、len68、child_cnt=2、level=4、sqnum9006、CRC `88bd0e40`。这是**存在有效的标准索引字节形状**，尚未证实它们与当前 MST、根或某个有效提交相连。不能把只在 `p+20==9` 的位置重新命名为根。

R25 的两个直址均覆盖其实际声明长度；本轮只读了它们及其有界邻窗，未见可采信 type9。A ihead 起点 `0x2c31000`（及 `+0x800`）、B ihead 起点 `0x17e1900`（及 `+0x800`）所查字节为 `FF`。这仅否定这些指定位置的索引字节/起点；未证明整个 `ihead` LEB 不存在其它有效节点。此前辅助脚本的 pad 字节、覆盖量及末端邻窗结论未获可靠验收，不能作为短窗长度、尾部结构或超出原声明范围的证据；不把该脚本的 padding 或“跨窗”异常位置视作候选根，也不作为跳过坏节点或修改父子链的依据。

## 最终可交付判定

**已确认的替代根：无（在定点与所报固定头初筛中）。** 确见显式 type9 字节且所报头自洽，仍缺 root→首层→子节点→条目/目标叶的完整关系、本实例 fs 归属/提交一致性及其 UBI 映射证据；不能以其入口“像索引”而选取、不能把自身历史节点或其它组节点改成当前根。可以确认 `index_size/ihead` 都不履行 root 定位；存在 UBI 坏块映射可使原始物理 PEB 的 FF 不代表某个逻辑 LEB，但未证实实际替代。交付只供静态标准审查，不给恢复镜像、修改根、选择系统或运行状态。

依据以本 REPORT 中的标准源码路径和 R25 的四枚实测为准。辅助脚本与原始观测留作调试留痕，未作交付性验收；不采用其中主节点派生大小、索引统计、边界或 padding 字段作结论。4 枚 MST 身份以 R25 的坐标、512 B CRC 及实际标准成员为准，新查到的字节不能替换它们。本稿范围仍是定点与有界检查，不支持全片或全树结论。
