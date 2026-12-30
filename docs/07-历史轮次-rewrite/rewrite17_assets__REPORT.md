# 第17轮 · 可用已解显示素材（离线静态）

**结论：** [图像原始有效载荷清单](../all_decode_images/output/images.csv) 的 11 项均有 ROMFS 条目与独立源边界；不要因此认为 11 项都适合新 UI。字体原字节是实际 TTF，但泛用拉丁字形不能显示中文。已有 [独立像素/字体核对](README.md) 保留既有结果；本报告只补来源、映射和选择边界。

## 很短的素材选择表

以下基址 0xbd7900；图像 SHA 是原片 ROMFS 载荷，不是旧 PNG 的哈希。各行范围左闭右开，均在 [原始 48,369,664 字节镜像](../j501_parts/A7LS-Firmware.bin) 内。原片 SHA-256：`a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24c4c5c677268dad`。

| ROMFS 槽 / 原片载荷范围 | 可用像素、JPEG 大小 | 可用 / 不适用 | 原 JPEG SHA-256 |
|---|---|---|---|
| 88 / `0x118a900..0x118de2a`，`bkg_black.jpg` | 640×480 RGB；13,610 B | 纯黑底测试。不证明原 UI 背景、色域或合成菜单布局 | `efb9f4017ff523befa51d793512f3782b9e3c80baf90997ba22570d68f9fa42f` |
| 89 / `0x118e100..0x1193355`，`bkg_time_set.jpg` | 640×480 RGB；21,077 B | 已有设置界面外观测试图；没有时钟字段的含义、可编辑区域或原组件边界 | `387e802bc283ea04fbfe618dd702b082e072c10afc8a0797530f6b460d6a25b0` |
| 2 / `0xbe2100..0xbe296e`；4 / `0xbe5900..0xbe616e` | `pcba_black.jpg` / `pcba_white.jpg`，均 320×240 RGB，各 2,158 B | 黑画面候选；白底名项实际RGB逐通道范围251..255、250..255、250..255，并非纯白，不作纯色底 | `43020920ac2d6f39baab62c991ee64868a048548120ab6e540a9264d59f9a642`；`f5aecb13ee43adc4b8c6febba1d13dadc608d3f41beb62d565b6454648548f92` |
| 7 / `0xe9e900..0xea96f6`，`logo.jpg` | 720×480 RGB；44,534 B | Ambarella 位图用于标志显示测试；不证明原开机标志或屏幕缩放 | `6cb1714655a280ea3e74f6faeca8787875178e4f74feb95f6494f4e84ad1d133` |
| 8 / `0xea9900..0xeb1a24`，`app_logo.jpg` | 500×500 RGB；33,060 B | A7L 应用标识可用于图标尺寸测试；不是应用图标栅格集合或 UI 布局 | `e0fe278d343473b3c561a7f40dfeb512f614d960a19d493382bd302a12b3a82c` |
| 3 / `0xbe3100..0xbe55d4`，`pcba_logo.jpg` | 320×240 RGB；9,428 B | 可用测试底纹。旧 `02.png` 对应它，不是 `03.png`；不据此认定已实装 PCBA | `34846ef0a223afc809eab4cb8e6f9a8e642bd8f5ba070d1e88423bb3136e97c4` |
| 9 / `0xeb2100..0xeb58c9`，`invalid.jpg` | 640×480 RGB；14,281 B | 英语错误页测试图，不表示 JPEG 损坏；不代替错误状态机或中文页面 | `ae549e05cfd8d1d6822ffb3f4539c97ec5925c880d3cd09024a934c8e2de3661` |
| 10 / `0xeb5900..0xeb6340`；11 / `0xeb6900..0xeb6f56`；12 / `0xeb7100..0xeb7759` | `plist_effect_cut.jpg` / `plist_effect_fade_black.jpg` / `plist_effect_fade_gray.jpg`；均 80×80 RGB；2,624 / 1,622 / 1,625 B | 小型媒体/渐变图标候选。不证明切碎、黑色渐隐、灰色渐隐的动画语义 | `b559a96d73624e57abd7f900d6920a91c4a510f53631fc12d0d786ef0e7cba91`；`ea3794806355ae1a279a3ffb537d2107bd30965a7ba9216206b0b378e88e2ed9`；`b562d251b2458b0b6664d017c4c77de366aaca7ac11543fa6f765aecce2acde8` |
| 13 / `0xeb7900..0xeed50c`，`cour.ttf` | 220,172 B；1,193 字形；ASCII U+0020–U+007E **95/95** 有映射 | `MS Reference Sans Serif / Regular`：仅作为拉丁/数字字体测试候选，不能拿 `.notdef` 方框充当汉字 | `26d345f357d8213475eff6459ccf2dbc9d707e2f8c0445540f3bb183f717c0f0` |

**11 张 JPEG：** 合计 **146,177 B**；全部是单帧 RGB JPEG，解码为 RGB 8/通道，没有 JPEG 内嵌的已证实透明或中文标签。**11 张旧 PNG 逐项 RGB 像素与解码后 JPEG 相同，旧 PNG 的 alpha 全为 255。** [旧PNG清单](../all_decode_images/output/manifest.json) 的文件 SHA 与字节数、[全量解码核验总表](../all_decode/decode_manifest.json) 是复现基准；不要混用像素指纹、PNG 文件 SHA、JPEG 原字节 SHA。

## 源边界与最小数据

[ROMFS 索引](../romfs_full/index.csv) 中图像 `slot 2–4、7–12、88–89` 与 TTF `slot 13` 的 `kind=named_record`、`valid=True`。每项都查表项（表项起点、名称、强字段值 `0x2387ab76`、128 B 表项）、起止位置、载荷长度、SHA 和实际文件字节；核对非空/零长项，不把普通目录误差计作已解 UI。**ROMFS 是已定位的命名载荷目录：磁盘切片是确证的；没有证明它可作为普通文件系统挂载，也没有证明运行时地址、内存占用或屏幕布局。** 选择测试位图、做独立显示器，不需要先恢复该映射。名称仅是货源标识，截图只作外观证据；未把未知私有位图、字串或其他解码片段当作可用屏幕素材。

**计算口径：** 选图的最小本机载荷为 JPEG 原字节 `146,177 B`；若逐张用另一张可完整寻址的 `cour.ttf` 作拉丁样本，容量最多为 `146,177 + 220,172 = 366,349 B`，但这不是“必需字体”的结论。11 张已解码图共有 `1,593,600` 像素；无缩放单份 RGB 8 位工作缓冲共 `4,780,800 B`。两者是载荷合计，绝不是完整屏幕实现容量、显存或同时显示要求；新屏幕自行选择所需资源即可。

**纯色假设的反例：** `pcba_black.jpg` 解码全像素RGB为(1,1,1)。`pcba_white.jpg` 三通道极值范围251..255、250..255、250..255，不是全像素(255,255,255)；不能用纯色 PNG 的容量表达式覆盖。重新解码的两项均可用作静态背景候选，不据名称假定颜色或压缩上限，不为此新生成素材文件。

## TTF 能用到哪一层

[原字节字体副本](../all_decode/original/cour.ttf) 与 ROMFS 范围和 220,172 B 实际字节一致。19 个表；SFNT `0x00010000`；`maxp`/`LTSH` 同为 1,193 个字形（包含 `.notdef`）。已核 `cmap` 的两个子表：Mac Roman `(1,0)` format 0；Windows `(3,1)` format 4 **不是 Unicode 映射**。format 4 中 **1,170 个非零 codepoint 映射，至多 1,170 个字形 GID（非零映射去重 1,170 个）**，且 95 个 ASCII 可见字符全覆盖。不要将 GID 个数解释为可读汉字数。[先前字体结构明细](../all_decode_strings/font_structure.json) 保留原始检查证据。

通读 format 4 的 CJK 基本区 `U+4E00..U+9FFF`：未发现可用中文覆盖（不主张整个 SFNT 无其他符号；未把该范围的泛用于所有汉字）。名字实际是 **MS Reference Sans Serif / Regular**，不是 Courier 原版；旧解码的 48 px 字体图片与 `相/机/回/录` 的同形提示只作负例；主机的字体回退也不属于 ROMFS 源内容。**TTF 结构有效和少数拉丁字形能渲染 ≠ 屏幕可以中文字体排版。** 新中文标签需另选有授权且覆盖目标文本的字体，再另证本机渲染/缩放、字形资源大小及显存，不据此设计相机功能或 Google 模型。

## 复算和归档边界

- 主交付：[只读素材核验脚本](../rewrite17_assets/check_assets.py) 取 3 张选定资源的独立原片边界，核对与旧 PNG 的全像素 RGBA 一致性及字体缺字；[本目录说明](README.md) 保留独立像素哈希。我本轮未修改旧文档、图片、原始镜像或任何可执行固件，未生成/部署新程序、整 ROMFS 或新图像。主机 Python 仅用于离线读取和计算，没有向设备运行、刷写或联网。
- 表中 11 项使用[既有全量核验总表](../all_decode/decode_manifest.json)：索引比对和载荷 SHA 均可在不重建 ROMFS 的条件下核；[逐图 CSV](../all_decode_images/output/images.csv) 的最终尺寸与 PNG 关联指向现存旧解码；本轮的强证据是主交付明确核过的 3 张逐像素对应、纯色结构和 TTF 映射。
- `analysis/rewrite17_assets/verify_assets.py` 是本次未纳入最终交付的本地草稿：尝试对 11 项扩展验证和输出整套 JSON，未通过完整验收、未产生验证 JSON；请用原目录既有的 `check_assets.py` 复算，勿把该草稿当作通过的最终脚本。未以旧索引哈希相符代替本机文件验收。
