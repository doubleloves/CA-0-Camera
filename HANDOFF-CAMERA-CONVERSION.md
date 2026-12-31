# 交接文档：J501 三键相机改造（2026-12-31 当前进度）

> 给下一个会话的接棒人/自己看。**先读本文件**；要细节再按 §4 去翻 `analysis/web_re/*.md` 和 `docs/`。
> 状态：**已具备读写 flash 能力 + 已实机改动若干处（开机不自动录像、开机画面/品牌文字换了）；按键/拍照/菜单/界面重做还没做。**

---

## 0｜一句话现状

- 设备开机：**不自动录像、停在取景**；开机画面换成了**透明底白色 OpenHarmony logo**（还在调“居中”），品牌文字换成白色 `CA-0 CAMERA`。
- **用户最新反馈（14:13）**：刚写入的“logo 右移 55px 居中补偿”**看起来没变化**（需要核对：写入块是否生效 / 画面是否真由 #231 决定 / 偏移算法），见 §5-1。
- 目标（用户已定）：把 J501 改成**三键相机**：键1=模式（短按照片↔视频、**长按进菜单**）、键2=滤镜、键3=快门（短按拍照/录像，**长按回放**）；**拍照+录像双模式**；**重做界面**；换镜头后**机内颜色矫正**；最终还想要 OpenHarmony 风格（只做外观，不换 OS——已解释不可行）。

---

## 1｜设备 / 工具链速查（怎么上机）

**设备**：360 行车记录仪 J501；Ambarella **A7LS**（ARMv6-compatible/ARM11，ARMv6）；NAND **Hynix H27U1G8F2B** 128MiB（2KB页/64页/1024块）；LCD 驱动 IC 固件里是 **ota5182a**（面板物理像素可能 480 级，待查；UI 画布是 640×480）。
**进 BootROM**：断电后**按住按键插 USB** → Windows 枚举 `USB\VID_4255&PID_0008`（设备仍能读，PnP 看不到时让用户重插）。

**进 usbdl（每次操作前）**（在 `D:/360行车记录仪/analysis/unattended/directusb/`）：
```bash
python -X utf8 -B a7l_ddr_init.py init
python -X utf8 -B bld_run.py --patch-usb-irq --patch-mode --patch-gate --load-hal --watch 15
# 出现 "4255 device appeared!" 即 usbdl(4255:0001) 就绪
```
**读写工具 `ca0tool.py`**（副本在 `analysis/unattended/directusb/` 与 `CA-0-Camera/tools/`）：
```bash
python -X utf8 -B ca0tool.py status            # 保护/解锁态 SR + AFSEL/MASK（测完自动恢复保护）
python -X utf8 -B ca0tool.py badblocks         # 坏块表（本机: [36,459,683,804,807]）
python -X utf8 -B ca0tool.py flashimg <blk> <block_image_128k.bin>   # 差分写一块（内容相同则 skip）
python -X utf8 -B ca0tool.py verifyimg <blk> <block_image_128k.bin>  # 只读比对
python -X utf8 -B ca0tool.py read <off> <len> <file>  # 读 flash（主机逐字，慢，仅小块）
python -X utf8 -B ca0tool.py backup <prefix> [start end]  # 槽表取数法整片备份 32×4.3MB
```
**坑（都踩过）**：
- 写 flash 会**自动释放写保护**（`0xc00008cc(0x27)` pin39→复用功能，`FLASH_CTR` bit9=0）并恢复保护（`0xc0000a8c`+`0xc0000c1c`）；不要手改 GPIO39。
- **USB 偶发抽风**：`Entity not found` / `Access denied` / `flashimg 无输出` / verify 偶发 FAIL → **重试**（脚本里写循环重试 3~5 次，成功判据看输出 `OK`）；仍不行就**请用户重插 BootROM**。有一次 block1 写失败就是不重试导致的。
- payload 只能读 DDR（别直接 `ldr 0x07000000`），读 flash 必须走 `0xc0014c84`；写完 cache 要 `0xc0000744` 刷回。
- `flashimg/verifyimg` 的 block 号 == 设备逻辑 flash 的 0x20000 偏移块号（147 起也验证过一致，映射 OK）。

---

## 2｜当前 flash 上已改了什么（对照 `D:/360行车记录仪/backup_20261231/` 原厂备份）

| 块 | 改动 | 说明 |
|---|---|---|
| **block 25** | `DF:0x3394d2` 由 `f0 b5 00 24` → **`00 20 70 47`**（`movs r0,#0; bx lr`） | 禁用 `rec_car_video_auto_record`（上电自动录像）→ **实测生效**：开机停在取景不录像 |
| **block 1** | PTB 表 CRC：槽5（偏移 0x2008c）= `63457431`；槽9（偏移 0x200fc）= `912c4862` | 原值 `0cd584c0` / `f7c6d3b6`；开机不校验 CRC，但保持一致 |
| **blocks 147,163–168** | 槽9 ROMFS 内 `bitmaps.bin` 替换（文件总长不变，尾补 FF） | 替换 `#231` 开机画面（640×170，透明底白色 OpenHarmony logo，内容 **+55px 右移**）、`#1` 品牌文字（241×52 透明底白色 `CA-0 CAMERA`） |

- **待验证**：用户 14:13 反馈“貌似没变化” —— 可能①本次 +55 位移没生效（写是写了、校验也过了）；②splash 画面里显示的 logo 可能来自别的资源/缓存；③偏移量算错（应该再偏/方向反了？）。**排查第一步**：在 usbdl 下 `verifyimg 163/168` 已 OK、用 `read` 读 `bitmaps` 里 #231 的像素确认内容确实是 +55 版；再看照片是否旧版；若 flash 是新版但屏上没变，考虑开机画面实际由 **BIOS 阶段的 `logo.jpg`（720×480 Ambarella logo）/ 或 app 里另一条绘制路径**、或 #231 显示有缓存/位置逻辑要另行查。
- 恢复原厂：把 `backup_20261231/` 对应块用 `flashimg` 写回（block1 原 CRC 见上，block25 原字节 `f0 b5 00 24`，147–168 用原图块）。

---

## 3｜设计决策（用户已拍板，改代码/UI 要照这个来）

### 三键（物理位置：右侧自上而下 键1/键2/键3；实测现状：取景下键1=开菜单、键2/键3 无反应；菜单内键1=主页/返回、键2=选择、键3=确认）
| 场景 | 键1（模式） | 键2（滤镜） | 键3（快门） |
|---|---|---|---|
| **取景** | 短按：**照片↔视频**；**长按：进菜单** | 短按：**滤镜下一个**（长按：上一个） | 短按：**拍照**/视频启停；**长按：回放** |
| **回放** | **上一项** | **下一项** | **播放/暂停**（照片=信息）；长按 **退出回放** |
| **菜单** | 返回/主页 | 移动选择 | 确认/进入 |

### 菜单规划（`CA-0-Camera/docs/05-功能与交互研究/菜单与按键规划.md`）
- 主菜单 = 回放 / 拍摄设置 / 系统设置
- 拍摄设置：拍摄模式、照片分辨率、照片画质、视频分辨率、滤镜（DE 6 项：Off/Art/Sepia/Negative/Black-White/Vivid）、自拍定时、连拍/多拍
- 系统设置（原菜单已有，保留）：格式化TF卡、时间/日期、自动关屏幕、录音、WiFi、安全连接校验、恢复出厂设置、关于本机
- **RAW 输出：第一版不做**（strings 里无 RAW/DNG 字样）
- 界面设计稿：`CA-0-Camera/webui/camera.html`（4:3 640×480、右侧三键列、FOV 设计稿；**仅设计参考，不打算走设备 WiFi/网页**）

### 其它
- 开机画面：透明底 + 白色 logo（用户要求“白字黑底/不要彩色底”）；曾用彩色渐变底被否。
- 用户明确**不用**行车记录仪的 WiFi/Web 来做界面。

---

## 4｜资料索引

**关键报告（`D:/360行车记录仪/analysis/web_re/`）**
- `UI-LOGIC-REPORT.md`：主程序定位（槽5 DF 0x280000..0xa20000，VA=0xc0100000+(DF-0x280000)）、autorec 函数 DF:0x3394d2 / 调用点 0x33d0c4 / 状态机 `REC_CAR_VIDEO_EXEC_NEXT_STAGE`、拍照消息 `AMSG_CMD_TAKE_PHOTO=0xf0010348` 等
- `KEYS-REPORT.md` + `KEYS-REPORT2.md`：三键链（GPIO 0x2c/0x0d/0x0c → key_id 0x4a/0x4b/0x4c → App Button Manager 任务 DF:0x3091f8 查 RAM 20B 键表 → 发 **0xd8010000|key**（按）/ **0xd8010800|key**（松）→ handler.c 0x3047e0..0x3048b6 分发 / 0x305f40=`0xd801004a` handler / 0xd801004b,4c 有“改写吞键”）；菜单核心 0x32c33c/0x32c96c 等；菜单项是烘焙中文磁贴 #41–#54；**滤镜无入口**；长按模板 DF:0x309db4（0x4a 专门逻辑：按住>25采样→0xf0000014；2次松开→0xf0000013）。**结论里含“第一版三键改法”建议与风险**
- `BITMAPS-REPORT.md` + `bitmaps_inventory.json` + `bitmaps_png/`：`bitmaps.bin` 格式完全解开：16B 根头（`45 23 00 03`，N 在 +0xa；N=246），项表 @0x20 起 16B/项（off,len,0,0），每项 16B 子头（`0x1001`=单帧 / `0x1005`=多帧动画，w,h,type=3,0,payload_len）+ RLE16（`u16 run_minus_1, u16 ARGB4444`，run≤128，Σ(run+1)=w*h）。**注意：实测像素不是简单 ARGB4444 小端——颜色字节序疑似需要 swap16（黑底 0xF000 显示成绿说明如此），所以做图尽量用 0x0000/0xFFFF 或实测标定**；#1 品牌文字、#231 开机画面、#236 动画容器等编号含义见报告 §6
- `STRINGS-REPORT.md` + `strings_dump.txt`：`strings.bin`（37,428B，829 条，纯 ASCII）；含 Self timer / Quality / Multi capture / Burst / Scene mode / `DE:` 6 个滤镜 / `Switch mode`/`Video mode`/`Photo mode` 等
- `INTEGRITY-REPORT.md`：**开机不校验槽 CRC**（仅 magic/ver/date/len/flag）；PTB 表在 block1（DF 0x20000 起，15×0x1c 项，crc=zlib.crc32(payload)，magic 0x8732dfe6）；槽5 有坏块导致重复块（源码 payload=DF[0x280000:0x7e0000]+DF[0x800000:0x9c6004]）；槽9 ROMFS 结构/回写规则；slot10 子映像 CRC
- `COLOR-REPORT.md`：颜色/校准链路（ROMFS `dec_cc_3D`、`A7L_CC_reg_1_1.bin`、20×`A5S_CC_3d_color_*`（0x4480=16B头+16³ u32 Q14.16+256×u16曲线）；消费代码在槽5 0x39d762/0x39d882/0x3e9b28 等；逐机标定在 NVD（WB/VIGNETTE/LENSTILT/CA/WARP）；传感器 ov4689；有 `t ia2 -cc` 等调试命令；换镜头后可用“24色卡→拟合 LUT→等长替换 ROMFS 表”路线）
- `D:/360行车记录仪/analysis/WAIST-LEVEL-CAMERA-PLAN.md`：早期“腰平相机”方向静态调研（拍照/预览候选，注意是**升级包布局**偏移，与设备 DF 不同）

**图片/生成脚本**：`web_re/out_splash_bw3.png`（当前开机画面源图，内容右移55px）、`out_brand_white.png`（品牌白字）、`bitmaps_new.bin`（当前重建结果）；补丁块 `D:/360行车记录仪/patch_ui_v1/blk{001,147..168}.bin` 与 `INFO.txt`；禁自动录像补丁 `D:/360行车记录仪/patch_auto_rec/`；整片备份 `D:/360行车记录仪/backup_20261231/ca0_00..31.bin`（32×4.3MB，逻辑视图；另 `analysis/unattended/directusb/nand_dumps/full_00..31.bin` 旧一份）
**CA-0-Camera 仓库**（GitHub: doubleloves/CA-0-Camera）：docs/、firmware/、tools/ca0tool.py、webui/camera.html；需求/菜单规划文档在 `docs/05-功能与交互研究/`（`需求-三键相机改造.md`、`菜单与按键规划.md`）

---

## 5｜待办（按优先级）

1. **核实并修正开机画面“居中”问题**
   - 先确认最新 +55 版本是否真在 flash（`ca0tool verifyimg 163` 等已 OK；`read` 抽查 #231 像素）；若 flash 新、屏没变，则查是不是开机画面不止 #231（还有 BIOS 用 `logo.jpg`），或 app 画 splash 的位置是另算的。
   - 若就是偏移没生效/方向反了：改 `out_splash_bw3` 的 x0 再重建（流程已跑熟）。
   - 另外照片里：字色偏粉（可能屏白点/拍照）、文字下方那条**粉色横线**是原厂 UI 自带（不在 #231 里），要处理得找 UI 代码。
2. **按 §3 改三键与功能（核心）**：参考 KEYS-REPORT2 给的第一版改法（在消息分发的 handler 处改/加 code cave；热路径注意别改坏；改后同步 PTB 槽5 CRC）。建议先做“键3 短按发拍照消息（0xf0010348 或 0x372af0 路径）→ 看 SD 卡有没有 JPG”验证拍照链路，再接回放/模式/滤镜。
3. **菜单与界面重做**：菜单项磁贴是 bitmaps.bin 烘焙中文图（#41–#54 等），要加“照片分辨率/画质/自拍定时/滤镜/视频分辨率”等新项需新画磁贴 + 改菜单代码；界面大改（右侧三键列 UI）工作量大，建议按“先按键功能 → 再菜单/界面”推进
4. **颜色矫正（换镜头）**：按 COLOR-REPORT 路线做 24 色卡标定→替换 ROMFS 3D LUT/CC 表
5. 其它：RAW 输出（第一版不做）、开机 logo 换 OpenHarmony 已完成、OTA 升级包/恢复出厂 等暂不动

---

## 6｜关键注意事项

- **先备份再动手**：`backup_20261231/` 是唯一整片备份，务必保留；每次改前记录改了哪些块。
- 槽5 有坏块映射特殊（见 INTEGRITY-REPORT）；改槽5 用我等同 `flashimg`（它内部走 BLD 的擦写函数）。
- 改 `bitmaps.bin`/`strings.bin` 若**变长**：文件表偏移要给后续所有文件后移、并在 0x800 对齐内（ROMFS 0x65b000 内，超了不好办），最简单是**补 FF 保持总长不变**（已用过）。
- `bitmaps.bin` 的 16-bit 色值字节序存疑（见上）；做新图标先小范围试验确认通道顺序，别一次画一堆。
- 用户偏好：先讨论/分析再动手；要大白话；每次改完最好让他正常开机确认。
