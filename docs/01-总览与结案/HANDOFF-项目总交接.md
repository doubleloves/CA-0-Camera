# J501／A7LS 项目交接

> 状态：**离线字节层已完整解出容器、UBI/UBIFS 文件系统（405 文件、20,059,407 B）、升级包字段契约与升级主流程 874 条指令；但实机 attach/启动/挂载、下载到烧录的交接、同版真实升级包对照与可验证回退仍未证。** 换电脑后先读本文件、[最终闭环总账](</analysis/unattended/deep/FINAL-CLOSURE.md>)、[闭环状态总账](</analysis/unattended/deep/CLOSURE-REPORT.md>)、[深度反编译总汇](</analysis/unattended/deep/DEEP-SYNTHESIS.md>)与 [字节级全流程总报告](</analysis/unattended/FINAL-SYNTHESIS.md>)，再按需读指定报告；`analysis/unattended/deep/E1..E3` 与 `D1..D6` 为全片逐项原字结论；`analysis/unattended/verify_firmware.py` 是只读回归校验器（REF/251 两版 ALL PASS）；不要执行未审阅的分析脚本，也不要从旧报告的函数别名推定真实升级条件。

> **2026-12-30 晚 硬件/USB 读 NAND 接力**：USB BootROM 命令模式已打通、DDR 初始化成功；本阶段的单独交接见 **[HANDOFF-USB.md](</analysis/unattended/directusb/HANDOFF-USB.md>)**（设备当前卡死需先拔插；新会话从它第 0 节读起）。

## 1｜当前状态与证据优先级

- **已做**：2026-12-30 无人值守并行八路只读静态分析，产出 [字节级全流程总报告](</analysis/unattended/FINAL-SYNTHESIS.md>) 与 `analysis/unattended/T1..T8`（含 T6 升级主函数 874 条指令逐字节反编译、T7 405 文件字节重建与关键文件解析、T8 全片字节结构总图）；此前各轮阶段性报告保留为历史证据。
- **未做／未证**：Linux 用户态 `fwup` 下载解包完成到 Bootloader `d9478` 烧录的交接（重启/标志/实际传入 path）；插卡／菜单原始触发；实机 attach、启动、挂载、MTD/ECC；同版真实升级包字段对照；同板备份与可验证回退方案。没有运行、加载、仿真目标固件／ARM，未向设备刷写或挂载原始镜像。离线字节结论不等于固件执行证据。
- **先看总报告，再看下面三份（历史阶段报告，部分旧摘要已被 T3/T6/T8 原字纠正）**：[原片最近分析的实际调用和错误分支](</analysis/static_analysis_after24/REPORT.md>)；[后续分配、读入和校验缓冲槽](</analysis/static_analysis_after24/REPORT-26.md>)；[已有证据汇总与停止重复取证的建议](</analysis/static_round24_report/REPORT.md>)。最近的[第25轮报告](</analysis/static_analysis_after24/REPORT-25.md>)是对前面读入、分项失败及共享内存调用的补充；第27轮开展了少量核查，**没有交付新报告或闭合新结论**。[第28轮报告](</analysis/static_analysis_after24/REPORT-28.md>)据原字确认 `d8934` 是 PROM/NAND/SDMMC 烧录分发器（含 CRC32、2048 字节上限与写-读-校验三步）、给出两处调用点的四个参数来源，并核对了 `d83f0` 旁的升级/擦除日志引用点。[第29轮报告](</analysis/static_analysis_after24/REPORT-29.md>)进一步列出固件侧升级包字段要求：0x800 总头 `+0x624` 型号名、15 组 `+i*4`/`+0x80+i*4` 差值在 1..255、分区映像头 `+0x18` 魔数 `0xA324EB90`、`+0x00` CRC、`+0x0c` 长度减 0x100 等；这些只是对照表左半边，右半边仍缺同版真实包与回退方案。
- [原固件](</analysis/j501_parts/A7LS-Firmware.bin>) **48,369,664 字节，SHA-256 为 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`**（本稿此前误抄为 `...24c4c5...` 一位，原片字节未变，见 [第28轮报告](</analysis/static_analysis_after24/REPORT-28.md>) 第 0 节）。这只是工作区保存的原始字节，不是从记录仪读出或已认证的厂商下载包。`modification_lab` 和某些派生文件是改名、样本或剖分产物，**不是新的已知良好备份，不应拿来刷回**。

## 2｜文件系统与启动的已知边界

以下是历史报告的交接摘要；**其中关于“UBI 无标准 layout 卷”“UBIFS 无有效根／普通节／文件未闭合”“DENT 非标准布局”的说法已被 [T3](</analysis/unattended/T3-ubifs.md>) 与 [T8](</analysis/unattended/T8-bytemap.md>) 的原字复算纠正**：`0x7fffefff` 正是标准 layout 卷 ID，卷 0 LEB→PEB 为 `+2`，根 `0x2c70ce0`，全树 1,011 索引 + 942 inode + 405 文件（20,059,407 B）已离线精确重建。遇到与具体报告不同的旧摘要，以带偏移的原字、结构和明确限制为准；实机 attach/挂载仍未证。

- **UBI 比文件系统层清楚一些**：[UBI 标识与卷表复核](</analysis/WAIST23-UBI-IDENTITY-AND-VOLUMES.md#L5-L26>)保留了 190 个 EC／VID、两份 172 字节记录卷表与 CRC 的离线记录：卷 0 名 `linux`，卷 1 名 `pref`，分为 175、13 个实际 VID 块。另两类保留卷号 `0x7fffefff` 的记录不等于标准 layout 卷 `0x7ffff000`，不能据此断言标准 UBI 已挂载成功；卷表 CRC 也不是启动会选该表的证明。
- **UBIFS 需继续用实际样本验证，不采用旧“根下原样”说法**：第24轮归档保存了标准 28 字节索引分支的修正、20 字节分组失效以及键顺序疑点。索引头／CRC 可能通过，但完整键、跨页及根映射未闭合。[DENT 布局复核](</analysis/rewrite23_dent_layout/REPORT.md#L5-L24>)中，`+40` 是数值目标而非已证父指针，早先由它画的父边树不能直接使用；样本的命名长度等字段也不符未经改写的标准布局推断，**不据此直接断言固件损坏**。
- **启动**：原片的部分映像、程序头和重定位记录有解析线索；未证明有效装入地址、完整启动过程或可用映像。[第24轮的限制](</analysis/static_round24_report/REPORT.md#L11-L15>)仍适用；旧的独立主机结果不能用于宣布原机启动成功。

## 3｜升级候选：已经看到什么，下一步查什么

**已经看到的代码事实**（文件偏移而非板上地址；局部控制流不等于实际执行）：

| 已核位置 | 可以保留的证据 | 不能由此推出 |
|---|---|---|
| `0xd951a`、`0x15da76` | 两处经核对的实际 Thumb BL，目标均 `0xd83f0`；第一处与前一调用使用相同对象，另有 SD 检查候选支。 | 两个调用点扫描同一文件，或所有升级调用都只经过这里。也不能把旧误报 `0x15d92a` 当调用。 |
| `0xd94c8..0xd94f2` | 三处分配以栈槽接收地址；长度算术为 1024、2048、1024 字节。读调用使用 `0x800` 长度。 | 指针总是有效、读到了真实卡片、槽容量等于有效内容长度。 |
| `0xd9516..0xd953a`、`0xd9aa2` | 传给校验的地址值有明确来源；部分校验返回有零／负值分支。`d83f0` 后某些失败仍进入后续代码，`d8934` 的负返回置位，后方另有返回分支。 | 发现多个错误仍必然刷写、所有错误都被忽略或已得到成功。 |
| `0xd9b5a..0xd9c60` 及相关支 | 先看错误集合是否为0，再根据表项门控和共享内存操作结果走不同路径；这些操作不证明是 NAND 或磁卡扇区写入。 | 错误位就是包格式，字段 `>=3` 的含义，或成功返回便完成升级。 |

**最需要补的缺口（2026-12-30 更新）**：`d8934` 已证为 PROM/NAND/SDMMC 烧录分发器（[REPORT-28](</analysis/static_analysis_after24/REPORT-28.md>)），`d9478` 874 条指令与包字段已逐字节解出（[T6](</analysis/unattended/T6-bytecode-disasm.md>)、[REPORT-29](</analysis/static_analysis_after24/REPORT-29.md>)）；UBIFS 内 `/usr/bin/fwup` 决定 OTA 包下载解包（[T7](</analysis/unattended/T7-ubifs-files.md>)）。剩余唯一大断环是**下载完成→重启/标志→Bootloader `122c7a`/`122d32` 打开 path 的交接**，以及**同版真实升级包对照、实机运行验证与回退方案**。没有新的外部证据时，继续扫原片字节不会补上这些缺口。

## 4｜目前 USB 连接的实际观测记录

用户将设备接到同一台 Windows 电脑后，**只做过只读枚举**。当时记录仪显示“USB连接中”，用户称设备正常；未格式化、改分区、挂载、向设备发送指令或刷写。

- PnP 看到 `USB\\VID_4255&PID_1000`，磁盘模型 `AMBA Storage USB Device`（`AMBA Storage`）；Windows 给过 `E:` 盘符。
- `Get-Disk -Number 1` 当时报告 USB 总线、`No Media`、`Size = 0`、`PartitionStyle = RAW`、`IsOffline = True`。`E:` 枚举可见但访问报路径不存在，不能从它读文件。
- 当次未检出可用的 COM 端口或新 USB 网卡。**枚举到 USB、无介质和界面“连接中”不是同一个结论**：成功枚举并不证明文件传输、adb、UFS、串口或刷写协议可用。当前连接状态可能已经变化，跨机后不能继承这些盘符／编号，需重新确认，不能照搬旧结论或对 E: 做初始化。

## 5｜继续工作的操作边界与复现方式

- 在尚未明确目标、格式、执行路径与恢复手段前，**不制作用于刷写的新镜像，不运行未审阅的分析脚本或二进制，不安装来自项目的可执行文件**。若任务明确允许，静态验证仍以原始字节和小型主机整数／模式解码为主；涉及目标 ARM 指令、ELF 或容器内容的执行与加载是另一层次，不能当作静态验证，也不能让分析脚本自动成为恢复入口。
- 项目曾使用 Windows 主机 Python 配 Capstone；现有[工具目录](</analysis/tools/python>)有本地 Capstone 及平台相关文件，**没有完整独立的 Python 运行时**。换机先另装兼容的 Python，再按需从可信渠道安装依赖；不要把目录中的 `.pyd`、`.exe` 或 `.tools` 当作已审计的跨平台安装包。不要用现机的 `C:\\Users\\...` 路径，它不属于交接包。
- 示例（将 `python` 指向新机独立安装的 Python，在本包根目录执行；不是恢复命令）：

```powershell
python -X utf8 -B -c "from pathlib import Path; import hashlib; p=Path('analysis/j501_parts/A7LS-Firmware.bin'); print(len(p.read_bytes()), hashlib.file_digest(p.open('rb'), 'sha256').hexdigest())"
```

  只读核对预期：`48369664` 和本文所述的 SHA-256。Capstone 的离线解码例（`python -X utf8 -B -` 后输入，输出是文件字节解码，不是固件执行）：

```python
import sys
sys.path.insert(0, 'analysis/tools/python')
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_LITTLE_ENDIAN
b = Path('analysis/j501_parts/A7LS-Firmware.bin').read_bytes()
cs = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_LITTLE_ENDIAN)
print([(hex(i.address), i.mnemonic, i.op_str) for i in cs.disasm(b[0xd951a:0xd951e], 0xd951a)])
```

  本次迁移只做包结构／校验，未在新环境运行上述示例。**旧测试的退出码、自写掩码、常量池及报告路径必须复核**；已知的失败记录如非零退出必须保留其含义，不能为了自动化“全绿”删掉它们。部分一次性脚本有地址、移位或引用错误；尚无证据说明它们是固件故障。
- 旧报告用绝对链接指向原电脑的 `D:\\360行车记录仪`。在新电脑若只解压到别处，原文的字节、偏移与结论含义不变，但这些旧链接可能需要替换根路径；本交接文档的路径相对于包根。**先全文搜索再用，不要靠改名或盲目连续重跑来补齐旧链接**。
- 原片上机分析、取得同版外部文件以及恢复设备是不同任务。在获得新的可验证目标之前，不因旧轮次进度、文件名、帖子、或成功枚举 USB 就下刷写决定。建议交接后的首个里程碑是**一张能追到原字／原包证据的升级触发与包格式对照表**，而非直接写卡。

## 6｜包内目录与如何开始

路径均相对于本交接文档所在的项目根：

| 目录 | 交接内容 |
|---|---|
| [j501_parts](</analysis/j501_parts>) | 原始固件、剖分/提取的字节与旁证。以原始固件为校验基线；其他 `.bin` 不是替代原片。 |
| [static_round24_report](</analysis/static_round24_report>) 及 `static_round*`、`lowimage_full`、`upperimage_full`、`bootflow_full` 等 | 早先按启动、映像、资源、文件系统或代码覆盖范围留下的分析报告、有限脚本／日志。名称不代表全部内容已成立；需回看所用报错、字段假设和边界。 |
| [static_analysis_after24](</analysis/static_analysis_after24>) | 后继的校验、读入、错误位及共享缓存分析。从这里第 1 节所列三份开始。 |
| [rewrite*](</analysis>) | 多组独立核查、结构或实现试验，有源码／证据，也有一些撤回的旧解释。`rewrite29_contract`、`rewrite22_source` 等是特定范围的报告，不能把全目录合称为已验证固件。 |
| [modification_lab](</analysis/modification_lab>) | 早期实验样本，不是原厂升级包或已知可回退的原机镜像。另有上游比较、资源解码、驱动和协议静态分析等未在本文件逐项认证的目录。 |
| [.tools](</analysis/.tools>)、[tools](</analysis/tools>) | 静态分析辅助库、依赖和若干脚本。附带一个仅 393,216 字节、**不是完整 ZIP 的 Ghidra 同名文件**，不要误用或当已安装的完整 Ghidra；[原已有解码资料包](</analysis/J501-A7LS-decode-kit.zip>)是历史归档，其完整性不是该工具包可用的证据。 |

**迁移与恢复包的区别**：`项目全量` 模式对照打包时项目目录，刻意排除可再生成的 `.pyc`／`.pyo` 缓存；项目中发现任何符号链接／目录联接都会停止打包，避免把工作区外内容或链接本身带入包中。原固件不改名、不剔除。`精简` 模式便于携带报告、脚本和原固件，不能当成完整目录镜像或一键恢复环境。两包都不包含原始盘／设备内容、外部软件安装环境或 DSH 会话和记忆。旧文档的机器路径和绝对链接保持不变。

压缩包内 `docs/manifest.json` 记录各文件和 SHA-256，`docs/SHA256SUMS` 可用于解压后核对；ZIP 旁的校验文件可用于搬运核对。这些校验值不是数字签名。交接文档如有修改，以该 ZIP 内的副本为准，并单独核对其哈希。这是搬运归档，不是可启动、可刷写或能自动还原记录仪的镜像。
