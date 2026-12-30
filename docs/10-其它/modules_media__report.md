# J501（A7LS）录像、图像与影音显示：ROMFS 与代码候选的静态分界

**结论**：该固件本次可独立给出的“影音/显示功能”证据分成两层。ROMFS 可逐项读出 JPEG、SFNT 字体、位图和 V4 字符串、PCM 样本、命名音效、A7L/A5S 色表/参数等**数据资源**；A7LS BIOS 与主 ROM 的文本窗提供 **H.264 编解码硬件命令样式、录像/事件、MJPEG/JPEG、曝光函数日志、音频接口路径**。**已确认有资源不能直接等于已验证的编解码器或显示行为；代码候选也尚不能级联到实际参数。** 未把 H.265/HEVC 的未找到写成“不支持”；未确认真实验像录制、实时 ISP/自动对焦算法、支持分辨率或可修改的功能开关。

工作对象只有原 `A7LS-Firmware.bin`（M，48,369,664 字节）、原 `prkbios_release.bin`（B，819,200 字节），未执行固件/代码、刷板或运行图像解析器；仅做 Python 字节/结构读取及已有资料交叉核对。分析产物**只**写入本目录。以下默认是原件绝对偏移，以十六进制表示；范围 `[start,end_excl)` 为半开区间。M/B 不可混用。BIOS 已由原件 `0x36100..0xac9bb` 的原 GZIP 解出，本支复核了两者 SHA-256，详见[输入前后哈希](input-hashes-before.json)。

## 1. 功能模块清单（证据等级与边界）

| 等级 | 定义 | 最可信具体模块/位置 | 可直接确认的是什么 / 不能确认的是什么 |
|---|---|---|---|
| D | 原字节、字段、边界可复算 | `dec_cc_3D` 在 **`0xbdc900..0xbe0900`**；`bitmaps.bin` **`0xbe6900..0xe94dbc`**；`cour.ttf` **`0xeb7900..0xeed50c`** | ROMFS 目录偏移、载入字节和文件局部位段可追溯；D **不**自动表示私有 BIN 的语义、资源已被应用装载、算法正确或可修改。 |
| F | 已核的静态格式/数值模式，仅限格式与局部数据 | 11 个 JPEG、SFNT 字体表、signed-16 小端样本形态；“V4”字符串索引头 | 已知它看起来是什么、哪些数值可重复读取；未进行整图的解码/渲染、实际音质或显示效果测试。 |
| S / S/R | 字符串或表内已确读的语义线索；S/R 含可读 source path | **M `0x16fa40` 的 `%s h264 encode setup command`**；**M `0x170d4c..0x170d65`** 的 `h264 decode setup command`；**B `0xb1ca4` 的 `audiocodec.c` 路径** | 这是有真实上下文的命名/加载日志，不是孤立关键词；但本支没有沿日志引用取得函数边界、命令编号、描述符或硬件入口。S/R 的 R 只因出现路径，相应指令与该路径的编译归属仍未证实。 |
| C | 仅代码/实现候选 | 主 ROM 早期 ARM 命令样式、分散高段 DSP 和状态文字 | 有强候选上下文，需逐函数 CFG/调用边、活状态和硬件访问；本支不把这些附近机器字节泛化成已恢复编解码函数。 |
| N | 依据文件名/日志的模式假设，语义未证 | `param_de_*`、`A7L_high_iso/*fir*`、`A5S_CC_3d_color_*`、`logo.y/.uv/.a` | 数据模式、字段区和数据总长可算；参数模型/单位、哪个 sensor、何时选用、改动影响、校验与回滚未证。 |
| U | 本支只读检索未定位 | 任一可独立证实 H.265/HEVC 编码/解码函数、注册表；实时/自动对焦入口或寄存器；可读 ROMFS 应用入口 | 保留未定位/未经验证；U 不是对不存在或“硬件不支持”的证明。 |

可机阅见[模块证据台账 CSV](module-evidence-ledger.csv) 与 [JSON](module-evidence-ledger.json)：有 **26 行模块/范围/未定位项**。`containing_range` 可包含不相邻成员及其间字节，**不是整段同属一个模块的声明**。非空项按 ROMFS 各成员原字节计数；无成员的 S 文本行、哈希去重和未定位项，不据这种汇总行去分配原片覆盖。精确成员与 `[start,end_excl)` 用[逐条 ROMFS 字节台账](romfs-confidence.csv)或[详细 JSON](romfs-items.json)。

## 2. ROMFS 全部 137 条声明与格式

[ROMFS 逐项台账](romfs-confidence.csv) 共 137 行（**120 非空、17 空**），合计非空载荷 **6,547,943 B**。每个 `payload_sha256` 是从原片切片新算，**不是来源内含的签名或自证**；空记录仍列出真实空区间与描述符。`flags` 明确不声称解码、执行、渲染或修改。保留既有目录布局：表 `0xbd8100..0xbdc580`、`offset_field` 以 `0xbd7900` 为相对基准，**不是数据绝对地址**。相邻槽尾和模块尾部填充另算。本支不重扫全局容器覆盖。

### 2.1 JPEG 与显示素材（不是相机录像编码器本身）

- **11 个 JPEG 名项**均有 `FFD8` 起与 `[payload_end_excl-2,payload_end_excl)` 的 `FFD9` 止，有 SOS、对应 EOI；全部显示基本结构，**没有把解码像素、缩略显示或动画播放列为已验证事实**。各条的原始 `[start,end_excl)`、标记节起止、段长、SOF 字段在[逐条台账](romfs-items.json)与[格式证据](file-format-evidence.json)，逐文件标记有 `jpeg-markers-<name>.json`。
- `pcba_black.jpg`、`pcba_logo.jpg`、`pcba_white.jpg` 的 SOF0 均标 **320×240、8 bit、3 分量**；`logo.jpg` 标 **720×480**，`app_logo.jpg` **500×500**，`invalid.jpg`、`bkg_black.jpg`、`bkg_time_set.jpg` 各 **640×480**。三个 `plist_effect_*.jpg`（cut、fade_black、fade_gray）各 **80×80**。尺寸是段头值，无需渲染即可读，但**不能从名字确定该条具体出现在哪个启动阶段或是否生效**。
- **`cour.ttf`**：`0xeb7900..0xeed50c`，长度 `0x35c0c`。原始 SFNT 头 `00010000`，可校验表表项与偏移边界；旧分支字号已读为 MS Reference Sans Serif / Regular（不是以 `cour` 文件名判字体）。本支未重新渲染、未确认字体中文字形、缓存装载或实际布局。见[字体/资源格式表](file-format-evidence.json)的 `cour.ttf`。
- **`bitmaps.bin`**：单一条目 `0xbe6900..0xe94dbc`，2,811,068 B，首四字节 `45 23 00 03`，不能当标准 BMP、PNG 或 JPEG。资源内位图索引/压缩/显示仍然未知。精确目录目标不是 app 的图形显示函数。
- **`logo.y/.uv/.a`** 是槽14–16 三个相邻数据块，分别 `0xeed900..0xef4900`、`0xef5100..0xefc100`、`0xefc900..0xf03900`，**各 `0x7000`**。各区唯一字节数依次 176/136/38，`logo.y` 与 `logo.a` 开头多 FF；`logo.uv` 开头 `0x80808080`。这说明三块数值形态不同，**不能确定分辨率、像素位宽、通道顺序、alpha 是否透明或帧数**。`logo.jpg` 是另一个资源，不与三通道合并/等同。
- **`strings.bin`**：`0xe95100..0xe9e334`，37,428 B。原始头为 `V4\0`，自该数据 **`+0x30`（`0xe95130`）** 是相对 `+0x30` 的 LE32 索引：`0,4,8,0xc,...`，**严格递增**。`+0x28=0x30` 指到表首，`+0x2c=0x853e`（34,110）已被直接读为“长度样四字节”；**此值不能当已确认的 34,110 个索引**：按四字节读取，表已超出该文件 37 KB 载荷，索引计数/编码语义未证。旧分支的 `+0x2c=829` 是另一个独立字段（对应 `+0x30` 起样本至后面的表域），因此不能同时把两处读法当同一计数。可复核紧接索引 `0,4,8,0xc` 和其后二进制块、`+0x20=0x781a`、英文 UTF-16LE 片段。用法不是“逐索引取文本”的已证解码器；没有显示文本测试或来源中文证据。详见[原始格式核对](file-format-evidence.json)的 `strings.bin`。

### 2.2 音效资源：26 个 PCM 形态文件，12 个命名 AAC/AC3

- 8 个无采样率名称的 `.pcm`（槽17–24）合计 **175,608 B**；12k 命名的 6 个（槽25–30）**104,882 B**；11k 命名的 6 个（槽31–36）**96,368 B**；8k 命名的 6 个（槽37–42）**69,930 B**。各条长度/偏移/哈希见 CSV，细分：Error、Operation、Focus、Capture、Record、PowerOn、PowerOff、SdError，及同名后缀组 poweron、poweroff、shutter、short_shutter、optone、error。
- **F**：原始数据无 RIFF 头，仍可按 LE signed 16 观察样本，含零段和非统一偶/奇长度；`PCM` 是资源的命名与样本形态，不是应用已按某个播放器实际解码的声明。文件名里的 8/11/12k **没有被采样时钟、音频时钟或运行日志证明**。这些名字不能启用录像、对焦或一段确定声音；更不能将 `Focus.pcm` 当成对焦模块。
- 槽43–48 是 **6 个 `.aac` 命名字节区间**（总计 1,838 B）；槽49–54 是 **6 个 `.ac3`**（总计 6,912 B）。这些片段以大量零、少量非零等稀疏形态存在，未独立可靠解码、未做声学或播放调用确认；**AAC/AC3 仅是素材命名**。位签存在/不存在不等于它们各自有可用码流，尤其不能用作“TFLite”“独立内容类型”“设备已支持播放”证据。无须对本支做“恢复音效”或改这些数据。

### 2.3 `dec_cc`、A7L/A5S：各自作为数据，不能互替

| 数据模块 | ROMFS 槽与原偏移 | 本支字节级正面证据及限制 |
|---|---|---|
| `dec_cc_3D` / `dec_cc_in` | 0: `0xbdc900..0xbe0900`，16,384 B；1: `0xbe1100..0xbe1a00`，2,304 B | 3D 项名位于 **`0xbd8100`**，真实载荷始于 `0xbdc900`，不能从相对 `0x5000` 误取。开头 LE32 `0,0x4400000,0x8900000,0xcd00000,...` 是按 `0x440000` 增量模式，后段 8/16 位仍有增量样值；`in` 开头 `0x1000,0x3002,0x5004,0x7006,...`。可确认表格的原始数值模式，**尚未取得参数读者/转换公式，不能称屏幕 LUT、硬件寄存器或已证算法**。 |
| `A7L_CC_reg_1_1.bin` | 55: **`0xf7e100..0xf82a40`** | 18,752 B。A7L 寄存器命名的数据、非可读代码；数值的具体字段/可选硬件未证。有相邻同尺寸 A5S 表但不可拿 A5S 表类型反推 A7L 功能。 |
| `calib6.bin` / `calib16.bin` | 56、57：`0xf83100..0xf93100`、`0xf93900..0xfa3900` | 各 65,536 B，名称与表长可读；数据字段、是 ISP 的校准还是其他用途未证；两个名字不代表可直接设置 6 或 16 位像素。 |
| `A5S_CC_reg_ver_1_1.bin`、`A5S_default_cc_3d_*` | 58、59–61：`0xfa4100..0xfb6580` | A5S 寄存器表及其三个各 `0x4480` 的配置（video/still/hiiso）。对本 J501 功能选择、硬件版本或合规性没有证明。 |
| `A5S_CC_3d_color_*` | 110–129：**`0x11e4900..0x123e580`** | 20 条；`color_0`/`color_1` 各 10 条，每组有 5 个 `video` 与 5 个 `still`，各 `0x4480`。**哈希重分区**：槽110=115；111、112、113、114、116、117、118、119 全部相同；120–129 全部相同。不可从重复就定无效、可删除或以配色角色为定论。 |
| `A7L_high_iso/*` | 130–136：**`0x123e900..0x1246300`** | 7条总计 20,224 B。`08_cc_reg_l4c_edge.bin` 2,304 B；**`09_cc_3d_l4c_edge.bin` 16,384 B (`0x123f900..0x1243900`)** 可看成 128×128 个 u8 大小且仅值0..127，非恒等映射：这只是表格大小/值域模型，**不是已证参数或图像**。`17_fir1_mix_4x.bin`、`18_fir1_mix_2x.bin`、`31_fir1_l4c_edge.bin`、`32_coring_l4c_edge.bin` 各256 B；`35_alpha_unity.bin` 512 B。FIR、高ISO、coring、alpha 是文件名，未定滤波器序、系数作用、单位、精度和数值效果。 |

**精确重复（原字节 SHA-256，不按名称合并）**：共 137 个声明、103 个不同哈希（包含17个空项的空串哈希）即 **18 次非空重复记录**；[全部同哈希组](raw-payload-dedup.json)保留每个槽/物理偏移，不只列出彩色表。除以上三组，还含 `param_de_still` 与 `param_de_video` 两对互为相同字节等；可据此有界查阅，但不等于运行时选用。

### 2.4 照片/录像的参数域：定位到文件，字段含义未证

- **29 个带名称的 `param_*` 槽**，其中 **28 非空、1 空**；覆盖 ROMFS 槽62–87、90–91、93–94 等。典型：[静帧参数](romfs-items.json)`param_de_still_param_release.bin` 为 **`0x101e900..0x10245e4`**（23,780 B），[录像参数](romfs-items.json) `param_de_video_param_release.bin` 为 `0x1024900..0x102a5e4`，**完整载荷哈希相同**；两个 `multi` 分别 `0x102a900..0x102c534`、`0x102c900..0x102e534`，**同样重复**。[AAA 基础](romfs-items.json) `0xfb8900..0xfbcb18`，`dual` 与 `dual_sensor01` 分别 `0x1193900..0x1197b18`/`0x1198100..0x119c318`（各16,920 B，互为整段重复），**重复标签与相同字节不应视为已证实双 sensor 的运行配置**。
- 同域各项含 `image`、`aaa`、`adj_photo_preview`、`adj_video_tv`、`adj_video_pc`、`adj_still_fast/low_iso/mid_iso/high_iso/hdr_hiso/hdr_miso/mf_hiso/sr`、`piv_low_iso`、`set01..04`、`adj_still`、`adj_table`、`calibration`；具体字节和大小在[逐条原始字节台账](romfs-confidence.csv)。静态/录像只是有效文件名，未证 `tv/pc`、`mid/high`、`hdr/sr` 在哪个实际录像模式选择。
- 例：`0x101e900` 开头 `0024111000241110...` 为重复 LE32 值；`0xfb8900` 开头 `001606140014031401010101...`，与 dual 版 `0016061400160614...` 及后续有异同。`param_calibration` 在 `0x118a120` 起多见 LE32 `0x00010000`。这些是直接数据证据，**任一字段是 ISO、曝光、对焦、降噪、清晰度阈值或默认增益都不能仅凭这些常数说出**；`release`后缀不构成版本/校验说明。`_dual*` 中有 16 个零长度参数槽（槽92、95–109），另有 `param_set05_param_release.bin` 槽84也为空；不得插入猜测内容、把 `0xffffffff` 长度当 4 GB。
- 对整域 `0xfb6900..0x118a2d4` 含空槽、边界占位和相邻槽间距，台账的非空字节 **1,885,448 B**，不能把整个连续跨度直接当作模块负载。A7L 高 ISO、A5S 色表属于同一目录中不同命名的实体，未推断互斥或硬件选择。

## 3. 已解 BIOS、低段与高段：有命名的代码候选，但没有已闭环的编解码函数表

### 3.1 主 ROM 早期（A32 支持函数）与高段（混合/未全定位）不可混用

下述是**真实可读文字和局部上下文**；[全量字符串检索 CSV](string-hits.json) 保留原文件/范围、文本首尾与命中，每个实例不是独立函数。相关内容在 **M 非 ROMFS 区**，不要将文字偏移当 ROMFS 槽偏移或函数 VA。

| 功能候选 | 原片样例及字面上下文 | 证据范围 / 最可能下一步 |
|---|---|---|
| **H.264 硬件编码样命令** | `0x16fa40..0x16fa5c` 为 `%s h264 encode setup command`；`0x17fa78..0x17fa8b` 为 `h264 encode command`；`0x180c4c..0x180c6b` 为 `h264 encode from memory command`；`0x181020..0x181044` 为 `h264 encode bits fifo update command` | **C**：上述全文与同类 DSP_log 形成硬件 API/任务上下文，不是仅在文档里碰巧一个 `h264`。函数入口、描述符/参数表、视频编码流选择、容量/帧率、命令及寄存器写并未恢复。 |
| **H.264 硬解码与可能回放** | `0x170d4c..0x170d65` `h264 decode setup command`；`0x1851b4..0x1851ca` `h264 trickplay command`（其余 `0x184120` 及 API 样名见字符串检索表和反证上下文） | **C**：能说是解码/特殊播放速率字面符，而非证实本机 SD 卡回放模块能导入哪个封装或承载 H.264 的何种 profile。亦未确认与实时拍摄可并联使用。 |
| **码率/分辨率/RTP** | `0x1271dc..0x1271ef` `%s, h264_bitrate:%d`；`0x14571c..0x14573f` `... RTP_H264_WVGA, dev_low_end`；`0x154daca..0x154ae1` `exe h264 enc frm rate change cmd` | **C**：说明码率、帧率、RTP 词与平台低端路径有日志上下文；**未证明 J501 默认码率/帧率/分辨率、H264 level，或哪些寄存器可调整**。 |
| **MJPEG / JPEG 硬件采集、显示及输出** | `0x170610..0x17062c` `%s jpeg encode setup command`；`0x1713b8..0x1713d1` `jpeg decode setup command`；`0x33aef4..0x33af0c` `set_jpeg_decode_info API`；`0x33af38..0x33af4d` `start_jpeg_decode API`；`0x33af94..0x33afc3` `No support jpeg_decode_freeze API for this chip`；`0x33b094..0x33b0c9` `No support jpeg_decode_rescale_only API for this chip` | **C**：有 JPEG/MJPEG 编码、解码、缩略图及跨芯片特性说明文本。**feature 不支持的文案本身不是 J501 支持矩阵**，无法判定该构建实际位、JPEG 编码/解码器是否运行。ROMFS 的 11 JPEG 另属资源层。 |
| **录像、事件录像** | `0x131bcc..0x131bdb` `start recording`；`0x159218..0x159253` `[Debug - Event recording] Quick stop - wait change mux done`；`0x15944c..0x159477` `Emergency event recording is under processing` | **C**：有真实事件录像/正常文件打开状态等文本；未证紧急碰撞、用户、停车传感器中的任何实际触发、录像长度或循环规则。 |
| **曝光/3A/局部处理等在线候选** | `0x15058ff` 邻域的 `still_do_mshutter_exposure_vin_config` 有关 addr/bank/config_dram_addr/size，以及 `0x15059ae..0x15059de` 的 START 日志；`0x15638df..0x15639aa` 分散排列的 `idspdrv_*local_exposure*` 完成日志；`0x1621bc..0x1621d1` `[OK]AF Calibration OK`、`0x1621d1..0x1621ea` `[OK]ZPI Calibration OK`，及 `0x1621ec..0x162203` 的 `[NG]AF Calibration fail`（三个原片 NUL 独立字面，注意相邻对齐）；`0x14693a` `LS NG FLICKER` | **C**：这些上下文确实与摄像 RAW/曝光或校准有关；**这些名称不能单独证明 J501 具有机械/镜头运行 AF**（也可能仅校准或公共 SDK 文案）。无法把曝光寄存器、AWB、AE/AE/AF 策略、降噪表或闪烁参数映射至 `param_*`。 |
| **A7LS 音频接口片段** | M 低段 `0xb9954..0xb9976` 为 `Burst write to audio codec %d data`；`0xb9988..0xb99b5` 为 `<AUCODEC> Set audio CODEC output mode as 0x%x`，`0xb99c8..0xb99f4` 为 `<AUCODEC> Set audio CODEC input mode as 0x%x`。B 也含同样风格的 AUCODEC 提示 | **S/C**：编/解音视频的音频硬件接口文字线索；与 PWM、扬声器路径或资源文件实际解码未闭环。**无法确认有哪种音乐播放器、记录仪音频采集/回放链路。** |
| **H.265/HEVC** | 主镜像字符串命中银行对 `h265|hevc|x264|x265|hvenc|hevenc` 的已记录范围为 M 全片（含 ROMFS）、主 ROM 前段、后段和 BIOS 全片；本支没形成独立实现/注册字典的证据 | **U**（检索的负结果）：只能报告未确认；不得凭 H.264 的同类 API 或 SoC 型号类推 H.265 支持，更不能把假 NAL 字节匹配当找到编码器。 |

例如 `0x17ffe8..0x18001f` 有 `DSP_LOG: sony_avc` 字样；其内容可能关联某次代码路径，本支没有从它证明**当前 CMOS sensor 的实际型号**，因而也不以它替代上面的曝光模块归属。日志的具体“API”名只保留其定位价值。未取得本支可独立证明的 M 编码器/解码器函数入口、指令范围、参数结构、实际处理器/外设地址或存储写入，所以**不把 sdk/代码候选列为已证实可改入口**。

### 3.2 已解 BIOS：`audiocodec.c` 的出现并不证明是软件音频播放器

- [BIOS 原样路径清单](../bios_full/paths.csv#L101) 唯一有关音频的完整长路径位于 **B `0xb1ca4`**，长度150（不加 NUL），尾部 `peripheral/aucodec/audiocodec.c`，目录为 `J501_PBA_only/J501_PBA_system/build/prebuild_pba/...`。S/R：这是实际存在并可逐字读取的路径，和周边 AUCODEC 提示相互支持**音频硬件接口词汇**，但没有找到受这条路径证明的音频解码函数边界、采样/通道实际运行值、寄存器初始化，以及它如何接至 ROMFS `.pcm`/`.aac`。PBA 名字不能证明摄像 DSP 或录音功能启用。
- B 实际也有 `Longest exposure time:`（`0x27b98..0x27baf`）和 `%d  (Exposure time = %.3f ms)` 样式（`0x28445..0x28462`），以及 IMX083 计时日志（`0x534e9`、`0x53520`）。本支的“相机模块”正面发现是这些字的展示/计时/状态语境；不能证明 J501 实际 sensor 是 IMX083，不能将一个 .c 路径或曝光时间格式串当真实寄存器配置。`0x5f288` 的 `encoder` 和 `0xb4026` 附近 `ENCODER/DECODER` 仅为调试类词，未形成 H.264 实现证据。查到的 H264/HEVC/JPEG 特定字符命中是 **0**，这不否定 ROMFS JPEG 已证，也不否定资源中未解码命名音效。 
- 可用的已解 BIOS 分析范围与基址限制见[现有 BIOS 报告](../bios_full/report.md)：不能把全 B 按单一 VA 线性映射。外部 J501C 资料只作负对照；[对照 JSON](j501c-negative-control.json)记录了实际检索词和0命中，**没有把 J501C 的 A25/other chip 符号套到 J501**。

### 3.3 已核 Kconfig、跨片假阳性

- 同一原件内 GZIP 解出的内核配置有 `CONFIG_AMBARELLA_VIN=y`、`CONFIG_AMBARELLA_DSPMEM=y`；并存在 `# CONFIG_MEDIA_SUPPORT is not set` 等（见既有 `j501_parts/J501-A7LS-688.kconfig`）。这些是编译配置，不是用户板视频子系统或硬件注册证明：**尤其不能从 Linux MEDIA_SUPPORT 关闭推理相机 IC/固件里不存在硬件 API**。本支未由此获取可加载媒体驱动表或寄存器。
- **H264 NAL 假阳性范例**：原始全片匹配记录有 `00 00 00 01 67`、`00 00 00 01 65` 等。在 **`0x2bb94fc`** 的 `00 00 00 01 67` 后不是 codec 配置数据，而是可读 **`d e p t h\0` 的尾部**：前接 `depth` 的分隔/记录头，紧后 `00 00 00 01 68` 接到 `match` 文本（`hmatch`）。其周围是 all/xres/dyres/.../timings 等**名称表**，不应把 `0x67` 解成 SPS、`0x68` 解成 PPS 或将该区命名 H.264 数据流。原始短窗 [M `0x2bb94c0..0x2bb95c0`](m_2bb94c0__context.txt)、逐位置原字节见[签名反证 JSON](signature-false-positive-context.json)。`0x1dedf79` 等其它匹配仍只标候选，故意不强行判作完整编码单位。
- **HEVC 假阳性范例**：ROMFS `0x1215b87` 等命中的只是 `00 00 01 40 01` 型窗口，在 16,384 字节的 A5S 彩色表及 A7L 高 ISO `cc_3d` 区间中；后缀 01 并不核实 HEVC VPS，更不形成完整码流、SPS/PPS 或真正解码入口。由实际表位置/槽及哈希可见这是色表，**保留为字节假阳性，不作 HEVC 功能**。`ftyp`、`ADIF` 等短 magic 也未用作独立封装/音频证明。

## 4. 待查（仅限下一步有价值的方向；无本支可执行修改）

1. **M 硬件编码/解码候选的代码归属**：沿主 ROM DSP_log 参照、调用者和 RTOS 消息编号定位实际实现函数、结构字段和 buffer 流；确认 J501 的默认模式、码率等数值以及寄存器所指。当前不列具体寄存器、不解释 image 参数，不以 `0x16fa40` 当入口。
2. **若补实际资源用图/视频证据**：先单独备份到自建离线副本；只读 raw 格式尚未证实，不执行文件/解出的 ARM；针对 JPEG 仍只可标静态基本结构或使用隔离的静态字节解码器，不以打开即作为可信格式鉴权。必须至少取得实际加载路径、选择优先级、所需字体与显示状态，单张资源不说明生效。
3. **参数语义与修改风险**：把对应参数读者、类型/单位、地址、固件版本和跨注册表映射追出；确定运行时复制与校验、板级可观察效果，并明确独立恢复方法。`dec_cc`、A7L、A5S 和 A7L_high_iso 当前只能保存为有命名的数据；本次无一项被授权作为安全 patch。
4. **U 区**：H.265 编码/解码、实时 ISP/AF 算法。需要新一轮限定证据，如已定位入口+调用图、参数表读者、运行态输入输出；本支没有证明任何目标能力存在或不存在。若只能继续全盘搜索，优先停止以免把字符串量扩大为功能结论。

## 5. 复核与读者索引

- [逐条 ROMFS 原字节与字段台账](romfs-confidence.csv)、[详细 JSON](romfs-items.json)：资源范围、数据哈希、段头/宽度/格式边界、音频与色表数值统计。表的 `end_excl` 才是尾。
- [`module-evidence-ledger.csv`](module-evidence-ledger.csv) / [JSON](module-evidence-ledger.json)：功能模块、证据等级、范围、`actual_nonempty_byte_count` 与上限；未定位时没有分配未知数据。
- [原字节串及定位 CSV](string-hits.json)、[原文件字节签名计数 CSV](media-byte-signatures.csv)、[签名反证/邻接实际字节](signature-false-positive-context.json)：候选代码、短字面和排除无上下文猜测的依据，未声称每个命中都是功能。
- [JPEG 与字体/色表格式证据](file-format-evidence.json)、[参数字统计](parameter-word-stats.json)、[原字节去重表](raw-payload-dedup.json)、[负对照](j501c-negative-control.json)；M/BIOS 原件前后哈希在 `input-hashes-before.json` 与 `reproduction-checks.json`，脚本 [ROMFS 分类](inspect_media.py)、[格式/反证检查](media_formats_probe.py)、[申报与去重](BUILD-MODULE-LEDGER.py)。输出均为新的离线静态证据，**无固件/板级动作与变更文件**。
