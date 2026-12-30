# 第二十二轮｜正确 28 B 结构口径下 A/B 资格退回

`tree-4d9550d543b57650 / r22-fs / task-134`。仅写本目录；只读[原片](../j501_parts/A7LS-Firmware.bin)的定点字窗（48,369,664 B，SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24c4c5c677268dad`，PowerShell 复核），不改旧证。无解析器、ARM/FS 运行、镜像、挂载、设备或目标仿真。**无整例通过结论**：按正确 28 B 口径，A/B `20 B` 旧表不合格；这不等于证据证明设备读取失败。

## 可复核的最强字节结论

1. 按[R21 §1–2](../static_round21_report/REPORT.md#L5-L13)和[标准结构](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L733-L758)、[步长函数](../rewrite21_ubi/refs/fs__ubifs__misc.h#L253-L286)，一个分支为 **12 B（lnum、offs、len 各 LE32）+ 8 B整键 = 28 B**，从 `p+28` 起的八个单元共 188 B。A后继 `0x2c417c0`、B后继 `0x2c4e0c0` 各声明188 B、type9、层0、子数8，对 `[p+8,p+188)` 的 CRC 与存储字一致；**这是局部头核对，未证明真实运行参数或装配体积，更未证明该起点的分支布局能用于本轮验收**。[本次实读](readback.stdout.txt#L1-L28)记录原字和有限范围反例（A项1/2/4/6 `offs%8≠0`、B项1 `offs%129024+len超出` 等仅作假定参数算术），不能把同窗内数值碰巧有小整数、对齐或键类型当成合格标准结构。合格分支计数未建立；不将单靠步长的数字检查认定为有效节点发现。。
2. **20 B 表中的原字不是 28 B 语义字段**。A旧槽1起点 `0x2c417f0` 的 `lnum21/offs0xd728/len160` 和 B旧槽7起点 `0x2c4e168` 的 `lnum69/offs0/len4144` 能由那些原字独立复现，故不是抄错；但它们是旧步子集，不能据此认成 A 的 inode、B 的 data、判标准键或运行读失败。尤其 B 旧槽7后的8 B 键视窗**伸出头尾**：`0x2c4e17c..0x2c4e184` 包含4个 FF 与邻头魔数起始，不是完整键。28 B 步长下，B继承头后的末项算术位置是 `0x2c4e1a0`，已越过相邻独立头 `0x2c4e180` 的起点；该邻头不能拿来补B项，且本报告未把它认成B的合法叶。A旧 `p+48` 位于别组也可[重读证实](../static_round22_fs/readback.stdout.txt#L10-L13)；不能扩展读窗或换步长拼成通过。

## 普通节点与映射分别留证

- 仅验证以下**独立静态候选**的声明长/CRC/原字；不用它们修补 A/B 的索引链。`0x194e828` 的160 B控制为普通 **type0、SQ343、键低字71/高字0**，CRC `0xcc9d99c7`；有文件模式 `0100755`、flags0、data_len0 `(p+104/p+120/p+132)`。`0x2ca1100` 的512 B控制实为 **type7、SQ5、键低字64/高字0**，CRC `0x1a664743`；`0x2c81100` 的4096 B控制实为 **type6、SQ4、键低字0/高字0**，CRC `0x7f97cd6d`。[有限实读与计数](readback.stdout.txt#L30-L37)。CRCs 与本地原字数值只证明这些本地片段；普通头不是按旧表拟定的 type1/type9。无相符分支、根、卷装配或读后匹配的证明，`0100755` 不证明可打开文件或实际内容。
- 不把旧A公式 `0x2ca1100+(21-1)*0x1f800+0xd728=0x194e828` 视作 UBI 映射成功，也不把 `0x194e108` 的零字当作其真实读失败：中间跳变和逻辑卷参数未证。B 旧直址算术点 `0x2ca1100` 本身type7，不能猜成某个旧 data 视图或换偏移补绿。[R21 §2–3](../static_round21_fs/REPORT.md#L20-L28)保留三枚原字对照及其限制。
- [标准读索引](../rewrite21_ubi/refs/fs__ubifs__tnc_misc.c#L304-L386)的层0内部 `continue` 不递归验证叶；普通[`try_read_node` 的type/len/CRC及调用者键比较](../rewrite21_ubi/refs/fs__ubifs__tnc.c#L453-L487),[500–516](../rewrite21_ubi/refs/fs__ubifs__tnc.c#L500-L516)只是源码条件，不表示这些对象被查询。类型位和长度范围亦[不得从节点尾/魔法字猜](../rewrite21_ubi/refs/fs__ubifs__io.c#L116-L145)；未审任何真映射、可信提交、运行返回或目标加载结果。

## 真失败与实际边界

- [probe28 初版跨目录传参时 `.fromhex` 收到整数导致 `TypeError`](scaffold-probe-1.stderr.txt)，未记通过；该起步探测后来可打印 Python版本，不代表最终探测通过。[后续多次 host 断言实退1](probe28-4.exit.txt)：前几次先是手写文件偏移顺序错误，再是去重误把两不同普通控制当相同；[probe28-5](probe28-5.exit.txt) 的死代码 CRC 自检错误地对 `zlib.crc32` 结果再异或 `0xffffffff`（[确证断言](probe28-5.stderr.txt#L1-L4)），正确自检值应为 `0xcbf43926`。按 lead 要求停止追绿；半成品未通过，未把失败改成通过或回写旧日志。初期本地非 UTF-8 诊断另以[可读副本](probe28-1.stderr.readable.txt#L1-L5)留查。另一次 PowerShell 的 `$base` 与 `$Base` 变量冲突只导致一个文件列举错误并退出1，未改原片。临时命令还遇到 Windows 引号转义错误，未保存其输出，不把它算作实测。
- [readback.py](readback.py) 是定长只读字窗与 zlib/struct 数值记录，[退出0且stderr空](readback.stderr.txt)（[显式退出](readback.exit.txt)）；它不验证整部脚本/全索引/装载成功。其输出包含反例；不能把非零结果当作程序失败。树边、可信提交、有效卷、索引根、PEB/LEB、普通叶归属、文件加载或恢复均未闭合。本轮没操作设备或运行/仿真目标，原片与旧证未改。
