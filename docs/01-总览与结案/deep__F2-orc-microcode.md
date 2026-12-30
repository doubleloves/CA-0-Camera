# F2｜iDSP／ORC 微码与槽 10 子段指令集可解性实测

**对象（REF）**：`analysis/j501_parts/A7LS-Firmware.bin`，48,369,664 B（`0x2e21000`），SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`（本轮实算复核一致）。
**对照（251）**：`A7LS-Firmware-251 (1).zip!A7LS-Firmware.bin`，47,204,352 B（`0x2d04800`），SHA-256 `b41fb92bc2a11fa3e3a17293f545077ed830040e52abe1f7e1596ad1d79a1374`（本轮实算复核一致）。
**方法／边界**：Python 3.13.14 ＋ Capstone 5.0.7（ARM/Thumb，LE）＋ pyelftools 0.33，仅只读原片与 ZIP、离线单指令/线性解码、整数与熵统计；**未运行、加载、仿真固件或 ARM，未挂载、访问设备、刷写或生成镜像，未修改已有报告或原片**。输出仅本文件。
**约定**：全文 `F+` 均为原片文件偏移（方括号十六进制为原字）；Thumb 16/32 位 PC 相对目标统一按 `Align4(addr+4) + imm`（向下对齐）复算，例 `0x14a846: b24f ldr r7,[pc,#0x2c8]` → `0x14a848+0x2c8=0x14ab10`（与 D1 §2.4 池址一致）。槽 5 静态 VA 模型沿用 D1/T2 规则 B：`VA = F + 0xc0052f00`【条件：实机 MMU 未证】。证据分级：**【已证】**＝原片字节＋离线解码当场可复算；**【条件】**＝依赖装入基址/运行态结构或外部文件假设；**【未证】**＝原片无唯一可证落点或语义未闭合。

---

## 0｜核心结论速览

| 问题 | 结论 | 级别 |
|---|---|---|
| 微码本体路径与介质 | 由槽 5 BOSS/SDK 的 `ucld.c` 加载器从**外部文件**读取：`%c:\u_code_release\orccode.bin`、`%c:\u_code_release\orcme.bin`（盘符由全局 `0xc0dae9cc+4` 动态生成）以及 `../ucode/a7la_55/{orcme.bin,orccode.bin,default_binary.bin}`、`%s\aorc_pl.bin`；日志明示 `ucode load from card or JTAG`。**固件镜像内无微码文件内容** | 【已证】路径／【条件】卡盘符与 JTAG 运行态 |
| 装入地址空间与启动者 | 装入 **1 MB 对齐的 iDSP IMEM/SMEM 独立空间**，按 `0x40000`（256 KB）分块经 `0x126094`（region id `0xa`）搬运；由 BOSS/SDK `FWLD→UCLD`（`0xdb770/0xdb77c` thunk、回调表 `0xdba30..0xdba44`）发起，ARM 侧启动链 `0x3584a0`（`src/dsp/a7l/dsp_boot.c`）→`0x34ade4`（等 ucode load done）→`0x34a95c`（BOOT START） | 【已证】指令链／【条件】iDSP 物理入口地址 |
| 槽 10 三段子映像形态 | 子段 0/1 为 **4 字节定长、受限 opcode 字节的私有微码字流**（＋子段 0 内嵌 1,004 B Thumb 代码岛＋ASCII 调试串池）；子段 2 为 `deadbeef/11112222` 双记录头＋零填充/测试图样数据块。三段均**非标准 ARM/Thumb** | 【已证】字节/统计 |
| 子段 2 头表 | 两条 0x400 间隔记录（+0x0、+0x400），各以 `ef be ad de 22 22 11 11` 起头，后随 14–15 个 u32 字段；含 `0x00039800/0x00039c00/0x0003a000`、`0x01a00000/0x01c00000/0x01e00000`、`0x00020800`、`0x04300000` 等；**字段语义【未证】** | 【已证】数值／【未证】语义 |
| 能否离线反编译微码 ISA | **不能**。缺 ISA 文档与编译器/反汇编器、Capstone ARM/Thumb 中位续解码仅 8/12 B（A32）与 30/50 B（Thumb，对照 1868/2988 B 与 1300 B）、A32 `push/pop/bx lr` 全 0、槽 10 0 个 ELF/符号/重定位、微码本体不在固件内、无源码↔机器码配对样本 | 【已证】静态证据缺口 |

---

## 1｜外载微码路径与加载链（槽 5 BOSS/SDK）

### 1.1 关键字符串与确切引用函数总表【已证】

对槽 5 载荷 `0xad100..0x7d5104` 全量扫描 Thumb `adr` T1（`0xa000..0xa7ff`）、`ldr [pc,#imm]` T1（`0x4800..0x4fff`）与 T2（`0xf8df/0xf85f/0xf20f/0xf30f`），以及 A32 `ldr [pc,#±imm12]`/`add pc,#imm`，再逐一用 Capstone 复核；每个关键串均得到**唯一**近距 `adr` 或字面量池指针。

| 字符串（原片偏移） | 引用指令（原字＋助记符） | 所在函数 | 备注 |
|---|---|---|---|
| `../ucode/a7la_55/orcme.bin` `0xdbe6c` | `0xdbd30: 4ea1 adr r1,#0x138` | **`0xdbcfc`**（`f7b5 push {r0,r1,r2,r4,r5,r6,r7,lr}; acb0 sub sp,#0xb0`） | case 1，长度 `0x1b`＝27 |
| `../ucode/a7la_55/orccode.bin` `0xdbea0` | `0xdbd72: 4ba1 adr r1,#0x12c` | **`0xdbcfc`** | case 0，长度 `0x1d`＝29 |
| `../ucode/a7la_55/default_binary.bin` `0xdbec0` | `0xdbd98: 49a1 adr r1,#0x124` | **`0xdbcfc`** | case 2，长度 `0x24`＝36 |
| `%s\aorc_pl.bin` `0xdbe8c` | `0xdbd50: 4ea1 adr r1,#0x138` | **`0xdbcfc`** | `%s\%s` 拼接根路径 |
| `%s\%s` `0xdbf04` | `0xdbdde: 49a1 adr r1,#0x124`；池 `0xdc328=0xc012ee04` 于 `0xdc1a4: 6049 ldr r1,[pc,#0x180]` | `0xdbcfc`；**`0xdc132`** | 两处分别拼路径与复制 |
| `%c:\u_code_release` `0xdbe58` | `0xdbd18: 4fa1 adr r1,#0x13c`；池 `0xdc31c=0xc012ed58` 于 `0xdc156` | `0xdbcfc`；`0xdc132` | 与 `%s\%s` 组成 `%c:\u_code_release\orccode.bin` |
| `UCLD: ERR ucode size(%d) ...` `0xdbf2c` | `0xdbe1a: 44a1 adr r1,#0x110`；池 `0xdc2c0` 于 `0xdc012/0xdc02a/0xdc042` | `0xdbcfc` | 大小上限断言 |
| `ucode loader fopen err of %s` `0xdbf6c` | `0xdbe48: 48a0 adr r0,#0x120` | `0xdbcfc` | 失败路径 |
| `Load %s to 0x%x successful, size = %d` `0xdc290` | `0xdbfce: b0a0 adr r0,#0x2c0` | `0xdbcfc` | 搬运完成日志 |
| `Load %u ucode to 0x%x successful, size = %d` `0xdc2cc` | `0xdc104: 71a0 adr r0,#0x1c4` | `0xdc132` | 按 ucode id 日志 |
| `ERR: ucode code address not 1MB aligned` `0xdc53c` | `0xdc3d4: 59a0 adr r0,#0x164`；`0xdc3de/0xdc402` | **`0xdc380..0xdc418`** | 1 MB 对齐检查块 |
| `ERR: ucode sub0 address not 1MB aligned` `0xdc568` | `0xdc3f8: 5ba0 adr r0,#0x16c` | `0xdc380..0xdc418` | sub0 对齐 |
| `UCLD: dsp_fast_boot` `0xdcb38` | `0xdc9cc: 5aa0 adr r0,#0x168` | `0xdc96a` 起的 UCLD 状态函数 | 快启分支 |
| `ucode load from card or JTAG` `0xdcb60` | `0xdca00: 57a0 adr r0,#0x15c` | 同上 | **介质直证** |
| `%c:\u_code_release\orccode.bin` `0xdcd98` | `0xdcc4e: 52a1 adr r1,#0x148`；池 `0xdcd94=0xc0dae9cc` 于 `0xdcc42: 5448 ldr r0,[pc,#0x150]` | **`0xdcc42`**（fopen/fseek/fread 主函数） | 见 §1.2-G |
| `%c:\u_code_release\orcme.bin` `0xdce48` | `0xdcd38: 43a1 adr r1,#0x10c`；邻近 `0xdcd06: 4f4d ldr r5,[pc,#0x13c]` 取 `0xdce44=0xc05bfe8c`（全局标志，非串指针） | `0xdcc42` 同函数后半 | orcme 分支 |
| `write_idsp_smem2imem smemAddr 0x%x, caddr 0x%x, iaddr 0x%x, sz %d` `0x1504c95`（**槽 10**） | **0 处**：全槽 5 PC 相对引用 0 命中；槽 10 该串 ±0x400 内 `adr` 0 命中（复核 D1 §3.2） | 无 ARM 引用 | 证明 SMEM→IMEM 是 iDSP 侧动作 |
| `send YUV_IMAGE_DATA_READY(mbx_id0), ...` `0x2e84e8` | `0x2e8424: 30a1 adr r1,#0xc0` | **`0x2e69d2..0x2e8e7c`** | 日志串，见 §1.2-H |
| `send YUV_IMAGE_DATA_READY(mbx_ext), ...` `0x2e8528` | `0x2e8454: 34a1 adr r1,#0xd0` | 同上 | `bl #0x334734`（日志级 `r0=0xa`） |
| `send ISP_CMDS_DATA_READY(mbx_id1)` `0x2e8598` | `0x2e8498: 3fa1 adr r1,#0xfc` | 同上 | 对应接收端 `[FCL] : Rcv ...`（`0x23c920`） |
| `send ISP_CMDS_DATA_READY(mbx_ext)` `0x2e85bc` | `0x2e84c6: 3da1 adr r1,#0xf4` | 同上 | 同上 |
| `send HDR_DATA_READY(mbx_id1)` `0x2e8760` | `0x2e8614: 52a1 adr r1,#0x148` | 同上 | 同族消息号 `0x19/0x1a/0x1b` 等 |

`mbx_id0` 另在 `0x2e8502/0x2e87c2`、`mbx_id1` 在 `0x2e83de/0x2e85b1/0x2e8774/0x2e87fb/0x2e8976/0x2e89ad/0x2e89ee`、`mbx_ext` 在 `0x2e8542/0x2e85d5/0x2e8798/0x2e882f` 共 13 处，全部位于大函数 `0x2e69d2..0x2e8e7c`（`f3b5 push {r0,r1,r4,r5,r6,r7,lr}` … `0x2e8e7c: f0bd pop {r4,r5,r6,r7,pc}`）的内联字面量池／字符串池中。

**251 交叉复核【已证】**：上述 ucode 路径与日志串在 251 版全部存在，整体平移 `-0x6b4e0`（例 `../ucode/a7la_55/orccode.bin` REF `0xdbea0` → 251 `0x705c0`；`%c:\u_code_release\orccode.bin` REF `0xdcd98` → 251 `0x714b8`；`ucode load from card or JTAG` REF `0xdcb60` → 251 `0x71280`），说明加载链在两版同构。

### 1.2 核心块逐指令反汇编（原字＋指令，Thumb 线性解码）

所有 PC 相对目标按 `Align4(addr+4)+imm` 复算；`0xc0dae9cc → F+0xd5bacc`（全局运行态结构），`0xc088a588 → F+0x834b88`（路径配置结构），`0xc0554c54 → F+0x501d54`（构建断言源码路径）。

**A｜`0xdbcfc` 路径构造与开关（节选 `0xdbcfc..0xdbd1c`、`0xdbd70..0xdbd9e`）**
```
000dbcfc: f7b5     push     {r0, r1, r2, r4, r5, r6, r7, lr}
000dbcfe: acb0     sub      sp, #0xb0
000dbd00: 0025     movs     r5, #0
000dbd02: 544f     ldr      r7, [pc, #0x150]   ; 0xdbe54 = 0xc0dae9cc (全局结构指针)
000dbd04: ed43     mvns     r5, r5
000dbd06: 0c46     mov      r4, r1
000dbd08: 7868     ldr      r0, [r7, #4]       ; 盘符序号
000dbd0a: 0028     cmp      r0, #0
000dbd0c: 75d0     beq      #0xdbdfa
000dbd10: 6130     adds     r0, #0x61          ; 'a' + idx
000dbd14: c2b2     uxtb     r2, r0
000dbd16: 02a8     add      r0, sp, #8
000dbd18: 4fa1     adr      r1, #0x13c         ; -> 0xdbe58 "%c:\u_code_release"
000dbd1a: 79f115ff bl       #0x255b48          ; sprintf(sp+8, "%c:\u_code_release", c)
...
000dbd1e: 2c99     ldr      r1, [sp, #0xb0]    ; ucode id/分支
000dbd20: 0229     cmp      r1, #2
000dbd22: 38d0     beq      #0xdbd96           ; id=2 -> default_binary.bin
000dbd70: 1d22     movs     r2, #0x1d          ; id=0 -> orccode.bin (29 B)
000dbd72: 4ba1     adr      r1, #0x12c         ; -> 0xdbea0 "../ucode/a7la_55/orccode.bin"
000dbd74: 12a8     add      r0, sp, #0x48
000dbd76: 75f196e9 blx      #0x2510a4          ; memcpy/spcpy
000dbd7a: 4348     ldr      r0, [pc, #0x10c]   ; -> 0xdbe88 = 0xc088a588
000dbd7c: 0127     movs     r7, #1
000dbd7e: 0068     ldr      r0, [r0]           ; 目标地址域 [0]
000dbd80: 0019     adds     r0, r0, r4
000dbd82: bf05     lsls     r7, r7, #0x16      ; r7 = 0x40000 (256 KB)
000dbd84: 2b90     str      r0, [sp, #0xac]    ; 保存目标基址
000dbd96: 2422     movs     r2, #0x24          ; id=2 -> default_binary.bin (36 B)
000dbd98: 49a1     adr      r1, #0x124         ; -> 0xdbec0
000dbd9a: 12a8     add      r0, sp, #0x48
000dbd9c: 75f182e9 blx      #0x2510a4
000dbda0: 3948     ldr      r0, [pc, #0xe4]    ; -> 0xdbe88
000dbda4: 0327     movs     r7, #3
000dbda6: c068     ldr      r0, [r0, #0xc]     ; 目标地址域 [3]
000dbda8: 0019     adds     r0, r0, r4
000dbdaa: 7f04     lsls     r7, r7, #0x11      ; r7 = 0x60000
```
同函数内 `0xdbd30 adr r1,#0x138`→`0xdbe6c ../ucode/a7la_55/orcme.bin`（`r2=0x1b`, `r7=1<<0x16`），`0xdbd50 adr r1,#0x138`→`0xdbe8c %s\aorc_pl.bin`（`r7=5<<0x11`），`0xdbdde adr r1,#0x124`→`0xdbf04 %s\%s`。**【已证】**：按 ucode id 选择文件名、以 `0xc088a588` 结构中的偏移＋`r4` 计算目标地址域，并按 256 KB/384 KB/512 KB 量级分块（r7 值）。

**B｜`0xdbcfc` 文件读取与写入目标域（`0xdbf90..0xdbfd4`、`0xdc086..0xdc128`）**
```
000dbf90: 0023     movs     r3, #0
000dbf92: 2246     mov      r2, r4
000dbf94: 3846     mov      r0, r7
000dbf96: 0093     str      r3, [sp]
000dbf98: f8f7a6fe bl       #0xd4ce8            ; VFS op=5 (fseek/lseek)
000dbf9c: 051e     subs     r5, r0, #0
000dbf9e: 04da     bge      #0xdbfaa
000dbfa2: aba0     adr      r0, #0x2ac         ; -> 0xdc250 "ucode loader fseek err of %s"
000dbfaa: 2b98     ldr      r0, [sp, #0xac]    ; 目标基址
000dbfac: 0121     movs     r1, #1
000dbfae: 3b46     mov      r3, r7             ; 读取长度
000dbfb0: 3246     mov      r2, r6             ; 目标缓冲
000dbfb2: f8f783fe bl       #0xd4cbc           ; VFS op=3 (fread)
000dbfb6: b042     cmp      r0, r6
000dbfb8: 06d0     beq      #0xdbfc8
000dbfbc: aca0     adr      r0, #0x2b0         ; -> 0xdc270 "ucode loader fread err of %s"
000dbfce: b0a0     adr      r0, #0x2c0         ; -> 0xdc290 "Load %s to 0x%x successful, size = %d"
...
000dc09a: 0127     movs     r7, #1
000dc09e: bf04     lsls     r7, r7, #0x12      ; CHUNK = 0x40000 (256 KB)
000dc0a0: 9303     lsls     r3, r2, #0xe
000dc0a2: 900c     lsrs     r0, r2, #0x12      ; 整块数 = size >> 18
000dc0a4: 9b0b     lsrs     r3, r3, #0xe       ; 余量 = size & 0x3ffff
000dc0ae: 06d8     bhi      #0xdc0be
000dc0b2: 0a20     movs     r0, #0xa           ; region id = 10
000dc0b6: 3146     mov      r1, r6             ; 目标地址
000dc0b8: 2a46     mov      r2, r5             ; 源缓冲
000dc0b8: 49f0ecff bl       #0x126094          ; 搬运到 DSP/1MB 对齐域
...
000dc104: 71a0     adr      r0, #0x1c4         ; -> 0xdc2cc "Load %u ucode to 0x%x ..."
000dc10e: 1f32     adds     r2, #0x1f
000dc110: 5109     lsrs     r1, r2, #5
000dc112: 4901     lsls     r1, r1, #5         ; 32 B 对齐长度
000dc114: 93f12cee blx      #0x26fd70          ; memset/清零
```
`0x126094`（`ffb5 push ...; 0546 mov r5,r0` 以 `r0`＝region id 0..0xe 查 `0x12643c` 表，按类型 1/4 或 3 选择 `0x126182`／`0x125c7a` 完成实际搬运）是**外载文件字节进入 iDSP 目标域的落地原语**【已证指令；【条件】目标域物理映射）。

**C｜`0xdc132` 路径 B（`../ucode/a7la_55/orccode.bin`＋`orcme.bin` 指针池）**
```
000dc132: 30b5     push     {r4, r5, lr}
000dc134: a9b0     sub      sp, #0xa4
000dc138: 801e     subs     r0, r0, #2
000dc13c: 02a3     adr      r3, #8             ; -> 0xdc148 跳表
000dc156: 7149     ldr      r1, [pc, #0x1c4]   ; -> 0xdc31c = 0xc012ed58 "%c:\u_code_release"
000dc15c: 79f1f4fc bl       #0x255b48          ; sprintf(sp, "%c:\u_code_release", c)
000dc160: 6f49     ldr      r1, [pc, #0x1bc]   ; -> 0xdc320 = 0xc012eda0 "../ucode/a7la_55/orccode.bin"
000dc162: 1d22     movs     r2, #0x1d          ; 29 B
000dc164: 19a8     add      r0, sp, #0x64
000dc166: 74f19eef blx      #0x2510a4          ; 拷贝
000dc16a: 6e49     ldr      r1, [pc, #0x1b8]   ; -> 0xdc324 = 0xc012ed9c "\/" 分隔符
000dc170: 25f18ef8 bl       #0x201290          ; strcat/查找
000dc1a4: 6049     ldr      r1, [pc, #0x180]   ; -> 0xdc328 = 0xc012ee04 "%s\%s"
000dc1ac: 79f1ccfc bl       #0x255b48          ; 拼出完整微码路径
000dc1b4: f8f7defe bl       #0xd4f74           ; 解析路径
000dc1ca: 5948     ldr      r0, [pc, #0x164]   ; -> 0xdc334 = 0xc6800000 (内存上限标记)
000dc1ce: fff75afd bl       #0xdbc86           ; 失败清理/复位
```
`0xdc324` .pool `0xc012ed9c` 指向 `0xdbe9c "\/"`，而 `orcme.bin` 字符串 `0xdbe7d` 由 `0xdbe88` 路径配置结构指针 `0xc088a588` 间接索引（`0xdc16a`/`0xdc17a`）；`0xdc31c..0xdc330` 池完整原字：`c012ed58 | c012eda0 | c012ed9c | c012ee04 | c012ee0c | c0dae9cc`。

**D｜`0xdc380..0xdc418` 1 MB 对齐校验（节选）**
```
000dc380: 6a48     ldr      r0, [pc, #0x1a8]   ; -> 0xdc52c "ERR: The memory setting of ucode..."
000dc382: 6ff10df9 bl       #0x24b5a0
000dc38a: 6b48     ldr      r0, [pc, #0x1ac]   ; -> 0xdc538 "ERR: ucode code address not 1MB aligned"
...
000dc3ce: 2068     ldr      r0, [r4]
000dc3d0: 0003     lsls     r0, r0, #0xc       ; 低 20 位非零即报错
000dc3d4: 59a0     adr      r0, #0x164         ; -> 0xdc53c 同上错误串
000dc3f2: 6068     ldr      r0, [r4, #4]
000dc3f4: 0003     lsls     r0, r0, #0xc       ; sub0/code 亦须 1 MB 对齐
000dc3f8: 5ba0     adr      r0, #0x16c         ; -> 0xdc568 "ERR: ucode sub0 address not 1MB aligned"
```
另 `0xdc3bc: 5204 lsls r2,r2,#0x11`＝`3<<17=0x60000` 为 code/sub0 布局偏移；`0xdc39e b #0xdc226` 走统一失败返回。

**E｜`0xdc41a` UCLD 主解析与 partial_load 派发（节选）**
```
000dc41a: f0b5     push     {r4, r5, r6, r7, lr}
000dc41c: 85b0     sub      sp, #0x14
000dc41e: 74f104f8 bl       #0x25042a          ; 查询 DSP/运行模式 (1/4/3/0)
000dc426: 0a20     movs     r0, #0xa
000dc428: 49f0adfc bl       #0x125d86          ; FW bad-block/分区扫描
000dc42c: 5022     movs     r2, #0x50          ; 读 0x50 B ucode 头
000dc42e: 5948     ldr      r0, [pc, #0x164]   ; -> 0xdc594 = 0xc088a5a0
000dc432: 6ef146ee blx      #0x24b0c0          ; memset(头缓冲,0,0x50)
000dc438: 2878     ldrb     r0, [r5]           ; r5 = 0xdc598 = 0xc0dae9cc
000dc43a: 0128     cmp      r0, #1
000dc440: fff703fc bl       #0xdbc4a           ; 头标志=1 -> main offset 处理
000dc476: 04d0     beq      #0xdc482
000dc478: 4aa0     adr      r0, #0x128         ; -> 0xdc5a4 "ERR: main offset ERR"
000dc486: 4d48     ldr      r0, [pc, #0x134]   ; -> 0xdc5bc = 0xc088a588
000dc488: fff7a6fe bl       #0xdc1d8           ; 总长 <= 5<<0x14 = 0x500000 (5MB) 校验
000dc494: 0128     cmp      r0, #1
000dc498: 00f0d3fb bl       #0xdcc42           ; 新 partial_load -> 读 orccode.bin
000dc4a0: 0a20     movs     r0, #0xa
000dc4a8: 49f0f4fd bl       #0x126094          ; 读头字段 +0x24 起 4 B
000dc4ae: 00f0d8fa bl       #0xdca62           ; 解析 partial 信息
```
`0xdc4b6`/`0xdc4be` 分别打印 `[UCLD] Using older partial_load setting`（`0xdc5c8`）与 `[UCLD] Using new partial_load setting`（`0xdc5f0`）；`0xdc654..0xdc696` 打印 Orccode/Orcme partial0/1/2 大小及 `VOUTONLY/PLVIEW/ENCODE` 用途（`0xdc6c8/0xdc6fc/0xdc738/0xdc774/0xdc7b0/0xdc7e4/0xdc820/0xdcad4`）。构建源码路径池 `0xdc534 = 0xc0554c54 → F+0x501d54`：`Z:\media\CarDv\lost+found\DV360\system\build\a7lsdk_camera\comsvc\..\..\..\src\comsvc\ucld.c`【已证】。

**F｜`0xdcc42` `%c:\u_code_release\orccode.bin` 打开/探测/读头**
```
000dcc42: 5448     ldr      r0, [pc, #0x150]   ; -> 0xdcd94 = 0xc0dae9cc
000dcc44: f0b5     push     {r4, r5, r6, r7, lr}
000dcc46: 95b0     sub      sp, #0x54
000dcc4a: 4068     ldr      r0, [r0, #4]       ; 盘符序号
000dcc4e: 52a1     adr      r1, #0x148         ; -> 0xdcd98 "%c:\u_code_release\orccode.bin"
000dcc50: 6130     adds     r0, #0x61
000dcc52: c2b2     uxtb     r2, r0
000dcc58: 78f176ff bl       #0x255b48          ; sprintf(sp+0x14, fmt, 'a'+idx)
000dcc60: 47f042fd bl       #0x1246e8          ; VFS op=1 (fopen)
000dcc64: 0400     movs     r4, r0
000dcc66: 71d0     beq      #0xdcd4c           ; -> "ucode loader fopen err of %s"
000dcc6e: 2422     movs     r2, #0x24          ; lseek(..., 0x24, SEEK_SET)
000dcc74: f8f738f8 bl       #0xd4ce8           ; VFS op=5 (fseek)
000dcc8a: 0422     movs     r2, #4
000dcc8c: 0121     movs     r1, #1
000dcc92: f8f713f8 bl       #0xd4cbc           ; VFS op=3: 读 4 B 头
000dcc96: 0428     cmp      r0, #4
000dcca6: fff7dcfe bl       #0xdca62           ; 解析头 -> 分块加载
000dccbc: 5248     ldr      r0, [pc, #0x148]   ; -> 0xdce08 "[UCLD] ucode loader fread err of %s, rval:%d, ..."
```
`0xdcd36..0xdcd4c` 同函数内以 `0xdcd38: 43a1 adr r1,#0x10c`→`0xdce48 "%c:\u_code_release\orcme.bin"` 打开 orcme 并调用 `0x1246e8`。VFS 封装层 `0x1246e8`（`str r1,[sp,#8]=1`，2 参：open/fopen）、`0x1246c8`（`=2`，1 参：close/fclose）、`0xd4cbc`（`=3` read）、`0xd4ce8`（`=5` lseek）全部汇聚到 `0xda382: f8b5 push ...; bl #0xe8eb0`（SDK 文件操作分发器）【已证指令；【条件】POSIX 名称对应】。

**G｜`0x2e84c6/0x2e8424` mailbox 日志核心块（`0x2e8404..0x2e84d2`）**
```
002e8422: 3048     ldr      r0, [pc, #0xc0]    ; -> 0x84e8 (运行态对象)
002e8424: 30a1     adr      r1, #0xc0          ; -> 0x2e84e8 "send YUV_IMAGE_DATA_READY(mbx_id0)..."
002e8426: 826c     ldr      r2, [r0, #0x48]
002e8428: c36c     ldr      r3, [r0, #0x4c]
002e842a: 0a20     movs     r0, #0xa           ; 日志级 10
002e842c: 4cf082f9 bl       #0x334734          ; 日志/事件分发
...
002e848a: 4249     ldr      r1, [pc, #0x108]   ; -> 0x2e8598 "send ISP_CMDS_DATA_READY(mbx_id1)"
002e8498: 3fa1     adr      r1, #0xfc          ; -> 0x2e8598
002e849a: 4cf04bf9 bl       #0x334734
002e84c6: 3da1     adr      r1, #0xf4          ; -> 0x2e85bc "send ISP_CMDS_DATA_READY(mbx_ext)"
002e84c8: 4cf034f9 bl       #0x334734
```
**【已证】**：`mbx_id0/1/ext` 这些字符串在 `0x2e69d2..0x2e8e7c` 内被 `r0=0xa` 的日志函数 `0x334734` 使用，描述向 id0/id1/ext 邮箱发送消息；它们是**运行态消息层**，不是微码加载路径本身。实际 iDSP 启动见 §1.3。

### 1.3 加载链闭合与"由谁启动"【已证链／条件映射】

1. **启动入口与回调注册**：启动/DSP 状态机在 `0x12fc86`、`0x133254`、`0x133302`、`0x1b77fe` 调用 FWLD thunk `0xdb770`/`0xdb77c`（`ldr r1,[0xdba08/0xdba0c]; ldrsh r0,[r0,#4]; bx r1`）；UCLD 回调以 VA（bit0=1）注册于 `0xdba30..0xdba44` 与 12 B 表 `0x5633d8..0x563458`：
   - `0xdba38 = 0xc012e695` → `F+0xdb794: 10b5 push {r4,lr}; 00f040fe bl #0xdc41a`（UCLD 主解析）
   - `0xdba3c = 0xc012e689` → `F+0xdb788` → `0xdc8e6`（dsp_fast_boot／重加载，10 处调用 `0xdbcfc`：`0xdc898/0xdc8a2/0xdc8fc/0xdc90a/0xdc91c/0xdc940/0xdc94e/0xdc95e/0xdc98e/0xdc9ac`）
   - `0xdba40 = 0xc012e69d` → `F+0xdb79c` → `0xdc928`；`0xdba44 = 0xc012e6a5` → `F+0xdb7a4` → `0xd62c0`/`0xdc966`
2. **DSP 启动（ARM 侧）**：`0x358cxx` 操作分发器 `0x358cd0: fff7e6fb bl #0x3584a0`；`0x3584a0` 对应源码 `../../../src/dsp/a7l/dsp_boot.c`（串 `0x34a558` 由 `0x34a410` 引用），打印 `============ Booting DSP start to voutonly/encode/decode/%u`（`0x3585cd/0x35859d/0x35856d/0x3585ec`）与 `============ Booting DSP end`（`0x358629`）；先调用 `0x34ade4`（`0x34adfe: 78a1 adr r1,#0x1e0`→`0x34afe0 "**** Waiting ucode(%u) load done ****"`），再调用 `0x34a95c`（`0x34a9a8: d6a1 adr r1,#0x358`→`0x34ad00 "**** BOOT START %d ****"`，并经 `0x24657c` 设置 PRKSYS context key 6）。`0xdb770` 在启动/模式切换处紧邻调用 `0xdbb40` 与 `0x134f9e`（`0x12fc82..0x12fc94`），表明 Bootloader/SDK 初始化先加载 ucode 再启动 DSP。
3. **介质与路径**：`%c:\u_code_release\orccode.bin`／`orcme.bin`（卡/盘符动态）为主运行加载路径；`../ucode/a7la_55/{orcme.bin,orccode.bin,default_binary.bin}`、`%s\aorc_pl.bin` 为 SDK/开发回退路径；`0xdcb60 "ucode load from card or JTAG"` 明示外部来源。**全片无 `ORCC` 魔数；`UCOD` 6 处均为 `AUCODEC`/`UCODE`/`HIDIOCGUCODE` 子串，非 ucode 容器头；固件内不存在上述 `.bin` 微码本体**【已证】。
4. **装入地址空间**：1 MB 对齐的独立 iDSP IMEM/SMEM 域（`0xdc53c/0xdc568`、`0xdc3d0/0xdc3f4`、`0x126094` region 10＋`0x40000` 分块）；槽 10 `0x1504c95 "write_idsp_smem2imem smemAddr 0x%x, caddr 0x%x, iaddr 0x%x, sz %d"` 给出 SMEM→IMEM 契约；`0xdc1d8` 以 `0x500000`（5 MB）为 ucode 总长上限。槽 10 PRK `+0x10=0xc67fffb0` 与载荷起点差非装入基址（E1 判定为栈顶提示），故**真实 iDSP 物理入口地址【未证】**。

---

## 2｜槽 10 三段子映像与微码形态

### 2.1 描述符与三段头结构复核【已证】

PRK 头 `0x1247000`：`71 b3 b6 28 | 01 00 00 00 | 1b 06 e0 07 | 00 90 41 00 | b0 ff 7f c6 | 00 00 00 00 | 90 eb 24 a3`，`L=0x419000`，`zlib.crc32(F[0x1247100:0x1660100])==0x28b6b371`。表 `0x1247100` 三条 16 B `(off,len,crc32,0xffffffff)` 与三段 CRC 全部自洽（复核 E1 §2.1）。

| 子段 | 原片范围 | 长度 | 首 32 B 原字（u32 LE） | 头共性 |
|---|---|---:|---|---|
| S0 | `0x1247900..0x15ba471` | 3,615,601 | `00000030 15000000 00000056 15000000 00000063 15000000 000000f3 15000000` | 4×`(id,0x15000000)`；`+0x20=0x000380bb`、`+0x24=0x07de091e`、`+0x28=0x00000dde` 与 S1 全同 |
| S1 | `0x15ba900..0x161fe0c` | 414,988 | `00000013 15000000 00000021 15000000 0000002f 15000000 0000003d 15000000` | 同模板，id=`0x13/0x21/0x2f/0x3d`；同 `0x380bb/0x07de091e/0xdde` |
| S2 | `0x1620100..0x1660100` | 262,144 | `deadbeef 11112222 00000000 00000800` | 双记录头（§2.3），与 S0/S1 头模板不同 |

S0 `+0x2c..+0x38`：`0000d16c 0026b218 0011df10 00025fb3 9c204000`；S1 `+0x2c..+0x3c`：`000001a8 0005e558 00016dc0 18400000 a8420001`。**【已证】**：`0x15000000` 在 S1 内出现 3,438 次（4-byte 对齐），`0x380bb/0x07de091e/0xdde` 跨段共享，指向同一 ORC 打包器/构建器家族【条件】。

### 2.2 指令熵、字节通道与 Capstone 可解码性实测【已证】

**（a）Shannon 熵与结构密度**

| 区域 | 长度 | 熵 | 可打印 ASCII 占比 | 4 B 对齐 u32 最高频字（次数） |
|---|---:|---:|---:|---|
| S0 全段 | 3,615,601 | 6.639 | 33.8% | `44004800`(3,982)、`9ca00000`(3,875)、`10000002`(3,846)、`9c800000`(3,789) |
| S0 高熵区 `0x1247940..0x14fe000` | 2,844,544 | ≈6.3 | <2% | 见同族；64 KB 块熵 5.13–6.49 |
| S0 Thumb 岛 `0x12e770..0x12eb5c` | 1,004 | — | — | Capstone Thumb **457/457 条、1004/1004 B 全部解码**（ROMFS 初始化，`0x12eb04` 池= `8a 32 fc 66` ROMFS magic） |
| S0 ASCII 串池 `0x14fe3af..0x15ba471` | 770,242 | ≈5.0 | >90% | `/ucode/` 676 处、`idsp` 1,214 处（E1 §2.2） |
| S1 全段 | 414,988 | 6.143 | 33.6% | `15000000`(3,438)、`7000100b`(1,771)、`78001000`(1,649)、`bc03ffff`(1,439)、`0c000003`(1,434) |
| S2 全段 | 262,144 | 4.516 | 25.5% | `00000000`(26,891)、`00800080`(2,179)、`ffffffff`(2,020)、`40404040`(1,250)、`58585858`(501) |
| 对照：槽 5 Thumb/A32 代码 `0xad100..0x460000` | 3,878,656 | — | — | 典型混合 Thumb-2 指令流 |

**（b）4 字节相位与 opcode 字节受限性（关键判据）**

对 4 字节对齐字流分字节通道统计（S0 `0x1247940..0x14fe000` 共 711,088 字；S1 `0x15ba940..0x161fd00` 共 103,664 字；对照槽 5 `0xad100..0x460000` 共 969,664 字）：

| 区域 | byte3 (bits31:24) 取值数／熵 | byte1 熵 | bits[31:26] 取值数 | 最高频 bits[31:26] |
|---|---|---|---:|---|
| S0 | **78 / 5.227**（`07` 68,573；`9c` 61,334；`a8` 57,371；`d4` 36,906） | 4.053（53% 为 `00`） | **27 / 64** | `0x27`(12.54%)、`0x2a`(11.84%)、`0x01`(10.82%) |
| S1 | **90 / 4.883**（`70` 7,894；`72` 7,839；`9c` 7,015；`bc` 6,769；`0c` 6,302） | 5.009 | **40 / 64** | `0x1c`(20.22%)、`0x1b`(9.82%)、`0x1f`(9.49%) |
| 对照槽 5 | **256 / 6.777**（近似均匀） | 6.921 | 64 / 64 | 最高仅 8.7% |

相位检验（移位 0/1/2/3 B 后重算 byte3 取值数）：S0 = **78 / 256 / 256 / 253**，S1 = **90 / 256 / 237 / 213**。相位 0 的强约束唯一，证明为 **4 字节定长字边界**，而非随机数据、压缩流或加密噪声。

**（c）Capstone 连续解码能力（每 4096 B 采样 200 次，线性解码遇首条不可解码即停）**

| 区域 | A32 中位／均值（B） | Thumb 中位／均值（B） | A32 `push{lr}/pop{pc}/bx lr` | Thumb `push{lr}/pop{pc}/bx lr` |
|---|---:|---:|---:|---:|
| 对照槽 2 ARM `0x1900..0x23700` | **1868 / 2113** | — | — | — |
| 对照槽 6 内核 `0x7d5900..0xbc4e00` | **2988 / 2468** | — | — | — |
| 对照槽 5 Thumb `0xad100..0x460000` | 16 / 36 | **1300 / 1837**（最大 4096） | 36 / 9 / 61 | **12,580 / 19,858 / 16** |
| S0 高熵区 `0x1247940..0x14fe000` | **8 / 15** | **30 / 74** | **0 / 0 / 0** | 293 / 14,102（多为 `bdxx` 随机命中）/ 1 |
| S1 `0x15ba940..0x161fe00` | **12 / 22** | **50 / 113** | **0 / 0 / 0** | **1** / 799 / 0 |
| S2 `0x1620100..0x1660100` | 128 / 1336* | 388 / 1514* | **0 / 0 / 0** | 6 / 67 / 0 |

> \* S2 的长解码纯属大片 `00 00` 零填充在 Thumb 下解为 `lsls r0,r0,#0`、在 A32 下解为 `andeq` 的退化结果，**不是代码**。三段的 A32 `push {...,lr}`、`pop {...,pc}`、`bx/mov pc,lr` 全部为 **0**；S0/S1 每 2.8 MB／0.41 MB 仅 293／1 个 Thumb `push{lr}` 命中，较对照槽 5（每 3.88 MB 12,580 个）低两个数量级且无成对栈帧。

**判定【已证】**：S0/S1 的高熵主体**不是标准 ARM/Thumb**，Capstone 无法建立有效控制流；S0 另含 1,004 B 合法 Thumb 代码岛与 770 KB ASCII 调试串池（混合映像），故须将「子段 0 纯微码」精确化为「私有微码＋内嵌 ARM/Thumb 代码岛＋调试串池」。S2 为零填充/图样数据块。

### 2.3 子段 2 `deadbeef 11112222` 头表逐字段拆解

全子段仅 **2 处** `ef be ad de 22 22 11 11`（`0x1620100`、`0x1620500`，间距 `0x400`）；`22 22 11 11` 亦仅此 2 处【已证】。

**记录 1（基 `0x1620100`，`+0x00..+0x3c` 全部非零字段）**
```
01620100  ef be ad de 22 22 11 11 00 00 00 00 00 08 00 00
01620110  00 98 03 00 00 9c 03 00 00 a0 03 00 00 08 02 00
01620120  00 00 a0 01 00 00 c0 01 00 00 e0 01 00 2c 10 00
01620130  00 2c 10 00 00 04 00 00 00 28 00 00 00 00 00 00
```
| 字段偏移 | 原字（字节序） | u32 LE | 可证关系／条件解释 |
|---|---|---:|---|
| `+0x00` | `ef be ad de` | `0xdeadbeef` | 记录标识魔数 1【已证字节；语义未证】 |
| `+0x04` | `22 22 11 11` | `0x11112222` | 记录标识魔数 2／版本标记【已证字节；语义未证】 |
| `+0x08` | `00 00 00 00` | `0x00000000` | 保留／索引 0（两条记录均 0）【已证字节】 |
| `+0x0c` | `00 08 00 00` | `0x00000800` (2,048) | 两条记录共有；疑似对齐块/页大小（与 0x400 记录间距呈 2:1）【条件】 |
| `+0x10` | `00 98 03 00` | `0x00039800` (235,520) | 与 `+0x14`、`+0x18` 等差 `0x400`；与记录 2 `+0x38` 同值【已证数值】 |
| `+0x14` | `00 9c 03 00` | `0x00039c00` (235,776) | `= +0x10 + 0x400`；与记录 2 `+0x3c` 同值【已证】 |
| `+0x18` | `00 a0 03 00` | `0x0003a000` (236,032) | `= +0x14 + 0x400`【已证】 |
| `+0x1c` | `00 08 02 00` | `0x00020800` (133,120) | 与记录 2 `+0x10` 同值【已证】 |
| `+0x20` | `00 00 a0 01` | `0x01a00000` (27,262,976) | `= 0x1a00<<16`；与 `+0x24/+0x28` 等差 `0x200000`【已证】 |
| `+0x24` | `00 00 c0 01` | `0x01c00000` (29,360,128) | `= +0x20 + 0x200000`【已证】 |
| `+0x28` | `00 00 e0 01` | `0x01e00000` (31,457,280) | `= +0x24 + 0x200000`【已证】 |
| `+0x2c` | `00 2c 10 00` | `0x00102c00` (1,056,768) | 与 `+0x30` 完全相同【已证】 |
| `+0x30` | `00 2c 10 00` | `0x00102c00` | 重复字段（疑起止/基址与长度同值，【未证】） |
| `+0x34` | `00 04 00 00` | `0x00000400` (1,024) | 与记录间距 `0x400` 同值【已证】 |
| `+0x38` | `00 28 00 00` | `0x00002800` (10,240) | `= 0x400 × 10`【已证】 |
| `+0x3c` | `00 00 00 00` | 0 | 后续 `0x1620140..0x1620500` 零填充 |

**记录 2（基 `0x1620500`）**
```
01620500  ef be ad de 22 22 11 11 00 00 00 00 00 08 00 00
01620510  00 08 02 00 00 00 30 04 00 00 00 01 00 00 00 00
01620520  00 00 80 02 00 00 00 00 00 00 30 04 00 00 80 02
01620530  00 d8 44 02 00 10 00 00 00 98 03 00 00 9c 03 00
```
| 字段偏移 | 原字 | u32 LE | 可证关系 |
|---|---|---:|---|
| `+0x00..+0x0c` | `efbeadde 11112222 00000000 00000800` | — | 与记录 1 完全相同 |
| `+0x10` | `00 08 02 00` | `0x00020800` | 与记录 1 `+0x1c` 同值 |
| `+0x14` | `00 00 30 04` | `0x04300000` | `= 0x4300<<16`；与 `+0x28` 同值 |
| `+0x18` | `00 00 00 01` | `0x01000000` | `= 0x0100<<16`（16 MiB 量级） |
| `+0x1c` | `00 00 00 00` | 0 | — |
| `+0x20` | `00 00 80 02` | `0x02800000` | `= 0x2800<<16`；与 `+0x2c` 同值 |
| `+0x24` | `00 00 00 00` | 0 | — |
| `+0x28` | `00 00 30 04` | `0x04300000` | 同 `+0x14` |
| `+0x2c` | `00 00 80 02` | `0x02800000` | 同 `+0x20` |
| `+0x30` | `00 d8 44 02` | `0x0244d800` | 唯一非整 0x10000 大值 |
| `+0x34` | `00 10 00 00` | `0x00001000` (4,096) | 页大小量级 |
| `+0x38` | `00 98 03 00` | `0x00039800` | 同记录 1 `+0x10` |
| `+0x3c` | `00 9c 03 00` | `0x00039c00` | 同记录 1 `+0x14`；其后 `0x1620540` 起全零 |

**数据体【已证】**：按 256 B 粒度，S2 仅 13 段非零区（`0x1620100-0200`、`0x1620500-0600`、`0x1620900-1624c00`、`0x1625100-1625400`、`0x1626c00-162c700`、`0x162d200-162d700`、`0x162e300-1630d00`、`0x1631000-1635a00`、`0x1640900-1655b00`、`0x1659900-1659a00`、`0x1659d00-1659e00`、`0x165a100-165a200`、`0x165a900-165f400`），总体 48.8% 为零字节；典型内容为 `0x1620c00: 29 45 14 fe 00 00 25 46 17 fe 00 ff 21 46 1b ff 00 ...`（疑似 5 B/像素 RGBA 图样）、`0x1622798` 起 96 段 `'X'`（`58 58 58 58`）、`0x164090b` 起 `'@'` 与字母数字交替图样。**语义【未证】**：两条 `deadbeef` 记录更像 DSP 内存布局／测试图样描述头，而非指令流；`0x1a00000/0x1c00000/0x1e00000` 与 UCLD 的 1 MB 对齐域是否对应仍无字节闭环【条件】。

### 2.4 可识别的操作码重复模式与 Ambarella ORC 特征【已证模式／条件语义】

1. **S0 头部规则字族**：`0x124793c` 起连续 32 字按 `0x00200000` 递增（`9c204000, 9c400000, 9c600000, ..., 9fe00000`），随后 `00000240, 00000184` 两字描述符，再重复同 32 字序列；`bits[31:26]=0x27` 在 S0 出现 **89,154 次（12.54%）**。该生成式对应 32 路/32 槽的定长编码字段（高 6 位为操作类），是**结构化微码而非随机表**的直接证据；语义（寄存器/通道/分支目标）【未证】。
2. **S1 头部重复模板**：`0b xx xx 70/72/73` 字节序反复出现（`7000100b` 1,771 次、`78001000` 1,649 次、`0c000003` 1,434 次），对应 `bits[31:26]=0x1c`（20.22%）；`0x15000000` 3,438 次与头中 4×(id, `0x15000000`) 一致，疑似模块/内存域常量。
3. **跨版本与跨构建一致性**：REF 与 251 的槽 10 载荷 4,292,704 B **逐字节相同**（CRC `0x28b6b371`）；注意 E1 §2.3 记载的平移值 `0xdce000` 为算术笔误，正确平移为 **`0xdd000`**（REF `0x1247100` → 251 `0x116a100`；REF `0x1504c95` → 251 `0x1427c95`；子段起止 `0x116a900/0x14dd900/0x1543100` 与 E1 所列一致）。
4. **Ambarella ORC 可证特征（外部契约，非 ISA）**：
   - 源码路径族 `/ucode/ccliug/work/official_a7l_ucode_release/ucode/source/{enc,dec}/orccode/...` **338 处**（例 `0x1516fa8`、`0x1504e17`，`dsp_global_encoder.c`、`hdec_mixer.c`、`app_frame_work_JPEG_api_handler.c`），证明 `orccode.bin` 由 ORC C 源码经专有工具链编译；
   - `orccode.bin`/`orcme.bin`/`default_binary.bin`、`aorc_pl.bin` 与 `[UCLD] Orccode/Orcme partial0/1/2 size ... (VOUTONLY/PLVIEW/ENCODE)` 表明微码按运行模式分段装入 1 MB 对齐的 IMEM；
   - `write_idsp_smem2imem`、`DSP_GLOBAL_t size = %d`、`init_cmdmsg: cmd_addr=0x%x, msg_addr=0x%x vdsp info ptr 0x%x` 表明存在 SMEM/IMEM 与命令行消息协议；
   - **但**：以上仅证明"存在私有 ISA 与工具链"，**不提供任何操作码语义、寄存器编号、寻址模式或 VLIW 槽格式**；本地未发现 ORC 汇编器/反汇编器/ISA 手册/带符号微码镜像【已证检索范围】。

---

## 3｜结论：能否靠离线反编译解开微码指令集？

### 3.1 判定：**【已证】不能**（在当前只读原片＋本地工具边界下）

必须区分两件事：**ARM 侧加载链与容器结构已完全可解**（§1、§2.1–2.3 逐指令/逐字段闭合）；**iDSP/ORC 微码指令语义不可解**。具体证据如下，均为可复算的静态缺口，而非笼统判断：

| # | 具体缺口 | 实测证据 | 级别 |
|---:|---|---|---|
| E1 | **无 ISA 文档与工具链** | 本地仅有 Capstone 5.0.7（仅 ARM/Thumb/A32）与 pyelftools 0.33；工作区搜索无 ORC/IDSP 反汇编器、汇编器、编译器、链接脚本、ISA 手册或 SDK 头文件；`ucld.c`、`/source/{enc,dec}/orccode/*.c` 只是断言字符串（338 处） | 【已证】本地检索 |
| E2 | **指令模式不被 Capstone 识别** | S0/S1 A32 中位连续解码仅 **8/12 B**（对照槽 2/槽 6 ARM 为 **1868/2988 B**），Thumb 仅 **30/50 B**（对照槽 5 为 **1300 B**）；A32 `push{lr}/pop{pc}/bx lr` 三段全 **0**；Thumb `push{lr}` 密度较对照低 2 个数量级 | 【已证】 |
| E3 | **私有定长 32 位编码，语义无锚点** | 4 字节相位对齐，byte3 仅 78/90 种取值（对照 256），`bits[31:26]` 仅 27/40 种；存在 `0x9c204000+0x200000k`、`7000100b` 等规则字族与高频重复字 → 可确认是**未知 ISA 的结构化指令流**，但从位场到语义无映射 | 【已证】模式／【未证】语义 |
| E4 | **无 ELF、无符号、无重定位** | pyelftools 实测槽 10 合法 ELF32/LE/ARM **0 个**（全片 139 个全在槽 11）；槽 10 描述符仅 `(off,len,crc32,0xffffffff)`；S0/S1 头仅 `(id,0x15000000)`＋构建常量，无符号表/重定位/入口点 | 【已证】 |
| E5 | **微码本体不在固件内** | `orccode.bin`/`orcme.bin`/`default_binary.bin`/`%c:\u_code_release\*.bin` 由 `ucld.c` 从卡或 JTAG 打开（`0xdcb60`），固件内无对应字节内容，也无 `ORCC` 容器头 | 【已证】路径／【条件】实机文件存在 |
| E6 | **无装入地址／执行入口闭环** | 槽 10 PRK `+0x10=0xc67fffb0` 非装入基址；真实 1 MB 对齐 iDSP IMEM 地址在运行态 `0xc0dae9cc`/`0xc088a588` 结构中生成，无静态唯一落点；`write_idsp_smem2imem` 无 ARM 引用 | 【已证】无静态落点／【条件】运行态映射 |
| E7 | **无源码↔机器码配对样本** | 338 条断言仅给 C 文件名与行号（`%s:%d`），无对应二进制段边界、无调试信息、无已知输入输出向量；无法做语义差分或指令反推 | 【已证】 |
| E8 | **无离线验证手段** | 无 iDSP 模拟器/回读；严格只读边界下无法观察 IMEM 实际内容或执行结果 | 【已证】边界 |

### 3.2 条件性出口（【未证】，当前边界之外）

若同时获得 ① Ambarella A7LS ORC ISA 手册／`orcc` 编译器与反汇编器，② 同版本带符号 `orccode.bin`/`orcme.bin` 或只读 JTAG IMEM 转储，③ iDSP 内存映射及 mailbox 消息号定义，则**可**把 §2.4 的规则字族还原为指令并建立反汇编器。在此之前，§2.2–2.4 的统计只能证明"存在私有定长指令集及其部分打包特征"，**不能反编译出可理解、可修改的微码**。可离线可靠操作的仍限于 D1 §5 的 ARM 侧定位、等长补丁与字符串/容器结构分析。

---

## 4｜证据级别汇总与边界复核

- **【已证】**：两片 SHA-256；§1.1 全部字符串偏移与唯一 `adr`/池指针引用（含 `write_idsp_smem2imem` 0 引用、13 处 `mbx_id*` 归属 `0x2e69d2..0x2e8e7c`）；§1.2 六组核心块原字＋Capstone 逐指令解码；`ucld.c` 源码路径；FWLD/UCLD 回调表与 `dsp_boot.c` 启动链；§2.1–2.4 熵、字节通道、相位、Capstone 对照解码、子段 2 双记录全字段数值、251 平移 `-0xdd000`。
- **【条件】**：规则 B VA 映射与实机 MMU；`0xc0dae9cc`/`0xc088a588` 运行态结构字段语义与卡盘符；`0x126094` region 10 的物理 iDSP 地址；VFS op 码与 POSIX 名对应；`0x1a00000/0x1c00000/0x1e00000` 与 UCLD 1 MB 域的对应；E8 条件性外部工具链出口。
- **【未证】**：`orccode.bin`/`orcme.bin` 真实内容与微码 ISA 语义；子段 2 `deadbeef` 表字段用途；S0/S1 字族位场语义；iDSP 实际执行入口；运行态 NAND `pref`/`calib` 与 sensor 时序。

**操作边界复核**：全程只读原片与 ZIP，仅离线 Capstone/pyelftools 解码与整数/熵运算；未运行、加载、仿真固件或 ARM，未挂载/访问设备、刷写或生成镜像，未改动原片、`HANDOFF.md` 及任何既有报告；仅写出本文件 `analysis/unattended/deep/F2-orc-microcode.md`。
