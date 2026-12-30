# J501/A7LS 第四轮窄查：照片完成信号有机器码，保存链未闭合

树 `tree-d4fd513fa82b318e`、分配 `camera-proof`。只读 [原片](../j501_parts/A7LS-Firmware.bin)（0x2e21000 字节，SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`），只写本目录。未运行、仿真、刷写固件或操作设备。

**结论：** 产品影像库里更具体的正面证据是真实的消息通知和接收控制流、带条件的日志调用，不只是完成字符串。**没有确认哪一个通知承载落盘 JPG 或哪条保存成功回调触发它们；没有闭合数据到 DMF/FAT 的写入，也没有把原生照片回放接到本机普通拍摄。** 本次不重推拍照入口、屏显方向、分辨率或用户可启动的改造方案。

## 1. 可重新定位的实证：通知不只是文字

所有地址均是**原片物理偏移**；以下是按文件内指令相对 PC 序解码，不把文件地址叫做板上 VA，也不计算真实 RAM 指针。汇编副本见 [有限窗口](CHECK.txt#L39-L148)，消息等长匹配的补充输出见 [复核末尾](CHECK.txt#L176-L230)。原片相同路径等名称可由八字节匹配反查；单独一次命中并不证明独立函数、有效运行时装载布局或已注册。

| 锚点 | 能确认的内容 | 重要限定 |
|---|---|---|
| `0x2e87e5`、`0x2e8819`，周边可连续解码的指令 | **`send JPEG_IMAGE_DATA_READY(mbx_id1)`** 与 **`(mbx_ext)`** 的发送诊断是相邻的保存表/字池；其前 `0x2e86d4..0x2e8724` 和 `0x2e86fc..0x2e872a` 可读为对两个句柄分别取 `ldrsh r0,[r7,r3]`、`cmp r0,#0`、`ble`，在正计数条件和 `bl 0x34208c` 的返回上选不同诊断（`movs r0,#0xa` 或 `movs r0,#1`），继而 `bl 0x334734`。这验证了**与两个命名对应的计数、带参调用和条件日志形态**，不是两次默认必定成功的发送，更不是两张照片已保存。 | 没有恢复 `0x34208c` 的契约、参数是图像字节还是控制状态、两者实际启用条件或是否调用同一照片实例。该名称在影像/会话语境，**不能因为它含 `IMAGE_DATA` 就当作 DMF、FAT 或文件写入调用**。 |
| `0x2e8c21` `send RJPEG_SESSION_COMPLETE`，`0x2e8c3c` `snd RJPEG_SESSION_COMPLETE`；`0x2e8c54` 另见 `send QV_RAW_IMAGE_DATA_READY msg` 等字样 | 前者处于实际影像状态/帧信息 Thumb 指令区引用的消息/日志上下文，同块见 `0x2e8c62..0x2e8c76` 对 `[sp,#0x4c]` 计数的比较、条件重复调用、移位/逻辑操作和写回，不是只看到某个孤立词。`0x2e8b52` 为分支至 `0x2e8e78` 的片段；`0x2e8c3c` 后的字面 bytes 不能直接按 Thumb 当成指令。 | 确定有明示 **RJPEG 会话完成** 的产品影像语境；**会话完成不等于编码器已结束写盘，更不等于最终 JPG 已对回放可见**。仅有局部代码图，没有证实对该完成接收之后的行为，也没有证明 J501 普通拍照会发出它；`QV_RAW_IMAGE_DATA_READY` 也不能据此与 JPEG/落盘混同。 |
| `0x23ecc0` 附近，`[FCL] : Rcv RJPEG_SESSION_COMPLETE state %d %d`；`0x23f0e0`、`[FCL] : Rcv JPEG_IMAGE_DATA_READY %d %d` | 与同块 `Pic %d is discarded`、`STM_CONCURRENT_PROC => STM_RAW2YUV` 等共同提供 FCL 端会话、JPEG、丢弃/流状态语境。另 `0x23ed00` 有 `ALL pic reached STM_FILE_FLUSH`，邻域亦见 `STM_FILE_FLUSH => STM_FLOCK` 与 `_NOTIFY_STORAGE_IO_ERROR`，不能用这些名字跳过普通 JPEG 消费者。 | 保留的是**接收诊断及其所处流图的上下文**，未从常量/名称推定具体接收时被调用的保存 API。`FILE_FLUSH` 是状态名，**不是文件系统 sync 或该次存储已提交的证据**。 |

上述三行只代表有限窗口的可理解代码与字符串对应，**并没有证明 `0x2e87e5` 的字样一定经由同一相对代码引数可达**。本轮不再拓展到全表或真实加载地址。

## 2. 同块的真实收件形态：回执状态确认，不是存储提交确认

- 在接收完成日志附近，`0x23ed98 cmp r0,#3; 0x23ed9a bne 0x23edba; 0x23ed9c adr r0,…; 0x23ed9e bl 0x24b5a0` 为真实条件分支和带参调用。随后 `0x23eda2 ldr r0,[sp,#0x2dc]`、`0x23eda4 mov r1,r6`、`0x23eda6 bl 0x237dc6`；返回后 `0x23edaa ldr r1,[sp,#0x2fc]`、`0x23edac movs r0,#1`、`0x23edb0 strb r0,[r1,#4]`，再只读 `0x23edb2` 的字池并调用 `0x343df6`。源见 [实际字节与 Thumb 窗口](CHECK.txt#L110-L148)。
- **证明边界：** 这个局部样本确实返回、把常量 1 写到某栈结构的 `+4` 并触发调用，但未证明该结构是保存对象，也没有证明修改的回执与普通快门/产品 UI 的成功提示相同。调用目标和入参只表示某些寄存器/状态已构造或传出（`0x237dc6` 的定义、ABI 与接收者均未核验）。这些 `bl` 是文件内相对解码的地址，不应当填入设备内存或刷改。

## 3. 普通记录、DCF 系统与原生回放各有代码级材料，但连接未闭合

- **产品库而非独立标识。** 同域可见 `mw_photo_recorder_init: allocate context fail`（`0x38c3b0`）、`mw_photo_create %d %x`（`0x38c434`），以及 `mw_photo_init`、`mw_photo_refer` 的错误上下文。`photo_recorder_mux.c` 在 `0x3e4247`，`plyrphoto_recorder_mux.c` 在 `0x3e4862`。`wp_photo` 名称族（广搜 `wp_photo[a-z0-9_]*`）和 `mmgr_still_raw` 窄字面均 **0 命中**；不把 `mw_photo_` 强行改名叫 `wp_photo_`，也不以未命中断言别处没有类似包装。证据是库/上下文，不是已选择的 J501 实现。
- **DCF 有专门的方法邻域，不只是一般的目录字符串。** `0x5257c0 mw_dmf_register`、`0x5257c3 mw_dmf_set_register`、`0x5257cc mw_dmf_create`、`0x5257de mw_dmf_get_id`、`0x5257f8 mw_dmf_get`，邻近 `0x525d16 dmf_dcf_pre_create_file`、`0x525d2e dmf_dcf_close_object`、`0x525d43 dmf_dcf_create_file`、`0x525d57 dmf_dcf_create_file_2`、`0x525d80 dmf_dcf_add_obj`、`0x525db4 dmf_dcf_get_tmp_file`、`0x525f2d dmf_dcf_sync_info`、`0x525f3f dmf_dcf_update_fsize`、`0x525f0b dmf_dcf_get_list_info`，最终可见 `0x526078 dmf_dcf_func`。这只是索引名池，尚非这些函数的实现或 DCF 写链，FAT/VFAT 内核支持仍是更外层背景。标定 `calib_dump_still_raw`（`0x1e1238`）与 `photo_dump_still_raw: app_dmf_pre_create_file fail`（`0x32d100`）不因字面中有 `app_dmf_pre_create_file` 就改叫已证产品保存；同区更可读的是 `photo_dump_still_raw[0] 0x%x %d*%d`、`WARNING! raw address[%d] = NULL`，邻接另有 `photo_dump_still_yuv` 同类错误/空 Y 地址上下文。它们支持定位为 raw/YUV 调试上下文；未从而钉死普通产品的卷或路径。
- **JPEG 图层旁证。** `0x152979d/0x15297c8` 分别有 `piv_jpg_img_setup_by_jpg_pic JPG_MAIN_PIC/THUMB_NAIL_PIC`；`0x15332b0` 有 `jpg_img_setup_by_jpg_pic format=%d, w=%d h=%d, pitch=%d`；`0x153336a`、`0x15333dd` 邻近有实际输出设置文本，其后见 `still_num_jpeg_sets_encoded()=%d`、`JPEG_BS_FIFO`、`rjpg_encode END`。这些字段/日志可支持**编码、帧缓冲和 FIFO**分工，不足以反向命名 `JPG_MAIN_PIC` 常量到 MJPEG 流，也不证明相应大小或文件产生。`0x1549e53/0x1549e8e/0x1549eca` 的 `still_postproc_pic_detach_and_free_main_buffer/thumb_buffer/scrn_buffer` 位于另一处理块，可以说明主图/缩略/屏用缓冲名额，不是磁盘缩略图文件名。
- **照片回放的真实上下文。** `0x3ebb28` 显示 `src/mw/player/photo_player/plyr_photo_demux.c`，同域 `0x3ebb90` 的 `fmt->open()`、`0x3ebbc0` 的 `exifdemux_func->process()`、末项 `exifdemux_func->close()` 是照片播放器复用容器处理的失败分支，与上表 JPEG 完成通路不同；仅证明材料和错误路径，**没有证明本机成功解码新 JPG、原生调用它或回看刚拍的图**。其他旁证：`0x3904b4 mw_postproc_register[PHOTO]: too many postproc functions`、`0x55f60f <Action>PHOTO_TO_MOBILE</Action><URI>/MISC/photo.jpg</URI>`、`0x28c38c MW_PLYR_EXEC_PLAY_PHOTO`。后两者是通信 XML 和回放命令名池的上下文，不证明下载、FS 挂载或某次回放派发。

本次仅做过上述名称、短邻域与有限窗口。**不将“未在可解码窗口遇到”说成整个固件没有写卡或没有回放；也未枚举每个程序段、函数或所有消息接收者。** 没有证实有保存成功回调、原生回放调用、实际 URL 下载落到本地 JPG、可用曝光/方向参数或能在设备上触发的完整用户流程。原先的标定/开发转储边界仍成立，不能作为普通拍照写卡的替代证明。

## 4. 如何复核及下一步边界

[CHECK.py](CHECK.py) 用原片只读与显式 Thumb 解码枚举了若干**按步长提出、在原片混合字池上未见完整验证的表布局假设**；[CHECK.txt](CHECK.txt#L4-L37) 只有符合某一假设的局部条目，不称它们是完整符号表或可调用表。窗口从数据起点试解会有看似指令的假阳性；本报告只使用可连续解码且与实际文字/相对字池上下文相符的片段。已报告全部 `RJPEG_SESSION_COMPLETE` 三处命中（`0x23ec90/0x2e8c21/0x2e8c3c`）和 `JPEG_IMAGE_DATA_READY` 三处（`0x23f0e8/0x2e87e5/0x2e8819`）；重复字符串不自动等于多个独立实现。

**对改造主线的落点：** 有可复核的会话/JPEG 完成实现线索，但仅此不足以把“拍完、通知、存卡、回看”串成可复用路线；也不足以称静态已证明设备拍不了卡。若后续要闭合，需要以现有有效加载布局为准，验证一个照片对象实际如何接到数据缓冲、编码器、DCF 文件创建/写/关闭以及原生回放输入，再考虑正常入口的受控只读验证。本轮无新脚本写卡、无实机测试、无固件补丁。
