# D1｜ISP／DSP 二进制定位与反编译可行性实测

**对象**：`analysis/j501_parts/A7LS-Firmware.bin`（REF），48,369,664 B（`0x2e21000`），SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`（本次实算复核一致）。
**对照**：`A7LS-Firmware-251 (1).zip` 内 `A7LS-Firmware.bin`（251），47,204,352 B，SHA-256 `b41fb92bc2a11fa3e3a17293f545077ed830040e52abe1f7e1596ad1d79a1374`（本次实算复核一致）。
**方法**：只读原片字节 + Capstone 5.0.7（`analysis/tools/python`，ARM/Thumb，LE）+ pyelftools 0.33 + 整数/CRC 算术；**未运行、加载、仿真固件或 ARM，未访问设备、未刷写、未生成镜像，未修改原片、HANDOFF.md 或任何已有报告**。输出仅本文件。
**约定**：所有 `F+` 为原片文件偏移（非运行地址）；VA 映射沿用 [T2](/analysis/unattended/T2-load-address.md) 的静态规则 B（PRK `0xad000` 段 `VA = F + 0xc0052f00`，有效域 `F∈[0xad100,0x7d5104)` ↔ `VA∈[0xc0100000,0xc0828004)`），属**已证静态模型、实机 MMU 未证**。证据分级：**【已证】**＝原片字节＋Capstone 逐指令当场可复算；**【条件】**＝依赖静态 VA 模型或外部文件/运行态假设；**【未证】**＝无唯一字节落点或语义未闭合。

---

## 0｜结论速览

| 问题 | 结论 | 级别 |
|---|---|---|
| 字符串落在哪个 PRK 槽 | 用户给出的全部 ISP/DSP/校准线索均落在 **槽 5（PRK 头 `0xad000`，载荷 `0xad100..0x7d5104`，装入提示 `0xc0100000`）**；`DSP_LOG` 2,312 条连续格式串在 `0x16f9ec..0x18f890`，校准站点函数/描述符在 `0x161000..0x166000`、`0x589158..0x589518` | 【已证】 |
| 引用代码形态 | 均为 **标准 Thumb/Thumb-2 ARM 代码**，由 `adr` 就近引用内联字符串池；`0x23b306`、`0x1646a8..0x164846`、`0x164848..0x164874` 已逐指令反汇编闭合 | 【已证】 |
| ISP/DSP 实现形态 | **双层**：ARM 侧（槽 5）为 Thumb/A32 驱动、ISP 命令 mailbox 收发、FPN/BLC/WB 校准逻辑；像素级 iDSP/ORC 微码为独立微码/数据域（槽 10 含 `/ucode/.../orccode/` 断言串，槽 5 含 `orccode.bin`/`orcme.bin` 加载器与 `write_idsp_smem2imem` 证据），Capstone ARM 不可反汇编其指令 | 【已证】形态／【条件】槽 10 与外载 ucode 的精确运行时绑定 |
| IQ／校准参数 | 已定位 **20 项 × 48 B 校准站点描述符表 `F+0x589158..0x589518`**（名称、RAM 地址、3 个 Thumb 指针、使能、ID、数据大小、版本日期），251 版同构；**校准数据本体不在固件内**，在 NAND `pref`/`calib` 与运行态 RAM；固件内只见 FPN 脚本模板与 `DSP_LOG` 字段名字串，未发现可唯一确认的 gamma/demosaic 数值 LUT | 【已证】表结构／【未证】数据本体字段 |
| 三档可行性 | ① ARM 侧定位与反汇编：**可行且已实测**；② 识别参数表／少量等长补丁：**有条件可行**（需重算 PRK CRC 与 UBIFS/UBI 层，且不能改 NAND 校准区）；③ 新增完整自研 ISP 算法：**不可行**（缺 iDSP/ORC 微码 ISA、编译器、IMEM 加载协议、sensor 寄存器与 RAW 时序） | 见 §5 |

---

## 1｜字符串按 PRK 容器归类与确切落点

### 1.1 12 槽双目录表复核（【已证】）

`F+0x00..0x2c` 为 12×LE u32 容器头偏移 `A[i]`，`F+0x80..0xac` 为载荷末端 `B[i]`；10 个有效槽均满足 `h+0x100+L == B[i]` 且 `zlib.crc32(payload) == u32(h+0x00)`（10/10 通过），与 [T8](/analysis/unattended/T8-bytemap.md) §1.2 完全一致。

| 槽 | PRK 头 `h` | 载荷起..止 | `+0x10` 装入提示 | 功能（T8/T2/FINAL-SYNTHESIS） |
|---:|---:|---|---:|---|
| 0 | `0x000800` | `0x000900..0x001100` | `0x00000000` | 总头 |
| 2 | `0x001800` | `0x001900..0x00237a8` | `0xc0000000` | BIOS 低段 ARM |
| 3 | `0x0023800` | `0x0023900..0x00359a8` | `0xc00a0000` | 公共段 |
| 4 | `0x0036000` | `0x0036100..0x00ac9bb` | `0xc0100000` | GZIP BIOS |
| **5** | **`0x00ad000`** | **`0x00ad100..0x007d5104`** | **`0xc0100000`** | **Bootloader 升级程序 + HAL／ISP／DSP 驱动与校准代码** |
| 6 | `0x07d5800` | `0x07d5900..0x00bc4eac` | `0xcd608000` | 内核区（zImage 启动段） |
| 7 | `0x0bc5000` | `0x0bc5100..0x00bd71a8` | `0xc00a0000` | 与槽 3 全同副本 |
| 9 | `0x0bd7800` | `0x0bd7900..0x01246900` | `0x00000000` | ROMFS（137 项资源） |
| **10** | **`0x01247000`** | **`0x01247100..0x01660100`** | **`0xc67fffb0`** | **固定段／栈顶端 + iDSP/ORC ucode 调试串与数据** |
| 11 | `0x01660800` | `0x01660900..0x02e20900` | `0x00000000` | UBI/UBIFS（139 个合法 ELF32/ARM） |

### 1.2 关键词全片分布（【已证】，按原始字节子串计数，与题面总数逐项吻合）

| 关键词 | 总数 | 槽 2 | 槽 3 | 槽 5 | 槽 6 | 槽 7 | 槽 9 | 槽 10 | 槽 11 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `ISP` | 198 | 0 | 0 | **74** | 0 | 0 | 0 | 108 | 16 |
| `isp` | 559 | 1 | 0 | **132** | 4 | 0 | 0 | 216 | 206 |
| `DSP` | 2864 | 3 | 0 | **2515** | 8 | 0 | 0 | 305 | 33 |
| `dsp` | 2141 | 17 | 4 | **606** | 58 | 4 | 0 | 1444 | 8 |
| `AWB` | 51 | 0 | 0 | **46** | 0 | 0 | 0 | 5 | 0 |
| `iq_` | 14 | 0 | 0 | **8** | 0 | 0 | 0 | 1 | 5 |
| `bayer` | 30 | 0 | 0 | **19** | 0 | 0 | 0 | 11 | 0 |
| `ambarella` | 514 | 0 | 0 | 2 | **476** | 0 | 0 | 0 | 36 |
| `FPN` | 173 | 0 | 0 | **143** | 0 | 0 | 0 | 30 | 0 |
| `BLC` | 12 | 0 | 0 | **12** | 0 | 0 | 0 | 0 | 0 |
| `DSP_LOG:` | 2316 | — | — | **2312**（`0x16f9ec..0x18f890` 连续） | — | — | — | — | 4 |

按可打印 ASCII 串（≥5 字符）统计 ISP/DSP/校准相关串：槽 5 共 **3,882** 条，槽 10 共 **1,913** 条，槽 6 共 530 条（主要 `ambarella` 内核驱动串），槽 11 共 368 条（UBIFS ELF 内部串），槽 9 仅 5 条。槽 5 的密集区为 `0x170000..0x190000`（2,337 条 `DSP_LOG`），槽 10 为 `0x14f0000..0x15b0000`（VOUT／iDSP／ORC ucode 断言串）。

### 1.3 题面关键线索串的确切偏移（【已证】）

| 字符串 | 文件偏移 `F+` | 槽 | 规则 B VA（静态模型） |
|---|---:|---:|---:|
| `[12PACKED_RAW]FPN enable` | `0x23ca48`（`ACKED_RAW]FPN enable` 起 `0x23ca4c`） | 5 | `0xc029f948` |
| `[FCL] : Rcv ISP_CMDS_DATA_READY %X %d` | **`0x23ca7c`**（`ISP_CMDS_DATA_READY` 起 `0x23ca88`） | 5 | `0xc029f97c` |
| `[OK]BLC - Test - %d, %d, %d, %d` | `0x164684` | 5 | `0xc01b7584` |
| `[OK]BLC` | `0x164888`、`0x164684` | 5 | `0xc01b7788` |
| `[NG]BLC: Overflow or Unknown bayer pattern!` | `0x16489c` | 5 | `0xc01b779c` |
| `[CAL] Site %s version mismatch (FW:0x%08X, NAND:0x%08X)` | 17 处：`0x162204, 0x162a7c, 0x162c9c, 0x162d84, 0x162e28, 0x162ecc, 0x162f6c, 0x162ff0, 0x1630cc, 0x163f70, 0x1641f8, 0x1648c8, 0x1649a4, 0x164be0, 0x16536c, 0x16571c, 0x166da8` | 5 | 例 `0xc01b77c8` |
| `send ISP_CMDS_DATA_READY(mbx_id1)` / `(mbx_ext)` | `0x2e859d` / `0x2e85c1` | 5 | `0xc033b49d` / `0xc033b4c1` |
| `E:\IDSP_CFG.BIN`、`A:\IDSP_R2Y_CFG__.BIN` | `0x23cf04`、`0x23cfa4` | 5 | `0xc029fe04` / `0xc029fea4` |
| `../ucode/a7la_55/orcme.bin` / `orccode.bin` / `default_binary.bin` | `0xdbe6c` / `0xdbea0` / `0xdbec0` | 5 | `0xc0de15ec` 等 |
| `%c:\u_code_release\orccode.bin` / `orcme.bin` | `0xdcd98` / `0xdce48` | 5 | `0xc0dc27d8` / `0xc0dc2848` |
| `write_idsp_smem2imem smemAddr 0x%x, caddr 0x%x, iaddr 0x%x, sz %d` | `0x1504c95` | **10** | 无 ARM 规则映射 |
| `/ucode/ccliug/work/official_a7l_ucode_release/ucode/source/enc/orccode/...` | 例 `0x1516fa8`、`0x1504e17` | **10** | 无 ARM 规则映射 |

**251 对照（【已证】）**：`[FCL] : Rcv ISP_CMDS_DATA_READY` 在 `F+0x11c804`、`[OK]BLC` 在 `0x346d68/0x346f6c`、`[NG]BLC: ...` 在 `0x346f80`、`[CAL] Site %s version mismatch` 17 处起 `0x3448e8`、`official_a7l_ucode_release` 338 处起 `0x1427e61` —— 同一代码族在 2015/2016 两版均存在，只是槽位整体前移。

---

## 2｜字符串引用点与核心块逐指令反汇编

以下全部为 **Thumb/Thumb-2 线性解码**，地址＝文件偏移，字节取自原片。Thumb `adr` 目标按 `Align4(off+4) + imm` 复算（Capstone 输出 `#imm` 为字节偏移），与字符串偏移逐一吻合。

### 2.1 `[FCL] : Rcv ISP_CMDS_DATA_READY %X %d`（`F+0x23ca7c`）

所在函数起始 `F+0x23b306`（`f7 b5 ff b0 e3 b0` = `push {r0,r1,r2,r4,r5,r6,r7,lr}; sub sp,#0x1fc; sub sp,#0x18c`，栈帧 ≥0x388 B），内含大量 `[STM]`/`[FCL]` 日志与 `adr` 内联串池。引用核心块 `F+0x23c91c..0x23c938`：

```
0023c91c: 896b           ldr      r1, [r1, #0x38]
0023c91e: df9a           ldr      r2, [sp, #0x37c]
0023c920: 56a0           adr      r0, #0x158   ; Align4(0x23c924)+0x158 = 0x23ca7c
0023c922: 0ef03dfe       bl       #0x24b5a0    ; 格式化输出封装（T2 §2.2 已证）
0023c926: 0320           movs     r0, #3
0023c928: 4002           lsls     r0, r0, #9   ; r0 = 0x600 (3<<9)
0023c92a: 2718           adds     r7, r4, r0
0023c92c: b86b           ldr      r0, [r7, #0x38]
0023c92e: 0068           ldr      r0, [r0]
0023c930: 0007           lsls     r0, r0, #0x1c
0023c932: 6cd5           bpl      #0x23ca0e
```

**语义【已证】**：从 `r1+0x38` 与 `sp+0x37c` 取参数，以 `0x23ca7c` 为格式串打印 `%X %d`，随后按 `r4+0x600` 读取状态字并测试 bit31。该函数为 ISP/FCL 帧命令回调（同函数内 `0x23b494: 6ba0 adr r0,#0x1ac`、`0x23b4e0: 63a0 adr r0,#0x18c`、`0x23b4fe: 6aa0 adr r0,#0x1a8`、`0x23b5a0: 50a0 adr r0,#0x140` 均指向 `[STM]`/`[BRK]`/`[AV_FCL]` 日志池）。

### 2.2 `[12PACKED_RAW]FPN enable`（`F+0x23ca48`）

同在 `0x23b306` 函数内，`F+0x23c7bc..0x23c7d6`：

```
0023c7bc: 9c98           ldr      r0, [sp, #0x270]
0023c7be: 4006           lsls     r0, r0, #0x19
0023c7c0: 0ad5           bpl      #0x23c7d8
0023c7c2: a1a0           adr      r0, #0x284   ; Align4(0x23c7c6)+0x284 = 0x23ca48
0023c7c4: 0ef0ecfe       bl       #0x24b5a0
0023c7c8: 0120           movs     r0, #1
0023c7ca: 1af1ddf8       bl       #0x356988
0023c7ce: 7d21           movs     r1, #0x7d
0023c7d0: c900           lsls     r1, r1, #3   ; 0x3e8 = 1000
0023c7d2: 0120           movs     r0, #1
0023c7d4: 0bf120f8       bl       #0x347818
```

前一条并行分支 `0x23c7a4: 0ad5 bpl #0x23c7bc` / `0x23c7a6: a1a0 adr r0,#0x284` → `0x23ca2c "[12PACKED_RAW]VI G enable"`，即按 `sp+0x270` 的 bit25/bit24 分别选择 VI G 与 FPN 标志打印。**【已证】** 该处是 RAW 通路使能与 FPN 开关的日志/通知点；`0x3de708` 的同名串为另一处未找到近距 `adr`（可能经远距池引用，【未证】）。

### 2.3 `[OK]BLC`、`[NG]BLC: Overflow or Unknown bayer pattern!`、`[CAL] Site %s ...`（`F+0x1646xx..0x1648xx`）

校准站点函数族位于 `0x161000..0x166da8`（每个站点有独立的内联格式串拷贝）。核心 BLC 函数 `F+0x1646a8..0x164846`（线性解码 0 无效指令；前接 `0x164650..0x1646a7` 内联串池 `BLC Parameter Wrong!`、`[OK]BLC - Test - %d, %d, %d, %d`）：

**表 2.3-a｜BLC 四通道 Bayer 黑电平计算（原字＋指令）**
```
001646a8: 9889           ldrh     r0, [r3, #0xc]
001646aa: 8033           adds     r3, #0x80       ; 下一行/通道块步长 0x80
001646ac: 598d           ldrh     r1, [r3, #0x2a]
001646ae: 10ab           add      r3, sp, #0x40
001646b0: 401a           subs     r0, r0, r1
001646b2: 1880           strh     r0, [r3]        ; 差值[0] -> sp+0x40
001646b4: 704b           ldr      r3, [pc, #0x1c0] ; 池 0x164878 = 0x00000500
...（重复 4 次，偏移 0x0c/0x0e/0x10/0x12 减 0x2a/0x2c/0x2e/0x30，写入 sp+0x40..+0x46）
001646e4: 0020           movs     r0, #0
001646e6: 185e           ldrsh    r0, [r3, r0]
001646e8: 4242           rsbs     r2, r0, #0      ; 取负
001646ea: 0028           cmp      r0, #0
001646ec: 02db           blt      #0x1646f4
001646ee: 00e0           b        #0x1646f2
001646f0: 95e0           b        #0x16481e       ; -> [NG]BLC 分支
001646f2: 0246           mov      r2, r0
```
`0x1646f4..0x16475e` 对 4 个 `ldrsh` 有符号通道值做绝对值最大比较（`rsbs`/`cmp`/`bge`/`blt` 展开），`0x164766..0x16476c` 做溢出门限比较：
```
00164766: 08b2           sxth     r0, r1
00164768: 1299           ldr      r1, [sp, #0x48] ; 溢出上限
0016476a: 8842           cmp      r0, r1
0016476c: 2fdc           bgt      #0x1647ce       ; 超限 -> 清零输出并返回 -1
```
成功路径把 4 组 u32 常量按字节序写入 `sp+0x40` 输出缓冲（`0x164776..0x164792`）并打印：
```
00164796: 3a4b           ldr      r3, [pc, #0xe8] ; 池 0x164880 = 0x00000580
00164798: 3ba1           adr      r1, #0xec       ; Align4(0x16479c)+0xec = 0x164888 "[OK]BLC"
0016479a: 6b44           add      r3, sp, r3
0016479c: d86b           ldr      r0, [r3, #0x3c]
0016479e: f1f0d3f9       bl       #0x255b48       ; 格式化输出
```
失败路径 `0x16482e..0x164836`：
```
0016482e: d86b           ldr      r0, [r3, #0x3c]
00164830: 1aa1           adr      r1, #0x68       ; Align4(0x164834)+0x68 = 0x16489c
                                                   ; "[NG]BLC: Overflow or Unknown bayer pattern!"
00164832: f1f089f9       bl       #0x255b48
00164836: 0798           ldr      r0, [sp, #0x1c]
00164838: c6f152fb       bl       #0x32aee0
...
00164842: 2846           mov      r0, r5           ; 0 或 -1 (mvns r5,r5 @0x16481a)
00164844: f0bd           pop      {r4, r5, r6, r7, pc}
```
同函数 `0x16461e: 19 a1 adr r1,#0x64` → `0x164684 "[OK]BLC - Test - %d, %d, %d, %d"`，`0x164624: f1f0 90fa bl #0x255b48`。

**表 2.3-b｜站点版本不符函数 `F+0x164848..0x164874`（完整 22 条指令）**
```
00164848: 10b5           push     {r4, lr}
0016484a: 9908           lsrs     r1, r3, #2
0016484c: 9b07           lsls     r3, r3, #0x1e
0016484e: 8900           lsls     r1, r1, #2
00164850: db0e           lsrs     r3, r3, #0x1b
00164852: 06c9           ldm      r1, {r1, r2}
00164854: c468           ldr      r4, [r0, #0xc]
00164856: d940           lsrs     r1, r3
00164858: 5b42           rsbs     r3, r3, #0
0016485a: 2033           adds     r3, #0x20
0016485c: 9a40           lsls     r2, r3
0016485e: 1143           orrs     r1, r2
00164860: 8c42           cmp      r4, r1
00164862: 06d0           beq      #0x164872
00164864: 0b46           mov      r3, r1
00164866: 0146           mov      r1, r0
00164868: 1031           adds     r1, #0x10        ; 站点名 "%s"
0016486a: 17a0           adr      r0, #0x5c        ; Align4(0x16486c)+0x5c = 0x1648c8
0016486c: 2246           mov      r2, r4
0016486e: e6f097fe       bl       #0x24b5a0        ; printf("[CAL] Site %s version mismatch ...")
00164872: 0020           movs     r0, #0
00164874: 10bd           pop      {r4, pc}
```
**【已证】**：`r0` 为站点对象（其 `+0x0c` 为 NAND 版本、`+0x10` 为站点名指针），`r3` 为 FW 版本位段；版本不等时打印 `FW:0x%08X, NAND:0x%08X`。该 22 条指令（44 B）函数体在 17 个校准站点处各有一份拷贝（仅内联格式串地址不同），与 §4.1 描述符表的 `[2]` 指针逐一对应。

### 2.4 校准站点描述符表遍历代码 `F+0x14a844..0x14a88c`（【已证】）

```
0014a844: f8b5           push     {r3, r4, r5, r6, r7, lr}
0014a846: b24f           ldr      r7, [pc, #0x2c8] ; 池 0x14ab10 = 0xc0ee4824 (RAM 表基址)
0014a848: 1526           movs     r6, #0x15        ; 21 次循环
0014a84a: 0024           movs     r4, #0
0014a84c: 6000           lsls     r0, r4, #1
0014a84e: b149           ldr      r1, [pc, #0x2c4] ; 池 0x14ab14 = 0xc05dc048 -> F+0x589148
0014a850: 0019           adds     r0, r0, r4
0014a852: 0001           lsls     r0, r0, #4       ; r0 = i*0x30
0014a854: 4518           adds     r5, r0, r1       ; r5 = 0x589148 + i*0x30
...
0014a872: 6868           ldr      r0, [r5, #4]
0014a874: 2946           mov      r1, r5
0014a876: 4300           lsls     r3, r0, #1
0014a878: 1818           adds     r0, r3, r0
0014a87a: 0001           lsls     r0, r0, #4       ; r0 = [r5+4]*0x30
0014a87c: c019           adds     r0, r0, r7       ; RAM 表项
0014a87e: 3022           movs     r2, #0x30        ; 48 B
0014a880: 06f110ec       blx      #0x2510a4        ; memcpy(0x30 B)
0014a884: 641c           adds     r4, r4, #1
0014a886: b442           cmp      r4, r6
0014a888: e0d3           blo      #0x14a84c
0014a88c: f8bd           pop      {r3, r4, r5, r6, r7, pc}
```
251 版对应池字 `0xc05d4cf8`（`F+0x50adf8`，即 `STATUS` 记录前 0x10）出现在 `0x317c34`、`0x317db8`，说明 **0x30 步长、21 项的表遍历结构跨版本稳定**【已证】。

---

## 3｜ISP／DSP 实现形态与 Capstone 可反汇编边界

### 3.1 标准 ARM32/Thumb 代码（槽 5 为主，【已证】）

- **ELF 检查**：全片 `\x7fELF` 145 处，pyelftools 校验合法 ELF32/LE/EM_ARM **139 处，最早 `0x18013d0`，全部在槽 11（UBI/UBIFS 用户态 ELF）**；槽 5、槽 10、槽 6、槽 2 内 **0 个合法 ELF 头**【已证】。
- **槽 5 ARM 向量表**：`F+0xad100` 8 条 `e59ff028`（`ldr pc,[pc,#0x28]`），`0xad120..0xad12c` 4 条 `e1a00000`，池 `0xad130..0xad14c` 8 个 VA 按规则 B 全部落入合法 ARM 异常片段（T2 §2.2 8/8 已证）。
- **Thumb 密度实测**（按 2 B 对齐统计 `push`/`bx lr`）：槽 5 共 12,894 个 `push`、4,850 个 `bx lr`，密集区 `0xa0000..0x460000`（多区块 300–650 个/64 KB）；A32 代码亦有（如 `0xad100` 向量、`0x7d5900` 页表初始化，T2 §1.5）。`0x23b306` 与 `0x1646a8..0x164846` 已用 Capstone 线性解码 0 误差闭合。
- **校验**：PRK 头 `+0x00` 标准 CRC32 覆盖整段载荷（10/10 自洽）；未见槽 5 内独立的 ELF 节校验、签名或专有 ucode 头【已证】。

### 3.2 独立微码／DSP 域（iDSP/ORC ucode，【已证】形态／【条件】加载绑定）

证据链全部来自原字：

1. **外部 ucode 文件与加载器（槽 5）**：
   - `F+0xdbe58` `%c:\u_code_release`；`0xdbe6c ../ucode/a7la_55/orcme.bin`；`0xdbe8c %s\aorc_pl.bin`；`0xdbea0 ../ucode/a7la_55/orccode.bin`；`0xdbec0 ../ucode/a7la_55/default_binary.bin`；`0xdcd98 %c:\u_code_release\orccode.bin`；`0xdce48 %c:\u_code_release\orcme.bin`。
   - `F+0xdbf2c "UCLD: ERR ucode size(%d) is larger than defined size(%d)"`、`0xdbf6c "ucode loader fopen err of %s"`、`0xdc2cc "Load %u ucode to 0x%x successful, size = %d"`、`0xdc2f8 "UCLD: ERR ucode id %d size is zero"`、`0xdc53c "ERR: ucode code address not 1MB aligned"`、`0xdc568 "ERR: ucode sub0 address not 1MB aligned"`、`0xdc6c8..0xdcad4 "[UCLD] Orccode partial0/1/2 size ... (VOUTONLY/PLVIEW/ENCODE)"`、`"[UCLD] Orcme partial..."`、`0xdcb38 "UCLD: dsp_fast_boot"`、`0xdcb60 "ucode load from card or JTAG"`。
   - 这些串证明 ucode 具有**专有 id / 大小 / 1 MB 对齐代码地址 / 分段 partial 加载**的加载契约，且可从卡或 JTAG 加载；全片未发现 `orccode.bin`/`orcme.bin` 文件内容或 `ORCC`/`UCOD` 专有头魔数【已证】。
2. **槽 10 的 ucode 调试/数据域**：
   - `F+0x1504e17`、`0x1516fa8`、`0x15b60e3` 等 **338 处**含 `/ucode/ccliug/work/official_a7l_ucode_release/ucode/source/enc/orccode/...` 与 `.../dec/orccode/...` 断言路径（如 `still_rm.c`、`still_capture.c`、`hdec_jdec.c`）；`0x1506ab6 "DSP_GLOBAL_t size = %d"`；`0x1504c95 "write_idsp_smem2imem smemAddr 0x%x, caddr 0x%x, iaddr 0x%x, sz %d"`（共享内存 → iDSP IMEM）；`0x1500b63 "init_cmdmsg: cmd_addr=0x%x, msg_addr=0x%x vdsp info ptr 0x%x"`。
   - 槽 10 与 251 版载荷 **4,292,608 B（`0x419000`）逐字节相同**（COMPARE-251-vs-REF §1），首部 `0x1247100` 为 12×u32 描述符表 + 4 条 `00 00 a0 e1`（ARM NOP）+ 大片零，装入提示 `0xc67fffb0` 更像栈顶；`0x14f0000..0x15b0000` 为密集 ASCII 调试串；`0x1257100..0x14e0000` 为高熵 4 字节字流（如 `c7 c3 ff 07 03 00 6b 90 ...`、反复出现 `00 00 xx 9c` / `00 00 xx a8`），**无 ARM prologue/epilogue 密度、无 PC 相对字面量池**。
   - 对槽 10 四条代表串 `0x14feb25`、`0x1504c95`、`0x1516f42`、`0x15b4a20` 在 ±0x400 B 内搜索 `adr`，**0 命中**【已证】；即这些串不由 ARM PC 相对指令直接引用。
3. **ARM ↔ iDSP 邮箱／共享内存证据（槽 5/10）**：
   - `F+0x2e84e6 "send YUV_IMAGE_DATA_READY(mbx_id0), y addr = %X, uv addr = %X"`；`0x2e8530 "send YUV_IMAGE_DATA_READY(mbx_ext), ..."`；`0x2e859d "send ISP_CMDS_DATA_READY(mbx_id1)"`；`0x2e85c1 "send ISP_CMDS_DATA_READY(mbx_ext)"`；`0x2e8568 "snd msg in jpeg encode mode(ext_mailbox)"`；`0x2e8760 "send HDR_DATA_READY(mbx_id1)"`（由 `0x2e8614: 52a1 adr r1,#0x148` 引用）。
   - `F+0x23ca7c "[FCL] : Rcv ISP_CMDS_DATA_READY %X %d"`（ARM 接收端，§2.1）。
   - `F+0x17d32c "DSP_LOG: idsp_cmd_buf_addr = 0x%X"`；`0x17d764 "DSP_LOG: idsp_cfg_size = 0x%X"`；`0x17d78c "DSP_LOG: passA_idsp_cfg_addr = 0x%X"`；`0x17d7b4 "DSP_LOG: passB_idsp_cfg_addr = 0x%X"`。
   - `F+0x506198 "iavobj_set_ext_mailbox"` / `0x5061af "iavobj_clr_ext_mailbox"`；`F+0x2b1954 "iavobj_clr_ext_mailbox API: Invalid IAV object: %d"`。
   - `F+0x14feb25 "VOUT0: configure gamma correction table"`、`0x1500062 "VOUT0: process GAMMA setup command: mode=0x8x"`、`0x1514faf "still_load_plview_FPN_correction_cmd: fpn_in base=0x%x, w=%d p=%d h=%d"`（槽 10）。

**形态判定【已证】**：ISP/DSP 不是单一标准 ARM 可执行体，而是 **ARM 侧控制/校准代码（槽 5 Thumb/A32）＋ iDSP/ORC 微码域（独立 IMEM/SMEM、mailbox `mbx_id0/1/ext` 与 `cmd_addr/msg_addr` 通信）**。槽 10 与外载 `orccode.bin`/`orcme.bin` 的精确运行时关系（是调试串常驻区还是 ucode 镜像的一部分）为**【条件】**，纯静态不能唯一闭合。

### 3.3 Capstone 可反汇编边界一览

| 区域 | 能否用 Capstone ARM/Thumb | 原因与实测 |
|---|---|---|
| 槽 2 `0x1900..0x237a8`（BIOS 低段） | 能（A32） | 向量表与 `0x10000` 异常桩（T2 §1.4），少量区 |
| **槽 5 `0xad100..0x460000`（HAL/ISP/DSP 驱动与校准）** | **能（Thumb 为主 + 局部 A32）** | 12,894 `push`、4,850 `bx lr`；§2 全部函数线性解码 0 误差；须显式跳过内联字符串/字面量池（如 `0x164650..0x1646a7`、`0x23ca12..0x23ca2b`） |
| 槽 5 `0x16f9ec..0x18f890` | **不能（数据）** | 2,312 条连续 `DSP_LOG: ... = 0x%X` ASCII 格式串与 `0x1724b8` 等指针表，非代码 |
| 槽 5 `0x465000..0x5a0000`、`0x589158..` | **不能（数据/表）** | 熵 1.7–6.4，校准站点描述符表与数值表；无连续 ARM 指令流 |
| 槽 6 `0x7d5900..0xbc4eac`（内核区） | 能（A32） | `0x7d5900` 启动页表代码（T2 §1.5），内核镜像；非 ISP 实现核心 |
| 槽 9 `0xbd7900..0x1246900`（ROMFS） | 不能 | 137 项资源目录/文件，非代码段 |
| **槽 10 `0x1247100..0x1660100`** | **不能作为 ARM 代码反汇编** | 无合法 ELF、无 ARM 向量/函数 prologue 密度、4 条代表串 0 个 ARM `adr` 引用；含 iDSP/ORC ucode 调试串与高熵字流，指令集非 ARM（须 iDSP/ORC 专用反汇编器，本地无） |
| 槽 11 `0x1660900..0x2e20900` | 能（仅对 139 个 ELF32/ARM 文件） | 用户态 ELF，与 ISP 微码无关 |

---

## 4｜IQ 参数表／校准数据候选

### 4.1 已证：20 项校准站点描述符表 `F+0x589158..0x589518`（槽 5，960 B）

字段由 20 条 48 B（`0x30`）记录逐项核对＋§2.4 的 `0x14a844` 代码（步长 `0x30`、21 次、池基 `0x589148`）交叉确认；251 版同构（起点 `0x50ae08`，同 20 项、同 ID/大小/版本日期，仅 RAM 基址与代码指针平移）**【已证】**。

| 偏移 `+` | 长度 | 结构字段 | 证据 |
|---|---:|---|---|
| `+0x00` | 8 | 站点名（NUL 填充，8 B） | `STATUS, AF, GYRO, MSHUTTER, IRIS, VIGNETTE, WARP, FPN, SENSOR, WB, ISO, BLC, LENSTILT, FLASH, AUDIO, SENSOR_P, CA, LENSSHIF, CECWIFID, CECEXTRA` |
| `+0x08` | 8 | 保留（全 0） | 20/20 记录实读 |
| `+0x10` | 4 | 运行态 RAM 数据缓冲地址（VA，规则 B 下超出槽 5 域 → RAM） | 例 `BLC: 0xc0aa99a0`，`FPN: 0xc0a88da0`，`IRIS: 0xc0a50ca0` |
| `+0x14` | 4 | Thumb 函数指针（bit0=1，站点专用版本/校验例程） | `BLC → F+0x164230`（`00 b5 push {lr}`）；`AF → 0x161fc8`；`GYRO → 0x16223c` |
| `+0x18` | 4 | Thumb 函数指针（bit0=1，站点版本不符报告例程） | `BLC → F+0x164846`（§2.3-b）；`AF → 0x162174`；`GYRO → 0x16296c` |
| `+0x1c` | 4 | Thumb 函数指针（bit0=1，站点校准执行例程） | `BLC → F+0x16426a`（`ff b5 ...` → 核心 BLC 函数 `0x1646a8`）；`AF → 0x161fd6` |
| `+0x20` | 4 | 使能标志（0/1；FPN=0，CECWIFIK 另表=0） | 19/20 为 1，FPN 为 0 |
| `+0x24` | 4 | 站点 ID（1..0x14） | 与 20 条记录序号一致 |
| `+0x28` | 4 | **NAND 站点数据大小（字节）** | `STATUS 0x800`, `AF 0x100`, `IRIS 0x28000`, `VIGNETTE 0x10000`, `WARP 0x20800`, `FPN 0x200`, `WB 0x100`, `BLC 0x400`, `FLASH 0x2000`, `CECEXTRA 0x800` |
| `+0x2c` | 4 | **站点版本日期 `0xYYYYMMDD`**（对应 `[CAL] Site %s version mismatch (FW:..., NAND:...)`） | `0x20091005`(2009-10-05), `0x20091011`, `0x20100209`, `0x20110216`, `0x20101013`, `0x20120903`, `0x20130128`, `0x20140612` |

**判断【已证】**：字段可识别（名称、RAM 地址、3 个指针、使能、ID、大小、版本日期）；**但 20 项站点数据本体（BLC 0x400、FPN 0x200、WB 0x100、IRIS 0x28000 等，20 项合计 `0x6e220` B＝451,104 B）不在固件镜像内**。旁证：`F+0x110958 "wrong nvd, it should be pref or calib"`、`F+0x122af8 "not enough space in %c to backup pref and calib data"`、`F+0x162204 "[CAL] Site %s version mismatch (FW:0x%08X, NAND:0x%08X)"` —— 数据在 NAND `pref`/`calib` 分区并在运行时装入 RAM。因此**仅凭原片不能识别 BLC/FPN/AWB/Lens 等站点内部字段布局**【未证】。

### 4.2 其他候选与排除

| 候选 | 偏移／大小 | 结构特征 | 能否识别字段 |
|---|---|---|---|
| FPN 校准命令脚本模板（槽 5） | `F+0x145eb0..0x145fd2`，约 0x122 B | 纯 ASCII 脚本：`_calib_load 0`、`FPN status_reset`、`FPN page_create 0 71680 0 BADPIXEL`、`FPN page_create 1 40960 71680 BADPIXEL`、`FPN page_create 2 5120 112640 BADPIXEL`、`FPN badpixel 0 0 0 0 1 %d 24 512 160 160 1 0 70000 1x`、`_calib_save 7`、`_calib_save 0`、`FPN status`；`0x145d7a: 52a1 adr r1,#0x148` → `0x145ec4` 引用，`0x145fd8` 起 Thumb 生成器调用 `fopen`/`fprintf` | **【已证】可识别为脚本模板**；含页大小/偏移/坏点参数，但非二进制 IQ 表，实际坏点图在 NAND/RAM |
| `DSP_LOG` 字段描述串表（槽 5） | `F+0x16f9ec..0x18f890`，2,312 条格式串；指针表例 `0x1724b8: c01c28ec c01c49f0`（→ `0x16f9ec`/`0x171af0`） | `DSP_LOG: bayer_pattern = 0x%X`、`fpn_pixel_mode`、`fpn_pitch`、`fpn_pixels_addr`、`fpn_pixels_buf_size`、`sensor_bayer_pattern`、`awb_tile_num_col/row`、`awb_tile_width/height`、`awb_rgb_shift`、`explict_fpn_enb`、`idsp_cfg_size`、`passA_idsp_cfg_addr`、`passB_idsp_cfg_addr`、`setup_gamma_table`、`gamma_dram_addr` 等 | **【已证】可识别字段名（配置结构契约）**；但只是打印格式串，**不是常驻参数值表**，运行时值在 DRAM/iDSP 配置缓冲 |
| `VOUT` gamma 配置描述（槽 10） | `0x14feb25`、`0x1500062`、`0x15b4a20` | `VOUT0: configure gamma correction table`、`process GAMMA setup command: mode=0x8x`、`ConfigVDec:mailbox daddr=0x%x:size=%d/%d` | **【已证】仅字段名/命令语义**，数值表不在固件内 |
| 数值 LUT（gamma/demosaic 曲线） | 全片 `[0xad100,0x1660100)` 搜索 256 项单调 u8：**0 命中**；u16 单调候选为 `0..0x3ff` / `0..0x270f` 通用数值表，抽验 `0x5936b0` 为 `1c/1d/5a/ff/a0 00 78 00` 等混合常量 | 无可唯一归属 gamma/demosaic 的连续曲线 | **【未证】/ 未发现** |

**251 交叉验证【已证】**：`FPN page_create` 3 处（`0x3bfb78/0x3bfba8/0x3bfbd8`），校准站点表 20 项于 `0x50ae08..0x50b518`，与 REF 同名同大小同版本日期。

---

## 5｜三档可行性结论（含原字依据）

### ① 定位与反汇编 ARM 侧 —— **【已证】可行，且本次已实测完成**

- 全部线索落在槽 5（`0xad100..0x7d5104`），PRK 头 CRC 自洽；向量表、规则 B VA 映射与字符串引用互相印证。
- `0x23c920 adr r0,#0x158`、`0x23c7c2 adr r0,#0x284`、`0x164798 adr r1,#0xec`、`0x164830 adr r1,#0x68`、`0x16486a adr r0,#0x5c`、`0x16461e adr r1,#0x64`、`0x14a84e ldr r1,[pc,#0x2c4]` 均可由 Capstone 5.0.7 逐指令复算，核心块（§2）0 误差。
- 边界：需按内联串池人工切分代码段；槽 10 及 iDSP 微码不可由 ARM Capstone 反汇编。

### ② 识别参数表／打少量补丁 —— **【条件】可识别结构，等长补丁可离线闭合，但校准本体不可改**

- **可识别**：20×48 B 站点描述符表（§4.1）、FPN 脚本模板（§4.2）、`DSP_LOG` 字段契约；结构体字段名与偏移可部分恢复（如 BLC 函数用 `+0x0c/+0x0e/+0x10/+0x12` 与 `+0x2a..+0x30` 的 16-bit 差值、`+0x80` 通道块步长）。
- **补丁前提【已证】**：若改 PRK 载荷内等长字节，必须重算该槽 PRK 头 `+0x00` CRC32（`zlib.crc32(payload)`，小端）并同步文件头 `A[i]`/`B[i]` 与 `0x900` 副本（COMPARE-251-vs-REF §3、T8 §1.2）；若改 UBIFS 内文件，还需重算 UBIFS 节点 `+4` 的 `~zlib.crc32(node[8:],0)`、UBI VID/卷表等（同报告 §3 校验公式）。
- **关键限制【已证】**：BLC/FPN/WB/Lens 等**实际 IQ 值与坏点表不在固件内**，而在 NAND `pref`/`calib` 与运行态 RAM，并带站点版本日期校验（`[CAL] Site %s version mismatch`）。因此仅改固件无法修改实际成像参数；改站点描述符中的版本/大小会触发版本不符或读偏 NAND 数据。
- **未证**：实机 NAND 分区布局、NAND 校准区 CRC/校验算法、升级包到 Bootloader 的交接（FINAL-SYNTHESIS §3.3）均无字节闭环，故补丁仅可静态构造，不可据此刷写。

### ③ 新增完整自研 ISP 算法 —— **【未证】不可行（当前静态材料缺口决定性）**

原字显示像素处理在独立 iDSP/ORC 微码域运行，ARM 侧只发命令与配置：

- **缺 ISA 与工具链**：`write_idsp_smem2imem smemAddr 0x%x, caddr 0x%x, iaddr 0x%x, sz %d`（`0x1504c95`）、`ERR: ucode code address not 1MB aligned`（`0xdc53c`）、`/ucode/.../orccode/...`（`0x1516fa8` 等 338 处）证明存在独立 IMEM 指令空间与专用微码；本地无 iDSP/ORC 指令集手册、汇编器/编译器、链接脚本与调试器，槽 10 高熵字流无法用 Capstone 解码。
- **缺完整微码镜像**：`../ucode/a7la_55/orcme.bin`、`orccode.bin`、`default_binary.bin`、`%c:\u_code_release\orccode.bin`（`0xdbe6c..0xdce48`）指向外部/卡载文件，固件内无该二进制与专有头（`ORCC`/`UCOD` 魔数 0 命中）。
- **缺硬件/时序契约**：`ISP_CMDS_DATA_READY(mbx_id1/mbx_ext)`、`YUV_IMAGE_DATA_READY(mbx_id0)`、`idsp_cmd_buf_addr`、`passA/passB_idsp_cfg_addr`、`DSP_GLOBAL_t`、`sensor_bayer_pattern`、`fpn_pitch/fpn_pixels_addr` 等表明 ISP 与 sensor、VIN、FPN、VOUT、编码器紧耦合，且校准系数在 NAND；缺传感器寄存器表、RAW/Bayer 时序、 mailbox 消息号与共享内存结构完整定义、实机回读与验证手段。
- **结论**：在只读原片与离线反汇编边界下，**只能替换/修补 ARM 侧控制逻辑或等长字符串，不能新增完整自研 ISP 算法**；该结论不依赖运行时假设，属【已证】的静态证据缺口判定。

---

## 6｜证据级别汇总与边界

- **【已证】**：PRK 槽归属与 10/10 CRC；关键词逐槽分布；全部题面字符串确切偏移；§2 各 `adr`/`ldr pool` 引用与逐指令反汇编；§4.1 描述符表 20×48 B 字段与 251 同构；§4.2 脚本模板与 `DSP_LOG` 字段串；§3.1 139 个合法 ELF 全在槽 11、槽 5 Thumb 密度；§3.2 mailbox/ucode 路径原字；§5 三档可行的静态证据边界。
- **【条件】**：规则 B VA 映射与实机装入/MMU；槽 10 与外载 `orccode.bin`/`orcme.bin` 的运行时绑定；`0x2510a4` 作 `memcpy` 的语义（依调用约定与 0x30 长度推断，未展开函数体）；补丁后实机能否启动。
- **【未证】**：NAND `pref`/`calib` 校准数据本体与内部字段；槽 10 高熵字流的精确指令集；`0x3de708` 的引用点；gamma/demosaic 数值 LUT；下载完成到 Bootloader 烧录的交接；任何实机行为。

**操作边界复核**：全程只读原片与 ZIP、离线 Capstone 解码和整数/CRC 运算；未运行、加载、仿真固件或 ARM，未访问设备、刷写或生成镜像，未改动原片、`HANDOFF.md` 及任何既有报告；仅写出本文件 `analysis/unattended/deep/D1-isp-dsp-disasm.md`。
