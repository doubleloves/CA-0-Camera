# T4：J501／A7LS 启动链与可执行映像边界（只读静态核查）

**对象**：`D:/360行车记录仪/analysis/j501_parts/A7LS-Firmware.bin`，48,369,664 B（`0x2e21000`），SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`（本次实算复核一致）。
**方法**：只读取原片字节，做整数算术、CRC32/GZIP/cpio/ELF 离线结构解析与 Capstone 5.0.7 离线 A32 解码；未运行、加载、仿真任何固件或 ARM 指令，未访问设备、未刷写、未生成或改写任何镜像，未修改原片、HANDOFF.md 或既有报告。全文偏移均为**原片文件偏移**，非板上物理地址；标注的 VA 均为**条件模型**（需实际装入地址成立）。

**核心结论先行**：**不能证明“完整启动链”**。原片有 10 段严格 CRC32 自洽的 PRK 容器与 0x0 处目录表，其中有 3 段在各自 `+0x10` 装入地址假设下呈自洽的 ARM 可执行向量/启动台；但首字节不是复位向量，且从首字节到内核启动缺少芯片级装载器、物理 PTB、跨段跳转边、运行时 ATAG/DTB 与可挂载根文件系统闭合证据。详见第 3 节。

---

## 1｜原片分段边界与魔数／程序头证据

### 1.1 已证：文件头双目录表与 10 个 PRK 容器

`[0x0,0x2c)` 是 12×u32 的 PRK 头偏移表，`[0x80,0xac)` 是对应的 12×u32 有效载荷结束偏移表；两者 10 个有效槽逐一与 PRK 头的 `h+0x100+L` 完全相等（槽 1、8 为 0 未用）。原字：

- `0x0000..0x002c`：`00000800 00000000 00001800 00023800 00036000 000ad000 007d5800 00bc5000 00000000 00bd7800 01247000 01660800`
- `0x0080..0x00ac`：`00001100 00000000 000237a8 000359a8 000ac9bb 007d5104 00bc4eac 00bd71a8 00000000 01246900 01660100 02e20900`

PRK 头（256 B，`h..h+0x100`）字段顺序由同段程序帮助文本 `0x1bd14..0x1bd74` 逐项佐证：`\tcrc32:\t\t0x`（0x1bd14）、`\tver_num:\t`（0x1bd20）、`\tver_date:\t`（0x1bd30）、`\timg_len:\t`（0x1bd40）、`\tmem_addr:\t0x`（0x1bd4c）、`\tflag:\t\t0x`（0x1bd5c）、`\tmagic:\t\t0x`（0x1bd68）、`wrong magic!`（0x1bd74）。对应布局：**+0x00 = CRC32（zlib.crc32，覆盖 `h+0x100..h+0x100+L`）**、**+0x04 = ver_num**、**+0x08 = ver_date**、**+0x0c = L**、**+0x10 = mem_addr**、**+0x14 = flag**、**+0x18 = 魔数 `0xa324eb90`（原字节 `90 eb 24 a3`）**。日期字段交叉印证：`0x07e0061b` = 2016-06-27，与 `0x1bb30 "Built @ "` / `0x1bb3c "Jun 27 2016"` 一致；`0x07e00704` = 2016-07-04。下表 10 个头的 CRC32 本次均独立实算相等。

| # | 段头 h（含 0x100 头；半开） | 载荷起点..止（L） | 头 CRC32 = CRC32(载荷) | +0x10 mem_addr | +0x14 flag | 载荷魔数／内容原字（已证） | 角色判读（条件／未证） |
|---|---|---|---|---|---|---|---|
| 0 | `0x000800..0x001100` | `0x000900..0x001100`（`0x800`） | `0x7ecb3cac` | `0x00000000` | 1 | `0x900`：`ea0000cb 006c3761`；`0x100..0x3fc` 为 64×3 u32 表 | 元数据／初始参数表；非 ELF、非向量表 |
| 1 | `0x001800..0x00237a8` | `0x001900..0x00237a8`（`0x21ea8`） | `0xdbf61afc` | `0xc0000000` | 0 | `0x1900` 8×`e59ff300`（ARM 向量，`ldr pc,[pc,#0x300]`） | 条件：A7LS ARM 启动／USB 编程与诊断程序（见 1.2） |
| 2 | `0x023800..0x00359a8` | `0x023900..0x00359a8`（`0x120a8`） | `0xed301718` | `0xc00a0000` | 0 | `0x23900` ASCII `Ambarella\0a\0`，`0x23910=0x00037050`，`0x23918=0x006c3761` | 校准／默认数据块；与 #7 整块字节相同 |
| 3 | `0x036000..0x00ac9bb` | `0x036100..0x00ac9bb`（`0x768bb`） | `0x5ade13b4` | `0xc0100000` | 2 | `0x36100`：`1f 8b 08 08 ... prkbios_release.bin` | **已证**：标准 gzip 成员，解压为 819,200 B BIOS（SHA-256 `1f25f174...6f7`），CRC32 与头相等 |
| 4 | `0x00ad000..0x07d5104` | `0x00ad100..0x07d5104`（`0x728004`） | `0x9bb04b82` | `0xc0100000` | 0 | `0xad100` 8×`e59ff028`；`0xad130..0xad14c` = `c04b5e24 c04c9edc c04c9fc8 c04ca09c c04ca18c c04ca03c c04ca424 c04ca294` | 条件：BOSS 引导／ATAG 构造程序（见 1.2、2.3） |
| 5 | `0x07d5800..0x0bc4eac` | `0x07d5900..0x0bc4eac`（`0x3ef5ac`） | `0xe1f8ee8c` | `0xcd608000` | 0 | `0x7d5900`：`e321f0d3 ee109f10 eb00623f`（`msr cpsr_c,#0xd3`）；`0xad8ec4` `IKCFG_ST`；`0xad1f00` Linux 版本串 | 条件：Linux 内核／早期启动台（见 2.3、2.4） |
| 6 | `0x0bc5000..0x0bd71a8` | `0x0bc5100..0x0bd71a8`（`0x120a8`） | `0xed301718` | `0xc00a0000` | 0 | 与 #2 头及载荷全字节相同 | 已证重复副本 |
| 7 | `0x0bd7800..0x1246900` | `0x0bd7900..0x1246900`（`0x66f000`） | `0xd27a573e` | `0x00000000` | 1 | `0xbd7900`：`00000089 66fc328a ffffffff...`（137 项，magic `0x66fc328a`） | **已证**：137 项紧凑 ROMFS 资源容器（表 `0xbd8100`，128 B/项；数据基 `0xbd9300`）；非 Linux 根 |
| 8 | `0x1247000..0x1660100` | `0x1247100..0x1660100`（`0x419000`） | `0x28b6b371` | `0xc67fffb0` | 0 | `0x1247100` 三段描述表（见 1.3） | 子映像集合；`0xc67fffb0` 更像栈顶，**不作为装入地址证据** |
| 9 | `0x1660800..0x2e20900` | `0x1660900..0x2e20900`（`0x17c0000`） | `0xdacd4464` | `0x00000000` | 1 | `0x1660900` `UBI#`，`0x1660b00` `UBI!`；190×`0x20000` 槽 | **已证**：190 槽 EC/VID 双头 CRC 全通过；UBIFS 挂载未证（见 1.3、3.3） |

PRK 尾后填充与全片覆盖（已证）：`[0x0,0x800)` 目录表；各 PRK 之间为 `0x58..0x700` 的 00/FF 填充；`[0x2e20900,0x2e21000)` 为 1792 B 全 00。全片无未计字节空档。全片扫描 `0xa324eb90` 共 11 处，其中 `0xd98b8` 落在 ASCII 文本中且 CRC 不符，属假阳性；有效 PRK 头恰为 10 个。

### 1.2 BST/PBA/BLD/分区名线索（均属 PRK #1，属程序文本而非本片分区表）

给定字串本次逐字核对无误，全部位于 PRK #1 载荷 `0x1900..0x237a8`：

- `0x1bb58 "Download 1 firmware programming file\r\n"`、`0x1bb80 "firmware program is loaded\r\n"`、`0x1bba0 "Download 4 kernel files\r\n"`、`0x1bbbc "Prkernel is loaded\r\n"`、`0x1bbd4 "code is loaded\r\n"`、`0x1bbe8 "memd is loaded\r\n"`、`0x1bbfc "default_bin is loaded\r\n"`、`0x1bc14 "Start to run...\r\n"`、`0x1bc38 "Entered USB download mode ("`：USB 下载／编程分支文案。
- `0x1c2e4 "bst length is bigger than 2048\r\n"`、`0x1c308 "It may be caused by nand and nor drivers compiled into bst at the same time\r\n"`：BST 长度门限（2048 B）与 NAND/NOR 驱动编译冲突提示。
- `0x1d8a4 "PBA firmware program flag: "`、`0x1d8c0 "Last firmware programmed: "`：PBA 固件编程标志打印。
- `0x2212a "Where partition is bst|bld|pri|bak|rmd|rom|dsp\r\n\t\tCheck CRC32 for every partition.\r\n..."`；`0x223fc "erase [bst|ptb|bld|pba|pri|bak|rmd|rom|dsp|..."`；`0x21e9c "bios\r\nLoad the PBA image from flash and boot to BIOS\r\n"`；`0x21ed4 "boot <param>\r\nLoad images from flash to memory and boot\r\n"`。

**已证**：这些分区名、BST/PBA/BLD 术语及命令帮助文本确实存在于 PRK #1；`0xfd5c` 的 LE 字 `0xc001bb58` 在 VA=文件+`0xc0000000` 模型下正指向 `0x1bb58`，说明该段代码与字符串同属一套 0xc0000000 基准映像。**未证**：这不是本片的实际 PTB（分区表），也没有证据表明其中任何一条命令在本机被触发或执行；不能按名字把 PRK #1..#9 一一指派为 BST/PBA/BLD/pri/bak。

### 1.3 其他已证子结构

- **ROMFS（PRK #7）**：`0xbd7900` 的 `0x89=137` 与 `+4=0x66fc328a`；表起点 `0xbd8100`，每项 128 B（116 B 名称 + u32 相对偏移 + u32 长度 + u32 `0x2387ab76`），表尾 `0xbdc580`；数据基 `0xbd9300`（由首项 `dec_cc_3D` 偏移 `0x5000` 在 `0xbde300` 命中规则序列 `9a 89 08 00 9a 89 48 04` 验证）。文件名为 `pcba_*.jpg`、`param_*`、`A7L_high_iso/*`、`*_44k.ac3` 等资源。**边界异常（已证）**：末项 `0xbdc500 "A7L_high_iso/35_alpha_unity.bin"` 偏移 `0x66e800`、长度 `0x200` → 数据 `0x1247b00..0x1247d00`，越过 PRK #7 有效载荷止点 `0x1246900` 共 `0x1400` B，落入 PRK #8 载荷内；倒数第二项数据起于 `0x1247300`。故 PRK 边界不等于逻辑资源边界。
- **PRK #8 内部三段 CRC 子表（已证）**：`0x1247100` 起 3 条 16 B 记录 `(off, len, crc32, 0xffffffff)`，以 `0x1247100` 为基准，实算全部匹配：`(0x800,0x372b71,0x063ff22d)`、`(0x373800,0x0006550c,0x7f2838b4)`、`(0x3d9000,0x00040000,0x334dc221)`；三段合计止于 `0x1660100`。子段首 16 B 分别见 `0x06101831` 类节点或 `deadbeef 22221111`；语义未证。
- **PRK #9 UBI 载体（已证头/未证挂载）**：`P=0x1660900` 起 190 槽，步长 `0x20000`。首槽 `0x1660900` `UBI#`、EC CRC 存储 `0x9cc72860` = `(~crc32(P[0:60]))`；`0x1660b00` `UBI!`、VID CRC 存储 `0xb82564a8` = `(~crc32(P+0x200[0:60]))`；190/190 槽双头通过（与既有 `upperimage_full/report.md`、`WAIST23` 一致）。但 VID `vol_id` 原字 `0xffefff7f`、全部 `seq=0`/`erase_count=0`/`image_seq=0`，非标准 UBI layout 卷 `0x7ffff000`；不能据此断言标准 UBI 已挂载或卷表被内核选中。

### 1.4 需纠正的既有分段归属

`lowimage_full/COVERAGE.md` 第 16、26–30 行把 `IKCFG_ST`、配置 gzip 与 Linux 版本串写在 `[0xad000,0x7d5104)` 区间内。按整数比较：`0xad1f00`(11,345,664)、`0xad8ec4`(11,374,276)、`0xadaedd`(11,377,501) 均**大于** `0x7d5104`(8,205,060)，实际位于 **PRK #5（`0x7d5900..0xbc4eac`）**，不在 PRK #4。而 `0xadc98`(711,832)、`0x4634b0`(4,601,008)、`0x4666ec`(4,613,868) 确实在 PRK #4。本报告以原片偏移实算为准。另外 `WAIST34` 给出的 `0x4634b6`、`0x4666f2` 实为串内子串，完整起点是 `0x4634b0 "boss: atag = %08x, %08x"`、`0x4666ec "boss: Boot Linux kernel"`（`0x466708 "machine id: 0x%.8x"`、`0x46671c "atag_data: 0x%.8x"`、`0x466730 'cmdline: "%s"'`）。

---

## 2｜ELF／重定位／入口点／内核映像头核查

### 2.1 已证：全片无启动 ELF；143 个 7fELF 命中全部在 UBI 载荷内

全片 `7fELF` 命中 145 处：低段 2 处、ROMFS 0 处、PRK #8 0 处、PRK #9（UBI）143 处。

- 低段 2 处均为假阳性：`0x8c8b44` 的 `7f 45 4c 46` 紧接 `0d c0 a0 e1`（`mov r0,#0xb5` 类 ARM 码），在 PRK #4 代码／数据中；`0xb57728` 为 `7fELF\0\0\0\0__versions\0\0.modinfo` 内核符号版本字符串。**故启动区不存在可解析 ELF 映像或 ELF 程序头。**
- UBI 内 143 处中 139 处具形式 ELF32/LE/ARM（`EI_CLASS=1, EI_DATA=1, EI_VERSION=1, e_machine=40, e_ehsize=52`），按 `e_type` 为 **80 ET_DYN、47 ET_EXEC、12 ET_REL**；其余 4 处元数据不符，且 pyelftools 对其中多数报节表异常（如 `expected 4, found 0`、`Expected sh_entsize of SHT_REL section`），说明 UBI 内 ELF 集合并非全部完整连续。**仅 13 个**具备有效 `.shstrtab`、全部节名可打印且 REL 节 `sh_entsize=8` 完整可解析（2 ET_REL + 11 ET_DYN），可作为可解析样本：

| 样本文件偏移 | 类型／入口 | 装入段（PT_LOAD vaddr,filesz,memsz） | 重定位与依赖（已证） |
|---|---|---|---|
| `0x19745e8` | ET_REL，`e_entry=0` | 无程序头 | `.rel.text` 15 项 + `.rel__ksymtab` 24 项（SHT_REL，entsize 8，类型 0/28/97/98/101/102/117、2/28）；`.modinfo` 原字 `"license=Dual BSD/GPL"`、`"description=Broadcom 802.11n wireless LAN driver utilities."`、`"vermagic=2.6.38.8 preempt mod_unload ARMv6 "` |
| `0x19915e0` | ET_REL，`e_entry=0` | 无程序头 | `.rel.text`/`.rel.init.text`/`.rel.exit.text`/`.rel.data` 合计 46 项（SHT_REL），`.gnu.linkonce.this_module` |
| `0x1b635e8` | ET_DYN，`e_entry=0x504` | `0x0,0x70c,0x70c`；`0x870c,0x148,0x14c` | `.rel.dyn` 8 项（类型 21=R_ARM_RELATIVE、23=R_ARM_GLOB_DAT）+ `.rel.plt` 2 项（22=R_ARM_JUMP_SLOT）；`DT_REL=0x47c, DT_RELSZ=0x40, DT_RELENT=8`；`DT_SONAME=libgmp.so`，`DT_NEEDED=libcrypto.so.1.0.0 / libdl.so.2 / libz.so.1 / libgcc_s.so.1 / libc.so.6`；`DT_INIT=0x4cc` |
| `0x1ca1130` 等 47 例 | ET_EXEC，如 `e_entry=0x87d0` | `0x8000,0x1cf8,0x1cf8`；`0x11cf8,0x170,0x188` | 用户态可执行程序（PT_LOAD 基准 `0x8000`）；节表多数未完整解析 |

**结论（已证）**：存在可解析 ELF32/ARM 重定位记录与入口地址，但它们是 UBI 载荷内的**内核模块与用户态库／程序**，依赖 2.6.38.8 内核、动态链接器与已挂载文件系统；**不是启动链上的可执行映像**。ET_DYN 的 `e_entry=0x504` 是相对基址偏移，不是装入物理地址；ET_EXEC 的 `0x8000` 是用户态链接基址，与 PRK 装入地址无关。

### 2.2 已证：无标准内核映像头；有 BIOS gzip、内核配置 gzip 与最小 cpio

- 全片 `0x016f2818`（ARM zImage magic，LE/BE）**0 命中**；`0x27051956`（uImage，BE）**0 命中**。故 PRK #5 不是标准 zImage/uImage，无法由标准头读出内核入口与装入地址。
- 真 gzip 成员仅 2 个：`0x36100..0xac9bb`（BIOS，已验证）与 `0xad8ecc..0xadaedd`（8,209 B，解压 34,351 B 内核配置 `J501-A7LS-688.kconfig`，前有 `IKCFG_ST` @ `0xad8ec4`、后有 `IKCFG_ED\0` @ `0xadaedd`）。配置只是编译期资料。
- **最小 cpio newc 链（已证，纠正既有“无有效 cpio 链”说法）**：`0x7ef714` 起 4 项 `070701`：`ino=721 mode=040755 name='dev'`、`ino=722 mode=020600 name='dev/console'`、`ino=723 mode=040700 name='root'`、`ino=0 name='TRAILER!!!'`，止于 `0x7ef8f4` 全零。它只是内核内建的最小 `dev/console`+`root` initramfs 骨架，**没有 `/init` 或用户态根**。`0xad2728` 的 `070701` 是内核 cpio 报错字符串，`0x2bbd448` 是用户态 cpio 格式串，非归档。

### 2.3 条件已证：三段 ARM 映像的入口／装入地址自洽性

以下均为**在给定装入地址成立条件下的静态自洽**，不是实机执行证明。

1. **PRK #1（`0x1900..0x237a8`，头 `+0x10=0xc0000000`）**：`0x1900` 起 8 条 `ldr pc,[pc,#0x300]`（异常向量），字池 `0x1c08..0x1c24` = `c0000040 c0000244 c000024c c0000254 c000025c c0000264 c000026c c00002d0`，全部落在 `0xc0000040..0xc00002d0` = 文件 `0x1940..0x1cd0`（本段内）。**复位入口条件值 `0xc0000000` → `0xc0000040`（文件 `0x1940`）**；`0x1940` 解码为 `mrc p15,0,r0,c0,c0,0` / `mrc p15,0,r1,c0,c0,#1` / ... / `mcr p15,0,r0,c15,c2,#4` 设 `0x60000014` 等标准 Ambarella CPU 初始化。`0xfd5c` 字面量 `0xc001bb58` 指向本段 `0x1bb58` 字符串，进一步支持 `0xc0000000` 基准。
2. **PRK #4（`0xad100..0x7d5104`，头 `+0x10=0xc0100000`）**：`0xad100` 8 条 `ldr pc,[pc,#0x28]`，字池 `0xad130..0xad14c` 为 `0xc04b5e24` 等 8 个绝对 handler 地址。按基址 `0xc0100000` 线性映射（文件偏移 = `0xad100 + VA - 0xc0100000`），8 个目标全部落到有效 ARM 指令：`vec0=0xc04b5e24 → 0x462f24`（`mov r0,#0; mcr p15,0,r0,c7,c7,#0; mrc p15,0,r0,c1,c0,#0; orr r0,r0,#0x1000; ...` 复位入口），`vec1=0xc04c9edc → 0x476fdc`、`vec2 → 0x4770c8`、`vec3 → 0x47719c`、`vec4 → 0x47728c`、`vec5 → 0x47713c`、`vec6 → 0x477524`、`vec7 → 0x477394`（均为 `ldr sp,[pc,#...]; stm sp!,{...}; mrs ...` 异常入口）。**条件入口 `0xc0100000 → 0xc04b5e24`（文件 `0x462f24`）**。此段还含 ATAG 构造代码：`0xc7c8..0xc84c` 的 `bl`/`str`/`addne` 与字池 `0xc850..0xc86c`（`0xc0036208, 0x54410001, 0xc003620c, 0x54410002, 0xc00c0000, 0xc00c0024, 0xc00c0014, 0x54410009`），即 ATAG_CORE/MEM/CMDLINE 构造逻辑；`0x4634b0 "boss: atag = %08x, %08x"`、`0x4666ec "boss: Boot Linux kernel"`、`0xadc98 "console=ttyS1 ubi.mtd=lnx root=ubi0:linux rootfstype=ubifs"` 为同段字面证据。
3. **PRK #3（`0x36100..0xac9bb`，头 `+0x10=0xc0100000`，flag=2）**：解压 BIOS 819,200 B，其 `+0x00` 同为 8 条 `ldr pc,[pc,#0x28]`、字池 `c01a9900 c01a8f5c c01a9048 ...`（与 `bootflow_full/README.md` 所记一致），`B+0x50` 经 `ldr r3,[pc,#4]; add r3,pc,r3; bx r3`（字面量 `0x000aa5c1`）进入 Thumb 代码；具体物理装入地址与影子布局仍未闭（见 `bootflow_full/README.md` §2.1）。
4. **PRK #5（`0x7d5900..0xbc4eac`，头 `+0x10=0xcd608000`）**：不是向量表，而是早期启动台：`0x7d5900 msr cpsr_c,#0xd3`；`0x7d5904 mrc p15,0,r11,c0,c0,#0`；`0x7d5908 bl 0x7ee20c`（主 ID 查表，失败 `0x7ee250`）；`0x7d5920 bl 0x7d5a5c` 检验 ATAG_CORE：`0x7d5a5c tst r2,#3; ldr r5,[r2]; cmp r5,#5; cmpne r5,#2; ldr r5,[r2,#4]; ldr r6,[pc,#0x10]`，字池 `0x7d5a90 = 0x54410001`，失败 `mov r2,#0` → `0x7d591c beq 0x7d5a18 → b 0x7ee250`。栈字 `0x7d5934 = 0x800081a0`，页表基址字 `0x7d59d8 = 0xcd604000`，`0x7d59c8/c9` 用 `orr r6,r7,#0xcd000000; orr r6,r6,#0x600000` 构造 `0xcd600000`；`0x7d59ec..0x7d5a04` 设域/页表/MMU 控制寄存器；`0x7d5a10 mov r3,sp; 0x7d5a14 mov pc,r3` —— **该段末尾不直接跳内核**，而是返回栈指针给出的地址。与内嵌配置（见 2.4）高度吻合。

### 2.4 条件：静态 ATAG 模板与内核配置地址

PRK #5 内 `0x7f0708` 有一段静态 ATAG 列表（已证字节）：`0x7f0708 size=5, 0x7f070c tag=0x54410001(ATAG_CORE), flags=1, pagesize=0x1000, rootdev=0xff`；`0x7f071c size=4, 0x7f0720 tag=0x54410002(ATAG_MEM), 0x7f0724 size=0x01000000(16 MiB), 0x7f0728 start=0xcd600000`；`0x7f072c size=0 (ATAG_NONE)`。无 ATAG_CMDLINE/INITRD2。它是静态模板，不是运行时实际参数。

`IKCFG_ST`/`IKCFG_ED` 内的 `J501-A7LS-688.kconfig` 给出：`CONFIG_AMBARELLA_ZRELADDR=0xCD608000`（第 349 行，与 PRK #5 `+0x10` 精确相等）、`CONFIG_AMBARELLA_PARAMS_PHYS=0xCD600000`（第 351 行，与 `0x7d59c8/c9` 及 ATAG_MEM 起点一致）、`CONFIG_AMBARELLA_INITRD_PHYS=0xC0800000`（第 352 行）、`CONFIG_PAGE_OFFSET=0x80000000`（第 472 行）、`CONFIG_MACH_BOSS=y`（第 376 行）、`CONFIG_CMDLINE=""`（第 502 行）、`CONFIG_UBIFS_FS=y`（第 1144 行）。`0xad1f00` 原字 `"Linux version 2.6.38.8 (root@ubuntu) (gcc version 4.7.3 (Sourcery CodeBench Lite 2013.05-24) ) #1 PREEMPT Mon Jan 11 01:54:32 PST 2016"`，与 `.modinfo` 的 `vermagic=2.6.38.8 preempt mod_unload ARMv6` 一致。

---

## 3｜能否从原片首字节一路走到内核启动？——不能证明“完整启动链”

### 3.1 断环 1：首字节不是入口，且无芯片级装载器／物理分区表

**已证**：`0x0000` 起 4 字为 `00000800 00000000 00001800 00023800`（PRK 头偏移表），`0x0080` 起为结束偏移表；不是 ARM 异常向量表，也不是 ELF/uImage/zImage 头。因此 CPU 复位不可能直接从原片 `0x0` 取指执行，必须先有一级未在本片中证明的装载器解析该目录并搬运各 PRK。

**未证／缺失**：无芯片 PROM/BST 掩膜代码或真实上电路径证据；无目标存储（NAND/NOR/SDMMC）的 PTB 物理块映射，无法把 10 个 PRK 文件偏移与 `bst|ptb|bld|pba|pri|bak|rmd|rom|dsp|lnx` 分区对应起来。`0x2212a` 的分区列表只是 PRK #1 的诊断帮助文本。

### 3.2 断环 2：跨段控制流边未闭合

**条件已证**：PRK #1 @ `0xc0000000`、PRK #3/#4 @ `0xc0100000`、PRK #5 @ `0xcd608000` 各自在地址假设下有自洽向量／入口／字面量池（第 2.3 节）。
**未证**：没有任何一条已核的直接跳转或加载调用，把 PRK #1 的复位处理连到 PRK #3 的 BIOS、再连到 PRK #4 的 BOSS、再连到 PRK #5 的内核启动台；`0x7d5a14 mov pc,r3` 的 `r3=sp` 来源（谁把内核入口压栈）未闭合。各段 `+0x10` 字段只是头内声明与局部代码自洽，不证明实机装入地址与搬运结果；PRK #8 的 `+0x10=0xc67fffb0` 更说明该字段不能一概当装入地址。旧的“独立主机结果”不能替代本原片证据。

### 3.3 断环 3：ATAG／DTB、命令行与根文件系统未闭合

- **ATAG/DTB**：PRK #4 有 ATAG_CORE/MEM/CMDLINE 构造逻辑（`0xc7c8..0xc84c`、字池 `0xc850..0xc86c`），PRK #5 有 ATAG_CORE 检验（`0x7d5a5c`）与静态 CORE+MEM 模板（`0x7f0708`）；`0x4634b0`/`0x4666ec` 有 `boss: atag`、`Boot Linux kernel`、`machine id`、`atag_data` 格式串。但**没有**运行期实际 ATAG 首地址（r2 来源）、machine id、实际内存大小、ATAG_CMDLINE 活动值，也未检出标准大端 FDT/DTB 魔数与有效设备树。
- **命令行**：`0xadc98 "console=ttyS1 ubi.mtd=lnx root=ubi0:linux rootfstype=ubifs"` 是 PRK #4 内静态字面量；`CONFIG_CMDLINE=""`，无证据表明它被传给内核或对应板上 UART/UBI 卷。
- **文件系统**：PRK #9 仅有 190 槽 EC/VID 头 CRC 通过，卷号 `0xffefff7f` 非标准、无完整卷表提交与可验证 UBIFS 根树；PRK #7 的 137 项 ROMFS 是校准／位图／音频资源且其末两项越过 PRK 载荷边界；PRK #5 的 cpio 仅 `dev`/`dev/console`/`root` 四项骨架。因此**没有可证明被挂载的 Linux 根文件系统**。UBI 内 139 个 ELF 对象（含 `libgmp.so`、2.6.38.8 内核模块、用户态 ET_EXEC）都以此为前提，不能反推启动成功。

### 3.4 证据分层总表

| 结论 | 级别 | 原字／位置依据 |
|---|---|---|
| 文件长度、SHA-256、10 个 PRK 头 CRC32 与长度、0x0/0x80 双目录表 | **已证** | 全文实算；`0x0..0x2c`、`0x80..0xac`；各 `h+0..0x18` |
| PRK #3 为 gzip BIOS、PRK #5 含 IKCFG 配置 gzip、PRK #7 为 137 项 ROMFS、PRK #9 为 190 槽 UBI EC/VID | **已证** | `0x36100`、`0xad8ec4`、`0xbd7900`、`0x1660900` 等 |
| 启动区无 ELF；UBI 内有可解析 ELF32/ARM 重定位与入口（内核模块／用户态库／程序） | **已证** | 145 处 `7fELF`；`0x19745e8`、`0x1b635e8`、`0x1ca1130` |
| 无 zImage/uImage 头；有 4 项最小 cpio initramfs | **已证** | 魔数全片 0 命中；`0x7ef714..0x7ef8f4` |
| PRK #1/#4 在 `+0x10` 地址下的 ARM 向量与复位入口；PRK #5 启动台与 Kconfig `ZRELADDR/PARAMS_PHYS` 吻合 | **条件已证（自洽）** | `0x1900/0x1c08/0x1940`、`0xad100/0xad130/0x462f24`、`0x7d5900..0x7d5a14`、`J501-A7LS-688.kconfig:349-352` |
| 原片这些 PRK 就是实机 BST/PBA/BLD/内核/根分区，且从首字节可启动到内核 | **未证** | 缺物理 PTB、芯片级装载器、跨段跳转边、运行期 ATAG/DTB、可挂载根 |
| 存在完整启动链或可用整机固件／可刷写镜像 | **未证（否定当前可宣称性）** | 上述断环；不把局部程序头、CRC 或 UBI 头当作启动成功 |

---

## 4｜边界声明

本报告仅为原片只读静态取证：未执行、加载、仿真固件或 ARM 代码，未连接设备、未刷写、未挂载、未生成镜像；未修改原片与任何既有报告。输出仅本文件 `D:/360行车记录仪/analysis/unattended/T4-bootchain.md`。引用 `HANDOFF.md`、`static_round24_report/REPORT.md`、`bootflow_full/`、`lowimage_full/`、`upperimage_full/`、`WAIST12/19/34` 时已回看原字，其中与本次实算冲突处按第 1.4、2.2 节修正。
