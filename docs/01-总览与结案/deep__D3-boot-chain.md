# D3：启动链断环逐项反编译追查（只读字节级取证）

## 0｜对象、方法、边界

- **REF 原片**：`D:/360行车记录仪/analysis/j501_parts/A7LS-Firmware.bin`，48,369,664 B（`0x2e21000`），SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`（实算复核一致）。
- **251 对照版**：`D:/360行车记录仪/A7LS-Firmware-251 (1).zip` 内 `A7LS-Firmware.bin`，47,204,352 B（`0x2d04800`），SHA-256 `b41fb92bc2a11fa3e3a17293f545077ed830040e52abe1f7e1596ad1d79a1374`，ZIP CRC `d892b8d7`（实算复核一致）。
- **工具**：Python 3.13.14、Capstone 5.0.7（ARM/Thumb 离线解码）、`struct` 整数算术。全程只读；未运行、加载、仿真、挂载任何固件或 ARM 代码，未访问设备、未刷写、未生成镜像，未改动任何既有文件。输出仅本文件。
- **偏移约定**：`F+` 均为文件偏移；VA 为**静态条件地址模型**（依赖各 PRK 头 `+0x10` 装入提示与运行期 MMU 成立），不作实机执行证明。
- **证据分级**：**【已证】**＝字节＋离线解码当场可复算；**【条件】**＝依赖装入地址／MMU／前级传参假设；**【未证】**＝原片无唯一可证落点或语义未闭合。

---

## 1｜三个向量／启动台逐字节反汇编（REF）

三段装入提示与 VA 换算常量【已证】（均由 `h+0x10` 与载荷起点 `h+0x100` 相减）：

| 段 | PRK 头 h | 载荷起..止 | `+0x10` 装入提示 | VA = 文件 + Δ | 载荷 VA 域 |
|---|---:|---|---:|---:|---|
| A（PRK #1） | `0x1800` | `0x1900..0x237a8` | `0xc0000000` | ΔA=`0xbfffe700` | `0xc0000000..0xc021ea8` |
| B（PRK #4） | `0xad000` | `0xad100..0x7d5104` | `0xc0100000` | ΔB=`0xc0052f00` | `0xc0100000..0xc0828004` |
| C（PRK #5） | `0x7d5800` | `0x7d5900..0xbc4eac` | `0xcd608000` | ΔC=`0xcce32700`（物理）；ΔK=`0x7f832700`（MMU 后 VA，`0x80008000 ↔ F+0x7d5900`） | 见 §1.3 |

### 1.1 段 A：PRK #1 `0x1800`／载荷 `0x1900`（8 条 ARM 异常向量 + 复位入口）【已证】

向量表与填充 `F+0x1900..0x193c` 原字节【已证】：

```
00001900: 00 f3 9f e5 00 f3 9f e5 00 f3 9f e5 00 f3 9f e5
00001910: 00 f3 9f e5 00 f3 9f e5 00 f3 9f e5 00 f3 9f e5
00001920: 00 00 a0 e1 00 00 a0 e1 00 00 a0 e1 00 00 a0 e1
00001930: 00 00 a0 e1 00 00 a0 e1 00 00 a0 e1 00 00 a0 e1
```

`F+0x1900..0x191c` 8× `e59ff300` = `ldr pc, [pc, #0x300]`；A32 PC=指令址+8，故第 i 条读取 `F+0x1900+4i+8+0x300 = F+0x1c08+4i`（VA `0xc0000000+4i+8+0x300 = 0xc0000308+4i`）。`F+0x1920..0x193c` 8× `e1a00000`（`mov r0,r0` NOP）。

向量字池 `F+0x1c08..0x1c24` 原字节【已证】：

```
00001c08: 40 00 00 c0 44 02 00 c0 4c 02 00 c0 54 02 00 c0
00001c18: 5c 02 00 c0 64 02 00 c0 6c 02 00 c0 d0 02 00 c0
```

| 向量 | 文件偏移／原字 | 目标 VA（`条件`，ΔA） | 换算文件偏移 | 该处首指令／语义【已证】 |
|---|---|---|---:|---|
| 0 Reset | `F+0x1c08` `40 00 00 c0` | `0xc0000040` | `0x1940` | `10 0f 10 ee` `mrc p15,0,r0,c0,c0,#0`（复位入口） |
| 1 Undef | `F+0x1c0c` `44 02 00 c0` | `0xc0000244` | `0x1b44` | `03 60 a0 e3` `mov r6,#3`；`f9 ff ff ea` `b 0xc0000234` |
| 2 SVC | `F+0x1c10` `4c 02 00 c0` | `0xc000024c` | `0x1b4c` | `04 60 a0 e3` `mov r6,#4`；`b` |
| 3 PAbt | `F+0x1c14` `54 02 00 c0` | `0xc0000254` | `0x1b54` | `05 60 a0 e3` `mov r6,#5`；`b` |
| 4 DAbt | `F+0x1c18` `5c 02 00 c0` | `0xc000025c` | `0x1b5c` | `06 60 a0 e3` `mov r6,#6`；`b` |
| 5 Reserved | `F+0x1c1c` `64 02 00 c0` | `0xc0000264` | `0x1b64` | `07 60 a0 e3` `mov r6,#7`；`b` |
| 6 IRQ | `F+0x1c20` `6c 02 00 c0` | `0xc000026c` | `0x1b6c` | `48 d0 4d e2` `sub sp,sp,#0x48`；`ff 1f 8d e8` `stm sp,{r0-r12}` |
| 7 FIQ | `F+0x1c24` `d0 02 00 c0` | `0xc00002d0` | `0x1bd0` | `09 60 a0 e3` `mov r6,#9`；`b` |

**复位向量目标【已证】**：`0xc0000040` → `F+0x1940`。8/8 向量目标均落在段 A 自身有效 ARM 指令上，`0xc0000000` 基准自洽。

复位入口 `F+0x1940..0x19a0` 原字节／指令【已证】（VA 列按 ΔA，仅列关键段）：

```
00001940: 10 0f 10 ee 30 1f 10 ee 50 2f 10 ee 10 0f 11 ee
00001950: 01 0a 80 e3 02 0a c0 e3 01 00 c0 e3 01 05 c0 e3
00001960: 02 05 c0 e3 10 0f 01 ee 01 00 a0 e3 10 0f 03 ee
00001970: 06 02 a0 e3 14 00 80 e3 92 0f 0f ee 00 00 0f e1
00001980: c0 00 80 e3 00 f0 21 e1 00 00 a0 e3 00 10 a0 e3
00001990: 00 20 a0 e3 00 30 a0 e3 00 40 a0 e3 00 50 a0 e3
000019a0: 00 60 a0 e3 00 70 a0 e3
```

`0x1940 mrc p15,0,r0,c0,c0,#0` → … → `0x1950 orr r0,r0,#0x1000` / `0x1954 bic r0,r0,#0x2000` / `0x1958 bic r0,r0,#1` / `0x195c bic r0,r0,#0x400000` / `0x1960 bic r0,r0,#0x800000` / `0x1964 mcr p15,0,r0,c1,c0,#0`；`0x196c mcr p15,0,r0,c3,c0,#0`；`0x1970 mov r0,#0x60000000` + `0x1974 orr r0,r0,#0x14` + `0x1978 mcr p15,0,r0,c15,c2,#4`（Ambarella 重映射寄存器）；`0x197c..0x1994` 清 r0-r7；`0x19bc..0x1aa0` 依次切到 `#0x1b/#0x17/#0x11/#0x13/#0x1f` 模式并各设栈；`0x1aa0 mov r0,#0xc0000000; 0x1aa4 orr r0,r0,#0x80000; 0x1aa8 sub r0,r0,#0x10` 读 `[0xc0807ff0]` 与池字比对后写 `1` 并清 16 B；`0x1af4 bl #0xc00007a8`（`F+0x1af4: 6b 01 00 eb` → `F+0x20a8`）、`0x1af8 bl #0xc0000e04`（`01 03 00 eb` → `F+0x2704`）、`0x1afc bl #0xc0000328`（`49 00 00 eb` → `F+0x1c28`），均落段 A 内。**段 A 的复位入口是完整可解码代码，但没有指向段 B/C 的静态跳转边。**

**段 A 内另有辅助异常桩簇【已证，非主向量表】**：`F+0x10000..0x10070`（T2 §1.4 第 2 项），如 `F+0x10000: 5c 00 9f e5 e9 ce ff eb 01 00 e0 e3 a9 ff ff ea`（`ldr r0,[pc,#0x5c]; bl #0xc00022b0; mvn r0,#1; b`），池 `F+0x10034..0x1006c` 为 16 个 `0xc001b7a4` 类 VA 字面量（按 ΔA 落段 A 内 CRC32 表与代码）。它不构成 PRK #1 起点 `0x1900` 的向量表；用途【未证】。

### 1.2 段 B：PRK #4 `0xad000`／载荷 `0xad100`（8 条向量 + BOSS 复位入口）【已证】

向量表与填充 `F+0xad100..0xad12c` 原字节【已证】：

```
000ad100: 28 f0 9f e5 28 f0 9f e5 28 f0 9f e5 28 f0 9f e5
000ad110: 28 f0 9f e5 28 f0 9f e5 28 f0 9f e5 28 f0 9f e5
000ad120: 00 00 a0 e1 00 00 a0 e1 00 00 a0 e1 00 00 a0 e1
```

`F+0xad100..0xad11c` 8× `e59ff028` = `ldr pc,[pc,#0x28]`，第 i 条读取 `F+0xad100+4i+8+0x28 = F+0xad130+4i`；`F+0xad120..0xad12c` 4× NOP。

向量字池 `F+0xad130..0xad14c` 原字节【已证】：

```
000ad130: 24 5e 4b c0 dc 9e 4c c0 c8 9f 4c c0 9c a0 4c c0
000ad140: 8c a1 4c c0 3c a0 4c c0 24 a4 4c c0 94 a2 4c c0
```

| 向量 | 文件／原字 | 目标 VA（ΔB=`0xc0052f00`） | 换算文件偏移 | 该处首 12 B 原字节／首指令【已证】 |
|---|---|---|---:|---|
| 0 Reset | `F+0xad130` `24 5e 4b c0` | `0xc04b5e24` | `0x462f24` | `00 00 a0 e3 17 0f 07 ee 10 0f 11 ee` `mov r0,#0; mcr p15,0,r0,c7,c7,#0; mrc p15,0,r0,c1,c0,#0` |
| 1 Undef | `F+0xad134` `dc 9e 4c c0` | `0xc04c9edc` | `0x476fdc` | `34 d7 9f e5 ff 1f ad e8 00 40 0f e1` `ldr r4,[pc,#0x7d4]; stm sp,{r0-r12,lr}; mrs r0,apsr` |
| 2 SVC | `F+0xad138` `c8 9f 4c c0` | `0xc04c9fc8` | `0x4770c8` | `0d 40 a0 e1 48 d6 9f e5 ff 1f ad e8` `mov r4,sp; ldr ...; stm sp,{r0-r12,lr}` |
| 3 PAbt | `F+0xad13c` `9c a0 4c c0` | `0xc04ca09c` | `0x47719c` | `7c d5 9f e5 ff 1f ad e8 00 40 0f e1` |
| 4 DAbt | `F+0xad140` `8c a1 4c c0` | `0xc04ca18c` | `0x47728c` | `90 d4 9f e5 ff 1f ad e8 00 40 0f e1` |
| 5 Reserved | `F+0xad144` `3c a0 4c c0` | `0xc04ca03c` | `0x47713c` | `e4 d5 9f e5 ff 1f ad e8 00 40 0f e1` |
| 6 IRQ | `F+0xad148` `24 a4 4c c0` | `0xc04ca424` | `0x477524` | `dc d1 9f e5 01 40 ad e8 00 00 4f e1` |
| 7 FIQ | `F+0xad14c` `94 a2 4c c0` | `0xc04ca294` | `0x477394` | `70 d3 9f e5 01 40 ad e8 00 00 4f e1` |

8/8 落点均为合法 ARM 异常入口片段，`0xc0100000` 基准自洽（T2 规则 B 的独立强校验）。复位入口 `F+0x462f24..0x462f74` 解码【已证】：`00 00 a0 e3` `mov r0,#0`；`17 0f 07 ee` `mcr p15,0,r0,c7,c7,#0`（清 cache）；`10 0f 11 ee` `mrc p15,0,r0,c1,c0,#0`；`0x462f30..0x462f44` `orr #0x1000 / bic #0x2000,#1,#0x400000,#0x800000`；`0x462f44 mcr p15,0,r0,c1,c0,#0`；`0x462f48 mov r0,#1; 0x462f4c mcr p15,0,r0,c3,c0,#0`；`0x462f50..0x462f58` 写 `0x60000014` 到 `c15,c2,#4`；`0x462f5c ldr r0,[pc,#0x104]` → `F+0x463668`（`str r1,[r0]`）、`0x462f64 ldr r0,[pc,#0x100]` → `F+0x46366c`（`str r2,[r0]`）保存启动参数 r1/r2；`0x462f6c..` 清 r0-r5 后继续初始化。

紧随向量池 `F+0xad150` 起为 Thumb 代码（`22 49 f8 b5 20 48 09 68 ...`），说明向量表与该段代码同属一套 `0xc0100000` 链接映像【条件】。

### 1.3 段 C：PRK #5 `0x7d5800`／载荷 `0x7d5900`（非向量表；Linux 2.6.38 `stext` 启动台）

`F+0x7d5900` 起**不是**异常向量表，而是 ARM Linux 早期启动 head（`stext` → 查处理器／查机器／验 ATAG → 建页表 → 开 MMU → `__mmap_switched`）。原字节 `F+0x7d5900..0x7d5aa0`（416 B）【已证】：

```
007d5900: d3 f0 21 e3 10 9f 10 ee 3f 62 00 eb 05 a0 b0 e1
007d5910: 4e 62 00 0a 40 00 00 eb 05 80 b0 e1 3d 00 00 0a
007d5920: 4d 00 00 eb 08 d0 9f e5 00 e0 8f e2 10 f0 8a e2
007d5930: 0d f0 a0 e1 a0 81 00 80 98 40 9f e5 04 00 a0 e1
007d5940: 00 30 a0 e3 01 69 80 e2 04 30 80 e4 04 30 80 e4
007d5950: 04 30 80 e4 04 30 80 e4 06 00 30 e1 f9 ff ff 1a
007d5960: 08 70 9a e5 74 00 8f e2 68 00 90 e8 03 00 40 e0
007d5970: 00 50 85 e0 00 60 86 e0 25 5a a0 e1 26 6a a0 e1
007d5980: 05 3a 87 e1 05 31 84 e7 06 00 35 e1 01 50 85 12
007d5990: fa ff ff 1a 0f 30 a0 e1 23 3a a0 e1 03 3a 87 e1
007d59a0: 02 0a 84 e2 00 30 a0 e5 2c 60 9f e5 04 00 80 e2
007d59b0: 26 69 84 e0 06 00 50 e1 01 36 83 e2 04 30 80 94
007d59c0: fb ff ff 9a 02 0a 84 e2 cd 64 87 e3 06 66 86 e3
007d59d0: 00 60 80 e5 0e f0 a0 e1 00 40 60 cd cb 89 41 80
007d59e0: e0 80 00 80 ec 80 00 80 18 81 00 80 02 00 80 e3
007d59f0: 1f 50 a0 e3 10 5f 03 ee 10 4f 02 ee ff ff ff ea
007d5a00: 00 00 a0 e1 10 0f 01 ee 10 3f 10 ee 03 30 a0 e1
007d5a10: 0d 30 a0 e1 03 f0 a0 e1 0c 62 00 ea 2c 30 8f e2
007d5a20: 70 00 93 e8 04 30 43 e0 03 50 85 e0 03 60 86 e0
007d5a30: 00 30 95 e5 01 00 33 e1 03 00 00 0a 38 50 85 e2
007d5a40: 06 00 55 e1 f9 ff ff 3a 00 50 a0 e3 0e f0 a0 e1
007d5a50: 50 81 00 80 44 16 02 80 7c 16 02 80 03 00 12 e3
007d5a60: 08 00 00 1a 00 50 92 e5 05 00 55 e3 02 00 55 13
007d5a70: 04 00 00 1a 04 50 92 e5 10 60 9f e5 06 00 55 e1
007d5a80: 00 00 00 1a 0e f0 a0 e1 00 20 a0 e3 0e f0 a0 e1
007d5a90: 01 00 41 54 00 f0 20 e3 00 f0 20 e3 00 f0 20 e3
```

逐条离线 A32 解码（VA 采用物理模型 `ΔC=0xcce32700`，与 Kconfig `ZRELADDR=0xCD608000` 对应；关键处并列 MMU 后 VA 模型 `ΔK=0x7f832700`）【已证指令／条件地址】：

| F+ 偏移 | 原字 | 指令 | 指向／语义 |
|---|---|---|---|
| `0x7d5900` | `d3 f0 21 e3` | `msr cpsr_c,#0xd3` | SVC，禁 IRQ/FIQ（`stext` 入口） |
| `0x7d5904` | `10 9f 10 ee` | `mrc p15,0,sb,c0,c0,#0` | r9=CPU ID |
| `0x7d5908` | `3f 62 00 eb` | `bl #0xcd62090c` | → `F+0x7ee20c` `__lookup_processor_type`（返回 r5=procinfo） |
| `0x7d590c` | `05 a0 b0 e1` | `movs sl,r5` | r10=procinfo |
| `0x7d5910` | `4e 62 00 0a` | `beq #0xcd620950` | → `F+0x7ee250` `__error_p` |
| `0x7d5914` | `40 00 00 eb` | `bl #0xcd60811c` | → `F+0x7d5a1c` `__lookup_machine_type`（查 r1=machine id） |
| `0x7d5918` | `05 80 b0 e1` | `movs r8,r5` | r8=machinfo |
| `0x7d591c` | `3d 00 00 0a` | `beq #0xcd608118` | → `F+0x7d5a18` `b #0xcd620950` `__error_a` |
| `0x7d5920` | `4d 00 00 eb` | `bl #0xcd60815c` | → `F+0x7d5a5c` `__vet_atags`（检验 r2 所指 ATAG） |
| `0x7d5924` | `08 d0 9f e5` | `ldr sp,[pc,#8]` | 读 `F+0x7d5934 = a0 81 00 80` = **`0x800081a0`** |
| `0x7d5928` | `00 e0 8f e2` | `add lr,pc,#0` | lr=`0xcd608030` → `F+0x7d5930` |
| `0x7d592c` | `10 f0 8a e2` | `add pc,sl,#0x10` | 跳 procinfo+0x10（CPU 初始化／`__create_page_tables` 链） |
| `0x7d5930` | `0d f0 a0 e1` | `mov pc,sp` | **另一条转 `sp` 的边**（同 r3 链终点） |
| `0x7d5938` | `98 40 9f e5` | `ldr r4,[pc,#0x98]` | 读 `F+0x7d59d8 = 00 40 60 cd` = `0xcd604000`（页表基址） |
| `0x7d5940..0x595c` | `00 30 a0 e3 / 01 69 80 e2 / 04 30 80 e4×4 / 06 00 30 e1 / f9 ff ff 1a` | `mov r3,#0; add r6,r0,#0x4000; str r3,[r0],#4×4; teq r0,r6; bne` | 清零 `[0xcd604000,0xcd608000)` 共 16 KiB |
| `0x7d5960` | `08 70 9a e5` | `ldr r7,[sl,#8]` | r7=procinfo `__cpu_mm_mmu_flags`＝`0xc0e` |
| `0x7d5964..0x5990` | `74 00 8f e2 / 68 00 90 e8 / ...` | `add r0,pc,#0x74; ldm r0,{r3,r5,r6}; sub r0,r0,r3; ...` | 自读 `F+0x7d59e0/e4/e8 = 0x800080e0 / 0x800080ec / 0x80008118` 算自相对偏移，写 1 MiB 段描述符 |
| `0x7d5994..0x59c0` | `0f 30 a0 e1 ...` | `mov r3,pc; lsr #0x14; orr r3,r7,r3,lsl#20; add r0,r4,#0x2000; str ...` | 写 `TTBR+0x2000` 起的段描述符（含 `0xcd600000` 映射） |
| `0x7d59c8..0x59d0` | `cd 64 87 e3 / 06 66 86 e3 / 00 60 80 e5` | `orr r6,r7,#0xcd000000; orr r6,r6,#0x600000; str r6,[r0]` | 在 `TTBR+0x2000` 写 `0xcd600c0e`：VA `0x80000000`→PA `0xcd600000` |
| `0x7d59d4` | `0e f0 a0 e1` | `mov pc,lr` | 返回 `F+0x7d5930`（`mov pc,sp`） |
| `0x7d59ec..0x7d59fc` | `02 00 80 e3 / 1f 50 a0 e3 / 10 5f 03 ee / 10 4f 02 ee / ff ff ff ea` | `orr r0,r0,#2; mov r5,#0x1f; mcr p15,0,r5,c3,c0,#0; mcr p15,0,r4,c2,c0,#0; b #0xcd608100` | `__enable_mmu`：开对齐陷、域 `0x1f`、TTBR=`r4` |
| `0x7d5a00..0x7d5a0c` | `00 00 a0 e1 / 10 0f 01 ee / 10 3f 10 ee / 03 30 a0 e1` | `mov r0,r0; mcr p15,0,r0,c1,c0,#0; mrc p15,0,r3,c0,c0,#0; mov r3,r3` | 流水线清空 + 开 MMU + 读 ID |
| **`0x7d5a10`** | **`0d 30 a0 e1`** | **`mov r3,sp`** | **r3 唯一赋值点** |
| **`0x7d5a14`** | **`03 f0 a0 e1`** | **`mov pc,r3`** | **跳 `__mmap_switched`** |
| `0x7d5a1c` | `2c 30 8f e2 ...` | `add r3,pc,#0x2c; ldm ...; teq r3,r1` | `__lookup_machine_type`（池 `F+0x7d5a50`：自相对 `0x80008150`／机器表 `0x80021644,0x8002167c` → `F+0x7eef44,0x7eef7c`，机器号 `0x04c7`＝1223） |
| `0x7d5a5c` | `03 00 12 e3 ...` | `tst r2,#3; ldr r5,[r2]; cmp r5,#5/#2; ldr r5,[r2,#4]; ldr r6,[pc,#0x10]; cmp r5,r6` | `__vet_atags`：池 `F+0x7d5a90 = 01 00 41 54`＝`0x54410001`（ATAG_CORE）；失败置 `r2=0` 返回 |
| `0x7ee20c` | `30 30 8f e2 ...` | `add r3,pc,#0x30; ldm r3,{r4,r5,r6}; sub r3,r3,r4; ...` | `__lookup_processor_type`（procinfo 表 `F+0x7eeedc,0x7eef10`；CPU `0x0007b000/0x0007f000`、`0x560f5810/0xff0ffff0`，MMU flags `0xc0e`） |
| `0x7ee250` | `00 00 a0 e1 fd ff ff ea` | `mov r0,r0; b #0x7ee250` | `__error_p/a` 死循环 |

#### 1.3.1 重点：`0x7d5a14 mov pc,r3` 的 r3 来源完整字节级闭合

**【已证】指令链（全片 `F+0x7d5900..0x7d5a14` 内对 `sp/r13` 的写入仅 `0x7d5924` 一处；对 `r3` 的写入仅 `0x7d5a10` 一处为最终来源）**：

1. `F+0x7d5924`：`08 d0 9f e5` = `ldr sp, [pc, #8]` → PC=`F+0x7d592c`，+8 = **`F+0x7d5934`**。
2. `F+0x7d5934`：`a0 81 00 80` = **`0x800081a0`**（LE）。故 `sp = 0x800081a0`（MMU 后 VA；不是普通栈，而是 Linux `r13=__switch_data` 用法）。
3. `F+0x7d5928`：`00 e0 8f e2` = `add lr,pc,#0` → `lr=0xcd608030`（`F+0x7d5930`）；`F+0x7d592c`：`10 f0 8a e2` = `add pc,sl,#0x10` 进入 procinfo 初始化；返回经 `F+0x7d59d4 mov pc,lr` 到 `F+0x7d5930`：`0d f0 a0 e1` = `mov pc,sp`（**同一 `sp` 的另一条跳转边**）。
4. `F+0x7d59ec..0x7d5a0c` 开 MMU 后，`F+0x7d5a10`：`0d 30 a0 e1` = `mov r3, sp` → `r3 = 0x800081a0`；`F+0x7d5a14`：`03 f0 a0 e1` = `mov pc, r3`。
5. 关于 `0x800081a0` 的解释【已证字节＋条件映射】：`0x7d59c8..0x7d59d0` 写 `0xcd600c0e` 到 `TTBR(0xcd604000)+0x2000`，即 VA `0x80000000..0x800fffff` → PA `0xcd600000..0xcd6fffff`（`VA = PA - 0x4d580000`）；`ZRELADDR=0xcd608000` ↔ `F+0x7d5900`，故 `VA 0x800081a0 ↔ PA 0xcd6081a0 ↔ F+0x7d5aa0`。`F+0x7d5aa0` 实为 byte-for-byte 的 Linux 2.6.38 `__mmap_switched`：

```
007d5aa0: 40 30 8f e2 f0 00 b3 e8 05 00 54 e1 06 00 55 11
007d5ab0: 04 b0 94 14 04 b0 85 14 fb ff ff 1a 00 b0 a0 e3
007d5ac0: 07 00 56 e1 04 b0 86 34 fc ff ff 3a f0 20 93 e8
007d5ad0: 00 90 84 e5 00 10 85 e5 00 20 86 e5 02 40 c0 e3
007d5ae0: 11 00 87 e8 28 02 00 ea
```

解码：`add r3,pc,#0x40`（→ `F+0x7d5ae8`）；`ldm r3!,{r4-r7}`（data_loc=`0x803ce000`, _sdata=`0x803ce000`, __bss_start=`0x803f75ac`, _end=`0x804189cc`）；data 拷贝／BSS 清零循环；`ldm r3,{r4,r5,r6,r7,sp}` 读 `0x803f76e0,0x803d1060,0x80022e38,0x803d3b00,0x803cfff8`；`str sb,[r4]`（processor_id）、`str r1,[r5]`（machine_arch_type）、**`str r2,[r6]`（把内核入口 r2 的 ATAG 指针存入 `__atags_pointer`=VA `0x80022e38` ↔ `F+0x7f0738`）**、`bic r4,r0,#2; stm r7,{r0,r4}`、`b #0x80008478`（→ `F+0x7d5d78`）。

**判定**：`r3` 的**静态来源已闭合**（`sp ← F+0x7d5934 字面量 0x800081a0`）；`0x800081a0` 与 `F+0x7d5aa0 __mmap_switched` 的同一性为**条件已证**（依赖上述 1 MiB 段映射与 `ZRELADDR` 装入成立）。在此模型下，T4 所记「`0x7d5a14 mov pc,r3` 输入未闭合」可由原片字节闭合；但**谁把 r1/r2 交给 `stext` 仍属断环**（见 §2.5、§4）。

---

## 2｜物理 PTB／BootROM／ATAG／DTB 与启动参数来源核查

### 2.1 关键词全片计数与引用位置（REF；251 对照）

| 原字 | REF 命中数 | 251 命中数 | 主要落点与性质【已证】 |
|---|---:|---:|---|
| `ptb` | 28 | 28 | 全部为诊断／帮助串：`F+0x1bfc0 "Get ptb failed\r\n"`、`0x1c1d8 "Set ptb failed\r\n"`、`0x1c26c "Can't get ptb, erase it\r\n"`、`0x1c514 "get ptb failed"`、`0x1c524 "set ptb failed"`、`0x1c538 "ptb"`、`0x1e0e8 "sanitized ptb.dev\r\n"`、`0x223fc "erase [bst\|ptb\|..."`、`0x22a0c "show ptb - flash partition table"`、`0xd80b8`/`0xd83dc`/`0xd88c8`/`0xd88e8`/`0xd8bc4`/`0xd9408`、`0x1249cc`/`0x1249f0`（rtc）、`0x46f6c4 "boss: get ptb failed!"`、`0x50bbcc` 分区名串、`0x55cd8d "ptb"`；另 3 处为压缩／UBI 二进制误命中（`0xb24374`, `0x266b676`, `0x280b888`/`0x280b8ea`）及 `0x02bb6874` 随机串 |
| `PTB` | 9 | 9 | `F+0x1b990 "USB_CMD_SET_FW_PTB_EMMC No support with CONFIG_NAND_NONE."`、`0x1c288 "unable to update PTB!"`、`0x1c37c "PTB on flash is outdated, sanitizing ..."`、`0x1cff0`/`0x1d330 "Get PTB failed!"`、`0x1d458 "PTB load error!"`、`0x1d46c "PTB save error!"`；`0x1643fde`/`0x164e832 "NIPTBcL"` 为 UBI 二进制误命中 |
| `ATAG` | 1 | 1 | `F+0xb50cec "<4>ATAG_INITRD is deprecated; please update your bootloader.\n"`（内核日志串） |
| `atag` | 40 | 40 | `F+0x4634b0 "boss: atag = %08x, %08x"`、`0x46671c "atag_data: 0x%.8x"`、`0xad3b10`（内核符号串区）、`0xb533d9` 等内核日志／符号串 |
| `DTB` | 0 | 0 | 全片 0 命中 |
| `dtb` | 1 | 1 | `F+0xb1292a` 位于压缩／二进制区，非 NUL 结尾可读串 |
| `tag` | 365 | 364 | 大量 UBI 用户态／内核串及代码误命中；与 ATAG_CORE 结构相关的位置见 §2.3 |
| `boot` | 257 | 249 | `F+0x1c42f`/`0x1d00c`/`0x21ec4 "boot <param>\nLoad images from flash to memory and boot"`／`0x223fc` 等 PRK #1 帮助文本；`0x1d930 "netboot"`；其余多为 UBI 用户态 |
| `kernel` | 441 | 443 | `F+0x1bbab "Download 4 kernel files"`、`0x1bbbe "Prkernel is loaded"`、`0x4666ec "boss: Boot Linux kernel"`、`0xb82a9` 等内核串与 UBI |

**关键引用位置【已证】**：
- `F+0x21ddc..0x21e38`（PRK #1，按 ΔA 换算 VA `0xc001ac14..0xc001ac38`）为 22 项指针表：`[0]="get ptb failed"`、`[1]="set ptb failed"`、`[2..22]="bst","ptb","bld","hal","pba","pri","sec","bak","rmd","rom","dsp","lnx","swp","add","adc","raw","stg2","stg","prf","cal","all"`；`F+0x21de8` 原字 `38 ac 01 c0` = `0xc001ac38` → `F+0x1c538 "ptb"`。
- `F+0x56d178..0x56d20c`（PRK #4，VA `0xc05c0078`，T2 §3.2）为 37 项指针表，含 `[1]="ptb"`（`F+0x55cd8d`），被 `0xd8504/0xd8516/0xd8542/0xd8a5c` 用于升级分发与打印。
- `F+0x9c68` 原字 `6c a9 01 c0`（`0xc001a96c` → `F+0x1c26c "Can't get ptb, erase it\r\n"`）与 `F+0xa394` 同字，均为 PRK #1 中**读写 PTB 的代码字面量池**，而非 PTB 数据本体。

### 2.2 物理 PTB 与分区表数据：**未证／否定存在**

全片无 PTB 魔数、无物理块起始／长度／类型／CRC 表结构；`0x0..0x2c` 双目录表只含 12 槽 PRK 头偏移与末端偏移（T8 §1.2）；`0x100..0x3fc` 的 `0x33219fbd` 总头与 `0x200/0x300` 64×u32 表语义未闭合且无分区名／PTB 标志；`F+0x900..0x1100`（槽 0 载荷）实为 A32 硬件初始化代码（见 §2.4）。`0x2212a`/`0x223fc`/`0x56d178`/`0x21ddc` 的 `bst|ptb|bld|...` 全是分区**名称字符串与指针表**，供诊断／升级打印，不是实际 PTB 二进制。

### 2.3 ATAG／DTB 结构核查

**DTB【已证不存在】**：`d0 0d fe ed`（FDT 魔数 BE）、`ed fe 0d d0`（LE）、`de ad be ef`、`U-Boot`、`device_tree` 全片 0 命中；`FDT` 仅 `0x247b264 "FDTWADDLE"`（UBI 内用户态串），`fdt` 仅 `0x1822e35 "isfdtype"`。故运行期参数不是 DTB。

**ATAG_CORE（`01 00 41 54`）全片 8 处逐一判定【已证】**：

| F+ 偏移 | 所在段 | 判定 |
|---|---|---|
| `0xc854` | PRK #4 | `0xc7c8..0xc84c` ATAG 构造函数字面量池（详见下），含 `0x54410001`/`0x54410002`/`0x54410009` 与 `0xc0036208,0xc003620c,0xc00c0000,0xc00c0024,0xc00c0014`；**静态构造代码常量**，非活动 ATAG 数据 |
| `0x4635bc` | PRK #4 | `"boss: NAND_CS = ..."` 字符串旁的常量聚集（`01 00 41 54 02 00 41 54 10 04 04 44 ...`），内核／BOSS 常量表 |
| `0x24d2b0`、`0x24d3ec` | PRK #4 | 与 `0xc002...` 指针混排的数据／代码字面量（如 `0x24d3ec: 01 00 41 54 10 b5 0f 4c` 后半为 Thumb 指令），非 ATAG 实例 |
| `0x7d5a90` | PRK #5 | `__vet_atags` 的比较常量 `0x54410001`（`F+0x7d5a78 ldr r6,[pc,#0x10]`） |
| `0x7db40c`、`0x7eefac` | PRK #5 | 内核 `__tagtable` 条目：`0x7eef7c..0x7eefc4` 为成对 `(tag, parse函数VA)`：`0x54410009→0x8000d388`（CMDLINE）、`0x54410007→0x8000d2d8`、`0x54410006→0x8000d2b0`、`0x54410004→0x8000d248`、`0x54410003→0x8000d1e4`、`0x54410002→0x8000d43c`、`0x54410001→0x8000d4d8`（CORE）、`0x54420005→0x8000dfa8`、`0x54410005→0x8000e02c`；`0x7db40c` 为内核 `.data` 中的 tag 常量。**均为解析表，非运行期参数** |
| **`0x7f070c`** | PRK #5 | **唯一完整静态 ATAG 模板【已证】**：`F+0x7f0708: 05 00 00 00 01 00 41 54 01 00 00 00 00 10 00 00 ff 00 00 00`（CORE：size=5, tag=0x54410001, flags=1, pagesize=0x1000, rootdev=0xff）；`F+0x7f071c: 04 00 00 00 02 00 41 54 00 00 00 01 00 00 60 cd`（MEM：size=4, tag=0x54410002, mem_size=0x01000000=16 MiB, start=0xcd600000）；`F+0x7f072c: 00 00 00 00`（ATAG_NONE）。无 ATAG_CMDLINE／INITRD。该模板 VA `0x80022e08` 在全片仅出现 2 处（`F+0x7db408`、`F+0xaf8fb4`），均在数据指针数组内，**无任何 `ldr` 指令把它作为 r2 传入内核**，故只是静态模板而非已证运行期参数 |

PRK #4 的 ATAG 构造代码 `F+0xc7c8..0xc84c`【已证】：`0xc7c8 mov r0,r5; bl #0xc0055e30` → `0xc7e8 ldr r3,[pc,#0x7c]` 读 `0xc854=0x54410001` 写 `[r6,#4]`；`0xc804 ldr r3,[pc,#0x60]` 读 `0xc85c=0x54410002` 写 `[r6,#4]`；`0xc830..0xc844` 计算 `r1 = r3 + [r3]*4` 并写 `size=0` 结束；`0xc86c=0x54410009`（ATAG_CMDLINE）、`0xc870=0x00000403`（命令行长度 1027）；参数源串／内存尺寸由 `r5` 与 `bl 0xc0055e30` 运行期取得。

### 2.4 芯片级 BootROM／装载器代码：**未见完整件，仅有候选早期硬件初始化代码**

- **首字节【已证】**：`F+0x0000: 00 08 00 00 00 00 00 00 00 18 00 00 00 38 02 00`，是 12 槽目录表而非 ARM 复位向量；CPU 上电不可能直接从 `F+0x0` 取指。目录解析者必在本片之外（芯片掩膜 ROM 或板上另一级引导）。
- **槽 0 载荷 `F+0x900..0x1044`【已证为 A32 代码，非 PTB】**：`F+0x900: cb 00 00 ea` = `b #0xc34`；`F+0xc34: 92 0f 1f ee 14 00 80 e3 06 02 80 e3 92 0f 0f ee`（`mrc p15,0,r0,c15,c2,#4; orr r0,#0x14; orr r0,#0x60000000; mcr p15,0,r0,c15,c2,#4`），字面池 `F+0xd4c=0x70170000`、`F+0xd50=0x104`、`F+0xd58=0x7000c000`、`F+0xd5c=0x4755`、`F+0xd60=0x28000101`、`F+0xd64=0x10d`（`F+0xce4 blx r0`）、`F+0xd70=0xc0f00474`（`F+0xd3c mov pc,r0`）；`F+0xe00..0x1040` 为大量访问 `0xc0f00000`/`0x70170034` 等 Ambarella 时钟／SDRAM 寄存器的循环初始化，止于 `F+0x1040: 0e f0 a0 e1` `mov pc,lr`。这是一段**硬件初始化例程库**，但无向量表、无 12 槽目录解析、无把 PRK 装入各 `+0x10` 地址的搬运代码，入口与调用者【未证】；`+0x10=0x00000000` 不能证明它以 `0x0` 装入执行。
- **PRK #1 `F+0x1900..0x237a8`【已证为 USB 下载／诊断／BST 烧写程序】**：含 `"Entered USB download mode ("`（`0x1bc38`）、`"Download 1 firmware programming file"`（`0x1bb58`）、`"Download 4 kernel files"`（`0x1bba0`）、`"bst length is bigger than 2048\r\n"`（`0x1c2e4`）、`"program %s to PROM ..."`／`"program %s to NAND flash ..."`、`"boot <param>\nLoad images from flash to memory and boot"`（`0x21ed4`）。它是**运行于片上的编程／诊断固件**，不是芯片掩膜 BootROM。

### 2.5 启动参数从哪里来（结论）

1. **内核入口 ABI【已证】**：`F+0x7d5900..0x7d5920` 无任何对 `r1`/`r2` 的写入；`r1` 被 `__lookup_machine_type`（`0x7d5a1c`）比较，随后在 `__mmap_switched` 存到 `0x803d1060`；`r2` 被 `__vet_atags`（`0x7d5a5c`）检查 `[r2]=5或2` 且 `[r2+4]=0x54410001`，随后存到 `__atags_pointer`（VA `0x80022e38` ↔ `F+0x7f0738`）。故 `r1=machine id`、`r2=ATAG 物理首地址` 是 **PRK #5 的外部入口参数**【已证 ABI／条件装入】。
2. **参数构造者【已证代码，未证运行值】**：PRK #4（BOSS）在 `F+0xc7c8..0xc84c` 构造 ATAG_CORE/MEM/CMDLINE，字面池 `F+0xc850..0xc870`；同段有 `F+0x4634b0 "boss: atag = %08x, %08x"`、`F+0x4666ec "boss: Boot Linux kernel"`（由 `F+0x46665c add r0,pc,#0x88` PC 相对引用）、`F+0x466708 "machine id: 0x%.8x"`、`F+0x46671c "atag_data: 0x%.8x"`、`F+0x466730 'cmdline: "%s"'`、`F+0xadc98 "console=ttyS1 ubi.mtd=lnx root=ubi0:linux rootfstype=ubifs"`。`F+0x466684: 33 ff 2f e1` `blx r3`（`r3=[[r4,#0xc]+4]`）为 BOSS 跳向内核的运行期函数指针。**静态模板 `F+0x7f0708` 与静态 cmdline `F+0xadc98` 均未被代码作为 r2 传入证明**。
3. **判定**：启动参数来自**前级 BOSS 运行期构造并通过 r1/r2 传递**；原片只保存了构造器代码、静态模板与打印格式串，**运行期实际 ATAG 首地址／内存大小／machine id／cmdline 均不在原片字节中【未证】**，且非 DTB。

---

## 3｜251 对照版交叉验证（槽位前移 `0x77000`）

对齐规则：REF 槽 4（BIOS gzip `0x36000`）在 251 中不存在，故 REF 槽 5/6/9/10 对应 251 槽 5/6/9/11，文件偏移统一减 `0x77000`；REF 槽 2/3 与 251 槽 2/3 同址 `0x1800`/`0x23800`。251 各段 `+0x10` 装入提示与 REF 完全相同。

| 段 | REF 载荷 | 251 载荷 | 251 Δ（VA=文件+Δ） | 向量／启动台一致性 |
|---|---|---|---:|---|
| A（PRK #1） | `0x1900` | `0x1900` | `0xbfffe700` | 向量 32 B、池 32 B **0 差异**；`0x1900..0x1c08` 776 B 仅 **14 B** 不同 |
| B（PRK #4） | `0xad100` | `0x36100` | `0xc00c9f00` | 向量＋NOP 48 B **0 差异**；池 32 B **10 B** 不同；复位入口 `0x462f24` ↔ `0x3e5f3c` 0x8c B **0 差异**；vec1 异常片段 `0x476fdc` ↔ `0x3fafdc` 0x20 B **0 差异** |
| C（PRK #5） | `0x7d5900` | `0x756900` | 物理 `0xcceb1700`；VA `0x7f832700` | `0x7d5900..0x7d5aa0` 416 B 仅 **7 B** 不同；`__mmap_switched` 指令 `0x7d5aa0..0x7d5ae8` **0 差异** |

**逐字节差异明细【已证】**：

1. **槽 A（REF `0x1900..0x1c08` vs 251 同址，14/776 B）**：
   - `F+0x1b1c..0x1b1d`：`06 4d`（REF `0xeb004d06` = `bl #0xc001363c` → `F+0x14f3c`）→ `c6 4b`（251 `0xeb004bc6` = `bl #0xc001313c` → `F+0x14a3c`），异常公共处理函数内一处调用位移变化（目标 VA 差 `-0x500`）。
   - `F+0x1bd9,0x1bdd,0x1be1,0x1be5,0x1be9,0x1bed,0x1bf1,0x1bf5`：`44,75,76,77,97,98,99,19` → `40,71,72,73,93,94,95,15`；`F+0x1c00..0x1c05`：`cc c7 ... e8 c9` → `98 c2 ... b4 c4`；均为日期／版本字符串区（REF `0x1bb3c "Jun 27 2016"`，251 为 2015-08-03 构建）。向量表与 8 个目标字**逐字节相同**。
2. **槽 B（REF `0xad130..0xad14c` vs 251 `0x36130..0x3614c`，10/32 B）**：
   - REF 池 `24 5e 4b c0 | dc 9e 4c c0 c8 9f 4c c0 9c a0 4c c0 8c a1 4c c0 3c a0 4c c0 24 a4 4c c0 94 a2 4c c0`
   - 251 池 `3c fe 4a c0 | dc 4e 4c c0 c8 4f 4c c0 9c 50 4c c0 8c 51 4c c0 3c 50 4c c0 24 54 4c c0 94 52 4c c0`
   - 换算：`vec0` `0xc04b5e24 → 0xc04afe3c`（Δ=`-0x5fe8`，复位入口 `F+0x462f24 → F+0x3e5f3c`）；`vec1..vec7` 统一 `-0x5000`（如 `0xc04c9edc → 0xc04c4edc`，`F+0x476fdc → F+0x3fafdc`）。**8/8 新目标在 251 内同样命中合法 ARM 指令**；代码本体不变，仅因 BOSS 映像内代码布局前移而重定位池字。
3. **槽 C（REF `0x7d5900..0x7d5aa0` vs 251 `0x756900..0x756aa0`，7/416 B）**：
   - `F+0x7d5908: 3f 62 00 eb` → `41 62 00 eb`（`bl` 目标 `F+0x7ee20c → F+0x76eb0c`，Δ`-0x77000`，`__lookup_processor_type` 随段平移）；
   - `F+0x7d5910: 4e 62 00 0a` → `50 62 00 0a`（`__error_p` 同样平移）；
   - `F+0x7d5a18: 0c 62 00 ea` → `0e 62 00 ea`（`__error_a` 的 `b` 平移）；
   - `F+0x7d59dc: cb 89 41 80` → `4b 69 41 80`（`0x804189cb → 0x8041694b`，内核 `_end` 自相对 VA 字面量变了 0x2070? 实为 `0x804189cb-0x8041694b = 0x2080`）；
   - `F+0x7d5a54: 44 16 02 80` → `4c 16 02 80`、`F+0x7d5a58: 7c 16 02 80` → `84 16 02 80`（机器表 VA `0x80021644/0x8002167c → 0x8002164c/0x80021684`，+8）；
   - **`F+0x7d5924` `08 d0 9f e5`、`F+0x7d5934` `a0 81 00 80`、`F+0x7d59d8` `00 40 60 cd`、`F+0x7d5a10` `0d 30 a0 e1`、`F+0x7d5a14` `03 f0 a0 e1` 两版逐字节完全一致**，即 `r3 ← sp ← 0x800081a0` 链与 `TTBR=0xcd604000` 在 251 中不变。
   - `__mmap_switched` 代码 `F+0x7d5aa0..0x7d5ae8` ↔ `F+0x756aa0..0x756ae8` 完全一致；其后 `.data` 指针数组有 10 B 变化（如 `0x803ce000 → 0x803cc000`、`0x804189cc → 0x8041694c`），对应两版内核映像尺寸差。
4. **ATAG／PTB／DTB 对照**：251 同样具 8 处 `0x54410001`、1 处 `IKCFG_ST`（`F+0xa59e44`，REF `0xad8ec4`）、`ptb` 28 处、`PTB` 9 处、`ATAG` 1 处、`DTB` 0 处、`d00dfeed` 0 处；251 `F+0x77170c` 有与 REF `F+0x7f070c` 同构的静态 ATAG_CORE/MEM/NONE 模板（MEM start 同为 `0xcd600000`）。两版均**无物理 PTB、无 BootROM、无 DTB**。

**交叉验证结论【已证】**：三段向量／启动台的**结构、装入提示、入口 ABI、r3 来源链在两版间高度稳定**，变化仅为链接重定位常量、调用位移与构建日期；251 独立复现并加固了 §1 的全部字节级结论，同时同样不具备跨段静态跳转边。

---

## 4｜终判：能否从原片字节证明「从上电到内核启动」的完整链

**结论：不能【已证否定当前可宣称性】。** 原片可证明三段各自在给定装入地址下的 ARM 向量／启动台自洽，且 `0x7d5a14 mov pc,r3` 的 r3 来源已在本轮由字节级闭合；但从上电复位到内核 `start_kernel` 之间仍存在多个必须由片外证据补齐的断环：

| 环节 | 判定 | 依据／缺口 |
|---|---|---|
| 上电 → 首字节 `0x0` 目录表 → 装载各 PRK | **未证（断环 1）** | `F+0x0` 是 12 槽目录表而非复位向量；无芯片掩膜 BootROM／BST 代码、无物理 PTB／NAND 块映射；槽 0 仅为硬件初始化例程库，无目录解析与搬运边 |
| PRK #1 → BIOS/PRK #3 → PRK #4 BOSS → PRK #5 内核 | **未证（断环 2）** | 三段 `+0x10` 各自自洽但无一条已核静态跨段跳转边；BOSS `F+0x466684 blx r3` 使用运行期函数指针 `[[r4,#0xc]+4]`，静态目标不在原片 |
| `r1=machine id`／`r2=ATAG` 的来源 | **未证（断环 3）** | `stext` 对 r1/r2 零写入（外部入口 ABI）；PRK #4 有 ATAG 构造器与格式串、PRK #5 有 `__vet_atags` 与静态模板 `F+0x7f0708`，但无运行期 ATAG 首址／machine id／cmdline 实值；静态模板无代码引用 |
| 装入地址与 MMU 运行态 | **条件已证** | `+0x10` 与页表代码、Kconfig `ZRELADDR/PARAMS_PHYS` 数值吻合；未证实机装入／MMU 生效／`0xcd604000` 页表实际写入 |
| 内核 → 挂载 rootfs／用户态 | **未证（断环 4）** | 仅 4 项最小 cpio；PRK #9 UBI 卷表／UBIFS 树结构可静态重建，但实机 attach／挂载与 cmdline `ubi.mtd=lnx root=ubi0:linux` 未证 |

**哪一环必须靠板上只读回读或芯片手册**：
1. **断环 1（最关键）**：芯片掩膜 BootROM 复位入口与启动介质选择、物理 PTB 结构与块布局——**必须靠芯片手册（Ambarella A7LS BootROM / BST / PTB 文档）＋板上只读回读（flash/PTB 原始块）**；原片字节不含此二者。
2. **断环 2／3 的运行态量**：BOSS 跳内核时的 `r3` 函数指针实际目标、`0xc0db2258/0xc0db23b0/0xc0db2dcc` 等超出装入域的运行态全局槽、实际 ATAG 首址／内存大小／machine id／cmdline、重启／升级交接标志——**必须靠板上只读内存回读或 JTAG 只读转储**。
3. **断环 4**：MMU 实际段表内容、MTD 分区与 ECC、UBI attach／rootfs 挂载——**必须靠板上只读回读／运行日志**。

**边界声明**：以上均为离线只读静态取证；未运行、加载、仿真任何固件或 ARM 指令，未挂载、访问设备、刷写或生成镜像，未改动原片与任何既有报告。输出仅 `D:/360行车记录仪/analysis/unattended/deep/D3-boot-chain.md`。
