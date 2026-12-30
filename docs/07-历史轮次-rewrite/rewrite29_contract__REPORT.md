# R29｜日志重放的最小只读语义合同

树 `tree-22686783e2164a4f / fs-contract`；只写本目录。未运行、编译、链接、仿真、挂载或修复官方固件、内核或工具；不接设备、不联网、不建镜像。仅对固定原片偏移作只读核验、对小型内存测试字串算校验，并以文本锚点确认现有源码；以下**没有实测官方返回码、挂载成功或恢复结果**。

## 1｜来源与复核范围

- [本轮官方 replay.c](<../rewrite29_source_scope/replay.c>)，相对路径 `/raw/fs/ubifs/replay.c`（`/raw` 为官方 `git.kernel.org` 路径的源标识，无新请求）；SHA-256 `fcfe9202cfd4bcf704bd7b6c833a7b2321cd7c777988ebc54bb7c2552ce49466`。本报告依现存的 v2.6.38／Linux 4 格式理解；未检出厂商版正文或与 ELF 的对应，不能用标准代码证明 J501 实际版本、实际是否调用或如何返回。
- 已读并存的 R21 [scan.c](<../rewrite21_ubi/refs/fs__ubifs__scan.c>)、[super.c](<../rewrite21_ubi/refs/fs__ubifs__super.c>)、[io.c](<../rewrite21_ubi/refs/fs__ubifs__io.c>)、[master.c](<../rewrite21_ubi/refs/fs__ubifs__master.c>)、媒体头以及必要 TNC 片段；R21 [源码及实测](<../rewrite21_ubi/REPORT.md>)、R22 [dent 实测及同版头](<../rewrite22_source/REPORT.md>)、R28 [写入器及其证明边界](<../rewrite28_replay_source/README.md>)、[原片定界](<../WAIST28-LOG-STRUCTURE-AND-READ-GAP.md>)。下表原片实测以已纠正后的 [WAIST21](<../WAIST21-KERNEL-AND-UBIFS-CONTRACT.md>)、[WAIST23 字段撤回](<../WAIST23-DIRECTORY-PARENT-RETRACTION.md>)、[WAIST26 主形态界限](<../WAIST26-MASTER-CONSISTENCY-LIMITS.md>) 为准；不沿用旧布局、父子角色或已被撤回的“空索引”判断。
- 只读重读[原片](<../j501_parts/A7LS-Firmware.bin>)，48,369,664 B，SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24c4c5c677268dad`。复算 A `0x1701100`、B `0x2ce1100`（各读 129,024 B）：两者均是 `CS(32 B) || PAD(28 B，pad_len=1988) || FF×124,928`；CS 头 sqnum 分别 9010/7，cmt_no 均 0，PAD sqnum 0。CS、PAD 各自 CRC 用 `crc32_le(FFFFFFFF, bytes[8:len], len−8)` 核得一致；PAD 槽位无有效节点，不将其后 FF 或补零计入任一 CRC。均在 LEB 内偏移 `0x1000` 到文件 `0x1f800` 排他边界全 FF。复核了原文；**不把这些主机直址视作运行时有效 UBI 映射或证明有效读回没有差异。**

## 2｜最小只读语义合同

1. **扫描与消费分开。** `ubifs_scan_a_node` 先验公共头/CRC/标准长度，再验 PAD 的 `offs+len+pad_len` 与 8-byte 对齐；有效 PAD 返回正总长，`ubifs_scan` 前进而不放入 `sleb->nodes`。所以正常 CS/PAD 的 LOG 节点列表只有 CS；不能据此说 PAD 无需检查，也不能把 PAD 当 unexpected node（[scan.c:69–120、279–334](<../rewrite21_ubi/refs/fs__ubifs__scan.c#L69-L120>)）。遇到全 FF 才退出扫码，在此位置按 `min_io_size` 对齐补齐 `endpt` 并检查补齐后的后续空区是否全 FF。
2. **LOG 的检查顺序。** `replay_log_leb` 首先对 `(lnum, offs)` 调 scan；非恢复或非 `-EUCLEAN` 立刻交错误，只有恢复且 `-EUCLEAN` 才转 `ubifs_recover_log_leb`，不能假定失败后必然原地恢复。返回后节点数为 0 即结束标志，否则仅第一次（`c->cs_sqnum==0`）要求首个节点类型 CS（前有 PAD 时它并非首节点或不一定在 offs；此处按头检查，未用 snod 的偏移）、`cmt_no==c->cmt_no`、记录其 sq。再要求首个 scanned node 的 sq 不低于 CS，**且首个 scanned node 的 LEB 内偏移为 0**。之后每个 scanned node：`sq < SQNUM_WATERMARK`、`sq >= cs_sqnum`、`sq > max_sqnum` 时更新最大 sq；类型不是 LOG 的 CS/REF 或其他检查不符走异常路径，不是空日志或成功提示（[replay.c:830–960](<../rewrite29_source_scope/replay.c#L830-L960>)；水位 [ubifs.h:63–65](<../rewrite21_ubi/refs/fs__ubifs__ubifs.h#L63-L65>)）。
3. **LOG 的 REF 是 buds 引用，不是普通 key 节点。** LOG 的 switch 只有 `REF` 与 `CS` 两路，普通数据、索引或其它节点进入 unexpected-node 错误分支。REF 解 `lnum/offs/jhead`：`jhead < c->jhead_cnt`、`main_first <= lnum < leb_cnt`、`offs <= leb_size`、`offs % min_io_size == 0`；`offs==leb_size` 可合法。已有 bud 时仅当 jhead 相同且旧 start ≤ 新 offs，沿用旧 bud；若同 jhead 却要更早的起点并不会自动改写已有 bud，其他冲突走错误。新增 bud 用 **REF 头** `ch.sqnum` 和 LEB 的起始 offs（不拿被引用数据字节作 key）；重复引用不是重新加 TNC 项，也非提交完成（[replay.c:749–817、920–948](<../rewrite29_source_scope/replay.c#L920-L948>)、[媒体头:717–730](<../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L717-L730>)）。
4. **循环与 bud 是动态引导，非选择器。** 调用者把 `ltail/lhead` 置为已读主状态起点，首轮用 `lhead_offs`，之后为 0，按 `log_lebs` 限次逻辑循环；`replay_log_leb` 的普通成功仍继续扫描后续块，只有 err==1（文档的末日志）才跳出 LOG 循环，不把 0 当停止。CS sq/cmt 需匹配本次提交上下文，不能由一个块孤立推断整链。扫描出的全日志和 buds 都通过后，`replay_buds` 才逐个扫描 bud（恢复时用 `ubifs_recover_leb`，否则 `ubifs_scan`、从已有 committed 尾部之后开始）、把普通节点插入按 sq 排序的 replay tree；新建的 REF 条目最后带累计 `free`/`dirty`（成功条目只有在加树成功后才加入）。重复 sq（跨节点/REF）显式拒绝，不能用地址或更高号“配平”（[replay.c:292–368、397–449、660–720、1030–1078](<../rewrite29_source_scope/replay.c#L1030-L1078>)）。
5. **实际应用与根不可替换。** Replay tree 按 sq 由小到大应用；`REPLAY_REF` 只经 `set_bud_lprops` 更新 LPT 相关状态，**不是插一份 REF 索引**。非 REF 才按 key 增删 TNC；inode 的 nlink==0 为删除，数据普通插入；dent 使用标准 `ubifs_validate_entry`：长度 `nlen + 56 + 1`、类型/名称终止与 dent/xent 键核验，删除看目标 inum 为零；trun 验两个大小及 `old>new`，再按范围删除。`len` 不是 `ALIGN(len,8)` 的写间距；`used` 只计非删除的 `ALIGN(len,8)`、dirty 是扫描区减 used、free 是 LEB 余量。这里给的是检查依赖和禁止的代偿动作，不是完整挂载实现或可直接运行重放器（[replay.c:106–164、201–248、460–482、535–635](<../rewrite29_source_scope/replay.c#L535-L635>)）。`replay_bud` 寻 bud 无果有 `BUG()` 而不是可补选候选；不能修切数据迎合标准布局。
6. **选 A/B 的前置条件与返回边界。** 标准流程先读/校验主节点、初始化 LPT，再 replay，之后才核对根 inode（[super.c:1256–1298](<../rewrite21_ubi/refs/fs__ubifs__super.c#L1256-L1298>)、[根读取调用:2013](<../rewrite21_ubi/refs/fs__ubifs__super.c#L2013>)）；重放初始化另先取 ihead 的 LPT，再验 `ihead_offs == leb_size - free`。这些上下文与整体有效提交/根没有在此闭合。例如以该源码实际使用 `sup->jhead_cnt + NONDATA_JHEADS_CNT`（即标准 SB 的 1 加 2），不把 R21 表里的 1 当总头数；`NO_ORPHS` 只是 flags 2，不等于 DIRTY 或读写许可。**至少未建立有效提交、真实 UBI/LEB 读点、主/头/根状态和实际重放适配时，不选 A/B、不改 root 指针、不换偏移或推荐重写某块。** 具体失败路径的回滚/后续根读取和实际返回码不由这些静态源码断言。

## 3｜公开格式、局部实证与不可替代性

**结论是输入与预期输出不可互换。** 公开 [dent 线格式](<../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L429-L537>) 的 4096 B SB 独立成员、[控制节点类型及固定长度](<../rewrite21_ubi/refs/fs__ubifs__io.c#L123-L145>) 以及根和索引读取路径，不能由 R20/21/22 自建校验器、扫描图或报告的结构/字段标签自动替代。已核 dent 取名的原偏移/CRC 形态不能外推为整套厂商格式；旧的行布局、“最大索引 512”、R21 临时索引误读或空索引都不用作公开 ABI。公开 schema 里也**没有**适合把实测组、写位或 CRC 当作挂载成功依据的放宽规则；替换读法而不明示差异会先误判节点类型/长度或筛掉实测仍可取的样本。

**两侧均停在证据所能到的位置。** 本报告不依赖已撤回的字段或阈值。A/B 的 CS/PAD 与 R21/R22 所存窗口仅有静态字节、CRC、线格式的结果；不能据它们反证存在或缺失有效持久根。[WAIST23 字段纠正](<../WAIST23-DIRECTORY-PARENT-RETRACTION.md>)、[WAIST25 主节点重读](<../WAIST25-MASTER-NODE-RELOCALIZATION.md>)、[WAIST26 主形态界限](<../WAIST26-MASTER-CONSISTENCY-LIMITS.md>)及 R28 只保留为各原片观测的来源与边界，不作公开读法的替代。按本报告 §2 的拒绝条件处理，未确认有效提交/根时一律不选 A/B、不改 root、不将局部扫描接成标准解析成功。

## 4｜交付边界与小自检

- 固定输入和检查：[check_contract.py](check_contract.py)。仅固定路径、源码文本锚点与小型内存字节/整型自检，无任何官方函数的替代执行或文件写操作；不遍历或选候选块。
- 固定小输入覆盖扫 PAD、空区/对齐、节点偏移及字段；源码用文本顺序锚点对照合同。**当前自检未通过完整执行，不能作为本报告已验证的测试交付；** 原始源码定位与固定字节判读不以脚本结果背书，不继续扩测。未生成字节码或镜像。
- **可写下游合同的是条件、来源和拒绝动作，不是可刷写固件/恢复配方。** 相机框架、Google 算法为后续范围；现有静态证据未完成有效根、原厂挂载或恢复验收。
