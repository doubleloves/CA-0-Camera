# task-41｜高段文件节点：字节、组边界与未解目录边

树 `tree-dfca3662a408b95f / code-fs`。只写本目录，只读[原片](../j501_parts/A7LS-Firmware.bin)（48,369,664 B，SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`）和 [R23 目录项纠正](../rewrite23_dent_layout/REPORT.md)、[R25 主节点](../rewrite25_master/REPORT.md)、[R26 索引直址](../rewrite26_indexfix/REPORT.md)、[R29 重放源码](../rewrite29_source_scope/replay.c) 等旧证据。主机字节/整数计算；不运行、仿真或加载 ARM/固件，不访问设备，不挂载、解压、修字段或生成镜像。

## 结论：能证局部有叶，不证这些叶挂在哪条目录边之下

1. **方向反例可确认。** 旧池在物理 `+24` 是键低字、`+40` 是数值字；[R23](../rewrite23_dent_layout/REPORT.md#L7-L10) 已撤回把后者直接画成“其键对应的父目录”。本轮固定样本 `0x1ca79c0 cgi-bin`：`+24=147`、`+40=212`，高字 `0x566e2666` 的低 29 位 `0x166e2666` 等于该 ASCII 名的 R5；按标准键测试，低 29 位应当也是 `0xf66e2666`。因此“键低字=目标号”不是一般文字巧合，但任一列是否是**真正父键**仍须解出读路，不能据反例猜反向边。
2. **标准校验是反例，不是准入器。** [ubifs_validate_entry](../rewrite29_source_scope/replay.c#L460-L481) 用 `u16 nlen` 核 `len=nlen+57`、`name[nlen]=0` 和目标类型。固定九枚在 `+54..55` 的 `nlen` **全为 0**，实际名字及 NUL 位于 `+56`，例如 `video.cgi` 的 `n=66`、名字九字节；实际标准布局里的首名读成 `65 2e 63 67 69`，不是真实名。即使 `home/lib/cgi/cgi-bin` 的节点总长碰巧满足 `57+name_len`，仍无法作标准 dn 解包后通过这个验证器。**故不能拿普通 UBIFS 名替代原片查到的 `nlen`、版本、索引路径和类型。**
3. **补证的层级**：九枚有明确定位、零 padding、CRC 及实际名/哈希；并非整片 941 行均在本轮独立扫到或验证目标类型。沿用[旧池](../rewrite22_tree/floorplan.json)的 941 个固定记录窗口，逐行原字节/CRC/字段与表一致；四个文件编组共 25 枚固定叶的同窗字段亦复算。它们不证明活跃/完整版本或任一可选根，不授予标准挂载资格。

## 关键原字与可复核条件

下表数字为局部编号（不是本次认定路径）。`n` 是物理记录逻辑长；九枚的共同 `type=2` 是可读原字，不将其升格为目标 inode 类型。

| 原片物理起点 | 位于 `+56` 的 ASCII 显示名 | 实测长度 / `n` | `+24` 键低 / `+40` 数值目标 | `+28` 原高字 | `type:+52` / `nlen:+54` |
|---|---:|---:|---:|---:|---:|
| `0x1801360` | `home` | 4 / 61 | 1 / 65 | `0x419cc780` | 0 / 0 |
| `0x1b4bc10` | `lib` | 3 / 60 | 1 / 68 | `0x402697fa` | 0 / 0 |
| `0x1ca79c0` | `cgi-bin` | 7 / 64 | 147 / 212 | `0x566e2666` | 0 / 0 |
| `0x1ca35e8` | `video.cgi` | 9 / 66 | 212 / 213 | `0x48506569` | 0 / 0 |
| `0x1ca78e0` | `cgi` | 3 / 60 | 212 / 214 | `0x4023a0fa` | 0 / 0 |
| `0x18011a0` | `default` | 7 / 64 | 65 / 66 | `0x45edd908` | 0 / 0 |
| `0x29ffb60` | `default` | 7 / 64 | 654 / 655 | `0x45edd908` | 0 / 0 |
| `0x1804b78` | `libutil-2.17.so` | 15 / 72 | 68 / 69 | `0x42d66956` | 0 / 0 |
| `0x1811688` | `libnss_files-2.17.so` | 20 / 77 | 68 / 70 | `0x48a444ce` | 0 / 0 |

- 两枚 `lib` 的条目在 `0x1b4bc10` 和 `0x2429720` 各有不同 `+24/+40`（后者 146/147）。`lib/default` 的原高字、名字、总长可以一致，但其另两字段不同，不能据相同名字或共同 R5 判定唯一实例。
- **同名、同数值目标也不是目录边。** 固定池中 `libnss_files.so.2` 在 `0x196ed00` 是旧名 78→68；`libm.so.6` 在 `0x1955368` 是 74→68。本轮四组叶中 69/70 为独立编组，虽各自条目有 `+40=69/70`，**没有读 68 或 69 的目录 inode 来闭合这两对关系**，也不能把 68 指向 69 的明文解释成键。
- **同名内容不等于全局唯一。** 固定池中，`0x1971c78` 的名称在 `+56` 实际是 `modules.symbols.bin`，`0x1a1d5e8` 是 `modules.symbols`；两处均键低字 83，但数值字分别 86/128、高字分别 `0x41a7acf5/0x4be96ca9`。旧数据 `name` 列的短名不能替代这段原始字节；也不能据短名决定选中哪个记录，仍须核对活动版本、目标解释和读入入口。
- **标准遍历条件不成立。** [ubifs_tnc_lookup_nm](../rewrite21_ubi/refs/fs__ubifs__tnc.c#L1853-L1875) 先经底层的键查找，再比较 `nlen` 与名字；[read_znode](../rewrite21_ubi/refs/fs__ubifs__tnc_misc.c#L283-L359) 读取声明的 IDX 并逐分支解析 `br->lnum/offs/len`，在 `level==0` 再选类型/范围。分支到叶子不是正常 dent 迭代器先选名称或比 `+40` 的规则，且标准读节点要检查读入的 type 及长度。本片能证局部偏移的记录，尚未取得真目录迭代器自己的字面输入和取值，更未定位完整 TNC 路径、原厂版本读入或返回路径。

## 局部文件编组能与不能闭合的槽

四组叶起点/结束（半开）、CRC 等见[封存的新读数](raw_edges_check.json#L123-L171)。拼接按固定组和叶内数据块序 `0,1,…`；只核叶的共同头/CRC、零字段、段号与长度，**不是解出一个完整等价于原设计的可执行件**。其正文 `[p+48,p+n-12)` 已与四枚末叶的 `00 00 00 00 01 00 00 00 00 00 00 00` 尾标记分开算，以不暗中把标记算进文件字节：`libutil` 13,932 B、`libnss` 51,112 B、`video.cgi` 9,128 B、`cgi` 16,660 B。正文由每叶串接后算 SHA-256，末叶见 `0x1804acc / 0x18115d8 / 0x1ca3538 / 0x1ca7834`。ELF 魔数是四组静态检查的位置形状，不断言装入器接受这些私有节点或能运行。

**没闭合的边**：尚未确证 `+24` 就是该原厂索引/键，或 `+40` 是规范父字段；无活动根、目录 inode、提交/日志、实际 PEB→LEB 读映射。这些缺口不是“目录不存在”，也不是把普通 UBIFS 类型、名字哈希或数值重合当补丁。未做未采纳的 ARM 反汇编/控制流断点，避免从误当代码的字池或线性混扫推调用。`edge_readings.json` 是早先脚本已写出的中间摘要；`raw_edges.py` 的长断言在深入叶格式时失败，**不用于声称整套叶格式或目录文件读逻辑通过**。只取上述已直接核对的定点原字；不改旧报告、不生成可挂载东西。

## 实跑与退出

```powershell
$py='C:\Users\yp\AppData\Local\Programs\Python\Python312\python.exe'
& $py -X utf8 -I -B analysis/static_deep_code_fs/boundary_check.py
& $py -X utf8 -I -B analysis/static_deep_code_fs/node_readings.py
& $py -X utf8 -I -B analysis/static_deep_code_fs/raw_edges_check.py
```

- [boundary_check.py](boundary_check.py) 的[实际日志](boundary_check.log)/[退出码 0](boundary_check.exit)：九枚 CRC、定位、名/长度比较和 R5 反例通过；**exit 0 是反例成立，不是标准验证通过。**
- [node_readings.py](node_readings.py) 独立纯字节 CRC 与九枚 `+24/+40/+48/+56`，[实际输出](node_readings.log)，[退出码 0](node_readings.exit)；无字典/解码名称或字符串匹配。
- [raw_edges_check.py](raw_edges_check.py) 仅固定九枚/25 叶与尾标记，[实际输出](raw_edges_check.log)，[退出码 0](raw_edges_check.exit)，[JSON 摘要](raw_edges_check.json)。[check_edges.py](check_edges.py) 的[退出码 1](check_edges.exit)与 [raw_edges.py](raw_edges.py) 的[退出码 1](raw_edges.exit) **保留原样**，未改其日志；这两份不是验收结果，不把试错中的错误改写成片缺陷。
