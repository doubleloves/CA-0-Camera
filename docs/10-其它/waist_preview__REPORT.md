# J501/A7LS：已有预览、照片与显示通路｜静态阶段结论

对应共享任务 `tree-d4fd513fa82b318e` / `existing-camera`（尚未收到单独共享 task id，不自行新建）。工作对象 [原片](../../analysis/j501_parts/A7LS-Firmware.bin) SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`，仅原字节/静态反汇编。**仅写入 analysis/waist_preview；未运行、刷入、解码执行固件、调用设备、修改模式或生成补丁。地址均为文件物理偏移，非板上 VA。**

## 结论：要分成已有的 SDK/应用机制与未闭合的腰平功能

原片不是“没有任何取景打印”：它有 **拍照/录像预览参数和服务日志、LCD/VOUT 控件、YUV/JPEG/H.264 帧缓冲配置、光变/数字旋转字段、捕获到回放事件名**。但本条不把其中任何一项当作已证实 J501 打开实时屏、快门拍照或旋转屏幕的可用入口。最强的产品相关线索是：预览管线参数里有 `photo_preview_only` / `do_preview_only` / 屏显缓冲地址，照片处理另有面向 LCD 的日志和横向缩略图；同一片还有 `Take Photo` 状态名。尚无把“拍照模式→应用取样→当前屏幕收到连续帧→按键生成静帧→可查看或实用回放”串起来的控制边、活状态或屏显资料。由已有驱动及库的存在，不能证明出厂机目前的腰平取景或拍照交付。

## 1. 初步有效的链：YUV 帧→重采样/旋转候选→VOUT/LCD，同时看清哪些是通用打印

| 证据层 | 可复核内容 | 不能越过 |
|---|---|---|
| 拍照/录像的组合预览配置 | M `0x1732ec` 为 `video preview command`；`0x173300` 附近有 `preview_id/format/w/h/frame_rate/en/src_w/src_h/x_offset/y_offset`，`0x175c10` 附近有 `photo_preview_only`，`0x1826d0` 附近 `do_preview_only`，M `0x182400`/`0x1833a4` 的 `main_yuv_buf_base`、`0x182430`/`0x1833d4` 的 `screen_yuv_buf_base`、`0x182460`/`0x183404` 的 `thumb_yuv_buf_base`。 | **DSP 日志字段与指令链尚未连到单次调用的实际结构体/参数。** 另有 `0x2e83c4`、`0x2e84e8`、`0x2e8528` 的 `YUV_IMAGE_DATA_READY` 及 `0x2e7efc` `MJPEG_DATA_READY`（[显示检索](words-display.txt)：编码模式/邮箱通知字面），支持帧/邮箱数据通路存在；这是现有图像/预览管线能力线索，不等同于特定 LCD 已接上或内容持续刷新。`%X/%d` 的存在亦不是已读到的默认分辨率、亮度或色深。 |
| LCD/VOUT 层 | M `0x16d22c` 起 `[ vout %d osd/video/mixer ctrl enable/disable ]`，`0x16f0b0` 的 VOUT DSP data；`0x18d698` 的 `dsp_vout_video_setup`，`0x18e098` 的 `dsp_vout_display_setup`，字段 `vout_id`、`vout0_rotate/flip/win_offset_x/y/width/height` 在 `0x184aa0` 后。 | 明确为 VOUT、而非 JPEG 图标或 TFT 静态位图：有名字与字段，仍缺真实的命令实现/选定端口/写寄存器的参数。无法由这些字串断言现在机板屏亮起，也不能推断拍照会启用哪个端口。 |
| 横向照片输出 | M `0x15b2a26` 的 `POSTP_HANDLE_JPEG_LCD` 有 in/out 位置尺寸、pitch、YUV 输入与输出地址、显示范围、缩放；M `0x15b3566` `CapStillCompressJPEG screennail done, size=%d.`；M `0x15b37e9` 是视频 JPEG screennail 的邻近日志。 | 可称面向 LCD 的静态 JPEG 后处理与缩略图路径。并非已证明 J501 能跳转现有相册，也不证明能保存一张腰平照片。相邻函数只标可能不同，不从名字补默认屏坐标。 |
| 旋转与管线开关 | M `0x184aa0` 后有 `vout0_rotate/vout0_flip/vout1_rotate/vout1_flip` 打印；`0x1843f8` `rotation`、`0x1857b4/1858b0` 的 scene rotation、`0x18bc18` `photo_preview_only`、`0x18d9d9` `vout_id`、`0x17498c` `dsp video encode rotate` 和 `0x1749fc` `rotate`、`0x18d764` `rotate`、`0x18224c` `preview_A_rotate`、`0x18227c` `preview_B_rotate`、`0x182404` 的 `preview_A_rotate`、`0x182434` 的 `preview_B_rotate`（见 [检索片段](words-initial.txt) 与 [显示检索](words-display.txt)）。 | **候选字段在不同功能块，不是同一参数的互为别名；只有日志读出，没证明哪块是实时取景、哪个值可用、是否字节序或镜像联动。** 不能硬改其中的十进制 `0/90/180/270` 作为一条已证显示旋转开关。 |
| 视频播放线索 | M `0x1847d4` 附近有 `h264 trickplay command`；`0x1851b4` 为 `h264 trickplay command`，`0x1851d4` 为 `h264 decode stop command`；不能以别处字池的匹配当作 `0x1851b4` 的绝对字节命中。`h264 decode setup/trickplay` 能说明库含解码/特殊播放诊断，但不证明码流在只录或抓流时可直接并行显示。 | 照片回放候选见下节，与 H264/MP4 回放需分开。 |

### 真正算证实的是数据/指令局部，不由功能名替代

- 本次 Capstone **[D]**：M `0x2db5a2` 的 `bl 0x2d8f64` 后接 `bl 0x12c70a`，以及 `0x2db5ca` 同一模式接 `bl 0x12c7c2`。两条是已定位的配置包装，不叫预览器或快门。`0x12c70a` 对应的 `VOICE_RECORDING` 语义沿用[现有记录](<../STATIC-FURTHER-EVIDENCE.md#L8>)；不要从这两条弱相关配置函数跨跳至取景。
- 本次 **[D]** 核实 M `0x131716..0x131762` 的可读字串块内有以下有意义的诊断字面：`REC_CAR_VIDEO_SHUTTER_SOUND: ... rec_next_mode = REC_CAP_MODE_CAPTURE` 在 `0x52dcb8`、`REC_CAP_MODE_VF` 在 `0x52dd08`；`[rec_car_video_func] Received REC_CAR_VIDEO_DO_PREVIEW_IDLE` 在 `0x52dec8`、`[rec_car_video] Received HMSG_NEW_MW_STATE_PREVIEW` 在 `0x511210`、`rec_cap_state == REC_CAP_STATE_PREVIEW` 在 `0x5117ee`、`rec_car_video_button_shutter WARNING_CARD_FULL` 在 `0x198a38`。有字面关联的是行车录像子状态/计费提示，不等价于“拍照键”已有实现。`0x1318ec` 的 `[Dev test] Rotate mode index` 确有对应字池，在 `0x13190c` 后是 `0xc05cd10c/0xc0dfbc78...` 等指针，不是用来命名 `0x1318ec` 处一个已证测试函数的证明。

## 2. 真正有参数、可尝试比较的静态接口线索，不是已证可调用开关

- **测试命令字确实有参数名和数字选项**：M `0x51375c` / `0x5137b0` 是 `t app test vin_rotate <mode>`，选项 `0/90/180/270/flip_h/flip_v`，后者另有 `flip_hv`；同区 `0x51380c` `t app test vout_switch <mode>`：`left/right/pip`；`0x51453c` `t vout lcd shutdown/config_dev [mode]/flip [rev]`，`0x5144cc` 邻接 gamma/clk/set_clk/lcd。**这些是原片中的 shell 测试帮助或诊断名，无证明 J501 现有串口/按钮入口、解析分派或当前硬件可用性。不能把它们当已授权运行命令，不向设备发送。**
- **拍照/录像真实共享库有带参数的功能名**：`set_video_preview API`（`0x33f790`）、`set_preview_pip API`（`0x33f9ac`）、`start_photo_capture`（`0x33ab6c`）、`setup_photo_preview`（`0x33a9e8`）、`set_vid_enc_rotate API`（`0x33bab8`）。这些强于孤立 H.264 字，但属于 SDK/中间件诊断层。`No support ... for this chip` 是库中的一个条件分支，不能用来声称 J501 一定启用或一定禁用此能力，亦不能提供外部可调参数。
- **旋转字段与模式表**：M `0x1843f8` 的 `rotation` 是通用名字，它和 `scene[%d].rotation`、`vout0_rotate` 各自在日志读取到；`0x1857b4`、`0x185cec`、`0x186204` 等相邻字符串表明配置场景中有字段候选，但原始全局结构根、活实例、下标和对应 `param_*` 未厘清。不能仅凭 `flip_h`/`180` 等串得出实际显示方向。
- **诊断字常可迁移，但也掺在真代码字池里**：M `0x1940c4` 的 `%s jpeg encode setup command`、`0x19498c` 的 `%s dsp video encode rotate`、`0x194fe0` 的 `s_vout_start_0_reg`、`0x1951b0` 等 VOUT 字段，周围有大片字串，部分仍须通过具体 `LDR PC` 与写入目标才可算实码；不能把整片高段每条线性 Capstone 命中当实现。

## 3. 实查调用边：传感器之后的输出、旋转与获取静帧尚未闭合

### Lead 指定检查：`photo_preview`、取景日志和照片服务不是自动等同相机可达

- **M `0x17228c` `photo_preview_max_vin_width` / `0x1722bc` `...height` / `0x17225c` `tv_dram_preview_support` / `0x17222c` `dual_lcd_rotation_support`**：都是原片固定位置、`DSP_LOG` 型配置诊断名称。字面存在和精确引用并存不显示调用输入实际值。`0x1722e0` 的 `%s video preview command` 可确有格式化上下文，但这次不把其所在打印路径当作相机模式开关。
- **M `0x15150f0` 所在邻近 `photo_preview_to_capture` / `photo_preview...`**：从原字节提取，含 `photo_preview_to_capture` 字样；位置靠近图像任务状态诊断，不是已定位的结构体成员或 ARM 入口。M `0x15110ba` 邻近 `...supported...` 与 `...photo_preview...` 的文字，邻近有曝光/统计打印；该片作为通用库诊断处理，不能当成一个板上调用成功。
- **M `0x2ec8b8` 原字面 `=============== photo live view ==================`**；同一字串邻域实际有 `screen_width/height = %d`、`thumb_width/height = %d`、`plview_raw2yuv_cnt`、`plview_cap_cnt`、`still_cap_mode`、`plview_c2qv_cnt`、`plview_qv_raw_cnt`、`plview_idsp_batch_cmd_cnt`；原字 `0x2ec8ec` 的 `plview_raw2yuv_cnt` 在两处高段日志簇中也有匹配（`0x15053fa`、`0x1505a4a` 等），说明 PLVIEW 字样与 raw→YUV/快速视图是较强的库内标签关联。**原始静态扫描没有把这些引用的真实调用参数、可写地址、`PLVIEW_CAP` 与 J501 活动模式闭合**。因此用 `PLVIEW` 作研究索引，不用标记“已有J501屏取景”。
- **M `0x15a19c` 原字面 `2-CH can't support photo mode now.`**
- **M `0x1506a48` 原字节**在编码管理线程诊断附近读到 `ENC_MODE_PHOTO=%d RJPEG_MDOE=%d`（原拼写 `MDOE`），邻字有 `capture_thread_frame_work_2.c` 路径、PHOTO/VIDEO 线程及模式切换线索：归为 **Amba 编码线程照片/视频/RJPEG 模式诊断**。`MDOE` 拼写为原片字面，不当成函数；即使线程存在，本机默认模式与 RGB/LCD/VOUT 实际分配仍未闭合。，同一偏移周围还可读到 `SET_pressed/DOWN_pressed/...` 及键盘名池；这是一段通用测试/状态语境，不是当前 J501 双路照片模式的确证，也不是无此能力的硬件结论。测试/校准名如 `app_test_calib Rcv: ...PHOTO...` 亦不是出货用户实际触发。

### 有实义的字面仍要和实际可取到的相机/显示入口对齐

- **照片快门的命名层**：M `0x143eb8`、`0x143ee0`、`0x143f50` 是 `AMSG_CMD_TAKE_PHOTO` / `take photo done` / `re-send ...TAKE_PHOTO`；M `0x133808` 起是接收 `HMSG_PHOTO_EXPOSURE_START`、`CAPTURE_START`、`CAPTURE_COMPLETE`、`QUICKVIEW_START` 等计时日志，M `0x133980` 附近 `YUVtoJPEG`。它们可以提供本固件中间层回执和流程的线索（曝光→抓帧→quickview/JPEG），**但没把状态值、真实事件ID 到这些字符串的分支、曝光结束触发拍照或屏幕回显闭合**；没有证据认定某个按键码选择相片模式。也不将 MSP 软件快门或 `M-shutter` 误写成已验证机械快门。
- **回放线索重点**：M `0x2e6eb6` 的 `reset screen_thumb_pic_counter`、`0x2e6f18` 的 `screen_thumbnail_num_pic`、`0x2e6fb4` 的 `thumbnail %d, screen %d, raw %d,`、`0x2e73e8` 的 `preview y addr`、`0x2e895c`/`0x2e89d0` 的 `send PREVIEW_A_DATA_READY(mbx_id1)`、`0x186fb8/0x186fdc` 的 `screennail_pic_base/limit` 与维度/letterbox 字段。结合 `PHOTO_QUICKVIEW_START`、`POSTP_HANDLE_JPEG_LCD`、`photo` 播放及显示诊断可归到“截图/快速查看与屏缩略图链路候选”。当前只下此层结论：**不能把屏幕缩略图自动当作照片回放，更不能从 `screen_thumbnail` / `PREVIEW_A` 直接假定内存地址为某台机器的回放缓存或得到拍完照自动上屏的参数**。图像显示/解码库证据可以成为上机缺口第一步。
- **Lead 补充的 viewfinder 定位**：M `0x2f84e4` 的 `[DemoLib - Record] <app_rec_exec_viewfinder> start` 和 `0x5109d8` 的 `app_boss_util_apply_viewfinder_setting` 属应用/演示库诊断定位。后者可作设置应用研究搜索，前者可作调用路径研究搜索；无板级执行、动作入口、成功返回或屏现场证据。不得把打印归类为已验证执行。
- **显示参数与调试专项**：M `0x3f1a38` 起 `DISP: vout->w/h/offx/offy/fps/fmt/enable/state` 及 `0x3f1e34` 的 `preview_addr`、`0x3f22c0` 的 `preview_addr / pitch / height`、`0x3f22ec` 的 `preview_addr_uv` 可作为 LCD 设备字段研究线索；M `0x5139cd` `t app test osd_bmp <chan>` 是屏幕 bitmap/通道调试素材入口字样，测试手段未证。`0x13836c` 的 `Preview freeze: %s %dx%d`、`0x138394` `Preview pan` 是工具动作候选，未确认与当前屏上平移/静止生效。B 中 `vout/dvout_drv.c` 仅路径，沿用原样佐证限制。
- **直接调用边的边界**：本次在已定位的 Thumb 小片 M `0x15a278/0x15a294` 看到从对象 `[r0+0x20]` 保存函数指针后 `blx r4`；`0x1342f8..0x134316` 有实际 `bl 0x127734`、条件 `bl 0x334cbc` 和局部状态写入，另有 `0x1343e0` 再次调用判定后 `0x1343f8/0x13441c` 经 `bl 0x2855a2/0x28582a` 的参数调用（`r0=2,r1=0x0e` 等）。**这些可证明若干真正间接调用和事件提交机制存在，未证明回调对象槽的身份、实际事件号、以及分支最终启动哪种拍摄/显示动作。** 保留代码片段而不从邻字补函数名。参见 [本次导出的原生片段](plain-literals.txt)。仅对区间内能连续解出的指令取证；字串和数据不被当代码，解析失败前后的未取到字节也不作否定性结论。

## 4. 关于 H.264 / JPEG / YUV 长亮画面、拍照实现与上机前缺的观测

- 已有[媒体层报告](../modules_media/report.md#3.1)指出 H.264/JPEG 命令与日志上下文；本次同一原片真正给出 DSP `VIDEO_PREVIEW_SETUP`、`VOUT_VIDEO_SETUP`、`VOUT_DISPLAY_SETUP`、`VOUT_GAMMA_SETUP`、`YUV422_CAPTURE`、`H264_ENCODE_REAL_TIME_PARAM_SETUP`、`YUV422`/`YUV422 capture command`、`STILL_YUV2JPG`。显示通路应沿 **raw/传感器→YUV（含照片专用预览选项）→VOUT 配置→LCD/OSD** 分查，编码供文件存储是旁路；未证明 H264 解码成 RGB 再送 LCD、用 MJPEG 作长亮取景或 JPEG 文件作实时驱动。
- **未找到/未证**：J501 这块机板实装的 LCD 具体型号、供电/背光引脚、当前显示端口和 timing、ISP 输出分辨率/帧率、真实活动旋转值和取景帧缓冲。ROMFS 私有 bitmaps、`strings.bin`、JPEG 启动图、已有 BIOS LCD API 名都不能作为实际当前取景帧或改大小/取景模式已生效证据。JPEG/AVC/YUV 输出编码与显示呈像不是同一函数，不可互换。
- **上机后按序要证**：首先取得仅观测性质的真实模式/画面，分辨是否有连续预览而非只拍了一个状态；其次是实际 LCD 接入/分辨率/旋转目标与可用用户输入；最后再证明照片能保存并既从屏幕显示又可按正常方法取回，观察断电恢复和设置持久化。这些是未来事项，不是本次执行计划。没有现成可外传的 `photo_preview_only`、`vout_rotate`、`t ...vin_rotate` 映射，也没有注册表/事件 ID 到用户屏显/拍照的闭环。不得在当前阶段用字面的相邻值拼成参数修改或刷机指令。

## 证据入口与审计

- [原片与验证脚本](verify_preview.py)：重算原片 SHA、检查原字节定位、Thumb 真实入口局部指令；给出[验证记录](verified-check-output.txt)、[短窗口原字节哈希](verified-evidence.json)。该脚本若在交互式 Python 通过标准输入运行，须以 `exec(open(...).read())` 读取，命令行 `-` 会进入 REPL 而不自动运行该文件。
- [显示/取景静态检索（完整文本串）](words-display.txt)、[预览/照片/旋转静态检索](words-initial.txt)；这两份是定位文本的初筛，**不是功能表**。由原始字符串的异常拆分/长片段只用作可能遗漏的线索。
- [局部编码的静态指令](plain-literals.txt)、[局部实调及字池](photo-actual.txt)、[回放/静态输出字符串对应位置](xref-exact.txt)；另有“无效/过短试读”是工具对数据区误解码或未对齐的探索草稿，已由本报告及验证脚本排除，不作为实现证据。部分只读文本探查未能输出而留下空文件；仅 `verify_preview.py` 留存的字节/哈希和定位可作最终证据。
