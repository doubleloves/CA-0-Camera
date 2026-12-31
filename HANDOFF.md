# HANDOFF · CA-0 Camera 交接文档

> 更新时间：2026-12-31 08:50（本地时间）
> 交接对象：接手这台 **360 J501 行车记录仪** 后续工作的自己/同事。
> 先读本文件；要白话理解这次解决的核心问题看 [`docs/02-硬件USB与写保护/写保护问题-白话结案.md`](docs/02-硬件USB与写保护/写保护问题-白话结案.md)；全部实验流水账在 [`docs/02-硬件USB与写保护/HANDOFF-USB.md`](docs/02-硬件USB与写保护/HANDOFF-USB.md)。

---

## 0｜一句话现状

**USB 通道通了、全片能读、写保护根因找到、NAND 擦/写已实测成功；主机端软件 `tools/ca0tool.py` 已完成并验证（status/write/read/erase/badblocks/writeimg/verifyimg/flashimg/backup）；还没做的是“真正改一版固件并刷回去开机验证”。**

- 设备：360 行车记录仪 J501，Ambarella A7LS（ARMv6），NAND = SK hynix **H27U1G8F2B**TR-BC 128 MiB（READID `AD F1 00 1D`，2 KB 页 × 64 页 × 1024 块）
- 板上固件：2015-11/12 版；参考样本 `A7LS-Firmware-688.bin`（48,369,664 B，sha256 `a83df5f9…7268dad`）；官方 251 包（2015-08）
- GitHub：**https://github.com/doubleloves/CA-0-Camera**（main 单提交；大镜像在 Releases → `firmware-v2`）

---

## 1｜这次（2026-12-30 深夜～12-31 凌晨）做成了什么

| 事项 | 状态 | 关键点 |
|---|---|---|
| BootROM(4255:0008) → a7l.bin → usbdl(4255:0001) | ✅ 一键脚本 | `a7l_ddr_init.py init` → `bld_run.py --patch-usb-irq --patch-mode --patch-gate --load-hal --watch 15` |
| usbdl simple 协议（cmd0/1/2/3）：内存读写、跳转、NAND 读 | ✅ | `usbdl_simple.py`；`usbdl_table.py` 零执行取数法（改槽 10 表项用 recv(15) 读任意块） |
| 全片 dump / 内核 / UBI | ✅ | `firmware/nand_dumps/`；`slot6_kernel.bin`、`slot11_ubi.bin`、`full_00..31.bin` |
| payload 注入后安全回 usbdl | ✅ | `HANDOFF-USB.md §6` 的 reinit3 配方（**先开 IRQ**） |
| **写保护根因** | ✅ **已解** | 见 §2 |
| **NAND 擦/写** | ✅ **实测通过** | block 896：编程读回 `a5a50000..03`，擦除读回 `ffffffff` |
| 写入能力全面验证（单页/多页/高层/整块/跨块/差分/备份） | ✅ 2026-12-31 | 见 `docs/02-硬件USB与写保护/写入能力验证与ca0tool软件.md` |
| 主机端软件 `tools/ca0tool.py` | ✅ 已完成并实测 | 坏块跳过 / 设备端校验 / bulk 提速 / 整片备份 |
| 修改固件并刷回开机 | ⬜ 未做 | 下一步 |
| SD 卡升级路线（B 路） | ⬜ 未实测 | 说明书 tier 见 §6 |

---

## 2｜写保护根因（最重要，别再走弯路）

**症状**：擦/写命令全部“成功”（返回 0、无 FAIL 位），但 flash 一字不变；读状态 `FLASH_STA(0x60001140)=0x60` → SR bit7=0（Hynix 手册 Table 13：0=Protected）。

**根因**：pin39 一脚两用，MASK/AFSEL 决定 pad 归谁：
- a7l 启动初始化 `0xc00007a0` 把 GPIO bank1(32..63) 的 `AFSEL=0xFFFFFFFF`（默认交给**复用功能** = FIO 的 **NAND_WP#**，由 `FLASH_CTR(0x60001120)` bit9 `NAND_CTR_WP` 控制，**0=放开 / 1=保护**）；
- 但后续初始化又调 `0xc0000a8c(0x27)` 把 pin39 抢成**普通 GPIO 输出**（`DIR|=b, AFSEL&=~b, MASK|=b`），而 DATA=0 → 相当于把 WP# 永远拉低。
- 所以：GPIO39 拉高（厂商 BLD/内核的 `gpio_set(0x27)` 那条路）**无效**；改 `FLASH_CTR` bit9 也**无效**（因为 FIO 的 WP 信号到不了引脚）。

**修法（正确配方，实测）**：
```text
1) bl 0xc00008cc(0x27)      ; pin39 交回复用功能：AFSEL|=0x80, MASK&=~0x80   ← 之后别再调 0xc0000a8c(0x27)！
2) FLASH_CTR(0x60001120) bit9=0（BLD 的 ctx[0] 本来就不带 0x200）
3) 擦 0xc0013a88(block) / 编程 0xc0013f5c(block,page,cnt,buf)
   读 0xc0014c84(buf,off,len) / 高层编程 0xc0006030(buf,len,start_blk,cnt,cb,0)
4) 恢复保护：0xc0000a8c(0x27) + 0xc0000c1c(0x27)
```
交回复用功能后：`WP位=0 → SR=0xE0(Not Protected)`；`WP位=1 → SR=0x60(Protected)`。
实测 payload：`tools/directusb/payload_wp7.bin`（跑法 `run_out.py payload_wp7.bin 12`）。

---

## 3｜设备/环境现状（接手先确认）

- 上次操作结束：设备在 **usbdl（4255:0001）存活**，pin39 已恢复原样（GPIO 输出低=受保护）；测试块 896 已擦回全 FF，没动其它数据。
- 若设备已掉线/重启过：**按键插电**进 BootROM（4255:0008）→ 跑 `a7l_ddr_init.py init` + `bld_run.py …` → `u.init_nand()`。
- 本机环境：Windows + Python 3.13（`python -X utf8 -B`），pyusb；`4255:0001` 用 Zadig 绑 WinUSB。
- **网络注意**：本机 github.com / raw.githubusercontent / ghfast.top 都直连不通；`api.github.com` 与 `uploads.github.com` 可用。推仓库只能走 GitHub API（Git Data API：blob→tree→commit→PATCH ref；单 blob 过大报 422 → 走 Release 资产上传）。git 凭据在 Windows 凭据管理器（`git credential fill` 可取，token scope 只有 `gist/repo/workflow`，**不能加 SSH key**）。
- 本地仓库工作副本：`D:/360行车记录仪/CA-0-Camera/`（与 GitHub 内容一致；根目录 `.workbuddy/memory/` 有每日日志）。

---

## 4｜工具速查（`tools/directusb/`）

```bash
cd tools/directusb
python -X utf8 -B a7l_ddr_init.py init
python -X utf8 -B bld_run.py --patch-usb-irq --patch-mode --patch-gate --load-hal --watch 15
python -X utf8 -B run_out.py payload_wp7.bin 12        # 注入 payload + 读 OUT(0xc0110000)
python -X utf8 -B scan_gpio.py 0 128                    # 逐针 GPIO 扫描（掉线即停）
```
- 关键函数：擦 `0xc0013a88`、编程 `0xc0013f5c`、读 `0xc0014c84`、高层写 `0xc0006030`、坏块 `0xc00057cc`、init_nand 三件套 `0xc0014e80/0xc001429c/0xc0005b28`、GPIO `0xc0000a8c/0x0b84/0x0c1c/0x08cc`、pinmux `0xc0000f58`。
- FIO：`0x60001000` 区；`FLASH_CTR 0x1120`、`FLASH_CMD 0x1124`（低 4 位码：9 擦 / a ID / c 状态 / e 读 / f 编程）、`FLASH_STA 0x1140`、`FLASH_INT 0x1150`、`DMASTA 0x108c`。
- GPIO bank：0..31=`0x70009000`、32..63=`0x7000a000`、64..95=`0x7000e000`、**96..127=`0x7001e000`**；寄存器 `+0 DATA,+4 DIR,+0x18 AFSEL,+0x28 MASK`；**先设 DIR 再写 DATA**。

### 踩过的坑（写新 payload 必看）
- payload 载入 `0xc0100000`，**输出放 `0xc0110000`**（放 `0xc0100000..0xc0100800` 会覆盖自己 → 挂死）。
- 回 usbdl 必须按 reinit3 顺序（`0xc000418c` 之前**先开 IRQ**，否则死等）。
- 等中断的循环一定加超时（BLD 里的等待是无超时死循环；等不到只能拔插电）。
- usbdl 读内存只能读 DDR，读外设地址会卡死。
- 自己写的小汇编器 `Asm`：前向 `bne` 偏移要用**地址**算，不是指令索引（错了会跳到 0xc0000020）。
- 写完 payload 先用 capstone 反汇编检查分支目标，再上机。

---

## 5｜下一步该干什么（按建议顺序）

1. **可回滚演练**（还没做）：挑一个安全槽做**等长小改**（例如改某槽里一串无害字符串/版本串）→ 用 §2 配方写回 → 读回比对 → 断电开机验证能正常启动 → 改回。
   - 容器契约：全片 offset `0x0000` 12 槽表（`A[i]`@+4i、`B[i]`@+0x80+4i）；PRK 头 256 B：`+0x00 CRC32`、`+0x0c 载荷长度`、`+0x18` 魔数 `0xa324eb90`；改内容要**重算 CRC32**（见 `docs/03-升级包OTA与回写/COMPARE-251-vs-REF.md`、`T5/T6`）。
   - UBIFS 卷内改文件：等长替换要重算节点 CRC 和 PRK 头 CRC（COMPARE 文档里有公式）；不是本阶段必须。
2. **确定真正要改的目标**（用户还没说具体改什么）：常见如改开机 logo/字符串、版本号、去掉某功能/改默认配置等。
3. **B 路（SD 卡升级）可选**：官方 251 包（`firmware/A7LS-Firmware-251.zip`，2015-08，比板上 2015-11 旧）放 SD 卡根 `A7LS-Firmware.bin` 正常开机看是否触发升级；注意是降级、且触发条件/交接链未实测（见 `docs/03` T1/T4）。
4. 有硬件条件时，可补量 NAND pin19(WP#) 电压做旁证；但软件已闭环，非必须。

---

## 5.5｜ca0tool 速查（`tools/ca0tool.py`）

```bash
python -X utf8 -B ca0tool.py status
python -X utf8 -B ca0tool.py badblocks
python -X utf8 -B ca0tool.py read <off> <len> <file>
python -X utf8 -B ca0tool.py write <block> <page> <file>
python -X utf8 -B ca0tool.py writeimg <start_block> <file>      # 跨块 + 自动跳坏块
python -X utf8 -B ca0tool.py verifyimg <start_block> <file>
python -X utf8 -B ca0tool.py flashimg <start_block> <file>      # 差分写（相同块跳过）
python -X utf8 -B ca0tool.py backup <prefix> [start end]        # 32 块整片备份
python -X utf8 -B ca0tool.py erase <block>
python -X utf8 -B ca0tool.py protect on|off
```
要点：逐页 `cnt=1` 编程；bulk 数据每轮 ≤8KB 且 512 整数倍要补 ZLP；读 flash 走 `0xc0014c84`；payload 内写缓冲要用 `0xc0000744` 刷 cache；一进程一 payload + `dispose_resources` 关句柄。
本机已有整片备份：`D:/360行车记录仪/backup_20261231/ca0_00..31.bin`。

## 6｜文档与固件在哪

- GitHub：https://github.com/doubleloves/CA-0-Camera
  - `docs/02-硬件USB与写保护/` ← 本次核心
  - `docs/01-总览与结案/`、`docs/03`、`docs/04`、`docs/05`
  - `docs/06-历史阶段文档总汇.md`（415 篇分轮报告合并）
  - `firmware/`（固件、dump、UBIFS 提取物）；**>20 MB 的两个镜像在 Releases → `firmware-v2`**
  - `code/`（a7l/amboot/kernel FIO 注释反汇编）
- 本地原工作区 `D:/360行车记录仪/analysis/` 还保留全部原始素材（1.4 GB，未全上传）。

---

## 7｜当前未决/限制（交接时如实记录）

- 还没做过“改固件→刷回→开机验证”；**首次改固件前先做好全片备份校验**（现有 `full_00..31.bin` 为逻辑读视图，可用 `usbdl_table.py` 重新核对）。
- 板上「slot 5 升级程序」里 SD 升级触发与下载→烧录交接链仍未实测（静态分析已到指令级，见 T1/T6）。
- 设备是拆机 + USB BootROM 方式，每次挂死要手动按键插电，操作要小步、先反汇编检查再跑。
