# T3｜J501/A7LS：UBI/UBIFS 能否完整解出可校验文件系统树

**判定：完整解出。** 仅对原片 `analysis/j501_parts/A7LS-Firmware.bin`（48,369,664 B，SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`）作只读字节解码与整数算术；未运行、加载、仿真固件或 ARM，未挂载、访问设备、刷写或生成镜像，未改原片及任何既有报告。判定是**离线字节层面的完整可校验树**，不等于实机挂载/启动成功。

关键根因（两处旧算术错误，均为本次独立复算发现）：
1. `UBI_LAYOUT_VOLUME_ID = UBI_INTERNAL_VOL_START = 0x7FFFFFFF - 4096 = 0x7FFFEFFF`，**正是片上的 `0x7fffefff`**；`WAIST23-UBI-IDENTITY-AND-VOLUMES.md` 把它写成 `0x7ffff000` 并据此判“无标准 layout 卷”，是常量算错。
2. 卷 0 的 LEB→PEB 不是恒等映射，而是 **PEBidx = LEB + 2**（卷 1 为 `LEB + 177`）；`WAIST25/26` 用 `0x1660900 + LEB*0x20000 + 0x800` 直址读根，因此偏移 2 个 PEB（0x40000）而看到 `0xFF`。

---

## 1｜UBI 层：标准 UBI 卷布局有效（已证）

参照 `analysis/rewrite23_ubi_vtbl/refs/drivers__mtd__ubi__ubi-media.h`、`io.c`、`scan.c`、`vtbl.c`（Linux v2.6.38 公开源码副本）。CRC 公式：`~zlib.crc32(data[:60], 0) & 0xFFFFFFFF`（即 Linux `crc32(0xFFFFFFFF, buf, 60)`，不回终值异或）。

### 1.1 EC / VID 头
- EC 头共 **190** 个，首 `0x1660900`、末 `0x2e00900`，等差 `0x20000`（131072 B）。首枚原字 `0x1660900`：`55424923 01 000000 0000000000000000 00000200 00000800 392850c7`（`UBI#`、version=1、ec=0、`vid_hdr_offset=512`、`data_offset=2048`、`image_seq=0x392850c7`=958943431），尾 4 B `9cc72860` 与 `[p,p+60)` CRC 相符。
- 190 个 EC 的 60 B 域 CRC 与 190 个 VID（位于 `PEB+0x200`）的 60 B 域 CRC **全部相符，0 失败**；全部 `version=1`、`ec=0`、`image_seq=0x392850c7`、`copy_flag=0`、`data_size/used_ebs/data_pad/data_crc/sqnum=0`。
- VID 原字示例：
  - layout LEB0 `0x1660b00`：`55424921 01 01 00 05 7fffefff 00000000` + CRC `b82564a8`（vol_type=1 dynamic、compat=5 `UBI_COMPAT_REJECT`、vol_id=`0x7fffefff`、lnum=0）。
  - layout LEB1 `0x1680b00`：同头 `vol_id=0x7fffefff`、`lnum=1`，CRC `1bb34ce4`。
  - 卷 0 LEB0 `0x16a0b00`：`55424921 01 01 00 00 00000000 00000000` + CRC `73b1ab57`。
  - 卷 1 LEB0 `0x2c80b00`：`55424921 01 01 00 00 00000000 00000000` + CRC `fce98444`；卷 1 LEB12 `0x2e00b00`：`...00000000 0000000c` + CRC `03c47e10`。
- 卷内分布：vol 0 共 175 块 LEB 0..174（PEBidx 2..176）；vol 1 共 13 块 LEB 0..12（PEBidx 177..189）；`0x7fffefff` 共 2 块 LEB 0..1（PEBidx 0..1）；总计 190 块，无重复/缺号。

### 1.2 layout 卷身份（纠正 WAIST23）
`ubi-media.h:304-313` 明载 `#define UBI_INTERNAL_VOL_START (0x7FFFFFFF - 4096)`、`#define UBI_LAYOUT_VOLUME_ID UBI_INTERNAL_VOL_START`、`UBI_LAYOUT_VOLUME_TYPE UBI_VID_DYNAMIC(1)`、`UBI_LAYOUT_VOLUME_EBS 2`、`UBI_LAYOUT_VOLUME_COMPAT UBI_COMPAT_REJECT(5)`。片上两块 `0x7fffefff` 的 `vol_type=1/compat=5/lnum=0,1` 与之逐项吻合；`scan.c:999` 的 `vol_id != UBI_LAYOUT_VOLUME_ID` 分支不会把它们当 alien，`vtbl.c:811` 的 `ubi_scan_find_sv(si, UBI_LAYOUT_VOLUME_ID)` 正好命中。故**标准 layout 卷存在**，旧“alien / 不能断言标准 UBI 布局有效”的前提不成立。

### 1.3 卷表两份与 CRC
layout 卷数据起点 `PEB+0x800`：`0x1661100` 与 `0x1681100` 各存 128 条 ×172 B 卷表记录，两份逐字节相同，256 条记录 168 B 域 CRC **全部相符**（空记录为全零 + CRC `0x8c736521`）。非空仅索引 0、1：
- `0x1661100` / `0x1681100`：`00000115 00000001 00000000 01 00 0005 6c696e7578...`，`reserved_pebs=277`、`alignment=1`、`data_pad=0`、`vol_type=1`、`upd_marker=0`、`name_len=5`、名 `linux`、`flags=0`、CRC `0xc16e9b33`。
- `0x16611ac` / `0x16811ac`：`00000021 00000001 00000000 01 00 0004 70726566...`，`reserved_pebs=33`、名 `pref`、`flags=1`（`UBI_VTBL_AUTORESIZE_FLG`）、CRC `0x62162d22`。
- 实际映射块数 175/13 低于保留上限 277/33；这是保存配置与当前已映射块数的差别，不否定卷表自洽。

**UBI 层已证**：EC/VID 几何与 CRC、标准 layout 卷 ID/compat/LEB 数、两份卷表与全部记录 CRC 自洽，足以认定**标准 UBI 卷布局有效**（离线字节层面）。**未证**：MTD 擦除块尺寸/坏块/ECC 与运行态 `ubi_attach`；全部 `ec=0/sqnum=0/copy_flag=0` 表明这是静态出厂映像，不是运行磨损后的状态。

---

## 2｜UBIFS 层：可校验完整目录/文件树（已证）

参照 `analysis/rewrite21_ubi/refs/fs__ubifs__ubifs-media.h`、`key.h`、`sb.c`、`master.c`、`misc.h`、`tnc_misc.c`。键长 `UBIFS_SK_LEN=8`（`sb.c:89`），分支长 `UBIFS_BRANCH_SZ(12)+8=20`，索引节点长 `28+20*child_cnt`；键比较按 `(u32[0], u32[1])` 字典序（`key.h:keys_cmp`）；R5 哈希见 `key.h:key_r5_hash/key_mask_hash`。

### 2.1 超级块（type6，4096 B）
- 卷 0 `0x16a1100`（PEB2=LEB0，SQ 9007，CRC `0x0421bf2d`），`p+24..127`：`key_hash=0(R5)`、`key_fmt=0(simple)`、`flags=0`、`min_io_size=2048`、`leb_size=129024`、`leb_cnt=175`、`max_leb_cnt=2048`、`max_bud_bytes=8388608`、`log_lebs=5`、`lpt_lebs=2`、`orph_lebs=1`、`fanout=8`、`lsave_cnt=256`、`fmt_version=4`、`default_compr=0`、`time_gran=1e9`、`uuid=931823d343944c7986c13e355ad2a0cb`。按 `validate_sb`：`min_leb_cnt=1+2+5+2+1+3+6=20<=175`、`main_lebs=164>=9`、`max_bud_bytes` 在界内，几何合格。
- 卷 1 `0x2c81100`（PEB177=LEB0，SQ 4，CRC `0x7f97cd6d`）：`leb_cnt=13`、`max_leb_cnt=35`、`log_lebs=4`、`lpt_lebs=2`、`orph_lebs=1`、`fanout=8`、`default_compr=1`。按同式 `min_leb_cnt=19>13`，**卷 1 SB 不满足严格 `validate_sb`**（见 2.7），但其索引树本身仍完整可校验。

### 2.2 主节点（type7，512 B）与根解析
四枚 MST 的 512 B CRC 均相符，组间除 CRC/SQ 外逐字节相同（同组高 SQ 优先）：
- A 组 `0x16c1100`(SQ 9008)、`0x16e1100`(SQ 9009)：`highest_inum=1005`、`cmt_no=0`、`flags=2(UBIFS_MST_NO_ORPHS)`、`log_lnum=3`、`root_lnum=174`、`root_offs=64480(0xfc00)`、`root_len=68`、`gc_lnum=172`、`ihead_lnum=174`、`ihead_offs=65536`、`index_size=193576`、`leb_cnt=175`。按 VID 映射 `LEB174 -> PEBidx176`，根落在 **`0x2c70ce0`**（`0x1660900+176*0x20000+0x800+0xfc00`）；`ihead` 落 `0x2c71100`，为 `0xff`（索引头尾部未写区，正常）。
- B 组 `0x2ca1100`(SQ 5)、`0x2cc1100`(SQ 6)：`highest_inum=64`、`cmt_no=0`、`flags=2`、`root_lnum=12`、`root_offs=0`、`root_len=48`、`ihead_lnum=12`、`ihead_offs=2048`、`index_size=48`、`leb_cnt=13`。`LEB12 -> PEBidx189`，根落 **`0x2e01100`**；`ihead` 落 `0x2e01900`（`0xff`）。
- 对应 CS 节点 `0x1701100`(SQ 9010，卷0 LEB3:0)、`0x2ce1100`(SQ 7，卷1 LEB3:0)，type10、CRC 相符、`cmt_no=0`。

### 2.3 索引节点（type9）：CRC、键序、分隔键全部成立
- A 根 `0x2c70ce0`：`31181006 400ebd88 2e23000000000000 44000000 09 00 0000 0200 0400`，CRC `0x88bd0e40` 相符；`child_cnt=2`、`level=4`；20 B 分支 `(lnum,offs,len,key8)`：`(174,64136,188, 01000000 00000000)`、`(174,64328,148, 4d010000 1a000020)`，键 `(1,0) < (333,0x2000001a)`，严格递增。
- B 根 `0x2e01100`：CRC `0x7532a597` 相符；`child_cnt=1`、`level=0`；分支 `(10,0,160, 01000000 00000000)` 指向根 inode。
- 从 A 根递归遍历得 **1,011 个 type9 索引节点**（根 1 + 子 1,010；level 分布 4:1、3:2、2:14、1:111、0:882），与全片 CRC 有效的 type9 总数 1,011 完全一致；**0 个 CRC 失败、0 个长度不符、0 个键序违例、0 个分隔键不符**。全树中序 7,054 个叶键严格递增且无重复。

### 2.4 DENT 节点（type2）：标准布局、R5 哈希、父子关系
标准 v2.6.38 布局为 `ch(0..23) + key[16](24..39，简单键占前 8 B、后 8 B 全零) + inum(40..47) + padding1(48) + type(49) + nlen(50..51) + padding2(52..55) + name(56..)`。旧报告把 `type/nlen/name` 误算成 `+52/+54/+60`（多加了 4 B），才判“非标准”。
- 实例 `0x18011a0`（`/home/default`，len 64，CRC `0xa553ab19` 相符）：`+24..31 = 41000000 08d9ed45`（父 65，R5 `0x45edd908`），`+32..39` 全零，`+40..47 = 4200000000000000`（目标 inum=66），`+48..55 = 0001070000000000`（type=1 DIR、nlen=7、padding=0），`+56 = "default\0"`。即旧图把 `+40` 当父号确属方向颠倒，正确语义是 **`+24` 为父键、`+40` 为目标 inum**（与 `WAIST23-DIRECTORY-PARENT-RETRACTION.md` 一致）。
- 全树 941 条 DENT 逐条核验：`+32..39` 全零、`padding1/padding2` 全零、`nlen=len(name)`、NUL 结尾、`len=56+nlen+1`、`type` 与目标 inode `mode>>12` 全部一致（REG 405 / DIR 125 / LNK 411 中的 411 条链接）、`key[1]` 高 3 位 = 2（`UBIFS_DENT_KEY`）、低 29 位 = `r5(name)` **941/941 相符**；941 个 `(parent,name)` 无重复，941 个父号与 941 个目标号均存在于 inode 集合。

### 2.5 inode / data 节点与完整目录树、实际文件内容
- 全树 **942 个 inode 节点**（type0，key `(ino,0)`）与 **5,171 个 data 节点**（type1，key `(ino, (1<<29)|block)`，`compr_type=0` 无压缩，`+46..47=0`），CRC 全相符，叶键与父分支键 100% 一致。
- 以 inode 1 为根（inode 节点 `0x2c0c1a0`，SQ 7996，CRC `0xfdc6cac5` 相符：`mode=0x41ed(0755)`、`nlink=18`、`size=1248`、`creat_sqnum=1`），沿 `(parent, name) -> inum` 展开：**942/942 个 inode 全部从根 1 可达，无孤立节点、无环**，得到 126 个目录、405 个普通文件、411 个符号链接。
- 根目录 `/` 的 17 项：`bin(752) dev(876) etc(879) home(65) lib(68) linuxrc(936) mnt(855) oem(875) opt(856) pref(746) proc(747) root(748) sbin(938) sys(937) tmp(850) usr(146) var(857)`。
- 405 个普通文件按“inode 内联 `data_len` + data 节点 4096 B 块（缺块为零洞）”重建，**405/405 大小与 inode `size` 精确相符**，合计 20,059,407 B。实例：
  - `/etc/passwd`：DENT `0x2be6c90`（键 `6f0300002efab04e`：父 `0x36f`=879、R5 `0x0eb0fa2e`；`+40` 目标 893），inode `0x2be6bf0`（`mode=0100644`、`size=596`），data `0x2be6968`（596 B），内容 `root:x:0:0:root:/root:/bin/sh\ndaemon:x:1:1:daemon:/usr/sbin:...`，SHA-256 `16cd77a47698d4929643f7fc...`。
  - `/bin/busybox`：DENT `0x2bc5018`，inode `0x2bc4f78`（`mode=0104755`、`size=937400`），首 data `0x2ad8780`（4096 B），内容以 `\x7fELF\x01\x01\x01` 起，SHA-256 `7aaf664f79d84813d94ecd10694e72938ce753fad32aeb6c63ab1679095045b1`。
  - `/lib/libc-2.17.so`：ino 71，size 1,254,532，ELF 头可读，SHA-256 `b64dea9496594108bab67440...`。
  - `/etc/TZ`：data `0x2be9600` 内容 `MST7MDT\n`；`/sbin/init`：inode 内联 14 B（符号链接 `../bin/busyb` + 前导 `0x0000`）。
  - 稀疏文件仅 2 个：`/usr/lib/libfuse.so.2.8.7`(ino 255，缺块 25..31)、`/usr/local/bcmdhd/mfg_fw_apsta.bin`(ino 464，缺块 52)，缺块合计正好等于 `inode size - 实存字节数`，按零洞补齐后仍精确匹配。

### 2.6 卷 1（`pref`）最小树
根 `0x2e01100` → 分支 `(10,0,160, key(1,0))` → inode `0x2dc1100`（`mode=0o40755`、`nlink=2`、`size=160`、`creat_sqnum=1`），CRC `0x5986f66a` 相符；无 DENT、无 data，是空根目录。

### 2.7 已证与未证的界线
- **已证**：UBIFS 节点线格式/CRC、B-tree 分隔键与全局键序、键哈希、DENT 目标/父语义、inode 模式、目录可达性、文件内容（离线字节重建）。
- **未证／保留差异**：(a) 卷 1 SB 的 `leb_cnt=13 < validate_sb` 要求的 19（其最小树仍 CRC 成立，但严格挂载几何不合格）；(b) A 组 MST 五数和 `21,167,584` 比按 SB 的主区 `164*129024=21,159,936` 多 7,648 B（`free+dirty+used=20,966,360` 未超界，该项统计范围待核）；(c) `min_io_size` 与真实 MTD 的一致性、LPT/日志回放、UBI 运行态 attach、坏块/ECC、内核装入与实机挂载均未证；(d) 卷 1 在卷 0 的 `/pref` 存在同名目录，但两者运行时挂载关系仅属合理推测，非字节证据。

---

## 3｜三选一判定与已撤回结论的关系

**判定：完整解出（可校验的 UBI/UBIFS 文件系统树，含具体文件名与文件内容）。**

| 既有结论／撤回项 | 本次独立核结果 | 关系 |
|---|---|---|
| `WAIST23`：“保留卷 `0x7fffefff` ≠ 标准 layout `0x7ffff000`，不能断言标准 UBI 布局有效” | `0x7FFFFFFF-4096=0x7fffefff`；compat=5、dynamic、2 LEB、两份卷表 CRC 全对 | **纠正常量算术错误**；保留“未证实机 attach”的边界 |
| `WAIST25/26`：“MST 根位于 `0x2c30ce0`/`0x17e1100`，实见 `0xFF`，无有效根” | 按 VID 映射 `LEB+2`，真正根在 `0x2c70ce0`/`0x2e01100`，均为 CRC 相符的 type9 | **纠正 LEB→PEB 恒等假设**；`ihead` 为 `0xff` 仍成立，但它不是根指针 |
| `static_round23_report`：“20 B 分组失效、相邻键顺序不符参照布局” | 20 B = 12 B 分支头 + 8 B `UBIFS_SK_LEN` 简单键；按 `(u32[0],u32[1])` 比较，全树 1,011 索引严格递增 | **撤回旧否定**；旧比较把 8 B 键拼成 LE u64，令类型位压过 inode 号 |
| `rewrite23_dent_layout`：“`+52 type/+54 nlen/+60 name` 不符标准布局” | 标准结构实为 `+48 padding1/+49 type/+50 nlen/+52..55 padding2/+56 name`，941/941 相符 | **纠正旧报告对标准结构的偏移求和**；不是固件私有布局 |
| `WAIST23-DIRECTORY-PARENT-RETRACTION`：“+40 是目标 inum 不是父，旧父边树撤回” | 确认 `+24` 父键、`+40` 目标 inum；旧图“941 parent/73 children/根 1 未接通”方向错误，新树从根 1 连通全部 942 inode | **保留字段语义撤回，并以已验证树取代**；不再沿用旧父边树或“根下原样”说法 |
| `static_round24_report`：“有效根、日志、普通节、文件未闭合” | 有效根、索引、DENT、inode、data 及文件内容已闭合；仅运行态挂载与 SB 几何差异保留 | **T3 在字节层闭合文件系统树**，不扩展到实机恢复或刷写 |

复现要点（纯只读整数算术）：以 `0x1660900` 起每 `0x20000` 解析 EC/VID，CRC=`~zlib.crc32(p[:60],0)&0xffffffff`；用 `vid_hdr` 建 `vol_id/lnum -> PEBidx`；读 MST `root_lnum/root_offs/root_len`，按 `(lnum,offs)` 映射并校验 24 B 头 CRC；type9 以 `28+20*child_cnt` 解析分支并递归校验键序与叶键；DENT 从 `+56` 取名、验证 R5 与 `+40` 目标，data 从 `+48` 拼块。
