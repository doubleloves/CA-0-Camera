# 第二十轮｜索引头实字节与候选槽的有限对照

`tree-4d9550d543b57650 / r20-fs / task-129`。只写本目录，只读[原片](../j501_parts/A7LS-Firmware.bin)、R17—R19、R21 标准源码摘录。PowerShell `Get-FileHash`/长度复核原片 **48,369,664 B**、SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24c4c5c677268dad`；本轮 Python 读回同值。没有修改原片/旧证。只取有限原始字、整理 R17 分支数、做主机整数/CRC，未建映像、恢复件、运行/仿真固件或文件系统解析器。

## 1｜新核实：四个索引头原字和标准声明长度相符，整头与原分支字节的 CRC 也相符

[定点输出](check-5.stdout.txt#L9-L364)直接读四枚既定点从 `p` 开始的 188 B；不是另选根。按[分支结构、索引结构](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L429-L437)、[大小函数](../rewrite21_ubi/refs/fs__ubifs__misc.h#L253-L261)，`28+(20+8)×8=188`。四枚的魔数 `31181006`、类型 9、长度 188、`child_cnt=8`、`level=0`、`group_type=0`、两保留字节 0 均由原字重取；声明长度与分支载荷逐枚相等，差值 0（R17 曾按本地常量报各支 CRC，并未据此冒充节点整体核验）。

| 原片头 | SQ | 存储 CRC LE32 | `[p+8,p+188)` 主机 CRC |
|---|---:|---:|---:|
| `0x2c41700` | 8005 | `0xf677cfe8` | `0xf677cfe8` |
| `0x2c417c0` | 8006 | `0x0e2a350d` | `0x0e2a350d` |
| `0x2c4e000` | 8273 | `0xab8861b2` | `0xab8861b2` |
| `0x2c4e0c0` | 8274 | `0x91b5aa8e` | `0x91b5aa8e` |

独立[位流算术复核](crc-2.stdout.txt)：初值 `0xffffffff`、反射多项式 `0xedb88320`，**无末尾异或**。其语义与[标准 crc32 宏/实现说明](../rewrite21_ubi/refs/lib__crc32.c#L11-L15)及[内核 le 实现](../rewrite21_ubi/refs/lib__crc32.c#L111-L119)、[调用序与范围](../rewrite21_ubi/refs/fs__ubifs__io.c#L97-L148)一致。`check-4` 的初版 `check_round20.py` 直接调用主机的 Python `zlib.crc32`，误把返回的补码形式当上述无末尾异或形式；那份 `computed_crc_188_matches=false` 是**主机算法域不符**，不是头 CRC 失败。保留该失败口径；改用同域位流重算源码与当前版输出均为上述四个匹配值，未改字节/标准。CRC 结果仅通过四枚头的数值校验，不认作扫描或挂载成功，也不从 SQ 判根。

## 2｜已读资格仍非映射：一槽偏移与两个局部索引头

[定点短表](check-5.stdout.txt#L366-L1968)保留 R17 卷0 `lnum 11/21/68/69` 与卷1 `lnum 1` 的**已存 UBI 样点 `k`**：`13/23/70/71/178`。固定回取六个槽的 `+0x800` 和八个普通偏移，各重复得到 54 处 24 B 标题字，其中只有卷1样点 `k=178` 的 [`+0x800`](check-5.stdout.txt#L985-L1015) 与 [`+0x7b80`](check-5.stdout.txt#L1001-L1015) 两枚含标准魔数。两处均为 188 B type9，但不将错位取样的 `+0x7b80` 视作普通文件的已知偏移；从起始 0 累加分支 `len` 到该字需另核。本轮只取 24 B，并不认证各自 CRC/子树/任何索引指向。R17 已证的 [`ubi_read` 尚无整卷验证](../static_round17_fs/REPORT.md#L40-L49)仍有效；索引 `lnum` 不会因此自动成为 PID。

为避免只在常规定点出现否定，本轮再把同一 `lnum` 的槽号各减一，逐条只做文件算术：卷0样点改用 `k=12/22/69/70`，卷1样点改 `k=177`，固定取 `+0x800` 得到带 UBI EC 魔数或填充的地址，均非 UBIFS。**一个值得复核的现象：** [卷1 `k=177` 的 `+0x20000`](check-5.stdout.txt#L1845-L1858)读到与卷1样点 `k=178` 的 `+0x800` **相同头字** `31181006 913fe62c dd1f0000 00000000 bc000000 09 00 00 00`（两处均为原始头，不是相对上次读的偏移遗漏）；此为单独字面观察，不能由双头字推出覆盖、别名、卷归属或已读索引 CRC。把加减槽号视作**固定对照**，本表不交付新的任意偏移图或一个可重放的卷装配。四枚 R17 候选索引仍只按实分支的 type0/type1 资格判断：见[R19 同层验据](../static_round19_fs/REPORT.md#L7-L9)，不把卷1样点的普通 type9 头部移植到父/后继索引，也不承认索引下存在合格普通子节点。

另固定试 `0x1660900+k×0x20000+0x0`（只为已给定样点的 [卷1 k=177、178](check-5.stdout.txt#L1827-L1858) 做过读）和 `0x2c41730+0x3a000`、`0x2c4e000+0x20000` 两处偏置[算术字](check-5.stdout.txt#L2048-L2065)：没有 UBIFS 标准魔数；不从中推导地址公式。另三处[算术坐标标题](check-5.stdout.txt#L1974-L2009) `0x1680900`（重复两次）与 `0x16c0900` 是 `UBI#` 或 FF，不是 UBIFS 主节点；不以这些字节确定物理 `k` 或主区身份。卷0的 `lnum=1`、`2` 仅是[标准主区起点](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L233-L243)，不能从 UBI 卷/物理槽直接替换。

## 3｜结论范围及失败留存

**新的有限事实是索引头声明长度/分支原字的算术一致，以及同域 CRC 可复核；新反例是固定偏移检查并不普遍命中，不能从某槽的 UBI# 或另一槽的合法形状推出有效目标。** 没有新的、由实父/后继索引分支到合格普通节点的闭合路径；type9 头 CRC、索引头 CRC、UBI 头 CRC 各自成立不提供根、提交、卷映射、普通叶键匹配或文件内容。旧边界的资格结论不追绿改写。

- [check-1](check-1.exit.txt) 首次 PowerShell `Join-Path` 用了空的 `$PSScriptRoot`，exit 1，程序未运行；[check-2](check-2.stderr.txt) 的源哈希返回对象而非预期十六进制字符串，因比较条件错而 exit 1（字面值其实正确）；[check-3](check-3.stderr.txt) 因变量名抄写 `NameError` exit 1。三次均不属原片异常，保留原输出／stderr/退出，不删改追绿。
- [check-4（原始定点，实际 exit 0）](check-4.exit.txt) 的 `source_sha256.matches_expected=false` 是第 2 项说明的**比较形态错**；`computed_crc_188_matches=false` 是**zlib 域错**。[crc-1](crc-1.stdout.txt) 因脚本用位流四 CRC 对补码字段比较，错误地给出 `bitwise_matches_recorded=false`（四值实际已与存储值相等）；对标准域的 `crc-2` 为成功且空 stderr。以上主机失败不作为源头 CRC 的否定。
- 更正后的 [check-5](check-5.exit.txt) 与 [crc-2](crc-2.exit.txt) 有各自 exit 0、空 stderr；由[有限读字/算术脚本](check_round20.py)、[独立 CRC 数值复核脚本](check_crc20.py)在本轮目录生成。`check-4.stdout.txt`、`crc-1.stdout.txt` 及各自诊断保留，不充当更正后结果。没有写原片、旧证或提取任何节点。

以上偏移表均为从固定候选**物理槽起点**加的对照偏移，不据此声称 LEB 的语义地址。**根、卷装配/提交、可靠 LEB→PEB、合格普通节点及文件内容均未闭。**
