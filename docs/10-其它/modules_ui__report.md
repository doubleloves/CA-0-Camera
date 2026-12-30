# J501 A7LS 人机界面、屏显 OSD、菜单与按键｜有界字节证据

**对象与只读边界**：只读原固件 M（48,369,664 B，SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`）和既有解压 BIOS B（819,200 B，SHA-256 `1f25f1743d1efaec2305d08ca741c6ad63af150638966c22dc739688814e76f7`）。复用其既存的 GZIP/ROMFS 字节结构复核，不重复解包、不启动或仿真 ARM、不执行取出的素材、不连接设备、不修改输入或工具。**下列数字是原文件物理偏移，`[a,b)` 左闭右开；非板上运行地址。** B 只有在模型指定之处才换地址。`verify_ui.py` 输出清单/校验值，`probe_ui.py` 输出反汇编与字节导航；原字节索引表为 [ui_evidence.csv](ui_evidence.csv) 及同内容 JSON；[button_names.json](button_names.json)、[raw_utf16_strings.json](raw_utf16_strings.json) 和 [console_banner_raw.txt](console_banner_raw.txt) 单独保留位置和素材证据。

**结论**：在已解压 BIOS 中明确了 `hmi.c / hmi_button.c / button.c` 的源码诊断字面值和真实控制台报告类，但尚未闭合它们到屏显绘制的调用链。较强的 UI 邻近证据在原固件 M 的 ROMFS 之后的字节区：按键名/释放样名字、成组随后 32 位字、管理器诊断互邻。能定位 OSD/菜单素材和部分按键相关的表候选，不等于证实当前机型实际启动的 GUI、功能映射、位图颜色格式、物理 GPIO 或一次枚举到的按键事件。

## 1. 可定位的真实屏显相关资源（M）

ROMFS 目录由 M `[0xbd8100,0xbdc580)` 共 137 条、每条 128 B；名占 `[+0,+0x74)`，LE32 `[+0x74]` 名空间相对偏移、`[+0x78]` 大小、`[+0x7c]` 恒 `0x2387ab76`。映射基点 `0xbd7900`。样本目录字段逐字及定位见 [索引表](ui_evidence.csv) 的 `romfs*` 行。ROMFS 的实储与正常文件/应用加载混淆是早期报告风险，下表只确认“存储在哪、头尾如何”，**不证明所有条目实际被读取或显示**。

| 对象 | 目录物理范围；载荷物理范围 | 实际字节/范围证据 | 可以说明与不能说明 |
|---|---|---|---|
| `bitmaps.bin` | 索引 5，目录 `[0xbd8380,0xbd8400)`；载荷 `[0xbe6900,0xe94dbc)`、2,811,068 B | 属性原值相对偏移 `0xf000`、长 `0x2ae4bc`；载荷头 `45230003 20001000 0100f800`。这是私有头部样字节，**不是已证实 RGBA/位图色深、压缩率或图标**。 | 唯一可用候选大容器，按文件名提示可作位图库调查；无独立解码/绘制/OSD合成调用证据，不将 `bitmaps` 字样或头字节直接命名屏显图层。 |
| `strings.bin` | 索引 6，目录 `[0xbd8400,0xbd8480)`；载荷 `[0xe95100,0xe9e334)`、37,428 B | 起始 `56 34 00 01 20 00 02 00`；`+0x30` 起实际为 `829` 个递增 LE32，首 `0`、末 `0x778a`；逐字节核验同 `ui_evidence.csv` 的相应行。UTF-16LE 可读块 `[0xe9c91a,0xe9d63e)`、3364 B；`[0xe9d63e,0xe9e332)` 为 FF，末端两字节为 `0000`。 | `V4`只是字段形态标签；不认证为 OpenSSL/专有消息解码器。英文样本不等于中文字体或该机型菜单的全部字符串。 |
| `cour.ttf` | 索引 13，目录 `[0xbd8780,0xbd8800)`；载荷 `[0xeb7900,0xeed50c)`、220,172 B | SFNT 头 `00010000 0013`（19 张表），旧记录用 FreeType 解得 **MS Reference Sans Serif / Regular**。 | 确为字体素材，名称 `cour` 不作为字体源码或许可证；未证明本机型用了该字体、汉字字形、文字排版或某个菜单。 |
| `logo.jpg` / `app_logo.jpg` | 索引 7：目录 `[0xbd8480,0xbd8500)`，载荷 `[0xe9e900,0xea96f6)`（44,534 B）；索引 8：目录 `[0xbd8500,0xbd8580)`，载荷 `[0xea9900,0xeb1a24)`（33,060 B） | 前两者均实测 `FFD8` 起且 `FFD9` 止；头部可解析 `FFE0/SOF0/SOS`，原字节头参数由 `probe_ui.py report_strings` 打印。 | 可做图像资源字节精确定位；不从此证明启动时真正解码、出现 360 字标、或是主界面截图。 |
| `pcba_logo.jpg` | 索引 3，目录 `[0xbd8280,0xbd8300)`；载荷 `[0xbe3100,0xbe55d4)`（9,428 B） | 头部 `FF D8 FF E0`，尾 `FF D9`，有 `SOF0` 及 `COM`。 | PCB/产品图片候选；文件名中的 `pcba`不是机型、销售板卡或 GUI 菜单证明。 |

上述列覆盖端为 `0xe95100+0x30+829*4=0xe95e24`。UTF-16LE 可读块以下是**真实宽英文字节**，只证明资源里包含以下文案，不证明由哪个模块提示：

- `[0xe9c93a,0xe9c964)` = `Error: File printinfo`；[0xe9c966,0xe9c98a) = `Error: File decode`；[0xe9c98c,0xe9c9c0) = `Error: Service unavailable`；[0xe9c9c2,0xe9c9f0) = `Error: File unavailable`。每串末尾另含 UTF-16 `0000`，表中尾排他。
- `[0xe9c9f2,0xe9ca22)` / `[0xe9ca24,0xe9ca54)` / `[0xe9ca56,0xe9ca86)` = `Panorama: horizon 120deg/180deg/360deg`；`[0xe9ca88,0xe9caba)` / `[0xe9cabc,0xe9caee)` / `[0xe9caf0,0xe9cb22)` = `Panorama: vertical 120deg/180deg/360deg`。
- 这些串在通用“打印错误/全景参数”样式的数据区，未确认 J501 可执行告警或全景菜单可达；不将全部为宽字符的表猜成屏显代码。`[0xe9c91a,... )` 不是全部 829 槽逐串精确解码的覆盖。

资源中的其他指标（如 `cour.ttf` 不是 ttf 数学栅格器、ROMFS 主表非 ELF）：属于比特级材料；不应归到系统 UI 执行事实。

## 2. 新近最有价值的 UI 候选：原固件后段的按钮名和事件元数据

**位置**：M `[0x136078,0x13685a)` 诊断段（按每个实际串的排他端点）与 `[0x1376e0,0x137b54)` 附近的名称/随后小字候选。精确逐项位置由 [按钮索引](button_names.json) 给出；字串之间的小字是实际邻接，不是任意代码类型，尚未证明结构体对齐或解析边界。以下仅列有原字节验证的点，而非填满整段。

| 实测标签（开始..排他） | 随后紧挨字段/事件码（只作模式候选） | 入口附近 |
|---|---|---|
| `up_rel` `[0x1376e0,0x1376e6)`；`down` `[0x1376ec,0x1376f0)`；`down_rel` `[0x1376f8,0x137700)` | 在 `_rel` 尾后对齐字附近可见 `0801 d8..`，如 `[0x1376e9,0x1376ed)=08 01 d8 64`；`down` 附近见 `01 00 01 d8..`；从 `x1377dc` 起 `0f0001d8..` | 此类成对字节出现 7 组，前 32 位低 byte常在 `0x00/0x08` 区分；需继续验证解释器。 |
| `left` `[0x137708,0x13770c)`；`left_rel` `[0x137714,0x13771c)`；`right` `[0x137724,0x137729)`；`right_rel` `[0x137730,0x137739)` | 可见 `02 00 01 d8` /`02 08 01 d8`、`03 00 01 d8` /`03 08 01 d8` | 与方向名相邻，能作为方向输入候选，未证明 GPIO极性/左右编码实际采用。 |
| `zoomin` `[0x137740,0x137746)`；`zoomin_rel` `[0x13774c,0x137756)`；`zoomout` `[0x13775c,0x137763)`；`zoomout_rel` `[0x137768,0x137773)` | `50 00 01 d8` / `50 08 01 d8`；`51 00 01 d8` / `51 08 01 d8` | 量词/枚举候选，未证此机实际支持变焦，也不等于摄像录制。 |
| `set` `[0x137778,0x13777b)`；`focus` `[0x137780,0x137785)`；`focus_rel` `[0x13778c,0x137795)`；`shutter` `[0x13779c,0x1377a3)`；`shutter_rel` `[0x1377a8,0x1377b3)` | 邻近原字 `11 00 01 d8`、`4e 00 01 d8`/`4e 08 01 d8`、`4f 00 01 d8`/`4f 08 01 d8`；有尾字节与前一名称的填充交错，勿当所有记录为同长 `N` 数组 | `shutter` 可接快门候选，仍不能称拍照/录像真的被调用。 |
| `record` `[0x1377b8,0x1377be)`；`record_rel` `[0x1377c4,0x1377ce)`；`mode` `[0x1377d4,0x1377d8)` | 此区随后能见 `0c 00 01 d8` / `0c 08 01 d8`、`0f 00 01 d8` | 数值与名称的关联是模式化读取候选，不是已证静态 C 成员一一对应。 |
| `menu` `[0x137b0c,0x137b10)`；`power` `[0x137b18,0x137b1d)`；`power_rel` `[0x137b24,0x137b2d)` | 可见 `10 00 01 d8`、`4a 00 01 d8`、`4a 08 01 d8` | **有按钮名 `menu`，但不由此确认 LCD 菜单层级或任何菜单项。** |
| `del` `[0x137b34,0x137b37)`；`format` `[0x137b3c,0x137b42)`；`copydir` `[0x137b48,0x137b4f)` | 邻近 `18 00 01 d8`、`26 01 ff f0`、`27 01 ff f0`；`format` 随后的 `f0`不是复用上一行的 `08` | `format`/`copydir` 与硬件按钮名共组，可能控制/工具表混排，未证受控存储操作、权限或UI布局。 |

- **注意**：上列“可见”“邻近”不是把所有非 ASCII 的 `d8` 当作合法图结构；[按钮索引](button_names.json) 每项保留名称起止与候选随后字的起始，**候选随后字有排他端点，不保证其若干字节都对同一解释有效**。特别名与字的间距跨过另一个ASCII串，说明表可能稀疏、名称指针/枚举混合或由编译布局对齐。**以此为准，不将只由几个字节构成的模式泛化整区域**。
- 附近的真实诊断字：[0x136078,0x136098) `[Button] Button task start`；[0x1360a0,0x1360c7) `[Button] Unknown button type`；[0x1363fc,0x136422) `[Button] Wait ENABLE flag error`；[0x136434,0x136448) `button (0x%x) error!`；[0x13644c,0x13647c) `[Button] Set up button table failed`；[0x136818,0x136832) `App Button Manager`；[0x136830,0x13685a) `[Button] Clear ENABLE flag error`。
- 这些说明应用字节区确有**按钮任务/按钮表/管理器诊断候选**，有实际名称与相关字的组合，不是 SSH 键盘或 OpenSSL 的同名函数。**未闭合**：哪项由板级 `button.c` 或 `buttons.c` 驱动初始化、GPIO/ADC 通道、有效电平、消抖、长按和连按、任务消费谁；字符串邻近不足以证实 `_rel` 一定被触发、`ENABLE` 对应实体启用位或 `record` 引发写入。原固件该后段混有代码与数据，本支不将未解出的范围整体判作应用、加密或 BIOS。

同固件低段另有可精确定位的菜单/OSD字符串候选，但暂未证明这些字串连到 UI 路径：M `[0x12ff40,0x12ff48)` `vin_menu`；`[0x12ff54,0x12ff5e)` `record_fmt`；`[0x12b0e4,0x12b0f0)` `button_task`；[0x12c990,0x12c9a8) `%s(): SYSSET_AUTO_REC_ON`；[0x12c9ac,0x12c9c5) `%s(): SYSSET_AUTO_REC_OFF`；[0x128444,0x128461) 的原文前缀为 `%s():%d, NOT in APP_REC_DV!! `；[0x128ea0,0x128ed0) `%s():%d, APP occupy, DV in APP_REC_DV; start REC`。这些用于后续对准状态机，**不是已验证的系统设置菜单、录制开关、UI禁用或错误策略**。

## 3. 可验证的替代 OSI 依据：LCD时钟API、显示头及诊断状态

M `[0x2b368,0x2b418)` 是一组 ASCII+双NUL间隔字：`amb_set_lcd_clock_source`、`amb_set_lcd_clock_frequency`、`amb_get_lcd_pll_configuration`、`amb_get_lcd_clock_frequency`、`amb_get_lcd_pll_lock_status`、`amb_enable_lcd_clock_observation`；其前 `[0x2b304,0x2b368)` 为 sensor 时钟相应字。**[D]**精确字可以作后段 LCD/PLL API 名称候选，[?]该固件中低段是否实际走硬件显示时钟、频率、是否选用了具备 LCD 输出的配置，仍无调用闭环。尤其 M `0x2b410` 附近有一串从 `amb_get_lcd_clock_frequency\0` 到 `amb_enable_lcd_clock_observation\0` 的局部串；**“屏显/按键OSD真功能存在”不能由已有 API 名推定**。

BIOS 的字节级参照（以下均 **[D]文字/字节；[?]实际屏显行为**）：

| B 的物理字串范围 | 核心原文 / 用途候选 | 注 |
|---|---|---|
| `[0xaf01c,0xaf09c)`、`[0xb00c4,0xb00e6)`、`[0xb0144,0xb0260)`、`[0xb3d14,0xb3d14+147)`、`[0xadd20,0xadd9a)` | `...J501_PBA_system...src\\comsvc\\hmi.c`（127 B 含 NUL）；`...src\\ui\\button.c`（122 B）；`...src\\ui\\hmi_button.c`（126 B，邻近尾部有填充字节）；`...src\\peripheral\\vout\\dvout_drv.c`（146 B）；`...src\\ui\\ambsh.c`（122 B） | 完整原路径见 `bios_full/paths.csv`。**不是代码地址**，也未恢复路径对应例程；诊断路径不能拿来命名相邻机器码。 |
| `[0x61a78,0x61a89)`、`[0x61bc4,0x61bd2)`、`[0x6289c,0x628a6)`、`[0x62820,0x62826)`、`[0x6282c,0x62831)` | `Elapsed time: %d`、`profile_reset`、`SYSMON:`、`\0enable\0`、`stat` | 任务/性能/系统状态控制台报告或指令候选；不是屏显 overlay 模板。 |
| `[0x5f238,0x5f248)`、`[0x5f248,0x5f25b)`、`[0x5fc5c,0x5fc72)`、`[0x5fc7d,0x5fc86)` | `version:%d.%d\r\n`、`date   :%d/%d/%d\r\n`、`error list unavailable!`、`error code` | 版本日期/错误报告有原字节，但内核/固件错误、错误码到LCD图标映射与屏显权限未证。 |

真实控制台字串 B `[0xadd9c,0xadee6)`（330 B）为星号框与 `ambsh ;)`（原字节复核见 [console_banner_raw.txt](console_banner_raw.txt)，包括换行和空格）。它是 ASCII 控制台/Shell 输出候选，不是 LCD 菜单；不证明该 Shell 开机运行、可达或对用户可见。

## 4. 保留的否定证据、误报纠正与未闭装载

- **旧报告把 `UI_construct_prompt` 当设备菜单的风险**：本支直接检查 B 未找到 `UI_construct_prompt`、`GetKey`、`AmbaWeb`、`keypad`、`OSD`、`menu` 的这类区分大小写 ASCII 字面。这不是“全固件不存在”，不排除压缩/XML/非 ASCII/重定位/间接寻址。通用库名称或网页层名不能取代功能归属。
- BIOS 中的 `display`（例如 B `[0xc0a46,0xc0a4e)`）、`-set_alarm`（约 B `[0x5e74c, ...)`）、`dramcfg`、`cache` 参数等是其他词汇/指令，如 `display` 可能是 `disp_all` 等设置名字的子串，`-set_alarm` 是实时时钟/系统定时命令字面而非摄像头 LCD 告警；不要仅用子串过滤后并入 UI。`APP_KEY`、`APP_JACK` 等是系统标识符候选，不是物理按键或插孔被检测。
- `0xf65c→0xf6b2`（86 B/37 条 Thumb）与 `0x3502e→0x35052`（36 B/18 条）是已有局部验证示例；分别首 `push`/`cmp` 样，末为显式 `pop {...pc}`，能从原字独立解码。模型地址为 B `0xf65c`→`0xc019cc5c` 等（按现有 B 地址模型）。**这两个样本没有可靠的 UI 调用归属，不能拿它们证明实际物理键、矩阵扫描、固点 GPIO 读或 LCD 绘图**。未把完整 BIOS 当 ELF、按键驱动或自动执行程序；局部连续覆盖不等于整段分类。
- M 中可能含老报告命名的 `button_task`/`button.c` 路径、硬核外设字符串、LCD 字符串、记录仪状态/音频数据及 137 条 ROMFS 目录；这也**不能证明完整应用文件系统已解出**。已有一致证据表明 BIOS 尚未闭合全局装载、重定位、BSS/动态表初始化以及从 BIOS 到主 Linux/应用的控制转移；RomFS 资源是否从固定虚拟地址映射、是否有复制的运行副本、私有容器解压和图像最终布局均未证。没有用猜出的基址把 `0x1376e0` 放进某控制流或把文件名映射到某 ARM 函数。后续必须取得该启动链实际取用的镜像/重定位或运行时证据，本轮不刷不运行不取设备观测。

**可复核路径**：[字节证据 CSV](ui_evidence.csv)（每行文件/排他尾/原字节摘要/SHA-256/级别/限制）、[JSON索引](ui_evidence.json)、[UTF-16候选明细](raw_utf16_strings.json)、[按钮逐点候选](button_names.json)、[控制台实字节](console_banner_raw.txt)、[字节校验脚本](finalize_ledger.py)、[静态反汇编/导航脚本](probe_ui.py)。JSON/CSV中的 `D` 是直接原字节或验证条件；`S`/`?` 候选不能当作已认证的 UI。对未解应用区保持未分类，不以猜测填充连续范围。
