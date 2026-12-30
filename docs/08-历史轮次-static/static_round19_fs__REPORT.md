# 第十九轮｜固定索引原字与读回边界（封存）

`tree-4d9550d543b57650 / r19-fs / task-125`。只写本轮目录，只读[原片](../j501_parts/A7LS-Firmware.bin)和 R17/R18、标准源码摘录。PowerShell 原片摘要 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24c4c5c677268dad`、**48,369,664 B**。收到 lead 两次停止/收尾通知后停止新探针，不再尝试使其通过。**最终主机探针未通过哈希断言，不能按名称当作成功；下列仅列实际已经输出的原字、源码条件和未闭处，不提取恢复件。**

## 1｜可留存的原字与明确资格反例

- **流式原片读取的直接观测**：[顺序分片输出](diagnostic-sequential.stdout.txt)有对应 [exit 0](diagnostic-sequential.exit.txt)，无改回原片证据。分片流累计算出同一 SHA，读到 EOF。记录范围是本次 46 个 1 MiB 块加最后 135,168 B（见 [分片输出](diagnostic-chunks.stdout.txt)），不是挂载扫描。对常规定点 `A 后继 0x2c417c0` 的 188 B 开头核对到：`31181006 0d352a0e 461f000000000000 bc000000 09 00 00 00`，随后 `08000000`；支二原字 `15000000 28d70000 a0000000 4700000000000000`；支三原字 `0b000000 d8050100 30100000 4700000000000020`。故八支、层 0、支二键类 0/长度 160、紧邻支三等可复读。`0x2c4e0c0` 的 188 B 头（同后续流块）及最后 12 B 得 `31181006 8eaab591 5220000000000000 bc000000 09 00 00 00 08000000…30100000 e700000058000020`。原片在这两个后继头之前仍有前一枚索引的间隔，不能只截后继起算而把间隔算进头 CRC。[前述流式检查](diagnostic-sequential.stdout.txt)的原片头与 R17 给定 SQ 8006、8274 不同；未据此新选根或调用同一卷的 LEB 上下文。
- **按 B 头 `child_cnt=8, level=0` 的实字节**：最后一支（尾支的原片地址 `0x2c4e168`，[R17 原字证据](../static_round17_fs/checks.json#L430-L440)）低键字 231、高字 `0x20000058`，高三位 **key_type=1**。按标准 [`read_znode`](../rewrite21_ubi/refs/fs__ubifs__tnc_misc.c#L304-L359) 的非零层分支，交给内层索引读器；按 type1 的普通叶路径则长度 4144 不在 data 的 32..4256 B，另 [节点长度定义](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L276-L301) 给内层索引强界 48..188 B（已由 [初始化](../rewrite21_ubi/refs/fs__ubifs__super.c#L560-L570) 的 INO/DATA/DENT/XENT 类型和 [range 后续设定](../rewrite21_ubi/refs/fs__ubifs__super.c#L632-L647) 的简键/fanout 解释）。**这是实际分支原始字节下的两路不成立，未对任何不匹配的目标作读取尝试，也未改长度。**
- **A 后继第二支**：`lnum=21，offs=0xd728，len=160，键 71/type0`。同层旁支仍为 type1；`level=0` 时它不在 `if (znode->level)` 的内层路径。按[读后键匹配约束](../rewrite21_ubi/refs/fs__ubifs__tnc_misc.c#L458-L493)与[物理检查/入读顺序](../rewrite21_ubi/refs/fs__ubifs__io.c#L100-L148)、[读取入口](../rewrite21_ubi/refs/fs__ubifs__io.c#L781-L818)，不能将近似同号目录项、`0x194e828` 的局部普通 type9 或经 CRC 的普通 inode 替代到该支。这是给定标准读法下的**同层资格反例**，不是原片坏块、该 160 B 被实际读取失败或真实提交不成立的证据。若假设另外层数，仍需独立的树上下文，不能只为通过类型检查改层。

## 2｜独立普通节点的未闭边界；暂不扩展原件探针

R18 曾汇报 `0x1821100`、`0x2cb3728` 的普通 type0 样本与索引无关。按已给标准头序，[inode 字段](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L488-L512) 的 `data_len+160=节点长`、[结构校验](../rewrite21_ubi/refs/fs__ubifs__super.c#L66-L95)与[inode 打开后的 data_len/文件类型分支](../rewrite21_ubi/refs/fs__ubifs__super.c#L144-L178)属于后续门槛。本轮无法保留独立普通节点的完整字段数值或 CRC 结果（见下），因此不据旧报告创造新判定；它们仍只是孤立候选，未与实索引键建立边。

## 3｜实际失败与主机读法边界

- [`branch_probe.py`](branch_probe.py)是有限主机核对脚本，不是 FS/UBI 解析器；不含恢复文件、镜像或固件执行分支。三次探针因原片原字或流式重算摘要不符合预设而失败（见 [pilot-write-once 的未捕获 traceback](pilot-write-once.stderr.txt)、[probe-tell-check](probe-tell-check.stderr.txt)、[buffered-write-once](buffered-write-once.stderr.txt)，均有[实际 exit 1](buffered-write-once.exit.txt)）。首次是 `tell()` 断言，后两次是摘要断言；不表示 SHA 原片被改坏。未产生正式 `branch_checks.json`，不要把这些失败调用记作成功。
- 保留的[无缓冲短探针](diagnostic-unbuffered.stdout.txt)、[有缓冲短探针](diagnostic-parser.stdout.txt)确实各有 exit 0，但多处连续 `seek/read` 后 `tell` 仍停在此前位置，首部读出 `00080000` 或 `00000000`，与经独立流式原片读取和 PowerShell 所见的原片不符。它们在检查 `f.read(0)`/连续 seek 时先返回空字节串；这是原位主机读法输入异常，不当固件内容。该两脚本不写字节，输出只用于定位失败。同调用后独立 `SHA256Stream` 摘要、分段流读取，以及 [普通无缓冲分片的历史输出](diagnostic-chunks.stdout.txt)，不足以统一解释常规定点失败，不能声称 Python 定点检查现已可靠。
- 保留 [pilot-failed-entry](pilot-failed-entry.exit.txt) 的 exit 1（空 stdout/stderr，为自定义失败入口；不是目标读取失败）。一次试图调用未放行 Tag 的 PowerShell 报错 `Only named pilot commands` 退出 1，未产生本轮新文件；另一条内联 Python 命令因引号语法 `SyntaxError` 退出 1，未作为结果或固件异常。无因上述失败改写原片/旧证或重试到全绿。
- 本轮**核心新信息有限**：证实上述实分支原字与局部两路不合，用原字重述标准契约，没有新证一个映射到有效叶、提交或挂载。沿用 R17 的算术落点/物理坐标不等于逻辑 LEB、UBI 头 CRC 不等于 UBIFS 树检查的边界；旧 UBI 卷表不提供现根选择。[R18 的边界](../static_round18_fs/REPORT.md#L5-L30)保留。未添加镜像/提取/恢复件，未追任何无关设备运行或加载，未改旧证。**根、卷装配/映射、有效目录叶、文件内容仍均未闭。**
