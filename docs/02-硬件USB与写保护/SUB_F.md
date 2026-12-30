# SUB_F：slot6_kernel.bin 的 FIO/NAND 驱动反推（离线 capstone），与 a7l BLD 逐项对照

数据源：`nand_dumps/slot6_kernel.bin`（4,126,124 B，VA 基址 0x80008000，VA = 文件偏移+0x80008000）。
工具：`_subf_dis.py`（线性反汇编+PC 字面量解析）；产物 `_subf_nand.txt`（0x80209000..0x8020c000）、
`_subf_probe.txt`（0x802fbe00..0x802fcf60）、`_subf_r2.txt`（0x80034000..0x80037200）、`_subf_r1.txt`（0x800306c0..0x80030dc0）。
未接触 USB/硬件；仅读本地文件。

---

## 0. 结论摘要（先看这里）

1. **kernel 的 NAND/FIO 驱动**就是 `drivers/mtd/nand/ambarella_nand.c`（字符串 0x803a13f0），全部逻辑在一个大函数
   `nand_amb_request`（0x80209dbc..0x8020a46c）+ probe（0x802fc250..0x802fce54）。
2. **0xf1170000 不是 FIO 基址**，是 **RCT**（`arch/arm/plat-ambarella/boss/generic/rct/a7l.c`，0x800358ec 处字符串；0x80035f00/0x80035f24 写的是 RCT+0x12c/+0x124）。FIO 基址在 probe 里从板级 resource `"registers"` 取，存 `[chip+0x3ec]`，是运行期指针（不是常量）。
3. kernel 发 NAND 命令用 **[FIO+0x124] = 地址/偏移 | op**（op=2 reset、7、9 erase、0xa 读 ID、0xc 读状态；**0xe/0xf 不写 0x124**，数据读写只靠 [FIO+0x00] 模式位 + [FIO+0x120] + DMA 描述符 + [FIO+0x84] + [FIO+0x80] 触发）。
4. **kernel 对每个请求都做 `[FIO+0x120] = ([chip+0x41c] | 0x400 | …)`——0x400 是必置位**（0x80209de0..dec）。
   a7l 的读页路径置了 0x400（0xc00149e4），**擦除（0xc0013acc）和页编程（0xc0014148）漏了 0x400**（见 §7 D1）。
   注：`_erasetest.log` 已试过 a7l ctx|0x400 无效（单点加 0x400 不够，见 §8）。
5. kernel 与 a7l 在 **DMA 描述符字（word0）、[FIO+0x80]/[+0x84]、[+0x124] 的 offset|9 / |0xc、[FIO+0x8c] 清理、[+0x150] 清零、[FIO+0x00] 的 0x15/0x11/0x1 模式位**上逐位一致（用 a7l 实测读回值核对，见 §7）。
6. kernel **没有**任何 unlock/protect/magic 写；WP 只是 probe 里 `gpio_direction_output(wp_gpio, 1)`。
   kernel 额外做的只有：probe 写 6 个时序寄存器 +0x128..+0x13c（平台数据表给出）并在时钟事件里重算；[+0x120] 的基值位与 a7l 的 ctx 有几处不同（§7 D2、D3）。

---

## 1. 驱动定位（函数地图）

| 地址 | 含义 | 证据 |
|---|---|---|
| 0x802fc250 | `ambarella_nand_probe`（platform_driver 0x803eb658 的 probe） | 0x803eb658=0x802fc250，name 0x803eb66c="ambarella-nand" |
| 0x8020b1b4 | `amb_nand_cmdfunc`（chip->cmdfunc，[chip+0x34]） | 0x803a149c 日志 "%s: 0x%x, %d, %d" |
| 0x8020b074 | `nand_amb_read_data`（读页主/OOB） | 0x802fced0 表项、0x803341f0 |
| 0x8020b114 | `nand_amb_write_data` | 0x803341f4 |
| **0x80209dbc** | **`nand_amb_request`（全部 FIO 访问核心）** | 0x8020a444 字面量=0x80322754 "nand_amb_request" |
| 0x80209ce8 | DMA 完成 IRQ handler（"ambarella-fio-dma"） | probe 0x802fc4f4..514 注册 |
| 0x80209d50 | 命令完成 IRQ handler（"ambarella-fio-cmd"） | probe 0x802fc4b4..4d4 注册 |
| 0x8020a578 | 通用 DMA 通道回调（写 [chip+0x400]=status） | probe 0x802fc534..538 |
| 0x8020a5c8 | `ambarella_nand_system_event`（时钟变化时重算时序→+0x128..+0x13c） | 0x802fcf40、0x803341dc |
| 0x80209b7c / 0x80209bfc | resume / suspend（只动 completion/时钟，不动 FIO） | — |
| 0x80030c98 | 通用 DMA `ambarella_dma_xfr(desc, chan=0)`（写 0xf0012000+0x300..30c/380） | 0x80209f0c / 0x8020a1a4 调用 |
| 0x80031790 / 0x80031804 | FIO-DMA 状态字解码（0x1000000=OK，0x2000000→-2，0x4000000→-1），打印 "fio dma … error" | 0x803840f4/118/13c 字符串 |

**FIO 基址来源**：probe 0x802fc2f4..0x802fc32c：
`platform_get_resource_byname(pdev, IORESOURCE_MEM, "registers")`（字符串 0x80383f20 "registers"），`ldr r3,[r0]`（resource->start）直接存 `[chip+0x3ec]`。
`"dma"` resource（字符串 0x803841bc）经 0x80038244（地址翻译，默认 +0x4d600000）后存 `[chip+0x3f0]`——即 a7l 里的 0x60000000 **FIO 数据口 DMA 地址**。

**纠错**：HANDOFF 7.6 所说"kernel FIO 基址 0xf1170000、[FIO+0x124]=0x3f770000、[FIO+0x12c]=0x69300"不成立：
0x80035f00/0x80035f24 是 RCT（0xf1170000）的 a7l.c 时钟寄存器写（0x800358ec="…/rct/a7l.c"）；RCT 只在 probe 被读一次
（0x802fc580: `[0xf1170000+0x34]` 的 bit5→页大小 2K/512、bit6→[chip+0x41c]|=0x400000），与 FIO 寄存器块无关。

---

## 2. FIO 寄存器块在 kernel 里访问到的全部偏移（基址 = [chip+0x3ec]）

| 偏移 | 访问 | kernel 写入/读取值 | 猜测含义 |
|---|---|---|---|
| **+0x00** | RMW | 读-改-写：读 `|` (0x10；读且 ecc≠0 再 `|0x4`)；cmd IRQ 里 `&~0x1c` 回写（保留 bit0/bit8 等） | 模式/操作位：bit0=1(默认/常1)、bit2(0x4)=读、bit4(0x10)=写、bit8(0x100) 读到恒为 1（疑似 RO 状态/就绪） |
| **+0x04** | R | `&1` → 命令 IRQ 状态（命令完成） | cmd irq status |
| **+0x80** | R/W | 读：`&0x30000000==0` 判 DMA 引擎空闲（dma irq 里用）；写：`len | 0x86800000`（读 len>0x10）/`|0x81800000`（≤0x10）、`len|0xc6800000`/`|0xc1800000`（写）。bit31=启动、完成后自动清零，bit23(0x800000) 常置 | FIO DMA 控制/启动 |
| **+0x84** | W | 偏移低 32 位（页地址×页大小 或 块×块大小） | offset |
| **+0x8c** | R/W | 读：DMA 完成 IRQ 存到 [chip+0x404] 后 **写 0 清除**；status 回调用它判错（0x1000000=OK, 0x2000000/0x4000000=错） | DMA 状态（清 0） |
| **+0x120** | W | 每次请求：`([chip+0x41c] | 0x400) | (addr_hi<<28) | 区域位 | ECC 位`（cmd 2 reset 除外）；详见 §3/§5 | FIO 配置（**0x400 恒置**） |
| **+0x124** | W | 非数据命令：`offset|op`：erase=`offset|9`；ID=`0|0xa`；status=`0|0xc`；reset=`2`；cmd7=`offset|7`。**数据读写(0xe/0xf) 不写这里** | 命令寄存器 |
| +0x128..+0x13c | W×6 | probe 从平台数据表 6 个字写入；system_event 时钟变化时重算重写 | NAND 时序 t0..t5 |
| **+0x140** | R | cmd 0xc 完成后取 1 字节（NAND STATUS，bit0=失败） | 状态字节 |
| **+0x144** | R | cmd 0xa 完成后取 4 字节（READID，大端逐字节回填 [chip+0x3f8]） | ID 字 |
| +0x148 | W | 仅 cmd 7：写 `[chip+0x428]`（该字段驱动内从未赋值→cmd 7 是死路径） | 未见实际用途 |
| **+0x150** | W | cmd IRQ handler 写 0（清事件）；a7l 用作轮询完成位(bit0) | 命令事件/应答 |

未访问：+0x1000 系列（不存在）、+0x14c/+0x154/+0x158（快照里的 0x7fff0000/0x00300000/0x00100080，kernel 驱动完全不碰，应为 bootrom/复位默认或其它模块）。

---

## 3. `nand_amb_request` 的 chip 字段（r4 = nand_chip；基址指针 [r4+0x3ec]）

| 字段 | 含义 | 设置点 |
|---|---|---|
| +0x3ec | FIO reg base | probe 0x802fc32c |
| +0x3f0 | "dma" 资源翻译后的 FIO 数据口地址（DMA 原/目的中的 flash 侧） | probe 0x802fc358 |
| +0x3f4 | dma_alloc_coherent(0x1000) 的 **物理/DMA 地址** | probe 0x802fc490 |
| +0x3f8 | 同一 4KB 缓冲的虚拟地址（write_buf/read_buf/ID/STATUS 用） | probe 0x802fc498 |
| +0x3fc | 缓冲内读写游标 | cmdfunc / read_buf / write_buf |
| +0x400 | DMA 回调写入的 status（= [DMA+0x30c]） | 0x8020a594 |
| +0x404 | 保存的 [FIO+0x8c] | 0x80209d18 |
| +0x408 | 内部完成标志字（初值 7：bit0=cmd 等、bit1=dma-irq、bit2=DMA 回调；各 IRQ 清各自的位；读到 0 即全部完成） | probe 0x802fc474 |
| +0x414 | 错误暂存（非 0 时不覆盖） | — |
| +0x418 | 当前 cmd（op） | 各 helper |
| +0x41c | **FIO 配置基值**（probe 合成） | probe 0x802fc594..0x802fc78c |
| +0x420 | addr_hi（64 位地址高 32 位，低 4 位拼进 [0x120] bit28..31） | — |
| +0x424 | offset（低 32 位） | — |
| +0x428 | cmd7 用；从未赋值 | — |
| +0x42c | buf（DMA 物理地址） | read/write_data |
| +0x430 | len（字节） | read/write_data |
| +0x434 | area：0=主数据 raw(ECC off,len=writesize)；1=OOB(ECC off,len=oobsize)；2=主数据+ECC(len=writesize,ECC=2)；3=OOB+ECC(len=oobsize,ECC=1) | read/write_data 跳表 0x8020b098 / 0x8020b138 |
| +0x438 | ecc 模式：0/1/2/3 | 同上 |
| +0x23c | writesize（页大小 2048/512） | nand_scan |
| +0x244 | oobsize（OOB 长度） | nand_scan |
| +0x3d8 | platform_data 指针（sl）；[sl+0x10]/[sl+0x14] 在请求前后调用，[sl+0xc] 校验 [FIO+0x8c] | probe 0x802fc438 |

**probe 合成的 [chip+0x41c] 基值**（0x802fc580..0x802fc78c）：
- `| 0x100`（0x802fc604）
- `| 0x1800000`（0x802fc5f8）
- 若 RCT[0xf1170000+0x34] bit5（2K 页）：`| 0x02000000 | 0x70`（0x802fc5bc..5c8）
- 若 RCT[0x34] bit6：`| 0x400000`（0x802fc594..598）
- 芯片容量 nibble（bit4..6，先清 0x70 再填）：0x1000000→0x10、0x2000000→0x20、0x4000000→0x30、0x8000000→0x40、0x10000000→0x50、0x20000000→0x60、0x40000000→0x70、0x800000→0（0x802fc778..0x802fc84c）
- 若 `[chip+0x60]-[chip+0x54] > 0x10`：置 bit24(0x01000000)，否则清（0x802fc758..774）
- 每请求再 `| 0x400`（0x80209de0..dec）。

⇒ 对 128MiB / 2K 页（a7l 表项 HYNIX HY27U1G8F2B_128MB_PG2K）：基值 = **0x02800140**（无 bit24）或 **0x03800140**（有 bit24），再 |0x400000（若 RCT bit6）。

---

## 4. 各命令的寄存器序列（kernel）

公共 prologue（0x80209ddc..0x80209e20）：`r5 = [chip+0x41c] | 0x400`；调 `[sl+0x10]`；再三次 `0x80036d10(x,1,1)`（x=0x21、cmd_irq、dma_irq；该函数写 0xf0003000+0x10 / 0xf0010000+0x10 的位图，是中断/控制器使能类）。
公共 epilogue（0x80209f4c..0x80209f80）：`[chip+0x408]=7`、`[chip+0x400]=0`、`[chip+0x418]=0`、调 `[sl+0x14]`、返回 r5。

### 4.1 reset：cmdfunc(0xff) → 0x8020afdc
`[chip+0x418]=2` → request：**`[FIO+0x124] = 2`**（不写 +0x120）→ 等 cmd IRQ。

### 4.2 erase：cmdfunc(NAND_CMD_ERASE1=0x60) → 0x8020b048
- `[chip+0x418]=9`；offset = page × writesize（64 位 → [0x420]高/[0x424]低）；→ request。
- 请求内（0x8020a0a4，cmd 9）：
  1. `[FIO+0x120] = ([chip+0x41c] | 0x400) | (addr_hi<<28)`　（**无区域/ECC 位**；无 0x4000000）
  2. **`[FIO+0x124] = offset | 9`**
  3. 等 cmd IRQ（见 4.4）；**没有再发 0xc**。
- offset = page×2048 = 块×0x20000（对 2K 页 64 页/块），与 a7l 的 block*0x20000 相同。
- cmdfunc(0xd0 ERASE2) 直接返回（0x8020b25c），空操作。

### 4.3 数据读/写（area 2 主区 + area 1 OOB，各发一次请求）
`cmdfunc(0x00 READ0)`（0x8020b228..）：`read_data(page, buf=[chip+0x3f4], area=2)` 再 `read_data(page, buf=[chip+0x3f4]+writesize, area=1)`。
`cmdfunc(0x10 PAGEPROG)`（0x8020b2f0..）：若 col<writesize 先 `write_data(page, buf=[chip+0x3f4], area=2)`，再 `write_data(page, buf=+writesize, area=1)`。
（`cmdfunc(0x80 SEQIN)` 只把 col→[+0x3fc]/[+0x40c]、page→[+0x410]；`cmdfunc(0x50 READOOB)` 走 area=1。）

**读请求（cmd 0xe，handler 0x8020a110；以 area2/ecc2 为例）**：
1. `[FIO+0x120] = ([chip+0x41c]|0x400) | (addr_hi<<28) | 0x4000000 | 0x80000`
2. `[FIO+0x00] = 旧值 | 0x10 | 0x4`（area 1..3 置 0x10；ecc≠0 置 0x4）→ 等效 0x15 模式
3. 构造 DMA 请求（栈上 0x8020a16c..0x8020a1a4）并 `bl 0x80030c98(desc, 0)` → 写 DMA 控制器（0xf0012000）：`+0x30c=0`、`+0x304=[chip+0x3f0]`(flash 侧)、`+0x308=[chip+0x42c]`(buf)、**`+0x300 = len | 0xae800000`**（len>0x10；≤0x10 为 `len|0xa9800000`；公式 = `(len|0x2e800000)&~0x40000000|0x80000000`）
4. `[FIO+0x84] = offset`
5. **`[FIO+0x80] = len | 0x86800000`**（len>0x10；否则 `len|0x81800000`）
6. 等 [chip+0x408]==0（cmd IRQ + dma IRQ + DMA 回调三者），检查 `[chip+0x400]&0x47800000`（错→-4），
   再把 [chip+0x404]（=[FIO+0x8c]）交给 `[sl+0xc]` 判结果。

**写请求（cmd 0xf，handler 0x80209e6c；area2/ecc2）**：
1. `[FIO+0x120] = ([chip+0x41c]|0x400) | (addr_hi<<28) | 0x4000000 | 0x20000`
2. `[FIO+0x00] = 旧值 | 0x10` → 等效 0x11 模式
3. DMA：`+0x304=[chip+0x42c]`(buf, 源)、`+0x308=[chip+0x3f0]`(flash, 目的)、**`+0x300 = len | 0x9e800000`**（≤0x10 `len|0x99800000`；= `(len|0x1e800000)&~0x40000000|0x80000000`）
4. `[FIO+0x84] = offset`
5. **`[FIO+0x80] = len | 0xc6800000`**（≤0x10 `len|0xc1800000`）
6. 等待/检查同上；无 [0x124] 写、无末尾 0xc 写。
（area/ecc 位表：读 area2→0x4000000，area1/3→0xc000000，area0→无；写同；ECC 读 ecc1/2/3→0x40000/0x80000/0xc0000，写 ecc1/2/3→0x10000/0x20000/0x30000。）

### 4.4 完成/中断处理（kernel 的"等待"实现）
- cmd IRQ（0x80209d50）：读 `[FIO+0x04]&1`，为 0 返回；否则 `[FIO+0x00] &= ~0x1c` 回写、`[FIO+0x150]=0`、清 [chip+0x408] bit0。
- dma IRQ（0x80209ce8）：若 `[FIO+0x80]&0x30000000 != 0` 返回；否则 `[chip+0x404]=[FIO+0x8c]`、`[FIO+0x8c]=0`、清 bit1。
- DMA 回调（0x8020a578）：`[chip+0x400]=status`（DMA 状态字）、清 bit2。
- 纯 cmd 命令（2/7/9/0xa/0xc）只等 bit0（cmd IRQ）；数据读写等全 0。

### 4.5 status(0xc)/ID(0xa)（cmdfunc 0x70 / 0x90 → 0x8020b020 / 0x8020aff8）
- status：`[chip+0x418]=0xc`、`[0x420]=[0x424]=0` → `[FIO+0x120]=基值|0x400`、`[FIO+0x124]=0xc` → 完成后读 `[FIO+0x140]` 1 字节。
- ID：cmd 0xa → 读 `[FIO+0x144]` 4 字节。

### 4.6 probe 的其它 FIO/板级动作
- **时序**：0x802fc70c..0x802fc754，`r3 = *([chip+0x3d8])`（平台数据），把 `[r3+8..+0x1c]` 6 个字写 `[FIO+0x128/0x12c/0x130/0x134/0x138/0x13c]`。
- WP GPIO：resource "wp_gpio"（允许值 0x27=GPIO39）→ `gpio_request` + `gpio_direction_output(gpio, 1)`（0x802fc3ac..3b4）。
- request_irq("ambarella-fio-cmd"→0x80209d50、"ambarella-fio-dma"→0x80209ce8)；DMA 通道申请/使能（0x800312ac/0x80030f78，回调 0x8020a578）；
  `dma_alloc_coherent(dev,0x1000,&[chip+0x3f4],0xd0)` → [chip+0x3f8] 缓冲。
- system_event（0x8020a5c8）：event 0x40000001/0x80000001（时钟变更前/后）时用时钟频率重算 6 个时序字并写 `[FIO+0x128..0x13c]`（0x8020ac7c..0x8020acc0）。

---

## 5. 通用 DMA 层（0x80030c98，对应 0xf0012000 = a7l 的 0x60012000 块）
chan==0 分支（0x80030d14..）：`[+0x30c]=0`；若 desc[8]!=0 → `[+0x380]=desc` 且 `[+0x300]=0xc0000000`（外置描述符模式，NAND 驱动不用，desc[8]恒 0）；
否则 `[+0x304]=desc[0]`(源)、`[+0x308]=desc[4]`(目的)、`[+0x300] = (len|desc[0x14]) & ~0x40000000 | 0x80000000`。
desc[0x14]：读 0x2e800000(>16B)/0x29800000，写 0x1e800000/0x19800000 → **word0=len|0xae800000 / len|0x9e800000**，与 a7l 手工写的 `len|0xae000000|0x800000`、`len|0x9e000000|0x800000` **逐位相同**。
完成：`[+0x3f0]&1`（0x80031440）= a7l 轮询的 0x600123f0 bit0；读回 `[+0x30c]` 作为 status 给回调（kernel 校验 `&0x47800000`）。

---

## 6. a7l 实测寄存器快照（用于对照，来自本地日志）
- `_ctl.log`（上次读操作后）：`0x60001000=0x105`、`0x1080=0x06800800`、`0x1084=0x05780800`、`0x1120=0x06e80540`、
  `0x1128..13c=03030403 01010101 03021304 03021302 03020c01 00140501`、`0x1140=0x60`、`0x114c=0x7fff0000`、`0x1154=0x00300000`、`0x1158=0x00100080`、`0x1150=0`。
- `_regs.log`（a7l 擦后/编后）：`0x1000=0x101/0x101`；`0x1120=0x02e00140`（擦）/`0x06e20140`（编）；
  `0x12300=0x2e800800`（残留读）/`0x1e800800`（编后，bit31 已自动清）；擦/编后 flash 内容不变。
⇒ 由此反推 a7l 的 `[ctx]=0x02e00140`、读配置 `0x06e80540`（= ctx|0x400|0x4000000|0x80000）、
写配置 `0x06e20140`（= ctx|0x4000000|0x20000，**无 0x400**）、擦配置 `0x02e00140`（= ctx，**无 0x400**）。

---

## 7. kernel vs a7l 逐项对比

| 项目 | kernel | a7l | 判定 |
|---|---|---|---|
| [FIO+0x00] 读/写/擦模式 | RMW：读`|0x10|0x4`，写`|0x10`，擦不改；cmd IRQ 清 0x1c | 整字写：读 0x15、写 0x11、擦 0x1 | 语义一致（等价于 bit0=1 时的 0x15/0x11/0x1）；差异 D4 |
| [FIO+0x120] 读 | 基值|0x400|addr_hi<<28|0x4000000|0x80000 | 0x06e80540 = 0x02e00140|0x400|0x4000000|0x80000 | 区域/ECC 位一致；基值位不同（D2） |
| [FIO+0x120] 写 | 基值|0x400|addr_hi<<28|0x4000000|0x20000 → 0x06c00540 或 0x06e00540（±0x400000） | 0x06e20140 | **a7l 缺 0x400**（D1）+ 基值位（D2） |
| [FIO+0x120] 擦 | 基值|0x400|addr_hi<<28 → 0x02800540/0x03800540（±0x400000） | 0x02e00140（=ctx，无 0x400） | **a7l 缺 0x400**（D1）+ 基值位（D2） |
| DMA word0 | 读 len|0xae800000；写 len|0x9e800000 | 0xae800800 / 0x9e800800（读回 0x1e800800） | **完全一致** |
| [FIO+0x80] | 读 len|0x86800000；写 len|0xc6800000（len≤0x10 时 0x81/0xc1 前缀） | 0x86800800 / 0xc6800800 | **完全一致** |
| [FIO+0x84] | offset（页×页大小 / 块×0x20000） | 同 | 一致 |
| [FIO+0x124] | 擦 offset|9；status 0xc；ID 0xa；reset 2；数据读写不写 | 擦 offset|9、0xc、0xa、2（读后额外 0xc） | 一致（a7l 把 status 合并在读/擦内，kernel 是独立请求；等价） |
| [FIO+0x8c] | dma IRQ 读走后写 0 | 读后写 0 | 一致 |
| [FIO+0x150] | cmd IRQ 写 0；不轮询（用 [FIO+0x04]&1 中断） | 发命令前写 0、轮询 &1 | 语义等价（a7l 用轮询代替中断） |
| [FIO+0x128..0x13c] | probe 写 6 字（平台表），时钟事件重算 | 不写（快照已有 03030403… 等非零值） | kernel 有额外初始化步骤（D5）；a7l 现场已有值，直接读成功说明当前时序可用 |
| WP | probe `gpio_direction_output(39,1)` | `0xc0000b84(0x27)` 拉高 / `0xc0000c1c(0x27)` 拉低 | 一致 |
| unlock/protect/magic | 无 | 无 | 一致（**不存在漏掉的解锁步骤**） |

### 差异清单
- **D1（最可疑）**：`[FIO+0x120]` 的 **0x400**。kernel 在 `nand_amb_request` 入口无条件 `orr r5, [chip+0x41c], #0x400`（0x80209de0..dec），
  所以擦/写/读**全部**带 0x400；a7l 只有读页带（0xc00149e4），擦除（0xc0013acc）与页编程（0xc0014148）写的是未含 0x400 的值。
- **D2（基值位不同）**：a7l ctx=0x02e00140 含 bit22|bit21（0x00600000），kernel 合成的基值不含这两位；
  kernel 可能额外置 bit24（0x01000000，条件 `[chip+0x60]-[chip+0x54]>0x10`，0x802fc76c），a7l ctx 无 bit24。
  ⇒ kernel 的精确擦除配置是 **0x02800540 或 0x03800540**（若 RCT[0x34] bit6 再 |0x400000 → 0x02c00540/0x03c00540），
  与 a7l 实测值 0x02e00140 差在 {+0x400、+0x01000000?、-0x00600000}。
- **D3**：kernel 写请求的 `[0x120]=0x06c00540/0x06e00540`（±0x400000）vs a7l 0x06e20140，差集同 D2。
- **D4**：[FIO+0x00] kernel 是读-改-写（保留高位/bit0/bit8），a7l 整字覆盖；若 [FIO+0] 存在 bit5..31 的配置位，a7l 写入会清掉。
  实测读回 0x1000 只有 bit0/bit2/bit8（0x105/0x101），bit8 是 RO 类位，风险低。
- **D5**：kernel 额外在 probe 写 6 个时序寄存器；a7l 不写（读成功说明原值可用，不是擦/写失败的候选）。
- **D6**：kernel 请求前后调平台回调 `[sl+0x10]/[sl+0x14]`、并用 `[sl+0xc]` 解 [FIO+0x8c]；这些回调实体由板级/配置表提供，不在 nand 驱动内，未能静态定位（可能是时钟门控）。
- **D7**：kernel 等待用 3 个中断（[FIO+0x04]&1、[FIO+0x80]&0x30000000==0、DMA 完成），a7l 纯轮询；不是寄存器差异。
- **D8**：kernel 页读写拆成 area2（主区 2048，ECC=2）+ area1（OOB，ECC=0）两次请求；a7l 单次 2048 读/写（仅主区）。a7l 读成功说明主区 area2 参数与 kernel 一致。

---

## 8. 结论与对 A 路（a7l）的剩余可测点
1. **不存在 a7l 漏掉的 unlock/protect/magic/enable 写**；kernel 对 FIO 的写集合就是 §2 那 13 个偏移，擦/写路径与 a7l 几乎逐条对应。
2. 已测的 `|0x400`、`|0x4000000`、`|0x40000`、`|0x80000` 单点变体无效，但**尚未测过 kernel 的精确 `[0x120]` 值**：
   - 擦：`0x03800540`（或 `0x02800540`/`0x02c00540`/`0x03c00540`）；写（area2/ecc2）：`0x06e00540`（或 `0x06c00540`）。
   - 即同时：加 `0x400`、加 `0x01000000`、**清掉** ctx 里的 `0x00600000`。
3. 其余 a7l 路径与 kernel 一致（word0、+0x80、+0x84、+0x124、+0x8c、+0x150、GPIO39）。

---

## 9. 证据地址速查
- probe：0x802fc250；FIO base：0x802fc32c；dma port：0x802fc358；coherent buf：0x802fc490/498；irq/dma：0x802fc4d4..538；
  RCT strap：0x802fc580..598；ops：0x802fc5ac..620；时序 6 字：0x802fc70c..754；基值合成：0x802fc758..84c。
- request：0x80209dbc；r5|=0x400：0x80209de0..dec；跳表：0x80209e34；cmd2:0x80209f88；cmd7:0x8020a03c；cmd9:0x8020a0a4；
  cmd0xa:0x8020a0c8；cmd0xc:0x8020a0ec；cmd0xe:0x8020a110；cmd0xf:0x80209e6c；DMA desc：0x80209ed4..f0c / 0x8020a16c..1a4；
  +0x84/+0x80：0x80209f14..f30 / 0x8020a1ac..1cc；等待：0x80209fa4..a034 / 0x8020a1d0..a26c；epilogue：0x80209f4c。
- IRQ：cmd 0x80209d50；dma 0x80209ce8；DMA 回调 0x8020a578；sys_event 0x8020a5c8。
- cmdfunc 0x8020b1b4；helper cmd2 0x8020afdc / cmda 0x8020aff8 / cmdc 0x8020b020 / cmd9 0x8020b048；
  read_data 0x8020b074（跳表 0x8020b098）；write_data 0x8020b114（跳表 0x8020b138）。
- 通用 DMA：0x80030c98（word0 公式 0x80030d78..d9c）；完成 0x80031440；状态解码 0x80031790。
- a7l：擦 0xc0013a88（配置写 0xc0013acc）；编程 0xc0013d94 / 包装 0xc0013f5c（配置 0xc0014148 / 0xc0013e50）；
  读页 0xc001494c（配置 0xc0014a04/4a08，含 `orr r3,#0x400` @0xc00149e4）。
