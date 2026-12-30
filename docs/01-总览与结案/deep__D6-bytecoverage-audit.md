# D6｜全片字节归属完整性与剩余盲区审计（只读静态）

**对象 1（REF）**：`analysis/j501_parts/A7LS-Firmware.bin`，48,369,664 B（`0x2e21000`），SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`（本轮实算复核一致）。
**对象 2（251）**：`A7LS-Firmware-251 (1).zip` 内 `A7LS-Firmware.bin`，47,204,352 B（`0x2d04800`），SHA-256 `b41fb92bc2a11fa3e3a17293f545077ed830040e52abe1f7e1596ad1d79a1374`，ZIP CRC `0xd892b8d7`（本轮实算复核一致）。
**方法／边界**：仅只读原片与离线解码（整数算术、zlib CRC32、gzip、UBIFS 线格式、Capstone 5.0.7 静态反汇编）；未运行、加载、仿真固件或 ARM，未挂载、访问设备、刷写或生成镜像；未修改任何已有文件。输出仅本文件 `D:/360行车记录仪/analysis/unattended/deep/D6-bytecoverage-audit.md`。全文偏移均为**原片文件偏移**。
**证据分级**：**【已证】**＝原片字节＋CRC/算术当场可复算；**【条件】**＝依赖装入地址／运行态假设；**【未证】**＝无原片唯一可证落点或语义未闭合。

## 0｜核心结论速览

| 结论 | 级别 | 关键原字／落点 |
|---|---|---|
| 槽9 ROMFS 的 6,746,112 B（`0x66f000`）**逐字节闭合**：头 2,048 B（8 B 有效＋0xFF 填充）＋137×128 B 表＝17,536 B＋0xFF 对齐区 896 B＋137 项文件 6,547,943 B＋0xFF 对齐／尾部填充 177,689 B，**零重叠、所有间隙全 0xFF、末项不越界** | 【已证】 | `0xbd7900=89 00 00 00 8a 32 fc 66`；表 `0xbd8100`；数据基＝`0xbd7900`（由 `pcba_black.jpg` @`0xbe2100=ff d8 ff e0` 证实）；纠正 T4 §1.3 的「数据基 `0xbd9300`／末项越界 `0x1400 B`」 |
| 137 项条目末 4 B 恒为 `0x2387ab76`，是**常量标签而非逐文件 CRC**；整段完整性由 PRK 头 `0xbd7818` CRC32 `0xd27a573e` 覆盖 | 【已证】 | `0xbd817c` 起 137 处 `76 ab 87 23`；各文件 zlib CRC32 互不相同（如 `dec_cc_3D=0xf874a1f0`、`bitmaps.bin=0x6dfc0537`） |
| ROMFS 是 **Ambarella SDK（a7lsdk_camera／BOSS／ambsh）资源卷**，不是 Linux UBIFS rootfs；是否专供 OTA 恢复环境**未证** | 【已证（非 Linux rootfs）／未证（恢复专用）】 | magic `0x66fc328a` 在 `0x12eb04` 被 Thumb `0x12e8d4/0x12e8d8` 比较，`0x12eb0c "ROMFS: failed to initialize!"`；slot5 `0x502a48 "romfs_pre_init"`、`0x7be650 "z:\x00bitmaps.bin\x00fonts.bin\x00\x00strings.bin\x00d:\resource\"`；UBIFS 405 文件中 0 处资源名命中 |
| 全片真 gzip 成员仅 2 处（REF）：slot4 `0x36100..0xac9bb` → 819,200 B BIOS；slot6 `0xad8ecc..0xadaedd` → 34,351 B 内核配置。slot2 **不是 gzip**；251 的 slot4 亦非 gzip | 【已证】 | `1f 8b 08 08 ... prkbios_release.bin`；`IKCFG_ST`@`0xad8ec4`、`IKCFG_ED`@`0xadaedd`；gzip 尾 CRC32/ISIZE 全相符 |
| 槽6 为**未压缩 ARM Linux Image（`stext` 起点）**，非 zImage/uImage/DTB；版本 2.6.38.8；`ZRELADDR=0xcd608000` 与 PRK `+0x10` 精确相等 | 【条件（装入地址成立）／已证（字节）】 | `0x7d5900=d3 f0 21 e3 10 9f 10 ee 3f 62 00 eb`（`msr cpsr_c,#0xd3`→`__lookup_processor_type`@`0x7ee20c`）；`0xad1f00 "Linux version 2.6.38.8 ..."`；全片 `016f2818`/`27051956`/`d00dfeed` 0 命中 |
| REF 与 251 均按「双目录表＋总头＋PRK 头/载荷＋0x00 间隙＋尾部」**逐字节核算无未计空档、无重叠**；REF 10/10、251 8/8 PRK CRC32 全通过 | 【已证】 | §3 两张全片覆盖表；251 尾部 `0x2d04000` 新发现 28 B PRK 式终止记录 |

---

## 1｜槽9 ROMFS（`0xbd7900..0x1246900`，137 项）完整解析

### 1.1 头、表、数据基与校验语义（【已证】）

| 项 | 偏移／范围 | 字节数 | 原字证据 | 判定 |
|---|---|---:|---|---|
| PRK 容器头 | `0xbd7800..0xbd7900` | 256 | `0xbd7800: 3e 57 7a d2 00 00 02 00 1b 06 e0 07 00 f0 66 00 00 00 00 00 01 00 00 00 90 eb 24 a3` | CRC32 `0xd27a573e` 覆盖 `[0xbd7900,0x1246900)` 实算一致；`+0x10=0`、`+0x14=1` |
| ROMFS 头 | `0xbd7900..0xbd8100` | 2,048 | 首 8 B `89 00 00 00 8a 32 fc 66`＝项数 **137**、magic **`0x66fc328a`**；`0xbd7908..0xbd8100` 全 `0xff` | 【已证】非标准 Linux romfs 头，为 Ambarella SDK 私有格式 |
| 条目表 | `0xbd8100..0xbdc580` | 17,536 | 137×128 B；每项 `name[116]`（NUL 结尾）＋`+0x74 off`、`+0x78 len`、`+0x7c tag`，均 LE u32 | 【已证】例首项 `0xbd8100` 尾 16 B `50 00 00 00 40 00 00 76 ab 87 23` |
| 表尾对齐 | `0xbdc580..0xbdc900` | 896 | 全 `0xff` | 【已证】 |
| 数据区 | `0xbdc900..0x1246900` | 6,528,128 | 数据基 ＝ **PRK 载荷起点 `0xbd7900`**，第 k 项数据 ＝ `0xbd7900 + off` | 【已证】`pcba_black.jpg` off `0xa800` → `0xbe2100` 原字 `ff d8 ff e0 00 10 4a 46 49 46`（11/11 张 JPEG 全 `ff d8 ff`） |
| 条目 `+0x7c` | 137/137 | — | 恒为 `76 ab 87 23`＝`0x2387ab76` | 【已证】**常量标签，不是逐文件校验和**；整段校验仅由 PRK 头 CRC32 给出 |

> **对 T4 §1.3 的精确纠偏【已证】**：T4 记「数据基 `0xbd9300`；末项 `A7L_high_iso/35_alpha_unity.bin` 数据 `0x1247b00..0x1247d00` 越过 `0x1246900` 共 `0x1400 B`，落入 PRK #8」。按 `0xbd9300` 作基，首项 `dec_cc_3D` 落在 `0xbde300`（确实出现 `9a 89 08 00...`），但第 2 项 `pcba_black.jpg` 落在 `0xbe3b00` 为随机字节（非 JPEG），且第 36 项 off `0x38a000` 会落到 `0xf61300`（越出全片）。唯数据基 `0xbd7900` 同时满足：11/11 JPEG SOI、137 项 `max(off+len)=0x66ea00`、末项数据 `0x1246100..0x1246300 ≤ 0x1246900`（**不越界，距载荷末尚有 `0x600 B` 0xFF 填充**）。

### 1.2 全部 137 项条目清单（【已证】；`校验` 列均为常量标签 `0x2387ab76`）

| # | 条目偏移 | 文件名 | off（相对 `0xbd7900`） | 大小 B（hex） | 数据文件偏移（半开） | 条目 `+0x7c` |
|---:|---|---|---|---:|---|---|
| 0 | 0xbd8100 | `dec_cc_3D` | 0x5000 | 16384 (0x4000) | 0xbdc900..0xbe0900 | `0x2387ab76` |
| 1 | 0xbd8180 | `dec_cc_in` | 0x9800 | 2304 (0x900) | 0xbe1100..0xbe1a00 | `0x2387ab76` |
| 2 | 0xbd8200 | `pcba_black.jpg` | 0xa800 | 2158 (0x86e) | 0xbe2100..0xbe296e | `0x2387ab76` |
| 3 | 0xbd8280 | `pcba_logo.jpg` | 0xb800 | 9428 (0x24d4) | 0xbe3100..0xbe55d4 | `0x2387ab76` |
| 4 | 0xbd8300 | `pcba_white.jpg` | 0xe000 | 2158 (0x86e) | 0xbe5900..0xbe616e | `0x2387ab76` |
| 5 | 0xbd8380 | `bitmaps.bin` | 0xf000 | 2811068 (0x2ae4bc) | 0xbe6900..0xe94dbc | `0x2387ab76` |
| 6 | 0xbd8400 | `strings.bin` | 0x2bd800 | 37428 (0x9234) | 0xe95100..0xe9e334 | `0x2387ab76` |
| 7 | 0xbd8480 | `logo.jpg` | 0x2c7000 | 44534 (0xadf6) | 0xe9e900..0xea96f6 | `0x2387ab76` |
| 8 | 0xbd8500 | `app_logo.jpg` | 0x2d2000 | 33060 (0x8124) | 0xea9900..0xeb1a24 | `0x2387ab76` |
| 9 | 0xbd8580 | `invalid.jpg` | 0x2da800 | 14281 (0x37c9) | 0xeb2100..0xeb58c9 | `0x2387ab76` |
| 10 | 0xbd8600 | `plist_effect_cut.jpg` | 0x2de000 | 2624 (0xa40) | 0xeb5900..0xeb6340 | `0x2387ab76` |
| 11 | 0xbd8680 | `plist_effect_fade_black.jpg` | 0x2df000 | 1622 (0x656) | 0xeb6900..0xeb6f56 | `0x2387ab76` |
| 12 | 0xbd8700 | `plist_effect_fade_gray.jpg` | 0x2df800 | 1625 (0x659) | 0xeb7100..0xeb7759 | `0x2387ab76` |
| 13 | 0xbd8780 | `cour.ttf` | 0x2e0000 | 220172 (0x35c0c) | 0xeb7900..0xeed50c | `0x2387ab76` |
| 14 | 0xbd8800 | `logo.y` | 0x316000 | 28672 (0x7000) | 0xeed900..0xef4900 | `0x2387ab76` |
| 15 | 0xbd8880 | `logo.uv` | 0x31d800 | 28672 (0x7000) | 0xef5100..0xefc100 | `0x2387ab76` |
| 16 | 0xbd8900 | `logo.a` | 0x325000 | 28672 (0x7000) | 0xefc900..0xf03900 | `0x2387ab76` |
| 17 | 0xbd8980 | `0-Error.pcm` | 0x32c800 | 6002 (0x1772) | 0xf04100..0xf05872 | `0x2387ab76` |
| 18 | 0xbd8a00 | `1-Operation.pcm` | 0x32e000 | 480 (0x1e0) | 0xf05900..0xf05ae0 | `0x2387ab76` |
| 19 | 0xbd8a80 | `2-Focus.pcm` | 0x32e800 | 4622 (0x120e) | 0xf06100..0xf0730e | `0x2387ab76` |
| 20 | 0xbd8b00 | `3-Capture.pcm` | 0x330000 | 3544 (0xdd8) | 0xf07900..0xf086d8 | `0x2387ab76` |
| 21 | 0xbd8b80 | `4-Record.pcm` | 0x331000 | 3788 (0xecc) | 0xf08900..0xf097cc | `0x2387ab76` |
| 22 | 0xbd8c00 | `5-PowerOn.pcm` | 0x332000 | 96000 (0x17700) | 0xf09900..0xf21000 | `0x2387ab76` |
| 23 | 0xbd8c80 | `6-PowerOff.pcm` | 0x349800 | 13172 (0x3374) | 0xf21100..0xf24474 | `0x2387ab76` |
| 24 | 0xbd8d00 | `SdError.pcm` | 0x34d000 | 48000 (0xbb80) | 0xf24900..0xf30480 | `0x2387ab76` |
| 25 | 0xbd8d80 | `poweron_12k.pcm` | 0x359000 | 45600 (0xb220) | 0xf30900..0xf3bb20 | `0x2387ab76` |
| 26 | 0xbd8e00 | `poweroff_12k.pcm` | 0x364800 | 28800 (0x7080) | 0xf3c100..0xf43180 | `0x2387ab76` |
| 27 | 0xbd8e80 | `shutter_12k.pcm` | 0x36c000 | 6176 (0x1820) | 0xf43900..0xf45120 | `0x2387ab76` |
| 28 | 0xbd8f00 | `short_shutter_12k.pcm` | 0x36e000 | 1086 (0x43e) | 0xf45900..0xf45d3e | `0x2387ab76` |
| 29 | 0xbd8f80 | `optone_12k.pcm` | 0x36e800 | 9300 (0x2454) | 0xf46100..0xf48554 | `0x2387ab76` |
| 30 | 0xbd9000 | `error_12k.pcm` | 0x371000 | 13920 (0x3660) | 0xf48900..0xf4bf60 | `0x2387ab76` |
| 31 | 0xbd9080 | `poweron_11k.pcm` | 0x374800 | 41896 (0xa3a8) | 0xf4c100..0xf564a8 | `0x2387ab76` |
| 32 | 0xbd9100 | `poweroff_11k.pcm` | 0x37f000 | 26460 (0x675c) | 0xf56900..0xf5d05c | `0x2387ab76` |
| 33 | 0xbd9180 | `shutter_11k.pcm` | 0x385800 | 5676 (0x162c) | 0xf5d100..0xf5e72c | `0x2387ab76` |
| 34 | 0xbd9200 | `short_shutter_11k.pcm` | 0x387000 | 1000 (0x3e8) | 0xf5e900..0xf5ece8 | `0x2387ab76` |
| 35 | 0xbd9280 | `optone_11k.pcm` | 0x387800 | 8546 (0x2162) | 0xf5f100..0xf61262 | `0x2387ab76` |
| 36 | 0xbd9300 | `error_11k.pcm` | 0x38a000 | 12790 (0x31f6) | 0xf61900..0xf64af6 | `0x2387ab76` |
| 37 | 0xbd9380 | `poweron_8k.pcm` | 0x38d800 | 30402 (0x76c2) | 0xf65100..0xf6c7c2 | `0x2387ab76` |
| 38 | 0xbd9400 | `poweroff_8k.pcm` | 0x395000 | 19200 (0x4b00) | 0xf6c900..0xf71400 | `0x2387ab76` |
| 39 | 0xbd9480 | `shutter_8k.pcm` | 0x39a000 | 4120 (0x1018) | 0xf71900..0xf72918 | `0x2387ab76` |
| 40 | 0xbd9500 | `short_shutter_8k.pcm` | 0x39b800 | 724 (0x2d4) | 0xf73100..0xf733d4 | `0x2387ab76` |
| 41 | 0xbd9580 | `optone_8k.pcm` | 0x39c000 | 6202 (0x183a) | 0xf73900..0xf7513a | `0x2387ab76` |
| 42 | 0xbd9600 | `error_8k.pcm` | 0x39e000 | 9282 (0x2442) | 0xf75900..0xf77d42 | `0x2387ab76` |
| 43 | 0xbd9680 | `1_48k.aac` | 0x3a0800 | 171 (0xab) | 0xf78100..0xf781ab | `0x2387ab76` |
| 44 | 0xbd9700 | `1_44k.aac` | 0x3a1000 | 185 (0xb9) | 0xf78900..0xf789b9 | `0x2387ab76` |
| 45 | 0xbd9780 | `1_32k.aac` | 0x3a1800 | 256 (0x100) | 0xf79100..0xf79200 | `0x2387ab76` |
| 46 | 0xbd9800 | `2_48k.aac` | 0x3a2000 | 342 (0x156) | 0xf79900..0xf79a56 | `0x2387ab76` |
| 47 | 0xbd9880 | `2_44k.aac` | 0x3a2800 | 372 (0x174) | 0xf7a100..0xf7a274 | `0x2387ab76` |
| 48 | 0xbd9900 | `2_32k.aac` | 0x3a3000 | 512 (0x200) | 0xf7a900..0xf7ab00 | `0x2387ab76` |
| 49 | 0xbd9980 | `2_48k.ac3` | 0x3a3800 | 768 (0x300) | 0xf7b100..0xf7b400 | `0x2387ab76` |
| 50 | 0xbd9a00 | `2_44k.ac3` | 0x3a4000 | 768 (0x300) | 0xf7b900..0xf7bc00 | `0x2387ab76` |
| 51 | 0xbd9a80 | `2_32k.ac3` | 0x3a4800 | 768 (0x300) | 0xf7c100..0xf7c400 | `0x2387ab76` |
| 52 | 0xbd9b00 | `6_48k.ac3` | 0x3a5000 | 1536 (0x600) | 0xf7c900..0xf7cf00 | `0x2387ab76` |
| 53 | 0xbd9b80 | `6_44k.ac3` | 0x3a5800 | 1536 (0x600) | 0xf7d100..0xf7d700 | `0x2387ab76` |
| 54 | 0xbd9c00 | `6_32k.ac3` | 0x3a6000 | 1536 (0x600) | 0xf7d900..0xf7df00 | `0x2387ab76` |
| 55 | 0xbd9c80 | `A7L_CC_reg_1_1.bin` | 0x3a6800 | 18752 (0x4940) | 0xf7e100..0xf82a40 | `0x2387ab76` |
| 56 | 0xbd9d00 | `calib6.bin` | 0x3ab800 | 65536 (0x10000) | 0xf83100..0xf93100 | `0x2387ab76` |
| 57 | 0xbd9d80 | `calib16.bin` | 0x3bc000 | 65536 (0x10000) | 0xf93900..0xfa3900 | `0x2387ab76` |
| 58 | 0xbd9e00 | `A5S_CC_reg_ver_1_1.bin` | 0x3cc800 | 18752 (0x4940) | 0xfa4100..0xfa8a40 | `0x2387ab76` |
| 59 | 0xbd9e80 | `A5S_default_cc_3d_video.bin` | 0x3d1800 | 17536 (0x4480) | 0xfa9100..0xfad580 | `0x2387ab76` |
| 60 | 0xbd9f00 | `A5S_default_cc_3d_still.bin` | 0x3d6000 | 17536 (0x4480) | 0xfad900..0xfb1d80 | `0x2387ab76` |
| 61 | 0xbd9f80 | `A5S_default_cc_3d_hiiso.bin` | 0x3da800 | 17536 (0x4480) | 0xfb2100..0xfb6580 | `0x2387ab76` |
| 62 | 0xbda000 | `param_image_param_release.bin` | 0x3df000 | 7744 (0x1e40) | 0xfb6900..0xfb8740 | `0x2387ab76` |
| 63 | 0xbda080 | `param_aaa_param_release.bin` | 0x3e1000 | 16920 (0x4218) | 0xfb8900..0xfbcb18 | `0x2387ab76` |
| 64 | 0xbda100 | `param_adj_photo_preview_param_release.bin` | 0x3e5800 | 135424 (0x21100) | 0xfbd100..0xfde200 | `0x2387ab76` |
| 65 | 0xbda180 | `param_adj_video_tv_param_release.bin` | 0x407000 | 130720 (0x1fea0) | 0xfde900..0xffe7a0 | `0x2387ab76` |
| 66 | 0xbda200 | `param_adj_video_pc_param_release.bin` | 0x427000 | 130720 (0x1fea0) | 0xffe900..0x101e7a0 | `0x2387ab76` |
| 67 | 0xbda280 | `param_de_still_param_release.bin` | 0x447000 | 23780 (0x5ce4) | 0x101e900..0x10245e4 | `0x2387ab76` |
| 68 | 0xbda300 | `param_de_video_param_release.bin` | 0x44d000 | 23780 (0x5ce4) | 0x1024900..0x102a5e4 | `0x2387ab76` |
| 69 | 0xbda380 | `param_de_still_multi_param_release.bin` | 0x453000 | 7220 (0x1c34) | 0x102a900..0x102c534 | `0x2387ab76` |
| 70 | 0xbda400 | `param_de_video_multi_param_release.bin` | 0x455000 | 7220 (0x1c34) | 0x102c900..0x102e534 | `0x2387ab76` |
| 71 | 0xbda480 | `param_adj_still_fast_param_release.bin` | 0x457000 | 65400 (0xff78) | 0x102e900..0x103e878 | `0x2387ab76` |
| 72 | 0xbda500 | `param_adj_still_low_iso_param_release.bin` | 0x467000 | 130800 (0x1fef0) | 0x103e900..0x105e7f0 | `0x2387ab76` |
| 73 | 0xbda580 | `param_adj_still_high_iso_param_release.bin` | 0x487000 | 356912 (0x57230) | 0x105e900..0x10b5b30 | `0x2387ab76` |
| 74 | 0xbda600 | `param_adj_still_mf_hiso_param_release.bin` | 0x4de800 | 178456 (0x2b918) | 0x10b6100..0x10e1a18 | `0x2387ab76` |
| 75 | 0xbda680 | `param_adj_piv_low_iso_param_release.bin` | 0x50a800 | 32700 (0x7fbc) | 0x10e2100..0x10ea0bc | `0x2387ab76` |
| 76 | 0xbda700 | `param_adj_still_mid_iso_param_release.bin` | 0x512800 | 160800 (0x27420) | 0x10ea100..0x1111520 | `0x2387ab76` |
| 77 | 0xbda780 | `param_adj_still_hdr_hiso_param_release.bin` | 0x53a000 | 178456 (0x2b918) | 0x1111900..0x113d218 | `0x2387ab76` |
| 78 | 0xbda800 | `param_adj_still_hdr_miso_param_release.bin` | 0x566000 | 80400 (0x13a10) | 0x113d900..0x1151310 | `0x2387ab76` |
| 79 | 0xbda880 | `param_adj_still_sr_param_release.bin` | 0x57a000 | 27344 (0x6ad0) | 0x1151900..0x11583d0 | `0x2387ab76` |
| 80 | 0xbda900 | `param_set01_param_release.bin` | 0x581000 | 47392 (0xb920) | 0x1158900..0x1164220 | `0x2387ab76` |
| 81 | 0xbda980 | `param_set02_param_release.bin` | 0x58d000 | 47392 (0xb920) | 0x1164900..0x1170220 | `0x2387ab76` |
| 82 | 0xbdaa00 | `param_set03_param_release.bin` | 0x599000 | 47392 (0xb920) | 0x1170900..0x117c220 | `0x2387ab76` |
| 83 | 0xbdaa80 | `param_set04_param_release.bin` | 0x5a5000 | 47392 (0xb920) | 0x117c900..0x1188220 | `0x2387ab76` |
| 84 | 0xbdab00 | `param_set05_param_release.bin` | 0x5b1000 | 0 (0x0) | 0x1188900..0x1188900 | `0x2387ab76` |
| 85 | 0xbdab80 | `param_adj_still_param_release.bin` | 0x5b1800 | 80 (0x50) | 0x1189100..0x1189150 | `0x2387ab76` |
| 86 | 0xbdac00 | `param_adj_table_param_release.bin` | 0x5b2000 | 536 (0x218) | 0x1189900..0x1189b18 | `0x2387ab76` |
| 87 | 0xbdac80 | `param_calibration_param_release.bin` | 0x5b2800 | 468 (0x1d4) | 0x118a100..0x118a2d4 | `0x2387ab76` |
| 88 | 0xbdad00 | `bkg_black.jpg` | 0x5b3000 | 13610 (0x352a) | 0x118a900..0x118de2a | `0x2387ab76` |
| 89 | 0xbdad80 | `bkg_time_set.jpg` | 0x5b6800 | 21077 (0x5255) | 0x118e100..0x1193355 | `0x2387ab76` |
| 90 | 0xbdae00 | `param_aaa_param_dual_release.bin` | 0x5bc000 | 16920 (0x4218) | 0x1193900..0x1197b18 | `0x2387ab76` |
| 91 | 0xbdae80 | `param_aaa_param_dual_sensor01_release.bin` | 0x5c0800 | 16920 (0x4218) | 0x1198100..0x119c318 | `0x2387ab76` |
| 92 | 0xbdaf00 | `param_adj_photo_preview_param_dual_release.bin` | 0x5c5000 | 0 (0x0) | 0x119c900..0x119c900 | `0x2387ab76` |
| 93 | 0xbdaf80 | `param_adj_video_tv_param_dual_release.bin` | 0x5c5800 | 130720 (0x1fea0) | 0x119d100..0x11bcfa0 | `0x2387ab76` |
| 94 | 0xbdb000 | `param_adj_video_pc_param_dual_release.bin` | 0x5e5800 | 130720 (0x1fea0) | 0x11bd100..0x11dcfa0 | `0x2387ab76` |
| 95 | 0xbdb080 | `param_adj_still_fast_param_dual_release.bin` | 0x605800 | 0 (0x0) | 0x11dd100..0x11dd100 | `0x2387ab76` |
| 96 | 0xbdb100 | `param_adj_still_low_iso_param_dual_release.bin` | 0x606000 | 0 (0x0) | 0x11dd900..0x11dd900 | `0x2387ab76` |
| 97 | 0xbdb180 | `param_adj_still_high_iso_param_dual_release.bin` | 0x606800 | 0 (0x0) | 0x11de100..0x11de100 | `0x2387ab76` |
| 98 | 0xbdb200 | `param_adj_still_mf_hiso_param_dual_release.bin` | 0x607000 | 0 (0x0) | 0x11de900..0x11de900 | `0x2387ab76` |
| 99 | 0xbdb280 | `param_adj_piv_low_iso_param_dual_release.bin` | 0x607800 | 0 (0x0) | 0x11df100..0x11df100 | `0x2387ab76` |
| 100 | 0xbdb300 | `param_adj_still_mid_iso_param_dual_release.bin` | 0x608000 | 0 (0x0) | 0x11df900..0x11df900 | `0x2387ab76` |
| 101 | 0xbdb380 | `param_adj_still_hdr_hiso_param_dual_release.bin` | 0x608800 | 0 (0x0) | 0x11e0100..0x11e0100 | `0x2387ab76` |
| 102 | 0xbdb400 | `param_adj_still_hdr_miso_param_dual_release.bin` | 0x609000 | 0 (0x0) | 0x11e0900..0x11e0900 | `0x2387ab76` |
| 103 | 0xbdb480 | `param_adj_still_sr_param_dual_release.bin` | 0x609800 | 0 (0x0) | 0x11e1100..0x11e1100 | `0x2387ab76` |
| 104 | 0xbdb500 | `param_set01_param_dual_release.bin` | 0x60a000 | 0 (0x0) | 0x11e1900..0x11e1900 | `0x2387ab76` |
| 105 | 0xbdb580 | `param_set02_param_dual_release.bin` | 0x60a800 | 0 (0x0) | 0x11e2100..0x11e2100 | `0x2387ab76` |
| 106 | 0xbdb600 | `param_set03_param_dual_release.bin` | 0x60b000 | 0 (0x0) | 0x11e2900..0x11e2900 | `0x2387ab76` |
| 107 | 0xbdb680 | `param_set04_param_dual_release.bin` | 0x60b800 | 0 (0x0) | 0x11e3100..0x11e3100 | `0x2387ab76` |
| 108 | 0xbdb700 | `param_set05_param_dual_release.bin` | 0x60c000 | 0 (0x0) | 0x11e3900..0x11e3900 | `0x2387ab76` |
| 109 | 0xbdb780 | `param_adj_still_param_dual_release.bin` | 0x60c800 | 0 (0x0) | 0x11e4100..0x11e4100 | `0x2387ab76` |
| 110 | 0xbdb800 | `A5S_CC_3d_color_0_video_0.bin` | 0x60d000 | 17536 (0x4480) | 0x11e4900..0x11e8d80 | `0x2387ab76` |
| 111 | 0xbdb880 | `A5S_CC_3d_color_0_video_1.bin` | 0x611800 | 17536 (0x4480) | 0x11e9100..0x11ed580 | `0x2387ab76` |
| 112 | 0xbdb900 | `A5S_CC_3d_color_0_video_2.bin` | 0x616000 | 17536 (0x4480) | 0x11ed900..0x11f1d80 | `0x2387ab76` |
| 113 | 0xbdb980 | `A5S_CC_3d_color_0_video_3.bin` | 0x61a800 | 17536 (0x4480) | 0x11f2100..0x11f6580 | `0x2387ab76` |
| 114 | 0xbdba00 | `A5S_CC_3d_color_0_video_4.bin` | 0x61f000 | 17536 (0x4480) | 0x11f6900..0x11fad80 | `0x2387ab76` |
| 115 | 0xbdba80 | `A5S_CC_3d_color_0_still_0.bin` | 0x623800 | 17536 (0x4480) | 0x11fb100..0x11ff580 | `0x2387ab76` |
| 116 | 0xbdbb00 | `A5S_CC_3d_color_0_still_1.bin` | 0x628000 | 17536 (0x4480) | 0x11ff900..0x1203d80 | `0x2387ab76` |
| 117 | 0xbdbb80 | `A5S_CC_3d_color_0_still_2.bin` | 0x62c800 | 17536 (0x4480) | 0x1204100..0x1208580 | `0x2387ab76` |
| 118 | 0xbdbc00 | `A5S_CC_3d_color_0_still_3.bin` | 0x631000 | 17536 (0x4480) | 0x1208900..0x120cd80 | `0x2387ab76` |
| 119 | 0xbdbc80 | `A5S_CC_3d_color_0_still_4.bin` | 0x635800 | 17536 (0x4480) | 0x120d100..0x1211580 | `0x2387ab76` |
| 120 | 0xbdbd00 | `A5S_CC_3d_color_1_video_0.bin` | 0x63a000 | 17536 (0x4480) | 0x1211900..0x1215d80 | `0x2387ab76` |
| 121 | 0xbdbd80 | `A5S_CC_3d_color_1_video_1.bin` | 0x63e800 | 17536 (0x4480) | 0x1216100..0x121a580 | `0x2387ab76` |
| 122 | 0xbdbe00 | `A5S_CC_3d_color_1_video_2.bin` | 0x643000 | 17536 (0x4480) | 0x121a900..0x121ed80 | `0x2387ab76` |
| 123 | 0xbdbe80 | `A5S_CC_3d_color_1_video_3.bin` | 0x647800 | 17536 (0x4480) | 0x121f100..0x1223580 | `0x2387ab76` |
| 124 | 0xbdbf00 | `A5S_CC_3d_color_1_video_4.bin` | 0x64c000 | 17536 (0x4480) | 0x1223900..0x1227d80 | `0x2387ab76` |
| 125 | 0xbdbf80 | `A5S_CC_3d_color_1_still_0.bin` | 0x650800 | 17536 (0x4480) | 0x1228100..0x122c580 | `0x2387ab76` |
| 126 | 0xbdc000 | `A5S_CC_3d_color_1_still_1.bin` | 0x655000 | 17536 (0x4480) | 0x122c900..0x1230d80 | `0x2387ab76` |
| 127 | 0xbdc080 | `A5S_CC_3d_color_1_still_2.bin` | 0x659800 | 17536 (0x4480) | 0x1231100..0x1235580 | `0x2387ab76` |
| 128 | 0xbdc100 | `A5S_CC_3d_color_1_still_3.bin` | 0x65e000 | 17536 (0x4480) | 0x1235900..0x1239d80 | `0x2387ab76` |
| 129 | 0xbdc180 | `A5S_CC_3d_color_1_still_4.bin` | 0x662800 | 17536 (0x4480) | 0x123a100..0x123e580 | `0x2387ab76` |
| 130 | 0xbdc200 | `A7L_high_iso/08_cc_reg_l4c_edge.bin` | 0x667000 | 2304 (0x900) | 0x123e900..0x123f200 | `0x2387ab76` |
| 131 | 0xbdc280 | `A7L_high_iso/09_cc_3d_l4c_edge.bin` | 0x668000 | 16384 (0x4000) | 0x123f900..0x1243900 | `0x2387ab76` |
| 132 | 0xbdc300 | `A7L_high_iso/17_fir1_mix_4x.bin` | 0x66c800 | 256 (0x100) | 0x1244100..0x1244200 | `0x2387ab76` |
| 133 | 0xbdc380 | `A7L_high_iso/18_fir1_mix_2x.bin` | 0x66d000 | 256 (0x100) | 0x1244900..0x1244a00 | `0x2387ab76` |
| 134 | 0xbdc400 | `A7L_high_iso/31_fir1_l4c_edge.bin` | 0x66d800 | 256 (0x100) | 0x1245100..0x1245200 | `0x2387ab76` |
| 135 | 0xbdc480 | `A7L_high_iso/32_coring_l4c_edge.bin` | 0x66e000 | 256 (0x100) | 0x1245900..0x1245a00 | `0x2387ab76` |
| 136 | 0xbdc500 | `A7L_high_iso/35_alpha_unity.bin` | 0x66e800 | 512 (0x200) | 0x1246100..0x1246300 | `0x2387ab76` |

### 1.3 槽9 载荷逐字节覆盖核算（【已证】）

| 类别 | 字节数 | 说明 |
|---|---:|---|
| 头（含 0xFF 填充） | 2,048 | `0xbd7900..0xbd8100` |
| 137×128 B 表 | 17,536 | `0xbd8100..0xbdc580` |
| 表尾 0xFF 填充 | 896 | `0xbdc580..0xbdc900` |
| 137 项有效文件数据 | 6,547,943 | 含 24 项 `len=0` 空条目（双摄 `*_dual_release.bin` 占位） |
| 项间 0xFF 对齐／尾部填充 | 177,689 | 所有 off 均 0x800 对齐；**逐段实测全部仅含 `0xff`**，共 137 段（含末段 `0x66ea00..0x66f000` 1,536 B） |
| **合计** | **6,746,112** | **`0x66f000` == PRK 槽9 载荷长 L，零未计、零重叠** |

### 1.4 与 UBIFS rootfs 的关系（【已证】非 Linux 根；【未证】恢复专用）

| 证据 | 偏移／原字 | 结论 |
|---|---|---|
| 消费者 magic 比较 | `0x12eb04`＝`8a 32 fc 66`（与 ROMFS 头 `0xbd7904` 同值）；Thumb `0x12e8d4: 8b49 ldr r1,[pc,#0x22c]` → `0x12eb04`；`0x12e8d8: 8842 cmp r0,r1`（比较初始化参数 `+4`）；`0x12e8ec: c001 lsls r0,r0,#7`（表项步长 `2^7=128`）；`0x12e77c: c201 lsls r2,r0,#7`（构建 137 项指针数组） | 【已证】ROMFS 解析代码位于槽10 载荷 `0x1247100..0x1660100` 子段 0，严格按 137／128 B／magic `0x66fc328a` 解析 |
| ROMFS 初始化／命令串 | `0x12eb0c "ROMFS: failed to initialize!"`、`0x12eb2c "ROMFS: initialized"`、`0x114928 "%c:\romfs"`、`0x11493e "%c:\romfs\%s"`、`0x114d10 "save %d files in %d files of ROMFS"`、`0x114d74 "romfs %s load failed!\n"` | 【已证】配套 `ambsh`/fio 层的盘符式 ROMFS 装载／列举命令 |
| SDK 编译路径与资源名 | 槽5 `0x502a48 "romfs_pre_init"`、`0x502a5c "Z:\media\CarDv\lost+found\DV360\system\build\a7lsdk_camera\fio\..\..\..\src\fio\romfs.c"`、`partition.c`/`fw_part.c`/`firmfl.c`；槽5 `0x7be650 "z:\x00bitmaps.bin\x00fonts.bin\x00\x00strings.bin\x00d:\resource\"` | 【已证】ROMFS 属 `a7lsdk_camera`（Bootloader／相机 SDK 运行状态）的 fio 资源卷；`bitmaps.bin`、`strings.bin` 与槽9 条目同名 |
| 与 UBIFS rootfs 对照 | UBIFS 405 文件（`/usr` 311、`/lib` 45、`/etc` 41 等）中 `bitmaps.bin`/`strings.bin`/`cour.ttf`/`pcba_logo.jpg`/`param_image_param_release.bin`/`dec_cc_3D` 均 **0 命中**；UBI 载荷唯一 `romfs` 命中 `0x2bbf957` 位于 busybox fs 类型表 `cramfs\0romfs\0squashfs\0` | 【已证】两者是**并列且不同语义的两套卷**：UBIFS 为 Linux 用户态 rootfs，槽9 ROMFS 为 Ambarella SDK／BIOS-BOSS 侧 ISP 校准、UI 位图、音频与参数资源卷 |
| 是否 Bootloader／恢复环境专用 | T6 升级主流程 `d9478..d9e18` 全文无 ROMFS 引用；T5/T6 报告中 `romfs` 0 命中 | **【条件】**属 Bootloader/SDK 运行环境资源卷；**【未证】**在 OTA 恢复／刷写流程中被读取或使用 |

### 1.5 251 对照版 ROMFS 规则复验（【已证】）

`0xb44100` 头 `89 00 00 00 8a 32 fc 66`；表 `0xb44900..0xb48d80`；0xFF 对齐至首数据 `0xb49100`（`P+0x5000`）；137 项 `+0x7c` 同为 `0x2387ab76`；`max(off+len)=0x625200 ≤ L=0x625800`；15/15 JPEG 命中 SOI；首项 `dec_cc_3D`、末项 `A7L_high_iso/35_alpha_unity.bin` 名称与偏移规则完全一致。**同一解析规则在两版独立成立。**

---

## 2｜内核区与 BIOS gzip 解压／映像头识别

### 2.1 全片 gzip 成员穷举与解压结果（【已证】）

| 版本 | gzip 起..止（原片） | 所在 PRK 载荷 | 长度 | gzip 头／尾原字 | 解压输出 | 判定 |
|---|---|---|---:|---|---|---|
| REF | `0x36100..0xac9bb` | 槽4（`0x36100..0xac9bb` 整段） | 485,563 (`0x768bb`) | `1f 8b 08 08 a7 f2 03 56 02 03`，FLG=8 FNAME=`prkbios_release.bin`，尾 CRC `0xc3393c01`、ISIZE `0xc8000` | **819,200 B**，SHA-256 `1f25f1743d1efaec2305d08ca741c6ad63af150638966c22dc739688814e76f7`；与 `analysis/j501_parts/prkbios_release.bin` 逐字节相同；首 32 B `28 f0 9f e5`×8，`+0x30` 向量池 `c01a9900 c01a8f5c...`；`+0xbfc3b "Ambarella Persistent BIOS Application"`、构建者 `root@chicony-laptop`、时间 `CST 2015` | 【已证】BIOS gzip（MTIME=1443099303 → 2015-09-24 12:55:03 UTC） |
| REF | `0xad8ecc..0xadaedd` | 槽6（`0x7d5900..0xbc4eac`） | 8,209 (`0x2011`) | `1f 8b 08 00 dd 7a 93 56 02 03`；前 `IKCFG_ST`@`0xad8ec4`、后 `IKCFG_ED\0`@`0xadaedd`；尾 CRC `0x2632bb31`、ISIZE `0x862f` | **34,351 B**，SHA-256 `81aab550c0f8de914029d32f056689e801691f7985179543c0c53b40ada27875`；与 `J501-A7LS-688.kconfig` 逐字节相同；含 `CONFIG_AMBARELLA_ZRELADDR=0xCD608000`、`PARAMS_PHYS=0xCD600000`、`INITRD_PHYS=0xC0800000`、`PAGE_OFFSET=0x80000000`、`CONFIG_MACH_BOSS=y`、`CONFIG_CMDLINE=""`、`CONFIG_UBIFS_FS=y` | 【已证】内核编译期配置 gzip（MTIME=1452505821 → 2016-01-11 09:50:21 UTC） |
| 251 | `0xa59e4c..0xa5be5b` | 槽6（`0x756900..0xb43eac`） | 8,207 | 尾 CRC `0x742679e1`、ISIZE `0x862f` | **34,351 B**，SHA-256 `5c9fda99f53363f8098ff946e994705392dc1921a9693d1a5226a28e99571324`；同样含 `ZRELADDR=0xCD608000`、`MACH_BOSS=y`、`CONFIG_CMDLINE=""` | 【已证】同格式 IKCFG |
| 251 | `0x1bbcf00`、`0x2a84fd8` | 槽11 UBI（UBIFS 文件内） | — | — | 属 rootfs 普通文件数据，非启动链 | 【已证】排除 |

**槽2 澄清【已证】**：REF `0x1900..0x237a8` 与 251 `0x1900..0x23278` 首字节均为 `00 f3 9f e5`×8（ARM `ldr pc,[pc,#0x300]` 异常向量），**两版槽2 都无 `1f 8b 08`**；槽2 是 USB 下载／编程 ARM 程序（含 `0x1bb58 "Download 1 firmware programming file\r\n"`），不是 gzip BIOS。251 槽4（`0x36100..0x756104`）首字节 `28 f0 9f e5`×8，为**未压缩** BIOS 且长度 `0x720004`，与 REF 的 gzip BIOS 不同构建；末 4 B `ef be ad de`。

### 2.2 槽6 内核区：能确定的信息（【已证】字节／【条件】入口）

| 项目 | 偏移／原字 | 判定 |
|---|---|---|
| 起始 ARM 入口 `stext` | `0x7d5900: d3 f0 21 e3 10 9f 10 ee 3f 62 00 eb 05 a0 b0 e1 4e 62 00 0a`＝`msr cpsr_c,#0xd3`；`mrc p15,#0,sb,c0,c0,#0`；`bl 0x7ee20c` | 【已证】典型 ARM Linux 2.6.x `head.S stext`；`0x7ee20c` 解码为 `__lookup_processor_type`（`proc_info` 表步长 `0x34`，`and r4,r4,sb; teq r3,r4`）；槽6 `+0x10=0xcd608000` 与 `ZRELADDR` 相等 → **【条件】装入 VA `0xcd608000`，入口文件偏移 `0x7d5900`** |
| 页表／MMU 建立 | `0x7d5924: ldr sp,[pc,#8]` → `0x7d5934=0x800081a0`；`0x7d5938..0x7d595c` 清零 0x4000 B；`0x7d59d8=0xcd604000`；`0x7f0708` ATAG_CORE(5)+ATAG_MEM(16 MiB @`0xcd600000`)+ATAG_NONE | 【已证】静态模板／页表字；运行态输入 r2 来源**【未证】** |
| 版本串 | `0xad1f00 "Linux version 2.6.38.8 (root@ubuntu) (gcc version 4.7.3 (Sourcery CodeBench Lite 2013.05-24) ) #1 PREEMPT Mon Jan 11 01:54:32 PST 2016\n"`；251 `0xa52e70` 为 `(root@chicony-laptop) ... #2 PREEMPT Mon Aug 3 19:35:24 CST 2015` | 【已证】与 IKCFG 的 2016-01-11／2015-08-03 时间线及 `.modinfo vermagic=2.6.38.8 preempt mod_unload ARMv6` 一致 |
| 内建 cpio | `0x7ef714` 4×`070701`：`dev`、`dev/console`、`root`、`TRAILER!!!`，止 `0x7ef8f4` 全 00 | 【已证】最小 initramfs 骨架，无 `/init`；251 同构于 `0x770714` |
| 映像格式 | 全片 `01 6f 28 18`／`18 28 6f 01`（zImage）、`27 05 19 56`（uImage）、`d0 0d fe ed`／`fe ed d0 0d`（DTB）均 **0 命中**；首字节即可执行 ARM 指令 | 【已证】无标准头；**【条件】**为未压缩 ARM Linux `Image`（非 gzip 自解压 zImage），原因：`stext` 直接在 `ZRELADDR` 且 `0xad8ecc` 的 gzip 仅是 IKCFG 配置块 |

### 2.3 不能确定的部分（【未证】）

1. 槽6 内部 `.text`/`.rodata`/`.data`/`.bss` 精确分界与镜像尾 `0xbc4eac` 是否含对齐/填充（无节表、无标准映像头，只能靠逐段反汇编／符号表，离线无符号证据）。
2. 实机是否真按 `0xcd608000` 装入并跳转到 `0x7d5900`；`0x7d5a14 mov pc,r3`（`r3=sp`）的来源与跨段跳转边。
3. 运行期 ATAG 首地址、machine id、实际内存大小与 `ATAG_CMDLINE`（`0xadc98 "console=ttyS1 ubi.mtd=lnx root=ubi0:linux rootfstype=ubifs"` 只是静态字面量）；无有效 DTB。
4. 槽5 BOSS 如何把内核交给槽6、内核如何挂载 UBI 卷 0（`linux`）——需实机只读回读／同版符号化内核或源码。

---

## 3｜`0x0..0x2e21000` 全片覆盖审计（逐字节核算，无未解释空档）

### 3.1 REF 全片覆盖表（【已证】；合计精确等于 48,369,664 B）

| 区间（半开） | 字节数 | 归属 | 原字／校验证据 | 级别 |
|---|---:|---|---|---|
| `0x0000..0x002c` | 44 | 12×u32 起始头偏移表 A[i]（槽1/8=0） | `00000800 00000000 00001800 00023800 00036000 000ad000 007d5800 00bc5000 00000000 00bd7800 01247000 01660800` | 已证 |
| `0x002c..0x0080` | 84 | 保留全 00 | `00`×84 | 已证（占位） |
| `0x0080..0x00ac` | 44 | 12×u32 载荷末端表 B[i]（槽1/8=0） | `00001100 00000000 000237a8 000359a8 000ac9bb 007d5104 00bc4eac 00bd71a8 00000000 01246900 01660100 02e20900` | 已证 |
| `0x00ac..0x0100` | 84 | 保留 + 错位 256 缩放偏移副本 | `0xac=00`；`0xad..0xb0=09 e2 02 00`（`0x2e209 = B[11]>>8`）；其余全 00 | 已证字节／语义未证 |
| `0x0100..0x0800` | 1,792 | 总头（0x800 B 读取域尾部） | `0x100=bd 9f 21 33`（`0x33219fbd`）；非零仅 `0x100..0x205`、`0x224..0x2a4`（cmdline 128 B） | 部分已证 |
| `0x800..0x900` | 256 | 槽0 PRK 头 | `crc=0x7ecb3cac`, `L=0x800`, `magic=0xa324eb90`, `+0x10=0x0`；CRC 实算一致 | 已证 |
| `0x900..0x1100` | 2048 | 槽0 载荷 | `zlib.crc32 == 0x7ecb3cac`；末端 == B[0] | 已证（外层） |
| `0x1800..0x1900` | 256 | 槽2 PRK 头 | `crc=0xdbf61afc`, `L=0x21ea8`, `magic=0xa324eb90`, `+0x10=0xc0000000`；CRC 实算一致 | 已证 |
| `0x1900..0x237a8` | 138920 | 槽2 载荷 | `zlib.crc32 == 0xdbf61afc`；末端 == B[2] | 已证（外层） |
| `0x23800..0x23900` | 256 | 槽3 PRK 头 | `crc=0xed301718`, `L=0x120a8`, `magic=0xa324eb90`, `+0x10=0xc00a0000`；CRC 实算一致 | 已证 |
| `0x23900..0x359a8` | 73896 | 槽3 载荷 | `zlib.crc32 == 0xed301718`；末端 == B[3] | 已证（外层） |
| `0x36000..0x36100` | 256 | 槽4 PRK 头 | `crc=0x5ade13b4`, `L=0x768bb`, `magic=0xa324eb90`, `+0x10=0xc0100000`；CRC 实算一致 | 已证 |
| `0x36100..0xac9bb` | 485563 | 槽4 载荷 | `zlib.crc32 == 0x5ade13b4`；末端 == B[4] | 已证（外层） |
| `0xad000..0xad100` | 256 | 槽5 PRK 头 | `crc=0x9bb04b82`, `L=0x728004`, `magic=0xa324eb90`, `+0x10=0xc0100000`；CRC 实算一致 | 已证 |
| `0xad100..0x7d5104` | 7503876 | 槽5 载荷 | `zlib.crc32 == 0x9bb04b82`；末端 == B[5] | 已证（外层） |
| `0x7d5800..0x7d5900` | 256 | 槽6 PRK 头 | `crc=0xe1f8ee8c`, `L=0x3ef5ac`, `magic=0xa324eb90`, `+0x10=0xcd608000`；CRC 实算一致 | 已证 |
| `0x7d5900..0xbc4eac` | 4126124 | 槽6 载荷 | `zlib.crc32 == 0xe1f8ee8c`；末端 == B[6] | 已证（外层） |
| `0xbc5000..0xbc5100` | 256 | 槽7 PRK 头 | `crc=0xed301718`, `L=0x120a8`, `magic=0xa324eb90`, `+0x10=0xc00a0000`；CRC 实算一致 | 已证 |
| `0xbc5100..0xbd71a8` | 73896 | 槽7 载荷 | `zlib.crc32 == 0xed301718`；末端 == B[7] | 已证（外层） |
| `0xbd7800..0xbd7900` | 256 | 槽9 PRK 头 | `crc=0xd27a573e`, `L=0x66f000`, `magic=0xa324eb90`, `+0x10=0x0`；CRC 实算一致 | 已证 |
| `0xbd7900..0x1246900` | 6746112 | 槽9 载荷 | `zlib.crc32 == 0xd27a573e`；末端 == B[9] | 已证（外层） |
| `0x1247000..0x1247100` | 256 | 槽10 PRK 头 | `crc=0x28b6b371`, `L=0x419000`, `magic=0xa324eb90`, `+0x10=0xc67fffb0`；CRC 实算一致 | 已证 |
| `0x1247100..0x1660100` | 4296704 | 槽10 载荷 | `zlib.crc32 == 0x28b6b371`；末端 == B[10] | 已证（外层） |
| `0x1660800..0x1660900` | 256 | 槽11 PRK 头 | `crc=0xdacd4464`, `L=0x17c0000`, `magic=0xa324eb90`, `+0x10=0x0`；CRC 实算一致 | 已证 |
| `0x1660900..0x2e20900` | 24903680 | 槽11 载荷 | `zlib.crc32 == 0xdacd4464`；末端 == B[11] | 已证（外层） |
| `0x1100..0x1800` | 1792 | 容器间空隙 | 全 00 | 已证 |
| `0x237a8..0x23800` | 88 | 容器间空隙 | 全 00 | 已证 |
| `0x359a8..0x36000` | 1624 | 容器间空隙 | 全 00 | 已证 |
| `0xac9bb..0xad000` | 1605 | 容器间空隙 | 全 00 | 已证 |
| `0x7d5104..0x7d5800` | 1788 | 容器间空隙 | 全 00 | 已证 |
| `0xbc4eac..0xbc5000` | 340 | 容器间空隙 | 全 00 | 已证 |
| `0xbd71a8..0xbd7800` | 1624 | 容器间空隙 | 全 00 | 已证 |
| `0x1246900..0x1247000` | 1792 | 容器间空隙 | 全 00 | 已证 |
| `0x1660100..0x1660800` | 1792 | 容器间空隙 | 全 00 | 已证 |
| `0x2e20900..0x2e21000` | 1792 | 尾填充 | 全 00 | 已证 |

**核算**：`44+84+44+84+1,792(=2,048) + 10×256(2,560) + 48,350,819 + 12,445(9 处空隙) + 1,792(尾) = 48,369,664 = 0x2e21000`；区间按偏移排序后**首尾相接、0 重叠、0 未计字节**；9 处空隙与尾填充实测全 `0x00`（无 `0xFF`）。10/10 槽满足 `h+0x100+L==B[i]` 且 `zlib.crc32(payload)==u32(h)`。

### 3.2 251 对照版全片覆盖表（【已证】；合计精确等于 47,204,352 B）

| 区间（半开） | 字节数 | 归属 | 原字／校验证据 | 级别 |
|---|---:|---|---|---|
| `0x0000..0x00ac` | 172 | 12×u32 双目录表 + 保留 | A: `00000800 00000000 00001800 00023800 00000000 00036000 00756800 00000000 00000000 00b44000 0116a000 01583800`；B: `00001100 00000000 00023278 000359a8 00000000 00756104 00b43eac 00000000 00000000 01169900 01583100 02d03900` | 已证 |
| `0x00ac..0x0100` | 84 | 保留 + 双错位 256 缩放偏移 | `0xac=00`；`0xad..0xb0=39 d0 02 00`（`0x2d039 = B[11]>>8`）；`0xb1..0xb4=45 d0 02 00`（`0x2d045 = (0x2d04000+0x500)>>8`）；余全 00 | 已证字节／语义未证 |
| `0x0100..0x0800` | 1,792 | 总头 | `0x100=bd 9f 21 33`；非零仅 `0x100..0x205`、`0x224..0x2a4`（同 REF cmdline） | 部分已证 |
| `0x800..0x1100` | 2304 | 槽0 PRK 头 256 + 载荷 2048 | `crc=0xcec872c7`, `L=0x800`, `ver_date=0x07df0803`, CRC 实算一致 | 已证 |
| `0x1800..0x23278` | 137848 | 槽2 PRK 头 256 + 载荷 137592 | `crc=0x2ea5b2cd`, `L=0x21978`, `ver_date=0x07df0803`, CRC 实算一致 | 已证 |
| `0x23800..0x359a8` | 74152 | 槽3 PRK 头 256 + 载荷 73896 | `crc=0xed301718`, `L=0x120a8`, `ver_date=0x07df0803`, CRC 实算一致 | 已证 |
| `0x36000..0x756104` | 7471364 | 槽5 PRK 头 256 + 载荷 7471108 | `crc=0x93fbd84b`, `L=0x720004`, `ver_date=0x07df0803`, CRC 实算一致 | 已证 |
| `0x756800..0xb43eac` | 4118188 | 槽6 PRK 头 256 + 载荷 4117932 | `crc=0x0bbcaf73`, `L=0x3ed5ac`, `ver_date=0x07df0803`, CRC 实算一致 | 已证 |
| `0xb44000..0x1169900` | 6445312 | 槽9 PRK 头 256 + 载荷 6445056 | `crc=0x1fddcba9`, `L=0x625800`, `ver_date=0x07df0803`, CRC 实算一致 | 已证 |
| `0x116a000..0x1583100` | 4296960 | 槽10 PRK 头 256 + 载荷 4296704 | `crc=0x28b6b371`, `L=0x419000`, `ver_date=0x07df0803`, CRC 实算一致 | 已证 |
| `0x1583800..0x2d03900` | 24641792 | 槽11 PRK 头 256 + 载荷 24641536 | `crc=0xd50bc66a`, `L=0x1780000`, `ver_date=0x07df0803`, CRC 实算一致 | 已证 |
| `0x1100..0x1800` | 1792 | 容器间空隙 | 全 00 | 已证 |
| `0x23278..0x23800` | 1416 | 容器间空隙 | 全 00 | 已证 |
| `0x359a8..0x36000` | 1624 | 容器间空隙 | 全 00 | 已证 |
| `0x756104..0x756800` | 1788 | 容器间空隙 | 全 00 | 已证 |
| `0xb43eac..0xb44000` | 340 | 容器间空隙 | 全 00 | 已证 |
| `0x1169900..0x116a000` | 1792 | 容器间空隙 | 全 00 | 已证 |
| `0x1583100..0x1583800` | 1792 | 容器间空隙 | 全 00 | 已证 |
| `0x2d03900..0x2d04800` | 3840 | 尾区 | 非全零（见下） | 已证 |

**核算**：`172+84+1792 + 8×256(2,048) + 47,185,872 + 10,544(7 处空隙) + 3,840(尾区) = 47,204,352 = 0x2d04800`；同样 0 重叠、0 未计字节；8/8 PRK CRC32 全通过；7 处容器间空隙全 `0x00`。

**251 尾部新发现【已证字节／未证语义】**：`0x2d03900..0x2d04000` 为 1,792 B 全 `0x00`（与 REF 尾填充等长）；紧接 `0x2d04000..0x2d0401c` 为一个 **28 B 的 PRK 式记录**：`2e af b5 ef | 01 00 00 00 | 03 08 df 07 | 00 04 00 00 | 00 00 00 00 | 01 00 00 00 | 90 eb 24 a3`，即 `crc32=0xefb5af2e`、`ver_num=1`、`ver_date=0x7df0803`(2015-08-03)、`img_len=0x400`、`mem_addr=0`、`flag=1`、`magic=0xa324eb90`；其后 `0x2d0401c..0x2d0441c` 为 1,024 B 全 `0x00`，`zlib.crc32` 恰为 `0xefb5af2e`；`0x2d0441c..0x2d04800` 余 996 B 全 `0x00`。该记录**不在双目录表 A/B 中**，而 `0xb1..0xb4=0x2d045` 恰等于 `(0x2d04000+0x500)>>8`，疑似终止／校验标记（【未证】）。REF 无此尾部记录（尾 1,792 B 全 00），但 `0xad..0xb0 = 0x2e209 = B[11]>>8` 与 251 `0xad..0xb0=0x2d039=B[11]>>8` 同规则。

### 3.3 对既有报告的精确纠偏汇总

| 既有表述 | 本轮原字结论 |
|---|---|
| T4 §1.3：ROMFS 数据基 `0xbd9300`、末项越界进入 PRK #8 共 `0x1400 B` | **【已证纠正】**数据基 `0xbd7900`；末项 `0x1246100..0x1246300`，未越界；11/11 JPEG SOI 复核 |
| COMPARE-251 §3 C：「同步 `0x900` 起的副本」 | **【已证纠正】**`0x900` 为槽0 ARM 代码/参数（`cb 00 00 ea 61 37 6c 00...`），不是目录表副本；Bootloader `d94f2` 读取的是文件头 `0x0..0x800`（内含 `0x33219fbd`@`+0x100` 与 A/B 表 @`+0x0/+0x80`） |
| T8 §1.1／§1.3：`0x178..0x21c` 多处参数、`0x200..0x3fc` 64×u32 表 | **【已证精确化】**总头 `0x100..0x800` 非零字节仅 `0x100..0x205` 与 cmdline `0x224..0x2a4`；`0x206..0x223`、`0x2a4..0x800` 全 `0x00` |
| T8 §1.2：`0xad..0xb0`「1 B 错位副本，语义未证」 | **【已证量化】**`0xad..0xb0 = B[11] >> 8`（REF `0x2e209`、251 `0x2d039`）；251 另含 `0xb1..0xb4 = 0x2d045` |

---

## 4｜最终剩余盲区清单

| # | 区间（REF；251 另注） | 字节数 | 级别 | 已解释／未解释原因 | 闭合所需外部证据 |
|---:|---|---:|---|---|---|
| 1 | `0x00ac..0x0100` | 84 | 【已证字节／未证语义】 | `0xac=00`、`0xad..0xb0=B[11]>>8`、其余全 00；251 多 `0xb1..0xb4=0x2d045`。1 B 错位的 256 缩放偏移写法无旁证 | 同版打包器源码／升级头结构定义 |
| 2 | `0x0100..0x0800` 中 `0x104..0x205` | 258 | 【条件／部分未证】 | `0x100` 魔数与 T5/T6 校验契约已证；20×u32 容量表、`0x184..0x196` 六个 `1000`、若干 u8 标志的逐项语义未证 | 真实同版 OTA 包字段对照＋Bootloader 打包器定义 |
| 3 | 槽0 载荷 `0x000900..0x001100` | 2,048 | 【已证外层／未证语义】 | PRK CRC 通过、首字 `cb 00 00 ea`（ARM `b`）与若干 u32 参数表；逐字段用途未证 | 同版符号表／SDK 初始化源码 |
| 4 | 槽2 `0x001900..0x00237a8`；槽3/7 `0x0023900..0x00359a8` 与 `0x00bc5100..0x00bd71a8`（两份全同） | 139,688 + 74,152×2 | 【已证外层／未证内部】 | 槽2 为 ARM 向量＋USB 编程程序，槽3/7 以 `Ambarella\0a\0`、`0x37050`、`a7l` 起始（校准/默认数据）；内部代码与记录布局未逐项解码 | 分区 PTB／芯片启动 ROM 文档／符号化镜像 |
| 5 | 槽4 BIOS gzip `0x36100..0xac9bb` 解压后的 819,200 B | 819,200 | 【条件（装入）／未证内部】 | 已确认 Ambarella Persistent BIOS、向量池 `c01a99..`、2015 构建；内部 BIOS 命令/驱动/内存布局未解码 | BIOS 符号表／A5/A7 SDK BIOS 源码 |
| 6 | 槽5 `0x00ad100..0x007d5104` 除 T6 已反汇编的 `d9478..d9e18`（≈3.5 KB）外的绝大部分 | ≈7,534,000 | 【已证外层／未证内部】 | PRK CRC、规则 B 映射、升级主流程与 SDK fio 字符串已证；其余代码/字符串未逐条解码（含 `0x502a00` SDK 路径池、`0x7be650` 资源名池） | 完整反编译／符号表＋PTB 物理布局 |
| 7 | 槽6 `0x07d5900..0x00bc4eac` 内核主体 | 4,110,252 | 【条件（入口/版本）／未证内部】 | `stext`、`__lookup_processor_type`、2.6.38.8 banner、IKCFG、cpio、ATAG 模板已证；无 zImage/uImage/DTB 头，节界、运行期 ATAG/DTB/machine id、实机装入与 rootfs 挂载未证 | 符号化 vmlinux／同板只读启动日志与 ATAG 回读 |
| 8 | 槽10 `0x01247100..0x01660100` 三段子映像（子 CRC 全对）与段间填充 | 4,292,608 | 【已证外层／未证内部】 | 三段 `(off,len,crc)` 全复算相符；含 ROMFS 解析与 ambsh 字符串；三段各自的 DSP/UI/数据语义及首 2,048 B 混合表未解码 | SDK 组件说明／符号表 |
| 9 | 槽9 137 项文件内部数据（`0xbdc900..0x1246300` 内 6,547,943 B） | 6,547,943 | 【已证归属／未证内容】 | 每项名称/偏移/长度/0xFF 对齐已闭合；JPEG/PCM/AAC/AC3/TTF/ISP 校准表的内部字段语义未解码 | 摄像头 ISP 参数格式文档／解码器规格 |
| 10 | 槽11 `0x01660900..0x02e20900` 中未使用／非节点字节 | ⊂24,969,216 | 【已证树／部分未证】 | 190 PEB EC/VID、卷表、UBIFS 树与 405 文件均已 CRC 校验闭合；空白 LEB、节点间填充、卷1 `leb_cnt=13<19` 与 A 组 MST 5 数差 7,648 B 仍保留差异 | 实机只读 UBI/UBIFS attach 信息或原始 NAND 转储 |
| 11 | 251 尾部 `0x2d04000..0x2d04800`（含 28 B PRK 式记录） | 3,840 | 【已证字节／未证语义】 | 28 B 头＋1,024 B 零载荷 CRC 自洽，但未列入双目录表；REF 无此结构 | 同版打包器规则／真实 251 OTA 包对照 |
| 12 | 跨区间运行态断环（非文件字节空档，而是语义断环） | — | 【未证】 | 下载完成→重启→Bootloader 烧录交接、真实 PTB、芯片级装载器、`0xc0db*` 运行态全局槽初值、跨段控制流边 | 真实同版 OTA 包＋板上只读回读（PTB/重启标志/运行态内存） |

---

## 附｜只读复算要点（可逐字节回查）

- `len(REF)==0x2e21000`、`sha256(REF)==a83df5f9...268dad`；`len(251)==0x2d04800`、`sha256(251)==b41fb92b...a1374`。
- REF：`A[i]=u32(4*i)`、`B[i]=u32(0x80+4*i)`、`L=u32(A[i]+0xc)`、`zlib.crc32(REF[A[i]+0x100:A[i]+0x100+L])==u32(A[i])`、`A[i]+0x100+L==B[i]`（10/10）；251 同式 8/8。
- 槽9：`P=0xbd7900`、`u32(P)=137`、`u32(P+4)=0x66fc328a`；第 k 项 `e=P+0x800+128*k`、`name=REF[e:e+0x74].split(b'\0')[0]`、`off,len,tag=u32(e+0x74),u32(e+0x78),u32(e+0x7c)`；`tag==0x2387ab76`(137/137)；`REF[P+0xa800:].startswith(b'\xff\xd8\xff\xe0')`；`max(off+len)=0x66ea00`。
- gzip：`zlib.decompressobj(16+zlib.MAX_WBITS)` 于 `0x36100`、`0xad8ecc`（REF）与 `0xa59e4c`（251）；CRC32/ISIZE 与尾 8 B 全相符。
- 251 尾记录：`u32(0x2d04018)==0xa324eb90`、`u32(0x2d0400c)==0x400`、`zlib.crc32(251[0x2d0401c:0x2d0441c])==0xefb5af2e`、`u32(0xb1)==0x2d045`。
