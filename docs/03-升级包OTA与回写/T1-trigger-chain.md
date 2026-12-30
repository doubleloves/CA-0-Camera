# J501／A7LS —— T1：外部触发与文件名链（只读静态分析）

> 对象：[原片](</analysis/j501_parts/A7LS-Firmware.bin>)，48,369,664 B，SHA-256 实测 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`（本轮重新核对一致）。仅做只读原字节、离线 Thumb 解码与小型整数算术；**未运行、加载、仿真固件或 ARM，未访问设备，未刷写或生成镜像，未修改原片、HANDOFF.md 或任何已有报告**。本文所有 `F+` 均为文件内偏移，不是板上运行地址；`0xc0xxxxxx` 等为固件内出现的运行时虚拟地址常量，不能直接当文件偏移读取。字符串是固件原字，不是本次运行输出。

## 0｜结论速览

| 项目 | 判定 | 一句话证据 |
|---|---|---|
| `d951a` 所在函数入口 | **已证** | `F+0xd9478` 前导 `f0b5 push {r0,r1,r2,r3,r4,r5,r6,r7,lr}`；`d951a: fef769ff bl #0xd83f0` 在其内 |
| `15da76` 所在函数入口 | **已证** | `F+0x15d9ac` 前导 `f0b5 push {r4,r5,r6,r7,lr}; b7b0 sub sp,#0xdc`；`15da76: 7af7bbfc bl #0xd83f0` |
| 到 `d9478` 的直接 BL 调用点 | **已证（仅 2 处）** | `F+0x122ca6: b6f7e7fb bl #0xd9478`、`F+0x122d4e: b6f793fb bl #0xd9478`；两处前面均有 `25649c(path,"r")` 打开文件 |
| `d94ea` 时 `[sp+0x1c4]` 的内容 | **已证：不是文件名字符串，而是 FILE 句柄** | `F+0xd9478` 前导 push 9 寄存器（0x24）+ `sub sp,#0x1c4`，故 `[sp+0x1c4] = [entry_sp-0x24] = 保存的入口 r0`，来自 `122c7a`／`122d32` 的 `25649c` 返回值 |
| `d9504/255b48` 的 `%s` 来源 | **已证为运行时虚拟指针 `0xc0db2570`** | `d94fe: c14a ldr r2,[pc,#0x304]` → 字池 `F+0xd9804 = 0xc0db2570`；`d9502: c0a1 adr r1,#0x304` → `F+0xd9808` `"%s: can't read firmware file!"`；`d9522: b84a ldr r2,[pc,#0x2e0]` 复用同一指针 |
| SD 卡检测／文件枚举／菜单到入口的完整链 | **未闭合** | 全片 BL 扫描未发现 `F+0x15d9ac`、`F+0x10fe28`、`F+0x10feb8` 的直接调用者；已证的是若干下层 BL 链与静态条件，不能写成"插卡/菜单→刷写"的实机路径 |
| 升级包文件名 | **已证字面与引用点；运行期实际文件名未证** | `D:\OTA_A7LS-Firmware.bin`（`1290b4`、`141e14`）、`D:\A7LS-Firmware.bin`（`14d12c`、`28f1e8`）、`A7LS-Firmware.bin`（`149498`、`28eab0`）；`F+0x15d9ac` 使用运行期指针 `0xc05ce270` 拼路径，未找到其静态字符串值 |

---

## 1｜`F+0xd9478` 的栈帧与关键实参（回答任务 2 的两个特问）

### 1.1 函数边界与前导原字

`F+0xd9478` 之前（`0xd93b8..0xd9476`）是 ASCII 数据区；真正前导为：

```
d9478: ffb5     push {r0, r1, r2, r3, r4, r5, r6, r7, lr}   ; 0x24 B
d947a: f1b0     sub sp, #0x1c4                               ; 共 0x1e8 B
```

按满递减栈，保存区 `[entry_sp-0x24]=r0`、`-0x20=r1`、`-0x1c=r2`、`-0x18=r3`、…、`-0x4=lr`；故当前 `sp = entry_sp - 0x1e8`。由此可严格换算：

- `[sp+0x1c4] = [entry_sp-0x24] = 入口 r0`（第 1 个形参）
- `[sp+0x1c8] = 入口 r1`（`d96b8` 取出传给 `d84b2` 的对齐参数）
- `[sp+0x1cc] = 入口 r2`（`d9482/d948e/d9498/d94a2/d9518` 用作 0x100/0x200/0x400/0x800 的长度类别判定；`d9518` 传给 `d83f0` 的 `r1`）

### 1.2 `d94ea` 调用 `25671a` 时 `[sp+0x1c4]` 传的是什么

原字（`F+0xd94ea..0xd94f2`）：

```
d94ea: 6b98       ldr r0, [sp, #0x1ac]      ; 0x800 B 分配缓冲
d94ec: 719b       ldr r3, [sp, #0x1c4]      ; = 入口 r0 = 文件句柄
d94ee: 0121       movs r1, #1
d94f0: 2246       mov r2, r4                ; r4 = 1<<11 = 0x800
d94f2: 7df112f9   bl #0x25671a              ; (buf, 1, 0x800, handle)
```

`[sp+0x1c4]` **不是文件名字符串**。它的唯一源头是调用方 `25649c(path, "r")` 的返回值（打开模式字面 `"r"` 位于 `F+0x122fa0`，见 §3.1）：

- `F+0x122ca0: 986d ldr r0,[r3,#0x58]`（取 `122c7a` 保存的句柄）→ `122ca6 bl #0xd9478`
- `F+0x122d48: 2046 mov r0,r4`（取 `122d32` 保存的句柄）→ `122d4e bl #0xd9478`

同一 `[sp+0x1c4]` 在 `d9722`、`d9732`、`d9764`、`d97da` 继续作为 `25671a`（分区头读取）与 `13be6a`（CRC）的句柄参数使用。**文件名／路径是调用方 `F_122be8`／`F_122d0e` 的入口 `r0`，由调用方自行提供；进入 `F_d9478` 后已被"折叠"为句柄。**

### 1.3 `d9504/255b48` 输出中 `%s` 的来源

原字与字池逐条核对：

```
d94f6: c249       ldr r1, [pc, #0x308]  ; PC=(d94f6+4)&~3=d94f8; 池 d9800 = 0xc0db25f0
d94fa: 7091       str r1, [sp, #0x1c0]  ; 保存格式化目标缓冲区指针（运行时 VA）
d94fe: c14a       ldr r2, [pc, #0x304]  ; PC=(d94fe+4)&~3=d9500; 池 d9804 = 0xc0db2570
d9500: 7098       ldr r0, [sp, #0x1c0]  ; r0 = 0xc0db25f0
d9502: c0a1       adr r1, #0x304        ; PC=(d9502+4)&~3=d9504; r1=d9808 "%s: can't read firmware file!"
d9504: 7cf120fb   bl #0x255b48          ; sprintf(dst=0xc0db25f0, fmt, arg=0xc0db2570)
d9508: c0a0       adr r0, #0x300        ; r0=d980c "can't read firmware file!"
d950a: 72f149f8   bl #0x24b5a0          ; 打印
d9522: b84a       ldr r2, [pc, #0x2e0]  ; 池 d9804 = 0xc0db2570（同一 %s 参数）
d9526: c0a1       adr r0, #0x300        ; r0=d9828 "%s: firmware header is illegal!"
d9528: 7cf10efb   bl #0x255b48
```

因此 `%s` = **`0xc0db2570`（运行时虚拟地址常量）**，既不是 `[sp+0x1c4]`，也不是原片中可直接读出的 ASCII 文件名。多处日志共用它作为"对象名"：`F+0xd9804`（`d94fe` / `d9522`）、`F+0xd9cf4` 各出现一次字面 `0xc0db2570`；全片未见把该值写入的静态指令。按 `255b48` 的通用用法（多处调用为 `sprintf(dst,fmt,...)`），`0xc0db25f0` 是日志缓冲、`0xc0db2570` 是名称指针；**其运行期字符串内容无法从原片静态确认**。

---

## 2｜调用链 A：到 `F+0xd9478`（含 `d951a BL 0xd83f0`）的可核对 BL 链

全片按 Thumb BL 编码（`11110 S imm10 11 J1 1 J2 imm11`）扫描，命中 `0xd9478` 的仅两处，均已用 Capstone 逐条复核上下文：

### 2.1 第一层：`F_122be8` 与 `F_122d0e` 打开文件并调用 `d9478`

**`F+0x122be8`**（前导 `122be8: ffb5 push {r0..r7,lr}`；`122bea: ffb0 sub sp,#0x1fc`、`122bec: ffb0 sub sp,#0x1fc`、`122bee: b9b0 sub sp,#0xe4`，合计 0x500）：

```
122c6c: cca1       adr r1, #0x330        ; PC=122c70; r1=122fa0 "r"（打开模式）
122c6e: d86d       ldr r0, [r3, #0x5c]   ; r3=entry_sp-0x80; [entry_sp-0x24]=入口 r0 = 路径
122c70: 33f114fc   bl #0x25649c          ; fopen(path, "r")
122c7a: 9865       str r0, [r3, #0x58]   ; 保存句柄到 [entry_sp-0x28]
122c80: c8a0       adr r0, #0x320        ; 122fa4 "%s: fopen failed"
122ca0: 986d       ldr r0, [r3, #0x58]   ; 句柄 → d9478 的 r0
122ca6: b6f7e7fb   bl #0xd9478
122cb2: c1a0       adr r0, #0x304        ; 122fb8 "%s: firmware program failed"
122cda: c1a0       adr r0, #0x304        ; 122fe0 "%s success"
122ce6: 33f150fc   bl #0x25658a          ; fclose
```

**`F+0x122d0e`**（前导 `122d0e: ffb5 push {r0..r7,lr}; 122d10: 95b0 sub sp,#0x54`）：

```
122d1c: 34f179fc   bl #0x257612          ; stat(路径, sp+8)
122d2a: 1598       ldr r0, [sp, #0x54]   ; = [entry_sp-0x24] = 入口 r0 = 路径
122d2c: 9ca1       adr r1, #0x270        ; r1=122fa0 "r"
122d2e: 33f1b5fb   bl #0x25649c          ; fopen(path, "r")
122d32: 0400       movs r4, r0           ; 句柄
122d38: 9aa0       adr r0, #0x268        ; 122fa8 "can't stat firmware file(%s)" 分支
122d48: 2046       mov r0, r4            ; 句柄 → d9478 的 r0
122d4e: b6f793fb   bl #0xd9478
122d60: 33f113fc   bl #0x25658a          ; fclose
```

### 2.2 第二层：谁调用 `F_122be8` / `F_122d0e`

按 BL 编码全片扫描结果（已逐条核原字）：

| 调用点 | 原字 | 所在函数入口 | 传给 `F_122be8`/`F_122d0e` 的路径来源（已证部分） |
|---|---|---|---|
| `0x10fe98` | `12f0a6fe bl #0x122be8` | `F+0x10fe28`（`70b5 push {r4,r5,r6,lr}; c0b0 sub sp,#0x100`） | `r0=[r4+4]`（`10fe84: 6468 ldr r4,[r4,#4]`）；另 `10fe44: a748 ldr r0,[pc,#0x29c]` 取 `0x0000ac88` 与 `r6` 相加构造路径，经 `10fe96: 0096 str r6,[sp]` 作第 5 参 |
| `0x14980a` | `d9f7edf9 bl #0x122be8` | `F+0x1497e0`（`30b5 push {r4,r5,lr}; 95b0 sub sp,#0x54`） | `r0=r5` = 本函数入口 `r1`；`1497f8: 0df10bff bl #0x257612`（`stat(r5, sp+8)`）成功才调用，故 `r5` 为路径串 |
| `0x334ebc` | `edf594fe bl #0x122be8` | `F+0x334e8a`（`70b5 push {r4,r5,r6,lr}; 94b0 sub sp,#0x50`） | `r0=r6` = 本函数入口 `r0`；`334ea6: 22f7b4fb bl #0x257612`（`stat(r6, sp+8)`）成功才调用，故 `r6` 为路径串 |
| `0x10ff64` | `12f0d3fe bl #0x122d0e` | `F+0x10feb8`（`f7b5 push {r0,r1,r2,r4,r5,r6,r7,lr}; c0b0 sub sp,#0x100`） | `r0=r6`（`10ff0a: 6668 ldr r6,[r4,#4]` 取得）；前置 `10ff1c..10ff46` 用 `24d658` 比较 `[r4+8]` 与 `"D:"`／相似串决定分支 |

### 2.3 第三层及上层（已证 BL，语义须保守）

| 上层调用点 | 原字 | 上层函数入口 | 静态上下文（字符串/语义线索） |
|---|---|---|---|
| `0x26c70a` | `ddf669f8 bl #0x1497e0` | `F+0x26bef6`（`f0b5 push {r4,r5,r6,r7,lr}; a3b0 sub sp,#0x8c`） | `26bf22` 打印 `"UDF didn't support mw_enable_clink()"`（`26c0b4`）；本函数调用者 `26c5a6`（`fff7a6fc`）与 `3c2496`（`a9f62efd`），后者出自 `F+0x3c246c` 的 `cfs.c` 断言层（`3c272c: "../../../src/mw/syssvc/cfs.c"`）。属 UDF/CFS 工具链，**不是已证的 SD 升级菜单** |
| `0x19090e` | `a4f1bcfa bl #0x334e8a` | `F+0x190896`（`... push {r4,r5,r6,r7,lr}`） | 异步管理器命令分派；`190998` 引用 `"[ASYNC_OP] ASYNC_MGR_CMD_CARD_FULL_HANDLING"`，`190a82/190a8c/190b5e` 引用 `E:\EVENT\*.*` 等 |
| `0x1b370c` | `81f1bdfb bl #0x334e8a` | `F+0x1af74a`（录像/存储状态机大函数） | 与升级强相关的局部证据见下 |

**`F+0x1af74a` 中与升级直接相关的静态链（已证原字）**：

- `1b33ec: 6878 ldrb r0,[r5,#1]`、`1b33ee: 03a3 adr r3,#0xc`、`1b33f8: 9f44 add pc,r3`：7 项跳表位于 `F+0x1b33fc`，字节 `52 04 2a 2f 34 52 eb`；**case 4**（`[r5+1]==4`）→ `0x1b3468`（`6f44 add r7,sp,r7`）。
- `1b346c: e2f7fbf8 bl #0x195666`（`F+0x195666` 长度检查助手：`195684: 56a0 adr r0,#0x158` → `1957e0` `"ERROR: Length of firmware file name is large than buffer."`）；失败则 `1b3476: 2da1 adr r1,#0xb4` → `1b352c` `"ERROR: Can not get firmware file name!"`，并经 `1b347e: 35a2 adr r2,#0xd4` → `1b3554` `"fw_upgrade_failed"`。
- `1b357c: a2f072fb bl #0x255c64`（围绕 `1b3586: f3a1 adr r1,#0x3cc` → `1b3954` `"ERROR: No memory to get firmware file name!"` 与 `1b35a2: f9a0 adr r0,#0x3e4` → `1b3988` `"FW name len = %d"`）。
- `1b370c: 81f1bdfb bl #0x334e8a` → `334ebc bl #0x122be8` → `122ca6 bl #0xd9478` → `d951a bl #0xd83f0`。
- `1b3732: b4a1 adr r1,#0x2d0` → `1b3a04` `"fw_upgrade_complete"`（成功分支上的日志字面，**不是运行输出**）。

**条件边界**：`[r5+1]==4` 这一入口态由谁写入尚未闭合；`1afb5e: 6870 strb r0,[r5,#1]` 写的是 1（非 4），`0xc0de9de0` 所指的是广泛使用的全局上下文，未追踪到明确的"菜单项/按键/插卡"写 4 的指令。

---

## 3｜调用链 B：`15da76 BL 0xd83f0` 所在函数 `F+0x15d9ac`

### 3.1 逐条核对的静态路径构造与检查

```
15d9ac: f0b5       push {r4, r5, r6, r7, lr}
15d9ae: b7b0       sub sp, #0xdc
15d9b0: 0322       movs r2, #3
15d9b2: 34a8       add r0, sp, #0xd0
15d9b4: 61a1       adr r1, #0x184        ; PC=15d9b8; r1=15d93c "A:"（3 B）
15d9b6: 05f1bcee   blx #0x263730         ; 拷贝 "A:" 到 sp+0xd0
15d9ba: 50f023fe   bl #0x1ae604          ; 取设备/卡类型
15d9ea..15d9fa: cmp r4,#0 / #2 / #3 / #6；不在 {0,2,3,6} 则跳 15dad6
15d9d8: 29f190fd   bl #0x2874fc          ; 取盘符/索引候选
15d9de: 29f1a9fd   bl #0x287534
15d9e4: 29f1bff9   bl #0x286d66          ; 结果写入 [sp+0xd0]
15da02: 24a8       add r0, sp, #0x90 ; 15da04 blx #0x25838c (r1=0x40)
15da0a: 14a8       add r0, sp, #0x50 ; 15da0c blx #0x25838c (r1=0x40)
15da10..15da1c: 把 [sp+0xd0] 的字符写入 [sp+0x90]，随后写 ':' (0x3a) 与 '\\' (0x5c)
15da1e: 4a49       ldr r1, [pc, #0x128]  ; PC=15da20; 池 15db48 = 0xc05ce270（运行期指针）
15da22: fef07dfb   bl #0x25c120          ; 把 r1 指向串拼到 sp+0x90 路径后
15da26: 02a9       add r1, sp, #8
15da28: 24a8       add r0, sp, #0x90
15da2a: f9f0f2fd   bl #0x257612          ; stat(路径, sp+8)
15da30: 71d1       bne #0x15db16         ; 非零 → 15db16: ade0 b #0x15dc74（跳过读取/检查）
15da32..15da3a: 分配 0x800 B 到 [sp+4]
15da3e: 43a1       adr r1, #0x10c        ; PC=15da40; r1=15db4c "r"（fopen 模式）
15da40: 24a8       add r0, sp, #0x90
15da42: f8f02bfd   bl #0x25649c          ; fopen(path, "r") → r6
15da4a..15da54: 2246 mov r2,r4 (0x800); 3346 mov r3,r6; bl #0x25671a ; fread(buf,1,0x800,fp)
15da5c: 8842       cmp r0, r1            ; 与 0x800 比较
15da60: 3ba0       adr r0, #0xec         ; r0=15db50 "can't read firmware file!"
15da72: 0198       ldr r0, [sp, #4]      ; 0x800 B 头缓冲
15da74: 0021       movs r1, #0
15da76: 7af7bbfc   bl #0xd83f0           ; 型号名/头检查
15da7a: 0028       cmp r0, #0
15da7e: 3ba0       adr r0, #0xec         ; r0=15db6c "firmware header is illegal!"
15da90: f8f07bfd   bl #0x25658a          ; fclose(fp)
```

### 3.2 与本函数强相关的调试字符串（原字及唯一引用点）

| 字符串偏移 | 原字 | 引用点及指令 |
|---|---|---|
| `15db4c` | `"r"` | `15da3e: 43a1 adr r1,#0x10c` |
| `15db50` | `"can't read firmware file!"` | `15da60: 3ba0 adr r0,#0xec` |
| `15db6c` | `"firmware header is illegal!"` | `15da7e: 3ba0 adr r0,#0xec` |
| `15db88` | `"Nick check SDcard update check 1"` | `15da9c: 3aa0 adr r0,#0xe8` |
| `15dbac` | `"Nick check SDcard update check bBadFile == TRUE"` | `15daba: 3ca0 adr r0,#0xf0` |
| `15dbdc` | `"D:\badfw.log"` | `15dac8: 44a0 adr r0,#0x110`（诊断日志，非升级包路径） |
| `15dbf0` | `"Nick check SDcard update check: point A"` | `15daf4: 3ea0 adr r0,#0xf8` |
| `15dc20` | `"Nick check SDcard update check: point B"` | `15db26: 3ea0 adr r0,#0xf8` |

这些字面直接证明 `F+0x15d9ac` 是一条题为 `SDcard update check` 的检查路径；`D:\badfw.log` 是失败诊断日志文件名，与升级包路径不同。

### 3.3 与 OTA 文件名常量的静态关联（已证关联，未证运行值）

`0xc05ce270` 在 `F+0x15d9ac`（`15da1e`）作为 `<盘符>:\` 后的拼接参数；同一常量还出现在两处"改名到 `D:\OTA_A7LS-Firmware.bin`"的代码附近：

- `F+0x1290d0 = 0xc05ce270`，紧邻 `F+0x1290b4` `"D:\OTA_A7LS-Firmware.bin"`；`F+0x128fc4: 4249 ldr r1,[pc,#0x108]` → 池 `1290d0`，`128fc8 bl #0x25c120` 拼接，随后 `128ff6 bl #0x256666` 改名。
- `F+0x141e30 = 0xc05ce270`，紧邻 `F+0x141e14` `"D:\OTA_A7LS-Firmware.bin"`；`F+0x141d12: 4749 ldr r1,[pc,#0x11c]` → 池 `141e30`，`141d16 bl #0x25c120` 拼接，随后 `141d1e bl #0x256666` 改名。
- 另在 `14209c`、`16a1b4`、`16a554` 等升级/状态表附近可见 `0xc05ce270`。

因此可写为**强静态关联**：`F+0x15d9ac` 打开的 `<盘符>:\<0xc05ce270>` 与 OTA 改名链使用同一个运行期名称指针；但 `0xc05ce270` 指向的字符串内容需要从运行期数据或重定位表证实，不能据相邻字面断言其必为 `"OTA_A7LS-Firmware.bin"` 或 `"A7LS-Firmware.bin"`。

---

## 4｜升级包文件名／路径／扩展名字符串与确切引用点

下列均为 T1 ADR 16 位编码 `0xa000|(Rd<<8)|imm8` 或字池的原字节解码结果；Thumb ADR 目标 = `((insn+4)&~3)+4*imm8`。`.bin` 扩展名没有独立的全片统一解析器证据，而是分散在下列具体文件名串中。

### 4.1 升级包路径／文件名候选（字面与引用点）

| 字符串偏移 | 原字 | 引用点（原字） | 上下文与性质 |
|---|---|---|---|
| `1290b4` | `D:\OTA_A7LS-Firmware.bin` | `128fba: 3ea0 adr r0,#0xf8`；`128fec: 31a0 adr r0,#0xc4` | `F+0x128f58`（`128f64: 0422 movs r2,#4`、`128f66: 43a1 adr r1,#0x10c`→`129074 "D:\"`、`128f6a blx #0x263730` 先构造根目录），`2d90e8` 检查存在性、`25c120`/`286684`/`256666` 改名；OTA 目标路径 |
| `141e14` | `D:\OTA_A7LS-Firmware.bin` | `141d0c: 41a0 adr r0,#0x104` | `F+0x141cdc`（`141cec` 构造 `"D:\"`），`141d16` 拼 `0xc05ce270`、`141d1e bl #0x256666`；OTA 目标路径 |
| `141e10` | `D:\` | `141cec: 48a1 adr r1,#0x120` | 同上，作为根目录前缀 |
| `14d12c` | `D:\A7LS-Firmware.bin` | `14d03c: 3ba1 adr r1,#0xec` | `F+0x14d034`：`14d03e` 拷 0x15 B、`14d054 bl #0x25649c(...,"r")`、`14d06a bl #0x25671a(...,0x800)`、`14d084 bl #0xd84b2`（15 组检查）；**独立升级包读取路径**，不经 `d9478`/`d83f0` |
| `28f1e8` | `D:\A7LS-Firmware.bin` | `28f064: 60a0 adr r0,#0x180` | `F+0x28f05e`：`r1=2` 调 `28e466`，并连带处理 `D:\badfw.log`(`28f200`)、`D:\nvd_0.bin`(`28f210`)、`D:\nvd_1.bin`；升级残留清理候选 |
| `149498` | `A7LS-Firmware.bin` | `14933a: 57a1 adr r1,#0x15c`（`r2=0x12`） | `App_Boot_On_Jpeg_Open_Complete()` 邻域，写入 Boot 上下文的固件文件名（0x12 B 含 NUL） |
| `28eab0` | `A7LS-Firmware.bin` | `28e8f6: 6ea1 adr r1,#0x1b8`（`r2=0x12`） | `CEC_Check_Fwupgrade() = FALSE` 邻域，CEC 升级检查文件名 |
| `14d0fc` | `D:\enforce_update.txt` | `14d020: 36a2 adr r2,#0xd8`；`14d0c4: 0da2 adr r1,#0x34` | `F+0x14cff8`/`F+0x14d034` 的强制更新标记文件（配合 `281c10` 日志） |
| `14d0e8` | `D:\enforce_pba.txt` | `14cffe: 3aa0 adr r0,#0xe8`；`14d0a2: 11a0 adr r0,#0x44` | `PART_PBA` 强制标记文件 |
| `d9808` | `%s: can't read firmware file!` | `d9502: c0a1 adr r1,#0x304` | `F_d9478` 读 0x800 失败格式化串（`%s`=`0xc0db2570`） |
| `d980c` | `can't read firmware file!` | `d9508: c0a0 adr r0,#0x300` | 同上，直接打印 |
| `d9828` | `%s: firmware header is illegal!` | `d9526: c0a1 adr r0,#0x300` | `d951a` 检查非零分支 |
| `15db50` | `can't read firmware file!` | `15da60: 3ba0 adr r0,#0xec` | `F_15d9ac` 读失败 |
| `15db6c` | `firmware header is illegal!` | `15da7e: 3ba0 adr r0,#0xec` | `15da76` 检查非零分支 |
| `1957e0` | `ERROR: Length of firmware file name is large than buffer.` | `195684: 56a0 adr r0,#0x158` | `F+0x195666` 固件文件名长度检查（上限由调用方给 0xf4） |
| `1b352c` | `ERROR: Can not get firmware file name!` | `1b3476: 2da1 adr r1,#0xb4` | `F+0x1af74a` 升级分支失败日志 |
| `1b3954` | `ERROR: No memory to get firmware file name!` | `1b3586: f3a1 adr r1,#0x3cc` | 同上 |
| `1b3554` / `1b3a04` | `fw_upgrade_failed` / `fw_upgrade_complete` | `1b347e: 35a2 adr r2,#0xd4`；`1b3732: b4a1 adr r1,#0x2d0` | 同上，状态消息字面 |

### 4.2 诊断／测试／日志／备份用的文件名（应与升级包区分）

| 字符串偏移 | 原字 | 引用点（原字） | 性质 |
|---|---|---|---|
| `15dbdc` | `D:\badfw.log` | `15dac8: 44a0 adr r0,#0xf0` | `F_15d9ac` 的坏固件诊断日志 |
| `28f200` | `D:\badfw.log` | `28f070: 63a0 adr r0,#0x18c` | 清理/删除列表成员 |
| `28e2fc` | `D:\update.cmd` | `28e166: 65a1 adr r1,#0x194`（`r2=0xe`） | 脚本/命令文件，不是固件包 |
| `131be8` | `D:\firm.bin` | `1319c4: 88a1 adr r1,#0x220`（`r2=0xc`） | 工程/调试固件文件名候选（与盘符拼接后使用） |
| `122ac8` | `%c:\%s%d.bin` | `12282c: a6a1 adr r1,#0x298` | `F+0x1227b6` 备份/分区映像文件名格式（邻域 `122f38 "%s no object load"`、`122f4c "%s backup success"`） |
| `122fa0` | `"r"` | `122c6c: cca1 adr r1,#0x330`；`122d2c: 9ca1 adr r1,#0x270` | `25649c` 打开模式 |
| `14d144` | `"r"` | `14d050: 3ca1 adr r1,#0xf0` | 同上 |
| `15db4c` | `"r"` | `15da3e: 43a1 adr r1,#0x10c` | 同上 |
| `c1f58` 等 | `%c:\dump.bin`、`%c:\test\test%d_pat.bin`、`%c:\throughput_%d.bin`、`%c:\test%d.bin`、`E:\tmp.bin` | 本轮未逐一解码引用点 | 明确属吞吐/测试/转储文件，非升级包 |
| `dbe6c/dbea0/dbec0/dcd98/dce48` | `../ucode/a7la_55/orcme.bin`、`orccode.bin`、`%c:\u_code_release\orccode.bin` 等 | 本轮未逐一解码引用点 | 微码/校准数据，非升级包 |
| `7be650/7be65c/7be668` | `bitmaps.bin`、`fonts.bin`、`strings.bin` | 本轮未逐一解码引用点 | ROMFS 资源条目名 |

---

## 5｜外部触发条件：能证到哪一步

**已证（静态控制流／字面）**：

1. `F+0x15d9ac` 内存在一条题为 `SDcard update check` 的检查链：设备/卡类型经 `1ae604` 且 `{0,2,3,6}` 门控（`15d9ea..15d9fa`）→ `2874fc/287534/286d66` 取盘符 → 拼 `<字母>:\<0xc05ce270>` → `257612` stat 成功（`15da30` 不等则跳出）→ `25649c(path,"r")` → `25671a` 读 0x800 → `15da76 bl #0xd83f0`。对应调试字面 `Nick check SDcard update check 1`、`bBadFile == TRUE`、`point A`、`point B`。
2. `F+0xd9478` 的两条入口均需先 `25649c(path,"r")` 成功（`122c7c`、`122d34`），其中 `122d0e` 还先 `257612` stat 成功；随后读 0x800 并 `d951a bl #0xd83f0`。
3. `F+0x1af74a` 状态机 `[r5+1]==4`（`1b33ec` 跳表 case 4）会进入固件文件名长度检查、`fw_upgrade_failed`/`fw_upgrade_complete` 日志与 `1b370c bl #0x334e8a` → `122be8` → `d9478` 链。
4. `D:\OTA_A7LS-Firmware.bin`、`D:\A7LS-Firmware.bin`、`A7LS-Firmware.bin` 与 `D:\enforce_update.txt`、`D:\enforce_pba.txt` 确为固件内原字并有确切 `adr` 引用点；`D:\badfw.log` 等为诊断/日志用途。

**条件／推断（不可当实机结果）**：

- `1ae604` 返回 `{0,2,3,6}` 与 `2874fc/287534/286d66` 的具体硬件含义（哪一个是 SD/TF、哪一个是 USB/内置盘）未映射到已证的设备枚举表；因此只能说"存在对存储类型/盘符的条件门控"，不能写成"插 TF 卡即触发"。
- `F+0x15d9ac` 是否由插卡事件、按键、菜单项、定时轮询或 IPC 消息调用，**无已证上层调用指令**（见 §6 缺口 1）。
- `0xc05ce270` 的运行期字符串内容未证；因此 `F+0x15d9ac` 实际打开的文件名不能断定为 `D:\OTA_A7LS-Firmware.bin` 或 `D:\A7LS-Firmware.bin`。
- `F+0x1af74a` 的 `[r5+1]==4` 由谁写入未闭合，故不能把状态机分支等同为某个具体用户操作。
- 所有 `%s` 格式化内容、日志与 `fw_upgrade_complete` 都是固件内条件字符串，不是本次运行输出，也不证明升级成功。

---

## 6｜仍未闭合的缺口

1. **最上层入口缺口**：全片 Thumb BL／A32 BL／无条件 B.W 扫描未发现 `F+0x15d9ac`、`F+0x10fe28`、`F+0x10feb8` 的可信直接调用者（唯一形式命中 `0xb1d560: f2f5628c` 位于 ASCII 数据区，Capstone 实解为条件 `bvc.w #0x10fe28`，不作为调用图证据）。这些函数很可能经运行期函数指针表、任务表或重定位入口调用；按 HANDOFF.md 警告，Capstone 散扫命中不能当完整调用图，故不虚构"SD 检测→菜单→入口"的完整链。
2. **运行期指针值缺口**：`0xc0db2570`（`d9504` 的 `%s`）、`0xc0db25f0`（日志缓冲）、`0xc05ce270`（`15da1e` 的路径后缀）均无静态初值证据；装入地址与重定位未证实，不能把 `0xc0xxxxxx` 当文件偏移读。
3. **文件名枚举与选择缺口**：未找到从 SD 根目录枚举/筛选升级包并把它填进 `0xc05ce270` 或 `F_122be8` 入口 `r0` 的完整数据流；`F+0x1497e0`/`F+0x334e8a` 的路径均由各自调用方传入，静态无法确定具体实机路径。
4. **状态与触发源缺口**：`F+0x1af74a` `[r5+1]==4` 的写入者、`1ae604` 返回值的设备枚举含义、按键/菜单/插卡事件到上述函数的路径均未闭合。
5. **另一路升级读取未接入**：`F+0x14d034` 读 `D:\A7LS-Firmware.bin` 并调用 `d84b2`，但**不经过** `d9478`/`d83f0`；其上层 `F+0x14d224`（计数器门控，>=5 次才调 `14d034`，`14d254: fff7eefe`）同样无已证 BL 调用者。不能把两路合并成同一入口。
6. **不影响本任务的既有缺口**：同版真实升级包对照、目标存储实际写路径与回退方案、板上只读回读证据仍缺；本文不构成刷写、挂载或恢复依据。

---

## 7｜复核要点（全部可离线重算）

- 原片 SHA-256：`a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`，48,369,664 B。
- `d9478` 函数入口与 `[sp+0x1c4]=入口 r0` 的换算：`push` 0x24 + `sub sp,#0x1c4`。
- `d951a: fef769ff bl #0xd83f0`；`15da76: 7af7bbfc bl #0xd83f0`；`15d92a` 处原字 `a0 c0 78 bc` 不是调用（与 REPORT.md 一致）。
- `122ca6: b6f7e7fb bl #0xd9478`；`122d4e: b6f793fb bl #0xd9478`（全片仅此两处 BL 命中）。
- `d94f6(c249)`→`d9800=0xc0db25f0`；`d94fe(c14a)`→`d9804=0xc0db2570`；`d9522(b84a)`→`d9804`；`15da1e(4a49)`→`15db48=0xc05ce270`。
- 全部 ADR 目标按 `((insn+4)&~3)+4*imm8` 计算；例如 `15da3e(43a1)`→`15db4c="r"`，`15da60(3ba0)`→`15db50="can't read firmware file!"`，`128fba(3ea0)`→`1290b4="D:\OTA_A7LS-Firmware.bin"`。
