# R23／UBI EC、VID、UBIFS 挂载的卷表｜静态字节核对

树 `tree-22686783e2164a4f / fs-contract`，未另获子任务 ID。只读固定[原片](<D:/360行车记录仪/analysis/j501_parts/A7LS-Firmware.bin>) 48,369,664 B，SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24c4c5c677268dad`；只写本目录，只做字节/主机 CRC 核验。未运行、仿真、加载固件，未访问设备、挂载、刷写、写回或建设备映像。下表偏移未注明进制时为十六进制；数值 CRC 除以 `0x` 前缀外均按十六进制。

## 1｜权威布局与自纠

只取 [Linux v2.6.38 tag](https://github.com/torvalds/linux/blob/v2.6.38/drivers/mtd/ubi/ubi-media.h) 同提交 `521cb40b0c44418a4fd36dc633f575813d59a43d` 的[结构定义](<refs/drivers__mtd__ubi__ubi-media.h#L115-L167>)、[VID 定义](<refs/drivers__mtd__ubi__ubi-media.h#L278-L325>)、[偏移/几何](<refs/drivers__mtd__ubi__build.c#L663-L776>)、[EC、VID 读取和校验](<refs/drivers__mtd__ubi__io.c#L650-L807>)与 [VID 校验](<refs/drivers__mtd__ubi__io.c#L858-L1053>)。这版 UBI 的对应源文件是 `scan.c`、`build.c`、`ubi-media.h`；不存在的 `attach.c/kbuild.c` 等 404 没被当作源。参考的是公开版本，不是对设备 2.6.38.8 专属实现已做二进制校验。

EC 前四字节 `55 42 49 23`，按大端 u32 为 `0x55424923`；VID `55 42 49 21`→`0x55424921`。`__be32/__be64` 的字段从字节转主机值，不是把字节倒写。**实测找到 EC 的起点是 `P+0`，不需要猜测位移；`P+0x200` 是该 EC 的 `vid_hdr_offset`，并非 EC 自身起点。** `P+0x800` 是 `data_offset`，是卷数据。

- EC 真实 64 B：`magic +0`、`version +4`、`padding1 +5`、**`ec +8`**、**`vid_hdr_offset +16`**（u32 大端，值 `0x200`）、**`data_offset +20`**（u32 大端，值 `0x800`）、**`image_seq +24`**（u32 大端，首片为 `0x392850c7`）、`padding2 +28`（32 B）、`hdr_crc +60`。EC 没有 UID、vol_id、lnum，也没有把 64 位 ec 改叫 image_seq 的依据。原始字段中 `image_seq` 已按源确切放置；它不能覆盖验证 UBI 的 `vol_id`、`compat` 或逻辑卷映射。
- VID 真实 64 B：`magic +0`、`version +4`、`vol_type +5`、`copy_flag +6`、`compat +7`、**`vol_id +8`、`lnum +12`**、**`data_size +20`、`used_ebs +24`、`data_pad +28`、`data_crc +32`**、**`sqnum +40`**、`hdr_crc +60`。后项是静态/拷贝标志及逻辑卷上下文检查的数据可能使用的字段，不是 UID/PID/image_seq。uid、pid 不在这些 UBI 头结构中；eMMC CID 或其他层的 ID 不能代替。VID `version=1, dynamic=1, copy_flag=0`，无复制时 `data_size=data_crc=0` 不代表其未写卷数据，不能直接当数据完整性通过凭据。
- UBI `crc32(0xffffffff,b)` 的未取反裸递推使用 `b` 全长；EC 核对 **EC+0..59**，VID 核对 **VID+0..59**，不是通用 UBIFS 节点的 `+8..len`。存于 `+60..63` 的数值以 big-endian。直接位级核验与 `zlib.crc32(b)^0xffffffff` 的参考互证；后者不是给 zlib 初值再取反。原片每槽 EC+0 的 `00 00 01 15` 是数据形状，并非 `UBI#` 或 EC 字段。

## 2｜第0槽定位及190槽结论

以 `P_k = 0x1660900 + k × 0x20000`，`k=0..189`，覆盖 `P_0..P_189+0x20000`（最后块 `0x2e00900` 至 `0x2e20900`，片尾另 0x1000 B 未纳入这190块）。逐槽观测 `EC=P_k`、`VID=P_k+0x200`、`DATA=P_k+0x800`，标准字段重读后，**190/190 EC 与190/190 VID 各有一枚正确 magic、version=1、60 B CRC 与存储大端字相等，结构/几何检查成立**；合388份头 CRC。这是 `hdr_crc` 的验证，不是 MTD 坏块/ECC 或挂载验证，也没有用它替代数据 CRC。

| 槽 k | EC 起点 | VID 起点 | DATA 起点 | VID vol_id | VID vol_id 的十进制原始值 | lnum | EC 的 vid_hdr_offset / data_offset |
|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | `0x1660900` | `0x1660b00` | `0x1661100` | `0x7fffefff` | 2147479551 | 0 | `0x200 / 0x800` |
| 1 | `0x1680900` | `0x1680b00` | `0x1681100` | `0x7fffefff` | 2147479551 | 1 | `0x200 / 0x800` |
| 2 | `0x16a0900` | `0x16a0b00` | `0x16a1100` | 0 | 0 | 0 | `0x200 / 0x800` |

**首两槽不是坏头，而是规范保留区内的保留卷 ID。** `io.c:877–898` 没有要求 `compat=0`；普通用户卷区间小于 `UBI_MAX_VOLUMES`，内卷从 `UBI_INTERNAL_VOL_START=0x7ffff000` 起。`0x7fffefff` 大于 `0x7ffff000`（注意它比 `0x7fffffff` 小），`compat=5=UBI_COMPAT_PRESERVE` 是合法内部卷的兼容标记，不是 `UBI_COMPAT_REJECT`。`ubi-media.h:304–313` 把 layout volume 的数值 ID 定义为 `0x7ffff000`，把 preserve 定义为内卷兼容控制；`0x7fffefff` 在标准扫描中可归为内卷，但**不可重命名为 layout volume**；本支线未执行标准 scan，未验证这些内卷的处理/复用。`validate_vid_hdr` 不排除这个新 ID。实际头字节 `...01 01 00 05 7f ff ef ff...`；VID+12 的 `00000000/00000001` 是 lnum，不把 `vid_hdr_offset` 的字节挪进 vol_id。两实例头部各自 CRC 认证。

按标准字段和普通卷范围，逐槽的有效头记录分三组：`0x7fffefff` 共两枚、lnum 0..1，对应 `k=0,1`；`0x0` 175 枚、lnum 0..174，对应 `k=2..176`；`0x1` 13 枚、lnum 0..12，对应 `k=177..189`。共190槽各逻辑号一次；VID `sqnum=0`、copy_flag=0、动态无拷贝 data_size/data_crc=0。这里指**头字段能生成的布局，非已验证卷树/有效提交**。若在某个已经确定的后台/MTD 实例运行前，单用最高 sqnum 判断有风险（均相等）；本次没有运行附着、提交、坏块扫描或回放去决定任何候选根。

EC 区分 `image_seq` 对照 `ec`：首片 EC `0x1660918` 的图像序列为 `392850c7`，不代表 VID `data_crc` 的 `+32`，更不等于 `vol_id`。`0x1661100` 中前16 B `00000115000000010000000001000005` 经重新定位后是**标准 DATA 起始的16B**，`0x1661300`（相对 DATA+0x200）同样以这些字开始；它们不是 UBI EC/VID，也无需假设“另一套 UBI 头”。旧偏移 `+0x800/+0x8c8` 导致把数据/UBIFS 内容装入 UBI 结构，已纠正、不作为结果。VID 记录在 `0x1660b00/0x1680b00`；不要把 `P+0x800` 的 `f116c36b` 说成该块原 EC/VID 的字段。

## 3｜实际可验证的两份卷表

源码 `vtbl.c:185–211, 426–495, 572–575, 798–808` 与 `ubi-media.h:321–376`：本支线在发现上述两枚头后，按它的 **lnum 0 与 1** 作表的字节对照，并非按名称或截图选“好根”。表记录定长 **172 B**，168 B 正文加大端 CRC4；这是对这两份实际数据结构的检查，不是用 `process_lvol` 的 `0x7ffff000` 标准布局卷结论替换 `0x7fffefff`。`process_lvol` 只是表选择规则参考：标准路径读取两副本、检查及比较；本支线不执行它。CRC 输入为记录首168 B（含 padding23）；空记录的正文全 0，结尾为 `0xf116c36b`，这是校验值本身而非另一类头魔数。其它层在 payload 中看到 `0xf116c36b` 也须用这个“空记录记录边界”解释，不填 pad，不重排。

| 实际头部向量 | 标准 PEB VID | 表起点 | 全表字节 | 已核记录 CRC | 空记录索引 | 正文相同的证明 |
|---|---|---|---|---:|---|---|
| 内卷 ID `0x7fffefff`、lnum0 | k0，VID `0x1660b00` | `0x1661100` | 128×172=22016 | **128/128** | 2..127 共126 | 表 SHA-256 `babe754a8beb6e72fdc48b06ed2b3022f20125683e74206375ead47d5e312812` |
| 内卷 ID `0x7fffefff`、lnum1 | k1，VID `0x1680b00` | `0x1681100` | 128×172=22016 | **128/128** | 2..127 共126 | 同上，逐字节一致 |

两表都只有 **记录0/1 是非空有效记录**；`ubifs_vtbl_record` 偏移从记录首计算，字段字读大端，name 为128 B的定长以显式 name_len 解码，padding 独立23 B。两条均 `vol_type=1`（动态）、`data_pad=0`、`alignment=1`、`upd_marker=0`，padding 全零，验证 CRC 及 `reserved_pebs=0` 的空记录含义与源码一致。**table record index 即 UBI 卷 ID `0,1`，不是挂载后的设备节点顺序或具体文件系统根。**

| UBI 卷 | 两副本实际记录起点 | reserved_pebs | flags | name_len / name | stored CRC = computed |
|---:|---|---:|---:|---|---|
| 0 | `0x1661100`、`0x1681100` | 277 | 0 | 5 / `linux` | `0xc16e9b33` |
| 1 | `0x16611ac`、`0x16811ac` | 33 | 1（AUTORESIZE） | 4 / `pref` | `0x62162d22` |

这是确实可验证的 UBI 卷表及其2条记录；不把 `pref` 的自动扩大属性提前当作最终容量，未核其格式化/字段容量/任何修复。一版尝试以169 B读只偶然首记录像吻合，不应当当失败或新格式；**正确步长172 B，仅保留为明确已弃用的旧偏移解释。** `vtbl.c:459–495` 在 LEB0 合格且副本相同情形优先读 LEB0；这仍不替代任何挂载验证。`vtbl.c:734–761` 后续还按实附着内卷数校验，未核这部分动态状态。

## 4｜边界：挂载、有效根与提交未核定

**可靠落点：** 190槽的标准 UBI EC/VID 头都通过字段/CRC核对；两份有头依据的保留内部卷表各128项全通过 CRC，非空且一致、其余空记录正确。这一层比先前“头布局异常、找不到 VTBL”更完整。卷名和保留标志是实际表值，不用其选根。

**没有证明：** 这190头均有 `vol_id`、`lnum`，不等于确认全部未观察区域或排除未知卷；卷表有真实名 `linux`、`pref`，不能因名称不见“UBIFS”就否定其实际承载 UBIFS。标准源没有以用户卷 record 的 `flags`（如 AUTORESIZE）此层取根或证明提交可回放的规则；本支线不沿 `pref` 的自动扩容标记扩展或改容量。`data_offset=0x800` 与先前 R21 标准 UBIFS 头起点 `0x166a1100/0x2c81100` 等**不直接重合**。由于没有识别出与 R21 所读物理位置对应的卷名、数据交织或逻辑映射，不把该差异自行补成另一标准 UBIFS 布局。此轮未据此断言哪条候选有效、未重排或填 pad 使标准地址对上。R21 的 UBIFS 头 CRC 与验证 SB/索引边界仍单列，不复用它来覆盖 UBI 为假。

因此**未选择 UBIFS 主提交/根 inode、未确认某个卷的唯一有效布局或哪个 PEB 是已验证的根，未验证任意可读目录/链路或文件内容。不得声称可挂载、已可用、刷写兼容；没有重新构造镜像、恢复截图选根或设备操作。** JSON 中 `layouts` 仅指 UBI 内卷的两张卷表，非 UBIFS 布局；每槽 `ec/health`、卷表记录、表正文哈希与来源可逐项查。由只 CPU 核对交回主线程；剩余工作在原片之外实际 UBI 附着/UBIFS 结构检查和兼容性验证，非此支线可执行。

## 5｜复核资料与范围

[逐槽/记录证据](<checks.json>)、[只读主机脚本](<check_ubi_vtbl.py>) 与 [v2.6.38 tag 元数据](<refs/github-tag-v2.6.38.json>)（沿用 R21 的 GitHub API 内容，无须信任签名）。脚本函数是固定切片解析、主机 bitwise/CRC；**原脚本命令行入口本轮未验通过，不可声称已直接运行成功**。最终 `checks.json` 由独立 Python 只读重核切片并写本目录生成；CRC 结果与位级测试交叉一致（`crc32('123456789')=0xcbf43926`；UBI `crc32(0xffffffff,'123456789')` 为未取反递推结果 `0x340bc6d9`）。每份记录正文保留168 B hex、校验与边界；不附重载/提取镜像或修改后的固件。
