# SUB_C｜a7l.bin 里「写 NAND」的 CLI 流程 / diag 写测试 / 高层 program 流程：写 flash 前到底做了什么

> 离线静态分析，仅用 `extracted/app/bld/a7l.bin` + `_a7l_ann.txt`（capstone 注释："地址: 助记符 ; @lit地址 = value"）。
> 载入地址 0xc0000000，VA→文件偏移 = VA-0xc0000000。
> 结论先行：**在 a7l.bin 内找不到任何"解锁 / 写使能 / 解除写保护"的前置步骤**。所有会写 flash 的路径（CLI `nand_erase`、`erase <part>`、`diag nand erase/prog/verify`、高层 `0xc0008184 → 0xc0006030`、`xmdl` 固件文件流程）在擦/编之前只做：**NAND 时钟门控使能、D-cache clean、坏块表(BBT)初始化、先读 4 字节 spare 判空、以及置一个 `[0xc0033d40+0xe4]` 的"写 spare"标志**；随后直接写控制器寄存器发起擦/编，**没有任何 GPIO/状态寄存器/OTP 类"使能写"动作**。全片没有 "protect/unlock/write enable" 字样的字符串，控制器命令寄存器 `0x60001124` 只出现过 `0x9/0xa/0xc/0x2` 等几种值，没有写状态寄存器（0x1f/0x0f）或写使能（0x06）命令。

---

## 1. CLI 命令名表 / 分发

| 项 | 地址 | 说明 |
|---|---|---|
| 命令表 | `0xc001fa20` … `0xc001fbeb` | 每项 **0x14 字节**：`+0`=0x436d6420(标记，"Cmd ")、`+4`=名字符串指针、`+8`=帮助文本指针、`+0xc`=处理函数、`+0x10`=next 指针 |
| 表初始化 | `0xc000c478` | `ldr r1,=0xc001fa20; ldr r2,=0xc001fbec; str r1,[0xc0035a14]`；随后 `c000c494: str r3,[r3,#-4]` 把每项的 `+0x10` 填成下一项地址（链表）。`[0xc0035a14]`=链表头 |
| 分发器 | `0xc000c4b4` | 把输入行做参数切分（argc/argv），查表并 `bl handler(argc, argv)` |

命令 → 处理函数（表内实测）：

| 名字 | 处理函数 |
|---|---|
| help | `0xc000c6b8` |
| bios | `0xc000c7d0` |
| boot | `0xc000c854` |
| **diag** | `0xc000c8c8` |
| dump | `0xc000ccd0` |
| **erase** | `0xc000cf9c` |
| **nand_erase** | `0xc000d104` |
| exec | `0xc000d2ac` |
| hal | `0xc000d380` |
| hotboot | `0xc000d440` |
| r8/r16/r32 | `0xc000d500/0xc000d5cc/0xc000d6a0` |
| reboot/reset | `0xc000d788/0xc000d7b4` |
| setenv/setmem/show | `0xc000d810/0xc000e284/0xc000e530` |
| usbdl | `0xc000fa54` |
| w8/w16/w32 | `0xc000fcbc/0xc000fd98/0xc000fe7c` |
| **xmdl** | `0xc000ff40`（见 §4） |

> 注意：`diag nand verify/erase/prog/rclm/part` 这些**不是**独立命令名，只是 `diag` 帮助文本（`0xc001fea0` 起那一大段 blob）里的文字；真正的分派在 `0xc000c8c8` 里用一串短字符串（`0xc001b1c8..0xc001b260`：`loop/nand/erase/read/prog/verify/rclm/part/nor/sd/write/diag`，用 `0xc000166c`=strcmp 比较）硬编码。

### 1.1 diag 分派（`0xc000c8c8`，r4=argv，r5=argc）

- `argv[1]=="adc"` → `argv[2]=="boot"` ? `0xc0010140` : `0xc00103a0`（`c000c8d8`起）
- `"gpio"`→`0xc0010d98`；`"ir"`→`0xc0010f60`；`"mem"`→`0xc0011018`（"loop" 则死循环）
- `"nand"`（`c000c990`）：
  - **argc==3**（`c000cabc`）：`argv[2]=="erase"`→`bl 0xc0015b34`（`c000cc2c`）；`"read"`→`bl 0xc0015d30`（`c000cc1c`）；`"prog"`→`bl 0xc0015efc`（`c000cc10`）；`"verify"`→`bl 0xc00160f0`（`c000cb10`）
  - **argc==4 且 argv[3]=="loop"**（`c000ca80`）：`erase loop`→`c000caac` 死循环 `bl 0xc0015b34(r0=0)`；`read loop`→`c000cb70` 死循环 `bl 0xc0015d30`；`prog loop`→`c000cbf4` 死循环 `bl 0xc0015efc`；`verify loop`→`c000cc78` 死循环 `bl 0xc00160f0(r0=0)`
  - **argc==5/6**（`c000c9dc`，`r1=&argv[3]`）：`"verify"`→`c000ca70` `bl 0xc00160f0(r0=1)`；`"erase"`→`c000ca60` `bl 0xc0015b34(r0=1)`；`"rclm"`→`c000ca50` `bl 0xc0016678`；`"part"`→`c000ca34`：`0xc0001760(argv[4])`(atoi) + `0xc0016b80(argv[3],val)`
  - 其它 → `0xc000c9c0` 打印帮助 `0xc001fea0`
- `"nor"`→`0xc0017a34`；`"sd read/write/verify"`→`0xc0010b64 / 0xc00108e0 / 0xc0010624`；其余→`"unrecognized diag command!"`（`0xc001b240`）

### 1.2 各写/擦相关 handler 的调用序列

**`diag nand erase` = `0xc0015b34(mode, arg)`**（`mode`=r0；0=擦掉分区之外的空闲区，1=擦指定块）
1. `0xc00022d0` 打印 "running nand stress test ..." / "press any key to terminate!"
2. `r8 = Σ[c0033d40+0x94+4i]`（i=0..14，= 各槽分区块数之和）；`r7 = [c0033d40+0x30]*[c0033d40+0x2c]`（总块数）
3. mode==0：`r7 = 总块数 - r8`；mode==1：`r7 = atoi(arg)`（`c0005cac: bl 0xc0001760`），非 0 时再减 r8
4. 循环（`c0005c18`）：`0xc000231c`（按键/中止轮询，非 0 退出）→ `0xc00057cc(block)`（备块检查）→ `tst #5` 跳过坏块 → **`bl 0xc0013a88(block)`**（`c0005c44`）
5. 每块后只打印 `.`/`failed at block`。**没有其它调用。**

**`diag nand prog` = `0xc0015efc`**（无参）
1. 打印 "running nand stress test ..." / "press any key to terminate!" / "start to program blocks"
2. `r8 = [0xc001fbf0]`（=**0xc0100000**）；`c0015fb8..c0015fd0`：把该缓冲填成 `00 01 02 … FF` 循环递增（`strb r3,[r8,r2]`）
3. 循环（`c001600c`）：`0xc000231c` 轮询 → **`bl 0xc0013f5c(block, page=0, cnt=[c0033d40+0x3c](整块页数), buf=r8)`**（`c0016028`）
4. **没有任何 erase、没有任何前置解锁、也不读回校验**，只打印失败计数。

**`diag nand verify` = `0xc00160f0(idx, arg)`**（"boot"/"storage"/"all"，可选 "no_ecc"）
- 入参解析：`c0016254` 起用 `0xc000166c` 比较 `argv[?]` 与 `0xc001b1d0`="boot"、`0xc001c640`="storage"、`0xc001a78c`="all"、`0xc001c648`="no_ecc"（`c0016278`）
- 缓冲 `sb = [0xc001fbf0] = 0xc0100000`；`c00161e0/c0016228` 调 `0xc001966c`(rand) 填模式数据
- 每块（`c00162e4` 起）：
  1. `0xc000231c` 轮询；`bl 0xc00057cc(block)` 坏块检查，`tst r0,#5` 跳过
  2. **`bl 0xc0013a88(block)`**（擦，`c0016310`）→ 失败打印 `c001c650`
  3. **`bl 0xc0013f5c(block, page, [c0033d40+0x3c], sb)`**（编，`c001632c`）
  4. **`bl 0xc0014740(block, page, [c0033d40+0x3c], buf+页大小, 1)`**（读回，`c0016354`，读回目的 `[sp+0x18]`=sb+ip，即缓冲后半区）
  5. 字节自比对（`c00164b4..c0016514`），不等则打印 `c001c6dc "nand verify data error count "`
  6. 再 `bl 0xc0013a88`（擦，`c0016364`）
  7. `bl 0xc0013bc8(block, page, 1, c0028220)`（写 spare，`c00163b8`）→ `bl 0xc0013d94`（读 spare，`c0016384`）→ 自比对
- 全部是"擦→编→读→比→擦→编 spare→读 spare"，没有额外前置。

**`diag nand read` = `0xc0015d30`**：只 `bl 0xc0014740`；**`diag nand rclm` = `0xc0016678`**：坏块回收（内部 `0xc0013a88/0xc0013bc8/0xc0013d94`）。

**`nand_erase [block] [blocks]` = `0xc000d104`**
- 先 `0xc00025ac(0xffffffff)`（**等按键确认**，`c000d170`；返回 0 就放弃 → `mvn r0,#0`）
- `0xc0001760` atoi 两个参数；循环 `0xc000231c` 轮询 → **`bl 0xc0013a88(block)`**（`c000d1ec`），不查坏块（帮助文本："Force to erase nand blocks including initial bad blocks"）

**`erase <part|all|…>` = `0xc000cf9c` → `0xc0007b3c(part_idx)`**
- `0xc0007b3c` 开头 `bl 0xc0001398` 取模式、打印 `erase <name> ...`；
- 核心环（`c0007dd0..c0007e64`）：`0xc0013554()`（BBT 已初始化？）→ 未初始化则 `0xc0013d94(block,0,4,c0024220)` 读 4 字节 spare 判 `0xff` → **`bl 0xc0013a88(block)`**（`c0007e1c`）；已初始化则 `0xc0012b40(block)` 查坏块表，坏块走 `0xc0004ee8` 打印并跳过
- 另会调 `0xc00058ac`(读 PTB)、`0xc0005bcc`(get ptb)、`0xc00074bc`(重写 boot 头)、`0xc00126f4/0xc00127e0`(ptb 处理) —— 都属于分区表维护，不是写使能

---

## 2. 底层擦/编函数干了什么（有没有隐藏的"使能"）

### 擦 `0xc0013a88(block)`
```
c0013a90: mov r0,#0x27 ; bl 0xc0000b84     ; 打开时钟门 0x27 → 0x7000a000 bit7 (0x27-0x20)
c0013a98: ldr r2,=c0033d40 ; ldr r3,=60001000
c0013aa0: mov ip,#0x800000 ; str ip,[r3,#0x80]        ; 0x60001080 = 0x800000
c0013ab0: r0 = [c0033d40+0x3c]*block  (<<9 或 <<11 页/字节换算)  orr #9
c0013ac0: str ip(=1),[r3]                            ; 0x60001000 = 1
c0013acc: str r2,[r3,#0x120]                         ; 0x60001120 = [c0033d40] = 0x02e00140
c0013af0: str r1(=0),[r3,#0x150]
c0013af4: str r0,[r3,#0x124]                         ; 0x60001124 = (byte_off|9)
c0013af8: 轮询 [0x60001150]&1
c0013b0c: ldr r6,[r4,#0x8c]                          ; 状态
c0013b18: str 0,[r4,#0x8c] ; ... bl 0xc0000c1c(0x27) ; 关时钟
c0013b20: tst r6,#0x6000000 ; bne 失败
c0013b2c: str 0xc,[r4,#0x124] ... 轮询 0x150 ...
c0013b4c: ldr r4,[r2,#0x140] ; ands #1 ; bne -> 0xc0013b94 (发 2 号命令收尾) -> 返回 -1
否则 r0=0 返回
```
无 unlock；只写 `0x60001000/0x80/0x120/0x124/0x150/0x8c`。

### 页编程 `0xc0013f5c(block, page, cnt, buf)`
```
c0013f64: r1=[c0036500] → -1 ? sl=1 : sl=[ [c0020e04+idx*4] +0x70 ]   ; 设备描述符 +0x70
c0013fd8: str 0x800000,[0x60001080]
c0013fe8: bl 0xc0000744(buf,len)      ; D-cache clean（MCR p15,c7,c10,1）
c0013fec: bl 0xc0000b84(0x27)         ; 开时钟
c0013ff4: cmp sl,#0 ; bne 0xc0014134
  0xc0014134: r2 = [c0033d40] | 0x4000000 | 0x20000 ; [0x60001120]=r2 ; r1=0x11
  0xc0014008: str r1(=0x11),[0x60001000]              ; 0x60001000 = 0x11
c0014020: r1 = len | 0x9e000000 ; [0x60012300]=r1, [0x60012304]=buf, [0x60012308]=0x60000000, [0x6001230c]=0
c001406c: str r4(byte_off),[0x60001084] ; str r8,[0x60001080] ; 轮询 0x60001150 / 0x600123f0
c00140a4: 需 [0x6000108c]&0x1000000 且 [0x60001080]>=0 且 [0x60012300]>=0
c00140d4: bl 0xc0000c1c(0x27) ; 状态 & 0x6000000 判失败 ; str 0xc,[0x60001124] → 收尾
```
（`sl=1` 即 HYNIX 描述符 `0xc001d1c8` 的 `+0x70=1`，与交接文档"1120=06e20140"一致：`0x02e00140|0x4020000`。）

### spare 编程 `0xc0013bc8(block,page,cnt,buf)` / spare 读 `0xc0013d94`
- `0xc0013bc8`：`[0x60001000]=0x10`，`[0x60001120]=[c0033d40]|0x0c000000`，`[0x60012300]=0xc0000000`，`[0x60001080]=len|0xc1000000|0x800000`，`[0x60001084]=byte_off`，结束再写 `0xc`；失败文案 `0xc001c52c "ERR: parameter error in nand_prog_spare()"`。
- 结论：**底层三个函数里唯一的前置就是"开时钟 0x27 → clean cache → 写描述符"**，没有别的寄存器被碰过（全 BLD 对 `0x60001000` 的写只有 `0x80/0x84/0x120/0x124/0x140/0x150/0x8c` 这几个偏移，没有 `0x60001004` 之类"锁定"寄存器）。

### 设备配置字 `[0xc0033d40]` 的来源
`0xc0015300: str ip,[r4]`（识别函数 `0xc00154b8` 内）把选中的设备描述符首字段写进去；HYNIX 描述符 `0xc001d1c8`：`+0x0`=名字 `"HYNIX HY27U1G8F2B_128MB_PG2K"`、`+0x4`=1、`+0x8`=1、**`+0xc`=0x02e00140**、`+0x70`=1（写路径选择位）。所以每次擦/编都把这个固定常量塞进 `0x60001120`（编程再加 `0x4020000`）。它是描述符里的定值，不是运行时"锁状态"。

---

## 3. 高层 `0xc0008184`（"program <slot> to NAND flash"）

**签名**：`0xc0008184(slot, hdr, len)`；`hdr` 指向 0x100 字节头 + 载荷（载荷在 `hdr+0x100`），`len`=载荷字节数。

**调用者只有一个**：`0xc00088ac`（xmdl 固件镜像解析/烧录），共 15 处调用点：`c000926c(slot0), c00092c4(slot2), c0009310(slot7), c000935c(slot8), c00093a8(slot9), c00093f4(slot10), c0009440(slot11), c000948c(slot12), c00094d8(slot13), c0009524(slot14), c0009570(slot3), c00095bc(slot4), c0009608(slot5), c0009654(slot6)`（每处都是 `bl 0xc0004f80(hdr)` 打印/校验头 → `bl 0xc0008184(slot, hdr, len)`）。而 `0xc00088ac` 只在 `0xc001007c` 被调用（`xmdl <addr>` 命令 `0xc000ff40`，先 `0xc000c08c(addr,0x10000000)` 经 USB 收镜像，再 `0xc00088ac(addr, len, 0)`）。

**入口到写 flash 之间的全部动作**：
```
c000819c: bl 0xc0001398            ; sl = 当前启动/下载模式码（0xc00180b4→0xc0018154 读 [c0020edc]+0x34 的 boot 状态）
c00081a0..: 校验 slot： slot>0xe 或 slot==1 → 返回 -1
c00081d4: r3 = ([hdr+0x14] >> 3) & 1
c0008208: str r3,[0xc0033d40+0xe4]  ; ★ 全局标志：1=同时写 spare/OOB
c0008200: str 1,[c0033e2c+slot*20+0x104]   ; 每槽状态位（"正在program"）
c0008204: 打印 "program " + [0xc001fd74+slot*4](槽名 bst/ptb/bld/hal/pba/pri/...)
c0008210: r6 = sl & 0x000100f0 ; 根据模式位决定分支：
    - 若 r6!=0 或 [0xc003462c+slot*4]==3 → 走 c000831c（另一路：0xc0012700(slot) 取表项 / 打印 c001a4c0 " to SDMMC ..."）
    - 否则若 sl&4 且 slot==0 → c0008258；否则 (sl&1)==0 → 返回 -1；否则 c00087fc：
        c00087fc 打印 c001a4d0 " to NAND flash ..."
        c0008804: r2 = [c0033d40+(slot+0x11)*4] = [c0033d40+0x44+slot*4]  → 起始块
        c000880c: r3 = [c0033d40+(slot+0x25)*4] = [c0033d40+0x94+slot*4]  → 块数
c000826c: bl 0xc00051cc(hdr, len)      ; 校验头：magic 0xa324eb90、长度、CRC32(0xc0001edc)
c0008290: bl 0xc00096fc(sp+0x1048)     ; 初始化一份"ptb/描述符"模板（0x800/0x900000/...）
c00082cc: fp = hdr+0x100 (载荷)
    slot==0 且 非(r6 / sl&1 特例)： 
        c0008308: 参数 cb=0xc0004f50, [sp+4]=0 → c0008310: bl 0xc0006030(buf=fp, len, start, cnt, 0xc0004f50, 0)
    slot!=0：c0008794: bl 0xc0006314(buf=fp, len, start, cnt, 0xc0004f50, slot)
    （c000831c/877c 的分支分别走 c000533c / c0006314 的另一组参数，用 [c0033d40] 与 [c0033d40+4] 当块范围）
c00083a4 之后（仅 r3==0，即写入/校验调用返回 0 才继续）：
    c00084fc: bl 0xc0005bcc(sp+0x48)     ; 从 NAND 读/解析 PTB；失败打印 c001a470 "Can't get ptb, erase it"
    c0008508..: 检查一串 0x8732dfe6 哨兵（PTB 各字段），不等则 c00086b4:
        c00086b4 打印 c001a580 "PTB on flash is outdated, sanitizing ..."
        c00086e4: 0xc0001d70(fp,0,0x1000) memset 载荷头？→ 回填 0x8732dfe6 哨兵（c00086f0..c0008730）
    c0008582 / c0008617: bl 0xc00074bc(...)   ; ★ 生成 0x1000 字节 boot 头(c0028220, 含 0x8732dfe6) 并写回
    c0008620: 若 [hdr+0x14]&0x10 → bl 0xc0007b3c(0xd) / bl 0xc0007b3c(0xe)（擦 "Android 分区"槽），都失败才打印 c001a5c8 "Erase Android partitions failed"
    c00085f8: 更新槽状态 [c0033e2c+slot*20+0x108]/[+0x10c]（地址/重试计数）
```
**所以 0xc0008184 唯一往 `c0033d40` 结构里写的"状态"就是 `+0xe4`**（写 spare 开关，来自镜像头 `hdr[0x14]` bit3）；其余全是只读该结构（`+0x3c` 页/块、`+0x34` 页大小、`+0x44+4s` 起始块、`+0x94+4s` 块数、`+0x2c/+0x30` 总块数）。它**没有**调 `0xc0007b3c` 预擦该槽（只对 0xd/0xe 两个"Android 分区"槽做），也没有调用任何"解锁"。

### `[0xc0033d40+0xe4]` 的全部出现（唯一读者在 `0xc0006314`）
- 写：`c0008208: str r3,[sb,#0xe4]`（0xc0008184）
- 写：`c0007a64: str r6,[r4,#0xe4]`（`0xc00074bc` 里先清 0，`c0007ac0/c0007a80` 恢复原值，见下）
- 读：`c0006490: ldr r3,[r5,#0xe4] ; tst r3,#1 ; beq 0xc000640c`（`0xc0006314` 每页编完+读回 memcmp 之后：位 0 为 1 才继续 `0xc0013bc8` 编 spare、`0xc0013d94` 读 spare 并比对）
⇒ **`+0xe4` 不是写保护开关，只是"是否附带写 spare/OOB"**。清零它（`0xc00074bc` 里 `str r6,[r4,#0xe4]` r6=0）只是让 `0xc00074bc`→`0xc000533c/0xc0006314` 不写 spare。

### 高层编（`0xc0006030` / `0xc0006314`）内部序列（`0xc0006030`，slot 0 / 无 spare）
```
c0006070: bl 0xc0013554()                  ; BBT 初始化？（c0013554: 读 [c0020de8]，-1 则 0xc00132f4 加载 BBT）
  若返回 0（未初始化）： c000608c: bl 0xc0013d94(block,0,4,c0024220) 读 4 字节 spare，
      判 [c0024220] 与 [c0024220+0x40] 均 0xff（空块），否则 c00062cc 报 1
c00060d0: bl 0xc0013a88(block)             ; ★ 擦
  每页: c0006160: bl 0xc0013f5c(block, page, 1, buf+off)     ; ★ 编 1 页
        c0006104: bl 0xc0014740(block, page, 1, c0024220, 1)  ; 读回
        c000611c: bl 0xc0001e90(buf+off, c0024220, [c0033d40+0x34]) ; memcmp
  失败打印 c001a200 / c001a22c / c001a24c / c001a2c0；c00061e4: blx cb（0xc0004f50 回调，仅打印）
```
`0xc0006314`（slot≠0）同构，多了 `+0xe4` 的 spare 分支（`c0006538/c0006554`）与 `[c0028220]` OOB 缓冲。

`0xc00074bc`（boot 头/PTB 生成 + 写回）：末尾 `c0007a4c..c0007b14` 把 `[c0033d40+0xe4]` 存 r7→清 0→按 `[c0033e28]` 与 `sl&0x000100f0` 选 `0xc000533c`/`0xc0006314` 写 0x1000 字节到 `[c0033d40+0x48]`(slot1 区) → 恢复 r7。

---

## 4. "firmware programming file" 相关（`0xc0019df4` / `0xc0019e1c` / `0xc001a68c`）

- `0xc0019df4 "Download 1 firmware programming file"` 由 **`0xc0004758`** 引用（`ldr r0,[pc,#0x5c] ; @c00047bc = c0019df4`）；`0xc0019e1c "firmware program is loaded"` 由 **`0xc0004768`** 引用。
- 两者都在函数 **`0xc000468c(r4)`** 里：`0xc000468c` 打印一串 "Download …" 提示（`c0004694..c00046f0`），`cmp r4,#0; bne 0xc0004758`；r4!=0 时：打印 c0019df4 → `bl 0xc0004570(0xc0100000)` → 打印 c0019e1c → 返回。r4==0 时打印另一组提示并 `0xc0004570(c0100000/c3e00000/c3f00000/c3eb9c00)`。
- **`0xc0004570(addr)`**（`c0004570`）：打印加载地址 → `str addr,[0xc0033c18+0x1c]` → `bl 0xc00043e8` 轮询直到 1 → 关 cache/中断 → `bl 0xc0001408`（跳转执行）。即这是"**等主机把固件/烧录器下载到 0xc0100000 然后跳过去执行**"的引导，**本函数自己不写 NAND**。
- `0xc000468c` 调用者：`c0004928: and r0,r4,#1 ; bl 0xc000468c`（USB 下载处理 `0xc00047c4` 内，`tst r4,#3` 分支）与 `c0004ac8: mov r0,r5 ; bl 0xc000468c`（`0xc0004984` 的下载执行分支）。⇒ 这条"firmware programming file"路径 = USB 下载一段程序到 RAM 并执行，真正的写 flash 由被下载的那段程序（通常是 Amboot 的 download 模式 / 另一阶段固件）完成，**a7l.bin 里这段只是壳**。
- **`0xc001fd50` 附近不是函数，是字面量池**：`0xc001fd38`(spare 布局表 `{0,5,0xb,5,0}`)、`0xc001fd50`(消息指针数组)、`0xc001fd74`(槽名 `bst/ptb/bld/hal/pba/pri/sec/bak/rmd/rom/dsp/lnx/swp/add/adc/raw/stg2/stg/prf/cal/all`)。
  - `0xc001fd50+0`: `c001a68c "program ok"`、`+4`: `c001a698 "wrong magic number"`、`+8`: `c001a6ac "invalid length"`、`+0xc`: `c001a6bc "invalid CRC32 code"`、`+0x10`: `c001a6d0 "invalid version number"`、`+0x14`: `c001a6e8 "invalid version date"`、`+0x18`: `c001a700 "program image failed"`。
  - 该池仅被 **`0xc0004e60(status)`** 使用（`c0004e78/c0004e98/c0004ebc: ldr r3,=c001fd50 ; ldr r0,[r3,r4,lsl #2]`），即"把 `0xc0008184` 的返回码翻译成一句提示"的**状态→文案打印函数**：`r4==0`→"program ok"；`r4==1..6`→上表；`r4<0`→按 `-r4` 索引。它被 `0xc00088ac` 在每次 `bl 0xc0008184` 后调用（`c0008a7c … c0008cec` 与 `c000968c`，共 16 处，参数是各 slot 的返回值）。**它只打印，不写 flash。**

---

## 5. 结论：写 flash 需要的全部前置/状态（a7l.bin 内）

| # | 前置项 | 位置 | 由谁做 |
|---|---|---|---|
| 1 | NAND 控制器时钟门 0x27 打开/关闭 | `c0000b84(0x27)` / `c0000c1c(0x27)`（bit7 of `0x7000a000`） | 擦 `0xc0013a88`、编 `0xc0013f5c` **函数内部自己做**（先开…结束后关） |
| 2 | D-cache clean（DMA 缓冲） | `c0000744(buf,len)`（p15 c7,c10,1）、`c00005c8`（p15 c7,c14,0） | `0xc0013f5c` 内部 `c0013fe8`；`0xc0013bc8` 内部 `c0013c4c/c0013d20` |
| 3 | BBT（坏块表）已初始化 | `0xc0013554()`（返回 0 则走"读 4 字节 spare 判空"路径）；`0xc0013514()` 重置+ `0xc00132f4` 重载 | 高层 `0xc0006030`(`c0006070`)、`0xc0006314`(`c000636c`)、`0xc0007b3c`(`c0007e34`)、`0xc0008184→0xc00088ac` 开头 `c00089e8: bl 0xc0013514` |
| 4 | 目标块判空（读 spare 4B 全 0xFF 才擦） | `c0013d94(block,0,4,c0024220)` | `0xc0006030`(`c000608c`)、`0xc0006314`(`c0006384`)、`0xc0007b3c`(`c0007de0`) |
| 5 | 坏块判定 | `0xc00057cc(block)`（diag 擦）、`0xc0012b40(block)`（BBT 查表） | diag/nand_erase 流程 |
| 6 | **`[0xc0033d40+0xe4]`** = 写 spare 开关（0/1） | 写：`c0008208`；读：`c0006490` | `0xc0008184` 由镜像头 `hdr[0x14]` bit3 设置；`0xc00074bc` 期间临时清 0 |
| 7 | 槽几何来自 `c0033d40` 结构 | `+0x2c` 总块、`+0x30`、`+0x34` 页大小、`+0x38` spare 长、`+0x3c` 页/块、`+0x44+4s` 起始块、`+0x94+4s` 块数 | `0xc0014e80/0xc001429c/0xc0005b28`（usbdl `init nand`：`c0003588/8c/90`）识别填充；`0xc0005b28` 写 `+0x44/+0x94`（`c0005ba8/bac`） |
| 8 | 设备配置字 `[c0033d40]=0x02e00140`、+4=1、+0x70=1 | 描述符 `0xc001d1c8`；`c0015300/c00152fc` 写入 | 识别函数 `0xc00154b8`；每次擦/编写 `0x60001120 = 0x02e00140`（编程再 `|0x4020000|0x20000`） |

**明确"没有"的东西**（逐项核过）：
- 没有 GPIO 写（`0x7000a000/0x70009000/0x7000b000` 只在 `diag gpio` `0xc0010d98` 与识别 `0xc0014168` 读写，且都是"保存-恢复"式位扫描，与写使能无关）；
- 没有写 NAND 状态寄存器 / 写使能 / block-protect 命令：`0x60001124` 只写 `byte_off|9`(擦)、`0xc`(收尾)、`0x2`(复位)、`0xa`(读 ID/参数)；
- 没有任何 "protect / unlock / write enable" 字符串（全文件 grep 仅命中 "enable" 在 `usbdl ext (Turn on USB external clock)`）；
- `0xc00025ac` 只是按键等待确认（`nand_erase` 用），不是解锁。

**对"擦/写返回 0 但 flash 不变"的含义**：写/擦不生效**不是**因为漏了 a7l.bin 里的某个前置步骤——diag/高层/nand_erase 三条路都只做上表 1~8，且实测 `[0x60001120]=0x02e00140/0x06e20140`、`[0x6000108c]=0`、`[0x60001150]` 轮询都正常推进，即控制器"认为"命令已下发成功。剩余嫌疑只能落在 BLD 之外/更底层：NAND 芯片 **WP# 引脚电平**（由 A7LS 的 pinmux/GPIO 或 boot 期某寄存器固定，a7l.bin 只管 NAND 控制器、不管该脚）、或控制器 cfg 字 `0x02e00140` 的某个 bit（如 bit25/bit17）需按实际板卡改动。a7l.bin 内没有别的"解锁"代码可抄。

---

## 6. 关键地址速查

| 地址 | 内容 |
|---|---|
| `0xc001fa20` | CLI 命令表（0x14/项）；`0xc000c478` 初始化；`0xc000c4b4` 分发 |
| `0xc000c8c8` | `diag` 分发 |
| `0xc0015b34` / `0xc0015d30` / `0xc0015efc` / `0xc00160f0` / `0xc0016678` | diag nand `erase` / `read` / `prog` / `verify` / `rclm` |
| `0xc000d104` | CLI `nand_erase` |
| `0xc000cf9c` → `0xc0007b3c` | CLI `erase` → 擦分区 |
| `0xc0008184` | 高层 `program slot to NAND flash`；唯一调用者 `0xc00088ac`（`xmdl`） |
| `0xc0006030` / `0xc0006314` | 高层 擦→编→读回→memcmp（slot0 无spare / 带spare） |
| `0xc000533c` | 校验型（读回与 RAM 比较，`0xc001284c` 读） |
| `0xc00074bc` | 生成 0x1000 boot 头 + 写回（内部临时清 `+0xe4`） |
| `0xc0013a88` / `0xc0013f5c` / `0xc0013bc8` / `0xc0013d94` / `0xc0014740` | 擦 / 编页 / 编 spare / 读 spare / 读页 |
| `0xc000468c` | "Download 1 firmware programming file" 提示 + `0xc0004570(0xc0100000)` 跳转执行 |
| `0xc001fd50` | 状态消息池，仅供 `0xc0004e60` 使用 |
