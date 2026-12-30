# T6：J501／A7LS 升级主流程字节级反编译（只读离线静态分析）

> **原片**：`analysis/j501_parts/A7LS-Firmware.bin`，48,369,664 B，SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`（本轮重新核对一致）。
> **方法**：只读原片 + Python 3.13.14 + 本地 Capstone 5.0.7（`CS_ARCH_ARM / CS_MODE_THUMB|CS_MODE_LITTLE_ENDIAN`）整段线性反汇编，按指令实际长度推进（含 4 字节 Thumb-2 `BL`/`BLX`），逐条回查原字。**未运行、加载、仿真固件或 ARM，未访问设备，未刷写或生成镜像，未修改原片、HANDOFF.md 或任何已有报告。**
> **记号**：`F+` 为文件内偏移（非板上运行地址）；`PC=(insn+4)&~3`；`[pc,#imm]` 池目标 `=PC+imm`；Thumb ADR 目标 `=((insn+4)&~3)+4*imm8`；`0xc0xxxxxx`/`0xc05cxxxx`/`0xc012xxxx` 为原字中的运行时虚拟地址常量（VA），不可当文件偏移读。日志字符串均为固件原字，不是运行输出。
> **证据分级**：【已证】= 原字/字面量/字符串直接可推；【条件】= 依赖运行期全局槽或外部实参；【未证】= 须同版真实升级包或板上只读回读。

## 0｜结论速览与对前置报告的原字级校准

| 项 | 判定 | 原字节证据 |
|---|---|---|
| `F+0xd9478..0xd9e18` 为单一完整主流程函数 | 【已证】 | 入口 `d9478: ffb5 f1b0`；出口 `d9e18: f0bd`；代码段之间夹有两处字面量池/字符串区 `d97fa..d9904`、`d9cd4..d9dd0`，不可把数据区当指令线性解码 |
| 全函数共 874 条真实指令 + 2 段数据区（518 B） | 【已证】 | 代码段 `d9478..d97fa`(415)、`d9904..d9cd4`(427)、`d9dd0..d9e1a`(32)；数据区 `d97fa..d9904`(266 B)、`d9cd4..d9dd0`(252 B)；`d9e1a` 起为下一函数 `ffb5 a1b0` |
| **校准 T5 §2.6「静态互斥」**：`d84b2` 的 `D[i]≤0xff` 与 CRC 的 `D[i]>0x100` 实为**互补而非互斥** | 【已证】 | `d8512: ff28 cmp r0,#0xff`；`d8514: 05d8 bhi #0xd8522`：`D[i]>0xff` 直接跳 `d8522 adds r7,r7,#1`（不计错），仅 `D[i]≤0xff` 才落 `d8516..d8520` 打印 `%s code is not correct!` 且 `r6--`；故 `r6>=0` 要求所有命中项 `D[i]>0xff(=≥256)`，与 `d9784/86/88/8a` 要求 `D[i]>0x100(=≥257)` 相容。T5 把 `bhi` 方向写反了，此处按原字纠正 |
| **校准 T5 §3.4**：`d9dd0` 为 4 字节 `bl #0x24cbb8`，不是 `blx` | 【已证】 | `d9dd0: 72f1f2fe bl #0x24cbb8`（Thumb-2 BL，S=1/J1=1/J2=1） |
| **校准 T1 §3.1**：`15d9b4` 的 `"A:"` 目标为 `F+0x15db3c`，非 `15d93c` | 【已证】 | `15d9b4: 61a1 adr r1,#0x184` → `((15d9b4+4)&~3)+0x184=15db3c`，原字 `41 3a 00 00` |
| `d9478` 的直接调用者仅 2 处 | 【已证】 | `122ca6: b6f7e7fb bl #0xd9478`、`122d4e: b6f793fb bl #0xd9478`（T1 已核） |

## 1｜`F+0xd9478` 全量字节级反编译清单

### 1.1 解码与栈帧换算基准【已证】

```
d9478: ffb5     push {r0,r1,r2,r3,r4,r5,r6,r7,lr}  ; 9×4=0x24 B，S=入口sp
d947a: f1b0     sub  sp,#0x1c4                      ; 当前sp=S-0x1e8
=> [sp+0x1c4]=[S-0x24]=入口r0 (25649c返回的文件句柄)
   [sp+0x1c8]=入口r1 (仅 d96b8 传给 d84b2，后者未读)
   [sp+0x1cc]=入口r2 (d9482..d94aa 模式0/1/3/4/5；bit31=fail-safe；bits8..11 型号名门控)
   [sp+0x1d0]=入口r3 (d96d6/d99ba/d9afa 进度回调 blx r2)
   [sp+0x1e8]/[sp+0x1ec]=调用方第5/第6参 (d9980..d9986/d9a72..d9a7a 死存；回调 r1)
无对齐 u32 读 idiom（本函数 7 处：`d9554/d958e/d9648/d9708/d974e/d998e/d9a86` 起）：addr→r3；r0=r3>>2<<2；shift=(addr&3)*8；
  ldm r0,{w0,w1}；result=(w0>>shift)|(w1<<(32-shift))。
```

### 1.2 逐条清单（按功能块分段）

#### 块 A｜`F+d9478..d94c7` — 入口模式解析与 20 字类型表 T[i] 保存

```text
F+d9478: ffb5     | push {r0, r1, r2, r3, r4, r5, r6, r7, lr} | 函数入口：push 9 寄存器(0x24B)，保存 r0..r7,lr
F+d947a: f1b0     | sub sp, #0x1c4 | sub sp,#0x1c4；总帧 0x1e8，故 [sp+0x1c4]=入口r0(句柄)、+0x1c8=r1、+0x1cc=r2、+0x1d0=r3
F+d947c: 0122     | movs r2, #1 | r2=1（默认模式）
F+d947e: 0021     | movs r1, #0 | r1=0
F+d9480: d402     | lsls r4, r2, #0xb | r4=1<<11=0x800（总头长度尺度）
F+d9482: 7398     | ldr r0, [sp, #0x1cc] | r0=入口r2（packed 模式/fail-safe 标志）
F+d9484: 6c91     | str r1, [sp, #0x1b0] | [sp+0x1b0]=0：分区错误位图清零
F+d9486: ff38     | subs r0, #0xff | r0 -= 0xff
F+d9488: 401e     | subs r0, r0, #1 | r0 -= 1 → r0 = 入口r2 - 0x100
F+d948a: 0028     | cmp r0, #0 | cmp r0,#0
F+d948c: 0ed0     | beq #0xd94ac | 相等 → 模式1（入口r2==0x100）
F+d948e: 7399     | ldr r1, [sp, #0x1cc] | r1=入口r2
F+d9490: 0322     | movs r2, #3 | r2=3
F+d9492: a010     | asrs r0, r4, #2 | r0 = 0x800>>2 = 0x200
F+d9494: 8142     | cmp r1, r0 | cmp r1,r0
F+d9496: 09d0     | beq #0xd94ac | 相等 → 模式3（入口r2==0x200）
F+d9498: 7399     | ldr r1, [sp, #0x1cc] | r1=入口r2
F+d949a: 0422     | movs r2, #4 | r2=4
F+d949c: 4000     | lsls r0, r0, #1 | r0 = 0x200<<1 = 0x400
F+d949e: 8142     | cmp r1, r0 | cmp r1,r0
F+d94a0: 04d0     | beq #0xd94ac | 相等 → 模式4（入口r2==0x400）
F+d94a2: 7398     | ldr r0, [sp, #0x1cc] | r0=入口r2
F+d94a4: 0522     | movs r2, #5 | r2=5
F+d94a6: a042     | cmp r0, r4 | cmp r0,r4(0x800)
F+d94a8: 00d0     | beq #0xd94ac | 相等 → 模式5（入口r2==0x800）
F+d94aa: 0022     | movs r2, #0 | 都不命中 → 模式0
F+d94ac: 002a     | cmp r2, #0 | cmp r2,#0
F+d94ae: 1992     | str r2, [sp, #0x64] | [sp+0x64]=模式(0/1/3/4/5)
F+d94b0: 0ad0     | beq #0xd94c8 | 模式==0 跳过全局类型表改写
F+d94b2: d24b     | ldr r3, [pc, #0x348] | ldr r3,[pc,#0x348] → 0xc0db2258（20字类型表VA）
F+d94b4: 0020     | movs r0, #0 | i=0
F+d94b6: 05ad     | add r5, sp, #0x14 | r5=sp+0x14（20字备份区）
F+d94b8: 8100     | lsls r1, r0, #2 | idx=i*4
F+d94ba: 401c     | adds r0, r0, #1 | i++
F+d94bc: 5a58     | ldr r2, [r3, r1] | 备份旧 T[i] 到 r2
F+d94be: 1428     | cmp r0, #0x14 | cmp i,#0x14
F+d94c0: 6a50     | str r2, [r5, r1] | [sp+0x14+idx]=旧 T[i]
F+d94c2: 199a     | ldr r2, [sp, #0x64] | 取模式
F+d94c4: 5a50     | str r2, [r3, r1] | [0xc0db2258+idx]=模式（统一置 T[i]）
F+d94c6: f7db     | blt #0xd94b8 | i<20 继续循环
```

#### 块 B｜`F+d94c8..d9539` — 三次缓冲分配、读 0x800 总头、型号名前置门

```text
F+d94c8: 0124     | movs r4, #1 | r4=1
F+d94ca: 6baa     | add r2, sp, #0x1ac | r2=sp+0x1ac（总头缓冲指针槽）
F+d94cc: e402     | lsls r4, r4, #0xb | r4=1<<11=0x800
F+d94ce: 0120     | movs r0, #1 | r0=1
F+d94d0: 2146     | mov r1, r4 | r1=0x800
F+d94d2: 73f1b9ff | bl #0x24d448 | 分配 0x800 B → [sp+0x1ac]（总头）
F+d94d6: 6100     | lsls r1, r4, #1 | r1=0x1000（r4<<1）
F+d94d8: 0120     | movs r0, #1 | r0=1
F+d94da: 5baa     | add r2, sp, #0x16c | r2=sp+0x16c
F+d94dc: 73f1b4ff | bl #0x24d448 | 分配 0x1000 B → [sp+0x16c]
F+d94e0: 0120     | movs r0, #1 | r0=1
F+d94e2: 5aaa     | add r2, sp, #0x168 | r2=sp+0x168
F+d94e4: 2146     | mov r1, r4 | r1=0x800
F+d94e6: 73f1afff | bl #0x24d448 | 分配 0x800 B → [sp+0x168]
F+d94ea: 6b98     | ldr r0, [sp, #0x1ac] | r0=[sp+0x1ac] 总头缓冲
F+d94ec: 719b     | ldr r3, [sp, #0x1c4] | r3=[sp+0x1c4] 入口r0=文件句柄
F+d94ee: 0121     | movs r1, #1 | r1=1（元素大小1字节）
F+d94f0: 2246     | mov r2, r4 | r2=0x800（读长）
F+d94f2: 7df112f9 | bl #0x25671a | 读取 0x800 B 总头：fread(buf,1,0x800,handle)
F+d94f6: c249     | ldr r1, [pc, #0x308] | r1=0xc0db25f0（日志缓冲VA）
F+d94f8: a042     | cmp r0, r4 | cmp r0,r4(0x800) 校验读长
F+d94fa: 7091     | str r1, [sp, #0x1c0] | [sp+0x1c0]=0xc0db25f0（日志缓冲VA）
F+d94fc: 0bd0     | beq #0xd9516 | 读长==0x800 → 跳 d9516
F+d94fe: c14a     | ldr r2, [pc, #0x304] | r2=0xc0db2570（%s 对象名VA）
F+d9500: 7098     | ldr r0, [sp, #0x1c0] | r0=日志缓冲VA
F+d9502: c1a1     | adr r1, #0x304 | r1="%s: can't read firmware file!"
F+d9504: 7cf120fb | bl #0x255b48 | sprintf(0xc0db25f0,"%s: can't read firmware file!",0xc0db2570)
F+d9508: c0a0     | adr r0, #0x300 | r0="can't read firmware file!"
F+d950a: 72f149f8 | bl #0x24b5a0 | 打印读头失败
F+d950e: 0826     | movs r6, #8 | r6=8
F+d9510: f643     | mvns r6, r6 | r6=~8=-9
F+d9512: 00f064fc | bl #0xd9dde | bl d9dde 公共收尾并返回 -9
F+d9516: 6b98     | ldr r0, [sp, #0x1ac] | r0=总头缓冲
F+d9518: 7399     | ldr r1, [sp, #0x1cc] | r1=[sp+0x1cc] 入口r2（bits8..11 门控型号名）
F+d951a: fef769ff | bl #0xd83f0 | BL d83f0：型号名/前置门检查
F+d951e: 0028     | cmp r0, #0 | cmp r0,#0
F+d9520: 0bd0     | beq #0xd953a | 返回0 → 型号名检查通过
F+d9522: b84a     | ldr r2, [pc, #0x2e0] | r2=0xc0db2570
F+d9524: 7098     | ldr r0, [sp, #0x1c0] | r0=日志缓冲VA
F+d9526: c0a1     | adr r1, #0x300 | r1="%s: firmware header is illegal!"
F+d9528: 7cf10efb | bl #0x255b48 | sprintf 格式化非法头消息
F+d952c: bfa0     | adr r0, #0x2fc | r0="firmware header is illegal!"
F+d952e: 72f137f8 | bl #0x24b5a0 | 打印非法头消息
F+d9532: 0e26     | movs r6, #0xe | r6=0xe
F+d9534: f643     | mvns r6, r6 | r6=~0xe=-15
F+d9536: 00f052fc | bl #0xd9dde | bl d9dde 公共收尾并返回 -15
```

#### 块 C｜`F+d953a..d9571` — 25042a(总头) 与总头 +0x100 魔数 0x33219fbd

```text
F+d953a: 6b98     | ldr r0, [sp, #0x1ac] | r0=总头缓冲
F+d953c: 0022     | movs r2, #0 | r2=0
F+d953e: 0024     | movs r4, #0 | r4=0
F+d9540: 0392     | str r2, [sp, #0xc] | [sp+0xc]=0（滚动运行偏移初值）
F+d9542: 0490     | str r0, [sp, #0x10] | [sp+0x10]=总头基址
F+d9544: 76f171ff | bl #0x25042a | r5=25042a(总头) 返回值
F+d9548: 0290     | str r0, [sp, #8] | [sp+8]=25042a(总头) 返回（循环#3门控用）
F+d954a: 0498     | ldr r0, [sp, #0x10] | r0=总头基址
F+d954c: be49     | ldr r1, [pc, #0x2f8] | r1=0x33219fbd（总头 +0x100 魔数）
F+d954e: ff30     | adds r0, #0xff | 无对齐 u32 读①：addr=总头+0x100，r0=addr>>2<<2
F+d9550: 401c     | adds r0, r0, #1 | r0 += 1 → 总头+0x100
F+d9552: 0346     | mov r3, r0 | r3=addr
F+d9554: 9808     | lsrs r0, r3, #2 | shift=(addr&3)*8：r0=r3>>2
F+d9556: 9b07     | lsls r3, r3, #0x1e | r3=r3<<0x1e
F+d9558: 8000     | lsls r0, r0, #2 | r0=r0<<2（对齐字地址）
F+d955a: db0e     | lsrs r3, r3, #0x1b | r3=r3>>0x1b → shift=(addr&3)*8
F+d955c: 05c8     | ldm r0, {r0, r2} | ldm r0,{r0,r2} 读对齐双字
F+d955e: d840     | lsrs r0, r3 | r0=word0>>shift
F+d9560: 5b42     | rsbs r3, r3, #0 | r3=32-shift
F+d9562: 2033     | adds r3, #0x20 | r3 += 0x20
F+d9564: 9a40     | lsls r2, r3 | r2=word1<<(32-shift)
F+d9566: 1043     | orrs r0, r2 | r0 |= r2 → 无对齐 u32 = *(u32*)(总头+0x100)
F+d9568: 8842     | cmp r0, r1 | cmp r0,0x33219fbd
F+d956a: 02d0     | beq #0xd9572 | 魔数相等 → 进入 20 项循环#1
F+d956c: 0f26     | movs r6, #0xf | r6=0xf
F+d956e: f643     | mvns r6, r6 | r6=~0xf=-16
F+d9570: 95e0     | b #0xd969e | b d969e：负值穿过 bge，落入 no partition info 报错
```

#### 块 D｜`F+d9572..d95cb` — 20 项循环 #1（T[i]∈{1,4}：S[i] → 运行偏移/长度）

```text
F+d9572: b64f     | ldr r7, [pc, #0x2d8] | r7=0xc0db23b0（20项运行结构数组VA）
F+d9574: 0025     | movs r5, #0 | i=0
F+d9576: a148     | ldr r0, [pc, #0x284] | r0=0xc0db2258（T[i] 表VA）
F+d9578: ae00     | lsls r6, r5, #2 | idx=i*4
F+d957a: 8059     | ldr r0, [r0, r6] | r0=T[i]
F+d957c: 0128     | cmp r0, #1 | cmp T[i],#1
F+d957e: 01d0     | beq #0xd9584 | T[i]==1 → 处理
F+d9580: 0428     | cmp r0, #4 | cmp T[i],#4
F+d9582: 20d1     | bne #0xd95c6 | T[i]!=1/4 → 下一项
F+d9584: 0498     | ldr r0, [sp, #0x10] | r0=总头基址
F+d9586: 3018     | adds r0, r6, r0 | r0=总头+idx
F+d9588: ff30     | adds r0, #0xff | r0 += 0xff
F+d958a: 401c     | adds r0, r0, #1 | r0 += 1 → 总头+idx
F+d958c: 031d     | adds r3, r0, #4 | r3=总头+idx+4 = 总头+0x104+idx（S[i]地址）
F+d958e: 9808     | lsrs r0, r3, #2 | 无对齐 u32 读②：r0=r3>>2<<2
F+d9590: 9b07     | lsls r3, r3, #0x1e | r3=r3<<0x1e
F+d9592: 8000     | lsls r0, r0, #2 | r0=r0<<2
F+d9594: db0e     | lsrs r3, r3, #0x1b | r3=r3>>0x1b → shift
F+d9596: 05c8     | ldm r0, {r0, r2} | ldm r0,{r0,r2}
F+d9598: d840     | lsrs r0, r3 | r0=word0>>shift
F+d959a: 5b42     | rsbs r3, r3, #0 | r3=32-shift
F+d959c: 2033     | adds r3, #0x20 | r3 += 0x20
F+d959e: 9a40     | lsls r2, r3 | r2=word1<<(32-shift)
F+d95a0: 1043     | orrs r0, r2 | r0 |= r2 → S[i]=*(u32*)(总头+0x104+i*4)
F+d95a2: 039a     | ldr r2, [sp, #0xc] | r2=[sp+0xc] 运行偏移
F+d95a4: 1219     | adds r2, r2, r4 | r2 += r4（上一轮长度）
F+d95a6: 0392     | str r2, [sp, #0xc] | [sp+0xc]=r2 累加运行偏移
F+d95a8: 396c     | ldr r1, [r7, #0x40] | r1=[0xc0db23b0+0x40]（0x251a24 参数）
F+d95aa: 78f13cea | blx #0x251a24 | blx 0x251a24(S[i], [0xc0db23b0+0x40], 运行偏移, shift)
F+d95ae: 0029     | cmp r1, #0 | cmp r1,#0
F+d95b0: 0446     | mov r4, r0 | r4=r0（对齐后长度）
F+d95b2: 00d0     | beq #0xd95b6 | r1==0 跳过 +1
F+d95b4: 641c     | adds r4, r4, #1 | r4 += 1（r1!=0 时）
F+d95b6: 0020     | movs r0, #0 | r0=0
F+d95b8: 002c     | cmp r4, #0 | cmp r4,#0
F+d95ba: 00d0     | beq #0xd95be | r4==0 保持0
F+d95bc: 0398     | ldr r0, [sp, #0xc] | r0=[sp+0xc] 运行偏移
F+d95be: f119     | adds r1, r6, r7 | r1=idx+0xc0db23b0
F+d95c0: 4864     | str r0, [r1, #0x44] | [0xc0db23b0+0x44+i*4]=运行偏移（r4==0 时为0）
F+d95c2: 8031     | adds r1, #0x80 | r1 += 0x80
F+d95c4: 4c61     | str r4, [r1, #0x14] | [0xc0db23b0+0x94+i*4]=r4（对齐后长度）
F+d95c6: 6d1c     | adds r5, r5, #1 | i++
F+d95c8: 142d     | cmp r5, #0x14 | cmp i,#0x14
F+d95ca: d4d3     | blo #0xd9576 | i<20 继续循环#1
```

#### 块 E｜`F+d95cc..d9621` — 12 项循环 #2（j=3..14：逐单元回调修正）

```text
F+d95cc: 9f49     | ldr r1, [pc, #0x27c] | r1=0xc0db23b0
F+d95ce: 0027     | movs r7, #0 | r7=0（全局成功计数）
F+d95d0: 0191     | str r1, [sp, #4] | [sp+4]=0xc0db23b0
F+d95d2: 76f12aff | bl #0x25042a | bl 25042a（返回值丢弃）
F+d95d6: 0320     | movs r0, #3 | j=3
F+d95d8: 0090     | str r0, [sp] | [sp]=j
F+d95da: 0098     | ldr r0, [sp] | j 计数器
F+d95dc: 0199     | ldr r1, [sp, #4] | r1=0xc0db23b0
F+d95de: 8000     | lsls r0, r0, #2 | j*4
F+d95e0: 4018     | adds r0, r0, r1 | r0=0xc0db23b0+j*4
F+d95e2: 0146     | mov r1, r0 | r1=r0（结构项基址）
F+d95e4: 8030     | adds r0, #0x80 | r0=结构项+0x80
F+d95e6: 6f90     | str r0, [sp, #0x1bc] | [sp+0x1bc]=结构项+0x80
F+d95e8: 4069     | ldr r0, [r0, #0x14] | r0=C[j]=[0xc0db23b0+0x94+j*4]（长度）
F+d95ea: 0028     | cmp r0, #0 | cmp C[j],#0
F+d95ec: 14d0     | beq #0xd9618 | C[j]==0 跳过该项
F+d95ee: 4a6c     | ldr r2, [r1, #0x44] | r2=O[j]=[结构项+0x44]（运行偏移）
F+d95f0: d519     | adds r5, r2, r7 | r5=O[j]+r7
F+d95f2: 2e18     | adds r6, r5, r0 | r6=r5+C[j]（区间终点）
F+d95f4: b542     | cmp r5, r6 | cmp r5,r6
F+d95f6: 4d64     | str r5, [r1, #0x44] | [结构项+0x44]=r5（修正 O[j]）
F+d95f8: 0ed2     | bhs #0xd9618 | r5>=r6 跳过内层
F+d95fa: 9549     | ldr r1, [pc, #0x254] | r1=0xc0db2dcc（函数指针槽VA）
F+d95fc: 2846     | mov r0, r5 | r0=r5（当前单元）
F+d95fe: 0968     | ldr r1, [r1] | r1=[0xc0db2dcc]（运行期函数指针）
F+d9600: 8847     | blx r1 | blx [0xc0db2dcc](r5)
F+d9602: 0128     | cmp r0, #1 | cmp r0,#1
F+d9604: 05d1     | bne #0xd9612 | 返回!=1 跳过计数
F+d9606: 6f99     | ldr r1, [sp, #0x1bc] | r1=[sp+0x1bc]
F+d9608: 7f1c     | adds r7, r7, #1 | r7++（全局成功计数，进入CRC前清零）
F+d960a: 4869     | ldr r0, [r1, #0x14] | r0=C[j]
F+d960c: 401c     | adds r0, r0, #1 | C[j] += 1
F+d960e: 761c     | adds r6, r6, #1 | r6 += 1（终点顺延）
F+d9610: 4861     | str r0, [r1, #0x14] | [结构项+0x94]=C[j]+1
F+d9612: 6d1c     | adds r5, r5, #1 | r5++
F+d9614: b542     | cmp r5, r6 | cmp r5,r6
F+d9616: f0d3     | blo #0xd95fa | r5<r6 继续内层
F+d9618: 0098     | ldr r0, [sp] | j++
F+d961a: 401c     | adds r0, r0, #1 | j += 1
F+d961c: 0f28     | cmp r0, #0xf | cmp j,#0xf
F+d961e: 0090     | str r0, [sp] | [sp]=j
F+d9620: dbd3     | blo #0xd95da | j<15 继续（实为 j=3..14，共12项）
```

#### 块 F｜`F+d9622..d969b` — 20 项循环 #3（T[i]∈{2,5}：ceil(V[i]/U)）

```text
F+d9622: 8c49     | ldr r1, [pc, #0x230] | r1=0x202 掩码
F+d9624: 0298     | ldr r0, [sp, #8] | r0=[sp+8]（25042a(总头) 返回）
F+d9626: 0842     | tst r0, r1 | tst r0,#0x202
F+d9628: 38d0     | beq #0xd969c | r0&0x202 != 0x202 → 跳过循环#3
F+d962a: 8b4d     | ldr r5, [pc, #0x22c] | r5=0xc0db2498（20项结构数组VA）
F+d962c: 0021     | movs r1, #0 | i=0
F+d962e: a86d     | ldr r0, [r5, #0x58] | U=[0xc0db2498+0x58]（单元大小，运行期）
F+d9630: 724a     | ldr r2, [pc, #0x1c8] | r2=0xc0db2258（T[i] 表VA）
F+d9632: 8e00     | lsls r6, r1, #2 | idx=i*4
F+d9634: 9259     | ldr r2, [r2, r6] | r2=T[i]
F+d9636: 022a     | cmp r2, #2 | cmp T[i],#2
F+d9638: 01d0     | beq #0xd963e | T[i]==2 → 处理
F+d963a: 052a     | cmp r2, #5 | cmp T[i],#5
F+d963c: 2bd1     | bne #0xd9696 | T[i]!=2/5 → 下一项
F+d963e: 049a     | ldr r2, [sp, #0x10] | r2=总头基址
F+d9640: b318     | adds r3, r6, r2 | r3=总头+idx
F+d9642: ff33     | adds r3, #0xff | r3 += 0xff
F+d9644: 5b1c     | adds r3, r3, #1 | r3 += 1 → 总头+idx
F+d9646: 1b1d     | adds r3, r3, #4 | r3 += 4 → 总头+0x104+idx（V[i]地址）
F+d9648: 9a08     | lsrs r2, r3, #2 | 无对齐 u32 读③：r2=r3>>2<<2
F+d964a: 9b07     | lsls r3, r3, #0x1e | r3=r3<<0x1e
F+d964c: 9200     | lsls r2, r2, #2 | r2=r2<<2
F+d964e: db0e     | lsrs r3, r3, #0x1b | r3=r3>>0x1b → shift
F+d9650: 84ca     | ldm r2, {r2, r7} | ldm r2,{r2,r7}
F+d9652: da40     | lsrs r2, r3 | r2=word0>>shift
F+d9654: 5b42     | rsbs r3, r3, #0 | r3=32-shift
F+d9656: 2033     | adds r3, #0x20 | r3 += 0x20
F+d9658: 9f40     | lsls r7, r3 | r7=word1<<(32-shift)
F+d965a: 1743     | orrs r7, r2 | r7 |= r2 → V[i]=*(u32*)(总头+0x104+i*4)
F+d965c: 039a     | ldr r2, [sp, #0xc] | r2=[sp+0xc]
F+d965e: 1219     | adds r2, r2, r4 | r2 += r4（上一轮计数）
F+d9660: 0024     | movs r4, #0 | r4=0
F+d9662: 0392     | str r2, [sp, #0xc] | [sp+0xc]=r2 累加
F+d9664: 00e0     | b #0xd9668 | b d9668（先比较后递增）
F+d9666: 641c     | adds r4, r4, #1 | r4++（ceil 除法循环）
F+d9668: 2246     | mov r2, r4 | r2=r4
F+d966a: 4243     | muls r2, r0, r2 | r2=U*r4
F+d966c: ba42     | cmp r2, r7 | cmp r2,V[i]
F+d966e: fad3     | blo #0xd9666 | U*r4 < V[i] → r4++（得 r4=ceil(V[i]/U)）
F+d9670: 0029     | cmp r1, #0 | cmp i,#0
F+d9672: 03d0     | beq #0xd967c | i==0 → [sp+0xc]
F+d9674: 0129     | cmp r1, #1 | cmp i,#1
F+d9676: 01d0     | beq #0xd967c | i==1 → [sp+0xc]
F+d9678: 0229     | cmp r1, #2 | cmp i,#2
F+d967a: 03d1     | bne #0xd9684 | i>=3 → 检查 r4!=0
F+d967c: 039a     | ldr r2, [sp, #0xc] | r2=[sp+0xc]
F+d967e: 7319     | adds r3, r6, r5 | r3=idx+0xc0db2498
F+d9680: da65     | str r2, [r3, #0x5c] | [0xc0db2498+0x5c+i*4]=[sp+0xc]（起始偏移）
F+d9682: 05e0     | b #0xd9690 | b d9690
F+d9684: 0022     | movs r2, #0 | r2=0
F+d9686: 002c     | cmp r4, #0 | cmp r4,#0
F+d9688: 00d0     | beq #0xd968c | r4==0 保持0
F+d968a: 039a     | ldr r2, [sp, #0xc] | r2=[sp+0xc]
F+d968c: 7319     | adds r3, r6, r5 | r3=idx+0xc0db2498
F+d968e: da65     | str r2, [r3, #0x5c] | [0xc0db2498+0x5c+i*4]=r2（r4==0 时写0）
F+d9690: 7219     | adds r2, r6, r5 | r2=idx+0xc0db2498
F+d9692: 8032     | adds r2, #0x80 | r2 += 0x80
F+d9694: 9461     | str r4, [r2, #0x18] | [0xc0db2498+0x98+i*4]=r4（ceil(V[i]/U) 计数）
F+d9696: 491c     | adds r1, r1, #1 | i++
F+d9698: 1429     | cmp r1, #0x14 | cmp i,#0x14
F+d969a: c9d3     | blo #0xd9630 | i<20 继续循环#3
```

#### 块 G｜`F+d969c..d96d5` — 魔数失败报错、15 组差值 d84b2 调用与早退

```text
F+d969c: 0026     | movs r6, #0 | r6=0（循环#3门控失败/完成后汇聚）
F+d969e: 002e     | cmp r6, #0 | cmp r6,#0
F+d96a0: 09da     | bge #0xd96b6 | r6>=0 → 跳 d84b2 调用（魔数失配 r6=-16 不跳）
F+d96a2: 584a     | ldr r2, [pc, #0x160] | r2=0xc0db2570
F+d96a4: 7098     | ldr r0, [sp, #0x1c0] | r0=日志缓冲VA
F+d96a6: 6da1     | adr r1, #0x1b4 | r1="%s: no partition info in firmware!"
F+d96a8: 7cf14efa | bl #0x255b48 | sprintf 格式化无分区信息
F+d96ac: 6ca0     | adr r0, #0x1b0 | r0="no partition info in firmware!"
F+d96ae: 71f177ff | bl #0x24b5a0 | 打印无分区信息
F+d96b2: 00f094fb | bl #0xd9dde | bl d9dde 返回 r6=-16
F+d96b6: 6b98     | ldr r0, [sp, #0x1ac] | r0=总头缓冲
F+d96b8: 729a     | ldr r2, [sp, #0x1c8] | r2=[sp+0x1c8] 入口r1（d84b2 内未读取）
F+d96ba: 5ca9     | add r1, sp, #0x170 | r1=sp+0x170（15项差值结果表）
F+d96bc: fef7f9fe | bl #0xd84b2 | BL d84b2：15组差值 code 检查
F+d96c0: 0028     | cmp r0, #0 | cmp r0,#0
F+d96c2: 6d90     | str r0, [sp, #0x1b4] | [sp+0x1b4]=d84b2 返回（有效项数或负错误计数）
F+d96c4: 07da     | bge #0xd96d6 | r0>=0 → 进入 CRC 准备
F+d96c6: 4f4a     | ldr r2, [pc, #0x13c] | r2=0xc0db2570
F+d96c8: 7098     | ldr r0, [sp, #0x1c0] | r0=日志缓冲VA
F+d96ca: 6da1     | adr r1, #0x1b4 | r1="%s: payload len error!"
F+d96cc: 7cf13cfa | bl #0x255b48 | sprintf 格式化长度错误
F+d96d0: 6d98     | ldr r0, [sp, #0x1b4] | r0=[sp+0x1b4]（d84b2 负返回）
F+d96d2: 75b0     | add sp, #0x1d4 | add sp,#0x1d4（释放栈帧，跳过 d9dde）
F+d96d4: f0bd     | pop {r4, r5, r6, r7, pc} | pop {r4,r5,r6,r7,pc} 直接返回负值（不恢复类型表/不释放三缓冲）
```

#### 块 H｜`F+d96d6..d96e9` — 进度回调与 CRC 开始日志

```text
F+d96d6: 749a     | ldr r2, [sp, #0x1d0] | r2=[sp+0x1d0]（入口r3=进度回调）
F+d96d8: 002a     | cmp r2, #0 | cmp r2,#0
F+d96da: 03d0     | beq #0xd96e4 | 回调为空 → 跳过
F+d96dc: 749a     | ldr r2, [sp, #0x1d0] | r2=回调指针
F+d96de: 6d98     | ldr r0, [sp, #0x1b4] | r0=[sp+0x1b4] 有效项数
F+d96e0: 7b99     | ldr r1, [sp, #0x1ec] | r1=[sp+0x1ec] 调用方第6参
F+d96e2: 9047     | blx r2 | blx r2 进度回调(有效项数, 第6参)
F+d96e4: 6ca0     | adr r0, #0x1b0 | r0="Start firmware CRC check...\r\n"
F+d96e6: 71f15bff | bl #0x24b5a0 | 打印开始 CRC 检查
```

#### 块 I｜`F+d96ea..d97f9` — 15 项 CRC 循环与分区映像头硬条件

```text
F+d96ea: 0025     | movs r5, #0 | i=0（CRC 项号）
F+d96ec: 0027     | movs r7, #0 | r7=0（2571c8 参数 & 收敛成功码）
F+d96ee: ac00     | lsls r4, r5, #2 | r4=i*4
F+d96f0: 5ca8     | add r0, sp, #0x170 | r0=sp+0x170
F+d96f2: 0059     | ldr r0, [r0, r4] | r0=D[i]（差值表）
F+d96f4: 0028     | cmp r0, #0 | cmp D[i],#0
F+d96f6: 6dd0     | beq #0xd97d4 | D[i]==0 → 跳 d97d4 跳过该项
F+d96f8: 6f48     | ldr r0, [pc, #0x1bc] | r0=0xc05c0078（分区名表VA）
F+d96fa: 0159     | ldr r1, [r0, r4] | r1=name[i]
F+d96fc: 6fa0     | adr r0, #0x1bc | r0="check %s "
F+d96fe: 73f165f9 | bl #0x24c9cc | 打印 "check <name> "
F+d9702: 6b98     | ldr r0, [sp, #0x1ac] | r0=总头缓冲
F+d9704: 2018     | adds r0, r4, r0 | A[i] 地址 = 总头+i*4
F+d9706: 0346     | mov r3, r0 | r3=A[i] 地址
F+d9708: 9808     | lsrs r0, r3, #2 | 无对齐 u32 读④：r0=r3>>2<<2
F+d970a: 9b07     | lsls r3, r3, #0x1e | r3=r3<<0x1e
F+d970c: 8000     | lsls r0, r0, #2 | r0=r0<<2
F+d970e: db0e     | lsrs r3, r3, #0x1b | r3=r3>>0x1b → shift
F+d9710: 05c8     | ldm r0, {r0, r2} | ldm r0,{r0,r2}
F+d9712: d840     | lsrs r0, r3 | r0=word0>>shift
F+d9714: 5b42     | rsbs r3, r3, #0 | r3=32-shift
F+d9716: 2033     | adds r3, #0x20 | r3 += 0x20
F+d9718: 9a40     | lsls r2, r3 | r2=word1<<(32-shift)
F+d971a: 1043     | orrs r0, r2 | r0 |= r2 → A[i]=*(u32*)(总头+i*4)（分区映像起始偏移）
F+d971c: 0022     | movs r2, #0 | r2=0
F+d971e: 0092     | str r2, [sp] | [sp]=0
F+d9720: 0246     | mov r2, r0 | r2=A[i]
F+d9722: 7198     | ldr r0, [sp, #0x1c4] | r0=[sp+0x1c4] 句柄
F+d9724: 3b46     | mov r3, r7 | r3=r7=0
F+d9726: 7df14ffd | bl #0x2571c8 | BL 2571c8(handle, A[i], 0) 定位分区映像
F+d972a: 0028     | cmp r0, #0 | cmp r0,#0
F+d972c: 09db     | blt #0xd9742 | r0<0 → 失败码 -9
F+d972e: ff22     | movs r2, #0xff | r2=0xff
F+d9730: 521c     | adds r2, r2, #1 | r2=0x100（读分区映像头长度）
F+d9732: 719b     | ldr r3, [sp, #0x1c4] | r3=[sp+0x1c4] 句柄
F+d9734: 0121     | movs r1, #1 | r1=1
F+d9736: 1aa8     | add r0, sp, #0x68 | r0=sp+0x68（分区头缓冲）
F+d9738: 7cf1efff | bl #0x25671a | BL 25671a(sp+0x68,1,0x100,handle)
F+d973c: ff38     | subs r0, #0xff | r0 -= 0xff
F+d973e: 401e     | subs r0, r0, #1 | r0 -= 1 → 读长 - 0x100
F+d9740: 03d0     | beq #0xd974a | 读长==0x100 → 继续
F+d9742: 0826     | movs r6, #8 | r6=8
F+d9744: f643     | mvns r6, r6 | r6=~8=-9
F+d9746: 00f04afb | bl #0xd9dde | bl d9dde 返回 -9
F+d974a: 6b98     | ldr r0, [sp, #0x1ac] | r0=总头缓冲
F+d974c: 2018     | adds r0, r4, r0 | r0 += i*4
F+d974e: 8208     | lsrs r2, r0, #2 | 无对齐 u32 读⑤：r2=r0>>2<<2
F+d9750: 8307     | lsls r3, r0, #0x1e | r3=r0<<0x1e
F+d9752: 9200     | lsls r2, r2, #2 | r2=r2<<2
F+d9754: db0e     | lsrs r3, r3, #0x1b | r3=r3>>0x1b → shift
F+d9756: 44ca     | ldm r2, {r2, r6} | ldm r2,{r2,r6}（r6 为 word1 中间量）
F+d9758: 5ca8     | add r0, sp, #0x170 | r0=sp+0x170
F+d975a: da40     | lsrs r2, r3 | r2=word0>>shift
F+d975c: 5b42     | rsbs r3, r3, #0 | r3=32-shift
F+d975e: 2033     | adds r3, #0x20 | r3 += 0x20
F+d9760: 0459     | ldr r4, [r0, r4] | r4=D[i]=[sp+0x170+i*4]
F+d9762: 9e40     | lsls r6, r3 | r6=word1<<(32-shift)
F+d9764: 719b     | ldr r3, [sp, #0x1c4] | r3=[sp+0x1c4] 句柄
F+d9766: 1643     | orrs r6, r2 | r6 |= r2 → A[i]={*(u32*)(总头+i*4)}
F+d9768: 002b     | cmp r3, #0 | cmp r3,#0（句柄判0）
F+d976a: 0bd1     | bne #0xd9784 | 句柄非0 → 跳 d9784（长度检查）
F+d976c: 5649     | ldr r1, [pc, #0x158] | r1=0xc0555a68（致命错误格式VA）
F+d976e: 5748     | ldr r0, [pc, #0x15c] | r0=0xc012a77c
F+d9770: 5922     | movs r2, #0x59 | r2=0x59（十进制89，错误代码/行号）
F+d9772: 71f115ff | bl #0x24b5a0 | 打印 0x59 致命错误
F+d9776: 71f1c7fe | bl #0x24b508 | bl 24b508
F+d977a: 73f139fe | bl #0x24d3f0 | bl 24d3f0
F+d977e: 0020     | movs r0, #0 | r0=0
F+d9780: 71f15aee | blx #0x24b438 | blx 24b438（致命中止路径）
F+d9784: ff20     | movs r0, #0xff | r0=0xff
F+d9786: 401c     | adds r0, r0, #1 | r0 += 1 → 0x100
F+d9788: 8442     | cmp r4, r0 | cmp r4,r0 → D[i] 与 0x100 比较
F+d978a: 0bd8     | bhi #0xd97a4 | D[i]>0x100(=≥257) → 跳 d97a4
F+d978c: 4e49     | ldr r1, [pc, #0x138] | r1=0xc0555a68
F+d978e: 4f48     | ldr r0, [pc, #0x13c] | r0=0xc012a77c
F+d9790: 5a22     | movs r2, #0x5a | r2=0x5a（十进制90）
F+d9792: 71f105ff | bl #0x24b5a0 | 打印 0x5a 致命错误
F+d9796: 71f1b7fe | bl #0x24b508 | bl 24b508
F+d979a: 73f129fe | bl #0x24d3f0 | bl 24d3f0
F+d979e: 0020     | movs r0, #0 | r0=0
F+d97a0: 71f14aee | blx #0x24b438 | blx 24b438（致命中止路径）
F+d97a4: 1d98     | ldr r0, [sp, #0x74] | r0=[sp+0x74]（分区头 +0x0c）
F+d97a6: ff3c     | subs r4, #0xff | r4 -= 0xff
F+d97a8: 641e     | subs r4, r4, #1 | r4 -= 1 → D[i]-0x100
F+d97aa: a042     | cmp r0, r4 | cmp r0,r4
F+d97ac: 02d0     | beq #0xd97b4 | 分区头+0x0c == D[i]-0x100 → 继续
F+d97ae: 0126     | movs r6, #1 | r6=1
F+d97b0: f643     | mvns r6, r6 | r6=~1=-2（错误码）
F+d97b2: abe0     | b #0xd990c | b d990c（CRC 失败汇总）
F+d97b4: 464a     | ldr r2, [pc, #0x118] | r2=0xa324eb90（分区头 +0x18 魔数）
F+d97b6: 2099     | ldr r1, [sp, #0x80] | r1=[sp+0x80]（分区头 +0x18）
F+d97b8: 9142     | cmp r1, r2 | cmp r1,r2
F+d97ba: 01d0     | beq #0xd97c0 | 魔数匹配 → 继续
F+d97bc: d617     | asrs r6, r2, #0x1f | r6=0xa324eb90>>31=-1（错误码）
F+d97be: a5e0     | b #0xd990c | b d990c
F+d97c0: 1b99     | ldr r1, [sp, #0x6c] | r1=[sp+0x6c]（分区头 +0x04）
F+d97c2: 0029     | cmp r1, #0 | cmp r1,#0
F+d97c4: 01d1     | bne #0xd97ca | 非0 → 继续
F+d97c6: 0e1f     | subs r6, r1, #4 | r6=0-4=-4（错误码）
F+d97c8: a0e0     | b #0xd990c | b d990c
F+d97ca: 1c99     | ldr r1, [sp, #0x70] | r1=[sp+0x70]（分区头 +0x08）
F+d97cc: 0029     | cmp r1, #0 | cmp r1,#0
F+d97ce: 02d1     | bne #0xd97d6 | 非0 → 继续
F+d97d0: 4e1f     | subs r6, r1, #5 | r6=0-5=-5（错误码）
F+d97d2: 9be0     | b #0xd990c | b d990c
F+d97d4: aae0     | b #0xd992c | b d992c（D[i]==0 跳过该项，i++）
F+d97d6: f11d     | adds r1, r6, #7 | r1=r6+7 = A[i]+7
F+d97d8: 0246     | mov r2, r0 | r2=r0 = 分区头+0x0c = D[i]-0x100（CRC 长度）
F+d97da: 7198     | ldr r0, [sp, #0x1c4] | r0=[sp+0x1c4] 句柄
F+d97dc: f931     | adds r1, #0xf9 | r1 += 0xf9 → A[i]+0x100（CRC 起始偏移）
F+d97de: 62f044fb | bl #0x13be6a | BL 13be6a(handle, A[i]+0x100, D[i]-0x100) 计算 CRC
F+d97e2: 1a99     | ldr r1, [sp, #0x68] | r1=[sp+0x68]（分区头 +0x00 期望 CRC）
F+d97e4: 8142     | cmp r1, r0 | cmp r1,r0（期望 vs 计算）
F+d97e6: 07d0     | beq #0xd97f8 | 相等 → CRC 通过
F+d97e8: 0a46     | mov r2, r1 | r2=r1（期望 CRC）
F+d97ea: 0146     | mov r1, r0 | r1=r0（计算 CRC）
F+d97ec: 39a0     | adr r0, #0xe4 | r0="verifying image crc ... 0x%x != 0x%x failed!"
F+d97ee: 71f1d7fe | bl #0x24b5a0 | 打印 CRC 不匹配
F+d97f2: 0226     | movs r6, #2 | r6=2
F+d97f4: f643     | mvns r6, r6 | r6=~2=-3（错误码）
F+d97f6: 89e0     | b #0xd990c | b d990c
F+d97f8: 84e0     | b #0xd9904 | b d9904（单项 CRC 通过）
```

#### 块 J｜`F+d97fa..d9903` — 字面量池与字符串（数据区，逐字节列出）

```text
F+d97fa: 0000                     | .align                                           | 2B 对齐填充（池首字对齐于 d97fc）
F+d97fc: 5822dbc0                 | .word 0xc0db2258                                 | 常量 0xc0db2258：20 字类型表 T[i] VA（d94b2/d9576/d9630）
F+d9800: f025dbc0                 | .word 0xc0db25f0                                 | 常量 0xc0db25f0：日志缓冲 VA（d94f6）
F+d9804: 7025dbc0                 | .word 0xc0db2570                                 | 常量 0xc0db2570：%s 对象名 VA（d94fe/d9522/d96a2/d96c6/d9910）
F+d9808: 25733a2063616e27742072656164206669726d776172652066696c652100 | .ascii "%s: can't read firmware file!"           | 字符串（d9502 adr r1,#0x304）
F+d9826: 0000                     | .align                                           | 2B 对齐填充
F+d9828: 25733a206669726d776172652068656164657220697320696c6c6567616c2100 | .ascii "%s: firmware header is illegal!"         | 字符串（d9526 adr r1,#0x300）
F+d9848: bd9f2133                 | .word 0x33219fbd                                 | 魔数 0x33219fbd：总头 +0x100（d954c）
F+d984c: b023dbc0                 | .word 0xc0db23b0                                 | 常量 0xc0db23b0：20 项结构数组 VA（d9572/d95cc）
F+d9850: cc2ddbc0                 | .word 0xc0db2dcc                                 | 常量 0xc0db2dcc：函数指针槽 VA（d95fa）
F+d9854: 02020000                 | .word 0x00000202                                 | 常量 0x00000202：循环 #3 门控掩码（d9622）
F+d9858: 9824dbc0                 | .word 0xc0db2498                                 | 常量 0xc0db2498：20 项结构数组 VA（d962a）
F+d985c: 25733a206e6f20706172746974696f6e20696e666f20696e206669726d776172652100 | .ascii "%s: no partition info in firmware!"      | 字符串（d96a6 adr r1,#0x1b4）
F+d987f: 00                       | .align                                           | 1B 对齐填充
F+d9880: 25733a207061796c6f6164206c656e206572726f722100 | .ascii "%s: payload len error!"                  | 字符串（d96ca adr r1,#0x1b4）
F+d9897: 00                       | .align                                           | 1B 对齐填充
F+d9898: 5374617274206669726d776172652043524320636865636b2e2e2e0d0a00 | .align                                           | 字符串（d96e4 adr r0,#0x1b0）
F+d98b6: 0000                     | .align                                           | 2B 对齐填充
F+d98b8: 78005cc0                 | .word 0xc05c0078                                 | 常量 0xc05c0078：分区名表 VA（d96f8）
F+d98bc: 636865636b2025732000     | .ascii "check %s "                               | 字符串（d96fc adr r0,#0x1bc）
F+d98c6: 0000                     | .align                                           | 2B 对齐填充
F+d98c8: 685a55c0                 | .word 0xc0555a68                                 | 常量 0xc0555a68：致命错误格式 VA（d976c/d978c）
F+d98cc: 7ca712c0                 | .word 0xc012a77c                                 | 常量 0xc012a77c：致命错误格式 VA（d976e/d978e）
F+d98d0: 90eb24a3                 | .word 0xa324eb90                                 | 魔数 0xa324eb90：分区映像头 +0x18（d97b4）
F+d98d4: 766572696679696e6720696d61676520637263202e2e2e203078257820213d2030782578206661696c65642100 | .ascii "verifying image crc ... 0x%x != 0x%x failed!" | 字符串（d97ec adr r0,#0xe4）
F+d9901: 000000                   | .align                                           | 3B 对齐填充
```

#### 块 K｜`F+d9904..d9933` — CRC 失败汇总与循环收敛

```text
F+d9904: f3a0     | adr r0, #0x3cc | r0="verifying image crc ... done"
F+d9906: 71f14bfe | bl #0x24b5a0 | 打印单项 CRC 通过
F+d990a: 3e46     | mov r6, r7 | r6=r7=0（成功码）
F+d990c: 002e     | cmp r6, #0 | cmp r6,#0
F+d990e: 0dda     | bge #0xd992c | r6>=0 → 下一分区
F+d9910: f84a     | ldr r2, [pc, #0x3e0] | r2=0xc0db2570（%s 对象名VA）
F+d9912: 7098     | ldr r0, [sp, #0x1c0] | r0=日志缓冲VA
F+d9914: f8a1     | adr r1, #0x3e0 | r1="%s: CRC check failed!"
F+d9916: 7cf117f9 | bl #0x255b48 | sprintf 格式化 CRC 失败
F+d991a: fd49     | ldr r1, [pc, #0x3f4] | r1=0xc05c00dc（错误串表基址VA）
F+d991c: b000     | lsls r0, r6, #2 | r0=r6<<2（-r6*4）
F+d991e: 081a     | subs r0, r1, r0 | r0=0xc05c00dc - r6*4（索引错误串）
F+d9920: 0168     | ldr r1, [r0] | r1=[错误串表 - r6*4]
F+d9922: fc48     | ldr r0, [pc, #0x3f0] | r0=0xc012a44c（错误打印格式VA）
F+d9924: 71f13cfe | bl #0x24b5a0 | 打印具体 CRC 失败原因
F+d9928: 00f059fa | bl #0xd9dde | bl d9dde 公共收尾并返回 r6
F+d992c: 6d1c     | adds r5, r5, #1 | i++
F+d992e: 0f2d     | cmp r5, #0xf | cmp i,#0xf
F+d9930: 00da     | bge #0xd9934 | i>=15 → 退出 CRC 循环
F+d9932: dce6     | b #0xd96ee | b d96ee 继续下一项
```

#### 块 L｜`F+d9934..d99eb` — 首分区烧录：清标记 / fail-safe / 前置门 / d8934(0,...)

```text
F+d9934: 42f0a6f8 | bl #0x11ba84 | bl 11ba84（无明确实参装配，意图未证）
F+d9938: f74d     | ldr r5, [pc, #0x3dc] | r5=0xc0db256c（20项烧录状态数组VA）
F+d993a: 0020     | movs r0, #0 | j=0
F+d993c: 8100     | lsls r1, r0, #2 | idx=j*5*4（stride 20=0x14）
F+d993e: 0918     | adds r1, r1, r0 | idx += j
F+d9940: 401c     | adds r0, r0, #1 | j++
F+d9942: 8900     | lsls r1, r1, #2 | idx <<= 2
F+d9944: 4919     | adds r1, r1, r5 | idx += r5
F+d9946: ff31     | adds r1, #0xff | idx += 0xff
F+d9948: 491c     | adds r1, r1, #1 | idx += 1 → 0xc0db256c+j*0x14+0x100
F+d994a: 0f28     | cmp r0, #0xf | cmp j,#0xf
F+d994c: 4f60     | str r7, [r1, #4] | [0xc0db256c+j*20+0x104]=0（清激活标记）
F+d994e: f5db     | blt #0xd993c | j<15 继续
F+d9950: 5c98     | ldr r0, [sp, #0x170] | r0=D[0]
F+d9952: 0028     | cmp r0, #0 | cmp D[0],#0
F+d9954: 4ad0     | beq #0xd99ec | D[0]==0 → 跳过首分区烧录
F+d9956: 7398     | ldr r0, [sp, #0x1cc] | r0=[sp+0x1cc] 入口r2
F+d9958: c006     | lsls r0, r0, #0x1b | r0 <<= 0x1b（bit31 → bit26）
F+d995a: 05d5     | bpl #0xd9968 | bpl d9968（bit31==0 正常烧录）
F+d995c: ef48     | ldr r0, [pc, #0x3bc] | r0=0xc05c0078（分区名表VA）
F+d995e: 0168     | ldr r1, [r0] | r1=name[0]
F+d9960: efa0     | adr r0, #0x3bc | r0="Fail-safe: Skip %s partition!\n"
F+d9962: 71f11dfe | bl #0x24b5a0 | 打印 fail-safe 跳过首分区
F+d9966: 41e0     | b #0xd99ec | b d99ec 跳到分区循环
F+d9968: 76f15ffd | bl #0x25042a | BL 25042a（前置门）
F+d996c: f449     | ldr r1, [pc, #0x3d0] | r1=0x307 掩码
F+d996e: 0842     | tst r0, r1 | tst r0,#0x307
F+d9970: 05d1     | bne #0xd997e | &0x307!=0 → 允许烧录
F+d9972: 4006     | lsls r0, r0, #0x19 | r0 <<= 0x19（原 bit6 → bit31）
F+d9974: 03d4     | bmi #0xd997e | bit6=1 → 允许烧录
F+d9976: f348     | ldr r0, [pc, #0x3cc] | r0=0xc0db2258（类型表VA）
F+d9978: 0068     | ldr r0, [r0] | r0=T[0]
F+d997a: 0128     | cmp r0, #1 | cmp T[0],#1
F+d997c: 2ed1     | bne #0xd99dc | T[0]!=1 → r6=-1（不调 d8934）
F+d997e: 7398     | ldr r0, [sp, #0x1cc] | r0=[sp+0x1cc]、r1=[sp+0x1e8]、r2=[sp+0x1ec]
F+d9980: 7a99     | ldr r1, [sp, #0x1e8] | r1=[sp+0x1e8]
F+d9982: 7b9a     | ldr r2, [sp, #0x1ec] | r2=[sp+0x1ec]
F+d9984: 6b46     | mov r3, sp | r3=sp
F+d9986: 07c3     | stm r3!, {r0, r1, r2} | stm r3!,{r0,r1,r2} 写 [sp]/[sp+4]/[sp+8]（后续未见读取，死存）
F+d9988: 6b99     | ldr r1, [sp, #0x1ac] | r1=[sp+0x1ac] 总头缓冲
F+d998a: 5c98     | ldr r0, [sp, #0x170] | r0=D[0]
F+d998c: 0b46     | mov r3, r1 | r3=总头缓冲
F+d998e: 9908     | lsrs r1, r3, #2 | 无对齐 u32 读⑥：r1=r3>>2<<2
F+d9990: 9b07     | lsls r3, r3, #0x1e | r3=r3<<0x1e
F+d9992: 8900     | lsls r1, r1, #2 | r1=r1<<2
F+d9994: db0e     | lsrs r3, r3, #0x1b | r3=r3>>0x1b → shift
F+d9996: 06c9     | ldm r1, {r1, r2} | ldm r1,{r1,r2}
F+d9998: d940     | lsrs r1, r3 | r1=word0>>shift
F+d999a: 5b42     | rsbs r3, r3, #0 | r3=32-shift
F+d999c: 2033     | adds r3, #0x20 | r3 += 0x20
F+d999e: 9a40     | lsls r2, r3 | r2=word1<<(32-shift)
F+d99a0: 1143     | orrs r1, r2 | r1 |= r2 → A[0]=*(u32*)(总头+0x00)
F+d99a2: 0a46     | mov r2, r1 | r2=A[0]
F+d99a4: 0346     | mov r3, r0 | r3=D[0]
F+d99a6: 7199     | ldr r1, [sp, #0x1c4] | r1=[sp+0x1c4] 句柄
F+d99a8: 0020     | movs r0, #0 | r0=0（分区号0）
F+d99aa: fef7c3ff | bl #0xd8934 | BL d8934(0, handle, A[0], D[0]) 烧录首分区
F+d99ae: 061e     | subs r6, r0, #0 | r6=d8934 返回
F+d99b0: 03da     | bge #0xd99ba | r6>=0 → 进度回调
F+d99b2: 6c99     | ldr r1, [sp, #0x1b0] | [sp+0x1b0] |= 1（错误位图 bit0）
F+d99b4: 0120     | movs r0, #1 | r0=1
F+d99b6: 0143     | orrs r1, r0 | r1 |= 1
F+d99b8: 6c91     | str r1, [sp, #0x1b0] | [sp+0x1b0]=r1
F+d99ba: 749a     | ldr r2, [sp, #0x1d0] | r2=[sp+0x1d0] 回调
F+d99bc: 002a     | cmp r2, #0 | cmp r2,#0
F+d99be: 05d0     | beq #0xd99cc | 空回调跳过
F+d99c0: 6d98     | ldr r0, [sp, #0x1b4] | r0=[sp+0x1b4]
F+d99c2: 749a     | ldr r2, [sp, #0x1d0] | r2=回调
F+d99c4: 411e     | subs r1, r0, #1 | r1=[sp+0x1b4]-1
F+d99c6: 6d91     | str r1, [sp, #0x1b4] | [sp+0x1b4]=r1
F+d99c8: 7b99     | ldr r1, [sp, #0x1ec] | r1=[sp+0x1ec]
F+d99ca: 9047     | blx r2 | blx r2 进度回调(有效项数-1, 第6参)
F+d99cc: 002e     | cmp r6, #0 | cmp r6,#0
F+d99ce: 08d0     | beq #0xd99e2 | r6==0 → 成功串
F+d99d0: cf49     | ldr r1, [pc, #0x33c] | r1=0xc05c00dc（错误串表基址VA）
F+d99d2: b000     | lsls r0, r6, #2 | r0=r6<<2
F+d99d4: 081a     | subs r0, r1, r0 | r0=0xc05c00dc-r6*4
F+d99d6: 0168     | ldr r1, [r0] | r1=[错误串表-r6*4]
F+d99d8: ce48     | ldr r0, [pc, #0x338] | r0=0xc012a44c
F+d99da: 05e0     | b #0xd99e8 | b d99e8 打印错误串
F+d99dc: 0026     | movs r6, #0 | r6=0
F+d99de: f643     | mvns r6, r6 | r6=~0=-1（前置门失败码）
F+d99e0: e7e7     | b #0xd99b2 | b d99b2 置错误位图 bit0 并打印
F+d99e2: cb49     | ldr r1, [pc, #0x32c] | r1=[0xc05c00dc]（错误串表首项）
F+d99e4: d848     | ldr r0, [pc, #0x360] | r0=0xc012a460（成功格式VA）
F+d99e6: 0968     | ldr r1, [r1] | r1=[r1]
F+d99e8: 71f1dafd | bl #0x24b5a0 | 打印首分区烧录结果
```

#### 块 M｜`F+d99ec..d9b37` — 分区循环 r4=2..14：fail-safe / d8934(r4,...) / 失败重试

```text
F+d99ec: 0224     | movs r4, #2 | r4=2（分区循环起点）
F+d99ee: a500     | lsls r5, r4, #2 | r5=r4*4
F+d99f0: 5ca8     | add r0, sp, #0x170 | r0=sp+0x170
F+d99f2: 4059     | ldr r0, [r0, r5] | r0=D[r4]
F+d99f4: 0028     | cmp r0, #0 | cmp D[r4],#0
F+d99f6: 79d0     | beq #0xd9aec | D[r4]==0 → 下一项
F+d99f8: 022c     | cmp r4, #2 | cmp r4,#2
F+d99fa: 01d0     | beq #0xd9a00 | r4==2 → 检 fail-safe
F+d99fc: 042c     | cmp r4, #4 | cmp r4,#4
F+d99fe: 08d1     | bne #0xd9a12 | r4==4 → 检 fail-safe
F+d9a00: 7398     | ldr r0, [sp, #0x1cc] | r0=[sp+0x1cc] 入口r2
F+d9a02: c006     | lsls r0, r0, #0x1b | r0 <<= 0x1b（bit31 → bit26）
F+d9a04: 05d5     | bpl #0xd9a12 | bit31==0 → 不跳过
F+d9a06: c548     | ldr r0, [pc, #0x314] | r0=0xc05c0078（名表VA）
F+d9a08: 4159     | ldr r1, [r0, r5] | r1=name[r4]
F+d9a0a: c5a0     | adr r0, #0x314 | r0="Fail-safe: Skip %s partition!\n"
F+d9a0c: 71f1c8fd | bl #0x24b5a0 | 打印 fail-safe 跳过 r4∈{2,4}
F+d9a10: 8ee0     | b #0xd9b30 | b d9b30 下一分区
F+d9a12: 072c     | cmp r4, #7 | cmp r4,#7
F+d9a14: 08d1     | bne #0xd9a28 | r4!=7 → 正常烧录
F+d9a16: 7398     | ldr r0, [sp, #0x1cc] | r0=[sp+0x1cc] 入口r2
F+d9a18: c006     | lsls r0, r0, #0x1b | r0 <<= 0x1b
F+d9a1a: 05d5     | bpl #0xd9a28 | bit31==0 → 不跳过
F+d9a1c: bf48     | ldr r0, [pc, #0x2fc] | r0=0xc05c0078
F+d9a1e: c169     | ldr r1, [r0, #0x1c] | r1=name[7]（+0x1c）
F+d9a20: bfa0     | adr r0, #0x2fc | r0="Fail-safe: Skip %s partition!\n"
F+d9a22: 71f1bdfd | bl #0x24b5a0 | 打印 fail-safe 跳过 r4==7
F+d9a26: 83e0     | b #0xd9b30 | b d9b30 下一分区
F+d9a28: a100     | lsls r1, r4, #2 | r1=r4*4
F+d9a2a: bb4a     | ldr r2, [pc, #0x2ec] | r2=0xc0db256c（状态数组VA）
F+d9a2c: 0919     | adds r1, r1, r4 | r1 += r4
F+d9a2e: 0120     | movs r0, #1 | r0=1
F+d9a30: 8900     | lsls r1, r1, #2 | r1 <<= 2 → r4*20
F+d9a32: 8e18     | adds r6, r1, r2 | r6=0xc0db256c+r4*20
F+d9a34: f71d     | adds r7, r6, #7 | r7=r6+7
F+d9a36: f937     | adds r7, #0xf9 | r7 += 0xf9 → r6+0x100
F+d9a38: 8022     | movs r2, #0x80 | r2=0x80（清 0x80 字节）
F+d9a3a: 7860     | str r0, [r7, #4] | [r7+4]=1（激活标记）
F+d9a3c: 801e     | subs r0, r0, #2 | r0=1-2=-1
F+d9a3e: b860     | str r0, [r7, #8] | [r7+8]=-1（初始失败状态）
F+d9a40: 7098     | ldr r0, [sp, #0x1c0] | r0=[sp+0x1c0] 日志缓冲VA
F+d9a42: 0021     | movs r1, #0 | r1=0（memset 值）
F+d9a44: 71f13ceb | blx #0x24b0c0 | blx 24b0c0 清日志缓冲 0x80 字节
F+d9a48: 3a46     | mov r2, r7 | r2=r7+0x10
F+d9a4a: 1032     | adds r2, #0x10 | r0=日志缓冲VA
F+d9a4c: 7098     | ldr r0, [sp, #0x1c0] | [sp+0x1b8]=r7+0x10（分区状态串指针）
F+d9a4e: bfa1     | adr r1, #0x2fc | r1="%s: power failure!"
F+d9a50: 6e92     | str r2, [sp, #0x1b8] | sprintf 格式化分区状态说明
F+d9a52: 7cf179f8 | bl #0x255b48 | r0=[sp+0x16c]
F+d9a56: 5b98     | ldr r0, [sp, #0x16c] | BL d80f4（ptb/meta 准备，内部未证）
F+d9a58: fef74cfb | bl #0xd80f4 | bl #0xd80f4
F+d9a5c: 5a98     | ldr r0, [sp, #0x168] | r0=[sp+0x168]
F+d9a5e: fef767fa | bl #0xd7f30 | BL d7f30
F+d9a62: 5b98     | ldr r0, [sp, #0x16c] | r0=[sp+0x16c]
F+d9a64: fef7a4f9 | bl #0xd7db0 | BL d7db0
F+d9a68: 5a98     | ldr r0, [sp, #0x168] | r0=[sp+0x168]
F+d9a6a: fef7d3f8 | bl #0xd7c14 | BL d7c14
F+d9a6e: fef747f8 | bl #0xd7b00 | BL d7b00
F+d9a72: 7398     | ldr r0, [sp, #0x1cc] | r0=[sp+0x1cc]、r1=[sp+0x1e8]、r2=[sp+0x1ec]
F+d9a74: 7a99     | ldr r1, [sp, #0x1e8] | r1=[sp+0x1e8]
F+d9a76: 7b9a     | ldr r2, [sp, #0x1ec] | r2=[sp+0x1ec]
F+d9a78: 6b46     | mov r3, sp | r3=sp
F+d9a7a: 07c3     | stm r3!, {r0, r1, r2} | stm r3!,{r0,r1,r2} 死存
F+d9a7c: 5ca8     | add r0, sp, #0x170 | r0=sp+0x170
F+d9a7e: 6b99     | ldr r1, [sp, #0x1ac] | r1=[sp+0x1ac] 总头缓冲
F+d9a80: 4059     | ldr r0, [r0, r5] | r0=D[r4]
F+d9a82: 6918     | adds r1, r5, r1 | r1=总头+r4*4
F+d9a84: 0b46     | mov r3, r1 | r3=A[r4] 地址
F+d9a86: 9908     | lsrs r1, r3, #2 | 无对齐 u32 读⑦：r1=r3>>2<<2
F+d9a88: 9b07     | lsls r3, r3, #0x1e | r3=r3<<0x1e
F+d9a8a: 8900     | lsls r1, r1, #2 | r1=r1<<2
F+d9a8c: db0e     | lsrs r3, r3, #0x1b | r3=r3>>0x1b → shift
F+d9a8e: 06c9     | ldm r1, {r1, r2} | ldm r1,{r1,r2}
F+d9a90: d940     | lsrs r1, r3 | r1=word0>>shift
F+d9a92: 5b42     | rsbs r3, r3, #0 | r3=32-shift
F+d9a94: 2033     | adds r3, #0x20 | r3 += 0x20
F+d9a96: 9a40     | lsls r2, r3 | r2=word1<<(32-shift)
F+d9a98: 1143     | orrs r1, r2 | r1 |= r2 → A[r4]=*(u32*)(总头+r4*4)
F+d9a9a: 0a46     | mov r2, r1 | r2=A[r4]
F+d9a9c: 0346     | mov r3, r0 | r3=D[r4]
F+d9a9e: 7199     | ldr r1, [sp, #0x1c4] | r1=[sp+0x1c4] 句柄
F+d9aa0: 2046     | mov r0, r4 | r0=r4（分区号）
F+d9aa2: fef747ff | bl #0xd8934 | BL d8934(r4, handle, A[r4], D[r4]) 烧录分区
F+d9aa6: 061e     | subs r6, r0, #0 | r6=d8934 返回
F+d9aa8: 27da     | bge #0xd9afa | r6>=0 → 成功路径 d9afa
F+d9aaa: 6c99     | ldr r1, [sp, #0x1b0] | r1=[sp+0x1b0] 错误位图
F+d9aac: 0120     | movs r0, #1 | r0=1
F+d9aae: a040     | lsls r0, r4 | r0=1<<r4
F+d9ab0: 0143     | orrs r1, r0 | r1 |= (1<<r4)
F+d9ab2: 5b98     | ldr r0, [sp, #0x16c] | r0=[sp+0x16c]
F+d9ab4: 6c91     | str r1, [sp, #0x1b0] | [sp+0x1b0]=r1（置位本分区失败）
F+d9ab6: fef71dfb | bl #0xd80f4 | BL d80f4([sp+0x16c]) 重初始化
F+d9aba: 5a98     | ldr r0, [sp, #0x168] | r0=[sp+0x168]
F+d9abc: fef738fa | bl #0xd7f30 | BL d7f30([sp+0x168]) 重初始化
F+d9ac0: be60     | str r6, [r7, #8] | [r7+8]=r6（写负返回到状态数组 +0x108）
F+d9ac2: f868     | ldr r0, [r7, #0xc] | r0=[r7+0xc]（尝试计数）
F+d9ac4: 8022     | movs r2, #0x80 | r2=0x80
F+d9ac6: 401c     | adds r0, r0, #1 | r0 += 1
F+d9ac8: f860     | str r0, [r7, #0xc] | [r7+0xc]=r0（重试计数+1）
F+d9aca: 7098     | ldr r0, [sp, #0x1c0] | r0=日志缓冲VA
F+d9acc: 0021     | movs r1, #0 | r1=0
F+d9ace: 71f1f8ea | blx #0x24b0c0 | blx 24b0c0 清日志缓冲
F+d9ad2: 8f49     | ldr r1, [pc, #0x23c] | r1=0xc05c00dc（错误串表VA）
F+d9ad4: b000     | lsls r0, r6, #2 | r0=r6<<2
F+d9ad6: 6e9a     | ldr r2, [sp, #0x1b8] | r2=[sp+0x1b8]（分区状态串）
F+d9ad8: 081a     | subs r0, r1, r0 | r0=0xc05c00dc-r6*4
F+d9ada: a1a1     | adr r1, #0x284 | r1="%s: %s"
F+d9adc: 0368     | ldr r3, [r0] | r3=[错误串表-r6*4]
F+d9ade: 7098     | ldr r0, [sp, #0x1c0] | r0=日志缓冲VA
F+d9ae0: 7cf132f8 | bl #0x255b48 | sprintf("<分区状态>: <错误串>")
F+d9ae4: 5b98     | ldr r0, [sp, #0x16c] | r0=[sp+0x16c]
F+d9ae6: fef763f9 | bl #0xd7db0 | BL d7db0
F+d9aea: 00e0     | b #0xd9aee | b d9aee
F+d9aec: 20e0     | b #0xd9b30 | b d9b30（D[r4]==0 跳过）
F+d9aee: 5a98     | ldr r0, [sp, #0x168] | r0=[sp+0x168]
F+d9af0: fef790f8 | bl #0xd7c14 | BL d7c14
F+d9af4: fef704f8 | bl #0xd7b00 | BL d7b00
F+d9af8: 0fe0     | b #0xd9b1a | b d9b1a（打印错误串，不中止）
F+d9afa: 749a     | ldr r2, [sp, #0x1d0] | r2=[sp+0x1d0] 回调
F+d9afc: 002a     | cmp r2, #0 | cmp r2,#0
F+d9afe: 05d0     | beq #0xd9b0c | 空回调跳过
F+d9b00: 6d98     | ldr r0, [sp, #0x1b4] | r0=[sp+0x1b4]
F+d9b02: 749a     | ldr r2, [sp, #0x1d0] | r2=回调
F+d9b04: 411e     | subs r1, r0, #1 | r1=[sp+0x1b4]-1
F+d9b06: 6d91     | str r1, [sp, #0x1b4] | [sp+0x1b4]=r1
F+d9b08: 7b99     | ldr r1, [sp, #0x1ec] | r1=[sp+0x1ec]
F+d9b0a: 9047     | blx r2 | blx r2 进度回调
F+d9b0c: 0020     | movs r0, #0 | r0=0
F+d9b0e: f860     | str r0, [r7, #0xc] | [r7+0xc]=0（清重试计数）
F+d9b10: be60     | str r6, [r7, #8] | [r7+8]=r6（写 d8934 返回，通常0）
F+d9b12: fdf7f5ff | bl #0xd7b00 | BL d7b00
F+d9b16: 002e     | cmp r6, #0 | cmp r6,#0
F+d9b18: 05d0     | beq #0xd9b26 | r6==0 → 成功串
F+d9b1a: 7d49     | ldr r1, [pc, #0x1f4] | r1=0xc05c00dc
F+d9b1c: b000     | lsls r0, r6, #2 | r0=r6<<2
F+d9b1e: 081a     | subs r0, r1, r0 | r0=0xc05c00dc-r6*4
F+d9b20: 0168     | ldr r1, [r0] | r1=[错误串表-r6*4]
F+d9b22: 7c48     | ldr r0, [pc, #0x1f0] | r0=0xc012a44c
F+d9b24: 02e0     | b #0xd9b2c | b d9b2c 打印错误
F+d9b26: 7a49     | ldr r1, [pc, #0x1e8] | r1=[0xc05c00dc]（错误串表首项）
F+d9b28: 8748     | ldr r0, [pc, #0x21c] | r0=0xc012a460（成功格式VA）
F+d9b2a: 0968     | ldr r1, [r1] | r1=[r1]
F+d9b2c: 71f138fd | bl #0x24b5a0 | 打印本分区烧录结果
F+d9b30: 641c     | adds r4, r4, #1 | r4++
F+d9b32: 0f2c     | cmp r4, #0xf | cmp r4,#0xf
F+d9b34: 00da     | bge #0xd9b38 | r4>=15 → 完成/回退判定
F+d9b36: 5ae7     | b #0xd99ee | b d99ee 继续分区循环
```

#### 块 N｜`F+d9b38..d9c1d` — 完成分支：成功串 / ptb-meta 复位 / cmdline 恢复

```text
F+d9b38: 774c     | ldr r4, [pc, #0x1dc] | r4=0xc0db256c（状态数组VA）
F+d9b3a: 0020     | movs r0, #0 | j=0
F+d9b3c: 0027     | movs r7, #0 | r7=0
F+d9b3e: 8100     | lsls r1, r0, #2 | idx=j*5*4
F+d9b40: 0918     | adds r1, r1, r0 | idx += j
F+d9b42: 8900     | lsls r1, r1, #2 | idx <<= 2
F+d9b44: 0919     | adds r1, r1, r4 | idx += r4
F+d9b46: ff31     | adds r1, #0xff | idx += 0xff
F+d9b48: 491c     | adds r1, r1, #1 | idx += 1 → 0xc0db256c+j*20+0x100
F+d9b4a: 4d68     | ldr r5, [r1, #4] | r5=[idx+4]（激活标记）
F+d9b4c: 002d     | cmp r5, #0 | cmp r5,#0
F+d9b4e: 01d1     | bne #0xd9b54 | 激活标记非0 保留状态
F+d9b50: 8f60     | str r7, [r1, #8] | [idx+8]=0（清状态）
F+d9b52: cf60     | str r7, [r1, #0xc] | [idx+0xc]=0（清计数）
F+d9b54: 401c     | adds r0, r0, #1 | j++
F+d9b56: 1428     | cmp r0, #0x14 | cmp j,#0x14
F+d9b58: f1db     | blt #0xd9b3e | j<20 继续
F+d9b5a: 6c99     | ldr r1, [sp, #0x1b0] | r1=[sp+0x1b0]（错误位图）
F+d9b5c: 0029     | cmp r1, #0 | cmp r1,#0
F+d9b5e: 5ed1     | bne #0xd9c1e | 位图非0 → d9c1e 回退分支；为0 → 成功分支
F+d9b60: 7098     | ldr r0, [sp, #0x1c0] | r0=日志缓冲VA
F+d9b62: 8022     | movs r2, #0x80 | r2=0x80
F+d9b64: 71f1acea | blx #0x24b0c0 | blx 24b0c0 清日志缓冲
F+d9b68: 7098     | ldr r0, [sp, #0x1c0] | r0=日志缓冲VA
F+d9b6a: 221d     | adds r2, r4, #4 | r2=r4+4（0xc0db256c+4，运行期VA）
F+d9b6c: 2546     | mov r5, r4 | r5=r4
F+d9b6e: 7ea1     | adr r1, #0x1f8 | r1="%s: programmed success!"
F+d9b70: 7bf1eaff | bl #0x255b48 | sprintf 格式化总成功消息
F+d9b74: 0121     | movs r1, #1 | r1=1<<12=0x1000
F+d9b76: 04aa     | add r2, sp, #0x10 | r2=sp+0x10
F+d9b78: 0903     | lsls r1, r1, #0xc | r1=r1<<12
F+d9b7a: 0120     | movs r0, #1 | r0=1
F+d9b7c: 73f164fc | bl #0x24d448 | 分配 0x1000 → [sp+0x10]
F+d9b80: 0126     | movs r6, #1 | r6=1
F+d9b82: 03aa     | add r2, sp, #0xc | r2=sp+0xc
F+d9b84: f602     | lsls r6, r6, #0xb | r6=1<<11=0x800
F+d9b86: 0120     | movs r0, #1 | r0=1
F+d9b88: 3146     | mov r1, r6 | r1=0x800
F+d9b8a: 73f15dfc | bl #0x24d448 | 分配 0x800 → [sp+0xc]
F+d9b8e: 0498     | ldr r0, [sp, #0x10] | r0=[sp+0x10]
F+d9b90: fef7b0fa | bl #0xd80f4 | BL d80f4
F+d9b94: 0398     | ldr r0, [sp, #0xc] | r0=[sp+0xc]
F+d9b96: fef7cbf9 | bl #0xd7f30 | BL d7f30
F+d9b9a: 2f60     | str r7, [r5] | [0xc0db256c]=0（r7=0）
F+d9b9c: 0498     | ldr r0, [sp, #0x10] | r0=[sp+0x10]
F+d9b9e: fef707f9 | bl #0xd7db0 | BL d7db0
F+d9ba2: 0398     | ldr r0, [sp, #0xc] | r0=[sp+0xc]
F+d9ba4: fef736f8 | bl #0xd7c14 | BL d7c14
F+d9ba8: fdf7aaff | bl #0xd7b00 | BL d7b00
F+d9bac: 0499     | ldr r1, [sp, #0x10] | r1=[sp+0x10]
F+d9bae: 0120     | movs r0, #1 | r0=1
F+d9bb0: 73f122fd | bl #0x24d5f8 | 释放 [sp+0x10]
F+d9bb4: 0399     | ldr r1, [sp, #0xc] | r1=[sp+0xc]
F+d9bb6: 0120     | movs r0, #1 | r0=1
F+d9bb8: 73f11efd | bl #0x24d5f8 | 释放 [sp+0xc]
F+d9bbc: 7100     | lsls r1, r6, #1 | r1=0x800<<1=0x1000
F+d9bbe: 6b9d     | ldr r5, [sp, #0x1ac] | r5=[sp+0x1ac]（总头缓冲）
F+d9bc0: 0120     | movs r0, #1 | r0=1
F+d9bc2: 04aa     | add r2, sp, #0x10 | r2=sp+0x10
F+d9bc4: 73f140fc | bl #0x24d448 | 再次分配 0x1000 → [sp+0x10]
F+d9bc8: 0120     | movs r0, #1 | r0=1
F+d9bca: 03aa     | add r2, sp, #0xc | r2=sp+0xc
F+d9bcc: 3146     | mov r1, r6 | r1=0x800
F+d9bce: 73f13bfc | bl #0x24d448 | 再次分配 0x800 → [sp+0xc]
F+d9bd2: 0498     | ldr r0, [sp, #0x10] | r0=[sp+0x10]
F+d9bd4: fef78efa | bl #0xd80f4 | BL d80f4
F+d9bd8: 0398     | ldr r0, [sp, #0xc] | r0=[sp+0xc]
F+d9bda: fef7a9f9 | bl #0xd7f30 | BL d7f30
F+d9bde: 684a     | ldr r2, [pc, #0x1a0] | r2=0x3ff（长度常量）
F+d9be0: 1046     | mov r0, r2 | r0=0x3ff
F+d9be2: ff38     | subs r0, #0xff | r0 -= 0xff
F+d9be4: dc38     | subs r0, #0xdc | r0 -= 0xdc → 0x124
F+d9be6: 2918     | adds r1, r5, r0 | r1=总头+0x124（源）
F+d9be8: 0498     | ldr r0, [sp, #0x10] | r0=[sp+0x10]
F+d9bea: 1346     | mov r3, r2 | r3=0x3ff
F+d9bec: 5d3b     | subs r3, #0x5d | r3 -= 0x5d → 0x3a2
F+d9bee: c018     | adds r0, r0, r3 | r0=[sp+0x10]+0x3a2（目的）
F+d9bf0: 96f15eea | blx #0x2700b0 | blx 2700b0：以总头+0x124 为源做 cmdline 恢复（内部未证）
F+d9bf4: 0498     | ldr r0, [sp, #0x10] | r0=[sp+0x10]
F+d9bf6: fef7dbf8 | bl #0xd7db0 | BL d7db0
F+d9bfa: 0398     | ldr r0, [sp, #0xc] | r0=[sp+0xc]
F+d9bfc: fef70af8 | bl #0xd7c14 | BL d7c14
F+d9c00: 0646     | mov r6, r0 | r6=d7c14 返回（决定 cmdline 恢复成败）
F+d9c02: 0499     | ldr r1, [sp, #0x10] | r1=[sp+0x10]
F+d9c04: 0120     | movs r0, #1 | r0=1
F+d9c06: 73f1f7fc | bl #0x24d5f8 | 释放 [sp+0x10]
F+d9c0a: 0399     | ldr r1, [sp, #0xc] | r1=[sp+0xc]
F+d9c0c: 0120     | movs r0, #1 | r0=1
F+d9c0e: 73f1f3fc | bl #0x24d5f8 | 释放 [sp+0xc]
F+d9c12: 002e     | cmp r6, #0 | cmp r6,#0
F+d9c14: 33da     | bge #0xd9c7e | r6>=0 → 汇总
F+d9c16: 5ba0     | adr r0, #0x16c | r0="Restore cmdline failed!!"
F+d9c18: 71f1c2fc | bl #0x24b5a0 | 打印 cmdline 恢复失败
F+d9c1c: 2fe0     | b #0xd9c7e | b d9c7e 汇总
```

#### 块 O｜`F+d9c1e..d9c7d` — 回退分支：+0x10c>=3 重初始化

```text
F+d9c1e: 0025     | movs r5, #0 | j=0（遍历 0..14 状态数组）
F+d9c20: a800     | lsls r0, r5, #2 | idx=j*4
F+d9c22: 4019     | adds r0, r0, r5 | idx += j
F+d9c24: 8000     | lsls r0, r0, #2 | idx <<= 2
F+d9c26: 0019     | adds r0, r0, r4 | idx += r4（0xc0db256c）
F+d9c28: ff30     | adds r0, #0xff | idx += 0xff
F+d9c2a: 401c     | adds r0, r0, #1 | idx += 1 → +0x100
F+d9c2c: c068     | ldr r0, [r0, #0xc] | r0=[0xc0db256c+j*20+0x10c]（重试计数）
F+d9c2e: 0328     | cmp r0, #3 | cmp r0,#3
F+d9c30: 22d3     | blo #0xd9c78 | 计数<3 → 不回滚本项
F+d9c32: 0121     | movs r1, #1 | r1=1<<12=0x1000
F+d9c34: 04aa     | add r2, sp, #0x10 | r2=sp+0x10
F+d9c36: 0903     | lsls r1, r1, #0xc | r1 <<= 12
F+d9c38: 0120     | movs r0, #1 | r0=1
F+d9c3a: 73f105fc | bl #0x24d448 | 分配 0x1000 → [sp+0x10]
F+d9c3e: 0121     | movs r1, #1 | r1=1
F+d9c40: 03aa     | add r2, sp, #0xc | r2=sp+0xc
F+d9c42: c902     | lsls r1, r1, #0xb | r1=1<<11=0x800
F+d9c44: 0120     | movs r0, #1 | r0=1
F+d9c46: 73f1fffb | bl #0x24d448 | 分配 0x800 → [sp+0xc]
F+d9c4a: 0498     | ldr r0, [sp, #0x10] | r0=[sp+0x10]
F+d9c4c: fef752fa | bl #0xd80f4 | BL d80f4
F+d9c50: 0398     | ldr r0, [sp, #0xc] | r0=[sp+0xc]
F+d9c52: fef76df9 | bl #0xd7f30 | BL d7f30
F+d9c56: 2760     | str r7, [r4] | [0xc0db256c]=0（r7=0）
F+d9c58: 0498     | ldr r0, [sp, #0x10] | r0=[sp+0x10]
F+d9c5a: fef7a9f8 | bl #0xd7db0 | BL d7db0
F+d9c5e: 0398     | ldr r0, [sp, #0xc] | r0=[sp+0xc]
F+d9c60: fdf7d8ff | bl #0xd7c14 | BL d7c14
F+d9c64: fdf74cff | bl #0xd7b00 | BL d7b00
F+d9c68: 0499     | ldr r1, [sp, #0x10] | r1=[sp+0x10]
F+d9c6a: 0120     | movs r0, #1 | r0=1
F+d9c6c: 73f1c4fc | bl #0x24d5f8 | 释放 [sp+0x10]
F+d9c70: 0399     | ldr r1, [sp, #0xc] | r1=[sp+0xc]
F+d9c72: 0120     | movs r0, #1 | r0=1
F+d9c74: 73f1c0fc | bl #0x24d5f8 | 释放 [sp+0xc]
F+d9c78: 6d1c     | adds r5, r5, #1 | j++
F+d9c7a: 0f2d     | cmp r5, #0xf | cmp j,#0xf
F+d9c7c: d0db     | blt #0xd9c20 | j<15 继续（不打印成功串、不恢复 cmdline）
```

#### 块 P｜`F+d9c7e..d9cd3` — 汇总行与 Create 分区检查

```text
F+d9c7e: 4848     | ldr r0, [pc, #0x120] | r0=0xc012b73c（汇总行格式VA）
F+d9c80: 71f18efc | bl #0x24b5a0 | 打印汇总行
F+d9c84: 254f     | ldr r7, [pc, #0x94] | r7=0xc05c0078（分区名表VA）
F+d9c86: 0025     | movs r5, #0 | j=0
F+d9c88: a800     | lsls r0, r5, #2 | idx=j*4
F+d9c8a: 5ca9     | add r1, sp, #0x170 | r1=sp+0x170
F+d9c8c: 0958     | ldr r1, [r1, r0] | r1=D[j]
F+d9c8e: 0029     | cmp r1, #0 | cmp D[j],#0
F+d9c90: 0dd0     | beq #0xd9cae | D[j]==0 不打印该分区
F+d9c92: 3958     | ldr r1, [r7, r0] | r1=name[j]
F+d9c94: 4348     | ldr r0, [pc, #0x10c] | r0=0xc012b754（分区名格式VA）
F+d9c96: 72f199fe | bl #0x24c9cc | 打印分区名
F+d9c9a: 6c99     | ldr r1, [sp, #0x1b0] | r1=[sp+0x1b0] 错误位图
F+d9c9c: 0120     | movs r0, #1 | r0=1
F+d9c9e: a840     | lsls r0, r5 | r0=1<<j
F+d9ca0: 0842     | tst r0, r1 | tst r0,r1
F+d9ca2: 01d0     | beq #0xd9ca8 | 位为0 → 成功状态
F+d9ca4: 4048     | ldr r0, [pc, #0x100] | r0=0xc012b764（失败状态格式VA）
F+d9ca6: 00e0     | b #0xd9caa | b d9caa
F+d9ca8: 4048     | ldr r0, [pc, #0x100] | r0=0xc012b770（成功状态格式VA）
F+d9caa: 72f133fe | bl #0x24c914 | 打印分区状态
F+d9cae: 6d1c     | adds r5, r5, #1 | j++
F+d9cb0: 0f2d     | cmp r5, #0xf | cmp j,#0xf
F+d9cb2: e9db     | blt #0xd9c88 | j<15 继续
F+d9cb4: 0f20     | movs r0, #0xf | k=15（Create 分区状态检查起点）
F+d9cb6: 8100     | lsls r1, r0, #2 | idx=k*4
F+d9cb8: 0918     | adds r1, r1, r0 | idx += k
F+d9cba: 8900     | lsls r1, r1, #2 | idx <<= 2
F+d9cbc: 0919     | adds r1, r1, r4 | idx += r4
F+d9cbe: ff31     | adds r1, #0xff | idx += 0xff
F+d9cc0: 491c     | adds r1, r1, #1 | idx += 1 → 0xc0db256c+k*20+0x100
F+d9cc2: 8968     | ldr r1, [r1, #8] | r1=[idx+8]（状态 +0x108）
F+d9cc4: 0029     | cmp r1, #0 | cmp r1,#0
F+d9cc6: 04da     | bge #0xd9cd2 | 状态>=0 → 下一项
F+d9cc8: 8000     | lsls r0, r0, #2 | r0=k<<2 = 15<<2 = 60（0x3c）
F+d9cca: 39a1     | adr r1, #0xe4 | r1="Create %s partition failed!!"
F+d9ccc: 3a58     | ldr r2, [r7, r0] | r2=name[15]（0xc05c0078+0x3c）
F+d9cce: 0120     | movs r0, #1 | r0=1（错误上报等级）
F+d9cd0: 7ee0     | b #0xd9dd0 | b d9dd0（bl 24cbb8 错误上报）
F+d9cd2: 80e0     | b #0xd9dd6 | b d9dd6（k++ 直至20）
```

#### 块 Q｜`F+d9cd4..d9dcf` — 字面量池与字符串（数据区，逐字节列出）

```text
F+d9cd4: 766572696679696e6720696d61676520637263202e2e2e20646f6e6500 | .ascii "verifying image crc ... done"            | 字符串（d9904 adr r0,#0x3cc）
F+d9cf1: 000000                   | .align                                           | 3B 对齐填充
F+d9cf4: 7025dbc0                 | .word 0xc0db2570                                 | 常量 0xc0db2570：对象名 VA（d9910）
F+d9cf8: 25733a2043524320636865636b206661696c65642100 | .ascii "%s: CRC check failed!"                   | 字符串（d9914 adr r1,#0x3e0）
F+d9d0e: 0000                     | .align                                           | 2B 对齐填充
F+d9d10: dc005cc0                 | .word 0xc05c00dc                                 | 常量 0xc05c00dc：错误串表基址 VA（d991a/d99d0/d9ad2/d9b1a）
F+d9d14: 4ca412c0                 | .word 0xc012a44c                                 | 常量 0xc012a44c：错误打印格式 VA（d9922/d99d8/d9b22）
F+d9d18: 6c25dbc0                 | .word 0xc0db256c                                 | 常量 0xc0db256c：20 项烧录状态数组 VA（d9938/d9a2a/d9b38）
F+d9d1c: 78005cc0                 | .word 0xc05c0078                                 | 常量 0xc05c0078：分区名表 VA（d995c/d9a06/d9a1c/d9c84）
F+d9d20: 4661696c2d736166653a20536b697020257320706172746974696f6e210a00 | .align                                           | 字符串（d9960/d9a0a/d9a20）
F+d9d3f: 00                       | .align                                           | 1B 对齐填充
F+d9d40: 07030000                 | .word 0x00000307                                 | 常量 0x00000307：首分区烧录前置门掩码（d996c）
F+d9d44: 5822dbc0                 | .word 0xc0db2258                                 | 常量 0xc0db2258：类型表 VA（d9976）
F+d9d48: 60a412c0                 | .word 0xc012a460                                 | 常量 0xc012a460：成功格式 VA（d99e4/d9b28）
F+d9d4c: 25733a20706f776572206661696c7572652100 | .ascii "%s: power failure!"                      | 字符串（d9a4e adr r1,#0x2fc）
F+d9d5f: 00                       | .align                                           | 1B 对齐填充
F+d9d60: 25733a20257300           | .ascii "%s: %s"                                  | 字符串（d9ada adr r1,#0x284）
F+d9d67: 00                       | .align                                           | 1B 对齐填充
F+d9d68: 25733a2070726f6772616d6d656420737563636573732100 | .ascii "%s: programmed success!"                 | 字符串（d9b6e adr r1,#0x1f8）
F+d9d80: ff030000                 | .word 0x000003ff                                 | 常量 0x000003ff：cmdline 恢复长度（d9bde）
F+d9d84: 526573746f726520636d646c696e65206661696c6564212100 | .ascii "Restore cmdline failed!!"                | 字符串（d9c16 adr r0,#0x16c）
F+d9d9d: 000000                   | .align                                           | 3B 对齐填充
F+d9da0: 3cb712c0                 | .word 0xc012b73c                                 | 常量 0xc012b73c：汇总行格式 VA（d9c7e）
F+d9da4: 54b712c0                 | .word 0xc012b754                                 | 常量 0xc012b754：分区名格式 VA（d9c94）
F+d9da8: 64b712c0                 | .word 0xc012b764                                 | 常量 0xc012b764：失败状态格式 VA（d9ca4）
F+d9dac: 70b712c0                 | .word 0xc012b770                                 | 常量 0xc012b770：成功状态格式 VA（d9ca8）
F+d9db0: 43726561746520257320706172746974696f6e206661696c6564212100 | .ascii "Create %s partition failed!!"            | 字符串（d9cca adr r1,#0xe4）
F+d9dcd: 000000                   | .align                                           | 3B 对齐填充
```

#### 块 R｜`F+d9dd0..d9e19` — 公共收尾 d9dde：d85cc(0xc)/恢复类型表/释放缓冲/返回 r6

```text
F+d9dd0: 72f1f2fe | bl #0x24cbb8 | BL 24cbb8(1, "Create %s partition failed!!", name[15], ...) 错误上报
F+d9dd4: 03e0     | b #0xd9dde | b d9dde（跳过循环）
F+d9dd6: 401c     | adds r0, r0, #1 | k++
F+d9dd8: 1428     | cmp r0, #0x14 | cmp k,#0x14
F+d9dda: 00da     | bge #0xd9dde | k>=20 → d9dde
F+d9ddc: 6be7     | b #0xd9cb6 | b d9cb6 继续 Create 检查
F+d9dde: 0c20     | movs r0, #0xc | r0=0xc；调用 d85cc(0xc)（全局释放/收尾）
F+d9de0: fef7f4fb | bl #0xd85cc | BL d85cc(0xc)
F+d9de4: 199a     | ldr r2, [sp, #0x64] | r2=[sp+0x64]（模式）
F+d9de6: 002a     | cmp r2, #0 | cmp r2,#0
F+d9de8: 08d0     | beq #0xd9dfc | 模式==0 跳过类型表恢复
F+d9dea: f24b     | ldr r3, [pc, #0x3c8] | r3=0xc0db2258（类型表VA）
F+d9dec: 0020     | movs r0, #0 | i=0
F+d9dee: 05ad     | add r5, sp, #0x14 | r5=sp+0x14（备份区）
F+d9df0: 8100     | lsls r1, r0, #2 | idx=i*4
F+d9df2: 401c     | adds r0, r0, #1 | i++
F+d9df4: 6a58     | ldr r2, [r5, r1] | r2=[sp+0x14+idx]（旧 T[i]）
F+d9df6: 1428     | cmp r0, #0x14 | cmp i,#0x14
F+d9df8: 5a50     | str r2, [r3, r1] | [0xc0db2258+idx]=旧 T[i]
F+d9dfa: f9db     | blt #0xd9df0 | i<20 继续恢复
F+d9dfc: 6b99     | ldr r1, [sp, #0x1ac] | r1=[sp+0x1ac]
F+d9dfe: 0120     | movs r0, #1 | r0=1
F+d9e00: 73f1fafb | bl #0x24d5f8 | 释放 0x800 总头缓冲
F+d9e04: 5b99     | ldr r1, [sp, #0x16c] | r1=[sp+0x16c]
F+d9e06: 0120     | movs r0, #1 | r0=1
F+d9e08: 73f1f6fb | bl #0x24d5f8 | 释放 0x1000 缓冲
F+d9e0c: 5a99     | ldr r1, [sp, #0x168] | r1=[sp+0x168]
F+d9e0e: 0120     | movs r0, #1 | r0=1
F+d9e10: 73f1f2fb | bl #0x24d5f8 | 释放 0x800 缓冲
F+d9e14: 75b0     | add sp, #0x1d4 | add sp,#0x1d4（释放 0x1c4+0x10 保存寄存器区）
F+d9e16: 3046     | mov r0, r6 | r0=r6（返回码）
F+d9e18: f0bd     | pop {r4, r5, r6, r7, pc} | pop {r4,r5,r6,r7,pc} 返回 r6
```

#### 块 S｜`F+d9e1a..d9e3f` — 下一函数边界（非 d9478，仅列原字）

```text
F+d9e1a: ff b5 a1 b0 00 20 e5 49 2a 9e 16 90 17 90 1e 90 | .data 16B | 下一函数（入口 ffb5 a1b0）的非本流程字节
F+d9e2a: 48 6b c9 6b 23 9a 1f 46 41 43 71 43 91 42 03 d2 | .data 16B | 下一函数（入口 ffb5 a1b0）的非本流程字节
F+d9e3a: 01 20 25 b0 c0 43 f0 bd de 49 20 91 49 6a c9 07 | .data 16B | 下一函数（入口 ffb5 a1b0）的非本流程字节
```
## 2｜关键子函数字节级核心块

### 2.1 `F+0xd83f0`：型号名比较与前置门（返回 0 通过 / 1 失败）

入口原字：`d83f0: f3b5 0805 f64b 000f 9d44 15d1`。关键栈换算：`sub sp,0xfffff784` 后 `sp+0x800+0x7c = 入口sp-0x1c` = 保存的入口 `r0`（总头缓冲），故 `d8408` 的 `0x624` 确为**总头 +0x624**。

##### d83f0 全量 51 条指令（`F+d83f0..d84b2`）

门控 `(r1>>8)&0xf`（`d83f2/d83f6`）：非零跳过型号名比较；`d8412 blx #0x24d658` 比较 `总头+0x624` 与 `sp+0x198`。第二段 `d8428..d84b0` 对 30 个 u32（A[0],E[0],...,A[14],E[14]）做 `≤0x10000000` 且前缀非递减检查（`d848a bhi d8498`、`d8496 bhs d84a0`），失败返回 1。两处返回 1 都会令 `d951a` 的上层报 `-15`。

```text
F+d83f0: f3b5     | push {r0, r1, r4, r5, r6, r7, lr} | 入口 push 7 寄存器(0x1c)；r0=总头缓冲，r1=入口r2(模式packed字)
F+d83f2: 0805     | lsls r0, r1, #0x14 | r0=r1<<0x14
F+d83f4: f64b     | ldr r3, [pc, #0x3d8] | r3=0xfffff784 = -0x87c（负栈调整）
F+d83f6: 000f     | lsrs r0, r0, #0x1c | r0=r0>>0x1c → (r1>>8)&0xf（bits8..11 型号名门控）
F+d83f8: 9d44     | add sp, r3 | sp = S-0x1c-0x87c = S-0x898；故 [sp+0x87c]=[S-0x1c]=入口r0=总头缓冲
F+d83fa: 15d1     | bne #0xd8428 | 非零 → 跳过型号名比较，直接 d8428 做区间检查
F+d83fc: 01a8     | add r0, sp, #4 | r0=sp+4（d7f30 输出缓冲）
F+d83fe: fff797fd | bl #0xd7f30 | BL d7f30：取共享缓冲/设备名上下文
F+d8402: 0028     | cmp r0, #0 | cmp r0,#0
F+d8404: 09db     | blt #0xd841a | 返回<0 → 型号名检查失败
F+d8406: f34b     | ldr r3, [pc, #0x3cc] | r3=0x800
F+d8408: f348     | ldr r0, [pc, #0x3cc] | r0=0x624（总头型号名偏移）
F+d840a: 66a9     | add r1, sp, #0x198 | r1=sp+0x198（设备侧名称缓冲）
F+d840c: 6b44     | add r3, sp, r3 | r3=sp+0x800 = S-0x98
F+d840e: db6f     | ldr r3, [r3, #0x7c] | r3=[S-0x98+0x7c]=[S-0x1c]=入口r0=总头缓冲（关键栈换算）
F+d8410: 1818     | adds r0, r3, r0 | r0=总头缓冲+0x624（型号名字符串源）
F+d8412: 75f122e9 | blx #0x24d658 | blx #0x24d658（A32 字符串比较器，内部未证）
F+d8416: 0028     | cmp r0, #0 | cmp r0,#0
F+d8418: 06d0     | beq #0xd8428 | 相等 → 型号名匹配，跳 d8428
F+d841a: f0a0     | adr r0, #0x3c0 | r0="firmware model name doesn't match!"（d87dc）
F+d841c: 73f1c0f8 | bl #0x24b5a0 | 打印型号名不匹配
F+d8420: f74b     | ldr r3, [pc, #0x3dc] | r3=0x884（恢复栈偏移）
F+d8422: 0120     | movs r0, #1 | r0=1（返回失败）
F+d8424: 9d44     | add sp, r3 | add sp,r3 恢复栈
F+d8426: f0bd     | pop {r4, r5, r6, r7, pc} | pop 返回 1
F+d8428: f64f     | ldr r7, [pc, #0x3d8] | r7=0x804；r7=sp+0x804（30 字局部区间数组）
F+d842a: 0020     | movs r0, #0 | r0=0（i=0）
F+d842c: 0021     | movs r1, #0 | r1=0（循环计数）
F+d842e: 6f44     | add r7, sp, r7 | add r7, sp, r7
F+d8430: e84b     | ldr r3, [pc, #0x3a0] | r3=0x800；r3=sp+0x800
F+d8432: 8200     | lsls r2, r0, #2 | r2=i*4
F+d8434: 8d00     | lsls r5, r1, #2 | r5=计数*4
F+d8436: 6b44     | add r3, sp, r3 | r3 += sp
F+d8438: 891c     | adds r1, r1, #2 | 计数 += 2（每次读 2 个 u32）
F+d843a: db6f     | ldr r3, [r3, #0x7c] | r3=[r3,#0x7c]=总头缓冲
F+d843c: 401c     | adds r0, r0, #1 | i++
F+d843e: d418     | adds r4, r2, r3 | r4=总头+i*4（A[i] 地址）
F+d8440: 2346     | mov r3, r4 | r3=r4
F+d8442: 8034     | adds r4, #0x80 | r4 += 0x80（E[i] 地址）
F+d8444: 9a08     | lsrs r2, r3, #2 | 无对齐 u32 读：r3=A[i] 地址
F+d8446: 9b07     | lsls r3, r3, #0x1e | lsls r3, r3, #0x1e
F+d8448: 9200     | lsls r2, r2, #2 | lsls r2, r2, #2
F+d844a: db0e     | lsrs r3, r3, #0x1b | lsrs r3, r3, #0x1b
F+d844c: 44ca     | ldm r2, {r2, r6} | ldm r2, {r2, r6}
F+d844e: da40     | lsrs r2, r3 | lsrs r2, r3
F+d8450: 5b42     | rsbs r3, r3, #0 | rsbs r3, r3, #0
F+d8452: 2033     | adds r3, #0x20 | adds r3, #0x20
F+d8454: 9e40     | lsls r6, r3 | lsls r6, r3
F+d8456: 2346     | mov r3, r4 | mov r3, r4
F+d8458: 1643     | orrs r6, r2 | orrs r6, r2
F+d845a: 9a08     | lsrs r2, r3, #2 | lsrs r2, r3, #2
F+d845c: 9b07     | lsls r3, r3, #0x1e | lsls r3, r3, #0x1e
F+d845e: 9200     | lsls r2, r2, #2 | lsls r2, r2, #2
F+d8460: 7e51     | str r6, [r7, r5] | [r7+i*4]=A[i]
F+d8462: 14ca     | ldm r2, {r2, r4} | ldm r2, {r2, r4}
F+d8464: db0e     | lsrs r3, r3, #0x1b | lsrs r3, r3, #0x1b
F+d8466: da40     | lsrs r2, r3 | lsrs r2, r3
F+d8468: 5b42     | rsbs r3, r3, #0 | rsbs r3, r3, #0
F+d846a: 2033     | adds r3, #0x20 | adds r3, #0x20
F+d846c: 9c40     | lsls r4, r3 | lsls r4, r3
F+d846e: 1443     | orrs r4, r2 | orrs r4, r2
F+d8470: ea19     | adds r2, r5, r7 | adds r2, r5, r7
F+d8472: 0f28     | cmp r0, #0xf | cmp i,#0xf
F+d8474: 5460     | str r4, [r2, #4] | [r7+i*4+4]=E[i]（交错写入 A[0],E[0],A[1],E[1],...）
F+d8476: dbdb     | blt #0xd8430 | i<15 继续
F+d8478: 0121     | movs r1, #1 | r1=1
F+d847a: 1d20     | movs r0, #0x1d | r0=0x1d=29（数组尾索引）
F+d847c: 0907     | lsls r1, r1, #0x1c | r1=1<<0x1c=0x10000000（上限）
F+d847e: 8200     | lsls r2, r0, #2 | r2=r0*4
F+d8480: 3d46     | mov r5, r7 | r5=r7
F+d8482: bc58     | ldr r4, [r7, r2] | r4=arr[j]
F+d8484: 002c     | cmp r4, #0 | cmp r4,#0
F+d8486: 0dd0     | beq #0xd84a4 | arr[j]==0 → 下一项
F+d8488: 8c42     | cmp r4, r1 | cmp r4,#0x10000000
F+d848a: 05d8     | bhi #0xd8498 | arr[j]>0x10000000 → 返回1（d8498）
F+d848c: 421e     | subs r2, r0, #1 | k=j-1
F+d848e: 09d4     | bmi #0xd84a4 | k<0 → 下一项
F+d8490: 9300     | lsls r3, r2, #2 | r3=arr[k]
F+d8492: eb58     | ldr r3, [r5, r3] | ldr r3, [r5, r3]
F+d8494: 9c42     | cmp r4, r3 | cmp arr[j],arr[k]
F+d8496: 03d2     | bhs #0xd84a0 | arr[j]>=arr[k] → 继续向前扫描（d84a0）
F+d8498: d94b     | ldr r3, [pc, #0x364] | r3=0x884（恢复栈）
F+d849a: 0120     | movs r0, #1 | r0=1（前置门失败：30 项非单调或超 0x10000000）
F+d849c: 9d44     | add sp, r3 | add sp,r3
F+d849e: f0bd     | pop {r4, r5, r6, r7, pc} | pop 返回 1
F+d84a0: 521e     | subs r2, r2, #1 | k--
F+d84a2: f5d5     | bpl #0xd8490 | k>=0 继续比较
F+d84a4: 401e     | subs r0, r0, #1 | j--
F+d84a6: 0028     | cmp r0, #0 | cmp r0, #0
F+d84a8: e9dc     | bgt #0xd847e | j>0 继续
F+d84aa: d54b     | ldr r3, [pc, #0x354] | r3=0x884
F+d84ac: 0020     | movs r0, #0 | r0=0（前置门通过）
F+d84ae: 9d44     | add sp, r3 | add sp,r3
F+d84b0: f0bd     | pop {r4, r5, r6, r7, pc} | pop 返回 0
```

### 2.2 `F+0xd84b2`：15 组差值 code 检查（含对 T5 的关键校正）

入口原字：`d84b2: f7b5 3c22 0027 0026 0198 0021 72f100ee`。核心分支原字：`d84fa: 8842 cmp r0,r1`、`d84fc: 12d9 bls #0xd8524`、`d8512: ff28 cmp r0,#0xff`、`d8514: 05d8 bhi #0xd8522`。

##### d84b2 全量 33 条指令（`F+d84b2..d8536`）

**原字级校正**：`d8514` 是 `bhi`（D[i]>0xff）跳 `d8522 adds r7,r7,#1`，只有 `D[i]≤0xff` 才落到 `d8516..d8520` 打印 `%s code is not correct!` 并 `r6--`。因此 `r6>=0` 要求所有命中项 `D[i]>0xff`，与 CRC 的 `D[i]>0x100` 相容；T5 §2.6 所写“静态互斥”源于 `bhi` 方向误读，按本节原字更正（不改原报告）。

```text
F+d84b2: f7b5     | push {r0, r1, r2, r4, r5, r6, r7, lr} | 入口 push 8 寄存器(0x20)；保存的 r2(入口r1)在[sp+0x28]，全函数未读
F+d84b4: 3c22     | movs r2, #0x3c | r2=0x3c=60（清 15×4 字节结果表）
F+d84b6: 0027     | movs r7, #0 | r7=0（有效项计数）
F+d84b8: 0026     | movs r6, #0 | r6=0（错误计数）
F+d84ba: 0198     | ldr r0, [sp, #4] | r0=[sp+4]=结果表基址
F+d84bc: 0021     | movs r1, #0 | r1=0
F+d84be: 72f100ee | blx #0x24b0c0 | blx 24b0c0：memset(结果表,0,60)
F+d84c2: 0025     | movs r5, #0 | i=0
F+d84c4: 0098     | ldr r0, [sp] | r0=[sp]（总头缓冲）
F+d84c6: ac00     | lsls r4, r5, #2 | r4=i*4
F+d84c8: 2018     | adds r0, r4, r0 | r0=总头+i*4
F+d84ca: 0146     | mov r1, r0 | r1=r0（Y[i]地址）
F+d84cc: 8030     | adds r0, #0x80 | r0 += 0x80（X[i]地址）
F+d84ce: 0346     | mov r3, r0 | r3=r0
F+d84d0: 9808     | lsrs r0, r3, #2 | 无对齐 u32 读 X[i]=*(u32*)(总头+0x80+i*4) → r0
F+d84d2: 9b07     | lsls r3, r3, #0x1e | lsls r3, r3, #0x1e
F+d84d4: 8000     | lsls r0, r0, #2 | lsls r0, r0, #2
F+d84d6: db0e     | lsrs r3, r3, #0x1b | lsrs r3, r3, #0x1b
F+d84d8: 05c8     | ldm r0, {r0, r2} | ldm r0, {r0, r2}
F+d84da: d840     | lsrs r0, r3 | lsrs r0, r3
F+d84dc: 5b42     | rsbs r3, r3, #0 | rsbs r3, r3, #0
F+d84de: 2033     | adds r3, #0x20 | adds r3, #0x20
F+d84e0: 9a40     | lsls r2, r3 | lsls r2, r3
F+d84e2: 0b46     | mov r3, r1 | r3=Y[i]地址
F+d84e4: 1043     | orrs r0, r2 | 无对齐 u32 读 Y[i]=*(u32*)(总头+i*4) → r1
F+d84e6: 9908     | lsrs r1, r3, #2 | lsrs r1, r3, #2
F+d84e8: 9b07     | lsls r3, r3, #0x1e | lsls r3, r3, #0x1e
F+d84ea: 8900     | lsls r1, r1, #2 | lsls r1, r1, #2
F+d84ec: db0e     | lsrs r3, r3, #0x1b | lsrs r3, r3, #0x1b
F+d84ee: 06c9     | ldm r1, {r1, r2} | ldm r1, {r1, r2}
F+d84f0: d940     | lsrs r1, r3 | lsrs r1, r3
F+d84f2: 5b42     | rsbs r3, r3, #0 | rsbs r3, r3, #0
F+d84f4: 2033     | adds r3, #0x20 | adds r3, #0x20
F+d84f6: 9a40     | lsls r2, r3 | lsls r2, r3
F+d84f8: 1143     | orrs r1, r2 | orrs r1, r2
F+d84fa: 8842     | cmp r0, r1 | cmp X[i],Y[i]
F+d84fc: 12d9     | bls #0xd8524 | bls d8524：X[i]<=Y[i] 不计入（跳过）
F+d84fe: 401a     | subs r0, r0, r1 | r0=X[i]-Y[i] = D[i]
F+d8500: 0199     | ldr r1, [sp, #4] | r1=[sp+4] 结果表
F+d8502: 0851     | str r0, [r1, r4] | [sp+0x170+i*4]=D[i]（写调用方结果表）
F+d8504: c048     | ldr r0, [pc, #0x300] | r0=0xc05c0078（名表VA）
F+d8506: 0159     | ldr r1, [r0, r4] | r1=name[i]
F+d8508: c0a0     | adr r0, #0x300 | r0="%s found in firmware!"（d880c）
F+d850a: 73f149f8 | bl #0x24b5a0 | 打印找到分区项
F+d850e: 0199     | ldr r1, [sp, #4] | ldr r1, [sp, #4]
F+d8510: 0859     | ldr r0, [r1, r4] | r0=D[i]
F+d8512: ff28     | cmp r0, #0xff | cmp D[i],#0xff（原字 ff28）
F+d8514: 05d8     | bhi #0xd8522 | bhi #0xd8522（原字 05d8）→ D[i]>0xff 直接计有效项，不计错
F+d8516: bc48     | ldr r0, [pc, #0x2f0] | r0=0xc05c0078
F+d8518: 0159     | ldr r1, [r0, r4] | r1=name[i]
F+d851a: c2a0     | adr r0, #0x308 | r0="%s code is not correct!"（d8824）— 仅 D[i]<=0xff 时打印
F+d851c: 73f140f8 | bl #0x24b5a0 | 打印 code 错误
F+d8520: 761e     | subs r6, r6, #1 | r6--（错误计数，D[i]<=0xff 触发）
F+d8522: 7f1c     | adds r7, r7, #1 | r7++（有效项计数）
F+d8524: 6d1c     | adds r5, r5, #1 | i++
F+d8526: 0f2d     | cmp r5, #0xf | cmp i,#0xf
F+d8528: ccdb     | blt #0xd84c4 | i<15 继续
F+d852a: 002e     | cmp r6, #0 | cmp r6,#0
F+d852c: 00da     | bge #0xd8530 | r6>=0 → 返回 r7
F+d852e: 3746     | mov r7, r6 | r7=r6（返回负错误计数 -k）
F+d8530: 03b0     | add sp, #0xc | add sp,#0xc
F+d8532: 3846     | mov r0, r7 | r0=r7
F+d8534: f0bd     | pop {r4, r5, r6, r7, pc} | pop 返回 r7
```

### 2.3 `F+0xd8934`：PROM／NAND／SDMMC 分派与写-读-校验（核心块）

入口原字：`d8934: ffb5 a14c 1f46 a544 1446 77f174fd`；四参 `r0=分区号, r1=句柄(仅push保存), r2=A[i], r3=D[i]`；`d8936` 池 `d8bbc=0xffffe6b4` 扩栈 0x194c，出口 `d89b2` 加 `0x195c` 回收。

##### 入口／ptb／nand dev／读 0x100 目标头（`F+d8934..d89b8`）

```text
F+d8934: ffb5     | push {r0, r1, r2, r3, r4, r5, r6, r7, lr} | 入口 push 9 寄存器；r0=分区号、r1=句柄、r2=A[i]起始偏移、r3=D[i]长度
F+d8936: a14c     | ldr r4, [pc, #0x284] | r4=0xffffe6b4（=-0x194c）
F+d8938: 1f46     | mov r7, r3 | r7=r3（入口长度 D[i]）
F+d893a: a544     | add sp, r4 | sp += r4（扩栈 0x194c）
F+d893c: 1446     | mov r4, r2 | r4=r2（入口 A[i]）
F+d893e: 77f174fd | bl #0x25042a | BL 25042a(r0=分区号) → r5
F+d8942: 0546     | mov r5, r0 | r5=r0
F+d8944: 9e48     | ldr r0, [pc, #0x278] | r0=0x838
F+d8946: 6844     | add r0, sp, r0 | r0=sp+0x838
F+d8948: fff7d4fb | bl #0xd80f4 | BL d80f4(ptb 准备)
F+d894c: 0028     | cmp r0, #0 | cmp r0,#0
F+d894e: 04d1     | bne #0xd895a | 失败 → d895a 打印 Can't get ptb, erase it
F+d8950: 0ea8     | add r0, sp, #0x38 | r0=sp+0x38
F+d8952: fff7edfa | bl #0xd7f30 | BL d7f30
F+d8956: 0028     | cmp r0, #0 | cmp r0,#0
F+d8958: 02d0     | beq #0xd8960 | 成功 → d8960
F+d895a: 9aa0     | adr r0, #0x268 | r0="Can't get ptb, erase it"（d8bc4）
F+d895c: 72f120fe | bl #0x24b5a0 | bl #0x24b5a0
F+d8960: 42f02cf8 | bl #0x11a9bc | BL 11a9bc（取 nand dev）
F+d8964: 9d4b     | ldr r3, [pc, #0x274] | r3=0x1900；r3=sp+0x1900
F+d8966: 0028     | cmp r0, #0 | cmp r0,#0
F+d8968: 6b44     | add r3, sp, r3 | add r3, sp, r3
F+d896a: d863     | str r0, [r3, #0x3c] | [sp+0x1900+0x3c]=nand dev
F+d896c: 06d1     | bne #0xd897c | 非0 → d897c
F+d896e: 9ca0     | adr r0, #0x270 | r0="nand dev is NULL"（d8be0）
F+d8970: 72f116fe | bl #0x24b5a0 | bl #0x24b5a0
F+d8974: 1124     | movs r4, #0x11 | r4=0x11
F+d8976: e443     | mvns r4, r4 | r4=~0x11=-18
F+d8978: 00f01afd | bl #0xd93b0 | BL d93b0（中止/退出）
F+d897c: 974b     | ldr r3, [pc, #0x25c] | ldr r3, [pc, #0x25c]
F+d897e: 0021     | movs r1, #0 | movs r1, #0
F+d8980: 0091     | str r1, [sp] | str r1, [sp]
F+d8982: 6b44     | add r3, sp, r3 | add r3, sp, r3
F+d8984: 2246     | mov r2, r4 | mov r2, r4
F+d8986: 186d     | ldr r0, [r3, #0x50] | ldr r0, [r3, #0x50]
F+d8988: 0b46     | mov r3, r1 | mov r3, r1
F+d898a: 7ef11dfc | bl #0x2571c8 | BL 2571c8(..., r4=A[i], 0) 定位目标映像
F+d898e: 0028     | cmp r0, #0 | cmp r0,#0
F+d8990: 0ddb     | blt #0xd89ae | <0 → r0=~8=-9 返回（d89ae/d89b2）
F+d8992: 924b     | ldr r3, [pc, #0x248] | ldr r3, [pc, #0x248]
F+d8994: 974e     | ldr r6, [pc, #0x25c] | ldr r6, [pc, #0x25c]
F+d8996: ff22     | movs r2, #0xff | movs r2, #0xff
F+d8998: 6b44     | add r3, sp, r3 | add r3, sp, r3
F+d899a: 521c     | adds r2, r2, #1 | adds r2, r2, #1
F+d899c: 6e44     | add r6, sp, r6 | add r6, sp, r6
F+d899e: 1b6d     | ldr r3, [r3, #0x50] | ldr r3, [r3, #0x50]
F+d89a0: 0121     | movs r1, #1 | movs r1, #1
F+d89a2: 3046     | mov r0, r6 | mov r0, r6
F+d89a4: 7df1b9fe | bl #0x25671a | BL 25671a(sp+0x183c,1,0x100,...) 读 0x100 头
F+d89a8: ff38     | subs r0, #0xff | 读长 - 0x100
F+d89aa: 401e     | subs r0, r0, #1 | subs r0, r0, #1
F+d89ac: 04d0     | beq #0xd89b8 | ==0 → d89b8
F+d89ae: 0820     | movs r0, #8 | r0=8
F+d89b0: c043     | mvns r0, r0 | r0=~8=-9
F+d89b2: 914c     | ldr r4, [pc, #0x244] | r4=0x195c；sp+=0x195c；pop 返回 r0
F+d89b4: a544     | add sp, r4 | add sp, r4
F+d89b6: f0bd     | pop {r4, r5, r6, r7, pc} | pop {r4, r5, r6, r7, pc}
```

##### CRC32／2048 上限／PROM 分派（`F+d89b8..d8a8a`）

```text
F+d89b8: 904b     | ldr r3, [pc, #0x240] | ldr r3, [pc, #0x240]
F+d89ba: 6b44     | add r3, sp, r3 | add r3, sp, r3
F+d89bc: 186d     | ldr r0, [r3, #0x50] | ldr r0, [r3, #0x50]
F+d89be: 0007     | lsls r0, r0, #0x1c | lsls r0, r0, #0x1c
F+d89c0: c10f     | lsrs r1, r0, #0x1f | lsrs r1, r0, #0x1f
F+d89c2: 8f48     | ldr r0, [pc, #0x23c] | ldr r0, [pc, #0x23c]
F+d89c4: 4162     | str r1, [r0, #0x24] | str r1, [r0, #0x24]
F+d89c6: 3946     | mov r1, r7 | mov r1, r7
F+d89c8: 3046     | mov r0, r6 | mov r0, r6
F+d89ca: fef7e3fc | bl #0xd7394 | BL d7394(sp+0x183c, r7=D[i]) 校验/解析
F+d89ce: 834b     | ldr r3, [pc, #0x20c] | ldr r3, [pc, #0x20c]
F+d89d0: e01d     | adds r0, r4, #7 | r0=A[i]+7+0xf9 = A[i]+0x100
F+d89d2: f930     | adds r0, #0xf9 | adds r0, #0xf9
F+d89d4: 6b44     | add r3, sp, r3 | add r3, sp, r3
F+d89d6: 0c90     | str r0, [sp, #0x30] | [sp+0x30]=A[i]+0x100（CRC 起始偏移）
F+d89d8: d86c     | ldr r0, [r3, #0x4c] | ldr r0, [r3, #0x4c]
F+d89da: 0124     | movs r4, #1 | movs r4, #1
F+d89dc: e443     | mvns r4, r4 | r4=~1=-2（默认错误码）
F+d89de: 0028     | cmp r0, #0 | cmp [sp+0x1900+0x4c],#0
F+d89e0: 53d1     | bne #0xd8a8a | 非0 → d8a8a（NAND/SDMMC 后续分派）
F+d89e2: ff3b     | subs r3, #0xff | subs r3, #0xff
F+d89e4: 5b1e     | subs r3, r3, #1 | subs r3, r3, #1
F+d89e6: 0127     | movs r7, #1 | r7=1<<11=0x800（2048 字节上限）
F+d89e8: 986c     | ldr r0, [r3, #0x48] | ldr r0, [r3, #0x48]
F+d89ea: ff02     | lsls r7, r7, #0xb | lsls r7, r7, #0xb
F+d89ec: b842     | cmp r0, r7 | cmp [sp+0x1900+0x48],r7
F+d89ee: 01d8     | bhi #0xd89f4 | >0x800 → d89f4（检查 BST 候选）
F+d89f0: 0c9e     | ldr r6, [sp, #0x30] | ldr r6, [sp, #0x30]
F+d89f2: 2ee0     | b #0xd8a52 | b #0xd8a52
F+d89f4: 814b     | ldr r3, [pc, #0x204] | ldr r3, [pc, #0x204]
F+d89f6: 6b44     | add r3, sp, r3 | add r3, sp, r3
F+d89f8: 986d     | ldr r0, [r3, #0x58] | ldr r0, [r3, #0x58]
F+d89fa: 0890     | str r0, [sp, #0x20] | str r0, [sp, #0x20]
F+d89fc: 0020     | movs r0, #0 | movs r0, #0
F+d89fe: 0990     | str r0, [sp, #0x24] | str r0, [sp, #0x24]
F+d8a00: d86d     | ldr r0, [r3, #0x5c] | ldr r0, [r3, #0x5c]
F+d8a02: d863     | str r0, [r3, #0x3c] | str r0, [r3, #0x3c]
F+d8a04: 186e     | ldr r0, [r3, #0x60] | ldr r0, [r3, #0x60]
F+d8a06: 9864     | str r0, [r3, #0x48] | str r0, [r3, #0x48]
F+d8a08: 0c9e     | ldr r6, [sp, #0x30] | ldr r6, [sp, #0x30]
F+d8a0a: ff33     | adds r3, #0xff | adds r3, #0xff
F+d8a0c: 5b1c     | adds r3, r3, #1 | adds r3, r3, #1
F+d8a0e: 0246     | mov r2, r0 | mov r2, r0
F+d8a10: 186d     | ldr r0, [r3, #0x50] | ldr r0, [r3, #0x50]
F+d8a12: 3146     | mov r1, r6 | mov r1, r6
F+d8a14: 63f029fa | bl #0x13be6a | BL 13be6a(..., r2=长度, r1=A[i]+0x100) 计算 CRC32
F+d8a18: 784b     | ldr r3, [pc, #0x1e0] | ldr r3, [pc, #0x1e0]
F+d8a1a: 0790     | str r0, [sp, #0x1c] | str r0, [sp, #0x1c]
F+d8a1c: 6b44     | add r3, sp, r3 | add r3, sp, r3
F+d8a1e: d96b     | ldr r1, [r3, #0x3c] | ldr r1, [r3, #0x3c]
F+d8a20: 8142     | cmp r1, r0 | cmp 期望CRC, 计算CRC
F+d8a22: 07d0     | beq #0xd8a34 | 相等 → d8a34
F+d8a24: 0a46     | mov r2, r1 | mov r2, r1
F+d8a26: 0799     | ldr r1, [sp, #0x1c] | ldr r1, [sp, #0x1c]
F+d8a28: 7648     | ldr r0, [pc, #0x1d8] | r0=0xc0555b48（CRC 失败格式VA）
F+d8a2a: 72f1b9fd | bl #0x24b5a0 | bl #0x24b5a0
F+d8a2e: 0226     | movs r6, #2 | r6=~2=-3
F+d8a30: f643     | mvns r6, r6 | mvns r6, r6
F+d8a32: 0ee0     | b #0xd8a52 | b #0xd8a52
F+d8a34: 0999     | ldr r1, [sp, #0x24] | ldr r1, [sp, #0x24]
F+d8a36: 089a     | ldr r2, [sp, #0x20] | ldr r2, [sp, #0x20]
F+d8a38: 73a0     | adr r0, #0x1cc | r0="choose target bst image %d in %d"（d8c08）
F+d8a3a: 72f1b1fd | bl #0x24b5a0 | bl #0x24b5a0
F+d8a3e: 0799     | ldr r1, [sp, #0x1c] | ldr r1, [sp, #0x1c]
F+d8a40: 7aa0     | adr r0, #0x1e8 | r0="\tcrc32:\t\t0x%x"（d8c2c）
F+d8a42: 72f1adfd | bl #0x24b5a0 | bl #0x24b5a0
F+d8a46: 6d4b     | ldr r3, [pc, #0x1b4] | ldr r3, [pc, #0x1b4]
F+d8a48: 7c48     | ldr r0, [pc, #0x1f0] | r0=0xc012a404
F+d8a4a: 6b44     | add r3, sp, r3 | add r3, sp, r3
F+d8a4c: 996c     | ldr r1, [r3, #0x48] | ldr r1, [r3, #0x48]
F+d8a4e: 72f1a7fd | bl #0x24b5a0 | bl #0x24b5a0
F+d8a52: 301e     | subs r0, r6, #0 | r0=r6；<0 → d89b2 返回负值
F+d8a54: addb     | blt #0xd89b2 | blt #0xd89b2
F+d8a56: 0c90     | str r0, [sp, #0x30] | str r0, [sp, #0x30]
F+d8a58: 6807     | lsls r0, r5, #0x1d | r5=r5<<0x1d（bit2 → bit31）
F+d8a5a: 08d5     | bpl #0xd8a6e | bit2==0 → 跳过 PROM 分支
F+d8a5c: 7849     | ldr r1, [pc, #0x1e0] | ldr r1, [pc, #0x1e0]
F+d8a5e: 79a0     | adr r0, #0x1e4 | r0="program %s to PROM ..."（d8c44）
F+d8a60: 0968     | ldr r1, [r1] | ldr r1, [r1]
F+d8a62: 72f19dfd | bl #0x24b5a0 | bl #0x24b5a0
F+d8a66: 0024     | movs r4, #0 | movs r4, #0
F+d8a68: e443     | mvns r4, r4 | mvns r4, r4
F+d8a6a: 00f0a1fc | bl #0xd93b0 | BL d93b0(r4=~0)（PROM 烧录）
F+d8a6e: 634b     | ldr r3, [pc, #0x18c] | ldr r3, [pc, #0x18c]
F+d8a70: 6b44     | add r3, sp, r3 | add r3, sp, r3
F+d8a72: 986c     | ldr r0, [r3, #0x48] | cmp [sp+0x1800+0x48],r7(0x800)
F+d8a74: b842     | cmp r0, r7 | cmp r0, r7
F+d8a76: 08d9     | bls #0xd8a8a | <=0x800 → d8a8a
F+d8a78: 7149     | ldr r1, [pc, #0x1c4] | ldr r1, [pc, #0x1c4]
F+d8a7a: 78a0     | adr r0, #0x1e0 | r0="%s length over 2048 bytes"（d8c5c）
F+d8a7c: 0968     | ldr r1, [r1] | ldr r1, [r1]
F+d8a7e: 72f18ffd | bl #0x24b5a0 | bl #0x24b5a0
F+d8a82: 2046     | mov r0, r4 | r0=r4（返回 ~0=-1）
F+d8a84: 5c4c     | ldr r4, [pc, #0x170] | ldr r4, [pc, #0x170]
F+d8a86: a544     | add sp, r4 | add sp, r4
F+d8a88: f0bd     | pop {r4, r5, r6, r7, pc} | pop {r4, r5, r6, r7, pc}
```

##### 类型分派入口与 NAND 前置检查（`F+d8a8a..d8bbc`）

```text
F+d8a8a: 544b     | ldr r3, [pc, #0x150] | ldr r3, [pc, #0x150]
F+d8a8c: 0aaa     | add r2, sp, #0x28 | add r2, sp, #0x28
F+d8a8e: 0ba9     | add r1, sp, #0x2c | add r1, sp, #0x2c
F+d8a90: 6b44     | add r3, sp, r3 | add r3, sp, r3
F+d8a92: d86c     | ldr r0, [r3, #0x4c] | ldr r0, [r3, #0x4c]
F+d8a94: fff76cfd | bl #0xd8570 | BL d8570（目标项选择）
F+d8a98: 504b     | ldr r3, [pc, #0x140] | ldr r3, [pc, #0x140]
F+d8a9a: 7749     | ldr r1, [pc, #0x1dc] | ldr r1, [pc, #0x1dc]
F+d8a9c: 6b44     | add r3, sp, r3 | add r3, sp, r3
F+d8a9e: d86c     | ldr r0, [r3, #0x4c] | ldr r0, [r3, #0x4c]
F+d8aa0: 8000     | lsls r0, r0, #2 | lsls r0, r0, #2
F+d8aa2: 9864     | str r0, [r3, #0x48] | str r0, [r3, #0x48]
F+d8aa4: 0858     | ldr r0, [r1, r0] | r0=[0xc0db2258 + 类型*4]
F+d8aa6: 0128     | cmp r0, #1 | cmp r0,#1
F+d8aa8: 7ad1     | bne #0xd8ba0 | r0!=1 → d8ba0 → b d8e2c（SDMMC 分派）
F+d8aaa: 6549     | ldr r1, [pc, #0x194] | ldr r1, [pc, #0x194]
F+d8aac: 986c     | ldr r0, [r3, #0x48] | ldr r0, [r3, #0x48]
F+d8aae: 0958     | ldr r1, [r1, r0] | ldr r1, [r1, r0]
F+d8ab0: 72a0     | adr r0, #0x1c8 | r0="program %s to NAND flash ..."（d8c7c）
F+d8ab2: 72f175fd | bl #0x24b5a0 | bl #0x24b5a0
F+d8ab6: 514b     | ldr r3, [pc, #0x144] | ldr r3, [pc, #0x144]
F+d8ab8: 0a9e     | ldr r6, [sp, #0x28] | ldr r6, [sp, #0x28]
F+d8aba: 0b9f     | ldr r7, [sp, #0x2c] | ldr r7, [sp, #0x2c]
F+d8abc: 6b44     | add r3, sp, r3 | add r3, sp, r3
F+d8abe: 986c     | ldr r0, [r3, #0x48] | ldr r0, [r3, #0x48]
F+d8ac0: ff33     | adds r3, #0xff | adds r3, #0xff
F+d8ac2: 5b1c     | adds r3, r3, #1 | adds r3, r3, #1
F+d8ac4: 0990     | str r0, [sp, #0x24] | str r0, [sp, #0x24]
F+d8ac6: d86c     | ldr r0, [r3, #0x4c] | ldr r0, [r3, #0x4c]
F+d8ac8: 0028     | cmp r0, #0 | cmp r0, #0
F+d8aca: 6ad1     | bne #0xd8ba2 | bne #0xd8ba2
F+d8acc: 7349     | ldr r1, [pc, #0x1cc] | ldr r1, [pc, #0x1cc]
F+d8ace: 486b     | ldr r0, [r1, #0x34] | ldr r0, [r1, #0x34]
F+d8ad0: c96b     | ldr r1, [r1, #0x3c] | ldr r1, [r1, #0x3c]
F+d8ad2: 4843     | muls r0, r1, r0 | muls r0, r1, r0
F+d8ad4: 0999     | ldr r1, [sp, #0x24] | ldr r1, [sp, #0x24]
F+d8ad6: 7043     | muls r0, r6, r0 | muls r0, r6, r0
F+d8ad8: 8842     | cmp r0, r1 | cmp r0, r1
F+d8ada: 63d3     | blo #0xd8ba4 | blo #0xd8ba4
F+d8adc: 0021     | movs r1, #0 | movs r1, #0
F+d8ade: 0120     | movs r0, #1 | movs r0, #1
F+d8ae0: 0591     | str r1, [sp, #0x14] | str r1, [sp, #0x14]
F+d8ae2: 0122     | movs r2, #1 | movs r2, #1
F+d8ae4: 8003     | lsls r0, r0, #0xe | lsls r0, r0, #0xe
F+d8ae6: 099d     | ldr r5, [sp, #0x24] | ldr r5, [sp, #0x24]
F+d8ae8: 0092     | str r2, [sp] | str r2, [sp]
F+d8aea: 0246     | mov r2, r0 | mov r2, r0
F+d8aec: 0490     | str r0, [sp, #0x10] | str r0, [sp, #0x10]
F+d8aee: 0691     | str r1, [sp, #0x18] | str r1, [sp, #0x18]
F+d8af0: 0791     | str r1, [sp, #0x1c] | str r1, [sp, #0x1c]
F+d8af2: 0891     | str r1, [sp, #0x20] | str r1, [sp, #0x20]
F+d8af4: 2023     | movs r3, #0x20 | movs r3, #0x20
F+d8af6: 07a9     | add r1, sp, #0x1c | add r1, sp, #0x1c
F+d8af8: 08a8     | add r0, sp, #0x20 | add r0, sp, #0x20
F+d8afa: 7df1b3f8 | bl #0x255c64 | bl #0x255c64
F+d8afe: 0028     | cmp r0, #0 | cmp r0, #0
F+d8b00: 09db     | blt #0xd8b16 | blt #0xd8b16
F+d8b02: 0122     | movs r2, #1 | movs r2, #1
F+d8b04: 0092     | str r2, [sp] | str r2, [sp]
F+d8b06: 049a     | ldr r2, [sp, #0x10] | ldr r2, [sp, #0x10]
F+d8b08: 2023     | movs r3, #0x20 | movs r3, #0x20
F+d8b0a: 05a9     | add r1, sp, #0x14 | add r1, sp, #0x14
F+d8b0c: 06a8     | add r0, sp, #0x18 | add r0, sp, #0x18
F+d8b0e: 7df1a9f8 | bl #0x255c64 | bl #0x255c64
F+d8b12: 0028     | cmp r0, #0 | cmp r0, #0
F+d8b14: 02da     | bge #0xd8b1c | bge #0xd8b1c
F+d8b16: 0a24     | movs r4, #0xa | movs r4, #0xa
F+d8b18: e443     | mvns r4, r4 | mvns r4, r4
F+d8b1a: 50e1     | b #0xd8dbe | b #0xd8dbe
F+d8b1c: 2f4b     | ldr r3, [pc, #0xbc] | ldr r3, [pc, #0xbc]
F+d8b1e: 0021     | movs r1, #0 | movs r1, #0
F+d8b20: 0091     | str r1, [sp] | str r1, [sp]
F+d8b22: 6b44     | add r3, sp, r3 | add r3, sp, r3
F+d8b24: 0c9a     | ldr r2, [sp, #0x30] | ldr r2, [sp, #0x30]
F+d8b26: 186d     | ldr r0, [r3, #0x50] | ldr r0, [r3, #0x50]
F+d8b28: 0b46     | mov r3, r1 | mov r3, r1
F+d8b2a: 7ef14dfb | bl #0x2571c8 | bl #0x2571c8
F+d8b2e: 041e     | subs r4, r0, #0 | subs r4, r0, #0
F+d8b30: 3fdb     | blt #0xd8bb2 | blt #0xd8bb2
F+d8b32: 2a4b     | ldr r3, [pc, #0xa8] | ldr r3, [pc, #0xa8]
F+d8b34: b819     | adds r0, r7, r6 | adds r0, r7, r6
F+d8b36: 0297     | str r7, [sp, #8] | str r7, [sp, #8]
F+d8b38: 6b44     | add r3, sp, r3 | add r3, sp, r3
F+d8b3a: b842     | cmp r0, r7 | cmp r0, r7
F+d8b3c: 5864     | str r0, [r3, #0x44] | str r0, [r3, #0x44]
F+d8b3e: 39d9     | bls #0xd8bb4 | bls #0xd8bb4
F+d8b40: 5749     | ldr r1, [pc, #0x15c] | r1=0xc0db2dcc（函数指针槽VA）
F+d8b42: 0298     | ldr r0, [sp, #8] | ldr r0, [sp, #8]
F+d8b44: 0968     | ldr r1, [r1] | ldr r1, [r1]
F+d8b46: 8847     | blx r1 | blx [0xc0db2dcc]（坏块/状态检查）
F+d8b48: 0521     | movs r1, #5 | r1=5；tst r0,#5
F+d8b4a: 0842     | tst r0, r1 | tst r0, r1
F+d8b4c: 0446     | mov r4, r0 | mov r4, r0
F+d8b4e: 13d0     | beq #0xd8b78 | 非0 → 按位上报（d8b50..d8b76）后 b d8dac
F+d8b50: e007     | lsls r0, r4, #0x1f | lsls r0, r4, #0x1f
F+d8b52: 04d0     | beq #0xd8b5e | beq #0xd8b5e
F+d8b54: 5348     | ldr r0, [pc, #0x14c] | ldr r0, [pc, #0x14c]
F+d8b56: 0299     | ldr r1, [sp, #8] | ldr r1, [sp, #8]
F+d8b58: 72f122fd | bl #0x24b5a0 | bl #0x24b5a0
F+d8b5c: 08e0     | b #0xd8b70 | b #0xd8b70
F+d8b5e: a007     | lsls r0, r4, #0x1e | lsls r0, r4, #0x1e
F+d8b60: 02d5     | bpl #0xd8b68 | bpl #0xd8b68
F+d8b62: 5148     | ldr r0, [pc, #0x144] | ldr r0, [pc, #0x144]
F+d8b64: 0299     | ldr r1, [sp, #8] | ldr r1, [sp, #8]
F+d8b66: 01e0     | b #0xd8b6c | b #0xd8b6c
F+d8b68: 5048     | ldr r0, [pc, #0x140] | ldr r0, [pc, #0x140]
F+d8b6a: 0299     | ldr r1, [sp, #8] | ldr r1, [sp, #8]
F+d8b6c: 72f118fd | bl #0x24b5a0 | bl #0x24b5a0
F+d8b70: 4f48     | ldr r0, [pc, #0x13c] | ldr r0, [pc, #0x13c]
F+d8b72: 72f115fd | bl #0x24b5a0 | bl #0x24b5a0
F+d8b76: 19e1     | b #0xd8dac | b #0xd8dac
F+d8b78: 4e49     | ldr r1, [pc, #0x138] | r1=0xc0db2df8（函数指针槽VA）
F+d8b7a: 0298     | ldr r0, [sp, #8] | ldr r0, [sp, #8]
F+d8b7c: 0968     | ldr r1, [r1] | ldr r1, [r1]
F+d8b7e: 8847     | blx r1 | blx [0xc0db2df8]（擦除/准备）
F+d8b80: 041e     | subs r4, r0, #0 | subs r4, r0, #0
F+d8b82: 06da     | bge #0xd8b92 | r4=r0；<0 → d8b84 打印错误 + "Try to program..."
F+d8b84: 4c48     | ldr r0, [pc, #0x130] | ldr r0, [pc, #0x130]
F+d8b86: 0299     | ldr r1, [sp, #8] | ldr r1, [sp, #8]
F+d8b88: 72f10afd | bl #0x24b5a0 | bl #0x24b5a0
F+d8b8c: 4ba0     | adr r0, #0x12c | r0="Try to program..."（d8cbc）
F+d8b8e: 72f107fd | bl #0x24b5a0 | bl #0x24b5a0
F+d8b92: 0020     | movs r0, #0 | movs r0, #0
F+d8b94: 0190     | str r0, [sp, #4] | str r0, [sp, #4]
F+d8b96: 4148     | ldr r0, [pc, #0x104] | ldr r0, [pc, #0x104]
F+d8b98: c16b     | ldr r1, [r0, #0x3c] | ldr r1, [r0, #0x3c]
F+d8b9a: 0029     | cmp r1, #0 | cmp [0xc0db23b0+0x3c],#0
F+d8b9c: 0bd9     | bls #0xd8bb6 | bls #0xd8bb6
F+d8b9e: 02e0     | b #0xd8ba6 | b #0xd8ba6
F+d8ba0: 44e1     | b #0xd8e2c | b #0xd8e2c
F+d8ba2: 2ee1     | b #0xd8e02 | b #0xd8e02
F+d8ba4: 2be1     | b #0xd8dfe | b #0xd8dfe
F+d8ba6: 0498     | ldr r0, [sp, #0x10] | cmp r5,[sp+0x10] 页循环门槛
F+d8ba8: 8542     | cmp r5, r0 | cmp r5, r0
F+d8baa: 05d9     | bls #0xd8bb8 | bls #0xd8bb8
F+d8bac: 0498     | ldr r0, [sp, #0x10] | ldr r0, [sp, #0x10]
F+d8bae: 0390     | str r0, [sp, #0xc] | str r0, [sp, #0xc]
F+d8bb0: 8fe0     | b #0xd8cd2 | b #0xd8cd2
F+d8bb2: 99e0     | b #0xd8ce8 | b #0xd8ce8
F+d8bb4: 03e1     | b #0xd8dbe | b #0xd8dbe
F+d8bb6: e6e0     | b #0xd8d86 | b #0xd8d86
F+d8bb8: 8ae0     | b #0xd8cd0 | b #0xd8cd0
F+d8bba: 0000     | movs r0, r0 | movs r0, r0
```

##### NAND 函数指针调用与错误上报（`F+d8b40..d8bba`）

```text
F+d8b40: 5749     | ldr r1, [pc, #0x15c] | r1=0xc0db2dcc（函数指针槽VA）
F+d8b42: 0298     | ldr r0, [sp, #8] | ldr r0, [sp, #8]
F+d8b44: 0968     | ldr r1, [r1] | ldr r1, [r1]
F+d8b46: 8847     | blx r1 | blx [0xc0db2dcc]（坏块/状态检查）
F+d8b48: 0521     | movs r1, #5 | r1=5；tst r0,#5
F+d8b4a: 0842     | tst r0, r1 | tst r0, r1
F+d8b4c: 0446     | mov r4, r0 | mov r4, r0
F+d8b4e: 13d0     | beq #0xd8b78 | 非0 → 按位上报（d8b50..d8b76）后 b d8dac
F+d8b50: e007     | lsls r0, r4, #0x1f | lsls r0, r4, #0x1f
F+d8b52: 04d0     | beq #0xd8b5e | beq #0xd8b5e
F+d8b54: 5348     | ldr r0, [pc, #0x14c] | ldr r0, [pc, #0x14c]
F+d8b56: 0299     | ldr r1, [sp, #8] | ldr r1, [sp, #8]
F+d8b58: 72f122fd | bl #0x24b5a0 | bl #0x24b5a0
F+d8b5c: 08e0     | b #0xd8b70 | b #0xd8b70
F+d8b5e: a007     | lsls r0, r4, #0x1e | lsls r0, r4, #0x1e
F+d8b60: 02d5     | bpl #0xd8b68 | bpl #0xd8b68
F+d8b62: 5148     | ldr r0, [pc, #0x144] | ldr r0, [pc, #0x144]
F+d8b64: 0299     | ldr r1, [sp, #8] | ldr r1, [sp, #8]
F+d8b66: 01e0     | b #0xd8b6c | b #0xd8b6c
F+d8b68: 5048     | ldr r0, [pc, #0x140] | ldr r0, [pc, #0x140]
F+d8b6a: 0299     | ldr r1, [sp, #8] | ldr r1, [sp, #8]
F+d8b6c: 72f118fd | bl #0x24b5a0 | bl #0x24b5a0
F+d8b70: 4f48     | ldr r0, [pc, #0x13c] | ldr r0, [pc, #0x13c]
F+d8b72: 72f115fd | bl #0x24b5a0 | bl #0x24b5a0
F+d8b76: 19e1     | b #0xd8dac | b #0xd8dac
F+d8b78: 4e49     | ldr r1, [pc, #0x138] | r1=0xc0db2df8（函数指针槽VA）
F+d8b7a: 0298     | ldr r0, [sp, #8] | ldr r0, [sp, #8]
F+d8b7c: 0968     | ldr r1, [r1] | ldr r1, [r1]
F+d8b7e: 8847     | blx r1 | blx [0xc0db2df8]（擦除/准备）
F+d8b80: 041e     | subs r4, r0, #0 | subs r4, r0, #0
F+d8b82: 06da     | bge #0xd8b92 | r4=r0；<0 → d8b84 打印错误 + "Try to program..."
F+d8b84: 4c48     | ldr r0, [pc, #0x130] | ldr r0, [pc, #0x130]
F+d8b86: 0299     | ldr r1, [sp, #8] | ldr r1, [sp, #8]
F+d8b88: 72f10afd | bl #0x24b5a0 | bl #0x24b5a0
F+d8b8c: 4ba0     | adr r0, #0x12c | r0="Try to program..."（d8cbc）
F+d8b8e: 72f107fd | bl #0x24b5a0 | bl #0x24b5a0
F+d8b92: 0020     | movs r0, #0 | movs r0, #0
F+d8b94: 0190     | str r0, [sp, #4] | str r0, [sp, #4]
F+d8b96: 4148     | ldr r0, [pc, #0x104] | ldr r0, [pc, #0x104]
F+d8b98: c16b     | ldr r1, [r0, #0x3c] | ldr r1, [r0, #0x3c]
F+d8b9a: 0029     | cmp r1, #0 | cmp [0xc0db23b0+0x3c],#0
F+d8b9c: 0bd9     | bls #0xd8bb6 | bls #0xd8bb6
F+d8b9e: 02e0     | b #0xd8ba6 | b #0xd8ba6
F+d8ba0: 44e1     | b #0xd8e2c | b #0xd8e2c
F+d8ba2: 2ee1     | b #0xd8e02 | b #0xd8e02
F+d8ba4: 2be1     | b #0xd8dfe | b #0xd8dfe
F+d8ba6: 0498     | ldr r0, [sp, #0x10] | cmp r5,[sp+0x10] 页循环门槛
F+d8ba8: 8542     | cmp r5, r0 | cmp r5, r0
F+d8baa: 05d9     | bls #0xd8bb8 | bls #0xd8bb8
F+d8bac: 0498     | ldr r0, [sp, #0x10] | ldr r0, [sp, #0x10]
F+d8bae: 0390     | str r0, [sp, #0xc] | str r0, [sp, #0xc]
F+d8bb0: 8fe0     | b #0xd8cd2 | b #0xd8cd2
F+d8bb2: 99e0     | b #0xd8ce8 | b #0xd8ce8
F+d8bb4: 03e1     | b #0xd8dbe | b #0xd8dbe
F+d8bb6: e6e0     | b #0xd8d86 | b #0xd8d86
F+d8bb8: 8ae0     | b #0xd8cd0 | b #0xd8cd0
```

##### NAND 写-读-校验循环与出口码映射（`F+d8cd0..d8e02`）

```text
F+d8cd0: 0395     | str r5, [sp, #0xc] | str r5, [sp, #0xc]
F+d8cd2: a24b     | ldr r3, [pc, #0x288] | BL 25671a(sp+0x183c,1,[sp+0xc],...) 写页
F+d8cd4: 0898     | ldr r0, [sp, #0x20] | ldr r0, [sp, #0x20]
F+d8cd6: 039a     | ldr r2, [sp, #0xc] | ldr r2, [sp, #0xc]
F+d8cd8: 6b44     | add r3, sp, r3 | add r3, sp, r3
F+d8cda: 0121     | movs r1, #1 | movs r1, #1
F+d8cdc: 1b6d     | ldr r3, [r3, #0x50] | ldr r3, [r3, #0x50]
F+d8cde: 7df11cfd | bl #0x25671a | bl #0x25671a
F+d8ce2: 0399     | ldr r1, [sp, #0xc] | ldr r1, [sp, #0xc]
F+d8ce4: 8842     | cmp r0, r1 | cmp 实读页数,[sp+0xc]
F+d8ce6: 02d0     | beq #0xd8cee | 不等 → r4=~8=-9（d8ce8）
F+d8ce8: 0824     | movs r4, #8 | movs r4, #8
F+d8cea: e443     | mvns r4, r4 | mvns r4, r4
F+d8cec: 67e0     | b #0xd8dbe | b #0xd8dbe
F+d8cee: 9c48     | ldr r0, [pc, #0x270] | ldr r0, [pc, #0x270]
F+d8cf0: 416b     | ldr r1, [r0, #0x34] | ldr r1, [r0, #0x34]
F+d8cf2: 0398     | ldr r0, [sp, #0xc] | ldr r0, [sp, #0xc]
F+d8cf4: 78f196ee | blx #0x251a24 | blx 0x251a24（向上对齐页数）
F+d8cf8: 0029     | cmp r1, #0 | cmp r1, #0
F+d8cfa: 0646     | mov r6, r0 | mov r6, r0
F+d8cfc: 00d0     | beq #0xd8d00 | beq #0xd8d00
F+d8cfe: 761c     | adds r6, r6, #1 | adds r6, r6, #1
F+d8d00: 984b     | ldr r3, [pc, #0x260] | r3=0xc0db2de4（写函数指针槽）
F+d8d02: 0222     | movs r2, #2 | movs r2, #2
F+d8d04: 089f     | ldr r7, [sp, #0x20] | ldr r7, [sp, #0x20]
F+d8d06: 0092     | str r2, [sp] | str r2, [sp]
F+d8d08: 1c68     | ldr r4, [r3] | ldr r4, [r3]
F+d8d0a: 0298     | ldr r0, [sp, #8] | ldr r0, [sp, #8]
F+d8d0c: 0199     | ldr r1, [sp, #4] | ldr r1, [sp, #4]
F+d8d0e: 3b46     | mov r3, r7 | mov r3, r7
F+d8d10: 3246     | mov r2, r6 | mov r2, r6
F+d8d12: a047     | blx r4 | blx r4 → 写入（失败打印 "program failed. <block %d, page %d, pages %d>" d8f68）
F+d8d14: 041e     | subs r4, r0, #0 | subs r4, r0, #0
F+d8d16: 06da     | bge #0xd8d26 | bge #0xd8d26
F+d8d18: 0299     | ldr r1, [sp, #8] | ldr r1, [sp, #8]
F+d8d1a: 019a     | ldr r2, [sp, #4] | ldr r2, [sp, #4]
F+d8d1c: 92a0     | adr r0, #0x248 | adr r0, #0x248
F+d8d1e: 3346     | mov r3, r6 | mov r3, r6
F+d8d20: 72f13efc | bl #0x24b5a0 | bl #0x24b5a0
F+d8d24: 4be0     | b #0xd8dbe | b #0xd8dbe
F+d8d26: 9c4b     | ldr r3, [pc, #0x270] | r3=0xc0db2de0（读函数指针槽）
F+d8d28: 0222     | movs r2, #2 | movs r2, #2
F+d8d2a: 069f     | ldr r7, [sp, #0x18] | ldr r7, [sp, #0x18]
F+d8d2c: 0092     | str r2, [sp] | str r2, [sp]
F+d8d2e: 1c68     | ldr r4, [r3] | ldr r4, [r3]
F+d8d30: 0298     | ldr r0, [sp, #8] | ldr r0, [sp, #8]
F+d8d32: 0199     | ldr r1, [sp, #4] | ldr r1, [sp, #4]
F+d8d34: 3b46     | mov r3, r7 | mov r3, r7
F+d8d36: 3246     | mov r2, r6 | mov r2, r6
F+d8d38: a047     | blx r4 | blx r4 → 读回（失败打印 "read failed. <block %d, page %d, pages %d>" d8f9c）
F+d8d3a: 041e     | subs r4, r0, #0 | subs r4, r0, #0
F+d8d3c: 06da     | bge #0xd8d4c | bge #0xd8d4c
F+d8d3e: 0299     | ldr r1, [sp, #8] | ldr r1, [sp, #8]
F+d8d40: 019a     | ldr r2, [sp, #4] | ldr r2, [sp, #4]
F+d8d42: 96a0     | adr r0, #0x258 | adr r0, #0x258
F+d8d44: 3346     | mov r3, r6 | mov r3, r6
F+d8d46: 72f12bfc | bl #0x24b5a0 | bl #0x24b5a0
F+d8d4a: 38e0     | b #0xd8dbe | b #0xd8dbe
F+d8d4c: 844f     | ldr r7, [pc, #0x210] | ldr r7, [pc, #0x210]
F+d8d4e: 0898     | ldr r0, [sp, #0x20] | ldr r0, [sp, #0x20]
F+d8d50: 0699     | ldr r1, [sp, #0x18] | ldr r1, [sp, #0x18]
F+d8d52: 7a6b     | ldr r2, [r7, #0x34] | ldr r2, [r7, #0x34]
F+d8d54: 7243     | muls r2, r6, r2 | muls r2, r6, r2
F+d8d56: 52f019fb | bl #0x12b38c | BL 12b38c（写-读-校验三步骤中的比较）
F+d8d5a: 041e     | subs r4, r0, #0 | subs r4, r0, #0
F+d8d5c: 08dd     | ble #0xd8d70 | ble #0xd8d70
F+d8d5e: 0299     | ldr r1, [sp, #8] | ldr r1, [sp, #8]
F+d8d60: 019a     | ldr r2, [sp, #4] | ldr r2, [sp, #4]
F+d8d62: 99a0     | adr r0, #0x264 | r0="check failed. <block %d, page %d, pages %d>"（d8fc8）
F+d8d64: 3346     | mov r3, r6 | mov r3, r6
F+d8d66: 72f11bfc | bl #0x24b5a0 | bl #0x24b5a0
F+d8d6a: 0024     | movs r4, #0 | r4=~0=-1（比较失败）
F+d8d6c: e443     | mvns r4, r4 | mvns r4, r4
F+d8d6e: 26e0     | b #0xd8dbe | b #0xd8dbe
F+d8d70: 0198     | ldr r0, [sp, #4] | r5 -= [sp+0xc]；页计数推进；bls 结束否则 b d8ba6 继续写-读-校验
F+d8d72: 8019     | adds r0, r0, r6 | adds r0, r0, r6
F+d8d74: 0190     | str r0, [sp, #4] | str r0, [sp, #4]
F+d8d76: 0398     | ldr r0, [sp, #0xc] | ldr r0, [sp, #0xc]
F+d8d78: 2d1a     | subs r5, r5, r0 | subs r5, r5, r0
F+d8d7a: 04d0     | beq #0xd8d86 | beq #0xd8d86
F+d8d7c: f86b     | ldr r0, [r7, #0x3c] | ldr r0, [r7, #0x3c]
F+d8d7e: 0199     | ldr r1, [sp, #4] | ldr r1, [sp, #4]
F+d8d80: 8842     | cmp r0, r1 | cmp r0, r1
F+d8d82: 00d9     | bls #0xd8d86 | bls #0xd8d86
F+d8d84: 0fe7     | b #0xd8ba6 | b #0xd8ba6
F+d8d86: 754b     | ldr r3, [pc, #0x1d4] | ldr r3, [pc, #0x1d4]
F+d8d88: 6b44     | add r3, sp, r3 | add r3, sp, r3
F+d8d8a: 5a6f     | ldr r2, [r3, #0x74] | ldr r2, [r3, #0x74]
F+d8d8c: 002a     | cmp r2, #0 | cmp r2, #0
F+d8d8e: 0bd0     | beq #0xd8da8 | beq #0xd8da8
F+d8d90: 0998     | ldr r0, [sp, #0x24] | ldr r0, [sp, #0x24]
F+d8d92: 6423     | movs r3, #0x64 | movs r3, #0x64
F+d8d94: 0999     | ldr r1, [sp, #0x24] | ldr r1, [sp, #0x24]
F+d8d96: 401b     | subs r0, r0, r5 | subs r0, r0, r5
F+d8d98: 5843     | muls r0, r3, r0 | muls r0, r3, r0
F+d8d9a: 78f144ee | blx #0x251a24 | blx #0x251a24
F+d8d9e: 6f4b     | ldr r3, [pc, #0x1bc] | ldr r3, [pc, #0x1bc]
F+d8da0: 6b44     | add r3, sp, r3 | add r3, sp, r3
F+d8da2: 5a6f     | ldr r2, [r3, #0x74] | ldr r2, [r3, #0x74]
F+d8da4: 996f     | ldr r1, [r3, #0x78] | ldr r1, [r3, #0x78]
F+d8da6: 9047     | blx r2 | blx r2
F+d8da8: 002d     | cmp r5, #0 | cmp r5, #0
F+d8daa: 08d0     | beq #0xd8dbe | beq #0xd8dbe
F+d8dac: 029f     | ldr r7, [sp, #8] | ldr r7, [sp, #8]
F+d8dae: 6b4b     | ldr r3, [pc, #0x1ac] | ldr r3, [pc, #0x1ac]
F+d8db0: 7f1c     | adds r7, r7, #1 | adds r7, r7, #1
F+d8db2: 6b44     | add r3, sp, r3 | add r3, sp, r3
F+d8db4: 0297     | str r7, [sp, #8] | str r7, [sp, #8]
F+d8db6: 586c     | ldr r0, [r3, #0x44] | ldr r0, [r3, #0x44]
F+d8db8: b842     | cmp r0, r7 | cmp r0, r7
F+d8dba: 00d9     | bls #0xd8dbe | bls #0xd8dbe
F+d8dbc: c0e6     | b #0xd8b40 | b #0xd8b40
F+d8dbe: 0798     | ldr r0, [sp, #0x1c] | 出口码映射起点（见 3.1 子表）
F+d8dc0: 0028     | cmp r0, #0 | cmp r0, #0
F+d8dc2: 02d0     | beq #0xd8dca | beq #0xd8dca
F+d8dc4: 0121     | movs r1, #1 | movs r1, #1
F+d8dc6: 7cf162ff | bl #0x255c8e | bl #0x255c8e
F+d8dca: 0598     | ldr r0, [sp, #0x14] | ldr r0, [sp, #0x14]
F+d8dcc: 0028     | cmp r0, #0 | cmp r0, #0
F+d8dce: 02d0     | beq #0xd8dd6 | beq #0xd8dd6
F+d8dd0: 0121     | movs r1, #1 | movs r1, #1
F+d8dd2: 7cf15cff | bl #0x255c8e | bl #0x255c8e
F+d8dd6: 2046     | mov r0, r4 | r0=r4；r0+9==0 → r4=~8=-9
F+d8dd8: 0930     | adds r0, #9 | adds r0, #9
F+d8dda: 02d1     | bne #0xd8de2 | bne #0xd8de2
F+d8ddc: 0824     | movs r4, #8 | movs r4, #8
F+d8dde: e443     | mvns r4, r4 | mvns r4, r4
F+d8de0: 0de0     | b #0xd8dfe | b #0xd8dfe
F+d8de2: 2046     | mov r0, r4 | r0+0xb==0 → r4=~0xa=-11
F+d8de4: 0b30     | adds r0, #0xb | adds r0, #0xb
F+d8de6: 02d1     | bne #0xd8dee | bne #0xd8dee
F+d8de8: 0a24     | movs r4, #0xa | movs r4, #0xa
F+d8dea: e443     | mvns r4, r4 | mvns r4, r4
F+d8dec: 07e0     | b #0xd8dfe | b #0xd8dfe
F+d8dee: 002c     | cmp r4, #0 | cmp r4,#0；blt → r4=~5=-6
F+d8df0: 01db     | blt #0xd8df6 | blt #0xd8df6
F+d8df2: 002d     | cmp r5, #0 | cmp r5,#0；!=0 → r4=~5=-6
F+d8df4: 02d0     | beq #0xd8dfc | beq #0xd8dfc
F+d8df6: 0524     | movs r4, #5 | movs r4, #5
F+d8df8: e443     | mvns r4, r4 | mvns r4, r4
F+d8dfa: 00e0     | b #0xd8dfe | b #0xd8dfe
F+d8dfc: 0024     | movs r4, #0 | r4=0（成功）
F+d8dfe: 2046     | mov r0, r4 | mov r0, r4
F+d8e00: 0ce0     | b #0xd8e1c | b #0xd8e1c
```

##### SDMMC 分派（`F+d8e2c..d8f00`）

```text
F+d8e2c: 0328     | cmp r0, #3 | cmp r0,#3（SDMMC 分派）
F+d8e2e: 77d1     | bne #0xd8f20 | !=3 → d8f20
F+d8e30: 4a4b     | ldr r3, [pc, #0x128] | ldr r3, [pc, #0x128]
F+d8e32: 7049     | ldr r1, [pc, #0x1c0] | ldr r1, [pc, #0x1c0]
F+d8e34: 6b44     | add r3, sp, r3 | add r3, sp, r3
F+d8e36: 986c     | ldr r0, [r3, #0x48] | ldr r0, [r3, #0x48]
F+d8e38: 0958     | ldr r1, [r1, r0] | ldr r1, [r1, r0]
F+d8e3a: 6fa0     | adr r0, #0x1bc | r0="program %s to SDMMC ..."（d8ff8）
F+d8e3c: 72f1b0fb | bl #0x24b5a0 | bl #0x24b5a0
F+d8e40: 734b     | ldr r3, [pc, #0x1cc] | ldr r3, [pc, #0x1cc]
F+d8e42: 0a99     | ldr r1, [sp, #0x28] | ldr r1, [sp, #0x28]
F+d8e44: 6b44     | add r3, sp, r3 | add r3, sp, r3
F+d8e46: 9a6c     | ldr r2, [r3, #0x48] | ldr r2, [r3, #0x48]
F+d8e48: 0991     | str r1, [sp, #0x24] | str r1, [sp, #0x24]
F+d8e4a: 0892     | str r2, [sp, #0x20] | str r2, [sp, #0x20]
F+d8e4c: 48f026fd | bl #0x12189c | BL 12189c（SDMMC 准备）
F+d8e50: 424b     | ldr r3, [pc, #0x108] | ldr r3, [pc, #0x108]
F+d8e52: 0546     | mov r5, r0 | mov r5, r0
F+d8e54: 6b44     | add r3, sp, r3 | add r3, sp, r3
F+d8e56: d86c     | ldr r0, [r3, #0x4c] | ldr r0, [r3, #0x4c]
F+d8e58: 48f095fd | bl #0x121986 | BL 121986（SDMMC 写/校验）
F+d8e5c: 3f4b     | ldr r3, [pc, #0xfc] | ldr r3, [pc, #0xfc]
F+d8e5e: 8035     | adds r5, #0x80 | adds r5, #0x80
F+d8e60: 6b44     | add r3, sp, r3 | add r3, sp, r3
F+d8e62: 1d64     | str r5, [r3, #0x40] | str r5, [r3, #0x40]
F+d8e64: a96a     | ldr r1, [r5, #0x28] | ldr r1, [r5, #0x28]
F+d8e66: 089a     | ldr r2, [sp, #0x20] | ldr r2, [sp, #0x20]
F+d8e68: 4843     | muls r0, r1, r0 | muls r0, r1, r0
F+d8e6a: 9042     | cmp r0, r2 | cmp r0, r2
F+d8e6c: 57d3     | blo #0xd8f1e | blo #0xd8f1e
F+d8e6e: 4f01     | lsls r7, r1, #5 | lsls r7, r1, #5
F+d8e70: 0021     | movs r1, #0 | movs r1, #0
F+d8e72: 0591     | str r1, [sp, #0x14] | str r1, [sp, #0x14]
F+d8e74: 0122     | movs r2, #1 | movs r2, #1
F+d8e76: 089c     | ldr r4, [sp, #0x20] | ldr r4, [sp, #0x20]
F+d8e78: 0397     | str r7, [sp, #0xc] | str r7, [sp, #0xc]
F+d8e7a: 0092     | str r2, [sp] | str r2, [sp]
F+d8e7c: 0491     | str r1, [sp, #0x10] | str r1, [sp, #0x10]
F+d8e7e: 0691     | str r1, [sp, #0x18] | str r1, [sp, #0x18]
F+d8e80: 0791     | str r1, [sp, #0x1c] | str r1, [sp, #0x1c]
F+d8e82: 039a     | ldr r2, [sp, #0xc] | ldr r2, [sp, #0xc]
F+d8e84: 2023     | movs r3, #0x20 | movs r3, #0x20
F+d8e86: 06a9     | add r1, sp, #0x18 | add r1, sp, #0x18
F+d8e88: 07a8     | add r0, sp, #0x1c | add r0, sp, #0x1c
F+d8e8a: 7cf1ebfe | bl #0x255c64 | bl #0x255c64
F+d8e8e: 0028     | cmp r0, #0 | cmp r0, #0
F+d8e90: 09db     | blt #0xd8ea6 | blt #0xd8ea6
F+d8e92: 0122     | movs r2, #1 | movs r2, #1
F+d8e94: 0092     | str r2, [sp] | str r2, [sp]
F+d8e96: 039a     | ldr r2, [sp, #0xc] | ldr r2, [sp, #0xc]
F+d8e98: 2023     | movs r3, #0x20 | movs r3, #0x20
F+d8e9a: 04a9     | add r1, sp, #0x10 | add r1, sp, #0x10
F+d8e9c: 05a8     | add r0, sp, #0x14 | add r0, sp, #0x14
F+d8e9e: 7cf1e1fe | bl #0x255c64 | bl #0x255c64
F+d8ea2: 0028     | cmp r0, #0 | cmp r0, #0
F+d8ea4: 02da     | bge #0xd8eac | bge #0xd8eac
F+d8ea6: 0a26     | movs r6, #0xa | movs r6, #0xa
F+d8ea8: f643     | mvns r6, r6 | mvns r6, r6
F+d8eaa: 14e1     | b #0xd90d6 | b #0xd90d6
F+d8eac: 2b4b     | ldr r3, [pc, #0xac] | ldr r3, [pc, #0xac]
F+d8eae: 0021     | movs r1, #0 | movs r1, #0
F+d8eb0: 0091     | str r1, [sp] | str r1, [sp]
F+d8eb2: 6b44     | add r3, sp, r3 | add r3, sp, r3
F+d8eb4: 0c9a     | ldr r2, [sp, #0x30] | ldr r2, [sp, #0x30]
F+d8eb6: 186d     | ldr r0, [r3, #0x50] | ldr r0, [r3, #0x50]
F+d8eb8: 0b46     | mov r3, r1 | mov r3, r1
F+d8eba: 7ef185f9 | bl #0x2571c8 | bl #0x2571c8
F+d8ebe: 061e     | subs r6, r0, #0 | subs r6, r0, #0
F+d8ec0: 14db     | blt #0xd8eec | blt #0xd8eec
F+d8ec2: 0999     | ldr r1, [sp, #0x24] | ldr r1, [sp, #0x24]
F+d8ec4: 0020     | movs r0, #0 | movs r0, #0
F+d8ec6: 0290     | str r0, [sp, #8] | str r0, [sp, #8]
F+d8ec8: 0029     | cmp r1, #0 | cmp r1, #0
F+d8eca: 45d9     | bls #0xd8f58 | bls #0xd8f58
F+d8ecc: 039f     | ldr r7, [sp, #0xc] | ldr r7, [sp, #0xc]
F+d8ece: bc42     | cmp r4, r7 | cmp r4, r7
F+d8ed0: 01d9     | bls #0xd8ed6 | bls #0xd8ed6
F+d8ed2: 039f     | ldr r7, [sp, #0xc] | ldr r7, [sp, #0xc]
F+d8ed4: 00e0     | b #0xd8ed8 | b #0xd8ed8
F+d8ed6: 2746     | mov r7, r4 | mov r7, r4
F+d8ed8: 204b     | ldr r3, [pc, #0x80] | ldr r3, [pc, #0x80]
F+d8eda: 0798     | ldr r0, [sp, #0x1c] | ldr r0, [sp, #0x1c]
F+d8edc: 0121     | movs r1, #1 | movs r1, #1
F+d8ede: 6b44     | add r3, sp, r3 | add r3, sp, r3
F+d8ee0: 3a46     | mov r2, r7 | mov r2, r7
F+d8ee2: 1b6d     | ldr r3, [r3, #0x50] | ldr r3, [r3, #0x50]
F+d8ee4: 7df119fc | bl #0x25671a | bl #0x25671a
F+d8ee8: b842     | cmp r0, r7 | cmp r0, r7
F+d8eea: 02d0     | beq #0xd8ef2 | beq #0xd8ef2
F+d8eec: 0826     | movs r6, #8 | movs r6, #8
F+d8eee: f643     | mvns r6, r6 | mvns r6, r6
F+d8ef0: f1e0     | b #0xd90d6 | b #0xd90d6
F+d8ef2: 1a4b     | ldr r3, [pc, #0x68] | ldr r3, [pc, #0x68]
F+d8ef4: 6b44     | add r3, sp, r3 | add r3, sp, r3
F+d8ef6: 186c     | ldr r0, [r3, #0x40] | ldr r0, [r3, #0x40]
F+d8ef8: 816a     | ldr r1, [r0, #0x28] | ldr r1, [r0, #0x28]
F+d8efa: 3846     | mov r0, r7 | mov r0, r7
F+d8efc: 78f192ed | blx #0x251a24 | blx #0x251a24
```

> 边界：`d8e60..d9116` 为 SDMMC 后续写入/校验与各分支汇总（含 `d8e18 bl #0xd9e1a`、`d8f20`、`d8f58`、`d90d6`、`d9116`），本轮交付核心分派与写-读-校验块，未逐条展开的部分标为【未证】。典型负返回：`~8=-9`（读/定位失败）、`~0xa=-11`（页缓冲分配失败）、`~5=-6`（剩余长度或负返回）、`~2=-3`（CRC 检查失败）、`~0=-1`（长度超 2048 或校验失败）。

### 2.4 `F+0x122c7a..0x122d56`：两次 `25649c` 打开文件并 BL `d9478`

两处调用点原字：`122ca6: b6f7e7fb bl #0xd9478`（`F_122be8`，前置 `122c70: 33f114fc bl #0x25649c`），`122d4e: b6f793fb bl #0xd9478`（`F_122d0e`，前置 `122d2e: 33f1b5fb bl #0x25649c` 与 `122d1c bl #0x257612` stat）。

##### 第一次调用链（122c7a..122d03）（`F+122c7a..122d04`）

```text
F+122c7a: 9865     | str r0, [r3, #0x58] | 保存 fopen 返回句柄 [r3,#0x58]
F+122c7c: 05d1     | bne #0x122c8a | 句柄==0 → fopen failed
F+122c7e: d96d     | ldr r1, [r3, #0x5c] | ldr r1, [r3, #0x5c]
F+122c80: c8a0     | adr r0, #0x320 | r0="%s: fopen failed"（122fa4）
F+122c82: 28f18dfc | bl #0x24b5a0 | bl #0x24b5a0
F+122c86: 2c46     | mov r4, r5 | mov r4, r5
F+122c88: 3ce0     | b #0x122d04 | b #0x122d04
F+122c8a: ffab     | add r3, sp, #0x3fc | add r3, sp, #0x3fc
F+122c8c: 8433     | adds r3, #0x84 | adds r3, #0x84
F+122c8e: 986b     | ldr r0, [r3, #0x38] | ldr r0, [r3, #0x38]
F+122c90: 8033     | adds r3, #0x80 | adds r3, #0x80
F+122c92: 1a68     | ldr r2, [r3] | ldr r2, [r3]
F+122c94: 803b     | subs r3, #0x80 | subs r3, #0x80
F+122c96: 996e     | ldr r1, [r3, #0x68] | ldr r1, [r3, #0x68]
F+122c98: 0192     | str r2, [sp, #4] | str r2, [sp, #4]
F+122c9a: 0091     | str r1, [sp] | str r1, [sp]
F+122c9c: 5c6e     | ldr r4, [r3, #0x64] | ldr r4, [r3, #0x64]
F+122c9e: 0146     | mov r1, r0 | mov r1, r0
F+122ca0: 986d     | ldr r0, [r3, #0x58] | r0=[r3,#0x58] 句柄（d9478 的 r0）
F+122ca2: 1a6e     | ldr r2, [r3, #0x60] | ldr r2, [r3, #0x60]
F+122ca4: 2346     | mov r3, r4 | mov r3, r4
F+122ca6: b6f7e7fb | bl #0xd9478 | BL d9478（第一次调用；实参 r0=句柄, r1=[r3,#0x38], r2=[r3,#0x60], r3=[r3,#0x64]）
F+122caa: 041e     | subs r4, r0, #0 | r4=d9478 返回
F+122cac: 04da     | bge #0x122cb8 | >=0 → 成功路径
F+122cae: ffab     | add r3, sp, #0x3fc | add r3, sp, #0x3fc
F+122cb0: 8433     | adds r3, #0x84 | adds r3, #0x84
F+122cb2: c1a0     | adr r0, #0x304 | r0="%s: firmware program failed"（122fb8）
F+122cb4: d96d     | ldr r1, [r3, #0x5c] | ldr r1, [r3, #0x5c]
F+122cb6: 0de0     | b #0x122cd4 | b #0x122cd4
F+122cb8: 7168     | ldr r1, [r6, #4] | r1=[r6+4]
F+122cba: b2a0     | adr r0, #0x2c8 | r0="%s"（122f84）
F+122cbc: 28f170fc | bl #0x24b5a0 | bl #0x24b5a0
F+122cc0: ffab     | add r3, sp, #0x3fc | add r3, sp, #0x3fc
F+122cc2: 8433     | adds r3, #0x84 | adds r3, #0x84
F+122cc4: 3946     | mov r1, r7 | mov r1, r7
F+122cc6: 986d     | ldr r0, [r3, #0x58] | ldr r0, [r3, #0x58]
F+122cc8: fff770fb | bl #0x1223ac | BL 1223ac（后续处理，内部未证）
F+122ccc: 7168     | ldr r1, [r6, #4] | ldr r1, [r6, #4]
F+122cce: 041e     | subs r4, r0, #0 | subs r4, r0, #0
F+122cd0: 03da     | bge #0x122cda | >=0 → 成功日志
F+122cd2: c0a0     | adr r0, #0x300 | r0="%s failure"（122fd4）
F+122cd4: 28f164fc | bl #0x24b5a0 | bl #0x24b5a0
F+122cd8: 02e0     | b #0x122ce0 | b #0x122ce0
F+122cda: c1a0     | adr r0, #0x304 | r0="%s success"（122fe0）
F+122cdc: 28f160fc | bl #0x24b5a0 | bl #0x24b5a0
F+122ce0: ffab     | add r3, sp, #0x3fc | add r3, sp, #0x3fc
F+122ce2: 8433     | adds r3, #0x84 | adds r3, #0x84
F+122ce4: 986d     | ldr r0, [r3, #0x58] | ldr r0, [r3, #0x58]
F+122ce6: 33f150fc | bl #0x25658a | BL 25658a fclose
F+122cea: 0028     | cmp r0, #0 | cmp r0, #0
F+122cec: 0ada     | bge #0x122d04 | >=0 → 退出
F+122cee: ffab     | add r3, sp, #0x3fc | add r3, sp, #0x3fc
F+122cf0: 8433     | adds r3, #0x84 | adds r3, #0x84
F+122cf2: bea0     | adr r0, #0x2f8 | r0="%s: fclose failed"（122fec）
F+122cf4: d96d     | ldr r1, [r3, #0x5c] | ldr r1, [r3, #0x5c]
F+122cf6: 28f153fc | bl #0x24b5a0 | bl #0x24b5a0
F+122cfa: 7fb0     | add sp, #0x1fc | add sp, #0x1fc
F+122cfc: 7fb0     | add sp, #0x1fc | add sp, #0x1fc
F+122cfe: 3db0     | add sp, #0xf4 | add sp, #0xf4
F+122d00: 2846     | mov r0, r5 | mov r0, r5
F+122d02: f0bd     | pop {r4, r5, r6, r7, pc} | pop {r4, r5, r6, r7, pc}
```

##### 第二次调用链（122d0e..122d56）（`F+122d0e..122d58`）

```text
F+122d0e: ffb5     | push {r0, r1, r2, r3, r4, r5, r6, r7, lr} | F_122d0e 入口 push 9 寄存器
F+122d10: 95b0     | sub sp, #0x54 | sub sp,#0x54；[sp+0x54]=入口r0=路径
F+122d12: 02a9     | add r1, sp, #8 | add r1, sp, #8
F+122d14: 1546     | mov r5, r2 | mov r5, r2
F+122d16: 1e9e     | ldr r6, [sp, #0x78] | ldr r6, [sp, #0x78]
F+122d18: 1598     | ldr r0, [sp, #0x54] | ldr r0, [sp, #0x54]
F+122d1a: 1f46     | mov r7, r3 | mov r7, r3
F+122d1c: 34f179fc | bl #0x257612 | BL 257612 stat(路径, sp+8)
F+122d20: 041e     | subs r4, r0, #0 | subs r4, r0, #0
F+122d22: 02da     | bge #0x122d2a | >=0 → 继续打开
F+122d24: 1599     | ldr r1, [sp, #0x54] | ldr r1, [sp, #0x54]
F+122d26: 8ea0     | adr r0, #0x238 | r0="can't stat firmware file(%s)"（122f60）
F+122d28: 20e0     | b #0x122d6c | b #0x122d6c
F+122d2a: 1598     | ldr r0, [sp, #0x54] | r0=[sp+0x54] 路径
F+122d2c: 9ca1     | adr r1, #0x270 | r1="r"（122fa0）
F+122d2e: 33f1b5fb | bl #0x25649c | BL 25649c fopen(path,"r")
F+122d32: 0400     | movs r4, r0 | r4=句柄
F+122d34: 05d1     | bne #0x122d42 | 句柄!=0 → 调用 d9478
F+122d36: 1599     | ldr r1, [sp, #0x54] | ldr r1, [sp, #0x54]
F+122d38: 9aa0     | adr r0, #0x268 | r0="%s: fopen failed"（122fa4）
F+122d3a: 28f131fc | bl #0x24b5a0 | bl #0x24b5a0
F+122d3e: 641e     | subs r4, r4, #1 | subs r4, r4, #1
F+122d40: 16e0     | b #0x122d70 | b #0x122d70
F+122d42: 0c99     | ldr r1, [sp, #0x30] | ldr r1, [sp, #0x30]
F+122d44: 169a     | ldr r2, [sp, #0x58] | ldr r2, [sp, #0x58]
F+122d46: 2b46     | mov r3, r5 | mov r3, r5
F+122d48: 2046     | mov r0, r4 | r0=r4 句柄（d9478 的 r0）
F+122d4a: 0196     | str r6, [sp, #4] | str r6, [sp, #4]
F+122d4c: 0097     | str r7, [sp] | str r7, [sp]
F+122d4e: b6f793fb | bl #0xd9478 | BL d9478（第二次调用；r1=[sp+0x30], r2=[sp+0x58], r3=r5=入口r2）
F+122d52: 0028     | cmp r0, #0 | cmp r0,#0
F+122d54: 03da     | bge #0x122d5e | >=0 → 成功路径
F+122d56: 1599     | ldr r1, [sp, #0x54] | r1=[sp+0x54] 路径
```

### 2.5 `F+0x15d9ac` 起始段：SDcard update check 路径构造

入口原字：`15d9ac: f0b5 b7b0 0322 34a8 61a1 05f1bcee`；`15da76: 7af7bbfc bl #0xd83f0`（T1 已核）。池 `15db48 = 0xc05ce270` 为运行期名称后缀 VA，内容【未证】。

##### 15d9ac 起始段（构造路径→stat→分配 0x800→fopen）（`F+15d9ac..15da40`）

```text
F+15d9ac: f0b5     | push {r4, r5, r6, r7, lr} | 入口 push {r4,r5,r6,r7,lr}
F+15d9ae: b7b0     | sub sp, #0xdc | sub sp,#0xdc
F+15d9b0: 0322     | movs r2, #3 | r2=3
F+15d9b2: 34a8     | add r0, sp, #0xd0 | r0=sp+0xd0
F+15d9b4: 61a1     | adr r1, #0x184 | r1="A:"（F+15db3c，校准 T1 的 15d93c 笔误）
F+15d9b6: 05f1bcee | blx #0x263730 | blx 263730：拷贝 "A:" 到 sp+0xd0
F+15d9ba: 50f023fe | bl #0x1ae604 | BL 1ae604（取设备/卡类型）
F+15d9be: 604f     | ldr r7, [pc, #0x180] | r7=0xc0a0a200（运行期全局VA）
F+15d9c0: 0028     | cmp r0, #0 | cmp r0, #0
F+15d9c2: 3690     | str r0, [sp, #0xd8] | [sp+0xd8]=设备类型
F+15d9c4: 08db     | blt #0x15d9d8 | <0 → 跳过置位直接 15d9d8
F+15d9c6: 787e     | ldrb r0, [r7, #0x19] | [r7+0x19] |= 1
F+15d9c8: 0121     | movs r1, #1 | movs r1, #1
F+15d9ca: 0022     | movs r2, #0 | movs r2, #0
F+15d9cc: 0843     | orrs r0, r1 | orrs r0, r1
F+15d9ce: 7876     | strb r0, [r7, #0x19] | strb r0, [r7, #0x19]
F+15d9d0: 5c48     | ldr r0, [pc, #0x170] | r0=0xb400000b
F+15d9d2: 0021     | movs r1, #0 | movs r1, #0
F+15d9d4: d7f172f9 | bl #0x334cbc | BL 334cbc
F+15d9d8: 29f190fd | bl #0x2874fc | BL 2874fc → r4
F+15d9dc: 0446     | mov r4, r0 | mov r4, r0
F+15d9de: 29f1a9fd | bl #0x287534 | BL 287534 → r5
F+15d9e2: 0546     | mov r5, r0 | mov r5, r0
F+15d9e4: 29f1bff9 | bl #0x286d66 | BL 286d66 → 盘符字节
F+15d9e8: 30ab     | add r3, sp, #0xc0 | add r3, sp, #0xc0
F+15d9ea: 002c     | cmp r4, #0 | cmp r4, #0
F+15d9ec: 1874     | strb r0, [r3, #0x10] | [sp+0xd0]=盘符字节
F+15d9ee: 05d0     | beq #0x15d9fc | r4∈{0,2,3,6} 门控
F+15d9f0: 022c     | cmp r4, #2 | cmp r4, #2
F+15d9f2: 03d0     | beq #0x15d9fc | beq #0x15d9fc
F+15d9f4: 032c     | cmp r4, #3 | cmp r4, #3
F+15d9f6: 01d0     | beq #0x15d9fc | beq #0x15d9fc
F+15d9f8: 062c     | cmp r4, #6 | cmp r4, #6
F+15d9fa: 6cd1     | bne #0x15dad6 | 不在集合 → 15dad6 跳出
F+15d9fc: 30ab     | add r3, sp, #0xc0 | add r3, sp, #0xc0
F+15d9fe: 4021     | movs r1, #0x40 | r1=0x40
F+15da00: 1e7c     | ldrb r6, [r3, #0x10] | ldrb r6, [r3, #0x10]
F+15da02: 24a8     | add r0, sp, #0x90 | add r0, sp, #0x90
F+15da04: faf0c2ec | blx #0x25838c | blx 25838c 清零 sp+0x90 的 0x40 字节
F+15da08: 4021     | movs r1, #0x40 | movs r1, #0x40
F+15da0a: 14a8     | add r0, sp, #0x50 | add r0, sp, #0x50
F+15da0c: faf0beec | blx #0x25838c | blx 25838c 清零 sp+0x50 的 0x40 字节
F+15da10: 20ab     | add r3, sp, #0x80 | add r3, sp, #0x80
F+15da12: 3a20     | movs r0, #0x3a | 0x3a = ':'
F+15da14: 1e74     | strb r6, [r3, #0x10] | [sp+0x90]=盘符
F+15da16: 0024     | movs r4, #0 | movs r4, #0
F+15da18: 5874     | strb r0, [r3, #0x11] | [sp+0x92]=':'
F+15da1a: 5c20     | movs r0, #0x5c | 0x5c = '\\'
F+15da1c: 9874     | strb r0, [r3, #0x12] | [sp+0x93]='\\'
F+15da1e: 4a49     | ldr r1, [pc, #0x128] | r1=0xc05ce270（运行期名称后缀VA；内容未证）
F+15da20: 24a8     | add r0, sp, #0x90 | add r0, sp, #0x90
F+15da22: fef07dfb | bl #0x25c120 | BL 25c120：拼 <盘符>:\<0xc05ce270> 到 sp+0x90
F+15da26: 02a9     | add r1, sp, #8 | add r1, sp, #8
F+15da28: 24a8     | add r0, sp, #0x90 | add r0, sp, #0x90
F+15da2a: f9f0f2fd | bl #0x257612 | BL 257612 stat(路径, sp+8)
F+15da2e: 0028     | cmp r0, #0 | cmp r0,#0
F+15da30: 71d1     | bne #0x15db16 | 非0 → 15db16（跳过读取检查）
F+15da32: 0121     | movs r1, #1 | movs r1, #1
F+15da34: 01aa     | add r2, sp, #4 | add r2, sp, #4
F+15da36: c902     | lsls r1, r1, #0xb | r1=1<<11=0x800
F+15da38: 0120     | movs r0, #1 | movs r0, #1
F+15da3a: eff005fd | bl #0x24d448 | BL 24d448 分配 0x800 → [sp+4]
F+15da3e: 43a1     | adr r1, #0x10c | r1="r"（15db4c）
```

> 后续：`15da42: f8f02bfd bl #0x25649c`、`15da4e..15da54: 2246/3346/7df1... bl #0x25671a` 读 0x800、`15da5c: 8842 cmp r0,r1` 判读长、`15da72: 0198 ldr r0,[sp,#4]`、`15da76: 7af7bbfc bl #0xd83f0`、`15da7a: 0028 cmp r0,#0`；这一路**只做头检查，不进入 `d9478` 烧录主流程**。

## 3｜完整控制流与错误码表

### 3.1 所有失败分支逐条对照表【已证（原字控制流）】

> `r6` 为主流程 `F+0xd9478` 的返回寄存器；`~N` 为按位取负（如 `~8 = -9`）。日志字符串均为固件原字，不是运行输出。

| # | 阶段 | 触发条件与分支原字 | 失败码 `r6`（`~N` 十进制） | 日志字符串原字（偏移） | 出口行为 |
|---|---|---|---|---|---|
| 1 | 读 0x800 总头 | `d94f8: a042 cmp r0,r4(0x800)`；`d94fc: 0bd0 beq d9516`（`25671a` 返回≠0x800） | `d950e: 0826 movs r6,#8` + `d9510: f643 mvns r6,r6` → `~8 = -9` | `%s: can't read firmware file!`(`d9808`) + `can't read firmware file!`(`d980c`) | `d9512: 00f064fc bl d9dde` 返回 -9 |
| 2 | 型号名／前置门 | `d951a: fef769ff bl d83f0`；`d951e: 0028 cmp r0,#0`；`d9520: 0bd0 beq d953a`（非0）。上游两因：`d83f0` 型号名不匹配（`d8412 blx 24d658`≠0 → `d8422 r0=1`）或 30 项区间非单调/超 `0x10000000`（`d848a bhi`/`d8496 bhs` 落 `d849a r0=1`） | `d9532: 0e26 movs r6,#0xe` + `d9534: f643 mvns r6,r6` → `~0xe = -15` | `%s: firmware header is illegal!`(`d9828`) + `firmware header is illegal!`(`d982c`)；前置门内 `firmware model name doesn't match!`(`d87dc`) | `d9536: 00f052fc bl d9dde` 返回 -15 |
| 3 | 总头 +0x100 魔数 | `d954c: be49 ldr r1,[pc,#0x2f8]` → `0x33219fbd`；`d9568: 8842 cmp r0,r1`；`d956a: 02d0 beq d9572`；不等走 `d956c: 0f26 movs r6,#0xf; d956e: f643 mvns r6,r6; d9570: 95e0 b d969e` | `~0xf = -16`（`d969e` 不跳 `bge`） | `%s: no partition info in firmware!`(`d985c`) + `no partition info in firmware!`(`d9860`) | `d96b2: 00f094fb bl d9dde` 返回 -16 |
| 4 | 15 组差值 code 检查 | `d96bc: fef7f9fe bl d84b2`；`d96c0: 0028 cmp r0,#0`；`d96c4: 07da bge d96d6`（负）。子因：任一 `X[i]>Y[i]` 且 `D[i]≤0xff` → `d8512: ff28 cmp r0,#0xff` 不跳 `d8514: 05d8 bhi d8522`，落 `d8520: 761e subs r6,r6,#1` | `d84b2` 负错误计数 `-k`（k=违规项数） | `%s found in firmware!`(`d880c`)、`%s code is not correct!`(`d8824`)；上层 `%s: payload len error!`(`d9880`) | `d96cc bl 255b48` 后 `d96d2: 75b0 add sp,#0x1d4; d96d4: f0bd pop {r4,r5,r6,r7,pc}` —— **直接早退，绕过 `d9dde`**（不恢复类型表、不释放三缓冲） |
| 5 | CRC 阶段定位/读头 | `d9726 bl 2571c8` 返回<0（`d972c: 09db blt d9742`）；或 `d9738 bl 25671a` 返回≠0x100（`d9740: 03d0 beq d974a`） | `d9742: 0826 movs r6,#8; d9744: f643 mvns r6,r6` → `~8 = -9` | 无（本分支不打 CRC failed 串） | `d9746: 00f04afb bl d9dde` 返回 -9 |
| 6 | CRC 阶段句柄为 0 | `d9764: 719b ldr r3,[sp,#0x1c4]`；`d9768: 002b cmp r3,#0`；`d976a: 0bd1 bne d9784` | 致命中止，不返回 `r6` | `0xc0555a68` / `0xc012a77c` + `r2=0x59`（十进制 **89**） | `d9772 bl 24b5a0` → `24b508` → `24d3f0` → `d9780: 71f15aee blx #0x24b438(r0=0)` |
| 7 | CRC 阶段 `D[i]` 长度 | `d9784: ff20 movs r0,#0xff; d9786: 401c adds r0,r0,#1`(=0x100)；`d9788: 8442 cmp r4,r0`；`d978a: 0bd8 bhi d97a4`（需 `D[i]>0x100`） | 致命中止，不返回 `r6` | `0xc0555a68` / `0xc012a77c` + `r2=0x5a`（十进制 **90**） | `d9792 bl 24b5a0` → `24b508` → `24d3f0` → `d97a0: 71f14aee blx #0x24b438(r0=0)` |
| 8 | 分区头 +0x0c | `d97a4: 1d98 ldr r0,[sp,#0x74]`；`d97a6/a8: subs r4,#0xff; subs r4,r4,#1` → `D[i]-0x100`；`d97aa: a042 cmp r0,r4`；`d97ac: 02d0 beq d97b4` | `d97ae: 0126 movs r6,#1; d97b0: f643 mvns r6,r6` → `~1 = -2` | `%s: CRC check failed!`(`d9cf8`) + `0xc05c00dc - r6*4` + `0xc012a44c` | `d97b2: abe0 b d990c` → `d9928 bl d9dde` 返回 -2 |
| 9 | 分区头 +0x18 魔数 | `d97b4: 464a ldr r2,[pc,#0x118]` → `0xa324eb90`；`d97b8: 9142 cmp r1,r2`；`d97ba: 01d0 beq d97c0` | `d97bc: d617 asrs r6,r2,#0x1f` → `-1` | 同上 | `d97be: a5e0 b d990c` → `d9dde` 返回 -1 |
| 10 | 分区头 +0x04 | `d97c0: 1b99 ldr r1,[sp,#0x6c]`；`d97c2: 0029 cmp r1,#0`；`d97c4: 01d1 bne d97ca` | `d97c6: 0e1f subs r6,r1,#4` → `-4` | 同上 | `d97c8: a0e0 b d990c` → `d9dde` 返回 -4 |
| 11 | 分区头 +0x08 | `d97ca: 1c99 ldr r1,[sp,#0x70]`；`d97cc: 0029 cmp r1,#0`；`d97ce: 02d1 bne d97d6` | `d97d0: 4e1f subs r6,r1,#5` → `-5` | 同上 | `d97d2: 9be0 b d990c` → `d9dde` 返回 -5 |
| 12 | 分区头 +0x00 CRC | `d97de: 62f044fb bl #0x13be6a(handle,A[i]+0x100,D[i]-0x100)`；`d97e4: 8142 cmp r1,r0`；`d97e6: 07d0 beq d97f8` | `d97f2: 0226 movs r6,#2; d97f4: f643 mvns r6,r6` → `~2 = -3` | `verifying image crc ... 0x%x != 0x%x failed!`(`d98d4`) + `%s: CRC check failed!`(`d9cf8`) | `d97f6: 89e0 b d990c` → `d9dde` 返回 -3 |
| 13 | 首分区烧录前置门 | `d9968 bl 25042a`；`d996c: f449` → `0x307`；`d996e: 0842 tst`；`d9970: 05d1 bne`；`d9972: 4006 lsls r0,r0,#0x19; d9974: 03d4 bmi`；`d9976/d9978` 取 `T[0]`；`d997a: 0128 cmp r0,#1; d997c: 2ed1 bne d99dc` | `d99dc: 0026 movs r6,#0; d99de: f643 mvns r6,r6` → `~0 = -1` | `0xc05c00dc - r6*4` 错误串 + `0xc012a44c` | `d99e0: e7e7 b d99b2` 置 `[sp+0x1b0] bit0`，**不调用 `d8934`** |
| 14 | `d8934` 烧录负返回 | 首分区 `d99aa: fef7c3ff bl d8934` → `d99b0: 03da bge`；分区 2..14 `d9aa2: fef747ff bl d8934` → `d9aa8: 27da bge` | `r6 = d8934` 负返回（典型 `-1/~0, -2/~1, -3/~2, -6/~5, -9/~8, -11/~a`） | `0xc05c00dc - r6*4` + `0xc012a44c`；分区循环另打 `%s: %s`(`d9d60`) | 置 `[sp+0x1b0]` 对应 bit、写状态 `[+0x108]=r6`、计数 `[+0x10c]++`；**不中止，继续下一分区** |
| 15 | cmdline 恢复 | 成功分支 `d9bf0: 96f15eea blx #0x2700b0`；`d9bfc bl d7c14`；`d9c12: 002e cmp r6,#0; d9c14: 33da bge d9c7e` | `r6 = d7c14` 负返回 | `Restore cmdline failed!!`(`d9d84`) | `d9c1c: 2fe0 b d9c7e` 继续汇总 |
| 16 | Create 分区状态 | `d9cb4` 起 k=15..19 扫描 `[0xc0db256c+k*20+0x108]`；`d9cc4: 0029 cmp r1,#0; d9cc6: 04da bge d9cd2` | 不改变 `r6` | `Create %s partition failed!!`(`d9db0`)，`r2=name[15]`（`d9ccc: 3a58` 固定 `15<<2=0x3c`） | `d9dd0: 72f1f2fe bl #0x24cbb8(1,...)` → `d9dd4: 03e0 b d9dde` |
| 17 | 回退（非直接返回码） | `d9b5a: 6c99 ldr r1,[sp,#0x1b0]; d9b5c: 0029 cmp r1,#0; d9b5e: 5ed1 bne d9c1e` | 沿用此前 `r6` | 不打 `%s: programmed success!` | `d9c1e` 起仅对 `[0xc0db256c+j*20+0x10c]≥3`（`d9c2e: 0328 cmp r0,#3; d9c30: 22d3 blo`）的项重做 ptb/meta 复位；不恢复 cmdline |

**`d8934` 自身失败码子表【已证】**（`d8dbe..d8dfc` 原字映射）：

| 返回 | `~N` 十进制 | 触发原字 | 语义 |
|---|---|---|---|
| `~8` | -9 | `d89b0: c043 mvns r0,r0`；`d8ce8: 0824 movs r4,#8; d8cea: e443 mvns r4,r4`；`d8dd6: adds r0,#9; d8dda: bne` | `2571c8` 定位失败 / 读长不符 / 读回页数不符 |
| `~0xa` | -11 | `d8b16: 0a24 movs r4,#0xa; d8b18: e443 mvns r4,r4`；`d8ea6: 0a26 movs r6,#0xa; d8ea8: f643 mvns r6,r6`；`d8de2: adds r0,#0xb` | `255c64` 缓冲分配失败 |
| `~5` | -6 | `d8df6: 0524 movs r4,#5; d8df8: e443 mvns r4,r4`（`r4<0` 或 `r5!=0`） | 内部错误或剩余未处理长度非 0 |
| `~2` | -3 | `d8a2e: 0226 movs r6,#2; d8a30: f643 mvns r6,r6`；`d8de2` 分支 | BST 候选 CRC32 不符（`\tcrc32:\t\t0x%x`） |
| `~1` | -2 | `d89dc: 0024 movs r4,#1; d89de: e443 mvns r4,r4` | 目标头解析默认错误码 |
| `~0` | -1 | `d8a82: 2046 mov r0,r4`（`r4=~1`）；`d8a6a bl d93b0`；`d8d6a: 0024 movs r4,#0; d8d6c: e443` | PROM 烧录 / `12b38c` 写-读比较失败 / 长度超 2048 |
| `~0x11` | -18 | `d8974: 1124 movs r4,#0x11; d8976: e443 mvns r4,r4` | `nand dev is NULL`（经 `d93b0` 退出） |

### 3.2 完整控制流图（打开文件 → CRC → 烧录/完成/跳过）

```mermaid
flowchart TD
  A["122c70 / 122d2e / 15da42: 25649c(path, &quot;r&quot;) 打开文件"] --> B["122ca6 / 122d4e: bl d9478 (入口 r0=句柄)"]
  C["15da76: bl d83f0 (仅头检查, 不进 d9478)"] -.-> Z["SDcard update check 终态"]
  B --> D["d9478: push9 + sub sp,#0x1c4; 入口r2 解析模式 0/1/3/4/5; 备份并改写 0xc0db2258[20]"]
  D --> E["d94c8..d94e6: 分配 0x800 / 0x1000 / 0x800 三缓冲"]
  E --> F["d94f2: 25671a 读 0x800 总头"]
  F -->|"!=0x800 (d94fc)"| F1["r6=-9; %s: can't read firmware file! → d9dde"]
  F -->|"==0x800"| G["d951a: bl d83f0 型号名/30项区间前置门"]
  G -->|"非0 (d9520)"| G1["r6=-15; firmware header is illegal! → d9dde"]
  G -->|"0"| H["d954c/d9568: 总头+0x100 == 0x33219fbd ?"]
  H -->|"否 (d956a)"| H1["r6=-16; no partition info in firmware! → d9dde"]
  H -->|"是"| I["d9572 20项循环#1 (T=1/4); d95cc 12项循环#2 (j=3..14); d9622 20项循环#3 (T=2/5, 需 25042a&0x202)"]
  I --> J["d96bc: bl d84b2 15组差值: X=+0x80+i*4 > Y=+i*4; D=X-Y"]
  J -->|"负返回 (d96c4)"| J1["%s: payload len error! 直接 pop 早退 (绕过 d9dde)"]
  J -->|"r7>=0"| K["d96e2 进度回调; d96e6 Start firmware CRC check..."]
  K --> L["d96ea 15项 CRC 循环: D[i]==0 跳过"]
  L --> M["d9726 2571c8 定位 A[i]; d9738 读 0x100 分区头"]
  M -->|"定位/读失败"| M1["r6=-9 → d9dde"]
  M -->|"句柄=0 (d976a)"| M2["0x59 致命中止"]
  M -->|"D[i]≤0x100 (d978a)"| M3["0x5a 致命中止"]
  M --> N["头字段硬条件: +0x0c=D[i]-0x100 / +0x18=0xA324EB90 / +0x04!=0 / +0x08!=0"]
  N -->|"任一失败"| N1["r6=-2/-1/-4/-5 → d990c"]
  N -->|"全通过"| O["d97de: 13be6a(handle, A[i]+0x100, D[i]-0x100) 与头+0x00 比较"]
  O -->|"不等 (d97e6)"| O1["verifying image crc ... failed; r6=-3 → d990c"]
  O -->|"相等"| O2["d9904: verifying image crc ... done → d992c 下一项"]
  N1 --> P["d990c: %s: CRC check failed! + 0xc05c00dc-r6*4 → d9dde 返回 r6"]
  O1 --> P
  O2 -->|"i&lt;15"| L
  O2 -->|"i=15 完成"| Q["d9938 清 15 项激活标记; D[0]==0 或 fail-safe bit31 则跳过首分区"]
  Q --> R["d9968 前置门: 25042a & 0x307 / bit6 / T[0]==1"]
  R -->|"失败"| R1["r6=-1; 置位图 bit0; 不调 d8934"]
  R -->|"通过"| S["d99aa: bl d8934(0, handle, A[0], D[0])"]
  Q -->|"跳过"| T
  S --> T["d99ec 分区循环 r4=2..14: D[r4]==0 跳过; bit31 且 r4∈{2,4,7} 打印 Fail-safe 跳过"]
  T --> U["d9a56 ptb/meta 准备; d9aa2: bl d8934(r4, handle, A[r4], D[r4])"]
  U -->|"r6>=0"| U1["清重试计数; 进度回调; 打印分区成功/错误"]
  U -->|"r6&lt;0"| U2["置错误位图 bit r4; 写状态; 计数+1; 打印 %s: %s; 继续下一分区"]
  U1 --> V
  U2 --> V
  V["d9b38 清未激活项状态; d9b5e 判错误位图 [sp+0x1b0]"]
  V -->|"==0 成功分支"| W["d9b70: %s: programmed success!; ptb/meta 复位; d9bf0 blx 2700b0 cmdline 恢复"]
  V -->|"!=0 回退分支"| X["d9c1e: 仅对 +0x10c>=3 项重初始化 ptb/meta; 不打印成功/不恢复 cmdline"]
  W --> Y["d9c7e 汇总行 + 15 分区状态; 检查 k=15..19 的 +0x108"]
  X --> Y
  Y -->|"存在 &lt;0"| Y1["d9dd0: bl 24cbb8 Create %s partition failed!!"]
  Y -->|"全>=0"| Y2["d9dde: d85cc(0xc) + 恢复类型表 + 释放三缓冲"]
  Y1 --> Y2
  Y2 --> Z2["d9e18: pop 返回 r6"]
```

## 4｜升级包字节布局图（固件条件侧，真实包值【未证】）

### 4.1 `0x800` 总头（`F+0xd94f2` 读入 `[sp+0x1ac]`，共 2048 B）

```text
偏移      长度        内容 / 已证用途                                     依据指令
+0x000    +0x03c     A[0..14]：15×u32 分区映像起始偏移（+i*4）          d84c4..d84e4(Y), d9702..d9726, d974a..d9766, d998e/d9a86
+0x03c    +0x044     【未知】68 B                                       无已证引用
+0x080    +0x03c     E[0..14]：15×u32 分区映像结束偏移（+0x80+i*4）      d84cc/d84d0(X), d84fa cmp, d84fe subs
+0x0bc    +0x044     【未知】68 B                                       无已证引用
+0x100    +0x004     魔数 0x33219fbd（必须相等）                        d954c → 池 d9848; d9568 cmp; d956a beq
+0x104    +0x050     S[i]/V[i]：20×u32（+0x104+i*4, i=0..19）           d9584..d95a0(S, T∈{1,4}); d963e..d965a(V, T∈{2,5})
                     ↳ 其中 +0x124 起同时作 cmdline 恢复源              d9be0..d9bf0: r1=总头+0x124; blx 0x2700b0（语义【未证】）
+0x154    +0x4d0     【未知】0x4d0 B                                    无已证引用
+0x624    (未证长度) 型号名字符串，与 sp+0x198 设备名比较                d8408(lr 0x624), d8410, d8412 blx 0x24d658
                     ↳ 仅当 (入口r2>>8)&0xf == 0 时启用                 d83f2/d83f6/d83fa
+0x625    +0x1db     【未知】0x1db B（含型号名 NUL 终止未证）            无已证引用
```

| 偏移 / 区间 | 长度 | 字段与约束【已证】 | 依据指令（原字） | 状态 |
|---|---|---|---|---|
| `+0x000 + i*4` (i=0..14) | 15×4 B | `A[i]` 分区映像起始偏移；同时是 `d8934` 的 `r2` 与 `2571c8` 的定位值；必须 `A[i] < E[i]` | `d84c4..d84f8`、`d9702..d9726`、`d974a..d9766`、`d9988..d99aa`、`d9a82..d9aa2` | 用途【已证】，实值【未证】 |
| `+0x080 + i*4` (i=0..14) | 15×4 B | `E[i]` 分区映像结束偏移；`D[i]=E[i]-A[i]`；`d84b2` 有效要求 `D[i]>0xff`（`d8514 bhi d8522`），CRC 要求 `D[i]>0x100`（`d978a bhi d97a4`） | `d84cc..d84fe`、`d8512..d8522`、`d9784..d978a` | 条件【已证】，实值【未证】 |
| `+0x000..+0x0bb` 整体 | 30×4 B | `d83f0` 交错读取 `(A[0],E[0],...,A[14],E[14])`，要求每项 `≤0x10000000` 且前缀非递减（非重叠、递增区间） | `d8428..d8476`、`d8478: 1d20 movs r0,#0x1d`、`d848a: 05d8 bhi d8498`、`d8496: 03d2 bhs d84a0` | 约束【已证】，实值【未证】 |
| `+0x100` | 4 B | 魔数 `0x33219fbd`（大端书写为 `bd 9f 21 33`，字面池 `d9848`） | `d954c: be49`、`d9568: 8842 cmp`、`d956a: 02d0 beq` | 魔数【已证】 |
| `+0x104 + i*4` (i=0..19) | 20×4 B | `S[i]`（`T[i]∈{1,4}` 交 `0x251a24(S[i],[0xc0db23b0+0x40],运行偏移,shift)`）；同址 `V[i]`（`T[i]∈{2,5}` 时算 `ceil(V[i]/U)`）；`T[i]` 为全局类型表 `0xc0db2258[i]` | `d9572..d95c4`、`d9630..d9694`、池 `d97fc/d984c/d9858` | 算法【已证】；`T[i]`/`U`/`0x251a24`【条件】 |
| `+0x124` 起 | 未证长度 | 成功分支 cmdline 恢复源：`r1=总头+0x124`、`r0=buf+0x3a2`、`r2=0x3ff`、`r3=0x3a2`、`blx 0x2700b0`；与 `+0x104..+0x153` 重叠 | `d9bde: 684a`、`d9be0..d9bf0` | 引用【已证】；语义/长度【未证】 |
| `+0x624` | 未证长度 | 型号名字符串，比较对象是 `sp+0x198`（`d83f0` 栈上设备名）；门控 `(入口r2>>8)&0xf==0` | `d83f2/d83f6/d83fa`、`d8408/d840a/d8410/d8412` | 偏移/门控【已证】；字符串值【未证】 |
| `+0x03c..+0x07f`、`+0x0bc..+0x0ff`、`+0x154..+0x623`、`+0x625..+0x7ff` | 68+68+0x4d0+0x1db B | **含义未知**：本轮全量指令中未见对这些区间的读取/判定 | — | 【未证】 |

### 4.2 `0x100` 分区映像头（每项 `A[i]` 处读入 `sp+0x68`，共 256 B）

```text
头内偏移    长度     内容 / 已证条件                                      依据指令
+0x00       +0x04    期望 CRC32 = 13be6a(handle, A[i]+0x100, D[i]-0x100)  d97de bl 13be6a; d97e2 ldr r1,[sp,#0x68]; d97e4 cmp
+0x04       +0x04    非 0（==0 → r6=-4）                               d97c0: ldr r1,[sp,#0x6c]; d97c2 cmp; d97c6 subs r6,#4
+0x08       +0x04    非 0（==0 → r6=-5）                               d97ca: ldr r1,[sp,#0x70]; d97cc cmp; d97d0 subs r6,#5
+0x0c       +0x04    == D[i]-0x100，且同时作 CRC 长度 r2              d97a4: ldr r0,[sp,#0x74]; d97a6/a8 subs; d97aa cmp; d97d8 mov r2,r0
+0x10       +0x08    【未知】8 B                                       无已证引用
+0x18       +0x04    魔数 0xa324eb90（池 d98d0: 90 eb 24 a3）          d97b4: 464a ldr r2,[pc,#0x118]; d97b8 cmp; d97bc asrs r6,r2,#0x1f
+0x1c       +0xe4    【未知】228 B                                    无已证引用
+0x100 起   D[i]-0x100 载荷：CRC 覆盖区间 [A[i]+0x100, A[i]+D[i])；随后由 d8934 按类型分派到 PROM/NAND/SDMMC（d89d0/d8a5a/d8aa6/d8e2c）
```

| 头内偏移 | 长度 | 已证条件 | 依据指令 | 状态 |
|---|---|---|---|---|
| `+0x00` | 4 B | 等于 `13be6a` 返回值，否则 `-3` + `verifying image crc ... 0x%x != 0x%x failed!` | `d97de: 62f044fb bl #0x13be6a`、`d97e2: 1a99`、`d97e4: 8142 cmp` | 比较逻辑【已证】；CRC 算法内部【未证】 |
| `+0x04` | 4 B | 非 0，否则 `-4` | `d97c0: 1b99 ldr r1,[sp,#0x6c]`、`d97c2: 0029 cmp #0`、`d97c6: 0e1f subs r6,r1,#4` | 条件【已证】；语义【未证】 |
| `+0x08` | 4 B | 非 0，否则 `-5` | `d97ca: 1c99 ldr r1,[sp,#0x70]`、`d97cc: 0029 cmp #0`、`d97d0: 4e1f subs r6,r1,#5` | 条件【已证】；语义【未证】 |
| `+0x0c` | 4 B | `== D[i]-0x100`，否则 `-2`；并作 CRC 长度 | `d97a4: 1d98 ldr r0,[sp,#0x74]`、`d97aa: a042 cmp r0,r4`、`d97d8: 0246 mov r2,r0` | 双重用途【已证】 |
| `+0x18` | 4 B | `== 0xa324eb90`，否则 `-1` | `d97b4: 464a ldr r2,[pc,#0x118]`（池 `d98d0`）、`d97b8: 9142 cmp`、`d97bc: d617 asrs` | 魔数【已证】 |
| `+0x10..+0x17`、`+0x1c..+0x0ff` | 8+228 B | **含义未知** | — | 【未证】 |

### 4.3 运行期虚拟地址常量（不可当文件偏移）

| VA | 池位置 | 本轮已证用途 |
|---|---|---|
| `0xc0db2258` | `d97fc`/`d9d44`/`da1b4` | 20 字类型表 `T[i]`，模式非0时统一置 1/3/4/5 后恢复 |
| `0xc0db23b0` | `d984c`；`d8934` 内 `d8f60`/`d8c9c` | 20 项结构数组：`+0x40`、`+0x44+i*4` 运行偏移、`+0x94+i*4` 长度、`+0x34/+0x3c` 页参数 |
| `0xc0db2498` | `d9858` | 20 项结构数组：`+0x58` 单元大小 U、`+0x5c+i*4` 起始偏移、`+0x98+i*4` 计数 |
| `0xc0db256c` | `d9d18` | 20 项状态数组（stride `0x14`）：`+0x100` 基址、`+0x104` 激活标记、`+0x108` 状态、`+0x10c` 重试计数 |
| `0xc0db2dcc` | `d9850`；`d8934` 内 `d8ca0` | 15 项循环#2 与 `d8934` 的函数指针槽 |
| `0xc0db2de4` / `0xc0db2de0` / `0xc0db2df8` | `d8f64`/`d8f98`/`d8cb4` | `d8934` NAND 写 / 读 / 状态函数指针槽 |
| `0xc0db25f0` / `0xc0db2570` | `d9800`/`d9804` | 日志缓冲 / `%s` 对象名（运行期字符串内容【未证】） |
| `0xc05c0078` / `0xc05c00dc` | `d98b8`/`d9d1c`/`d9d10` | 分区名表 / 错误串表基址（按 `-r6*4` 索引，表内容【未证】） |
| `0xc012a44c` / `0xc012a460` / `0xc012b73c` / `0xc012b754` / `0xc012b764` / `0xc012b770` / `0xc012a77c` | `d9d14`/`d9d48`/`d9da0`/`d9da4`/`d9da8`/`d9dac`/`d98cc` | 错误/成功/汇总/状态/致命错误格式串 VA（字符串内容【未证】） |
| `0xc0555a68` | `d98c8` | 句柄=0 / `D[i]<=0x100` 致命错误格式 VA |

## 5｜已证／未证边界与离线复核方法

**【已证】**：`d9478..d9e18` 的 874 条指令与 518 B 字面量/字符串原字；所有 `[pc,#imm]`、`adr`、`BL/BLX` 目标；栈帧 `[sp+0x1c4..0x1ec]` 映射；模式表与 20 字类型表保存/恢复；总头 `+0x100=0x33219fbd`、`+0x624` 型号名比较与 `(r1>>8)&0xf` 门控、`+0x104+i*4` 20 项值、`d83f0` 30 项非递减/≤`0x10000000` 约束、`d84b2` 的 `D[i]>0xff` 方向（校准 T5）、分区头 `+0x00/+0x04/+0x08/+0x0c/+0x18=0xa324eb90`、CRC 区间 `[A[i]+0x100, A[i]+D[i])`、`d8934` 四参与负返回码、fail-safe 位、完成/回退与 Create 检查、两处 `122ca6/122d4e` 调用与 `15d9ac` 头检查路径。

**【条件】**：`T[i]` 初值、单元大小 `U`、`0x251a24`/`0xc0db2dcc`/`0x25042a`/`0x13be6a`/`0x25671a`/`0x2571c8`/`0x2700b0`/`0x11ba84`/`0xd85cc` 内在实现、进度回调 `[sp+0x1d0]` 与入口 `r1`/`r2` 实值、错误串表与分区名表内容、`0x59`/`0x5a` 与 `24b438` 的上层解释。

**【未证】**：同版真实升级包中所有字段实值；`0xc0xxxxxx` 等 VA 的装入地址/重定位与运行期字符串内容（含 `0xc05ce270`、`0xc0db2570`）；`d9478` 的上层文件名枚举/用户触发链；成功判据究竟采纳 `r6` 还是 `[sp+0x1b0]`；板上只读回读证据。本文不构成刷写、挂载或恢复依据。

**复核方法（全部可离线重算）**：

```python
import sys, struct; sys.path.insert(0,'analysis/tools/python')
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_LITTLE_ENDIAN
d=open('analysis/j501_parts/A7LS-Firmware.bin','rb').read()
md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_LITTLE_ENDIAN)
for s,e in [(0xd9478,0xd97fa),(0xd9904,0xd9cd4),(0xd9dd0,0xd9e1a)]:
    for i in md.disasm(d[s:e],s): print(f"F+{i.address:x}: {i.bytes.hex()} | {i.mnemonic} {i.op_str}")
```

说明：`d97fa..d9904` 与 `d9cd4..d9dd0` 是字面量池＋字符串区，若把它们并入线性反汇编会产生大量假指令（如 `d97fa: 0000 movs r0,r0`、`d980e: 6e27 movs r7,#0x6e`），本清单按数据段逐字节列出并已校验重建字节与 `[s:e]` 完全一致。
