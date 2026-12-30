# R21／UBI｜按 Linux 2.6.38 官方 UBIFS 源核对，保留未闭合处

树 `tree-22686783e2164a4f / fs-contract`，未另获共享子任务 ID。仅只读[原片](<../j501_parts/A7LS-Firmware.bin>)和既有报告，只写 `analysis/rewrite21_ubi`。本轮 SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24c4c5c677268dad`，48,369,664 B。未运行/加载/仿真固件或设备，未生成/挂载/刷写镜像。只作固定字节、标准头解包、整型和主机 CRC 运算；没有根据结果写回任何数据。

## 1｜依据不是凭印象：版本、头文件与计算链

原片 `0xad1f00` 的可读 NUL 终止串为 `Linux version 2.6.38.8 (root@ubuntu) (gcc version 4.7.3 (Sourcery CodeBench Lite 2013.05-24) ) #1 PREEMPT …`；`0xb63af7` 起的 UBIFS 日志、`0xae321c`、`0xae3294` 一带的 `init_constants_early`、`ubifs_check_node` 等符号名不是由根目录名推测。它们提供设备内核版本及 UBIFS 存在证据，不是线上源码的哈希。

**标准源资料**：本轮网络工具失败后，通过可访问的 GitHub 内容 API 读取 torvalds/linux，官方 `v2.6.38` tag 解引用到 `521cb40b0c44418a4fd36dc633f575813d59a43d`。[tag与PGP注释](refs/github-tag-v2.6.38.json)与 [fs/ubifs 目录的该版本](https://github.com/torvalds/linux/tree/521cb40b0c44418a4fd36dc633f575813d59a43d/fs/ubifs)可复核。官方 v2.6.38.8 tag 未取得，下面不能冒称已经下载了 2.6.38.8 专属源码；用经确认版本的 UBIFS 4 结构/函数解释已取得内核 2.6.38.8 的样本，另属标准兼容推断。没有安装工具或运行校验的代码。`mkcrc32.c` 请求 404；实际内核 CRC 路径是 `fs/ubifs/io.c` → `include/linux/crc32.h` 的 `#define crc32(seed,data,length) crc32_le(...)` → `lib/crc32.c`。

**标准结构按官方名字及序，不用含指针的主机 struct**：`struct ubifs_ch` 共 **24 B**，`magic`+0、`crc`+4、`sqnum`+8(8 B)、`len`+16、`node_type`+20(**u8**)、`group_type`+21(**u8**)、`padding[2]`+22；`group_type` 是标准成员，实际 `+20` 为 `06/07/05/02`，`+21..23` 零，并未把 +24 的位并进 type。`struct ubifs_sb_node` 是 packed 全结构 **4096 B**，`padding2[3968]` 到末界。`struct ubifs_idx_node` 为 24 B 头、u16 `child_cnt`+24、u16 `level`+26、零长 `branches[]`+28；`struct ubifs_branch` 为 `lnum`+0、`offs`+4、`len`+8、`key[]`+12，固定部分 12 B。`SIMPLE_KEY_FMT=0` 时 `key_len=8`，每 branch **20 B**，所以索引总长是 `28 + (12+8)*child_cnt`。版本 4 的 `key_hash=0` 是 R5；SB 的 `jhead_cnt` 为不包含 2 个非数据头的计数，见 `sb.c:606`、`super.c:575,583–594`、`misc.h:258–260`。

**CRC 必须保留种子/终值与对齐的差别**：标准 `io.c:138–145` 和 `:252–253` 是初值 `UBIFS_CRC32_INIT=0xFFFFFFFFU`，在逻辑 `len` 所指的 **`buf+8`、`len−8` B** 上调用 raw `crc32_le`（不另取 32 位反）。`io.c:123–131` 用 `ch->len` 表示完整逻辑长度，`io.c:173–197` 和 `:255–258` 的处理区分逻辑节点与写对齐的尾部；不能把实际可见零尾或 0x20 的对齐包络当逻辑 CRC。标准写的 `~` 在链式初值/终值的位置错误会从终点倒推出一组“正好相同”的数，不能据此称不同标准。

[实际核验表](checks.json)由 [只读脚本](check_ubi.py) 取得。下列「unshifted」是 `zlib.crc32(B[p+4:p+n])` 的参考值（归零初值/终值），**不是** `crc32_le` 返回值；即和 raw 标准互为 CRC32 共轭，必须有 `~`，不是算术相反。zlib 的另一种初值域不能直接传 UBIFS 的 `~0` 种子；本轮在独立位级函数对 `'123456789'` 也测得正确的完整 CRC `0xcbf43926` 的初/终语义。此处只确认过数值匹配的链，不声称已对固件内核 `.text` 逐指令验算。

| 原片起点 | 标准外壳 | 正确范围的 raw seed-FF（等于存储低端字） | 同范围无初值/终值变换的 zlib 参考 |
|---|---|---|---:|
| SB A `0x16a1100` | n `0x1000`, type 6 | `0x041cbf2d` | `0xfbe340d2` |
| SB B `0x2c81100` | n `0x1000`, type 6 | `0x7f97cd6d` | `0x80683292` |
| A1 `0x16c1100`、A2 `0x16e1100` | n `0x200`, type 7；sqnum 9008/9009 | `0x58777639` / `0x54478324` | `0xa78889c6` / `0xabb87cdb` |
| B1 `0x2ca1100`、B2 `0x2cc1100` | n `0x200`, type 7；sqnum 5/6 | `0x1a664743` / `0x0e375864` | `0xe599b8bc` / `0xf1c8a79b` |
| `0x18011a0` / `0x1801280` 普通目录叶 | n `0x40` / `0x3c`, type 2 | `0xa553ab19` / `0x452046ea` | `0x5aac54e6` / `0xbadfb915` |
| `0x16c1300`,`0x16e1300`,`0x2ca1300`,`0x2cc1300` | n `0x1c`, type 5 | 四枚均 `0xee0edeef` | 均 `0x11f12110` |

**对旧实现的精确纠核**：R9/R20 的 `~zlib.crc32(B[p+8:p+n])` 使用归零种子。它在前六枚全头恰好和 raw seed-FF 相等，这符合该函数族的 CRC 线性初值/终值关系，**不是说标准种子是 0**。普通目录叶、索引后 type 5 同样能对上这二者。两者不同是计算工具接口的互补；若错误地在 `zlib.crc32` 的 raw 结果上再取反，A/B 会是 `0xfbe340d2`/`0x80683292`，索引为 `0xa78889c6`/`0xabb87cdb`/`0xe599b8bc`/`0xf1c8a79b`，**均不符存储**。R20 通过的数学关系保留，其“候选范围”到本轮才由标准 `node_len` 和 `ubifs_check_node()` 明文确定。上述前六枚正确域内 `p+8..p+0x20` 的长度反标 CRC 均不同于完整值（如 A 是 `0x7b0279a9`），因此不会再把短窗当逻辑节点整个 CRC。短窗后零填充仍影响 CRC。

## 2｜SB：为什么 `p+72`、`p+140` 不是另一套同版字段

按官方序列计算：`p+8` 是共同 `sqnum`，`p+24` 后的 `padding+key_hash+key_fmt` 独立，`p+32` 才是 `min_io_size`；`p+64` 是 `orph_lebs`，不是 root inode（源码 `sb.c:483–490` 固定参数 `UBIFS_SB_NODE_SZ` 亦为 4096；`super.c:2135,2169` 编译期检查）。`p+72` 是 **`fanout`**，`p+76` lsave 计数，`p+80` 写入格式，`p+84` u16 压缩类型，`p+124` R/O compat。`cmt_no`、`last_commit_lnum`、`root_inum` 不在 SB 结构中；检查官方 `ubifs_mst_node` 才见 `highest_inum`、64 位 `cmt_no` 等计数字段，且 MST 头的外壳 type 是 7、SB 是 6。R9 的 mislabeled SB `cmt_no=p+116=0/1` 恰是 **16 B UUID 的前 4 B**，`p+140` 的 35/12 落在 UUID，不是 MST `cmt_no` 或 `last_commit_lnum`。二者与旧位置相符的数值只用于纠名，**不视为这两种字段存在的证据**，也不再以“另一字段 p+72/p+140”解释两 SB 差异。R20 对 p+116/p+140 分开的对象已保留；本轮进一步证明其真正含义，未覆改其他轮报告。

| 官方成员（相对 p） | A | B | 本轮解释 |
|---|---:|---:|---|
| `key_hash`+26 / `key_fmt`+27 / `flags`+28 | `0 / 0 / 0` | `0 / 0 / 0` | R5，simple key，无 BIGLPT 标志；无混淆的 `format_version` 来源 |
| `min_io_size`+32 / `leb_size`+36 | `2048 / 129024` | `2048 / 129024` | `0x800 / 0x1f800`，真字段偏移不是 +72/+76 |
| `leb_cnt`+40 / `max_leb_cnt`+44 | `175 / 2048` | `13 / 35` | A 三小值不是只在 +72；B 也不是此前按整数平移记录的那组 |
| `max_bud_bytes`+48 | `0x800000` | `0x7e000` | 8 B 原字，与 R9/R20 不同位置的值分开 |
| `log_lebs/lpt_lebs/orph_lebs` +56/+60/+64 | 5 / 2 / 1 | 4 / 2 / 1 | 此前 A 的 2/1/1 来自它的 +60/+64/+68 序列 |
| `jhead_cnt`+68 / `fanout`+72 / `lsave_cnt`+76 | `1 / 8 / 256` | `1 / 8 / 256` | 核对源 `sb.c:606` 的额外 2 个；不把 +104 当 jhead |
| `fmt_version`+80 / `default_compr`+84 | `4 / 0` | `4 / 0` | 可见线上版本、默认不压缩 |
| `rp_uid`+88, `rp_gid`+92, `rp_size`+96 | `0,0,0` | `0,0,0` | 按标准不套用先前错位；A/B UUID 前独立字为零 |
| `time_gran`+104 | `1000000000` | `1000000000` | 合法边界数，不是写在 +136 的字段 |
| `uuid`+108..124；`ro_compat_version`+124 | `931823d343944c7986c13e355ad2a0cb`；0 | `41a64f1673a04b0fa727f8f8cd6391cb`；0 | 两种 UUID，**不预认是同一 FS**；`p+116` 是 UUID 第 9–12 字节，非 cmt；`p+140` 经 SB 结构末界 `p+0x1000` 仍在头内零区，不是 UUID 的一部分 |

**SB 不能因外壳正确就认作可工作提交**：按 `sb.c:371–463` 的几何检查，A 的 `main_lebs=164`、`max_bud_bytes=8,388,608` B，超出合法范围 `[3*129024, 164*129024]=[387,072, 21,159,936]` B 的上限。B 的 `main_lebs=5`，其 `max_bud_bytes=516,096` B 在 `[387,072,645,120]` B 内；但 B 的 `leb_cnt=13` 低于 `1+2+4+2+1+8=18`，A 的 `leb_cnt=175` 达到 `1+2+5+2+1+8=21`。**不是挂载测试或对设备卷大小/实际 I/O/hash/UBI 卷表的否定**；未进入实际卷扫描/恢复/扩容，B 的卷大小未变成可替换几何。无镜像/实际 UBI 打开数据，`fmt_version=4` 与 key hash 只是结构值，不能替代本机 `validate_sb` 及 UBI 层连接；不判定元数据坏的真实原因，不写回修复，保留此前“不选 A/B、不进行修复”的限制。

## 3｜四枚 type 7：外框通过，内层不能借短窗/错位字段认证

此轮纠了 R9/R20 的关键坐标：官方 `branches[]` **从 p+28 起**，第一项在 `p+28..47`；它名下的 `key` 在 `p+40..47`，不是 R9 所写 `p+36` 的 `zbr` 对象。标准 `child_cnt` 在 **p+24** 的低 2 字节，`level` 在 **p+26** 的低 2 字节。实际四枚的 `p+24=p+26=p+28=p+30=p+32..35=0`，故**按标准恰好是 `child_cnt=0`、`level=0`，首个 branch 的 `lnum=0`、`offs=0`、`len=1005（A）/64（B）`**。全 A/B 的 `p+36..511` 并非都独立有效索引字段；`0x3ed/0x40` 作为单字可读，却不能把高位 word 的 `+24` 附近单独改名为 `child_cnt`、再叫 `padding`。

官方 `misc.h:258–260` 用 `child_cnt=0` 得到 **28 B**（`UBIFS_IDX_NODE_SZ + 20*0`）；内核实际调用 `read_znode()` 以调用者 `len` 传 `ubifs_read_node()`，`io.c:718–719,806` 按 `ch->len` 检查；`super.c:575–580` 的索引范围 `min_len` 由 `init_constants_sb()` 在已知 key 长度时补为至少一个 branch。**这里要交付的是标准与固件读法冲突**：固件四枚看起来是外壳 512 B，内层按标准既不满足 512 B 内完整七项结构的算术，也不能以“1005/64 是标准 children 数”证明有效。零值后非空区、非零计数不能被标准解析器跳过；不把它称为已成功的标准零项索引，更不把外壳 CRC 正写成“索引 CRC 坏”。`read_znode()` 对长度和 `ubifs_check_node()` 的 type/length 校验由调用者/标准路径处理，不声称该样本被实际加载过。

另重算表明：**R9 的 `n=0x200, type=7` 只来自共同头 `p+20` 的原值 7**，正常标准 type 是 u8，用 `LE32(+20)&0x3f=7` 读出只是附带的低字运算；不能使 `LE32(p+24)&0xff`（A `0x3ed` 的低字节 `0xed`，B `0x40` 的低字节 `0x40`）成为标准 `child_cnt` 按错误位置读出的低字节。A/B 两两的 `sqnum` 不是 35/0，实际是 9008/9009 与 5/6；R9 的 `key=p+8>>8` 出现相同十进制 `35/0` 仅是 64 位数左移的算术，不是标准 key（索引和 SB 的共同头不含 key 成员）。分支 `key` 是标准 `p+40..47` 的 8 B（**不是 p+36**）：四枚同一读窗全零，无法据此给四枚标准索引指定 `key=35/0`。这是内层未闭合的补充，未把 0 塞入旧字段。

## 4｜真目录叶与 type 5 能验证什么

无错位的标准头核验发现 `0x18011a0` 的 `n=0x40`、type 2，按 `p+8..p+0x40` 算得存储 CRC `0xa553ab19`；`0x1801280` 的 `n=0x3c`、type 2，按 `p+8..p+0x3c` 算得 `0x452046ea`，尾巴 8 个零填充字节不计入 CRC。R9 所记 `p+32,p+36,p+40=0`、`p+44/p+48/p+52=2/3/...` 读的是标准 `branches` 后的一项数据，而不是标准 `ubifs_ch` 的真正键；不能反推这两枚叶或四枚索引的树位置。这两枚 `default\0`/`ftp\0` 原名字与 CRC 共存，**仅说明该两枚普通叶的字节可核对**，不形成目录可达、路径或有效提交证据。

四枚后续 `type 5` 按标准是 `UBIFS_PAD_NODE`，不是 orphan：**名称更正**：官方枚举从 0 起为 ino 0、data 1、dent 2、xent 3、trun 4、**pad 5**、sb 6、mst 7、ref 8、**idx 9**、cs 10、orph 11（`ubifs-media.h:365–379`）。故 type 7 也不称标准 indexing；type 5 是标准短 padding 节点，`p+24` 的 `e4050000`（1108 B）是该节点 `struct ubifs_pad_node.pad_len`；CRC 28 B 结束 `p+0x1c`，后面零不是 CRC 域内容。`n=0x1c` 与 `pad_len` 合并后的零填充区属位置/容量语境，仍需实际 LEB 边界与记录扫描；此轮不宣称主 SQ、不把真实索引节点的后邻当作子指针或压缩流。`type 10` 是 CS，不再沿用 R9 的 DUP 命名；本轮不复核旧 DUP 偏移。

## 5｜交付边界与未决

1. **确定**：原片 SHA、Linux 2.6.38.8 内核报告串、公开 v2.6.38 源的具体结构枚举/偏置/长度/CRC 规则、两 SB 与四枚索引外框及标准字段原字和 CRC、4 个后续短类型 5 的头及长度、2 个固定普通目录叶 CRC。R9/R20 的 CRC 数学可保留；错误的根/主字段、`+72` 归属疑问、索引 `key=35/0` 和把 type 5/7 当 orphan/index 的旧标签予以纠正。
2. **不能据本轮宣称**：四枚内层按标准可验，SB 可识别为有效提交，空/零项的索引已对齐。标准计数/布局与这些零后非零区的矛盾，不能通过改字段、裁剪、猜测内层偏移或向内容补零解决。未证明多种损坏来源的成因；已知 CRC 值匹配，不以修数据获取匹配。**同版兼容性级别：外框/计量规则的部分兼容确认；该批 SB/索引的完整标准兼容未确认，索引内层有明确不符点，不能称可挂载或可恢复此提交。**
3. **未见而非否定**：未接入 UBI 卷表、EC/VID 有效提交、坏块实际标识、LEB 物理/逻辑映射或 PEB 页缓存；未解析主 SQ、完整索引树、orphan 集或目录路径。未取得设备 Linux 2.6.38.8 源码，不把 2.6.38 官方规则当已链接的二进制验收；不选物理地址、最大计数、UUID 或 CRC 为有效提交。历史候选 `key=counter>>8`、`p+116/p+140` 只保留为可复核反例，不能参与写回、重打包或刷机。

复现命令（只 CPU 解析，`-B` 不生成字节码，不改输入）：

```powershell
& 'C:\Users\yp\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe' -X utf8 -I -B analysis\rewrite21_ubi\check_ubi.py
```

[标准版本与固定 HTTP 来源](refs/github-tag-v2.6.38.json)、[头](refs/fs__ubifs__ubifs-media.h)、[校验处理](refs/fs__ubifs__io.c)、[superblock](refs/fs__ubifs__sb.c)、[索引读取](refs/fs__ubifs__tnc_misc.c)、[长度](refs/fs__ubifs__misc.h)等参照原文，以及 [原片对照表](checks.json)随目录保留。未输出映像、脚本不是解析器或挂载器，本轮在这里停止。
