# R27｜日志读取、GC 块与当前 MST 的静态边界

树 `tree-22686783e2164a4f/fs-contract`；未查到独立子任务 ID。只写本目录，仅读固定[原片](<../j501_parts/A7LS-Firmware.bin>) SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24c4c5c677268dad`（48,369,664 B）和保存参考。未执行/加载/仿真固件、未挂载/UBI attach、未修复/写回、未造镜像。

## 1｜实际标准源码与关键限定

完整 [journal.c](<../rewrite21_ubi/refs/fs__ubifs__journal.c>) 为 1,446 行。它描述固定日志区与主区 bud 的分工，并包含 reserve、write、trunc、xattr 等写入实现。**本份保存源不包含 `read_head`、`replay_log_leb`、`replay_bud` 或 `ubifs_replay_journal` 的读取／重放实现，不能声称已逐行核验这些函数。** 已引用条件仅来自实际读到的 [写入路径](<D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__journal.c#L135-L151>)、[主节点读入](<D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__master.c#L279-L311>)、[挂载调用处](<D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__super.c#L1256-L1298>)与[扫描校验](<D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__scan.c#L69-L124>)。保存的 [read_master](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__master.c#L118-L132) 将 `log_lnum` 赋给实际更新头，`flags=2` 的 `NO_ORPHS` 不等 `DIRTY`，故不能凭它断言 `need_recovery`；此处未运行 recovery。

## 2｜少量实值：根和更新头分开核对

A/B SB 实际 `leb_size/min_io_size=129024/2048`，`log_lebs=3/4`、`lpt_lebs=5/4`、`orph_lebs=2/2`。按 [SB 布局与计算](/D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__sb.c#L638-L645)以及[R21 原字节对照](/D:/360行车记录仪/analysis/rewrite21_ubi/REPORT.md#L36-L40)，**日志范围 A 3–5、LPT起6；B 3–6、LPT起7**。R25 旧 `as_sb_only_for_geometry` 的零日志长度是错位，不能当现场几何；这不认证任何 LPT 子树或卷大小。R25/R26 与主线程的四枚 MST/两枚根原字节证据不因本稿替代。

本轮重核保存值：A root `174:64480 len68`，B root `12:0 len48`；两枚 MST 的独立 `log_lnum=3`、gc `172/11`、lpt `8:889` / `7:29`。R25/R26 各自用固定文件坐标得出根访问为 FF；本稿不换坐标、不采用其替身，也不把 MST 的字段存在当成这些逻辑引用已经通过运行时读取。旧字节证据与当前不同直址假设不能混用。

## 3｜直址调试已撤回，只留主线程验收与待解条件

**本支线的直址探针未验收，全部撤回。** 正确定点不能在先前索引上再平铺 `lnum × 129024 + offs`；主线程验证了另需基底 `P0`，先前用于日志候选的 `0x5e800` 正确为 `P0+0x5e800 = 0x1701100`，不能将缺少基底的位置误作实际日志块或 GC 块。这里的更正不由本支线重新试读。先前 JSON 中该窗口的“文本/随机、非擦除、缺标准魔数”等判断均已撤回，不作日志为空、无有效 ref、无 bud、不可恢复或替代根的证据，不对 GC 的字节结论引用本支线结果。

主线程已在[独立定点记录 §2](<../WAIST27-JOURNAL-AND-MOUNT-STATE.md#L9-L16>)核到 A 起点 `0x1701100`、B `0x2ce1100` 的 **type 10 CS（32 B）与后续独立 type 5 padding（28 B）及 CRC 有效**。CS 后 commit number 为 0，sqnum A 9010/B 7；二者有独立校验，尚非完整有效提交。只有这一局部验收（本稿不把该验收外推为本支线已验所有日志、bud、有效提交或根）。这些类型和 CRC 的局部核实不等同于完整日志重放或根恢复，未把普通日志字节或局部节点当有效根。

保存 reader 缺口、卷—逻辑块到物理块映射未验收、逻辑 `log_lnum=3` 并无单独 `log_offs` 字段等限制仍在。**本支线未取得标准读取/重放的完整链，不能确认这些定点节点可解释根无效或能补出替代根；也没有足够证据断言恢复绝不可能。** 不选 A/B、不补根、不写回；本稿不声称固件已运行、已恢复或已挂载。`checks.json` 及 `.unverified` 仅为未验收的辅助调试留痕，不得用于标准字段、CRC、坐标或修复结论。
