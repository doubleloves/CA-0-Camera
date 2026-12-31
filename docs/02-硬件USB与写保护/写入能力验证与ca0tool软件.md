# 写入能力验证 & ca0tool 软件说明

> 2026-12-31 上午。前一轮刚打通写保护（见 `写保护问题-白话结案.md`），这一轮把“写入”彻底验证一遍，并写成了主机端命令行软件 `tools/ca0tool.py`。

## 1｜写入能力逐项验证（实机 block 896/897/898，全 FF 空闲块）

| 测试 | 用例 | 结果 |
|---|---|---|
| 单页写 | `wp9a`：擦 896 → 写 page0（2KB）→ 读回 0x800 → SR → 擦回 | ✅ 读回逐字一致，SR=0xE0，擦后 FF |
| 多页写 | `wp9b`：擦 896 → `prog(896, page=1, cnt=3)` → 读回 0x2000 | ✅ page0=FF，page1..3 全对 |
| 高层函数 | `wp9c`：`0xc0006030(buf, 0x1000, blk=897, cnt=1, 0, 0)` | ✅ 返回 0、读回正确（之前 WP 保护期返回 -6） |
| 整块写 | `ca0tool write 898 0 big.bin`（128KB / 64 页） | ✅ verify OK，1.58 秒 |
| 跨块写 | `writeimg 896 testimg.bin`（3 块 384KB，含坏块跳表） | ✅ 5.2 秒，mism=0 |
| 差分写 | `flashimg` 同镜像再跑一遍 | ✅ 3 块全部 `SAME, skip` |
| 整片备份 | `backup` 32 块 × 4.3MB（槽表取数法） | ✅ CRC 全过；与之前 dump 比对 31/32 块逐字节一致（差异仅 1 块 2 个单比特弱位） |
| 只读校验 | `verifyimg` | ✅ |

测完 896–899 均已擦回 FF，设备恢复保护态（SR=0x60）。

## 2｜这次摸清的关键约束（写代码必看）

1. **编程只能逐页 `cnt=1`**：`0xc0013f5c` 的 `count` 是把 `count*2KB` 当**一次 DMA** 发出去的；`cnt=64`（128KB）会出错。厂商自己的高层函数 `0xc0006030` 也是逐页 `cnt=1` 循环。我们的 payload 同样逐页调用。
2. **bulk 下载 `send` 的数据阶段是“一轮一传输”**：`cmd0(flag=2,dst) → 应答 → cmd1(crc) → 一次 bulk(≤8KB) → [长度是512整数倍时补 ZLP] → 应答`。一次传 128KB、或同一轮里分多次写都会 `Pipe error` 并卡死设备。大文件用多轮（每轮 8KB 独立走完）循环。
3. **不能在 payload 里直接读/写 flash 偏移地址**（如 `ldr r0,[0x07000000]`）：那不是内存映射，会触发数据异常卡死设备；读 flash 必须走 `0xc0014c84`。
4. **D-cache 一致性**：payload 里 `0xc0014c84` 把数据读进 DDR 缓冲是 CPU 写入（在 D-cache 里），主机经 usbdl 直接读 DDR 看不到，需要先 `0xc0000744(buf,len)`（clean_d_cache）刷回 DDR。同理主机写入 DDR 的数据给 payload 用 DMA 读时，要保证该地址没有被 cache 的旧行覆盖（`ca0tool` 把数据缓冲放在 `0xc0800000`，从没被 payload 碰过）。
5. **`0xc0014c84` 返回码 = 读到的字节数**（不是 0）；`0xc0013a88` / `0xc0013f5c` / `0xc0006030` 返回 0 成功、负值失败。
6. **一次进程只发一个 payload**，跑完显式 `dispose_resources + managed_close` 关句柄；否则 pyusb 退出时 finalizer 异常会把退出码弄成 1，极少数情况下还会让 USB 连接进入异常状态。
7. **`recv(15)` 备份要注意**：在设备已做大量操作后连续拉 16 块以上可能卡死（疑似 BLD 侧内存/状态问题）；重插电后先做备份、或分段做更稳。

## 3｜ca0tool.py 用法

位置：`tools/ca0tool.py`（依赖同目录 `usbdl_simple.py`、pyusb；设备需在 usbdl 4255:0001）。

```bash
cd tools
python -X utf8 -B ca0tool.py status                    # 读保护/解锁态 SR + AFSEL/MASK，结束恢复保护
python -X utf8 -B ca0tool.py protect on|off            # 手动切保护（完事记得 on）
python -X utf8 -B ca0tool.py erase 898                 # 擦块 + 确认首字 FF
python -X utf8 -B ca0tool.py read 0x7040000 2048 out.bin   # 按 0x2000 分块读 flash 到文件
python -X utf8 -B ca0tool.py write 898 0 data.bin      # 写 1 块内从 page 起的若干页 + 设备端读回比对
python -X utf8 -B ca0tool.py badblocks                 # 坏块表（调 0xc00057cc 扫 0..1023）
python -X utf8 -B ca0tool.py writeimg 896 img.bin      # 跨块顺序写（自动跳坏块，每块 128KB）
python -X utf8 -B ca0tool.py verifyimg 896 img.bin     # 只读比对
python -X utf8 -B ca0tool.py flashimg 896 img.bin      # 差分写：内容相同的块跳过不写
python -X utf8 -B ca0tool.py backup out/ca0 [start end] # 全片备份 32 块×4.3MB（槽表取数法）
```

### 载荷/内存约定（ca0tool 内部）

- payload 代码：`0xc0100000`；结果 OUT：`0xc0110000`（每命令 3~7 个 word）
- 页数据缓冲 BUF：`0xc0800000`（主机 bulk 写入，未进过 cache 的地址）
- 读回/比对缓冲 RB：`0xc010a000`（1 页）；坏块表：`0xc0102000`（1024 B）
- 槽表取数：`0xc0033d40 + 0x6c` = 槽 10 表项（临时改成 `块号/32`），`recv(15)` 返回 0x100 头 + 0x419000 数据

### 性能

- 16KB bulk 下载：0.03 s；整块 128KB 写 + 设备端逐页读回校验：1.58 s；3 块写 5.2 s
- 整片备份：约 19 s / 4.3MB 块（`recv` bulk 路径），32 块 ~10 分钟
- 主机 `mem_read` 逐字读约 1.8 ms/字（≈2 KB/s），只适合少量读，别用来搬大块

## 4｜本轮新增文件

`tools/ca0tool.py`；`tools/directusb/mk_payload_wp8/9.py`、`run_wp8/9.py`、`payload_wp9a/b/c.bin` 等实验脚本与 payload。
更细的实验流水账见同目录 `HANDOFF-USB.md` §7.12。
