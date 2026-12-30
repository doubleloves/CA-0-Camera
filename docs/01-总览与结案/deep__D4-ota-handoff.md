# D4｜J501／A7LS：OTA 下载完成 → Bootloader 烧录交接链反编译追查

> **对象**：`analysis/j501_parts/A7LS-Firmware.bin`，48,369,664 B，SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`（本轮只读复算一致）。**对照版**：`A7LS-Firmware-251 (1).zip` 内 `A7LS-Firmware.bin`，47,204,352 B，SHA-256 `b41fb92bc2a11fa3e3a17293f545077ed830040e52abe1f7e1596ad1d79a1374`（一致）。
> **边界**：仅对原片与对照版作只读字节读取、离线 Capstone 5.0.7 Thumb/ARM 反汇编、UBIFS 离线重建证据核对与整数算术；**未运行、加载、仿真任何固件/ARM 代码，未挂载、访问设备、刷写或生成任何镜像，未修改任何已有文件**。输出仅写入本文件。
> **记号**：`F+0x...` 为原片文件内偏移（非运行地址）；`VA 0xc0...` 为固件内运行时虚拟地址常量，不能直接当文件偏移读。Thumb ADR 目标 = `((insn+4)&~3) + imm`（Capstone 的 `imm` 已是字节偏移），PC 相对 LDR 池地址 = `((insn+4)&~3) + imm`。T2 规则 B（PRK `0xad000` 段）：`VA = 文件偏移 + 0xc0052f00`，有效域 `F+[0xad100,0x7d5104) ↔ VA [0xc0100000,0xc0828004)`；Thumb 函数指针带 bit0=1。

---

## 0｜结论速览

| 项目 | 级别 | 核心结论 |
|---|---|---|
| `122c70`／`122d2e` 传给 `25649c` 的路径来源 | **已证** | **不是** `0xc05ce270`、`0xc0db*` 或任何全局槽，而是**调用方入口 `r0`**：`F_122be8` 经 `[r3+0x5c]=[entry_sp-0x24]`，`F_122d0e` 经 `[sp+0x54]=[entry_sp-0x24]`；`0xc05c6410` 只是日志 `%s` 全局指针槽 |
| `0xc05ce270` 的字符串内容 | **条件已证（重大升级）** | 按 T2 规则 B，`0xc05ce270 − 0xc0052f00 = F+0x57b370 = "A7LS-Firmware.bin"`（17 B 含 NUL）；它正是 `15d9ac`、`128f58`、`141cdc`、`141f40` 的固件名后缀 |
| OTA 落盘 → `D:\A7LS-Firmware.bin` 改名 | **已证（原片字节级）** | Linux `/tmp/fuse_d` ↔ `D:\` 映射原字在 `F+0x57b650..0x57b680`、`0x19ff1c`、`0x50f687`；`128f58`／`141cdc` 把 `D:\OTA_A7LS-Firmware.bin` 改名成 `D:\A7LS-Firmware.bin`；`0xc05ce270="A7LS-Firmware.bin"` 是同一后缀 |
| `fwup` 是否触发重启 | **已证：否** | `/usr/bin/fwup` 全 ELF `reboot` 0 命中；收尾 `system` 仅 `rm -f /tmp/fuse_d/OTA_A7LS-Firmware.bin(.tar.gz)`（VA `0x9e00/0x9e0c`）与 IPC 状态上报 |
| 谁发重启命令 | **已证（3 条）** | ① `25048e`（MMIO `0xfee00000` 复位钩子）：`10ae26`（CLI `reboot [yes]`）、`14d28a`（`14d224` 计数≥5 + `14d034` 校验 `D:\A7LS-Firmware.bin` 成功）；② `32071a(3,1)`：`14d634`、`16a2c0`（`MISC_FWUPDATE_OP_DONE_DEL`）；③ Linux `cec_reboot` 经 `/tmp/wifi/ipc.sock` 发 type=7 给 MR（自身无 reboot 系统调用） |
| 谁写/清重启标志 | **部分已证** | `app_misc_fwupdate_start`(14d5f4) 清 `[0xc0ef15e8]=0`、置 `[0xc07fcf48+0x14]` bit0/bit2 并调 `32071a(3,1)`；`16a2ca`/`16a378` 清 `[0xc0fef4a4+4]=0`；**`MISC_FWUPDATE_OP_DONE_DEL, reboot=%d` 所读 `[0xc0fef4a4+4]==1` 的静态写 1 指令在 PRK#4 内 0 命中（断环 D1）** |
| `15d9ac` 与 `122ca6/122d4e` 关系 | **已证：平行，无调用边** | `15d9ac` 仅 `stat`→`fopen`→读 0x800→`15da76 bl #0xd83f0`（型号头检查），之后删除坏包或置调试/状态位；**不调用 `d9478`、`122be8`、`122d0e`**，与 `122ca6/122d4e` 仅在 `d83f0` 与 `0xc05ce270` 上汇合 |
| `1af74a` case 4 与 `122ca6` 关系 | **已证存在调用边；路径实参未证** | `1b370c bl #0x334e8a → 334ebc bl #0x122be8 → 122ca6 bl #0xd9478`；但 `1b370a mov r0,r6` 的 `r6` 来自 `1b3694 ldr r6,[0xc0de9de0+0x20]`（同一槽在 `1b369c` 被 `blx r6` 当函数指针调用），故 `334e8a` 的 `257612` 门能否把它当路径接受**静态未证** |
| **交接链能否在字节层闭合** | **不能（已证断环）** | 已闭合到「Linux 下载解包 → `/tmp/fuse_d`↔`D:` → `D:\OTA_A7LS-Firmware.bin` → 改名为 `D:\A7LS-Firmware.bin` → ITRON `IPC_FWUP_STATUS_FWBINARY_OK` / `fw_upgrade_directly=1`」；**断在「谁把 `D:\A7LS-Firmware.bin` 作为 `r0` 交给 `F_122be8`/`F_122d0e`」以及「谁置 `[0xc0fef4a4+4]=1`、写硬件 reboot-reason 标志并触发进入 Bootloader 升级分支」** |

---

## 1｜逐条反汇编：`F+0x122be8..0x122d60`（两调用者）

### 1.1 栈帧换算与 `25649c` 的 path 实参来源（已证）

**`F_122be8`**（入口 `0x122be8`）：
`122be8: ffb5 push {r0..r7,lr}`（0x24 B）+ `122bea/122bec: ffb0 ffb0`（2×0x1fc）+ `122bee: b9b0 sub sp,#0xe4` ⇒ 帧长 **0x500 B**，`sp = entry_sp − 0x500`。
`122bf4/122bf6: ffab 8433` ⇒ `r3 = sp + 0x3fc + 0x84 = sp + 0x480 = entry_sp − 0x80`。于是：

| 槽 | 对应 | 用途 |
|---|---|---|
| `[r3+0x5c]` = `[entry_sp−0x24]` | 保存的入口 `r0` | **`25649c` 的 path 实参**（`122c6e`）；也是 `122c08/122c7e/122cb4/122cf4` 打印的 `%s` 文件名 |
| `[r3+0x58]` = `[entry_sp−0x28]` | 局部槽 | `122c7a` 存 `25649c` 返回的 FILE 句柄；`122ca0/122cc6/122ce4` 送给 `d9478`/`1223ac`/`25658a` |
| `[r3+0x60]` = `[entry_sp−0x20]` | 保存的入口 `r1` | `122ca2` → `d9478` 的 `r2`（模式选通位 bits8..11，见 §4.4） |
| `[r3+0x64]` = `[entry_sp−0x1c]` | 保存的入口 `r2` | `122c9c/122ca4` → `d9478` 的 `r3` |
| `[r3+0x68]` = `[entry_sp−0x18]` | 保存的入口 `r3` | `122c96/122c9a` → `d9478` 的栈参 `[sp]` |
| `[r3+0x80]` = `[entry_sp]` | 调用方栈参 0 | `122c92/122c98` → `d9478` 的栈参 `[sp+4]` |
| `[r3+0x38]` = `[entry_sp−0x48]` | 局部槽 | `122c8e` → `d9478` 的 `r1`；**本函数内无静态写入点（未初始化局部槽）** |
| `r6` = `0xc05c6410`（`122c28` 池 `122f80`） | 运行时全局指针 | `[r6]`/`[r6+4]` 仅作 `"%s"` 日志实参（`122c2c/122c54/122cb8/122ccc`），**不是路径** |

**`F_122d0e`**（入口 `0x122d0e`）：`ffb5 push {r0..r7,lr}`（0x24）+ `95b0 sub sp,#0x54` ⇒ 帧长 **0x78 B**，`[sp+0x54] = [entry_sp−0x24]` = 保存的入口 `r0` = **`25649c` 的 path**（`122d18/122d2a`），并作 `122d24/122d36/122d56/122d68` 的打印文件名。`122d16: 1e9e ldr r6,[sp,#0x78] = [entry_sp]` 取调用方栈参 0，在 `122d4a` 送作 `d9478` 栈参 `[sp+4]`。`122d42` 的 `r1=[sp+0x30]` 是 **本函数内无静态写入点的局部槽**（`257612` 只把 `r1` 存到 `r4` 且未回写，见 `257612..25763a`），故 `d9478` 的入口 `r1` 静态未定；`r2=[sp+0x58]=入口 r1`（模式选通）、`r3=r5=入口 r2`。

**因此：`25649c` 的文件名／路径既不是 `0xc05ce270`，也不是 `0xc0db*`，而是两个函数各自的入口 `r0`；`0xc05ce270` 是别处（改名与 SD 检查）使用的固件名后缀；`0xc0db*` 家族是 `d9478` 内部的运行时 BSS 结构/函数指针槽（T2 已证无法映射到 PRK#4 文件内字节）。**

### 1.2 `F_122be8` 逐条 hex 字节与指令（`F+0x122be8..0x122d0c`）

```
122be8: ffb5       push     {r0, r1, r2, r3, r4, r5, r6, r7, lr}
122bea: ffb0       sub      sp, #0x1fc
122bec: ffb0       sub      sp, #0x1fc
122bee: b9b0       sub      sp, #0xe4
122bf0: ffa9       add      r1, sp, #0x3fc
122bf2: 9431       adds     r1, #0x94          ; r1=sp+0x490 (=entry_sp-0x70)，恰为清零区末端
122bf4: ffab       add      r3, sp, #0x3fc
122bf6: 8433       adds     r3, #0x84          ; r3=sp+0x480 (=entry_sp-0x80)
122bf8: d86d       ldr      r0, [r3, #0x5c]    ; r0=[entry_sp-0x24]=入口r0=路径
122bfa: 34f10afd   bl       #0x257612          ; stat/check(path, r1)
122bfe: 041e       subs     r4, r0, #0
122c00: 04da       bge      #0x122c0c
122c02: ffab       add      r3, sp, #0x3fc
122c04: 8433       adds     r3, #0x84
122c06: d6a0       adr      r0, #0x358         ; ->F+0x122f60 "can't stat firmware file(%s)"
122c08: d96d       ldr      r1, [r3, #0x5c]    ; 入口r0=路径
122c0a: 27e0       b        #0x122c5c          ; 打印后跳 122d04 返回 r4
122c0c: 9122       movs     r2, #0x91
122c0e: 02af       add      r7, sp, #8
122c10: d200       lsls     r2, r2, #3         ; r2=0x488
122c12: 0021       movs     r1, #0
122c14: 3846       mov      r0, r7
122c16: 28f154ea   blx      #0x24b0c0          ; memset(sp+8, 0, 0x488)
122c1a: 2022       movs     r2, #0x20
122c1c: ffab       add      r3, sp, #0x3fc
122c1e: 8433       adds     r3, #0x84
122c20: 3846       mov      r0, r7
122c22: d96d       ldr      r1, [r3, #0x5c]    ; 入口r0=路径
122c24: 4df144ea   blx      #0x2700b0          ; 路径/设备相关调用
122c28: d54e       ldr      r6, [pc, #0x354]   ; 池122f80=0xc05c6410（日志名全局指针）
122c2a: d6a0       adr      r0, #0x358         ; ->F+0x122f84 "%s"
122c2c: 3168       ldr      r1, [r6]           ; [0xc05c6410]
122c2e: 28f1b7fc   bl       #0x24b5a0          ; printf("%s", ...)
122c32: 2df1fafb   bl       #0x25042a          ; 状态/led 类调用
122c36: 0025       movs     r5, #0
122c38: ed43       mvns     r5, r5             ; r5=-1
122c3a: c107       lsls     r1, r0, #0x1f
122c3c: 0029       cmp      r1, #0
122c3e: 04d1       bne      #0x122c4a
122c40: 8107       lsls     r1, r0, #0x1e
122c42: 06d4       bmi      #0x122c52
122c44: 0006       lsls     r0, r0, #0x18
122c46: 000f       lsrs     r0, r0, #0x1c
122c48: 03d0       beq      #0x122c52
122c4a: 3846       mov      r0, r7
122c4c: fff7b3fd   bl       #0x1227b6          ; 备份/分区映像处理
122c50: 00e0       b        #0x122c54
122c52: 2846       mov      r0, r5             ; -1
122c54: 3168       ldr      r1, [r6]           ; [0xc05c6410]
122c56: 041e       subs     r4, r0, #0
122c58: 03da       bge      #0x122c62
122c5a: cba0       adr      r0, #0x32c         ; ->F+0x122f88 "%s failure\n"
122c5c: 28f1a0fc   bl       #0x24b5a0
122c60: 50e0       b        #0x122d04
122c62: cca0       adr      r0, #0x330         ; ->F+0x122f94 "%s success\n"
122c64: 28f19cfc   bl       #0x24b5a0
122c68: ffab       add      r3, sp, #0x3fc
122c6a: 8433       adds     r3, #0x84          ; r3=entry_sp-0x80
122c6c: cca1       adr      r1, #0x330         ; ->F+0x122fa0 "r"（打开模式）
122c6e: d86d       ldr      r0, [r3, #0x5c]    ; ★ [entry_sp-0x24]=入口r0=路径
122c70: 33f114fc   bl       #0x25649c          ; ★ fopen(path, "r")
122c74: ffab       add      r3, sp, #0x3fc
122c76: 8433       adds     r3, #0x84
122c78: 0028       cmp      r0, #0
122c7a: 9865       str      r0, [r3, #0x58]    ; 存句柄 [entry_sp-0x28]
122c7c: 05d1       bne      #0x122c8a
122c7e: d96d       ldr      r1, [r3, #0x5c]    ; 入口r0=路径
122c80: c8a0       adr      r0, #0x320         ; ->F+0x122fa4 "%s: fopen failed"
122c82: 28f18dfc   bl       #0x24b5a0
122c86: 2c46       mov      r4, r5             ; -1
122c88: 3ce0       b        #0x122d04
122c8a: ffab       add      r3, sp, #0x3fc
122c8c: 8433       adds     r3, #0x84
122c8e: 986b       ldr      r0, [r3, #0x38]    ; [entry_sp-0x48] 未初始化局部 -> d9478.r1
122c90: 8033       adds     r3, #0x80          ; r3=[entry_sp]
122c92: 1a68       ldr      r2, [r3]           ; 调用方栈参0 -> d9478 栈参[sp+4]
122c94: 803b       subs     r3, #0x80
122c96: 996e       ldr      r1, [r3, #0x68]    ; 入口r3 -> d9478 栈参[sp]
122c98: 0192       str      r2, [sp, #4]
122c9a: 0091       str      r1, [sp]
122c9c: 5c6e       ldr      r4, [r3, #0x64]    ; 入口r2
122c9e: 0146       mov      r1, r0
122ca0: 986d       ldr      r0, [r3, #0x58]    ; ★ FILE 句柄 -> d9478.r0
122ca2: 1a6e       ldr      r2, [r3, #0x60]    ; 入口r1（模式位）-> d9478.r2
122ca4: 2346       mov      r3, r4             ; 入口r2 -> d9478.r3
122ca6: b6f7e7fb   bl       #0xd9478           ; ★ BL d9478（第一处）
122caa: 041e       subs     r4, r0, #0
122cac: 04da       bge      #0x122cb8
122cae: ffab       add      r3, sp, #0x3fc
122cb0: 8433       adds     r3, #0x84
122cb2: c1a0       adr      r0, #0x304         ; ->F+0x122fb8 "%s: firmware program failed"
122cb4: d96d       ldr      r1, [r3, #0x5c]    ; 入口r0=路径
122cb6: 0de0       b        #0x122cd4
122cb8: 7168       ldr      r1, [r6, #4]       ; [0xc05c6410+4]
122cba: b2a0       adr      r0, #0x2c8         ; ->F+0x122f84 "%s"
122cbc: 28f170fc   bl       #0x24b5a0
122cc0: ffab       add      r3, sp, #0x3fc
122cc2: 8433       adds     r3, #0x84
122cc4: 3946       mov      r1, r7
122cc6: 986d       ldr      r0, [r3, #0x58]    ; FILE 句柄
122cc8: fff770fb   bl       #0x1223ac          ; 后续处理（内部未证）
122ccc: 7168       ldr      r1, [r6, #4]
122cce: 041e       subs     r4, r0, #0
122cd0: 03da       bge      #0x122cda
122cd2: c0a0       adr      r0, #0x300         ; ->F+0x122fd4 "%s failure"
122cd4: 28f164fc   bl       #0x24b5a0
122cd8: 02e0       b        #0x122ce0
122cda: c1a0       adr      r0, #0x304         ; ->F+0x122fe0 "%s success"
122cdc: 28f160fc   bl       #0x24b5a0
122ce0: ffab       add      r3, sp, #0x3fc
122ce2: 8433       adds     r3, #0x84
122ce4: 986d       ldr      r0, [r3, #0x58]    ; FILE 句柄
122ce6: 33f150fc   bl       #0x25658a          ; fclose
122cea: 0028       cmp      r0, #0
122cec: 0ada       bge      #0x122d04
122cee: ffab       add      r3, sp, #0x3fc
122cf0: 8433       adds     r3, #0x84
122cf2: bea0       adr      r0, #0x2f8         ; ->F+0x122fec "%s: fclose failed"
122cf4: d96d       ldr      r1, [r3, #0x5c]    ; 入口r0=路径
122cf6: 28f153fc   bl       #0x24b5a0
122cfa: 7fb0       add      sp, #0x1fc
122cfc: 7fb0       add      sp, #0x1fc
122cfe: 3db0       add      sp, #0xf4          ; 合计回收 0x4dc
122d00: 2846       mov      r0, r5
122d02: f0bd       pop      {r4, r5, r6, r7, pc}
122d04: 7fb0       add      sp, #0x1fc
122d06: 7fb0       add      sp, #0x1fc
122d08: 3db0       add      sp, #0xf4
122d0a: 2046       mov      r0, r4
122d0c: f0bd       pop      {r4, r5, r6, r7, pc}
```

### 1.3 `F_122d0e` 逐条 hex 字节与指令（`F+0x122d0e..0x122d74`）

```
122d0e: ffb5       push     {r0, r1, r2, r3, r4, r5, r6, r7, lr}
122d10: 95b0       sub      sp, #0x54          ; [sp+0x54]=[entry_sp-0x24]=入口r0=路径
122d12: 02a9       add      r1, sp, #8
122d14: 1546       mov      r5, r2             ; 入口r2
122d16: 1e9e       ldr      r6, [sp, #0x78]    ; [entry_sp]=调用方栈参0
122d18: 1598       ldr      r0, [sp, #0x54]    ; ★ 入口r0=路径
122d1a: 1f46       mov      r7, r3             ; 入口r3
122d1c: 34f179fc   bl       #0x257612          ; stat/check(path, sp+8)
122d20: 041e       subs     r4, r0, #0
122d22: 02da       bge      #0x122d2a
122d24: 1599       ldr      r1, [sp, #0x54]
122d26: 8ea0       adr      r0, #0x238         ; ->F+0x122f60 "can't stat firmware file(%s)"
122d28: 20e0       b        #0x122d6c
122d2a: 1598       ldr      r0, [sp, #0x54]    ; ★ 入口r0=路径
122d2c: 9ca1       adr      r1, #0x270         ; ->F+0x122fa0 "r"
122d2e: 33f1b5fb   bl       #0x25649c          ; ★ fopen(path, "r")
122d32: 0400       movs     r4, r0             ; FILE 句柄
122d34: 05d1       bne      #0x122d42
122d36: 1599       ldr      r1, [sp, #0x54]
122d38: 9aa0       adr      r0, #0x268         ; ->F+0x122fa4 "%s: fopen failed"
122d3a: 28f131fc   bl       #0x24b5a0
122d3e: 641e       subs     r4, r4, #1         ; -1
122d40: 16e0       b        #0x122d70
122d42: 0c99       ldr      r1, [sp, #0x30]    ; 未初始化局部槽 -> d9478.r1
122d44: 169a       ldr      r2, [sp, #0x58]    ; 入口r1（模式位）-> d9478.r2
122d46: 2b46       mov      r3, r5             ; 入口r2 -> d9478.r3
122d48: 2046       mov      r0, r4             ; ★ FILE 句柄 -> d9478.r0
122d4a: 0196       str      r6, [sp, #4]       ; 调用方栈参0 -> d9478 栈参[sp+4]
122d4c: 0097       str      r7, [sp]           ; 入口r3 -> d9478 栈参[sp]
122d4e: b6f793fb   bl       #0xd9478           ; ★ BL d9478（第二处）
122d52: 0028       cmp      r0, #0
122d54: 03da       bge      #0x122d5e
122d56: 1599       ldr      r1, [sp, #0x54]    ; 入口r0=路径
122d58: 97a0       adr      r0, #0x25c         ; ->F+0x122fb8 "%s: firmware program failed"
122d5a: 28f121fc   bl       #0x24b5a0
122d5e: 2046       mov      r0, r4             ; FILE 句柄
122d60: 33f113fc   bl       #0x25658a          ; fclose
122d64: 041e       subs     r4, r0, #0
122d66: 03da       bge      #0x122d70
122d68: 1599       ldr      r1, [sp, #0x54]
122d6a: a0a0       adr      r0, #0x280         ; ->F+0x122fec "%s: fclose failed"
122d6c: 28f118fc   bl       #0x24b5a0
122d70: 19b0       add      sp, #0x64
122d72: 2046       mov      r0, r4
122d74: f0bd       pop      {r4, r5, r6, r7, pc}
```

### 1.4 上层调用者与 path 来源（全 PRK#4 BL 扫描，已证仅 4 处 BL）

| 调用点（原字） | 目标 | 所在函数 | path（入口 `r0`）来源 |
|---|---|---|---|
| `10fe98: 12f0a6fe` | `122be8` | `F+0x10fe28`（CLI `Usage: %s [file]`） | `10fe84: 6468 ldr r4,[r4,#4]` = argv[1] 文件名 + `10fe44` 池 `0x0000ac88` 拼 cwd |
| `14980a: d9f7edf9` | `122be8` | `F+0x1497e0` | `r5 = 本函数入口 r1`；`1497f8 bl 257612(r5,sp+8)` 成功后传入；`r1(模式)=入口 r0` 判定 `==1<<18 ? 0 : 0xc` |
| `334ebc: edf594fe` | `122be8` | `F+0x334e8a` | `r6 = 本函数入口 r0`；`334ea6 bl 257612(r6,sp+8)` 成功后传入；`r1(模式)=r5==1 ? 0 : 0xc`，`r2/r3=[0xc0de99e0+8/+0xc]` |
| `10ff64: 12f0d3fe` | `122d0e` | `F+0x10feb8`（CLI `Usage: %s [file] [nand|sdmmc]`） | `10ff0a: 6668 ldr r6,[r4,#4]` = argv[1] + `10fec8` cwd；前置按 `"nand"`/`"sdmmc"` 分支选目标 |

上层 BL：`14980a ← 26c70a bl #0x1497e0`；`334ebc ← 19090e`、`1b370c`（见 §4.2）；`10fe28`/`10feb8` 无已证直接 BL 调用者（经 CLI 命令表调用，**条件**）。**没有一条静态边把 `0xc05ce270` 或 `0xc0db*` 直接送进 `F_122be8`/`F_122d0e` 的 `r0`。**

### 1.5 `0xc05ce270` 等全局槽的静态解码（关键补正）

按 T2 规则 B（`VA = F + 0xc0052f00`），`0xc05ce270 → F+0x57b370`，原字节：
`0057b370: 41 37 4c 53 2d 46 69 72 6d 77 61 72 65 2e 62 69 |A7LS-Firmware.bi|`
`0057b380: 6e 00 ...` ⇒ **`"A7LS-Firmware.bin"`（17 B 含 NUL）**。该规则已由 `0xc05c0078 → F+0x56d178`（37 项分区名/状态表）、`0xc012xxxx → F+0xd75xxx` 等独立核验（T2 §2.2/§3.2）。**级别：条件已证**（依赖 PRK#4 运行期保持规则 B 映射；不等同于证明板上 MMU 常态）。

`0xc05ce270` 的 6 处池引用与用途：

| 池偏移 | 原字 | 引用上下文 |
|---|---|---|
| `1290d0` | `70 e2 5c c0` | `128fc4 ldr r1,[pc,#0x108]` → `128fc8 bl #0x25c120` 拼 `"D:\"+"A7LS-Firmware.bin"`；`128ff6 bl #0x256666` 把 `D:\OTA_A7LS-Firmware.bin` 改名为它 |
| `141e30` | 同上 | `141d12` → `141d16 bl #0x25c120`；`141d1e bl #0x256666` 同一改名逻辑 |
| `14209c` | 同上 | `141f5e` → `141f62 bl #0x25c120` 构造固件名（OTR 状态处理） |
| `15db48` | 同上 | `15da1e` → `15da22 bl #0x25c120` 拼 `<盘符>:\A7LS-Firmware.bin`（`F_15d9ac`） |
| `16a1b4` / `16a554` | 同上 | `misc_fwupdate` 邻域字池 |

`0xc05c6410`（`122be8` 的 `r6`）：按规则 B 对应 `F+0x573510`，位于 `F+0x573508 "nvd_"`、`F+0x573538 "nvd can't get object"` 之间的数据区；`F+0x573510` 原字为 `05 1d 5b c0 22 1d 5b c0 40 1d 5b c0 ...`，不满足规则 B 的对齐 VA 指针格式。**其运行期 `[r6]`/`[r6+4]` 字符串内容未证**；只能确认 `122c2c`/`122c54`/`122cb8`/`122ccc` 把它们当 `"%s"` 实参。`0xc0db2570`（`d9804`）与 `0xc0db25f0`（`d9800`）按 T2 超出 PRK#4 有效域，是 `d9478` 的运行时对象名/日志缓冲指针，不是路径。

---

## 2｜全片字符串搜索与所有引用点

### 2.1 分区命中计数（全片字节扫描，已证）

| 关键字 | 全片 | PRK#4（`0xad100..0x7d5104`） | UBI 容器（`0x1660900..0x2e20900`，含 405 文件） | 其他 PRK |
|---|---:|---:|---:|---:|
| `OTA_A7LS-Firmware.bin` | 13 | 2：`1290b7`, `141e17` | 11：`2610c56`,`2610c91`,`2610e58`,`2610e84`,`2610f80`,`2610fdf`,`2611136`,`2611170`,`26111ac`,`26111e3`,`2a0bdaa` | 0 |
| `fwver.txt` | 12 | 3：`141b5b`(`A:\fwver.txt`), `14481b`(`D:\fwver.txt`), `513179` | 9：`24eabdb`,`2610a53`,`2610bf3`,`2610c07`,`2610cb7`,`2610cf8`,`2610d11`,`2610fa9`,`2610fbf` | 0 |
| `/tmp/fuse_d` | 118 | 6：`13cd08`,`154e85`,`19ff1c`,`287834`,`50f687`,`57b668` | 112（主要 `/usr/bin/fwup`、`/usr/share/cgi/cgi`、`/usr/bin/cec_wifi_ipc`、脚本） | 0 |
| `reboot`（小写） | 61 | 24（含 `10ae37`,`10b7dc`,`16a51f`,`127178`） | 25（含 `24ea164`,`262e2e4`,`262e313`,`262eb4c`,`2bf3102`） | 12（PRK#1/#5） |
| `fw_upgrade` | 6 | 6：`13a003`,`14225f`,`1b3554`,`1b3a04`,`5069cb`,`51288d` | **0** | 0 |
| `fw_upgrade_complete` | 1 | 1：`1b3a04` | **0** | 0 |
| `fw_upgrade_failed` | 1 | 1：`1b3554` | **0** | 0 |
| `enforce_update` | 1 | 1：`14d0ff`(`D:\enforce_update.txt`) | **0** | 0 |
| `upgrade_flag` | **0** | 0 | 0 | 0 |
| `A7LS-Firmware.bin` | 20 | 7：`1290bb`,`141e1b`,`149498`,`14d12f`,`28eab0`,`28f1eb`,`57b370` | 13（同 `OTA_A7LS` 11 处 + `24eabf1`,`24eac16`） | 0 |
| `MISC_FWUPDATE_OP_DONE` | 2 | 2：`16a504`,`16a534` | 0 | 0 |

### 2.2 PRK#4 侧全部字符串引用点（Thumb ADR / 池，原字核对）

| 字符串 F+偏移 | 原字 | 引用点（原字 → 目标） | 语义 |
|---|---|---|---|
| `122f60` `"can't stat firmware file(%s)"` | `63 61 6e 27 74 ...` | `122c06: d6a0`, `122d26: 8ea0` | `122be8`/`122d0e` stat 失败 |
| `122fa0` `"r"` | `72 00` | `122c6c: cca1`, `122d2c: 9ca1` | `25649c` 打开模式 |
| `122fa4` `"%s: fopen failed"` | — | `122c80: c8a0`, `122d38: 9aa0` | fopen 失败 |
| `122fb8` `"%s: firmware program failed"` | — | `122cb2: c1a0`, `122d58: 97a0` | `d9478` 失败 |
| `122fec` `"%s: fclose failed"` | — | `122cf2: bea0`, `122d6a: a0a0` | fclose 失败 |
| `129074` `"D:\"` | `44 3a 5c 00` | `128f66: 43a1` (`blx 263730`) | 构造 `D:\` |
| `1290b4` `"D:\OTA_A7LS-Firmware.bin"` | `44 3a 5c 4f 54 41 ...` | `128fba: 3ea0`, `128fec: 31a0` (`2d90e8`/`286684`/`256666`) | OTA 包存在性检查 + 改名源 |
| `141e10` `"D:\"` / `141e14` `"D:\OTA_A7LS-Firmware.bin"` | — | `141cec: 48a1`, `141d0c: 41a0` | 同上（第二处改名） |
| `141b58` `"A:\fwver.txt"` | — | `141a1e: a04e` | A: 盘版本文件 |
| `144818` `"D:\fwver.txt"` | — | `144726: a23c`, `14474a: a033` | D: 盘版本文件 |
| `14d0e8` `"D:\enforce_pba.txt"` | — | `14cffe: 3aa0`, `14d0a2: 11a0` | 强制更新标记 |
| `14d0fc` `"D:\enforce_update.txt"` | — | `14d020: 36a2`, `14d0c4: 0da2`；池 `14d804=0xc019fffc`（`14d652`） | 强制更新标记（只检查存在性并打印 `"%s NO EXISTS !!! (%d)"`） |
| `14d12c` `"D:\A7LS-Firmware.bin"` | — | `14d03c: 3ba1` (`blx 263730`) | `14d034` 独立校验路径 |
| `149498` `"A7LS-Firmware.bin"` | — | `14933a: 57a1` (`r2=0x12`) | Boot 上下文文件名 |
| `28eab0` `"A7LS-Firmware.bin"` | — | `28e8f6: 6ea1` | `CEC_Check_Fwupgrade() = FALSE` 邻域 |
| `28f1e8` `"D:\A7LS-Firmware.bin"` | — | `28f064: 60a0` | 升级残留清理列表（含 `D:\badfw.log`） |
| `15db4c` `"r"` / `15db50` `"can't read firmware file!"` / `15db6c` `"firmware header is illegal!"` | — | `15da3e: 43a1`, `15da60: 3ba0`, `15da7e: 3ba0` | `15d9ac` 检查链 |
| `15db88/15dbac/15dbf0/15dc20` `"Nick check SDcard update check ..."` | — | `15da9c`, `15daba`, `15daf4`, `15db26` | 调试字面 |
| `15dbdc` `"D:\badfw.log"` | — | `15dac8: 44a0` | 坏固件诊断日志 |
| `1b352c` `"ERROR: Can not get firmware file name!"` | — | `1b3476: 2da1` | `1af74a` case 4 失败 |
| `1b3554` `"fw_upgrade_failed"` | `66 77 5f 75 70 67 72 ...` | `1b347e: 35a2` (`r1=0x12,r3=7`) | 升级失败上报 |
| `1b3954` `"ERROR: No memory to get firmware file name!"` | — | `1b3586: f3a1` | 内存失败 |
| `1b3988` `"FW name len = %d"` | — | `1b35a2: f9a0` | 文件名长度日志 |
| `1b3a04` `"fw_upgrade_complete"` | `66 77 5f 75 70 67 72 61 64 65 5f 63 6f 6d 70 6c 65 74 65 00` | `1b3732: b4a1` (`r2=0x14,r3=7`, 仅 `r7==0` 成功分支) | 升级完成上报，**非运行输出** |
| `10ae30` `"Usage: reboot [yes]\n"` / `10ae4c` `"rebooting...\r\n\r\n\r\n"` | — | `10ae00: 0ba1`, `10ae1e: 0ba1` | CLI reboot 命令 |
| `10b7dc` `"reboot_from"` / `10b7e8` `"reboot_from "` / `10b7f8` `"wdt\n"` / `10b800` `"chip reset\n"` | — | `10b6f0`, `10b6fa`, `10b70a`, `10b714`；`b4e8c`, `b4e9a`, `b4fb4` | 重启原因诊断 |
| `b4fa4` `"Reboot from "` / `b4f00` `"WDT\n"` / `b50b0` `"Reb flag clear\n"` | — | `b4e8c: 45a1`, `b4e9a: 19a1`, `b4fc2: 3ba1` | 重启原因与标志清除命令 |
| `16a504` `"MISC_FWUPDATE_OP_DONE_DEL, reboot=%d"` | — | `16a290: 9ca1` | 删除 OTA 完成标志并条件重启 |
| `16a534` `"MISC_FWUPDATE_OP_DONE"` | — | `16a2e4: 93a1` | 完成状态处理 |
| `13a003/14224c` `"%s, app_pref_user->fw_upgrade_directly = 1"` | — | `139ee8: a141`, `14213a: 44a1` | 直接升级标志置 1 |
| `141fd4/142008/14203c` `IPC_FWUP_VERSION_CHECK_START` / `_DOWNLOAD_BIN_START` / `_STOP` | — | `141ed0`, `141ee4`, `141ef6` | Linux↔ITRON 升级阶段 |
| `14219c/142208/14222c/14224c/142284` `IPC_FWUP_STATUS_LOAD_FWTAR_DONE` / `FWVERSIONTXT_OK|NG` / `FWBINARY_OK|NG` | — | `1422e4`, `142116`, `142124`, `142130`, `14217a` | 状态机 `1420b0` 分派 |
| `55f4cf` `"LINUX_REBOOT_REQUEST"` / `127162` `"Nick sys crash, linux_reboot_request..."` | — | 池/字池引用见全片扫描 | IPC 重启请求枚举与崩溃日志 |

### 2.3 UBIFS 侧（离线重建 405 文件，与 T7 逐项一致）

`OTA_A7LS-Firmware.bin` 11 处全部来自 `/usr/bin/fwup`（10）与 `/usr/share/cgi/cgi`（1）：核心命令串 `wget http://%s/FWUpgrade/%s%s_OTA_A7LS-Firmware.bin.tar.gz -O /tmp/fuse_d/OTA_A7LS-Firmware.bin.tar.gz &`（`fwup+0x367a = F+0x2610cda`）、`/tmp/fuse_d/fwver.txt` 读写（`fwup+0x33e7 = F+0x2610a47`）、`tar -zxvf /tmp/fuse_d/OTA_A7LS-Firmware.bin.tar.gz -C /tmp/fuse_d`（`fwup+0x3969 = F+0x2610fc9`）、`rm -f /tmp/fuse_d/OTA_A7LS-Firmware.bin(.tar.gz)`（VA `0x9e00/0x9e0c`）。
`/usr/bin/cec_wifi_ipc` 的 `fwup %d %s %s &` → `system`（`F+0x24eab4f`，`4c30` 池 `0x1686f`），及 `killall fwup wget tar` / `rm -f /tmp/fuse_d/fwver.txt ...`（`F+0x24eabb3/0x24eabdb`）。
`/usr/share/cgi/cgi` 的 `CGI_FirmwareUpdate` 上传落盘 `/tmp/fuse_d/OTA_A7LS-Firmware.bin.tar.gz`（`F+0x2a0bdaa`）。
UBIFS 405 文件中 `fw_upgrade`、`fw_upgrade_complete`、`enforce_update`、`upgrade_flag`、`reboot` 命令串（在 `fwup` 内）均 **0 命中**；`reboot` 命中仅为 libc 符号表、`busybox`  applet 表、`/etc/inittab ::ctrlaltdel:/sbin/reboot`、`cec_reboot` 的 `reboot` 字面与 Web 页面文本。

### 2.4 谁写重启标志、谁发重启命令、谁决定进 Bootloader 升级分支

**(a) 重启标志／状态位写入（已证部分）**

- `F+0x14d5f4 app_misc_fwupdate_start()`（逐条原字见下）写 3 处：
  `14d604: 794c ldr r4,=0xc0ef15ec`；`14d60c: 2060 str r0,[r4]`（`0xc01bcf7b` = Thumb 指针 → `F+0x16a07a misc_fwupdate_func`）；`14d610: 6060 str r0,[r4,#4]`（`0xc01be239`）；**`14d612: 7848 ldr r0,=0xc0ef15e4; 14d60a: movs r6,#0; 14d614: 4660 str r6,[r0,#4]` ⇒ `[0xc0ef15e8]=0`**（正是 `16a29e` 的门控字节）；`14d616..14d62e` 置 `[0xc07fcf48+0x14]` 的 bit0 与 bit2（bit2 正是 `16a2a8` 的门控位）。随后 `14d634: d3f171f8 bl #0x32071a`（`r0=3,r1=1`），`14d640: 9847 blx r3`（`misc_fwupdate_func(5,0,0)`）。
- `F+0x16a26a: 5069 ldr r0,[r2,#0x14]; 0843 orrs r0,#0x80; 5061 str r0,[r2,#0x14]`（`0xc07fcf48+0x14` bit7）；`16a2f6: 0843 orrs r0,#4; 5061 str r0,[r2,#0x14]`（bit2）；`16a2ca` 与 `16a378: 6249 ldr r1,=0xc0fef4a4; 0020 movs r0,#0; 4860 str r0,[r1,#4]` **清** `[0xc0fef4a4+4]`。
- `F+0x14d224` 计数器 `[0xc0ef15e4]`（byte）每调用 +1，`==4` 时置 `[app_pref_user+0xa0+6]=1` 并 `bl 1952fc`；`>=5` 时调 `14d034` 校验 `D:\A7LS-Firmware.bin`（`d84b2` 15 组检查），通过后 `d823a` + **`14d28a bl #0x25048e`**。
- `F+0x1f6628`（CLI `Reb flag clear` `b4fc8` 调用）：`movs r0,#1; str r0,[0xf1170040+0x38]` — 硬件 reboot-reason 标志寄存器写 1；`1f661e` 读回 bit0（`b4e92`/`10b702` 打印 `WDT` 或 `chip reset`）。
- **未证（断环 D1）**：`16a28c` `"MISC_FWUPDATE_OP_DONE_DEL, reboot=%d"` 所要求的 `[0xc0fef4a4+4] == 1` **在 PRK#4 全段字池引用中只有清 0（`16a2ca`/`16a378`），找不到写 1 的指令**。

**(b) 重启命令发出者（已证）**

| 路径 | 原字与指令 | 性质 |
|---|---|---|
| CLI `reboot [yes]` | `10ae00 adr r1,"Usage: reboot [yes]"`；`10ae10 adr r1,"yes"`；`10ae26: 45f132fb bl #0x25048e` | `25048e` 经 `[0xfee00238]`+`0xfee00000` 与 `[0xfee00518]`+`0xfee00000` 调硬件复位钩子 |
| `14d224` enforce 计数路径 | `14d254 bl #0x14d034`（校验 `D:\A7LS-Firmware.bin`），`14d28a: 03f100f9 bl #0x25048e` | 与 (a) 同一硬件复位钩子 |
| `16a28c` `MISC_FWUPDATE_OP_DONE_DEL` | 三条件门 `[0xc0fef4a4+4]==1`、`[0xc0ef15e8]==0`、`[0xc07fcf48+0x14] bit2==1` → `16a2b8 bl #0x285efa(4,0xc01bce2d)`、`16a2c0: b6f12bfa bl #0x32071a (r0=3,r1=1)`、`16a2cc bl #0x288b7a(0)`、`16a2d2 bl #0x1952fc(0)`、`16a2d8 bl #0x24b47c(0x32)`、`16a2dc bl #0x28db14` | 条件重启（条件 1 无静态写入者） |
| `14d5f4 app_misc_fwupdate_start` | `14d634: d3f171f8 bl #0x32071a (r0=3,r1=1)` | 置位后触发复位模式助手 |
| Linux `cec_reboot` | `.rodata` `/tmp/wifi/ipc.sock`；`887c` 主函数写 12 B 消息 `[r4+0]=参数,[r4+4]=7,[r4+8]=0xc` 到 MR；`reboot` 字面存在但未被主函数引用 | 用户态→IPC→MR，非直接 `reboot(2)` |
| `/usr/bin/fwup` | **无 reboot 字符串、无 reboot 调用**；仅 `system("rm -f ...")` 与 `send_fwup_status_to_itron`/`us_connect` | 已证不重启 |

**(c) 谁决定进 Bootloader 升级分支（已证门控链）**

1. Linux 侧：`cec_wifi_ipc` / `CGI_FirmwareUpdate` → `fwup` 下载并 `tar -zxvf` 到 `/tmp/fuse_d/OTA_A7LS-Firmware.bin`，大小校验后仅上报状态。
2. ITRON 侧 `1420b0` 状态机：`IPC_FWUP_STATUS_FWBINARY_OK` 分支（`14212c..14215c`）打印 `app_pref_user->fw_upgrade_directly = 1`、`142148: 0576 strb r5,[r0,#0x18]` 置 `app_pref_user+0x18=1`（**正是 `128fb4` OTA 改名门控**）、`142162 bl #0x1952fc`、`142168 bl #0x24b47c(0x64)`、`14216c bl #0x285df6(1,0xc0194bdd)`；**该分派器内没有 `bl 25048e` 或 `bl 32071a`**。
3. OTA 改名：`132226: f6f797fe bl #0x128f58`（受 `128fb4` 的 `app_pref_user+0x18` 与 `128fb8` 的 `+0x18` 门控）和/或 `141cdc` 把 `D:\OTA_A7LS-Firmware.bin` 改为 `D:\A7LS-Firmware.bin`（`0xc05ce270` 后缀）。
4. 复位后 Bootloader 侧读包门控：`122c7c`/`122d34` `fopen(path,"r")` 非空；`122d22` stat 成功；`d9478` 入口 `r2` bits8..11 决定模式 `1/3/4/5`、读 0x800 总头、`d951a bl #0xd83f0` 型号名检查（非零即 `-15 "firmware header is illegal!"`）、`d8934` PTB/分区分派并写→读→校验；另一路 `14d034` 直接读 `D:\A7LS-Firmware.bin` 并 `14d084 bl #0xd84b2`。
5. **复位原因与 PTB 分支本身无法从原片静态判断**（见 §5.2/§5.3）。

---

## 3｜`F+0x15d9ac` 与 `1af74a` case 4 反编译及其与 `122ca6/122d4e` 的关系

### 3.1 `F+0x15d9ac` 逐条（`F+0x15d9ac..0x15db16`，`15da76 BL d83f0`）

```
15d9ac: f0b5       push     {r4, r5, r6, r7, lr}
15d9ae: b7b0       sub      sp, #0xdc
15d9b0: 0322       movs     r2, #3
15d9b2: 34a8       add      r0, sp, #0xd0
15d9b4: 61a1       adr      r1, #0x184         ; ->F+0x15db3c "A:"
15d9b6: 05f1bcee   blx      #0x263730          ; 拷 "A:" 到 sp+0xd0
15d9ba: 50f023fe   bl       #0x1ae604          ; 取设备/卡类型
15d9be: 604f       ldr      r7, [pc, #0x180]   ; 池15db40=0xc0a0a200
15d9c0: 0028       cmp      r0, #0
15d9c2: 3690       str      r0, [sp, #0xd8]
15d9c4: 08db       blt      #0x15d9d8
15d9c6: 787e       ldrb     r0, [r7, #0x19]
15d9c8: 0121       movs     r1, #1
15d9ca: 0022       movs     r2, #0
15d9cc: 0843       orrs     r0, r1
15d9ce: 7876       strb     r0, [r7, #0x19]    ; [0xc0a0a200+0x19] |= 1
15d9d0: 5c48       ldr      r0, [pc, #0x170]   ; 池15db44=0xb400000b
15d9d2: 0021       movs     r1, #0
15d9d4: d7f172f9   bl       #0x334cbc
15d9d8: 29f190fd   bl       #0x2874fc          ; r4=类型候选
15d9dc: 0446       mov      r4, r0
15d9de: 29f1a9fd   bl       #0x287534          ; r5
15d9e2: 0546       mov      r5, r0
15d9e4: 29f1bff9   bl       #0x286d66          ; 盘符字母
15d9e8: 30ab       add      r3, sp, #0xc0
15d9ea: 002c       cmp      r4, #0
15d9ec: 1874       strb     r0, [r3, #0x10]    ; [sp+0xd0]=盘符字母
15d9ee: 05d0       beq      #0x15d9fc
15d9f0: 022c       cmp      r4, #2
15d9f2: 03d0       beq      #0x15d9fc
15d9f4: 032c       cmp      r4, #3
15d9f6: 01d0       beq      #0x15d9fc
15d9f8: 062c       cmp      r4, #6
15d9fa: 6cd1       bne      #0x15dad6          ; 不在{0,2,3,6}→退出
15d9fc: 30ab       add      r3, sp, #0xc0
15d9fe: 4021       movs     r1, #0x40
15da00: 1e7c       ldrb     r6, [r3, #0x10]
15da02: 24a8       add      r0, sp, #0x90
15da04: faf0c2ec   blx      #0x25838c          ; memset(sp+0x90,0,0x40)
15da08: 4021       movs     r1, #0x40
15da0a: 14a8       add      r0, sp, #0x50
15da0c: faf0beec   blx      #0x25838c
15da10: 20ab       add      r3, sp, #0x80
15da12: 3a20       movs     r0, #0x3a           ; ':'
15da14: 1e74       strb     r6, [r3, #0x10]    ; sp+0x90 = <盘符>
15da16: 0024       movs     r4, #0
15da18: 5874       strb     r0, [r3, #0x11]    ; ':'
15da1a: 5c20       movs     r0, #0x5c           ; '\'
15da1c: 9874       strb     r0, [r3, #0x12]    ; '\'
15da1e: 4a49       ldr      r1, [pc, #0x128]   ; ★ 池15db48=0xc05ce270="A7LS-Firmware.bin"
15da20: 24a8       add      r0, sp, #0x90
15da22: fef07dfb   bl       #0x25c120          ; 拼 <盘符>:\A7LS-Firmware.bin
15da26: 02a9       add      r1, sp, #8
15da28: 24a8       add      r0, sp, #0x90
15da2a: f9f0f2fd   bl       #0x257612          ; stat(路径, sp+8)
15da2e: 0028       cmp      r0, #0
15da30: 71d1       bne      #0x15db16          ; 不存在→15dc74
15da32: 0121       movs     r1, #1
15da34: 01aa       add      r2, sp, #4
15da36: c902       lsls     r1, r1, #0xb        ; 0x800
15da38: 0120       movs     r0, #1
15da3a: eff005fd   bl       #0x24d448          ; 分配 0x800 B -> [sp+4]
15da3e: 43a1       adr      r1, #0x10c         ; ->F+0x15db4c "r"
15da40: 24a8       add      r0, sp, #0x90
15da42: f8f02bfd   bl       #0x25649c          ; fopen(path, "r") -> r6
15da46: 0600       movs     r6, r0
15da48: 24d0       beq      #0x15da94
15da4a: 0122       movs     r2, #1
15da4c: 0198       ldr      r0, [sp, #4]
15da4e: d202       lsls     r2, r2, #0xb        ; 0x800
15da50: 0121       movs     r1, #1
15da52: 3346       mov      r3, r6
15da54: f8f061fe   bl       #0x25671a          ; fread(buf,1,0x800,fp)
15da58: 0121       movs     r1, #1
15da5a: c902       lsls     r1, r1, #0xb
15da5c: 8842       cmp      r0, r1
15da5e: 08d0       beq      #0x15da72
15da60: 3ba0       adr      r0, #0xec          ; ->F+0x15db50 "can't read firmware file!"
15da62: edf09dfd   bl       #0x24b5a0
15da66: 0199       ldr      r1, [sp, #4]
15da68: 0120       movs     r0, #1
15da6a: eff0c5fd   bl       #0x24d5f8          ; free(buf)
15da6e: 0124       movs     r4, #1             ; bBadFile=TRUE
15da70: 0de0       b        #0x15da8e
15da72: 0198       ldr      r0, [sp, #4]
15da74: 0021       movs     r1, #0
15da76: 7af7bbfc   bl       #0xd83f0           ; ★ 型号名/头检查（仅头，不烧录）
15da7a: 0028       cmp      r0, #0
15da7c: 07d0       beq      #0x15da8e          ; 0=通过
15da7e: 3ba0       adr      r0, #0xec          ; ->F+0x15db6c "firmware header is illegal!"
15da80: edf08efd   bl       #0x24b5a0
15da84: 0199       ldr      r1, [sp, #4]
15da86: 0120       movs     r0, #1
15da88: eff0b6fd   bl       #0x24d5f8
15da8c: 0124       movs     r4, #1
15da8e: 3046       mov      r0, r6
15da90: f8f07bfd   bl       #0x25658a          ; fclose
15da94: 0199       ldr      r1, [sp, #4]
15da96: 0120       movs     r0, #1
15da98: eff0aefd   bl       #0x24d5f8
15da9c: 3aa0       adr      r0, #0xe8          ; ->F+0x15db88 "Nick check SDcard update check 1"
15da9e: edf07ffd   bl       #0x24b5a0
15daa2: 2046       mov      r0, r4
15daa4: 0026       movs     r6, #0
15daa6: 224c       ldr      r4, [pc, #0x88]    ; 池15db30=0xc0dfbc78 (app_pref_user)
15daa8: 0128       cmp      r0, #1
15daaa: 08d1       bne      #0x15dabe
15daac: 24a8       add      r0, sp, #0x90
15daae: f8f0a8fd   bl       #0x256602          ; 删除坏固件文件
15dab2: 2068       ldr      r0, [r4]
15dab4: ff30       adds     r0, #0xff
15dab6: 401c       adds     r0, r0, #1
15dab8: 0676       strb     r6, [r0, #0x18]    ; app_pref_user->+0x18=0
15daba: 3ca0       adr      r0, #0xf0          ; ->"Nick check SDcard update check bBadFile == TRUE"
15dabc: 34e0       b        #0x15db28
15dabe: 2068       ldr      r0, [r4]
15dac0: a030       adds     r0, #0xa0
15dac2: 8079       ldrb     r0, [r0, #6]
15dac4: 0028       cmp      r0, #0
15dac6: 32d1       bne      #0x15db2e
15dac8: 44a0       adr      r0, #0x110         ; ->F+0x15dbdc "D:\badfw.log"
15daca: 7bf10dfb   bl       #0x2d90e8          ; 存在性检查
15dace: 0028       cmp      r0, #0
15dad0: 02d0       beq      #0x15dad8
15dad2: 31f1c4fa   bl       #0x28f05e          ; 清理 badfw.log 等
15dad6: d1e0       b        #0x15dc7c          ; 退出
15dad8: 787e       ldrb     r0, [r7, #0x19]
15dada: 444c       ldr      r4, [pc, #0x110]   ; 池15dbec=0xc0dfbc68
15dadc: 0221       movs     r1, #2
15dade: 0843       orrs     r0, r1
15dae0: 7876       strb     r0, [r7, #0x19]    ; [0xc0a0a200+0x19] |= 2
15dae2: 2178       ldrb     r1, [r4]
15dae4: c007       lsls     r0, r0, #0x1f
15dae6: c00f       lsrs     r0, r0, #0x1f
15dae8: 0843       orrs     r0, r1
15daea: 1cd1       bne      #0x15db26
15daec: c9f722fe   bl       #0x127734          ; 检查 [0xc0df717c+0x14]
15daf0: 0028       cmp      r0, #0
15daf2: 18d1       bne      #0x15db26
15daf4: 3ea0       adr      r0, #0xf8          ; ->"Nick check SDcard update check: point A"
15daf6: edf053fd   bl       #0x24b5a0
15dafa: 6846       mov      r0, sp
15dafc: 32f005f9   bl       #0x18fd0a          ; app 表项 getter
15db00: 0098       ldr      r0, [sp]
15db02: 4549       ldr      r1, [pc, #0x114]   ; 池15dc18=0xc05cd150
15db04: 0068       ldr      r0, [r0]
15db06: 0968       ldr      r1, [r1]
15db08: 8842       cmp      r0, r1
15db0a: 05d1       bne      #0x15db18
15db0c: 0a48       ldr      r0, [pc, #0x28]    ; 池15db38=0xc05cd0f8
15db0e: 0068       ldr      r0, [r0]
15db10: c0f1b2f9   bl       #0x31de78
15db14: 04e0       b        #0x15db20
15db16: ade0       b        #0x15dc74
```

**判定（已证）**：`15d9ac` 是一条完整的「SDcard update check」头检查链，与 `122be8`/`122d0e` **平行**：它用同一个 `0xc05ce270="A7LS-Firmware.bin"` 拼 `<盘符>:\A7LS-Firmware.bin`，只 `fread` 0x800 并 `bl #0xd83f0` 做型号名检查，坏文件则删除并清 `app_pref_user+0x18`，好文件则置 `[0xc0a0a200+0x19]` bit1 与点 A/B 调试日志；**全函数无 `bl #0xd9478`、无 `bl #0x122be8`、无 `bl #0x122d0e`、无 `bl #0xd8934`、无重启调用**。全片 BL 扫描 `0x15d9ac` 直接调用者 0 处。

### 3.2 `1af74a` 跳表 case 4 与 `fw_upgrade_complete`（`F+0x1b33ec..0x1b3776`）

跳表索引：`1b33ec: 6878 ldrb r0,[r5,#1]`；`1b33ee: 03a3 adr r3,#0xc` → `F+0x1b33fc`；`1b33f0: 0728 cmp r0,#7`；`1b33f2: 55d2 bhs #0x1b34a0`；`1b33f4: 1b5c ldrb r3,[r3,r0]`；`1b33f6: db18 adds r3,r3,r3`；`1b33f8: 9f44 add pc,r3`。
跳表原字 `F+0x1b33fc`: `52 04 2a 2f 34 52 eb`；目标 = `0x1b33fc + 2*table[i]` ⇒ case0=`1b34a0`, case1=`1b3404`, case2=`1b3450`, case3=`1b345a`, **case4=`1b3464`**（T1 记为 `1b3468`，为其第 2 条指令）, case5=`1b34a0`, case6=`1b35d2`。

case 4 关键逐条（全 hex）：

```
1b3464: 304f       ldr      r7, [pc, #0xc0]    ; 池1b3528=0x00000ea4
1b3466: f421       movs     r1, #0xf4          ; 文件名缓冲上限 244 B
1b3468: 6f44       add      r7, sp, r7         ; r7=sp+0xea4（文件名缓冲）
1b346a: 3846       mov      r0, r7
1b346c: e2f7fbf8   bl       #0x195666          ; 取固件文件名 -> 长度 r6
1b3470: 061e       subs     r6, r0, #0
1b3472: 0eda       bge      #0x1b3492
1b3474: 0120       movs     r0, #1
1b3476: 2da1       adr      r1, #0xb4          ; ->1b352c "ERROR: Can not get firmware file name!"
1b3478: 99f09efb   bl       #0x24cbb8
1b347c: 3a48       ldr      r0, [pc, #0xe8]    ; 池1b3568=0xc0de9f20
1b347e: 35a2       adr      r2, #0xd4          ; ->1b3554 "fw_upgrade_failed"
1b3480: 1221       movs     r1, #0x12
1b3482: 0192       str      r2, [sp, #4]
1b3484: 0091       str      r1, [sp]
1b3486: 4168       ldr      r1, [r0, #4]
1b3488: 0222       movs     r2, #2
1b348a: 8068       ldr      r0, [r0, #8]
1b348c: 0723       movs     r3, #7
1b348e: fef768fb   bl       #0x1b1b62          ; 上报 fw_upgrade_failed
1b3492: 002e       cmp      r6, #0
1b3494: 6bd1       bne      #0x1b356e
1b3496: 0021       movs     r1, #0
1b3498: 2d6a       ldr      r5, [r5, #0x20]    ; [0xc0de9de0+0x20] 函数指针
1b349a: 7420       movs     r0, #0x74
1b349c: 3a46       mov      r2, r7             ; r7=sp+0xea4 文件名
1b349e: 37e4       b        #0x1b2d10          ; 回到主分派
...
1b356e: f849       ldr      r1, [pc, #0x3e0]   ; 池1b3950=0x00000e9c
1b3570: 0122       movs     r2, #1
1b3572: 0092       str      r2, [sp]
1b3574: 6944       add      r1, sp, r1
1b3576: 081d       adds     r0, r1, #4
1b3578: 2023       movs     r3, #0x20
1b357a: 3246       mov      r2, r6
1b357c: a2f072fb   bl       #0x255c64          ; 拷贝/分配文件名串
1b3580: 0028       cmp      r0, #0
1b3582: 0dda       bge      #0x1b35a0
1b3584: 0120       movs     r0, #1
1b3586: f3a1       adr      r1, #0x3cc         ; ->1b3954 "ERROR: No memory to get firmware file name!"
1b3588: 99f016fb   bl       #0x24cbb8
1b358c: fc4a       ldr      r2, [pc, #0x3f0]   ; 池1b3980=0xc0206454
1b358e: fd48       ldr      r0, [pc, #0x3f4]   ; 池1b3984=0xc0de9f20
1b3590: 1221       movs     r1, #0x12
1b3592: 0192       str      r2, [sp, #4]
1b3594: 0091       str      r1, [sp]
1b3596: 4168       ldr      r1, [r0, #4]
1b3598: 0222       movs     r2, #2
1b359a: 8068       ldr      r0, [r0, #8]
1b359c: 0723       movs     r3, #7
1b359e: 76e7       b        #0x1b348e
1b35a0: 3146       mov      r1, r6
1b35a2: f9a0       adr      r0, #0x3e4         ; ->1b3988 "FW name len = %d"
1b35a4: 97f0fcff   bl       #0x24b5a0
1b35a8: fc4b       ldr      r3, [pc, #0x3f0]   ; 池1b399c=0x00000e80
1b35aa: 3146       mov      r1, r6
1b35ac: 6b44       add      r3, sp, r3
1b35ae: 186a       ldr      r0, [r3, #0x20]
1b35b0: e2f759f8   bl       #0x195666          ; 再验文件名长度
1b35b4: f94b       ldr      r3, [pc, #0x3e4]
1b35b6: 2d6a       ldr      r5, [r5, #0x20]    ; [0xc0de9de0+0x20] 函数指针
1b35b8: 0021       movs     r1, #0
1b35ba: 6b44       add      r3, sp, r3
1b35bc: 7420       movs     r0, #0x74
1b35be: 1a6a       ldr      r2, [r3, #0x20]
1b35c0: a847       blx      r5                 ; 传 (0x74, 0, 文件名)
1b35c2: 0121       movs     r1, #1
1b35c4: f54b       ldr      r3, [pc, #0x3d4]
1b35c6: 6b44       add      r3, sp, r3
1b35c8: d869       ldr      r0, [r3, #0x1c]
1b35ca: a2f060fb   bl       #0x255c8e
1b35ce: 00f0d3fd   bl       #0x1b4178
...
1b3688: ce4d       ldr      r5, [pc, #0x338]   ; 池1b39c4=0xc0de9de0
1b368a: a878       ldrb     r0, [r5, #2]
1b368c: 0028       cmp      r0, #0
1b368e: 01d1       bne      #0x1b3694
1b3690: 00f072fd   bl       #0x1b4178
1b3694: 2e6a       ldr      r6, [r5, #0x20]    ; ★ r6=[0xc0de9de0+0x20]
1b3696: 0022       movs     r2, #0
1b3698: 0021       movs     r1, #0
1b369a: 0120       movs     r0, #1
1b369c: b047       blx      r6                 ; ★ 同一 r6 被当函数指针调用
1b369e: 6878       ldrb     r0, [r5, #1]
1b36a0: 0428       cmp      r0, #4
1b36a2: 06d0       beq      #0x1b36b2          ; 保持状态 4 则不写 0
1b36a4: 0020       movs     r0, #0
1b36a6: 6870       strb     r0, [r5, #1]       ; 否则清状态字节
1b36a8: c74a/c849/0520/99f083fa 上报状态 5
1b36b2: dcf7eafa   bl       #0x18fc8a
1b36b6: 0228       cmp      r0, #2 ...（略，设置 rtsp_autostop/streamout_audio）
1b36de: 0020       movs     r0, #0
1b36e0: e7f23eef   blx      #0x49b560
1b36e4: c0a1       adr      r1, #0x300        ; ->"enable"
1b36e6: c2a0       adr      r0, #0x308        ; ->"streamout_audio"
1b36e8: 99f039fe   bl       #0x24d35e
1b36f4: 0120       movs     r0, #1
1b36f6: e7f234ef   blx      #0x49b560
1b36fa: 00f03dfd   bl       #0x1b4178
1b36fe: b14d       ldr      r5, [pc, #0x2c4]  ; 池1b39c4=0xc0de9de0
1b3700: 0420       movs     r0, #4
1b3702: 2870       strb     r0, [r5]           ; ★ 重摆状态机状态字节 [0xc0de9de0]=4
1b3704: ecf722fd   bl       #0x1a014c          ; [0xc0dfbe04]=r0(0)
1b3708: 0021       movs     r1, #0
1b370a: 3046       mov      r0, r6             ; ★ r0 = [0xc0de9de0+0x20]（函数指针槽内容）
1b370c: 81f1bdfb   bl       #0x334e8a          ; ★ 已有 BL 边到 334e8a -> 122be8 -> 122ca6
1b3710: 9c4e       ldr      r6, [pc, #0x270]   ; 池1b3984=0xc0de9f20
1b3712: 0746       mov      r7, r0             ; r7 = 334e8a 返回码
1b3714: 7068       ldr      r0, [r6, #4]
1b3716: 0028       cmp      r0, #0
1b3718: 25d0       beq      #0x1b3766
1b371a: b068       ldr      r0, [r6, #8]
1b371c: 0028       cmp      r0, #0
1b371e: 22d0       beq      #0x1b3766
1b3720: b748       ldr      r0, [pc, #0x2dc]   ; 池1b3a00=0x00000f78
1b3722: 2021       movs     r1, #0x20
1b3724: 6844       add      r0, sp, r0
1b3726: a4f032ee   blx      #0x25838c          ; memset(sp+0xf78,0,0x20)
1b372a: 002f       cmp      r7, #0
1b372c: 06d1       bne      #0x1b373c
1b372e: b448       ldr      r0, [pc, #0x2d0]
1b3730: 1422       movs     r2, #0x14          ; "fw_upgrade_complete" 长 20 B
1b3732: b4a1       adr      r1, #0x2d0         ; ->F+0x1b3a04 "fw_upgrade_complete"
1b3734: 6844       add      r0, sp, r0
1b3736: 9df0b6ec   blx      #0x2510a4          ; memcpy
1b373a: 05e0       b        #0x1b3748
1b373c: b048       ldr      r0, [pc, #0x2c0]
1b373e: 9049       ldr      r1, [pc, #0x240]   ; 池1b3980=0xc0206454 ("fw_upgrade_failed")
1b3740: 1222       movs     r2, #0x12
1b3742: 6844       add      r0, sp, r0
1b3744: 9df0aeec   blx      #0x2510a4
1b3748: ad48       ldr      r0, [pc, #0x2b4]
1b374a: 6844       add      r0, sp, r0
1b374c: 99f0b0fe   bl       #0x24d4b0
1b3750: ab4a       ldr      r2, [pc, #0x2ac]
1b3752: 411c       adds     r1, r0, #1
1b3754: 0091       str      r1, [sp]
1b3756: 6a44       add      r2, sp, r2
1b3758: 0192       str      r2, [sp, #4]
1b375a: 0222       movs     r2, #2
1b375c: b068       ldr      r0, [r6, #8]
1b375e: 7168       ldr      r1, [r6, #4]
1b3760: 0723       movs     r3, #7
1b3762: e2f7f7fc   bl       #0x196154          ; 上报 fw_upgrade_complete / failed
1b3766: 002f       cmp      r7, #0
1b3768: 05d1       bne      #0x1b3776
1b376a: ab48       ldr      r0, [pc, #0x2ac]   ; 池1b3a18=0xc05cd124
1b376c: 0068       ldr      r0, [r0]
```

**判定（已证调用边 + 未证实参）**：`1b370c` 是 `334e8a` 的两个 BL 调用点之一（另为 `19090e`），故确有 `case 4 → 334e8a → 122be8 → 122ca6 → d9478 → d951a bl d83f0` 的静态边；`fw_upgrade_complete` 仅在 `r7==0`（即 `334e8a` 返回 0，意味着 `257612` 与 `122be8` 成功）时上报。但 `1b370a mov r0,r6` 的 `r6` 静态来源是 `1b3694 ldr r6,[0xc0de9de0+0x20]`（同一寄存器在 `1b369c` 被 `blx r6` 当函数指针调用；在 1b35c0/1b180a/1b25fe/1b2990 等处 `+0x20` 槽均以 `blx` 充当回调）。因此**不能断言 `1b370c` 传入的是 `D:\A7LS-Firmware.bin` 或任何具体路径字符串**；必须经板上确认 `[0xc0de9de0+0x20]` 在该执行点的实际值（**条件/未证**）。

### 3.3 `1af74a` 的上层与状态写入者

`1afb5e: 6870 strb r0,[r5,#1]` 写 1（非 4）；`1af74a` 自身入口 `1af76e: 5e4d ldr r5,=0xc0de9de0`。全片 BL 扫描 `1af74a` 仅 `1b33a8: fcf7cff9 bl #0x1af74a`（位于同一大函数内），而 `[0xc0de9de0+1]==4` 的静态写入者**未找到**（除 `1b3702` 写 `[0xc0de9de0+0]=4`，是另一个状态字节）。所以"菜单/插卡/按键 → `[r5+1]=4` → case 4"仍为**条件**。

### 3.4 `d9478` 的模式判定（与 `122ca6`/`122d4e` 的 `r2` 关联）

`d9478` 入口 `ffb5/f1b0 push 9 + sub sp,#0x1c4` ⇒ `[sp+0x1c4]=入口 r0=FILE 句柄`、`[sp+0x1c8]=入口 r1`、`[sp+0x1cc]=入口 r2`。`d948c/d9494/d949e/d94a6` 以入口 `r2` 与 `0x100/0x200/0x400/0x800` 比较，置模式 `1/3/4/5`（否则 0）；`d94b2..d94c6` 把 20 字类型表 `0xc0db2258[i]` 统一改写为该模式并备份；`d94f2 bl #0x25671a(buf,1,0x800,handle)` 读 0x800 总头；`d9518 ldr r1,[sp,#0x1cc]; d951a fef769ff bl #0xd83f0` 型号名检查（非 0 → `-15`）。`122ca6`/`122d4e` 的 `r2` 分别来自 `F_122be8` 入口 `r1`、`F_122d0e` 入口 `r1`，即模式由两者调用方决定（`1497e0`/`334e8a` 常见 0 或 `0xc`，均落在模式 0）。

---

## 4｜交接链闭合判定、精确断点与所需板上证据

### 4.1 已能闭合的字节段（已证 / 条件已证）

```
Linux /usr/bin/fwup (UBIFS)
  wget /tmp/fuse_d/OTA_A7LS-Firmware.bin.tar.gz + fwver.txt <GZIPSIZE>/<BINSIZE>
  tar -zxvf ... -C /tmp/fuse_d  ->  /tmp/fuse_d/OTA_A7LS-Firmware.bin
  [无 reboot；IPC 上报 send_fwup_status_to_itron / pipe%03d]
        │  vffs/ambafs 盘符映射：F+0x57b650 "/tmp/fuse_a/"<->"A:\", "/tmp/fuse_d/"<->"D:\"
        │  F+0x50f687 "mount /tmp/fuse_d d: ambafs"；F+0x19ff1c 同表
        ▼
ITRON/app (PRK#4)
  D:\OTA_A7LS-Firmware.bin
  1420b0 IPC_FWUP_STATUS_FWBINARY_OK -> app_pref_user+0x18=1, fw_upgrade_directly=1
  132226 bl 128f58 (或 141cdc)：D:\OTA_A7LS-Firmware.bin --(0xc05ce270="A7LS-Firmware.bin")--> D:\A7LS-Firmware.bin
        │
        ▼  ★ 断环 B1（无静态指令把该路径送入 122be8/122d0e 的 r0）
Bootloader (PRK#4)
  122be8/122d0e: 25649c(path,"r") -> d9478(FILE*,...,入口r1模式) -> d951a bl d83f0 -> d8934 烧录
```

另已证一条**独立**并行链：`14d224` 计数≥5 → `14d034` 打开 `D:\A7LS-Firmware.bin` → `d84b2` 15 组检查 → `14d28a bl 25048e` 硬件复位；以及 `15d9ac` 的 `<盘符>:\A7LS-Firmware.bin` → `d83f0` 头检查（不烧录）。

### 4.2 精确断点（不能闭合的原因）

| 编号 | 断点位置 | 已证到哪一步 | 缺什么 |
|---|---|---|---|
| **B1（核心）** | `122c6e`/`122d2a` 的 path 实参 | path = `F_122be8`/`F_122d0e` 入口 `r0`；4 个 BL 调用者中，`10fe28`/`10feb8` 来自 CLI 参数，`1497e0` 来自调用者 `r1`，`334e8a` 来自调用者 `r0` | **没有静态边证明 `D:\A7LS-Firmware.bin`（改名结果）被送入这 4 个入口中的任何一个**；`1b370c` 的 `r0=r6` 实为 `[0xc0de9de0+0x20]`（回调槽）。`15d9ac` 虽用 `0xc05ce270`，却不进入 `d9478` |
| **B2（重启标志写 1）** | `16a28c` `"MISC_FWUPDATE_OP_DONE_DEL, reboot=%d"` | `16a298` 读 `[0xc0fef4a4+4]==1`、`16a29e` 读 `[0xc0ef15e8]==0`、`16a2ac` 验 `[0xc07fcf48+0x14] bit2`；`16a2c0 bl 32071a(3,1)` 发复位模式 | `[0xc0fef4a4+4]` 在 PRK#4 中只有清 0（`16a2ca`/`16a378`），**写 1 的指令 0 命中**；`app_misc_fwupdate_start`/`on_message`/`1420b0` 等入口无已证直接 BL 调用者（经函数指针/消息表） |
| **B3（Linux 侧重启触发）** | `/usr/bin/fwup` 结束 | `fwup` 校验通过、`rm -f .tar.gz`、IPC 状态上报完毕 | `fwup` 无 `reboot` 命令/系统调用；`cec_reboot` 仅发 IPC type=7；**谁在收到 `IPC_FWUP_STATUS_FWBINARY_OK` 后决定下发 reboot 命令，未闭合** |
| **B4（复位后 Bootloader 升级分支）** | `d9478`/`d8934` 与物理 PTB | 静态门控：`fopen` 成功、`d83f0` 型号名检查、`d9478` 模式位、`d8934` 写→读→校验 | 复位原因寄存器（`0xf1170040+0x38` bit0，`1f661e`/`1f6628`）、物理 PTB 与哪些 PRK 槽对应 `bst|ptb|bld|pba|pri|bak|lnx`，以及 Bootloader 是否因升级标志而非普通 WDT/按键复位进入烧录分支，**均无法从原片静态判定** |
| **B5（运行期地址/数据）** | `0xc05c6410`、`0xc0db2570`、`0xc0de9de0+0x20`、`[0xc0fef4a4+4]` | `0xc05ce270` 已按规则 B 条件解码；`0xc0db*` 按 T2 属越界 RAM/BSS | 运行期 BSS 初值、MMU 映射是否在启动时重定位、回调槽实际值，均缺板上回读 |

**总判定：交接链不能在字节层闭合。** 已证的是 Linux OTA 下载链、盘符映射、OTA 文件改名链、Bootloader 侧读包/校验/烧录链四段各自的字节级证据，以及 ITRON 状态上报与条件重启门；**缺失的是「改名后的 `D:\A7LS-Firmware.bin` → `122be8`/`122d0e` 的 path 实参」和「OTA 成功 → 重启标志置 1/硬件复位原因 → Bootloader 升级分支」两段因果边**。因此不能据此声称实机 OTA 可完成烧录，更不能作为刷写依据。

### 4.3 需要的最小板上只读证据（非执行/非刷写）

1. **PTB 与分区映射回读**：从板上只读导出物理 PTB 与 BST/PBA 分区内容，确认 10 个 PRK 槽与 `bst|ptb|bld|pba|pri|bak|lnx` 的实际映射及升级目标分区（T4 已证原片 `0x2212a` 只是诊断帮助文本，非真实 PTB）。
2. **重启原因寄存器回读**：读取 `0xf1170040+0x38` bit0（`1f661e` 读，0=`WDT`，1=`chip reset`，`b4e8c`/`10b702` 打印一致）以及 Ambarella 复位状态寄存器（`25048e` 使用的 `0xfee00000` 基 + `0xfee00238`/`0xfee00518` 钩子），判定复位的真实来源。
3. **关键全局槽只读快照**（升级前后各一次，断电/在线调试读取 RAM）：
   - `[0xc0fef4a4+4]`（`reboot=%d` 标志，需确认谁写 1）、`[0xc0ef15e8]`、`[0xc0ef15e4]`、`[0xc07fcf48+0x14]`（bit0/bit2/bit4/bit7）
   - `[0xc0de9de0]`（状态字节，`1b3702` 写 4）、`[0xc0de9de0+1]`（跳表索引，需确认谁写 4）、`[0xc0de9de0+0x20]`（回调/路径争议槽）
   - `0xc05c6410`、`0xc05ce270` 处运行期字符串内容与 MMU 映射表，验证 T2 规则 B 在实机是否仍成立
   - `[0xc0db2258]`、`[0xc0db2570]`、`[0xc0db25f0]` 的 BSS 初值与 `d9478` 入口 `r2` 实值
4. **串口/UART 日志**（只读采集）：观察 `MISC_FWUPDATE_OP_DONE_DEL, reboot=%d`、`IPC_FWUP_STATUS_FWBINARY_OK`、`rename OTA file`、`fw_upgrade_complete`、`%s: firmware program failed`、`can't stat firmware file(%s)` 等是否真实出现，以及出现顺序；注意这些都是固件内条件字面，不是静态运行输出。
5. **文件系统侧只读清单**：重启前后 `/tmp/fuse_d` 下 `OTA_A7LS-Firmware.bin`、`fwver.txt`、`A7LS-Firmware.bin`、`badfw.log`、`enforce_update.txt` 的存在性/大小/时间戳，核对是否完成改名与被读走。

---

## 5｜251 对照版简要核对

251 Bootloader 槽为 `0x36000..0x756104`（载荷 `0x36100`，`L=0x720004`，头 CRC `93fbd84b` 实算一致），与 REF 的 `0xad000` 槽仅 25.55% 字节相同（COMPARE-251-vs-REF.md）。全片扫描：`MISC_FWUPDATE_OP_DONE_DEL, reboot=%d` 在 `0x34c6f4`、`fw_upgrade_complete` 在 `0x3245bc`、`fw_upgrade_failed` 在 `0x32410c`、`Usage: reboot [yes]` 在 `0x93afc`、`reboot_from` 在 `0x944a8`，但 **`enforce_update`、`upgrade_flag` 与 VA 常量 `0xc05ce270`/`0xc0fef4a4`/`0xc0db2570`/`0xc05c6410` 均 0 命中**；251 的 `A7LS-Firmware.bin` 在 `0x366f53`/`0x3c314c`/`0x4fd258`，`OTA_A7LS-Firmware.bin` 在 `0x366f4f`。`/usr/bin/fwup` 两版字节完全一致。故 251 不能用来代替 REF 闭合本链，但佐证 2016 版新增了 `enforce_update`/`SDcard update check` 与 `0xc05ce270` 改名机制，而 `reboot=%d` 与重启诊断体系为两版共有的长期断环。

---

## 6｜复核清单（全部可离线重算）

- 原片 SHA-256 `a83df5f9...268dad`；251 SHA-256 `b41fb92b...a1374`。
- `122c28: d54e` → 池 `122f80 = 0xc05c6410`；`122c6c/122d2c: cca1/9ca1` → `122fa0 = "r"`；`122c6e: d86d` 与 `122d2a: 1598` → 入口 `r0` = 路径。
- `122ca6: b6f7e7fb bl #0xd9478`；`122d4e: b6f793fb bl #0xd9478`；全片 BL 命中仅此 2 处。
- `0xc05ce270 − 0xc0052f00 = 0x57b370`，原字 `41 37 4c 53 2d 46 69 72 6d 77 61 72 65 2e 62 69 6e 00` = `"A7LS-Firmware.bin"`；引用池 `1290d0/141e30/14209c/15db48/16a1b4/16a554`。
- `15da1e: 4a49` → 池 `15db48 = 0xc05ce270`；`15da76: 7af7bbfc bl #0xd83f0`；`d951a: fef769ff bl #0xd83f0`。
- 跳表 `1b33fc` 原字 `52 04 2a 2f 34 52 eb`，case4 → `1b3464`；`1b346c bl #0x195666`；`1b3702: 2870 strb r0=4,[0xc0de9de0]`；`1b370a: 3046 mov r0,r6`；`1b370c: 81f1bdfb bl #0x334e8a`；`1b3732: b4a1 adr r1,"fw_upgrade_complete"`；`334ebc: edf594fe bl #0x122be8`。
- `16a28c: 9c4c ldr r4,=0xc0fef4a4`；`16a2c0: b6f12bfa bl #0x32071a(3,1)`；`16a2ca/16a378` 清 `[r4+4]`；`14d614: 4660 str r6,[0xc0ef15e4+4]`；`14d634: d3f171f8 bl #0x32071a(3,1)`；`14d28a: 03f100f9 bl #0x25048e`；`10ae26: 45f132fb bl #0x25048e`。
- `b4e92: 41f1c4fb bl #0x1f661e`（读 `0xf1170040+0x38` bit0）；`b4fc8: 41f12efb bl #0x1f6628`（写 1）；`25048e` 使用 `0xfee00000` 基与 `[0xfee00238]`/`[0xfee00518]` 钩子。
