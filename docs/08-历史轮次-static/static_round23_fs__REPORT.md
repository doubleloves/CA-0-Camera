# 第二十三轮｜fs：20 B／28 B 的独立边界核验，停止于未通过的原字探针

`tree-4d9550d543b57650 / r23-fs / task-138`。只写本目录；未改原片、旧证、工具链或标准 refs。未运行目标、加载/仿真固件或 ARM、挂载、写镜像、使用设备、查询真实卷映射。**本次 fs 未得到整组通过结果**；下面的 R22 数值和当前新字节可分别核对，主线要求停止新探针后没有续查或追改脚本。

## 1｜原片与 20 B／28 B 各自能证明什么

- 本轮 PowerShell 对只读[原片](../j501_parts/A7LS-Firmware.bin)核对 **48,369,664 B**，SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`。脚本首轮 `words2` 另以读模式 `hashlib.file_digest` 取得同一值，位于[该轮标准输出](words2.stdout.txt)开头；本次 PowerShell 另记文件更新后的实际读回同值。这里的 hash 是原片摘要，不是目标签名、映射或可装载性。
- 完整 A/B 原字对照引用[R22 已存字窗](../static_round22_fs/readback.stdout.txt#L1-L28)。A 后继 `0x2c417c0` 和 B 后继 `0x2c4e0c0` 实际均读为 188 B、type9、子数8、层0；四枚原始索引控制（两个父、两个后继）的校验与所存值复算一致。该一致性仅证明各固定片段的头部字段，不是树装配或提交证明。其后 `0x2c41880` 与 `0x2c4e180` 是另外的 type9 头；`0x2c4e17c` 的 FF 后紧接 `0x2c4e180` 的魔数开头，不能拿邻头补 B 表的键或成员。
- [标准公共头、分支](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L429-L437)、[索引](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L733-L758)、[步长函数](../rewrite21_ubi/refs/fs__ubifs__misc.h#L258-L286)规定 `12 B 引用 + key_len B 键`；8 B 键的方案下为 **28 B/支、28+8×28=252 B**。对实际188 B头，从 `p+28` 的第8个（零索引7）到达 `p+224`，已经越过 `[p,p+188)`；不能将其原字称为本头的第8支。20 B 的算术 `28+8×20=188` 可以吻合总长，但它是另一组切分：A 旧槽1 `0x2c417f0` 不是规范28 B分支起始；B 旧槽7 `0x2c4e168` 有原字 `45000000 00000000 30100000 e7000000 58000020`，可复现 lnum69/offs0/len4144。若从该起点按28 B取记录，则跨过 `[p,p+188)` 并到 `0x2c4e184`，混入邻头起始而非完整键。A 槽1可复现 `lnum21/offs0xd728/len160`，也不等于规范28 B落点字段。`20 B 能被切成数字`不等于 `28 B无效根`，也不等于固件坏了。
- [标准字段布局](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L429-L437)给普通节点键相对节点为 `+24/+28`（公共头16 B后紧接8 B键）；索引的子数/层在 `+24/+26`，不能把索引 `+24/+26` 的字节当叶键。索引层0的 `continue` 只跳过新增叶检查，不删其可选类型；[读叶函数](../rewrite21_ubi/refs/fs__ubifs__tnc.c#L453-L487)、[调用者的键比较](../rewrite21_ubi/refs/fs__ubifs__tnc.c#L500-L516)和[索引读器的条件](../rewrite21_ubi/refs/fs__ubifs__tnc_misc.c#L304-L383)不是实际读取。优先只保留标准28 B反例，不把20 B标为已证自定义格式。

## 2｜本轮原字试验：实际输出、实际断言失败，不追绿

- [第一版 check_candidates.py](check_candidates.py) 的首次真实主机运行是 [exit 1](words-fail.exit.txt)（[PowerShell 编码日志](words-fail.stderr.txt)，UTF-16 原始诊断，标准输出为空）。参数布局与 PowerShell 调用不一致，以致接口断言先触发；该次未通过原始数据检查。
- [candidate_lab.py](candidate_lab.py) 首轮 self-test [exit 1](selftest.exit.txt)（[原始断言](selftest.stderr.txt)，空[标准输出](selftest.stdout.txt)）错误地把 `zlib.crc32(...)` 已返回的标准终值再异或 `0xffffffff`。同版 readback 参数未按脚本接口传源，[exit 1](words-cli.exit.txt) ([验证日志](words.stderr.txt)、[空输出](words.stdout.txt))，也并非原字比较成功。两轮失败日志的 UTF-16 字节与空输出原样保留。
- 改用既有的 Python 3.12 显式解释器与参数后，self-test-2 的结果是 `123456789` 的 CRC-32 标准检验值 `0xcbf43926`，[exit 0](selftest2.exit.txt)、[stderr空](selftest2.stderr.txt)、[stdout原字](selftest2.stdout.txt)。**这仅核对了主机校验函数，不是固件或原片通过。** [同一后续版的原字试验 exit 1](words2.exit.txt)，[其 traceback](words2.stderr.txt)为头字段 `computed == stored` 的断言失败；[输出开头](words2.stdout.txt)实读大小和原片SHA，[该脚本](candidate_lab.py)当时仍使用 `zlib.crc32(...) ^ 0xffffffff`（之后在停探时仅纠正该域，未再执行），故该版本 A 头复算 `f1d5caf2`、存储字 `0e2a350d`。不能把此失败当作原头CRC不符；若用标准 `zlib.crc32(bytes)`，该存储字是已存自查的正确值域。没有将失败日志改为通过。
- 停止前最后一轮 [readwords.py](readwords.py) 仅按固定偏移读字，[exit 1](words3.exit.txt) ([stderr](words3.stderr.txt)、[已有输出](words3.stdout.txt))。已记录输入大小与 SHA、A头原28 B、其后192 B窗口里的 FF及邻头开头，以及复算 `f1d5caf2`；也出现相同主机CRC域断言失败，随后的分支字窗和普通样本未输出。**没有本轮成功完成的多步20/28/64 B剖析、普通节点复核或 Capstone 加载/解码结果**：只做/保留了主机读字和 zlib 自检的记录，未把尝试或未执行计作验证。所有日志以原工具实际退出及编码为准，本目录无目标执行、无解析树、无目标读取结果。

## 3｜主线的两处新线索：只收报到，不冒充本轮独立实读

lead 中途通知：其独立检查找到两枚 CRC 通过的头 `0x2c41580`、`0x2c41640`，实际20 B支的相邻键高字反向，可能说明不只是重排或结构重叠。**本支线没有在停探后复查其原字、键序、CRC、适用分支数或解析效果**；也不以本支线早期失败否认该发现。主线负责独立核定；仍不能仅据同号、CRC、这组邻键倒序或假定步长把它认作有效根、完整20 B布局、自定义格式或运行结果。

## 4｜封存与未闭边界

三枚普通样本的 R21/R22 已存值留给主线或后续有限取证；无新增的树边、提交号、映射、叶键读后匹配、可打开文件或恢复件。没有任何“20 B root”或“固件损坏”的结论。`task-138` 完成的是范围、字节限制和证据整理，本次 fs 的脚本未获得整项通过；主线两枚新头待主线核实，目标层继续未闭。失败、当前脚本及各自实际大小和原工具退出保留于本目录，未向范围外写出项目产物。
