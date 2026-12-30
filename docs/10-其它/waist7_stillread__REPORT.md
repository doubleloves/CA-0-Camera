# J501/A7LS 已拍到 JPG 的原生回放/读回：近期代码证据与缺口

树 `tree-d4fd513fa82b318e`、key `camera-proof`，worker `waist7-stillread`。**只读** [原片](../j501_parts/A7LS-Firmware.bin)，SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`，48,369,664 B，仅写本目录。未运行/加载/仿真固件，未写卡或操作设备。下文 hex 均为**原始文件绝对偏移**，不是运行时 VA。于 lead 收尾指令后停止新分支。

## 结论与验收位

**已验证的是照片回放专用的软件层及其 JPEG 解码关联，并非“只能截帧、完全没有打开卡上文件的软件”的穷尽反证。** 本轮未恢复到“已识别卡上文件 X → 经具体文件接口把 X 的 JPEG 字节读入缓冲 → 解码成 YUV → 输出到显示”的单次闭环；也未把任何实际卡文件纳入已验证链。因此仍停在**仅具有截帧/处理图像通路证据、未证明可直接打开实际拍摄 JPG**，而不是证实设备一定不可回放。目标仍依据授权范围/既有离线材料，不代表我验证了任何重写固件或新的取证目标。不推取景或拍照新入口，不重复 MQ 主链，不将字名或孤立日志当作执行结果。

## 1. 从最近的候选向 JPEG 解码器追到的有界结果

先比较 [第四轮](../waist4_media/REPORT.md)、[第六轮输出](../waist6_output/REPORT.md)与[捕获报告](../waist_capture/REPORT.md)。前者显示记录器的 JPEG_IMAGE_DATA_READY、RJPEG 会话结束与普通回放是不同层；后者在 `0x1989xx` 取图的 `0x41` 调用仅证明结果通知，未见把 JPEG 字节写成卡文件；第四轮 `fmt->open()`/`exifdemux_func->process()` 指向照片播放器但具体功能体尚未定位。选择最靠近看卡文件的原生回放支线，不把事件 verifier 的私有模式和产品 `MW_PLYR_JPEG_OPEN` 合并。

| 原片锚点 | 本轮可复核的正面证据 | 不能由此得到的结论 |
|---|---|---|
| `0x3ebb28` 源路径 `…/player/photo_player/plyr_photo_demux.c`；`0x3ebb90`、`0x3ebbc0`、`0x3ebbfc` 分别有 `plyr_photo_demux_handler(): fmt->open() fail.`、`exifdemux_func->process() fail.`、`exifdemux_func->close() fail.` | 同一照片播放器的解复用层含有打开、处理、关闭三阶段诊断，和第四轮有限代码材料相合；能作为下一层的定位词而非文件系统 API 名。 | 以下三阶段尚无本轮已恢复的成功候选函数与绑定实例，更没有具体调用到已写卡 JPG。失败文本不证明成功解码、其输入或分支执行。 |
| `0x3ecfa8` 源路径 `…/player/photo_player/plyr_photo_state.c`；附近 `0x3ecffc` `PLYR_PHOTO: Cannot wait photo decode...`、`0x3ed028` `PLYR_PHOTO: Cannot get decoded rescale info vout %d...`、`0x3eff0c` `PLYR_PHOTO: Cannot wait jdec idle...` | 专用照片播放器状态/等待代码语境同时出现 photo decode、独立 jdec 和解码重采样输出信息；比笼统出现“JPEG”更具体。 | 等待/重采样日志尚不是已验证的读回入口、实际执行、输出指针有效性或屏上显示；更不证明已完成本次卡文件解码。 |
| `0x3f077c` `PLYR_PHOTO: player is not is JPEG decode state` | 再次区分 player 状态与 JPEG decode 状态。 | 未定位它的完整函数、参数意义或成功状态分支；不能用未命中字面量引用断言该函数不存在。 |
| `0x53d52c`、`0x53d57c`、`0x53d5cc`、`0x53d61c`、`0x53d6b4`、`0x53d708` 分别有 `plyr_photo_open/rotate/zoom/zoom_fly/redecode/vout_changed(): Vout_enable[0] %x, Vout_enable[1] %x, no Vout, no decode.` | 命名不仅包括打开，还包括重解码与输出变化；都落在播放器输出条件检查语境。可定位重解码问题，而非只看一个 `open` 名。 | 六处日志仅为定名与链路边界；未恢复输出使能表达式的适用对象，无法由名称断言当前屏已开、解码回调已到屏。 |
| `0x33aef4`、`0x33af38`、`0x33af78`、`0x33afc4`、`0x33b49c` 有 `set_jpeg_decode_info API`、`start_jpeg_decode API`、`dsp jpeg_decode_freeze API`、`dsp jpeg_decode_abort API`、`stop_jpeg_decode API`；旁边同时有 `API at wrong time` 诊断。 | 证明还有 JPEG 解码/冻结/停止的低层语义，与上层 photo decode 等待方向相容。 | 这些字形不是函数地址/调用目标；没有解码任何具体调用者到这些 API 的 C 指令，不能将“API”名作已调用证明。 |
| `0x55d277`、`0x55d45b`、`0x55d49c`、`0x55df97` 等为命令字面 `JPEG_DECODE`、`JPEG_BITS_FIFO_UPDATE`、`JPEG_FREEZE`、`JPEG_DECODE_ABORT`。 | JPG/JEG 解码和码流 FIFO 的存在已有独立材料，可区分控制命令和最终显示。 | 尚未定位用户回放入口如何提交上述命令、卡文件字节如何流入 FIFO 或解码完成如何回传显示。 |

以上第一列按原片字节定向查询，能在同一原生照片播放器邻域复核相应真实字串；**未将本轮某条诊断的运行动态调用成立、缓冲范围或 API 名升级成已经完成的图像输出。** 高段 DSP/ucode 文本不作为可执行 ARM 指令；不认为整个片上解码体系只有截帧能力。

## 2. 两条候选边界与下一步（未执行）

- **读回侧：** 从照片解复用 `fmt->open()`、EXIF `process()` 的 caller/实体开始，定位该摄影回放对象的文件读取回调和传参，再追 JPEG 字节缓冲/大小进入解码与 FIFO。被核验的位置需同时具有正确代码视图、实参/成员偏移和初始化绑定；还需要成功状态及“实际目标文件”的身份证据。目前没有这一组证据，不能写死某文件接口或某处 RAM 镜像名为本机照片读回。
- **记录和缓存侧：** 前轮已到内存图片池、帧/格式与 RJPEG 通知边界；本轮未把“照片记录器已有回调”直接并入获取卡文件的显示链。仍缺真实 JPEG 缓冲的取得、回调至解码/回传显示的明确消费、相关对象实例和条件。本固件的这类语义线索不因此等于存在已证实可用的键盘/屏幕读回路线。

## 3. 方法论、反证边界与交接

- [探针](probe.py) 只读取原片，校验 SHA，使用现有 Capstone 做有限识码，输出都在 `analysis/waist7_stillread`。有效解码的 Thumb 邻域如 [解码状态上下文](disasm/state_ctx.txt)：说明目录上下文与真正的 `bl` 目标必须分开；ARM 调用目标不能按 Thumb 截字再解码，且 ARM `pc` 是当前指令 +8。调查中一个 ARM 等待日志未定位到有效引用/函数边界，**不以该失败窗口形成行为或缺失结论**。
- 对 `PLYR_PHOTO` 状态/诊断词的定向检索没有完整闭合调用图或有效符号绑定。字串不命中只能说明所查字面未发现，不能排除只有间接调用、地址重定位、另一位置字池或不同名称的读取实现；记录器 `mw_photo_*` 名称同理不是已认的当前函数。
- 将“原生回放有专用照片状态、打开与重解码语境及 JPEG 解码关联”与“设备已把指定卡文件实际读出并显示”严格分层。不据缺证断言设备没有此能力；不据称谓断言能直接打开拍摄文件或全部重写固件。交接的真实阻塞是有界代码追链未取得具体读文件到显示的调用闭环及运行实例；不是已验证的固件装载故障、硬件故障或实机回放失败。
- 没有改原片/其他产物目录，没有运行、加载、仿真或操作设备。后续若转入更广的系统恢复范围，上述证明边界不变；重写/恢复目标需另行取证，不由本轮结论隐含授权或可行性。
