# R24｜VTBL 定额与 PEB 容量边界（短版）

树 `tree-22686783e2164a4f/fs-contract`，未另获子任务 ID。只读固定[原片](<D:/360行车记录仪/analysis/j501_parts/A7LS-Firmware.bin>)，SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`。仅写此目录；未运行/仿真/加载/挂载、访问设备、修改固件或扩容，没有新增外网读取或映像。本轮仅取定点头/表切片，不重扫原片。

## 1｜卷表属性和容量差额

[原片及双副本卷表](../rewrite23_ubi_vtbl/REPORT.md#L35-L47)、[卷表字段与 wire 类型](../rewrite23_ubi_vtbl/refs/drivers__mtd__ubi__ubi-media.h#L55-L94)、[建立扫描卷对象](../rewrite23_ubi_vtbl/refs/drivers__mtd__ubi__vtbl.c#L565-L635)和[static 写路径](../rewrite23_ubi_vtbl/refs/drivers__mtd__ubi__eba.c#L704-L763)均已读。两份卷表 CRC 验证通过，实际非空记录为 `record0 linux reserved=277 flags=0`、`record1 pref reserved=33 flags=1 (AUTORESIZE)`；**两条的 `vol_type` 均为 `0x01`（UBI dynamic），不是 wire `0x02` 的 UBI static**。UBI static 是记录及 VID 的卷类型，按实际已写 `used_ebs`、末块 `data_size` 确定已用数据；dynamic 可在定额范围内保留未映射 LEB，[初始化](../rewrite23_ubi_vtbl/refs/drivers__mtd__ubi__vtbl.c#L595-L604)的 `used_ebs=reserved_pebs` 不能当作原厂已用空间。

| 按标准字段及 R23 已核事实加总 | PEB |
|---|---:|
| `linux` + `pref` 的固定预留 | 277 + 33 = 310 |
| 标准布局卷两个副本的定额（不改内部卷 ID） | 2 |
| 上表加标准布局卷 | **312** |

几何：`PEB=0x20000`、`data_offset=0x800`；无卷 padding 时 `LEB=0x1f800=129,024 B`。310 PEB = 40,255,488 B，312 PEB = 40,513,536 B。**规格差额不等于多出 312 个已损坏 PEB，更不等于卷 1 自动获得这些块。** 原片只有 190 个已定位 PEB；在这些位置识别到 175 个属 `record0` 的数据头、13 个属 `record1` 的数据头，均为动态 wire `0x01`、无 padding 或复制。它们不是卷表定额，也不自动等于整盘可用/坏块/已写数据计数。190 槽局部无法涵盖 312 定额；缺少可用的全 MTD 响应或完整 VID 表时，不能由本地数量推全盘缺孔、丢失或可放置 277+33 个不交叠 PEB。175、13 与 277、33 各自为实测头/表字段量；在完整可用的扫描与映射核定之前，不作逐槽覆盖结论。

## 2｜标准源决定的初始化次序和条件

已读：[布局卷读取及卷对象初始化](../rewrite23_ubi_vtbl/refs/drivers__mtd__ubi__vtbl.c#L837-L860)、[标准布局卷 ID](../rewrite23_ubi_vtbl/refs/drivers__mtd__ubi__ubi-media.h#L297-L313)、[attach 顺序](../rewrite23_ubi_vtbl/refs/drivers__mtd__ubi__build.c#L583-L609)、[autoresize 实现](../rewrite23_ubi_vtbl/refs/drivers__mtd__ubi__build.c#L799-L838)及[EBA 初始化顺序](../rewrite23_ubi_vtbl/refs/drivers__mtd__ubi__eba.c#L1217-L1293)。标准代码先读校验 VTBL、建立扫描卷对象，预留用户卷并另加标准布局卷 2 PEB，再依次初始化 WL/EBA、尝试 `autoresize`。EBA 预留优先于卷自动扩大：实读 `avail_pebs < EBA_RESERVED_PEBS`（`1`）返回 `-ENOSPC`，坏块池是其后的另项；即使存在坏块处理能力，能部分预留不足预算，也不能当作扩容保证。**其他路径及一般 UBI 兼容性不要求所有卷的 R 不低于 312。** R24 没有扩展成通用驱动，不把标准源的行为充当原厂固件已运行行为。

**不是硬阈值**：卷对象初始化先确认至多一个 AUTORESIZE 标记，后扣卷、布局、WL/EBA 和坏块池。若只考虑本稿讨论的普通预留且早期步骤都完成，`U=F−C` 为临时可用；在预留和坏块池扣项之后，余量恰为 0 时标准函数尝试清 flag，余量正时才 `new=old+avail_pebs`，且卷表写入/最终是否成功取决于路径。`pref` 的盘上 `flags=1` 不能确定过去没执行或执行失败；现有表不能确定当时 `F,C`、池政策、完整预留明细或 boot 顺序。UBI 坏块池上限有源码策略，不是此处可以假定的“最多两块”；未在本轮 `eba.c:1217–1293` 内读到 `ubi_calculate_reserved`，不产出该数值。原厂内核精确 ABI 与实现也未对二进制核验。

## 3｜实际证据、验证边界与新设计

- **实际观察/已读标准源**：R23 报告与已下载源码是卷表定额、AUTORESIZE 字段及标准实现依据。原片的实际内部卷 ID 为 `0x7fffefff`，它落在标准内部区间，但标准布局卷特指 `0x7ffff000`；该不同 ID 不被报告重命名或据此断言已按标准 `process_lvol` 挂载。两个副本 CRC/空行及标准表记录字段的定点校验依据 [R23 checks](../rewrite23_ubi_vtbl/checks.json)与本目录结果分开。没有合法证据把未知动态头/布局映射当成数据缺失，也不认证文件系统可读或原厂挂载成功。
- **主机新设计，不保证原厂**：对固定原片先验哈希；读取完整的 MTD 闭集及有效 EC/VID，保留未知/内部卷；对两副本独立验记录 CRC、字段、重名、padding、对齐与卷号域，用明确记录索引 `record[vid]` 核对数值，输出定额/条件余量和内存旗标过期的风险。默认只读；未核完整状态时输出未知，不自动改旗、改 ID、补表、修复、构造可挂载镜像或变更容量。这是静态输出设计，不是执行的修复或扩容。
- **本支线校验器限制**：`check_capacity.py` 的中间草稿曾误聚组，已撤回，不作为本报告依据；修正版已改按 VID+8/+12 读取，仍未获完整验收，最新输出不宜替代 R23 权威证据。定稿以源字段、R23 及上述边界为准。

已有复核材料：[脚本](<check_capacity.py>)；[失败/未定稿结果](<checks.json>)仅供观测与调试对照，其中负值/缺项不代表原片损坏。未给可扩展的驱动阈值或原厂运行态结论。
