# `-cc` / `-cc_reg` 命令壳静态追读

共享任务 `task-42`，归属 `tree-02801ea51cf51f6b` / `code-shell`。**结论：可证实帮助与错误句的原字节、其周围的常量边界，以及 `-cc_reg` 文本表；未证出由命令字串选择分支、读取/写入 cc 表的实际代码边。** 不将脚本输出中的“可套用 Thumb 指令形状”升级为真实函数或运行路径。

## 1. 可复核的原字节

源[原片](<../../j501_parts/A7LS-Firmware.bin>)两次只读 SHA-256 为 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`。下列是文件相对起点、半开区间；文本开头未对齐 4 B，不把任意中间 4 B 重新排列。

| 原文及实际起点 | 核对 |
|---|---|
| `Usage: t %s -cc_reg: get the current cc reg table addresses`，**`0x53f26c`**；同字符串中的下一行有 `-cc_reg load [cc_reg_path] : set the current cc reg table`。`0x53f279` 从第一行的 `cc_reg:` 开始。 | [完整原字节/前后字](<anchors.stdout.txt#L2>)；字符串包括末尾换行、空行和 NUL，占 `0x53f26c..0x53f2f0`。 |
| `Usage: t %s -cc:…`，**`0x53dc08`**。同串有四行：`get the current cc table addresses`、`load [cc_3d_path]: set the current cc table`、`-cc [chan_id]` 读、`-cc load [chan_id] [cc_3d_path]` 写。`0x53dc52` 位于第一条 `load` 行 `[cc_3d_path]` 内；`0x53dc80` 从第三个命令行的中间 ` %s -cc [chan_id]…` 开始。 | [完整字符串及原始字节](<anchors.stdout.txt#L5>)；而非以 `0x53dc52` 或 `0x53dc80` 搜索“Usage”的零命中。 |
| **`0x562226..0x56222e`** 为 `-cc_reg\0`；`0x562227` 指向 token 内 `cc_reg`。独立 `-cc\0` 在 `0x5621c8..0x5621cc`。相邻还有 `-tone`、`-cf`、`-cmf`、`-cc_reg`、`-shp_2ch`、`-batch` 等；有些描述在较远的表中。 | [全片命中计数及原字节](<audit.stdout.txt#L12>)和[实际字节](<audit.stdout.txt#L340>)。该命中只说明 token/NUL 分离，不是匹配器。 |
| **`0x52a950..0x52a9b7`** 包含 `[ERROR]%s() Line:%d, call AMP_img_sensor_cmd(MW_IMG_GET_CLR_CORR_REG, mixed_mode, &G_data.cc_reg) Fail`；`0x52a999` 落在 `&G_data.cc_reg) Fail`，NUL 在 `0x52a9b7`。紧邻还有 `MW_IMG_SET_…` 的同类提示。 | [唯一失败句与十六进制](<anchors.stdout.txt#L8>)。较长的括号、字段名是**写出日志的格式串内容**，不是实际传入寄存器或执行函数调用。 |

全片精确小写字节检索：上述三段文字各 1 个起始；`t %s -cc load [` 针对 `0x53dc08` 的四行帮助不是按 `-cc load` 起始的独立串，两个 `load` 行分别在 `0x53dc43` 与 `0x53dcc5`。`-cc` 帮助中有 `get the current cc table addresses`，`-cs` 帮助 `0x53ee90` 也有相同读表措辞，但那是另一个选项，不能互借函数。3 个原文本表中的 `Usage: t` 点均不是 4 B 对齐；`-cc_reg` 也不是串边界，真正起点是 `0x562226`。

## 2. 数据区边界、字面和指针

- 锚点位于长文本/数值材料中。`0x52fe50` 已是非 ASCII 的递增数值，之后有 `0x530000..` 与 `0x534000..` 两组递增数值；`0x534000` 起首个 12 个 LE float 为 `0.067500, 0.154533, 0.346179, 0.770492, 1.697252, 3.707040, 8.015799, 18.531879, 42.064323, 93.629768, 207.261795, 452.528076`，两相位的 84 个连续 u32 均逐项上升。约 `0x5366a0..0x539cb0` 可见长整数组和重复小界值，随后是 ASCII 字符串和浮点数据。整数串 `R2Y…`、色名 `RED / GREEN / BLUE`、随后直接出现 `Usage: t %s -qv…`。**不能把 `0x52fd20` 或 `0x534000` 一类数据按首个像指令、像 BL 的字当作执行流。**
- [精确大小、边界复核](<audit.stdout.txt#L356>)给出 4 B 对齐 u32 的查找结果：对 `0x53dc08/0x53dc46/0x53dc80/0x53dcc8/0x53f250/0x53f26c/0x53f272/0x53f2b2/0x562221/0x562226`，这些“原字值”或 `*2` 或 `|0x80000000` 的 4 B 对齐指针候选列表为空。这不等于已穷举任意移位、压缩/运行期重建、运行时基址或解引用。`0x52d844` 附近确有高 2 位 `11` 的对齐有序表，说明有索引/指针候选数据，但本片未建立到 cc 文本的结构。`0x540e34..` 的 `thres1`、`thres2` 等是正文和括号，不是跳转记录。
- `0x52a950..0x52c949` 是以 NUL 分隔的 `[ERROR]` 日志模板群，与大量 `AMP_img_*_cmd` 名。相邻 `0x52d7e8..` 有其它表，但未查到与 cc 失败句或命令页相连的查表边。模板的原片存在只证明其值；`G_data.cc_reg` 的字段地址/大小、哪个寄存器或文件在成功时读，仍未给出。

## 3. 真正的机器码窗口与缺口

- 运行 `probe.py dis 0 0x53c0f6 0x480 arm` 的原样留存见[以文本起点作探针的样本](<arm-island.txt#L1>)。用 `0x53c0f6` 起连续解码的头条仍是 ASCII/伪指令，因此不能称它是入口。整段结果没有建立可信 `PROC` 边界；即便其中出现 `mov`、`blx` 等 ARM 字面形状，也尚未证明其入口、前驱与返回/调表链。相反，`0x52fd20` 开始的一段被 Capstone 当 Thumb 在几条里即易显示普通指令/伪 `bl`，与紧随的递增梯度、随后文本结构冲突：[原始字表](<audit.stdout.txt#L342>)与[快照页首](<snapshots.txt#L1>)用于辨明这一点。不能在这些位置选一个“最像函数”的起点。
- 本次查看的字符串所在长灰区未发现一个可闭合的选项调度入口，未观察到直接以 `-cc_reg` / `-cc` 的完整原地址作比较的操作数；“找不到”限定于已呈现的字节/符号和有限探针，不声称不存在其它映射。辅助 `Usage: t` 列表见[输出](<audit.stdout.txt#L213>)，提示帮助文本可被共享格式串引用（如 `Usage: t %s` 的第一长表附近），不能据字符串物理相邻证明被同一调用。
- **缺口**：① 产生命令行并把实际 argv/argv[i] 送到 `-cc`/`-cc_reg` 比较者的入口；② 对 `-cc_reg` 和 `-cc` 的真实 `strcmp`/`memcmp` 或散列/跳表以及其分支；③ 写/读 `cc_reg` 或当前通道表的函数、表和参数；④ 到达 `0x52a950` 错误格式的打印调用及 `AMP_img_sensor_cmd` 成功/失败边；⑤ `0x53f26c` 等文本的引用究竟是数据模板捕获还是运行期 `%s` 格式实参。保守的最窄下一步：从独立的调用/参数点证明 `argv` 来源，沿 `printf` 的格式实参或 `memcmp` 的第一参数追到上述文本，勿从梯度数值中断片重新开始 CFG。

## 4. 复核操作

[audit.py](<audit.py>)仅读原片作字符串、对齐 u32、边界/浮点/原字节运算，不导入/执行固件。[probe.py](<probe.py>)只让主机 Capstone 5.0.7 解码已指定的原始字节窗口，`skipdata` 不补洞也不把字节升格为入口；不做动态执行/仿真、无 ARM/固件运行、无设备访问、无重定位、无写回。可分别重跑：

```powershell
$PY = 'C:\Users\yp\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
# 从工作目录 D:\360行车记录仪 运行；输出只落到分析目录
& $PY -B analysis\static_deep_code_shell\audit.py
& $PY -B analysis\static_deep_code_shell\probe.py strings
& $PY -B analysis\static_deep_code_shell\probe.py dis 0 0x53c0f6 0x480 arm
```

审计指针/原片 SHA 及 `phase` 检查等可见于[审计输出](<audit.stdout.txt>)；可执行文件退出成功对应本目录[审计退出 0](<audit.exit.txt>)、[锚点退出 0](<anchors.exit.txt>)及[解码退出 0](<arm-island.exit.txt>)；重定向 stderr 为空（[审计错误](<audit.stderr.txt>)、[锚点错误](<anchors.stderr.txt>)、[解码错误](<arm-island.stderr.txt>)）。`snapshots.txt` 是另行采集的字节窗口快照，其中**出现伪指令/假候选并不计作有效链**。`attempt-stage0.*` 保留初次运行所得实际退出及输出（其 UTF-16 输出是 Power Shell 重定向结果，不是独立 Python 错误）；不把它或早期失败的字段长度检查当作最终结果。只在本次目录留操作性记录，不改原片或既有证据。
