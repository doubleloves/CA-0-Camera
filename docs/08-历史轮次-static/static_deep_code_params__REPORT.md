# task-39｜小参数表与 CC 的静态原字节复核：读方未绑定

**树/任务：** `tree-dfca3662a408b95f / task-39`。只写本目录，未改原片、旧证据或工具，未运行/仿真/加载 ARM 或固件，未接触设备。所有下列偏移是[原片](</D:/360行车记录仪/analysis/j501_parts/A7LS-Firmware.bin>)文件字节偏移；不据模型地址推定运行映射。原片 48,369,664 B，SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`。

## 已证：存储布局与精确原字节重复

- 已对 80 / 536 / 468 B 三个切片和相邻槽 88 实字复核：槽 85 记录 `0xbdab80`，`+0x74` 为 `0x5b1800`，切片 `[0x1189100,0x1189150)`；槽 86 起点 `0xbdac00`，值为 `0x5b2000`，切片 `[0x1189900,0x1189b18)`；槽 87 起点 `0xbdac80`，值为 `0x5b2800`，切片 `[0x118a100,0x118a2d4)`。三个目录记录均为名、零字段、相对偏移、长度及尾字 `0x2387ab76`，不把相对偏移当文件起址，也不从目录字段猜读长公式。槽 88 的相邻记录 `bkg_black.jpg` 有真实 JPEG 头尾，说明不能因这三槽和 CC 名相邻而推定执行调用边。[原字节断言输出](verify_counterexample.log)第 1–6 行；[独立有限核对](</D:/360行车记录仪/analysis/static_deep_params/REPORT.md>)和 [CC 锚点脚本](</D:/360行车记录仪/analysis/clarify_params/verify_cc_anchors.py>)提供前轮证据。

| 表中的精确字节 | 另见同字节原片段 | 判定 |
|---|---|---|
| adj_still `[0x1189100,0x1189150)`，80 B | `[0x67fe9c,0x67feec)`，80 B | 整块相同，**不是**只有前缀或近似值。下一份原字节不同。 |
| calibration `[0x118a100,0x118a2d4)`，468 B | `[0x575ed0,0x5760a4)`，468 B | 实读两块完全相等；两块各自后面字节不同（表后 `FF`，另一块后 `a0007800c003d002`）。 |
| adj_table `[0x1189900,0x1189b18)`，536 B | `[0x7a7a70,0x7a7c88)`，536 B | 实读两块完全相等；表后 `0x1189b18..` 是 `FF` 填充（不是另一块），另一块后为 `0000000001000000`；语义未知。 |

**反例与更正。** 初稿的“不同尾部”反例不成立：0x67fe9c..+80 正好 80 B 等；将 `0x575ed0` 与 calibration 整块核对，也正好 468 B 等。原失败日志保留在[反例断点输出](verify_counterexample.log#L26-L37)，它因真实相等而退出 1；不把该退出当论证成功，也不删掉同字节事实。早期 [verify.py](verify.py) 的试错不构成三对全部等同的核验；后续多次截停、空日志，也未形成新的 `static_links.json`。**最终独立封存工具 [verify_exact_bytes.py](verify_exact_bytes.py) 只做这三对完整字节相等及紧邻同长块不同字的断言，记录见[原字节输出](static_byte_facts.txt)，实际退出 0（[退出码](static_byte_facts.exit.txt)）**，不是原脚本成功回归。相等只证有重复的原始字节，可能用于去重或传播，**不能凭重复证明哪一名槽、哪一态或哪个程序消费它**。

## 静态读取、对齐字与可靠性边界

- [本轮半开扫描记录](verify_counterexample.log#L7-L27)的实际原字节检查支持：把三张表的相对偏移和三个绝对起址作为精确 LE32，全片 4 B 边界的对齐字表中，相对值各自只在本身目录 `+0x74` 命中；选定基址/起址在该字表无命中。数值 `0x50`、`0x218`、`0x1d4` 各有 **1017、100、146** 个对齐命中；magic `0x2387ab76` 有 137 个对齐命中。命中率是字/长度值非唯一性的反例，**不排除立即数嵌在指令内、小端拼接或运行时计算**，所以不是“不存在读者”的结论。
- [旧 ASCII 索引](</D:/360行车记录仪/analysis/lowimage_full/ascii_runs.csv#L44986-L46755>)、[注册警告](</D:/360行车记录仪/analysis/lowimage_full/ascii_runs.csv#L74653>)及[CC 双日志锚点](</D:/360行车记录仪/analysis/clarify_params/cc_binding_notes.md#L7-L36>)的原片字串复核一致；在字符 `0x2c6d94`、`0x2e2224`、`0x510b90` 和 CC `0x26acc8`、`0x26e414`、`0x357260` 附近实读大量连续可打印字节。仅据原字符串和近邻，不证明寄存器、字段单位或成功注册，也不证明从 `0xccc…`/`0xccc…` 等位置加载的调用者。已有 CC 字节锚点脚本实际退出 **0**、`stderr` 空；这是局部资源及旧锚点断言，不是动态路径或函数符号链接。

## 尚未闭合：模型目标与字段约束

CC 资源由目录和唯一特征区分为不同载荷：A7L `0xf7e100` / A5S `0xfa4100` 两份首 u32 同为 `1,1,0x4940`；A5S 高 ISO `0x123e900` 首为 `0x2000,0x6004,0xa008`，A7L 高 ISO `0x123f900` 的开头字与这些不同，且它多为零。`0x4940` 也等于前两份长度、`0x900` 等于高 ISO 长度，均为已知字节关系而非实际读取计数。旧 [CC 绑定笔记](</D:/360行车记录仪/analysis/clarify_params/cc_binding_notes.md#L20-L38>)记录的文件名表、错误提示与可疑记录不能证明打开、读长度、选择分支或字段含义；[R67 保留的局部路径](</D:/360行车记录仪/analysis/rewrite67_dataflow/read_paths/REPORT.md#L49-L61>)也不是这些记录的回指。**本次未从三表或 CC 目录追到真实读方、可验证的读取长度、槽选择、端序/校验/字段处理或硬件单位；共同前域或重复字节不得补成名、偏移与字段的绑定。** 主线已派 `code-shell` 查 CLI 帮助与 AMP 图像错误文案，不在本目录内延伸其范围。

## 复跑、已停步骤与真实退出

- [独立 CC 锚点脚本](</D:/360行车记录仪/analysis/clarify_params/verify_cc_anchors.py>)以 `py -B -X utf8` 实读，**退出 0**，打印 `source SHA and string bytes, u32 headers, asset sizes/SHA/patterns verified`。前轮[字节核验脚本](</D:/360行车记录仪/analysis/static_deep_params/verify.py>)不重写、不用作本轮新退出。
- [本轮原片逐字节事实](static_byte_facts.txt) 是 `py -B -X utf8` 对固定偏移的独立只读操作，**退出 0**，验证三对实读相等/下一份不等；[反例断点](verify_counterexample.log#L28-L37) 是失败，**退出 1**，用于记录为何撤回 [初稿代码](verify.py) 的否定断言，不能算成功。
- 初稿 [verify.py](verify.py) 开发期间有目录步长、字节字段与字扫描辅助函数的错误；不得将其当已核的通用 ROMFS 解析器。后作多次主机级全片匹配耗时过长，按 lead 收尾要求取消；[当前运行日志](verify.log)为空、[旧退出文件](verify.exit.txt)可能不是最终的对应值。未产出新的 `static_links.json`；**未完成 [verify.py](verify.py) 全量回归或新 JSON，不能声明旧脚本全绿**。独立封存工具 [verify_exact_bytes.py](verify_exact_bytes.py) 的开发期目录名断言曾退出 1，已撤回非必要的名称/目录断言，只保留三对完整相等和下邻不同字的测试，最后运行退出 0；[单次输出](static_byte_facts.txt)与[退出值](static_byte_facts.exit.txt)一致。不把封存截断或断点失败当验证通过。未改动原片或其他目录。
