# 保存锚复核：仍是标定转储证据，不是已接通的产品照片写卡

树 `tree-d4fd513fa82b318e`，任务分配 `camera-proof`；本支 `waist3-save`。只读原片 [A7LS-Firmware.bin](../j501_parts/A7LS-Firmware.bin)，SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`。只写 [本目录](.)，无执行/仿真固件、设备或刷写操作。地址是物理文件偏移；结论不推定加载 VA、代码复制定位、运行时指针或写到目标卷。

## 1. 可直接采信的结论

- **M0x1e1238 处完整 NUL 字符串是 `calib_dump_still_raw: app_dmf_pre_create_file fails`。** 源字节见 [check.txt:84](check.txt#L84)（匹配 ASCII 的 `63 61 6c 69 62 …`）；独立全片字节搜索只命中这一处 `calib_dump_still_raw`。另有 `mp_still_raw` 在 `0x1240` 的字节**子串**，以及 `0x32d108`、`0x32d140`、`0x32d164`、`0x32d19c`、`0x32d5c0` 的五个其他位置（尚未据本次证据还原这些词池项的用法或路径）。全片 `app_dmf_pre_create_file` 命中 `0x1e124e`、`0x32d116`、`0x32ed2a`。现有两报告仅识别保存/定位锚，不量化字符串相对其他输出的优先级。
- **同一个物理块中，命名串和格式模板按独立原片字节取证。** [check.txt:87](check.txt#L87) 精确匹配 `rename %s as %s failed` 单次命中 `0x1e1298`；独立读取确认 ` %s already exists, delete it` 位于 `0x1e1278`；`%s.JPG` 位于 `0x1e12fc`；`%s%s.JPG` 位于 `0x1e1308`。模板相邻，但不等于执行时按固定顺序拼接，也不证明这些分支用于 J501 普通拍照。`0x1e1000–0x1e2100` 内另证实 `calib_get_yuv_picture wait flag failed ErrorCode: %d %x`（`0x1e1fa4`）和 `no corresponding ar (0x%X), force to use 4x3`（`0x1e1784`，不是腰平 4:3 拍照确认）。[含 NULL 的局部字符串摘录](anchor.txt) 只收连续可打印段。

## 2. 入口、实际效果与参数：不要用错位 Capstone 结果

- 目标周边有值得核查的指令字节，但**没有从此锚的 `str`/字池定位或短指令样本推出可靠的 `calib_dump_still_raw` 函数入口、符号值、`app_dmf_pre_create_file` 参数/返回值、FS 服务、失败后重试/延迟或保存完成**。例如 `0x1e122a..0x1e122e` 的 `41 49 8c 22 41 a0 6a f0 c4 f9` 可与紧邻 `0x1e124f` 串地址 `0x104984` 的字样作上下文对照，但仅能标出**指令模式/可能的局部指针候选**；同片字面量或短域内没有该片地址的 LE32 命中，不能得出它在运行时被加载解引用，更不能算出其中调用地址、认定传入的 `r0` 一定是 FS 服务或认定 r0 是接口返回。
- 工具环境初用 `Cs(mode,0)`，曾出现明显不符合规格的 `stmdbge pc` 等，**这些输出已舍弃，不作证据。**[check.py](check.py) 最终显式传 `CS_MODE_THUMB`/`CS_MODE_ARM`；[check.txt:3–25](check.txt#L3-L25) 小端试解 `0x1e1228` 仍得到不正常 Thumb 的 `mov.l r8,@(16,r0)`，因而没有从此试解得出口令。判定依据是独立原始字节与零宽 LE32 搜索，而非本次滑窗成功。[check.txt:28–79](check.txt#L28-L79) 是更多不连续滑窗的 TT/ARM 对照，仅说明 Capstone 可吐指令或空结果，**空结果不能说明是数据，滑窗命中也非函数边界**。[check.txt:80–83](check.txt#L80-L83) 是独立的原始字节。**当前采用的是字节材料与跨不连续窗口独立取证的边界，而不是完整反编译。**

## 3. 消息/回调与可试路线

- 记录器、普通/PLAYER 照片库和 `AMSG_CMD_TAKE_PHOTO`／`HMSG_PHOTO_JPEG_DATA_READY` 的既有正面证据参见 [捕获报告](../waist_capture/REPORT.md#L9-L17)。本次不重跑该证据，不把标定转储的预创建失败诊断归到这些消息，也未新增追出 `calib_dump_still_raw` 的消息分发、回调表、产品用户入口或 FS 服务实例。
- **可保留的负面验收是**：仅凭现有局部证据不能认定标定转储已为普通拍照提供可复用、已验证的写卡接口；也不能反推全机没有其他照片保存链或宣称已验证的 `mp_still_raw` 实现。若继续最小修改，应从原启动可执行映射和实际运行中的捕获/保存对象入手，区分标定转储和产品照片入口；不凭锚字符串、把已有函数改名或自造 JPG 写卡逻辑替代该证据。任何现有代码节省只能作为待查项，不是已验证的 patch。
