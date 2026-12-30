# ROMFS 音频资源：离线数值解码、试听候选与验证边界

## 最终状态

只读原件 `analysis/j501_parts/A7LS-Firmware.bin`，重算 SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`。索引取自 `analysis/romfs_full/catalog-from-original.json`，每项用**物理绝对偏移**截取并按目录整段独立重算 SHA-256、复核原 16 字节；没有使用目录相对偏移作字节读取，也没有提取边界外的原始字节。仅写本音频目录，未运行/刷入固件或改动其余分支。

| 资源 | 离线结果 | 关键限制 |
|---|---|---|
| 26 个 `.pcm` | 解码为 raw signed 16-bit little-endian 样本。实测数据长度均偶。26 个静态 WAV 均经 FFmpeg 完整 PCM 解码并逐字节比较，26/26 通过。 | 单声道 WAV 是数值表示/试听假设，不是已验证的设备 PCM 配置。8／11／12 kHz 与无后缀 8 kHz 都是显式设定的试听采样率，未测量时钟。 |
| 6 个 `.ac3` | 对独立原件副本用 FFmpeg 原生 `ac3` 解码器及显式 raw AC3 解复用入口，6/6 输出 PCM。6 个 WAV 的 PCM 数据再次完整解码与初解结果逐字节相同。 | 6 项实际均由解码器报告为 48 kHz。`44k`、`32k` 文件名未成为其原生采样率。保留原声道与混排，不声称设备/I²S 路线或可闻效果。 |
| 6 个 `.aac` | 原生 AAC 解码能力已检查并实际调用；6 项均无可确认的解码 PCM。3 个 `1_*` 项和 3 个 `2_*` 项尝试边界分别记录。 | 不根据后缀或某位签称其为有效 AAC。未证实源音频“缺失”，只确认当前按原区间与所试入口未能可靠解码，未形成试听候选。 |

- [逐项台账 JSON](ledger.json) / [逐项 CSV](ledger.csv)：38 行，保存原偏移、起止排他地址、长度、SHA-256、源读取→解码器→状态/日志、解码器退出码、正式 WAV 与 PNG、声道与重混字段。`decoder_exit` 可包含严格 `-f null` 完整解码与另一次原始 PCM 比较的退出码；具体命令及结果分别在 PCM/编码测量 JSON。
- [原生解码器证据](tool-inventory.json)：已发现并调用本机 FFmpeg `7.1-essentials_build-www.gyan.dev`，不是 PATH 上的命令。完整二进制位于 `C:/Users/yp/.workbuddy/binaries/python/envs/default/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe`，SHA-256 `2ce797a0f88d7f067180338fb227f7b1928ea727bd9a4d7a1d022f7c52af71a3`。未下载、安装或改变共享工具。其 `-decoders` 明确含 `A....D aac`、`A....D ac3`、`A....D pcm_s16le`。未使用仅有少量解码器的 Playwright 构建；未调用 `ffplay` 或声卡/音频设备。早期 SDK 参数/路径集成失败不是原资源不支持的证据，已从重现脚本排除并重新运行正式验证。
- [PCM 测量](pcm_measurements.json)、[编码资源测量](encoded_measurements.json)、[原生日志](native_decode_log.txt)：用于逐项核对数值、源/解码输出哈希、实际声道及精确复现命令。脚本采用已验证绝对路径作为唯一程序参数，输入、输出与资源类型均为独立列表项，不嵌套调用另一 FFmpeg 程序名；运行不播放、不调用 shell、不修改原件。

## 26 个 S16LE PCM：样本数与正式验证

原始总量 **446,788 bytes**，按小端 `s16le` 得到 **223,394** 个完整样本（各文件长度均偶，无截断尾字节）。正式 WAV 共 **447,932 bytes**（26 × 44 字节 RIFF 包装 + 446,788 字节 PCM）；WAV 的 `data` 字段与截取源字节逐字节相同。原始 `min_s16`、`max_s16`、零样本数、不同数值个数、分位数和短连续段计数见测量 JSON。保留零值及满幅值，不按“疑似空音效”过滤样本。

| 名称 | 样本数 | 候选采样率 Hz | 观测有符号范围 |
|---|---:|---:|---:|
| 0-Error.pcm | 3001 | 8000* | -2678…2698 |
| 1-Operation.pcm | 240 | 8000* | -13109…9446 |
| 2-Focus.pcm | 2311 | 8000* | -2879…2875 |
| 3-Capture.pcm | 1772 | 8000* | -4966…5339 |
| 4-Record.pcm | 1894 | 8000* | -3804…4387 |
| 5-PowerOn.pcm | 48000 | 8000* | -4588…4597 |
| 6-PowerOff.pcm | 6586 | 8000* | -3468…3333 |
| SdError.pcm | 24000 | 8000* | -6318…5408 |
| poweron_12k.pcm | 22800 | 12000 | -18100…19601 |
| poweroff_12k.pcm | 14400 | 12000 | -18333…18253 |
| shutter_12k.pcm | 3088 | 12000 | -32768…32767 |
| short_shutter_12k.pcm | 543 | 12000 | -32768…32767 |
| optone_12k.pcm | 4650 | 12000 | -8343…8473 |
| error_12k.pcm | 6960 | 12000 | -5227…5210 |
| poweron_11k.pcm | 20948 | 11000 | -17677…19598 |
| poweroff_11k.pcm | 13230 | 11000 | -18275…18271 |
| shutter_11k.pcm | 2838 | 11000 | -32272…32767 |
| short_shutter_11k.pcm | 500 | 11000 | -31513…32767 |
| optone_11k.pcm | 4273 | 11000 | -8344…8479 |
| error_11k.pcm | 6395 | 11000 | -5133…5198 |
| poweron_8k.pcm | 15201 | 8000 | -17403…18631 |
| poweroff_8k.pcm | 9600 | 8000 | -18293…18742 |
| shutter_8k.pcm | 2060 | 8000 | -32768…32767 |
| short_shutter_8k.pcm | 362 | 8000 | -32768…32767 |
| optone_8k.pcm | 3101 | 8000 | -8340…8462 |
| error_8k.pcm | 4641 | 8000 | -5154…5249 |

*无采样率后缀：8000 Hz 只为 WAV 试听声明。带后缀项取文件名数字也是实验假设。此表为 s16le 数值读取，不声称已测得采样时钟、实际位深由芯片输出、真实声道配置、响度或具体声场。

**试听文件**：[PCM WAV 候选目录](wav_candidates/) 的 `*.raw-s16le-mono-candidate-*Hz.wav`，格式为 RIFF `PCM signed 16-bit LE, 1 channel`。每个实际声道数在原解析的 `wav` 字段及 `actual_wav_channels=1`。`channel_remix_or_downmix_performed=false`：按一个数值声道的假设作 mono-level 包装，不对未知原配置的声道作“未改混排”的断言。每个文件经 FFmpeg 完整解码到 null 并输出原始 PCM 字节，26 个退出码均为 0、26 个逐字节相等。对 PCM 的转换波形来自原 S16LE，不来自有损再编码。

**16 个 PNG 数值波形**：PCM 主图在 [waveforms](waveforms/)，每项 1 张，包含全段原始 signed 符号值、首 1500 样本放大以及标明为数值假设的偶/奇索引子序列；没有重采样为另一种采样率，没有将偶/奇索引直接标定为独立的物理 L/R 通道。图例与数据皆标 numeric/raw。数据对应及各图哈希在台账和 PCM 测量 JSON。

## 6 个 AC3：真实解码、原声道配置和两轮 PCM 对照

对每项原字节制作独立只读样本副本 `romfs_audio/<name>.bin`，指定 `-f ac3 -c:a ac3 -i …` 原生入口。FFmpeg 解复用日志报告 `Audio: ac3`，并实际输出到 WAV；不是由文件名或本地判断假定为 AC3。`native_demux_metadata` 保留日志。6 份 WAV 位于 [wav_candidates](wav_candidates/)，文件名为 `*.raw-decoded.wav`。返回各 0 的 `decoder_exit` 包含的是包装 WAV 后的严格 `-f null` 与 raw `s16le` PCM 再输出验证，**原文件解码的退出码 0 与日志在 `encoded_measurements.json` 的 `formats_attempted`**。

| 编码资源 | 原名后缀 / PCM 字节 | 实际 WAV 声道 / 布局 | 解码器采样率 Hz | 每项帧数 / 候选时长 | 重混或下混 | 包装 WAV 字节 |
|---|---:|---|---:|---:|---|---:|
| 2_48k.ac3 | 768 → 6,144 | 2 / stereo | 48000 | 1536 / 0.032 s | 否 | 6,222 |
| 2_44k.ac3 | 768 → 6,144 | 2 / stereo | 48000 | 1536 / 0.032 s | 否 | 6,222 |
| 2_32k.ac3 | 768 → 6,144 | 2 / stereo | 48000 | 1536 / 0.032 s | 否 | 6,222 |
| 6_48k.ac3 | 1,536 → 18,432 | 6 / 5.1(side) | 48000 | 1536 / 0.032 s | 否 | 18,534 |
| 6_44k.ac3 | 1,536 → 18,432 | 6 / 5.1(side) | 48000 | 1536 / 0.032 s | 否 | 18,534 |
| 6_32k.ac3 | 1,536 → 18,432 | 6 / 5.1(side) | 48000 | 1536 / 0.032 s | 否 | 18,534 |

**实际声道字段**：WAV `fmt` 为 PCM tag 1、`s16le`，48,000 Hz；4 B/帧(2 声道)或 12 B/帧(6 声道)。台账 `actual_wav_channels`、`actual_wav_channel_layout`、`channel_remix_or_downmix_performed=false`。解码 PCM 声道数与布局来自 FFmpeg 日志，`decoded_channels` 与 `native_demux_metadata` 对应实得 PCM（非设备输出）。`native_interleave_channel_descriptive_stats` 用**原始声道索引 0 开始**和样本中的帧相位 `i mod channels` 记录数值范围、零样本数、首/末非零帧。未按语言、设备接线、重要性映射声道或进行 downmix、补零、静音裁剪、增益或重采样。后验 FFmpeg 再次报告 stereo 与 `5.1(side)`，与原声道配置一致。

- 解码 PCM 共 **36,864 样本**（跨声道数值计数）；2 声道组 18,432 样本/6 声道组 18,432 样本；每组 3 项共输出 73,728 PCM 字节。来源总 6,912 B。解码器保留每项 1,536 帧，仅以 `0.032` 秒作为按原生 48 kHz 的数学时长，未声称听觉或设备排程。
- 多声道图全部按 `frame_channels[i::ch]` 提取，一图一行，明确 raw channel index；独立振幅缩放只为显示，无对音频文件增益或混音。`6_*.ac3` 的**原始声道 4** 在这 1,536 帧中为全零、声道 3 仍有少量非零值；没有删它，也未因此推断声道不存在。全图 [waveforms](waveforms/) 中 `*.native-decoded.png` 每个 AC3 一项。
- 6 个 WAV 的 `data` 与首次原 AC3 原生输出的 PCM 相等；第二轮解码除退出码 0、PCM 哈希吻合外，亦做**实际解码字节与 PCM 逐字节相等**检查，6/6 通过。保留 [完整验证日志](native_decode_log.txt) 和 [各 WAV 第二轮 null 解码日志](logs/)，日志中有 `-f null` 输出行、布局与目标大小，可重放核对。没有将“能解码 PCM”当作已经完成真实播放／扬声器或视频音轨与画面对齐的验证。

## 6 个 `.aac`：无试听候选，仅保留原生失败边界

样本总 **1,838 B**，独立只读副本 `romfs_audio/<name>.bin`。已确认解码器存在；原生 `-f aac -c:a aac -i <原始区间副本>` **6 项**在开始解码前返回 `3753488571`（Windows 无符号显示），日志为输入报 `End of file`。3 个 `1_*` 开头为 `01 48 20 06 …` 且尾字节各异 `70/50/C0`，非零字节位于前 6 位及尾字节；3 个 `2_*` 开头为 `21 10 05 00 a0 1b ff c0 …`，另有 `0x114..0x116` 附近字节，尾字节 `55/73/ff`。该细节及逐项非零位置/日志见测量 JSON，不据此推定源用途或假设“尾字节一定是另一帧”。

对前 3/7 个边界字节做有界前缀输入重复原生入口，仍未有可靠输出；针对通用 MPEG-4 AAC-LC 头部框架另做了**显式合成**诊断：用合成 8 字节 ADTS 包装并追加 3 个 `FF` 至声明边界，保留原 payload。合成文件放在 `romfs_audio/*.diagnostic-adts-wrap.bin`，不是恢复得到的源标准头，不属于待播放资源。解码器进入读帧后报保留位、频带/元素耗尽等错误，退出码 `3199971767`，无最终 PCM。此项证明“任意改名/加头”也无法可靠解释为 PCM；不排除任何外围调用者/其它未试的自定义封装。AAC 台账 `result_status=not reliably decoded`，`outputs=[]`，没有发布 `.aac` 解码 WAV、无损波形或 MP3。

## 复验

在仓库根目录，用指定的 Python（有 Pillow；允许 `ROMFS_FFMPEG` 显式指定经哈希核验的同一 FFmpeg 构建）运行：

```powershell
$env:ROMFS_PCM_MP3_PROBE = '0'
& 'C:/Users/yp/.dsh/dsh-runtimes/dsh-primary-runtime/dependencies/python/python.exe' -X utf8 'analysis/all_decode_assets/audio/decode_audio.py'
```

脚本重新读原片（先核对完整 SHA-256），仅写本音频目录；严格对每个 WAV 执行完整 PCM 解码和逐字节比较，6 AC3不通过即报错。正常的 AAC 失败有独立状态与边界记录，不被当作进程失败。脚本的源目录、解码器路径和输出目录均为明确显式范围。音频分析全程离线，未播完音频设备、未试刷固件；未把草稿工具集成错误当作产物结论。
