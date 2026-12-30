# E2｜槽 0／2／3／7、BIOS 与 BOSS 未读代码语义（只读静态）

**对象**：REF `analysis/j501_parts/A7LS-Firmware.bin`，48,369,664 B（`0x2e21000`），SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`（实算复核一致）；251 `A7LS-Firmware-251 (1).zip!A7LS-Firmware.bin`，47,204,352 B（`0x2d04800`），SHA-256 `b41fb92bc2a11fa3e3a17293f545077ed830040e52abe1f7e1596ad1d79a1374`（实算复核一致）。
**方法／边界**：Python 3.13.14＋Capstone 5.0.7（ARM/Thumb）离线单指令解码、zlib/gzip **内存解压**、整数算术；全程只读原片与对照版，**未运行/加载/仿真固件或 ARM 代码，未挂载/访问设备/刷写/生成镜像，解压 BIOS 未写盘，未修改任何已有报告**。输出仅本文。全文 `F+` 为原片文件偏移，`B+` 为解压 BIOS 内偏移（819,200 B）；`VA` 为依赖 PRK `+0x10` 装入提示的**静态条件地址模型**。
**证据分级**：**【已证】**＝字节＋离线解码当场可复算；**【条件】**＝依赖装入基址／MMU／前级传参假设；**【未证】**＝原片无唯一可证落点或语义未闭合。

## 0｜核心结论速览

| 项 | 结论 | 级别 |
|---|---|---|
| 槽0 `0x900..0x1100` | 全量解码为 **Ambarella A7LS BST 硬件初始化例程库**：ARM `0x900 b #0xc34`→MMU/remap/时钟/SDRAM 控制器（`0x60001000`/`0x60012000`/`0x70170000`）+ 两段 32B/block 搬移；Thumb `0xa0c..0xbc2` 以 `sp=0x10` 读载荷 `+0x50..+0xdc` 参数表写外设寄存器；`0x9b4/0x9bc` **确无静态读取者** | 【已证】字节/指令；【条件】装入地址映射 |
| 槽2 `0x1800` | **Amboot（USB 下载／固件烧录／诊断）ARM 程序**：8 条向量＋完整 `0x21a94` 23 项 CLI 命令表（`diag`/`erase`/`show`/`reboot`/`usbdl`/`xmdl`/…），`F+0xe130..0xe190` 分发 | 【已证】 |
| 槽3/7 `0x23800`/`0xbc5000` | 两载荷**逐字节全同**（73,896 B，CRC32 `0xed301718`），为 **Ambarella A7LS HAL（PIC 库）**：头 `"Ambarella\0"`,`0x37050`,`"a7l\0"`；`F+0x23980` PIC 派发器＋`F+0x23b00` **151 项 `(code_off,name_off)` 跳表** | 【已证】 |
| 槽4 gzip | 解压 819,200 B **Ambarella Persistent BIOS Application（PBA）**：含 `ambsh` CLI 命令名池（73 名）、`firmfl`/`bbt`/`ptb`/`reboot`/`mkboot`/`hotboot` 升级域命令、两条固件升级路径（`Fail-Safe Firmware Update!!` 与 `D://A7LS-Firmware.bin`）；**无静态命令→处理函数表**（运行期 PIC 注册） | 【已证】字符串/路径；【未证】静态命令处理映射 |
| 槽5 BOSS | `F+0x1af74a` 为录像/存储状态机入口，`F+0x1b33fc` 7 项字节跳表，case 4→`F+0x1b3464`（`fw_upgrade_failed` 路径）；`F+0x1b370c`→`0x334e8a`→`0x122be8`→`0xd9478` 升级主链（`fw_upgrade_complete`）；BOSS `ambsh` 静态表 `F+0x56d274` **80 项命令→处理函数**全解；**BOSS 无顶层 `diag`/`erase`/`show`**（属槽2 Amboot） | 【已证】 |

---

## 1｜槽 0 载荷 `F+0x900..0x1100` 全量反汇编与语义

### 1.1 布局、装入模型与寄存器初始化【已证／条件】

PRK 槽0 头 `0x800..0x900`：`ac 3c cb 7e | 00 00 02 00 | 1b 06 e0 07 | 00 00 00 00`（`CRC=0x7ecb3cac`、`L=0x800`、`ver_date=0x07e0061b`、`+0x10=0x0`），`zlib.crc32(ref[0x900:0x1100])==0x7ecb3cac`。载荷 2,048 B 布局：

| 偏移 | 内容 | 说明 |
|---|---|---|
| `0x900..0x904` | `cb 00 00 ea` | ARM `b #0xc34`（跳过参数表／Thumb 块） |
| `0x904..0xa08` | 参数字表（40×u32） | 含 `0x9b4=0x18`、`0x9bc=0x03`；`0x9c0=0x05280100`（与 `0x104c` 同值）；`0xa00=1`、`0xa04=7` |
| `0xa08..0xa0b` | `00 11 11 12` | u32 `0x12110000`，参数表末字（强行按 Thumb 解码为 `asrs r0,r0,#4; asrs r1,r2,#8`，**非真实调用入口**） |
| **`0xa0c..0xbc2`** | **Thumb 初始化块** | `0xa0c: f2 46` `mov sl,lr` 为入口；`0xbc2: 50 47` `bx sl` 返回 |
| `0xbc4..0xc0c` | Thumb 字面量池（18×u32） | `0xbc4=0x10`、`0xbc8=0x7000d0b4`、`0xbcc=0x00080000`、`0xbd0=0xfffe0800`、`0xbd4=0x70170000`、`0xc04=0x70170254`、`0xc08=0x80000000` |
| `0xc10..0xc1e` | Thumb 尾调用／忙等子例程 | `0xc10 mov sb,lr; mov pc,sb`；`0xc14..0xc1e` 以 `r5=0x70170000` 轮询 |
| `0xc20..0xc34` | ARM 字面量池（5×u32） | `0xc24=0xc0f00474`、`0xc2c=0xc0f00000`、`0xc30=0x10c` |
| **`0xc34..0x1044`** | **ARM 主体** | 含 `0xd40..0xd44` 双死循环、`0xd48..0xd6c` 与 `0xd70` 字面池等数据岛 |
| `0x1048..0x107c` | ARM 字面量池（13×u32） | `0x104c=0x05280100`、`0x1054=0x11`、`0x1058=0xc0f00000`、`0x105c=0xa8800000`、`0x1060=0x80800000`、`0x1068=0xc8`、`0x106c=0xa4`、`0x1070=0x70170034`、`0x1074=0xc0`、`0x1078=0x2400070`、`0x107c=0xc4` |
| `0x1080..0x1100` | 全 `0x00` | 尾部填充 |

**装入地址模型【条件】**：池字 `0xc0f00000`（`0xc2c`/`0x1058`）与 `0xc0f00474`（`0xc24`/`0xd70`，恰为 `0xc0f00000+0x474`，指向 `F+0xd74`），说明槽0 在 ARM 段中以 `VA = F+0xc0ef0000` 即载荷起 `0xc0f00000` 为基址；而 Thumb 段 `0xce0: ldr r0,[0xd64]=0x10d; blx r0` 进入载荷 `+0x10c`（`F+0xa0c` Thumb bit 置位）、`0xa0e: ldr r0,[0xbc4]=0x10; mov sp,r0` 以 `sp=0x10` 读载荷 `+0x50..+0xdc`，表明同一载荷在低地址 `0x0` 别名域可见（Ambarella `c15,c2,#4` remap 寄存器在 `0xc38..0xc40` 被写为 `0x60000014`，与 D3 §1.1 一致）。**两映射实机是否同时生效【未证】**，故本节 VA 换算均标【条件】。

### 1.2 Thumb `F+0xa08..0xbc2` 全量反汇编【已证】

入口 `0xa0c`（由 `0xce0 blx r0` 调用，`r0=0x10d`）；`0xa08..0xa0b` 仅为参数表末字，一并列全以供核对。所有 `[pc,#imm]` 解析按 Thumb 规则 `Align(addr+4,4)+imm`。

```
000a08: 00 11        asrs r0, r0, #4
000a0a: 11 12        asrs r1, r2, #8
000a0c: f2 46        mov sl, lr
000a0e: 6d 48        ldr r0, [pc, #0x1b4]  ; [000bc4]=0x00000010
000a10: 85 46        mov sp, r0
000a12: 20 98        ldr r0, [sp, #0x80]
000a14: 00 28        cmp r0, #0
000a16: 1a d0        beq #0xa4e
000a18: 6b 48        ldr r0, [pc, #0x1ac]  ; [000bc8]=0x7000d0b4
000a1a: 06 68        ldr r6, [r0]
000a1c: 04 25        movs r5, #4
000a1e: 2e 40        ands r6, r5
000a20: 21 98        ldr r0, [sp, #0x84]
000a22: 22 9a        ldr r2, [sp, #0x88]
000a24: d1 43        mvns r1, r2
000a26: 01 23        movs r3, #1
000a28: c3 62        str r3, [r0, #0x2c]
000a2a: 83 69        ldr r3, [r0, #0x18]
000a2c: 0b 40        ands r3, r1
000a2e: 83 61        str r3, [r0, #0x18]
000a30: 83 6a        ldr r3, [r0, #0x28]
000a32: 13 43        orrs r3, r2
000a34: 83 62        str r3, [r0, #0x28]
000a36: 43 68        ldr r3, [r0, #4]
000a38: 13 43        orrs r3, r2
000a3a: 43 60        str r3, [r0, #4]
000a3c: 03 68        ldr r3, [r0]
000a3e: 0b 40        ands r3, r1
000a40: 00 2e        cmp r6, #0
000a42: 00 d1        bne #0xa46
000a44: 13 43        orrs r3, r2
000a46: 03 60        str r3, [r0]
000a48: 00 23        movs r3, #0
000a4a: db 43        mvns r3, r3
000a4c: 43 62        str r3, [r0, #0x24]
000a4e: 5f 4b        ldr r3, [pc, #0x17c]  ; [000bcc]=0x00080000
000a50: 01 3b        subs r3, #1
000a52: 00 2b        cmp r3, #0
000a54: fc d1        bne #0xa50
000a56: 5e 48        ldr r0, [pc, #0x178]  ; [000bd0]=0xfffe0800
000a58: 36 9f        ldr r7, [sp, #0xd8]
000a5a: 07 60        str r7, [r0]
000a5c: 5d 4d        ldr r5, [pc, #0x174]  ; [000bd4]=0x70170000
000a5e: 37 9e        ldr r6, [sp, #0xdc]
000a60: 38 9f        ldr r7, [sp, #0xe0]
000a62: 00 f0 d5 f8  bl #0xc10
000a66: 10 99        ldr r1, [sp, #0x40]
000a68: dc 22        movs r2, #0xdc
000a6a: a9 50        str r1, [r5, r2]
000a6c: 11 99        ldr r1, [sp, #0x44]
000a6e: 5a 4a        ldr r2, [pc, #0x168]  ; [000bd8]=0x00000110
000a70: a9 50        str r1, [r5, r2]
000a72: 12 99        ldr r1, [sp, #0x48]
000a74: 59 4a        ldr r2, [pc, #0x164]  ; [000bdc]=0x00000114
000a76: a9 50        str r1, [r5, r2]
000a78: 10 99        ldr r1, [sp, #0x40]
000a7a: 01 23        movs r3, #1
000a7c: 19 43        orrs r1, r3
000a7e: dc 22        movs r2, #0xdc
000a80: a9 50        str r1, [r5, r2]
000a82: db 43        mvns r3, r3
000a84: 19 40        ands r1, r3
000a86: a9 50        str r1, [r5, r2]
000a88: 26 99        ldr r1, [sp, #0x98]
000a8a: 00 29        cmp r1, #0
000a8c: 05 d0        beq #0xa9a
000a8e: 54 4a        ldr r2, [pc, #0x150]  ; [000be0]=0x00000220
000a90: 54 49        ldr r1, [pc, #0x150]  ; [000be4]=0x00000210
000a92: a9 50        str r1, [r5, r2]
000a94: 50 22        movs r2, #0x50
000a96: 54 49        ldr r1, [pc, #0x150]  ; [000be8]=0x00000300
000a98: a9 50        str r1, [r5, r2]
000a9a: 13 99        ldr r1, [sp, #0x4c]
000a9c: 90 22        movs r2, #0x90
000a9e: a9 50        str r1, [r5, r2]
000aa0: 14 99        ldr r1, [sp, #0x50]
000aa2: 94 22        movs r2, #0x94
000aa4: a9 50        str r1, [r5, r2]
000aa6: 15 99        ldr r1, [sp, #0x54]
000aa8: f0 22        movs r2, #0xf0
000aaa: a9 50        str r1, [r5, r2]
000aac: 16 99        ldr r1, [sp, #0x58]
000aae: f4 22        movs r2, #0xf4
000ab0: a9 50        str r1, [r5, r2]
000ab2: 17 99        ldr r1, [sp, #0x5c]
000ab4: 4d 4a        ldr r2, [pc, #0x134]  ; [000bec]=0x0000023c
000ab6: a9 50        str r1, [r5, r2]
000ab8: 18 99        ldr r1, [sp, #0x60]
000aba: 4d 4a        ldr r2, [pc, #0x134]  ; [000bf0]=0x00000240
000abc: a9 50        str r1, [r5, r2]
000abe: 19 99        ldr r1, [sp, #0x64]
000ac0: 4c 4a        ldr r2, [pc, #0x130]  ; [000bf4]=0x00000244
000ac2: a9 50        str r1, [r5, r2]
000ac4: 1a 99        ldr r1, [sp, #0x68]
000ac6: 4c 4a        ldr r2, [pc, #0x130]  ; [000bf8]=0x00000248
000ac8: a9 50        str r1, [r5, r2]
000aca: 1b 99        ldr r1, [sp, #0x6c]
000acc: 4b 4a        ldr r2, [pc, #0x12c]  ; [000bfc]=0x00000158
000ace: a9 50        str r1, [r5, r2]
000ad0: 2c 22        movs r2, #0x2c
000ad2: 20 23        movs r3, #0x20
000ad4: 00 21        movs r1, #0
000ad6: 4a 4a        ldr r2, [pc, #0x128]  ; [000c00]=0x000002dc
000ad8: a9 50        str r1, [r5, r2]
000ada: 3e 4d        ldr r5, [pc, #0xf8]  ; [000bd4]=0x70170000
000adc: 6e 6b        ldr r6, [r5, #0x34]
000ade: 80 21        movs r1, #0x80
000ae0: 0e 40        ands r6, r1
000ae2: f6 09        lsrs r6, r6, #7
000ae4: 47 4d        ldr r5, [pc, #0x11c]  ; [000c04]=0x70170254
000ae6: 01 21        movs r1, #1
000ae8: 69 60        str r1, [r5, #4]
000aea: 00 21        movs r1, #0
000aec: 69 60        str r1, [r5, #4]
000aee: 38 48        ldr r0, [pc, #0xe0]  ; [000bd0]=0xfffe0800
000af0: 05 99        ldr r1, [sp, #0x14]
000af2: 00 f0 8f f8  bl #0xc14
000af6: 1f 99        ldr r1, [sp, #0x7c]
000af8: c1 62        str r1, [r0, #0x2c]
000afa: 01 99        ldr r1, [sp, #4]
000afc: 41 60        str r1, [r0, #4]
000afe: 02 99        ldr r1, [sp, #8]
000b00: 81 60        str r1, [r0, #8]
000b02: 03 99        ldr r1, [sp, #0xc]
000b04: c1 60        str r1, [r0, #0xc]
000b06: 04 99        ldr r1, [sp, #0x10]
000b08: 01 61        str r1, [r0, #0x10]
000b0a: 1e 99        ldr r1, [sp, #0x78]
000b0c: 01 63        str r1, [r0, #0x30]
000b0e: 0c 99        ldr r1, [sp, #0x30]
000b10: a0 22        movs r2, #0xa0
000b12: 11 43        orrs r1, r2
000b14: 01 62        str r1, [r0, #0x20]
000b16: 60 21        movs r1, #0x60
000b18: 81 62        str r1, [r0, #0x28]
000b1a: 0d 99        ldr r1, [sp, #0x34]
000b1c: 41 62        str r1, [r0, #0x24]
000b1e: 00 27        movs r7, #0
000b20: 01 68        ldr r1, [r0]
000b22: 08 27        movs r7, #8
000b24: 79 40        eors r1, r7
000b26: 01 60        str r1, [r0]
000b28: 00 99        ldr r1, [sp]
000b2a: 00 f0 73 f8  bl #0xc14
000b2e: 04 21        movs r1, #4
000b30: 39 43        orrs r1, r7
000b32: 01 60        str r1, [r0]
000b34: 0f 99        ldr r1, [sp, #0x3c]
000b36: 00 f0 6d f8  bl #0xc14
000b3a: 09 99        ldr r1, [sp, #0x24]
000b3c: 81 61        str r1, [r0, #0x18]
000b3e: 32 4a        ldr r2, [pc, #0xc8]  ; [000c08]=0x80000000
000b40: 81 69        ldr r1, [r0, #0x18]
000b42: 11 40        ands r1, r2
000b44: fc d1        bne #0xb40
000b46: 0a 99        ldr r1, [sp, #0x28]
000b48: 81 61        str r1, [r0, #0x18]
000b4a: 81 69        ldr r1, [r0, #0x18]
000b4c: 11 40        ands r1, r2
000b4e: fc d1        bne #0xb4a
000b50: 08 99        ldr r1, [sp, #0x20]
000b52: 81 61        str r1, [r0, #0x18]
000b54: 81 69        ldr r1, [r0, #0x18]
000b56: 11 40        ands r1, r2
000b58: fc d1        bne #0xb54
000b5a: 07 99        ldr r1, [sp, #0x1c]
000b5c: 2b 4a        ldr r2, [pc, #0xac]  ; [000c0c]=0x00000100
000b5e: 11 43        orrs r1, r2
000b60: 81 61        str r1, [r0, #0x18]
000b62: 29 4a        ldr r2, [pc, #0xa4]  ; [000c08]=0x80000000
000b64: 81 69        ldr r1, [r0, #0x18]
000b66: 11 40        ands r1, r2
000b68: fc d1        bne #0xb64
000b6a: 1d 99        ldr r1, [sp, #0x74]
000b6c: 00 f0 52 f8  bl #0xc14
000b70: 10 22        movs r2, #0x10
000b72: 42 61        str r2, [r0, #0x14]
000b74: 41 69        ldr r1, [r0, #0x14]
000b76: 11 40        ands r1, r2
000b78: fc d1        bne #0xb74
000b7a: 08 22        movs r2, #8
000b7c: 42 61        str r2, [r0, #0x14]
000b7e: 41 69        ldr r1, [r0, #0x14]
000b80: 11 40        ands r1, r2
000b82: fc d1        bne #0xb7e
000b84: 1c 99        ldr r1, [sp, #0x70]
000b86: 00 f0 45 f8  bl #0xc14
000b8a: 01 68        ldr r1, [r0]
000b8c: 02 22        movs r2, #2
000b8e: 11 43        orrs r1, r2
000b90: 01 60        str r1, [r0]
000b92: 08 99        ldr r1, [sp, #0x20]
000b94: 81 61        str r1, [r0, #0x18]
000b96: 1c 4a        ldr r2, [pc, #0x70]  ; [000c08]=0x80000000
000b98: 81 69        ldr r1, [r0, #0x18]
000b9a: 11 40        ands r1, r2
000b9c: fc d1        bne #0xb98
000b9e: 20 22        movs r2, #0x20
000ba0: 42 61        str r2, [r0, #0x14]
000ba2: 41 69        ldr r1, [r0, #0x14]
000ba4: 11 40        ands r1, r2
000ba6: fc d1        bne #0xba2
000ba8: 04 22        movs r2, #4
000baa: 42 61        str r2, [r0, #0x14]
000bac: 41 69        ldr r1, [r0, #0x14]
000bae: 11 40        ands r1, r2
000bb0: fc d1        bne #0xbac
000bb2: 0c 99        ldr r1, [sp, #0x30]
000bb4: 01 62        str r1, [r0, #0x20]
000bb6: 0e 99        ldr r1, [sp, #0x38]
000bb8: 81 62        str r1, [r0, #0x28]
000bba: 01 22        movs r2, #1
000bbc: 01 68        ldr r1, [r0]
000bbe: 11 43        orrs r1, r2
000bc0: 01 60        str r1, [r0]
000bc2: 50 47        bx sl
```

**逐段语义【已证】**：
1. `0xa08..0xa16`：保存 `lr→sl`（供 `0xbc2 bx sl` 返回）；`ldr r0,[0xbc4]=0x10; mov sp,r0` 建立参数指针；`ldr r0,[sp,#0x80]` 测试载荷 `+0x90`（`F+0x990=0xc0000000`）是否为 0，为 0 直接跳 `0xa4e`。
2. `0xa18..0xa4c`：非零分支。`ldr r0,[0xbc8]=0x7000d0b4`，`r6=[r0]&4`（取模式位）；`r0=[sp+0x84]`（`F+0x994=1`）、`r2=[sp+0x88]`（`F+0x998=0x00700000`）、`r1=~r2`；对 `r0` 指向的寄存器块做 `+0x2c ← 1`、`+0x18 &= ~r2`、`+0x28 |= r2`、`+0x4 |= r2`、`+0x0 &= ~r2`（若 `r6==0` 则 `|=r2`）、`+0x24 ← ~0`——即按启动模式配置 `0x7000d0b4` 块（PLL/引脚复用相关）的屏蔽/使能位。
3. `0xa4e..0xa56`：`r3=[0xbcc]=0x00080000` 递减自旋延时；`0xa56: ldr r0,[0xbd0]=0xfffe0800`，`0xa58..0xa60` 读 `[sp+0xd8/+0xdc/+0xe0]`（参数 `0x20202020/0x20202020/0xc0010000`）并写 `[r0]`。
4. `0xa5c..0xad8`：`r5=[0xbd4]=0x70170000`（时钟/复位域基址），`0xa62 bl #0xc10` 为 `[r5]+r1` 与 `[r5]` 的自旋等待；随后从参数块 `[sp+0x40..0x6c]` 成批写入 `r5+0xdc/+0x110/+0x114/+0x220/+0x50/+0x90/+0x94/+0xf0/+0xf4/+0x23c/+0x240/+0x244/+0x248/+0x158/+0x2dc` 等寄存器（写入值为参数字及 `0x210/0x300/0x20202020/0x74531` 等常量）；`0xa88` 判 `[sp+0x98]` 非零时额外写 `r5+0x220/+0x50`；`0xad0` 再写 `r5+0x2dc=0`。
5. `0xada..0xaee`：`r5=[0xbd4]=0x70170000`，读 `[r5+0x34]&0x80>>7` 判时钟源；`r5=[0xc04]=0x70170254` 写 `+4=1` 然后 `=0`（脉冲复位）；`0xaee: ldr r0,[0xbd0]=0xfffe0800`。
6. `0xaf0..0xbc0`：`0xaf2 bl #0xc14` 轮询 `[r0]`；`r0=[0xbd0]=0xfffe0800`，由 `[sp+0x14/+0x7c/+0x4/+0x8/+0xc/+0x10/+0x78/+0x30/+0x34]` 写入 `r0+0x2c/+0x4/+0x8/+0xc/+0x10/+0x30/+0x20/+0x28/+0x24`，其间穿插 `0xc14` 等待与 `+0x0` 的 `^8`、`|0xc`、`&~0x80000000`、`^0x01008000` 等位操作以及 `+0x18/+0x14` 忙等循环（典型的 SDRAM/时钟稳定握手序列）；最后 `+0x20/=`、`+0x28/=`、`+0x0 |= 1`。
7. `0xbc2: 50 47 bx sl`：返回 `0xce0 blx r0` 的下一条 `0xce4`。

`0xc10..0xc1e` 两个被调子例程【已证】：`0xc10: f1 46 cf 46` = `mov sb,lr; mov pc,sb`（空操作尾跳）；`0xc14: 2a 68 89 18 2a 68 91 42 fc d8 f7 46` = `ldr r2,[r5]; adds r1,r1,r2; ldr r2,[r5]; cmp r1,r2; bhi #0xc18; mov pc,lr`（等待 `[r5]` 稳定）。

### 1.3 ARM `F+0xc34..0x1044` 全量反汇编【已证】

数据岛不参与线性解码：`0xd40..0xd44` 两条自环 `fe ff ff ea`（`b #0xd40`；`b #0xd44`）、`0xd48..0xd6c` 字面池（`0xd48=0x0`、`0xd4c=0x70170000`、`0xd50=0x104`、`0xd54=0x108`、`0xd58=0x7000c000`、`0xd5c=0x4755`、`0xd60=0x28000101`、`0xd64=0x10d`、`0xd68=0xfffe0004`、`0xd6c=0x703`）、`0xd70=0xc0f00474`。

**段 A `0xc34..0xd3c`：remap、启动参数保存与第一段搬移**

```
000c34: 92 0f 1f ee          mrc p15, #0, r0, c15, c2, #4
000c38: 14 00 80 e3          orr r0, r0, #0x14
000c3c: 06 02 80 e3          orr r0, r0, #0x60000000
000c40: 92 0f 0f ee          mcr p15, #0, r0, c15, c2, #4
000c44: 00 51 9f e5          ldr r5, [pc, #0x100]  ; [000d4c]=0x70170000
000c48: 00 11 9f e5          ldr r1, [pc, #0x100]  ; [000d50]=0x00000104
000c4c: 00 10 91 e5          ldr r1, [r1]
000c50: 0c 10 85 e5          str r1, [r5, #0xc]
000c54: f0 11 95 e5          ldr r1, [r5, #0x1f0]
000c58: 02 00 51 e3          cmp r1, #2
000c5c: 13 00 00 0a          beq #0xcb0
000c60: 14 10 95 e5          ldr r1, [r5, #0x14]
000c64: 02 11 81 e3          orr r1, r1, #0x80000000
000c68: 14 10 85 e5          str r1, [r5, #0x14]
000c6c: 01 20 a0 e3          mov r2, #1
000c70: dc 10 9f e5          ldr r1, [pc, #0xdc]  ; [000d54]=0x00000108
000c74: 00 10 91 e5          ldr r1, [r1]
000c78: 00 30 a0 e3          mov r3, #0
000c7c: 03 10 85 e7          str r1, [r5, r3]
000c80: 02 10 81 e1          orr r1, r1, r2
000c84: 03 10 85 e7          str r1, [r5, r3]
000c88: c8 60 9f e5          ldr r6, [pc, #0xc8]  ; [000d58]=0x7000c000
000c8c: 02 1c a0 e3          mov r1, #0x200
000c90: 04 10 86 e5          str r1, [r6, #4]
000c94: c0 10 9f e5          ldr r1, [pc, #0xc0]  ; [000d5c]=0x00004755
000c98: 08 10 86 e5          str r1, [r6, #8]
000c9c: 03 10 a0 e3          mov r1, #3
000ca0: 0c 10 86 e5          str r1, [r6, #0xc]
000ca4: 02 10 a0 e3          mov r1, #2
000ca8: f0 11 85 e5          str r1, [r5, #0x1f0]
000cac: fe ff ff ea          b #0xcac
000cb0: a8 10 9f e5          ldr r1, [pc, #0xa8]  ; [000d60]=0x28000101
000cb4: e4 10 85 e5          str r1, [r5, #0xe4]
000cb8: 01 10 c1 e3          bic r1, r1, #1
000cbc: e4 10 85 e5          str r1, [r5, #0xe4]
000cc0: 10 0f 11 ee          mrc p15, #0, r0, c1, c0, #0
000cc4: 01 0a 80 e3          orr r0, r0, #0x1000
000cc8: 10 0f 01 ee          mcr p15, #0, r0, c1, c0, #0
000ccc: 00 10 0f e1          mrs r1, apsr
000cd0: 1f 10 c1 e3          bic r1, r1, #0x1f
000cd4: 1f 10 81 e3          orr r1, r1, #0x1f
000cd8: 01 f0 29 e1          msr cpsr_fc, r1
000cdc: 01 f0 69 e1          msr spsr_fc, r1
000ce0: 7c 00 9f e5          ldr r0, [pc, #0x7c]  ; [000d64]=0x0000010d
000ce4: 30 ff 2f e1          blx r0
000ce8: 01 0c a0 e3          mov r0, #0x100
000cec: 01 00 50 e2          subs r0, r0, #1
000cf0: fd ff ff 1a          bne #0xcec
000cf4: 6c 00 9f e5          ldr r0, [pc, #0x6c]  ; [000d68]=0xfffe0004
000cf8: 6c 10 9f e5          ldr r1, [pc, #0x6c]  ; [000d6c]=0x00000703
000cfc: 00 10 80 e5          str r1, [r0]
000d00: 40 00 9f e5          ldr r0, [pc, #0x40]  ; [000d48]=0x00000000
000d04: e0 10 1f e5          ldr r1, [pc, #-0xe0]  ; [000c2c]=0xc0f00000
000d08: e0 20 1f e5          ldr r2, [pc, #-0xe0]  ; [000c30]=0x0000010c
000d0c: f8 07 b0 e8          ldm r0!, {r3, r4, r5, r6, r7, r8, sb, sl}
000d10: f8 07 a1 e8          stm r1!, {r3, r4, r5, r6, r7, r8, sb, sl}
000d14: 02 00 50 e1          cmp r0, r2
000d18: fb ff ff da          ble #0xd0c
000d1c: 04 01 1f e5          ldr r0, [pc, #-0x104]  ; [000c20]=0x00000474
000d20: 04 11 1f e5          ldr r1, [pc, #-0x104]  ; [000c24]=0xc0f00474
000d24: 04 21 1f e5          ldr r2, [pc, #-0x104]  ; [000c28]=0x00000780
000d28: f8 07 b0 e8          ldm r0!, {r3, r4, r5, r6, r7, r8, sb, sl}
000d2c: f8 07 a1 e8          stm r1!, {r3, r4, r5, r6, r7, r8, sb, sl}
000d30: 02 00 50 e1          cmp r0, r2
000d34: fb ff ff da          ble #0xd28
000d38: 30 00 9f e5          ldr r0, [pc, #0x30]  ; [000d70]=0xc0f00474
000d3c: 00 f0 a0 e1          mov pc, r0
```

语义【已证】：`0xc34..0xc40` 读/改 `c15,c2,#4` remap 寄存器并置 bit2/bit30；`0xc44..0xc50` 从 `F+0x104` 读一个字写 `0x70170000+0xc`；`0xc54..0xc60` 判 `[0x70170000+0x1f0]==2`，非 2 则置 `+0x14 bit31` 并读 `F+0x108` 对 `0x70170000[0]` 读-或-写（硬件握手）；`0xc88..0xc9c` 配 `0x7000c000+0x4=0x200`、`+0x8=0x4755`、`+0xc=3`；`0xca4..0xcac` 写 `0x70170000+0x1f0=2` 后自环（冷启动停机分支）；`0xcb0..0xcbc` 另一分支写 `0x28000101` 到 `0x70170000+0xe4` 再清 bit0；`0xcc0..0xcdc` 开 `c1,c0` 的 `0x1000`、清 `cpsr_fc/spsr_fc` 的模式位后 `0xce4 blx r0`（`r0=0x10d`，即上文 Thumb 入口 `F+0xa0c`）；`0xce8..0xcf0` 短延时；`0xcf4..0xcfc` 写 `0x703` 到 `0xfffe0004`；**`0xd00..0xd18`：`r0=0x0 → r1=0xc0f00000`，以 `ldm r0!,{r3..sl}`/`stm r1!,{r3..sl}` 每次 32 B 搬移，直到 `r0>0x10c`（实搬 9×32=0x120 B，即把低地址 `0x0..0x120` 的目录表＋总头复制到 `0xc0f00000` 工作窗口）**；`0xd1c..0xd34`：`r0=0x474 → r1=0xc0f00474`，`r2=0x780`，同法搬移 `0x474..0x780` 段；`0xd38..0xd3c`：`ldr r0,[0xd70]=0xc0f00474; mov pc,r0` 跳入 `0xd74`（自身 `F+0xd74`，条件成立时）。

**段 B `0xd74..0xdcc`：SDRAM 就绪轮询与控制器初值**

```
000d74: 07 02 a0 e3          mov r0, #0x70000000
000d78: 17 08 80 e3          orr r0, r0, #0x170000
000d7c: 34 10 90 e5          ldr r1, [r0, #0x34]
000d80: 01 10 01 e2          and r1, r1, #1
000d84: 01 00 51 e3          cmp r1, #1
000d88: 0d 00 00 1a          bne #0xdc4
000d8c: f8 ff ff ea          b #0xd74
000d90: 06 02 a0 e3          mov r0, #0x60000000
000d94: 0a 0a 80 e3          orr r0, r0, #0xa000
000d98: 00 10 a0 e3          mov r1, #0
000d9c: 50 10 80 e5          str r1, [r0, #0x50]
000da0: 06 02 a0 e3          mov r0, #0x60000000
000da4: 01 0a 80 e3          orr r0, r0, #0x1000
000da8: 01 10 81 e3          orr r1, r1, #1
000dac: 00 10 80 e5          str r1, [r0]
000db0: 00 10 a0 e3          mov r1, #0
000db4: 8c 10 80 e5          str r1, [r0, #0x8c]
000db8: 00 10 a0 e3          mov r1, #0
000dbc: 50 11 80 e5          str r1, [r0, #0x150]
000dc0: 0e f0 a0 e1          mov pc, lr
000dc4: 06 02 a0 e3          mov r0, #0x60000000
000dc8: 01 0a 80 e3          orr r0, r0, #0x1000
000dcc: 94 22 9f e5          ldr r2, [pc, #0x294]  ; [001068]=0x000000c8
```

**段 C `0xdc4..0xe0c`：备用几何参数装载与运行态跳板**

```
000dc4: 06 02 a0 e3          mov r0, #0x60000000
000dc8: 01 0a 80 e3          orr r0, r0, #0x1000
000dcc: 94 22 9f e5          ldr r2, [pc, #0x294]  ; [001068]=0x000000c8
000dd0: 00 10 92 e5          ldr r1, [r2]
000dd4: 28 11 80 e5          str r1, [r0, #0x128]
000dd8: 04 10 92 e5          ldr r1, [r2, #4]
000ddc: 2c 11 80 e5          str r1, [r0, #0x12c]
000de0: 08 10 92 e5          ldr r1, [r2, #8]
000de4: 30 11 80 e5          str r1, [r0, #0x130]
000de8: 0c 10 92 e5          ldr r1, [r2, #0xc]
000dec: 34 11 80 e5          str r1, [r0, #0x134]
000df0: 10 10 92 e5          ldr r1, [r2, #0x10]
000df4: 38 11 80 e5          str r1, [r0, #0x138]
000df8: 14 10 92 e5          ldr r1, [r2, #0x14]
000dfc: 3c 11 80 e5          str r1, [r0, #0x13c]
000e00: 02 00 00 ea          b #0xe10
000e04: 60 12 9f e5          ldr r1, [pc, #0x260]  ; [00106c]=0x000000a4
000e08: 01 00 9d e7          ldr r0, [sp, r1]
000e0c: 00 f0 a0 e1          mov pc, r0
```

`0xdc4..0xe00` 从 `0x1068=0xc8` 连续读 6 字写 `0x60001000+0x128..0x13c`（SDRAM 时序参数），`0xe00 b #0xe10` 跳过 `0xe04..0xe0c`。**`0xe04..0xe0c`（`61 12 9f e5 01 00 9d e7 00 f0 a0 e1` = `ldr r1,[0x106c]=0xa4; ldr r0,[sp,r1]; mov pc,r0`）是间接跳板**：以 `sp=0xc0f00000` 时取 `[0xc0f000a4]`（即复制到工作窗口的目录表 `B[9]` 字面量），属**条件**运行态控制流转出边。

**段 D `0xe10..0x1044`：SDRAM 模式判定、训练、扫描与状态寄存器清理**

```
000e10: 40 d2 9f e5          ldr sp, [pc, #0x240]  ; [001058]=0xc0f00000
000e14: 54 42 9f e5          ldr r4, [pc, #0x254]  ; [001070]=0x70170034
000e18: 00 40 94 e5          ldr r4, [r4]
000e1c: 20 40 14 e2          ands r4, r4, #0x20
000e20: 4c 52 9f e5          ldr r5, [pc, #0x24c]  ; [001074]=0x000000c0
000e24: 05 50 9d e7          ldr r5, [sp, r5]
000e28: 01 54 85 e3          orr r5, r5, #0x1000000
000e2c: 09 00 00 1a          bne #0xe58
000e30: 02 ac a0 e3          mov sl, #0x200
000e34: 10 b0 a0 e3          mov fp, #0x10
000e38: 01 19 a0 e3          mov r1, #0x4000
000e3c: 04 12 8f e5          str r1, [pc, #0x204]
000e40: 08 10 a0 e3          mov r1, #8
000e44: 18 12 8f e5          str r1, [pc, #0x218]
000e48: fc 51 8f e5          str r5, [pc, #0x1fc]
000e4c: 05 10 a0 e3          mov r1, #5
000e50: f8 11 8f e5          str r1, [pc, #0x1f8]
000e54: 0a 00 00 ea          b #0xe84
000e58: 02 ab a0 e3          mov sl, #0x800
000e5c: 40 b0 a0 e3          mov fp, #0x40
000e60: 02 18 a0 e3          mov r1, #0x20000
000e64: dc 11 8f e5          str r1, [pc, #0x1dc]
000e68: 02 10 a0 e3          mov r1, #2
000e6c: f0 11 8f e5          str r1, [pc, #0x1f0]
000e70: 00 12 9f e5          ldr r1, [pc, #0x200]  ; [001078]=0x02400070
000e74: 01 50 85 e1          orr r5, r5, r1
000e78: cc 51 8f e5          str r5, [pc, #0x1cc]
000e7c: 00 10 a0 e3          mov r1, #0
000e80: c8 11 8f e5          str r1, [pc, #0x1c8]
000e84: c1 ff ff eb          bl #0xd90
000e88: dc 11 9f e5          ldr r1, [pc, #0x1dc]  ; [00106c]=0x000000a4
000e8c: 01 30 9d e7          ldr r3, [sp, r1]
000e90: e4 11 9f e5          ldr r1, [pc, #0x1e4]  ; [00107c]=0x000000c4
000e94: 01 40 9d e7          ldr r4, [sp, r1]
000e98: a8 71 9f e5          ldr r7, [pc, #0x1a8]  ; [001048]=0x00000020
000e9c: 00 50 a0 e3          mov r5, #0
000ea0: 17 00 00 eb          bl #0xf04
000ea4: 00 00 50 e3          cmp r0, #0
000ea8: 01 00 00 0a          beq #0xeb4
000eac: 01 40 84 e2          add r4, r4, #1
000eb0: fa ff ff 1a          bne #0xea0
000eb4: 00 60 a0 e3          mov r6, #0
000eb8: 1e 00 00 eb          bl #0xf38
000ebc: 44 80 93 e5          ldr r8, [r3, #0x44]
000ec0: 00 90 a0 e3          mov sb, #0
000ec4: 98 51 9f e5          ldr r5, [pc, #0x198]  ; [001064]=0x00000008
000ec8: 95 0a 00 e0          mul r0, r5, sl
000ecc: 00 00 83 e0          add r0, r3, r0
000ed0: 20 40 90 e5          ldr r4, [r0, #0x20]
000ed4: 00 50 a0 e3          mov r5, #0
000ed8: 09 00 00 eb          bl #0xf04
000edc: 00 00 50 e3          cmp r0, #0
000ee0: 05 00 00 1a          bne #0xefc
000ee4: 00 60 a0 e3          mov r6, #0
000ee8: 12 00 00 eb          bl #0xf38
000eec: 07 90 89 e0          add sb, sb, r7
000ef0: 08 00 59 e1          cmp sb, r8
000ef4: c2 ff ff 8a          bhi #0xe04
000ef8: 07 30 83 e0          add r3, r3, r7
000efc: 01 40 84 e2          add r4, r4, #1
000f00: f3 ff ff ea          b #0xed4
000f04: 0e c0 a0 e1          mov ip, lr
000f08: 01 60 a0 e3          mov r6, #1
000f0c: 09 00 00 eb          bl #0xf38
000f10: 38 21 9f e5          ldr r2, [pc, #0x138]  ; [001050]=0x00000000
000f14: 02 00 d3 e7          ldrb r0, [r3, r2]
000f18: ff 00 50 e2          subs r0, r0, #0xff
000f1c: 01 00 a0 13          movne r0, #1
000f20: 0c f0 a0 11          movne pc, ip
000f24: 01 50 85 e2          add r5, r5, #1
000f28: 04 00 55 e3          cmp r5, #4
000f2c: f6 ff ff 1a          bne #0xf0c
000f30: 00 50 a0 e3          mov r5, #0
000f34: 0c f0 a0 e1          mov pc, ip
000f38: 06 02 a0 e3          mov r0, #0x60000000
000f3c: 01 0a 80 e3          orr r0, r0, #0x1000
000f40: 0c 11 9f e5          ldr r1, [pc, #0x10c]  ; [001054]=0x00000011
000f44: 00 21 9f e5          ldr r2, [pc, #0x100]  ; [00104c]=0x05280100
000f48: 00 00 56 e3          cmp r6, #0
000f4c: 01 00 00 1a          bne #0xf58
000f50: 04 10 81 e3          orr r1, r1, #4
000f54: 01 00 00 ea          b #0xf60
000f58: 02 23 82 e3          orr r2, r2, #0x8000000
000f5c: 02 27 c2 e3          bic r2, r2, #0x80000
000f60: 00 10 80 e5          str r1, [r0]
000f64: 20 21 80 e5          str r2, [r0, #0x120]
000f68: 06 02 a0 e3          mov r0, #0x60000000
000f6c: 12 0a 80 e3          orr r0, r0, #0x12000
000f70: 06 12 a0 e3          mov r1, #0x60000000
000f74: 04 13 80 e5          str r1, [r0, #0x304]
000f78: 08 33 80 e5          str r3, [r0, #0x308]
000f7c: d8 10 9f e5          ldr r1, [pc, #0xd8]  ; [00105c]=0xa8800000
000f80: 00 00 56 e3          cmp r6, #0
000f84: 02 00 00 1a          bne #0xf94
000f88: 06 14 81 e3          orr r1, r1, #0x6000000
000f8c: 07 10 81 e1          orr r1, r1, r7
000f90: 01 00 00 ea          b #0xf9c
000f94: 00 10 81 e3          orr r1, r1, #0
000f98: 0b 10 81 e1          orr r1, r1, fp
000f9c: 00 13 80 e5          str r1, [r0, #0x300]
000fa0: 94 07 01 e0          mul r1, r4, r7
000fa4: 95 0a 00 e0          mul r0, r5, sl
000fa8: 00 20 81 e0          add r2, r1, r0
000fac: 06 02 a0 e3          mov r0, #0x60000000
000fb0: 01 0a 80 e3          orr r0, r0, #0x1000
000fb4: 84 20 80 e5          str r2, [r0, #0x84]
000fb8: a0 10 9f e5          ldr r1, [pc, #0xa0]  ; [001060]=0x80800000
000fbc: 00 00 56 e3          cmp r6, #0
000fc0: 02 00 00 1a          bne #0xfd0
000fc4: 06 14 81 e3          orr r1, r1, #0x6000000
000fc8: 07 10 81 e1          orr r1, r1, r7
000fcc: 01 00 00 ea          b #0xfd8
000fd0: 00 10 81 e3          orr r1, r1, #0
000fd4: 0b 10 81 e1          orr r1, r1, fp
000fd8: 80 10 80 e5          str r1, [r0, #0x80]
000fdc: 06 02 a0 e3          mov r0, #0x60000000
000fe0: 01 0a 80 e3          orr r0, r0, #0x1000
000fe4: 50 11 90 e5          ldr r1, [r0, #0x150]
000fe8: 01 10 01 e2          and r1, r1, #1
000fec: 01 00 51 e3          cmp r1, #1
000ff0: f9 ff ff 1a          bne #0xfdc
000ff4: 8c 10 90 e5          ldr r1, [r0, #0x8c]
000ff8: 01 14 01 e2          and r1, r1, #0x1000000
000ffc: 01 04 51 e3          cmp r1, #0x1000000
001000: fb ff ff 1a          bne #0xff4
001004: 00 10 a0 e3          mov r1, #0
001008: 50 11 80 e5          str r1, [r0, #0x150]
00100c: 8c 10 80 e5          str r1, [r0, #0x8c]
001010: 06 02 a0 e3          mov r0, #0x60000000
001014: 12 0a 80 e3          orr r0, r0, #0x12000
001018: f0 13 90 e5          ldr r1, [r0, #0x3f0]
00101c: 01 10 01 e2          and r1, r1, #1
001020: 00 00 51 e3          cmp r1, #0
001024: f9 ff ff 0a          beq #0x1010
001028: 0c 13 90 e5          ldr r1, [r0, #0x30c]
00102c: 01 15 01 e2          and r1, r1, #0x400000
001030: 00 00 51 e3          cmp r1, #0
001034: f5 ff ff 0a          beq #0x1010
001038: 00 10 a0 e3          mov r1, #0
00103c: f0 13 80 e5          str r1, [r0, #0x3f0]
001040: 0c 13 80 e5          str r1, [r0, #0x30c]
001044: 0e f0 a0 e1          mov pc, lr
```

语义【已证】：`0xe10 ldr sp,[0x1058]=0xc0f00000`；`0xe14..0xe2c` 读 `[0x70170034]&0x20` 决定容量模式（分支到 `0xe30` 或 `0xe58`），设置 `sl=0x200/0x800`（列数相关）、`fp=0x10/0x40`、写 `0x4000/0x20000` 等到自身池 `0x1048/0x1070` 附近，`0xe28 orr r5,#0x1000000`；`0xe84 bl #0xd90` 清 `0x60001000+0x50`、置 `+0x0 bit0`、清 `+0x8c/+0x150`；`0xe88..0xf00` 以 `r3=[sp+0xa4]`、`r4=[sp+0xc4]` 做两轮 `0xf04` 探测＋`0xf38` 写寄存器：若 `[r3+r2]` 的 4 字节中出现 `!=0xff` 则 `r5++`（最多 4 次），否则 `r5=0`；`0xebc..0xf00` 以 `r7=[0x1048]=0x20` 步进、`r8=[r3+0x44]` 为上限扫过 `0x20` B 块并对每块读 `r4` 递增；`0xf38..0xfd8` 写 `0x60001000+0x0`（`0x11`/`0x15` 与 `0x05280100` 的位组合）、`+0x120`、`0x60012000+0x300/+0x304/+0x308`（`0xa8800000`/`0x80800000` 与 `0x6000000`/`fp`/`r7` 拼接，即 DDR 物理基址/大小）、`+0x84`（`r4*0x20 + r5*sl`）；`0xfdc..0x1008` 轮询 `[0x60001000+0x150] bit0` 与 `[+0x8c] bit0x1000000` 后清零；`0x1010..0x1044` 轮询 `[0x60012000+0x3f0] bit0` 与 `[+0x30c] bit0x400000` 后清零，`0x1044: 0e f0 a0 e1 mov pc,lr` 返回。整体为**完整 SDRAM/DDR 控制器初始化＋训练例程库**，但无向量表、无 12 槽目录解析、无把 PRK 装入 `+0x10` 的搬运代码。

### 1.4 `0x9b4`／`0x9bc` 确无读取者【已证】

对 `0xa08..0xbc2`（Thumb）与 `0xc34..0x1044`（ARM）逐条解码得到的所有 PC 相对字面量加载逐一复算目标：Thumb 23 条全部落在 `0xbc4..0xc0c`；ARM 全部落在 `0xc20..0xc34`、`0xd48..0xd6c`、`0xd70`、`0x1048..0x107c`。**无一条指向 `0x9b4/0x9bc`**（载荷 `+0xb4/+0xbc`）或对应 VA `0xc0f000b4/0xc0f000bc`（全片 4 B 对齐字中两者均 **0 命中**）。结合 D5 §4：REF `0x9b4=0x18→`251 `0x10`，`0x9b4=0x03→`251 `0x02`，恒满足 `+0xb4=8×+0xbc`；仅有的两处差异字节即 `F+0x9b4`/`F+0x9bc`（实算 `slot0 diff [2484,2492]` → `0x9b4,0x9bc`）。字段名与实机读出者仍【未证】，须 BootROM 文档/板上只读回读。

---

## 2｜槽 2（`0x1800`）与槽 3／7（`0x23800`／`0xbc5000`）

### 2.1 槽 2：Amboot（USB 下载／烧录／诊断程序）【已证】

PRK 头 `0x1800`：`db f6 1a fd | L=0x21ea8 | 0x07e0061b | +0x10=0xc0000000`，载荷 `0x1900..0x237a8`（138,920 B，CRC32 `0xdbf61afc` 相符），`ΔA=0xbfffe700`（`VA = F+0xbfffe700`【条件】）。首 32 B 为 8× `00 f3 9f e5`（`ldr pc,[pc,#0x300]`）＋8× `00 00 a0 e1` NOP；向量池 `F+0x1c08..0x1c24` = `40 00 00 c0 | 44 02 00 c0 | 4c 02 00 c0 | 54 02 00 c0 | 5c 02 00 c0 | 64 02 00 c0 | 6c 02 00 c0 | d0 02 00 c0`，8/8 均落段内合法入口（见 D3 §1.1）。字符串 `"USB download Version 0.1 Built @ Jun 27 2016"`（`0x1bb14..0x1bb3c`）、`"Amboot(R) Ambarella(R) Copyright (C) 2004-2007"`（`0x1e2b6`）、`"amboot> "`（`0x1e128`）与大量 NAND/USB 烧录日志证实其为**片上 Amboot 下载/编程/诊断固件**（不是 gzip、不是 Linux、不是 SDK/Bamboo）。

**复位入口 `F+0x1940..0x1a00` 关键指令（全量前 0xc0 B）**：

```
001940: 10 0f 10 ee          mrc p15, #0, r0, c0, c0, #0
001944: 30 1f 10 ee          mrc p15, #0, r1, c0, c0, #1
001948: 50 2f 10 ee          mrc p15, #0, r2, c0, c0, #2
00194c: 10 0f 11 ee          mrc p15, #0, r0, c1, c0, #0
001950: 01 0a 80 e3          orr r0, r0, #0x1000
001954: 02 0a c0 e3          bic r0, r0, #0x2000
001958: 01 00 c0 e3          bic r0, r0, #1
00195c: 01 05 c0 e3          bic r0, r0, #0x400000
001960: 02 05 c0 e3          bic r0, r0, #0x800000
001964: 10 0f 01 ee          mcr p15, #0, r0, c1, c0, #0
001968: 01 00 a0 e3          mov r0, #1
00196c: 10 0f 03 ee          mcr p15, #0, r0, c3, c0, #0
001970: 06 02 a0 e3          mov r0, #0x60000000
001974: 14 00 80 e3          orr r0, r0, #0x14
001978: 92 0f 0f ee          mcr p15, #0, r0, c15, c2, #4
00197c: 00 00 0f e1          mrs r0, apsr
001980: c0 00 80 e3          orr r0, r0, #0xc0
001984: 00 f0 21 e1          msr cpsr_c, r0
001988: 00 00 a0 e3          mov r0, #0
00198c: 00 10 a0 e3          mov r1, #0
001990: 00 20 a0 e3          mov r2, #0
001994: 00 30 a0 e3          mov r3, #0
001998: 00 40 a0 e3          mov r4, #0
00199c: 00 50 a0 e3          mov r5, #0
0019a0: 00 60 a0 e3          mov r6, #0
0019a4: 00 70 a0 e3          mov r7, #0
0019a8: 00 80 a0 e3          mov r8, #0
0019ac: 00 90 a0 e3          mov sb, #0
0019b0: 00 a0 a0 e3          mov sl, #0
0019b4: 00 b0 a0 e3          mov fp, #0
0019b8: 00 c0 a0 e3          mov ip, #0
0019bc: 00 10 0f e1          mrs r1, apsr
0019c0: 1f 10 c1 e3          bic r1, r1, #0x1f
0019c4: 1b 10 81 e3          orr r1, r1, #0x1b
0019c8: 01 f0 29 e1          msr cpsr_fc, r1
0019cc: 01 f0 69 e1          msr spsr_fc, r1
0019d0: 08 d2 9f e5          ldr sp, [pc, #0x208]  ; [001be0]=0xc0037664
0019d4: 00 e0 a0 e3          mov lr, #0
0019d8: 00 10 0f e1          mrs r1, apsr
0019dc: 1f 10 c1 e3          bic r1, r1, #0x1f
0019e0: 17 10 81 e3          orr r1, r1, #0x17
0019e4: 01 f0 29 e1          msr cpsr_fc, r1
0019e8: 01 f0 69 e1          msr spsr_fc, r1
0019ec: f0 d1 9f e5          ldr sp, [pc, #0x1f0]  ; [001be4]=0xc0037764
0019f0: 00 e0 a0 e3          mov lr, #0
0019f4: 00 10 0f e1          mrs r1, apsr
0019f8: 1f 10 c1 e3          bic r1, r1, #0x1f
0019fc: 12 10 81 e3          orr r1, r1, #0x12
```

`0x1940..0x1978` 读 CPU ID、`c1,c0` 清 bit0/0x2000/0x400000/0x800000 置 0x1000 并写回、设域 `0x1`、写 remap `0x60000014`；`0x197c..0x19b8` 禁中断并清 r0..ip；`0x19bc..0x1a??` 逐个切 `#0x1b/#0x17/#0x12/...` 模式设栈（`0x1be0=0xc0037664`、`0x1be4=0xc0037764` 等），随后 `0x1c28..0x1c90` 初始化 `0xc004c000` 起的页表描述符（0x600 项 0 + 0x200 项 `r1<<20|0xc02`）。

**CLI 命令表 `F+0x21a94..0x21c60`**：23 项 ×20 B，每项 `{u32 tag=' Cmd'(0x436d6420), char *name, char *help, int (*fn)(int,char**), u32 link}`，全为 VA（`+ΔA` 换算 F+）。分发器 `F+0xe130..0xe190` 校验 tag `0x436d6420`（`0xe144: 9c 30 9f e5 ldr r3,[0xe1e8]=0x436d6420`）、按 `[r5+4]` 比较命令名（调用 `0x2f9c` strcmp），命中后 `0xe18c: 0f e0 a0 e1 mov lr,pc; 0xe190: 0c f0 95 e5 ldr pc,[r5,#0xc]` 跳转处理函数；`0xe200..0xe28c` 为 `help` 列表遍历（链表头为运行态全局 `VA 0xc0036218`【条件】）。

```
00e130: 00 50 9b e5          ldr r5, [fp]
00e134: 00 00 55 e3          cmp r5, #0
00e138: 00 70 a0 e1          mov r7, r0
00e13c: 26 00 00 0a          beq #0xe1dc
00e140: 00 80 95 e5          ldr r8, [r5]
00e144: 9c 30 9f e5          ldr r3, [pc, #0x9c]  ; [00e1e8]=0x436d6420
00e148: 03 00 58 e1          cmp r8, r3
00e14c: 06 00 00 0a          beq #0xe16c
00e150: 1f 00 00 ea          b #0xe1d4
00e154: 10 50 95 e5          ldr r5, [r5, #0x10]
00e158: 00 00 55 e3          cmp r5, #0
00e15c: 1e 00 00 0a          beq #0xe1dc
00e160: 00 30 95 e5          ldr r3, [r5]
00e164: 08 00 53 e1          cmp r3, r8
00e168: 19 00 00 1a          bne #0xe1d4
00e16c: 04 00 95 e5          ldr r0, [r5, #4]
00e170: 00 18 9d e5          ldr r1, [sp, #0x800]
00e174: 07 20 a0 e1          mov r2, r7
00e178: 87 d3 ff eb          bl #0x2f9c
00e17c: 00 00 50 e3          cmp r0, #0
00e180: f3 ff ff 1a          bne #0xe154
00e184: 06 00 a0 e1          mov r0, r6
00e188: 04 10 a0 e1          mov r1, r4
00e18c: 0f e0 a0 e1          mov lr, pc
00e190: 0c f0 95 e5          ldr pc, [r5, #0xc]  ; [00e1a4]=0xe59f0040
```

| # | 表项 F+ | 命令 | name F+ | help F+ | handler VA | handler F+ |
|---:|---|---|---|---|---|---:|
| 0 | 021a94 | `help` | 01cfe8 | 021e38 | 0xc000c8f8 | 00e1f8 |
| 1 | 021aa8 | `bios` | 01d004 | 021e9c | 0xc000ca10 | 00e310 |
| 2 | 021abc | `boot` | 01d00c | 021ed4 | 0xc000ca94 | 00e394 |
| 3 | 021ad0 | `diag` | 01d09c | 021f10 | 0xc000cb08 | 00e408 |
| 4 | 021ae4 | `dump` | 01d1a4 | 022360 | 0xc000cf10 | 00e810 |
| 5 | 021af8 | `erase` | 01d03c | 0223fc | 0xc000d1dc | 00eadc |
| 6 | 021b0c | `nand_erase` | 01d2b8 | 0224d8 | 0xc000d344 | 00ec44 |
| 7 | 021b20 | `exec` | 01d2e4 | 022530 | 0xc000d4ec | 00edec |
| 8 | 021b34 | `hal` | 01c540 | 02257c | 0xc000d5c0 | 00eec0 |
| 9 | 021b48 | `hotboot` | 01d344 | 0225a8 | 0xc000d680 | 00ef80 |
| 10 | 021b5c | `r8` | 01d384 | 0225fc | 0xc000d740 | 00f040 |
| 11 | 021b70 | `r16` | 01d3a4 | 022630 | 0xc000d80c | 00f10c |
| 12 | 021b84 | `r32` | 01d3c4 | 022664 | 0xc000d8e0 | 00f1e0 |
| 13 | 021b98 | `reboot` | 01d3ec | 022698 | 0xc000d9c8 | 00f2c8 |
| 14 | 021bac | `reset` | 01d42c | 0226cc | 0xc000d9f4 | 00f2f4 |
| 15 | 021bc0 | `setenv` | 01d5d8 | 0226e4 | 0xc000da50 | 00f350 |
| 16 | 021bd4 | `setmem` | 01d670 | 022918 | 0xc000e4c4 | 00fdc4 |
| 17 | 021be8 | `show` | 01da4c | 0229b4 | 0xc000e770 | 010070 |
| 18 | 021bfc | `usbdl` | 01db68 | 022b54 | 0xc000fc94 | 011594 |
| 19 | 021c10 | `w8` | 01dbbc | 022cfc | 0xc000fefc | 0117fc |
| 20 | 021c24 | `w16` | 01dbdc | 022d38 | 0xc000ffd8 | 0118d8 |
| 21 | 021c38 | `w32` | 01dbfc | 022d78 | 0xc00100bc | 0119bc |
| 22 | 021c4c | `xmdl` | 01dcb8 | 022db8 | 0xc0010180 | 011a80 |

> 与本任务直接相关：`diag`→`F+0xe408`、`erase`→`F+0xeadc`、`nand_erase`→`F+0xec44`、`show`→`F+0x10070`、`reboot`→`F+0xf2c8`、`exec`→`F+0xedec`、`hal`→`F+0xeec0`、`usbdl`→`F+0x11594`、`xmdl`→`F+0x11a80`；帮助文本位于 `0x21e38..0x22e50`（含 `diag adc/gpio/ir/mem/nand/sd`、`erase [bst|ptb|...|boot]`、`show logo/flash/ptb/meta/bb/wifi/usb_eth/netboot/prog_log`、`usbdl fwprog/kernel/upload`、`boot <param>` 等）。251 槽2 同址 `0x1900..0x23278` 结构一致，仅日期/版本号与一处 `bl` 位移不同（D3 §3）。

### 2.2 槽 3／7：Ambarella A7LS HAL 库（PIC）【已证】

PRK 头 `0x23800` 与 `0xbc5000` 完全相同：`crc=0xed301718`、`L=0x120a8`、`ver_date=0x07e0061b`、`+0x10=0xc00a0000`；载荷 `ref[0x23900:0x359a8] == ref[0xbc5100:0xbd71a8]` **逐字节全同**（73,896 B，CRC32 `0xed301718`）。头部原字：

```
023900: 41 6d 62 61 72 65 6c 6c 61 00 00 00 00 00 00 00   "Ambarella\0"
023910: 50 70 03 00 00 00 00 00 61 37 6c 00 00 00 00 00   0x00037050 / "a7l\0"
```

`+0x10=0x37050` 为库版本/规模字段【条件】，装入提示 `0xc00a0000`（`Δ_HAL=0xc007c700`）。**入口 `F+0x23980` 是 PIC HAL 派发器**（`r0`=HAL 函数 ID，`r1/r2/r3`=参数）：

```
023980: 0d c0 a0 e1          mov ip, sp
023984: 30 d8 2d e9          push {r4, r5, fp, ip, lr, pc}
023988: 04 b0 4c e2          sub fp, ip, #4
02398c: 02 e0 a0 e1          mov lr, r2
023990: 03 50 a0 e1          mov r5, r3
023994: 04 30 9f e5          ldr r3, [pc, #4]
023998: 03 40 4f e0          sub r4, pc, r3
02399c: 00 00 00 ea          b #0x239a4
0239a0: a0 00 00 00          andeq r0, r0, r0, lsr #1
0239a4: 68 c0 84 e2          add ip, r4, #0x68
0239a8: 01 20 a0 e3          mov r2, #1
0239ac: 92 30 0c e1          swp r3, r2, [ip]
0239b0: 01 30 23 e2          eor r3, r3, #1
0239b4: 00 00 53 e3          cmp r3, #0
0239b8: fa ff ff 0a          beq #0x239a8
0239bc: 80 31 84 e0          add r3, r4, r0, lsl #3
0239c0: 00 22 93 e5          ldr r2, [r3, #0x200]
0239c4: 01 00 a0 e1          mov r0, r1
0239c8: 04 c0 82 e0          add ip, r2, r4
0239cc: 0e 10 a0 e1          mov r1, lr
0239d0: 05 20 a0 e1          mov r2, r5
0239d4: 04 30 9b e5          ldr r3, [fp, #4]
0239d8: 0f e0 a0 e1          mov lr, pc
0239dc: 1c ff 2f e1          bx ip
0239e0: 00 10 a0 e3          mov r1, #0
0239e4: 68 10 84 e5          str r1, [r4, #0x68]
0239e8: 30 68 9d e8          ldm sp, {r4, r5, fp, sp, lr}
0239ec: 1e ff 2f e1          bx lr
```

`0x23994: 04 30 9f e5 ldr r3,[0x239a0]=0xa0`；`0x23998: 03 30 4f e0 sub r4,pc,r3`（`PC=0x239a0` → `r4=0x23900`＝**PIC 基址＝头首字**）；`0x239a4..0x239b8` 在 `r4+0x68`（`0x23968`）用 `swp r3,r2,[ip]` 自旋锁；`0x239bc: 80 31 84 e0 add r3,r4,r0,lsl #3`；`0x239c0: 00 22 93 e5 ldr r2,[r3,#0x200]` 取表项；`0x239c8: 04 c0 82 e0 add ip,r2,r4`；`0x239d8: 0f e0 a0 e1 mov lr,pc; 0x239dc: 1c ff 2f e1 bx ip` 调用实际 HAL 函数；`0x239e0..0x239ec` 解锁并返回。

**跳表 `F+0x23b00`（`r4+0x200`）**：151 项 ×8 B `{u32 code_off, u32 name_off}`，均为相对 `r4=0x23900` 的偏移；名称串池 `0x2b04c..0x2c210`（151 个 `amb_*` NUL 串）。抽样对照【已证】：

| id | 表项 F+ | 实现 F+ | API 名 |
|---:|---|---|---|
| 0 | 023b00 | F+024db4 | `amb_hal_init` |
| 1 | 023b08 | F+024900 | `amb_get_chip_name` |
| 2 | 023b10 | F+024930 | `amb_get_version` |
| 3 | 023b18 | F+029d20 | `amb_set_operating_mode` |
| 4 | 023b20 | F+02a3dc | `amb_get_operating_mode` |
| 5 | 023b28 | F+024f64 | `amb_get_reference_clock_frequency` |
| 6 | 023b30 | F+024f74 | `amb_get_system_configuration` |
| 7 | 023b38 | F+024fa4 | `amb_get_boot_type` |
| 8 | 023b40 | F+025040 | `amb_get_hif_type` |
| 9 | 023b48 | F+02746c | `amb_disable_clock_observation` |
| 93 | 023de8 | F+0255dc | `amb_reset_flash` |
| 97 | 023e08 | F+0255ac | `amb_reset_all` |
| 98 | 023e10 | F+0255e8 | `amb_reset_watchdog` |
| 99 | 023e18 | F+025e0c | `amb_reset_chip` |
| 100 | 023e20 | F+0250a4 | `amb_set_lvds_pad_mode` |
| 143 | 023f78 | F+024960 | `amb_set_peripherals_base_address` |
| 144 | 023f80 | F+029108 | `amb_get_ahb_clock_frequency` |
| 146 | 023f90 | F+024a18 | `amb_set_dram_arbiter_priority` |
| 150 | 023fb0 | F+025d60 | `amb_get_smio_drive_strength` |

完整覆盖 `amb_hal_init`、`amb_get_chip_name`、`amb_set_operating_mode`、`amb_get_*_clock_frequency`、`amb_set_usb_port*_state`、`amb_uart_init`、`amb_reset_*`、`amb_set_*_ioctrl_*`、`amb_get_ahb/apb_clock_frequency` 等 151 项 A7LS HAL API（无固件下载/升级命令表）。尾部 `F+0x358c8..0x359a8` 为常量/偏移表（如 `0x00011fc4`、`0x000059e0`、`0x00009000` 及 `1,2,4,8,0xf,0x10,...` 几何掩码），与 HAL 内部实现相配。**判定：槽3/7 是 SDK/BAMBOO 侧 Ambarella HAL 二进制库，不是 boot/升级代码**【已证】。

---

## 3｜槽 4 gzip：819,200 B Ambarella Persistent BIOS 内存解析

### 3.1 解压结果与结构【已证，未写盘】

`ref[0x36100:0xac9bb]`（485,563 B，`0x768bb`）gzip 头 `1f 8b 08 08 a7 f2 03 56 02 03`，FNAME=`prkbios_release.bin`，尾 CRC `0xc3393c01`／ISIZE `0x000c8000`；Python `gzip.decompress` 得 **819,200 B**（`0xc8000`），`zlib.crc32==0xc3393c01`、SHA-256 `1f25f1743d1efaec2305d08ca741c6ad63af150638966c22dc739688814e76f7`，与 `analysis/j501_parts/prkbios_release.bin` 逐字节相同（D6 §2.1）。**全程仅在内存，未写出文件**。

| B+ 偏移 | 内容／原字 | 判定 |
|---|---|---|
| `0x000..0x02c` | 8× `28 f0 9f e5`（`ldr pc,[pc,#0x28]`）＋8× `00 00 a0 e1` | ARM 异常向量表＋NOP |
| `0x030..0x04c` | `00 99 1a c0 | 5c 8f 1a c0 | 48 90 1a c0 | 1c 91 1a c0 | 0c 92 1a c0 | bc 90 1a c0 | a4 94 1a c0 | 14 93 1a c0` | 8 个向量字，VA `0xc01a____`（→ 条件装入基 `0xc01a0000`，各偏移 `0x9900/0x8f5c/0x9048/0x911c/0x920c/0x90bc/0x94a4/0x9314` **8/8 落在合法 Thumb 代码**） |
| `0x050..0x05f` | `04 30 9f e5 03 30 8f e0 13 ff 2f e1 c1 a5 0a 00` | `ldr r3,[pc,#4]`→`0xaa5c1`；`add r3,pc,r3`；`bx r3`（PIC 自相对跳转；bit0=1 的 Thumb 位与 `B+0xab020` ARM 码不符，实际首跳路径【未证】） |
| `0x060..` | Thumb/ARM 混合代码（整个 0xc8000 B 为可执行 PBA） | 见下 |
| `0xbfc3a..0xbfd17` | `"Ambarella Persistent BIOS Application"`、`"Ambarella(R) Copyright (C) 2004-2007"`、`"root@chicony-laptop ... 24 16:20:06 CST 2015"`、`"prfile2"`,`"prkv4"` | 构建标识（2015-09-24） |
| `0xc0000..0xc01b8` | 74 个 NUL 分隔短串（`0xc0000 "weroff"` 为前串尾，实为 **73 个命令名**）：`volcfg,dramcfg,config,dmesg,touch,morph,ramdisk,hal,eval,readl,writel,firmfl,dsputil,dll,kill,vol,nftl,eeprom,rm,sm,savebin,vin,sysmon,yyinfo,echo,trap,bp,cp,sleep,help,corefreq,dramfreq,idspfreq,ver,cardmgr,deletedir,mkdir,rmdir,cleandir,ioerr,jobs,drives,romfs,ls,ps,cat,format,bbt,reset,reboot,mkboot,hotboot,test,cpu,mv,readw,writew,history,ptb,adc,sec,add,bld,rmd,pri,bak,swp,bst,lnx,nftl_stg2,nftl_prf,nftl_stg,nftl_cal,nftl_raw` | **BIOS `ambsh` 命令名池**（含启动/升级相关 `firmfl/bbt/ptb/reboot/mkboot/hotboot/sm/nftl/romfs`） |
| `0x0adce4` | `"Z://cygdrive//z//amba//project//360_server_release//J501_PBA_only//J501_PBA_system//build//prebuild_pba//pba//...//src//init//bootparam.c"` | 证实为 **J501 PBA（Persistent BIOS Application）** |
| `0xe894`/`0xece4`/`0x5f480`/`0x5f9a4` | `"type 'help' for help"` / `"-ambsh: %s: command not found!"` / `"valid commands are:"` / `"supported built-in commands:"` | `ambsh` CLI 交互环境 |

### 3.2 入口、`ambsh` 与固件升级路径【已证】

1. **异常向量入口**：`B+0x9900: 0d d0 0d f0 11 f8 00 28 09 d0 ...` = Thumb `beq #0x991e; bl #0x16928; cmp r0,#0; beq #0x991e; ...`，字面池 `0x9924: f4 23 1c c0 48 da 1a c0`（`0xc01c23f4`,`0xc01ada48`）。其余 7 个向量目标 `0x8f5c/0x9048/0x911c/0x920c/0x90bc/0x94a4/0x9314` 亦均为合法 Thumb 代码；池字为偶数 VA 而目标为 Thumb 代码，推测加载器补 bit0 或采用 Thumb 跳板，**实际向量入口路径【未证/条件】**。
2. **`ambsh` CLI 主循环**：`B+0xe5d6` 起（`push {r0,r4,r5,r6,r7,lr}; sub sp,#0x120`），`0xe690: 80 a1 adr r1,#0x200`→`B+0xe894 "type 'help' for help"`；`0xe6d8 adr r1,#0x1dc`→`B+0xe8b8 "%s> "` 提示符；`0xea10..0xea4a` 命令链表查找：`0xea10 ldr r0,[r4]` 与 `0xea0e ldr r7,[0xecdc]` 比 tag，`0xea16 ldr r1,[r4,#4]` 取命令名，`0xea1a blx #0xa536c` 比较，`0xea32 ldr r0,[0xece0]=0x8c1c; 0xea36 adds r2,r5,r0` 取名称，`0xea3a blx r3`（`r3=[r4+8]` 处理函数），`0xea4e adr r1,#0x294`→`B+0xece4 "-ambsh: %s: command not found!"`。**名称池存在，但命令表由运行期 PIC 相对注册，原片无静态 name→handler 对应表【未证】**。
3. **Fail-Safe 固件升级任务 `B+0xab88..0xabf0`**：

```
00ab88: 21 a0        adr r0, #0x84
00ab8a: 00 f0 27 fe  bl #0xb7dc
00ab8e: 01 22        movs r2, #1
00ab90: 00 92        str r2, [sp]
00ab92: d4 03        lsls r4, r2, #0xf
00ab94: 20 23        movs r3, #0x20
00ab96: 22 46        mov r2, r4
00ab98: 24 a9        add r1, sp, #0x90
00ab9a: 25 a8        add r0, sp, #0x94
00ab9c: 0f f0 e2 fe  bl #0x1a964
00aba0: 20 ab        add r3, sp, #0x80
00aba2: 22 48        ldr r0, [pc, #0x88]  ; [00ac2c]=0xc010a86d
00aba4: 9d 86        strh r5, [r3, #0x34]
00aba6: 30 ab        add r3, sp, #0xc0
00aba8: 2f 90        str r0, [sp, #0xbc]
00abaa: 78 20        movs r0, #0x78
00abac: 2e 96        str r6, [sp, #0xb8]
00abae: 18 80        strh r0, [r3]
00abb0: 25 98        ldr r0, [sp, #0x94]
00abb2: 31 94        str r4, [sp, #0xc4]
00abb4: 32 90        str r0, [sp, #0xc8]
00abb6: 2d a8        add r0, sp, #0xb4
00abb8: 0b f0 d6 f9  bl #0x15f68
00abbc: 04 1e        subs r4, r0, #0
00abbe: 0c dc        bgt #0xabda
00abc0: ff 22        movs r2, #0xff
00abc2: 1b 49        ldr r1, [pc, #0x6c]  ; [00ac30]=0xc01adb9c
00abc4: 40 32        adds r2, #0x40
00abc6: 1b a0        adr r0, #0x6c
00abc8: 00 f0 08 fe  bl #0xb7dc
00abcc: 00 f0 ba fd  bl #0xb744
00abd0: fe f7 0c fa  bl #0x8fec
00abd4: 00 20        movs r0, #0
00abd6: 9f f0 ac e9  blx #0xa9f30
00abda: 1d a1        adr r1, #0x74
00abdc: 20 46        mov r0, r4
00abde: 02 f0 40 f9  bl #0xce62
00abe2: 26 a9        add r1, sp, #0x98
00abe4: 20 46        mov r0, r4
00abe6: fe f7 83 fe  bl #0x98f0
00abea: 00 28        cmp r0, #0
00abec: 02 d1        bne #0xabf4
00abee: 01 20        movs r0, #1
```

`0xab88 adr r0,#0x84`→`B+0xac10 "Fail-Safe Firmware Update!!"`；`0xabda adr r1,#0x74`→`B+0xac50 "Fail-safe firmware update task"`；`0xab9c bl #0x1a964` 创建任务（`r2=0x8000` 栈、`r3=0x20`）；周边 `B+0xa90c "A://WNAND.bin"`、`B+0xa93e "Just reboot PBA"`、`B+0xa95e "reboot oringinal FW"`、`B+0xa8d0 "No firmware found!"`、`B+0xa92c "erase nand already begin, can not turning back"`。
4. **SD 卡固件升级路径 `B+0x326f8..0x327a2`**：`0x32706 adr r1,#0xe4`→`B+0x327d8 "%s: fopen failed"`；`0x32718 adr r0,#0xd4`→`B+0x327e8 "%s: No firmware found!"`；`0x327b0 "D://A7LS-Firmware.bin"`；`0x327c4 "D://update.cmd"`；`0x32740 "D://badfw.log"`；`0x32738 "FW file have problem, clean PBA and go back to original FW"`；另有 `B+0x30fd0 "firmware model name doesn't match!"`、`B+0x32088 "Start firmware CRC check..."`、`B+0x322a8 "Fail-safe: Skip %s partition!"`、`B+0x32898 "%s: No firmware found!"`、`B+0x328b0 "D://A7LS-Firmware.bin"`。
5. **判定**：BIOS 确含**与启动/升级相关的命令表（名称池＋ambsh 分发）及两条升级任务**，但静态 name→handler 映射缺失；与槽5 BOSS 的关系（谁触发 PBA、升级包交接标志）仍【未证】。

---

## 4｜槽 5 BOSS：`0x1af74a` 跳表、case 4 与 CLI 命令表

### 4.1 `F+0x1af74a` 状态机入口【已证】

```
1af74a: f0 b5        push {r4, r5, r6, r7, lr}
1af74c: 00 24        movs r4, #0
1af74e: b5 b0        sub sp, #0xd4
1af750: 6d 48        ldr r0, [pc, #0x1b4]  ; [1af908]=0xc0de9dc4
1af752: 6c 4f        ldr r7, [pc, #0x1b0]  ; [1af904]=0xc0dfbc74
1af754: 02 68        ldr r2, [r0]
1af756: 39 68        ldr r1, [r7]
1af758: 11 43        orrs r1, r2
1af75a: 08 d1        bne #0x1af76e
1af75c: 6b 4a        ldr r2, [pc, #0x1ac]  ; [1af90c]=0xc05807b1
1af75e: 78 4b        ldr r3, [pc, #0x1e0]  ; [1af940]=0x00000b52
1af760: 02 20        movs r0, #2
1af762: 6b a1        adr r1, #0x1ac
1af764: d2 f0 54 ea  blx #0x281c10
1af768: 35 b0        add sp, #0xd4
1af76a: 00 20        movs r0, #0
1af76c: f0 bd        pop {r4, r5, r6, r7, pc}
1af76e: 5e 4d        ldr r5, [pc, #0x178]  ; [1af8e8]=0xc0de9de0
1af770: 00 26        movs r6, #0
1af772: 06 60        str r6, [r0]
1af774: a8 78        ldrb r0, [r5, #2]
1af776: 00 28        cmp r0, #0
1af778: 6b d1        bne #0x1af852
1af77a: 01 20        movs r0, #1
1af77c: d7 f0 27 ff  bl #0x2875ce
1af780: 04 00        movs r4, r0
1af782: 67 d1        bne #0x1af854
1af784: d8 f0 e2 f8  bl #0x28794c
1af788: 00 28        cmp r0, #0
1af78a: 63 d1        bne #0x1af854
1af78c: 03 22        movs r2, #3
1af78e: 5a a1        adr r1, #0x168
```

`0x1af750 ldr r0,[0x1af908]=0xc0de9dc4`、`0x1af752 ldr r7,[0x1af904]=0xc0dfbc74` 为运行态全局标志（`0xc0de9dc4` 与 D5 §3.5 中 `0xc0db2dc4` 同属 `0xc0de9xxx` 子系统簇【条件】）；二者均 0 时 `0x1af75c..0x1af764` 以 `r0=2`、字符串 `F+0x1af910 "%s():%d, bPowerOnAutoRec=FALSE AUTO REC  FAILL"` 调 `0x281c10` 报错并返回 0；否则 `0x1af76e ldr r5,[0x1af8ea]`（相邻 `0x1af8ec=0xc05cd390`、`0x1af8f0=0xc02023f1`→`F+0x1af4f1`），清 `[r0]` 后按 `[r5+2]` 分派，`0x1af78e adr r1,#0x168`→`F+0x1af8f8 "A:"` 为盘符/路径参数。综合日志 `rec_car_video_auto_record`（`0x52d8b1`）、`ERROR: Can not get firmware file name!`（`0x1b352c`）、`fw_upgrade_failed`（`0x1b3554`）、`fw_upgrade_complete`（`0x1b3a04`），该大函数是**录像/存储状态机与升级结果处理**。

### 4.2 `F+0x1b33fc` 7 项字节跳表与 case 4【已证】

分发代码 `F+0x1b33ec..0x1b33f8`：

```
1b33ec: 68 78     ldrb r0, [r5, #1]        ; 状态字节 [r5+1]
1b33ee: 03 a3     adr r3, #0xc             ; r3 = F+0x1b33fc
1b33f0: 07 28     cmp r0, #7
1b33f2: 55 d2     bhs #0x1b34a0            ; >=7 → 默认/退出路径
1b33f4: 1b 5c     ldrb r3, [r3, r0]        ; 表字节
1b33f6: db 18     adds r3, r3, r3          ; ×2
1b33f8: 9f 44     add pc, r3               ; PC=F+0x1b33fc → 目标 = 0x1b33fc+2*byte
```

跳表原字 `F+0x1b33fc..0x1b3402`：`52 04 2a 2f 34 52 eb 00 00`。逐项目标【已证】：

| case | 字节 | 目标 F+ | 语义（首指令／走向） |
|---:|---|---:|---|
| 0 | `0x52` | `0x1b34a0` | `be e0 b #0x1b3620`（默认/收尾路径，通向 `0x1b370c`） |
| 1 | `0x04` | `0x1b3404` | `30 68 ldr r0,[r6]`；读 `[r0+0x80+5]`∈{2,3} 调 `0x154ec6`/`0x18fc8a`，成功后 `b #0x1b2d10`（`r0=0x71`） |
| 2 | `0x2a` | `0x1b3450` | `00 22 movs r2,#0; 00 21 movs r1,#0; 2d 6a ldr r5,[r5,#0x20]; 00 20 movs r0,#0; 5a e4 b #0x1b2d10` |
| 3 | `0x2f` | `0x1b345a` | 同上但 `r0=0x18`，`b #0x1b2d10` |
| **4** | **`0x34`** | **`0x1b3464`** | **升级失败/完成检查分支**（见下） |
| 5 | `0x52` | `0x1b34a0` | 同 case 0 |
| 6 | `0xeb` | `0x1b35d2` | 按公式落 ASCII 数据岛（`0x1b34a2..0x1b356e` 为日志串），**疑似不可达/无效项【未证】** |

**case 4 主体 `F+0x1b3464..0x1b349e`**：

```
1b3464: 30 4f        ldr r7, [pc, #0xc0]  ; [1b3528]=0x00000ea4
1b3466: f4 21        movs r1, #0xf4
1b3468: 6f 44        add r7, sp, r7
1b346a: 38 46        mov r0, r7
1b346c: e2 f7 fb f8  bl #0x195666
1b3470: 06 1e        subs r6, r0, #0
1b3472: 0e da        bge #0x1b3492
1b3474: 01 20        movs r0, #1
1b3476: 2d a1        adr r1, #0xb4
1b3478: 99 f0 9e fb  bl #0x24cbb8
1b347c: 3a 48        ldr r0, [pc, #0xe8]  ; [1b3568]=0xc0de9f20
1b347e: 35 a2        adr r2, #0xd4
1b3480: 12 21        movs r1, #0x12
1b3482: 01 92        str r2, [sp, #4]
1b3484: 00 91        str r1, [sp]
1b3486: 41 68        ldr r1, [r0, #4]
1b3488: 02 22        movs r2, #2
1b348a: 80 68        ldr r0, [r0, #8]
1b348c: 07 23        movs r3, #7
1b348e: fe f7 68 fb  bl #0x1b1b62
1b3492: 00 2e        cmp r6, #0
1b3494: 6b d1        bne #0x1b356e
1b3496: 00 21        movs r1, #0
1b3498: 2d 6a        ldr r5, [r5, #0x20]
1b349a: 74 20        movs r0, #0x74
1b349c: 3a 46        mov r2, r7
1b349e: 37 e4        b #0x1b2d10
```

`0x1b3468 add r7,sp,r7`（`r7=[0x1b3524]=0xf94` 栈缓冲），`0x1b346c bl #0x195666` 取固件文件名失败时：`0x1b3476 adr r1,#0xb4`→`F+0x1b352c "ERROR: Can not get firmware file name!"`，`0x1b347e adr r2,#0xd4`→`F+0x1b3554 "fw_upgrade_failed"`，经 `0x1b348e bl #0x1b1b62` 记录 `0x1b3554` 失败事件；成功或失败均汇入 `0x1b2d10`（`0x1b2d10: 92 e5 b #0x1b2838`），成功分支 `r0=0x74`、`r1=0`、`r2=r7`。另有 `0x1b3586 adr r0,#0x3cc`→`F+0x1b3954 "ERROR: No memory to get firmware file name!"`（失败路径）。

**通向 `0x1b370c` 的升级主链【已证】**：默认路径 `0x1b34a0 → 0x1b3620`（`strb r0,[r5]` 清状态、`bl #0x1a014c`、`bl #0x1b4178`），至 `0x1b369e: 68 78 ldrb r0,[r5,#1]; 0x1b36a0: 04 28 cmp r0,#4; 0x1b36a2: 06 d0 beq #0x1b36b2` 再次确认状态 4；`0x1b36b2..0x1b36fa` 检查 `[r0+0x80+5]==1` 并调 `0x24d35e` 比对 `F+0x1b39d8 "rtsp_autostop"`/`"disable"` 与 `F+0x1b39f0 "streamout_audio"`/`"disable"`；`0x1b36fe: b1 4d ldr r5,[0x1b39c8]=0x13fe`；`0x1b3700 movs r0,#4; strb r0,[r5]` 写状态；`0x1b3704 bl #0x1a014c`；`0x1b370c: 81 f1 bd fb bl #0x334e8a`。`0x1b3720..0x1b3732` 随后 `0x1b3732 adr r0,#0xd4`→`F+0x1b3a04 "fw_upgrade_complete"`（成功事件）。调用链闭合：`0x1b370c bl #0x334e8a` → `0x334ebc: ed f5 94 fe bl #0x122be8` → `0x122ca6: b6 f7 e7 fb bl #0xd9478`（T6 升级主流程）→ `0xd951a bl #0xd83f0`（头校验）。

### 4.3 BOSS `ambsh` CLI 命令表与能力边界【已证】

静态表 `F+0x56d274..0x56d774`：**80 项 ×16 B**，每项 `{u32 tag=0x2315679f, char *name, int (*fn)(int,char**), u32 rsv=0}`，name/fn 均为 VA（`VA = F+0xc0052f00`【条件】）；处理函数入口全部为 `push {..}; cmp r1,#2`（ambsh 标准 `argc/argv` 签名，实算入口取偶数指令偏移 `(fn-0xc0052f00)&~1`）。分发器 `F+0x2532de: 6d 48 ldr r0,[0x253494]=0xd6c; 0x2532e2 adds r0,r5,r0; 0x2532e6 blx #0x24d658` 做命令名比较，未命中走 `0x2533d0..0x2533e4 "-ambsh: %s: command not found!"`。**完整 80 项对照**：

| # | 表项 F+ | 命令 | name F+ | handler VA | handler F+ |
|---:|---|---|---|---|---:|
| 0 | 56d274 | `addr2func` | 55cedb | 0xc01622dd | 10f3dc |
| 1 | 56d284 | `bp` | 55cf97 | 0xc0157025 | 104124 |
| 2 | 56d294 | `cardmgr` | 55cfc4 | 0xc0157955 | 104a54 |
| 3 | 56d2a4 | `cat` | 55d003 | 0xc01594d1 | 1065d0 |
| 4 | 56d2b4 | `cd` | 55ceea | 0xc01596d1 | 1067d0 |
| 5 | 56d2c4 | `chmod` | 5604f3 | 0xc0159da5 | 106ea4 |
| 6 | 56d2d4 | `config` | 560a6b | 0xc0159e29 | 106f28 |
| 7 | 56d2e4 | `cp` | 55ff92 | 0xc0159e2d | 106f2c |
| 8 | 56d2f4 | `cpu` | 55d02e | 0xc015a199 | 107298 |
| 9 | 56d304 | `date` | 55ce5c | 0xc015a319 | 107418 |
| 10 | 56d314 | `deletedir` | 55cfcc | 0xc015a60d | 10770c |
| 11 | 56d324 | `dmesg` | 55cf1d | 0xc015a63d | 10773c |
| 12 | 56d334 | `dramcfg` | 55cf15 | 0xc015a8b1 | 1079b0 |
| 13 | 56d344 | `drives` | 55cfea | 0xc015a925 | 107a24 |
| 14 | 56d354 | `dsputil` | 55cf50 | 0xc015b109 | 108208 |
| 15 | 56d364 | `echo` | 55cf8d | 0xc015b331 | 108430 |
| 16 | 56d374 | `eeprom` | 55cf6a | 0xc015b371 | 108470 |
| 17 | 56d384 | `eval` | 55cf37 | 0xc015b3ad | 1084ac |
| 18 | 56d394 | `false` | 55cefa | 0xc015b3d1 | 1084d0 |
| 19 | 56d3a4 | `ffuc` | 55cee5 | 0xc015b3d9 | 1084d8 |
| 20 | 56d3b4 | `format` | 55d007 | 0xc015b585 | 108684 |
| 21 | 56d3c4 | `hal` | 55cdad | 0xc015b689 | 108788 |
| 22 | 56d3d4 | `help` | 55cfa0 | 0xc015b759 | 108858 |
| 23 | 56d3e4 | `history` | 55d03f | 0xc015b7f5 | 1088f4 |
| 24 | 56d3f4 | `hotboot` | 55d026 | 0xc015b8c1 | 1089c0 |
| 25 | 56d404 | `ioerr` | 55cfdf | 0xc015b995 | 108a94 |
| 26 | 56d414 | `jobs` | 55cfe5 | 0xc015baf1 | 108bf0 |
| 27 | 56d424 | `kill` | 55cf5c | 0xc015bbb9 | 108cb8 |
| 28 | 56d434 | `ls` | 55cff7 | 0xc015c023 | 109122 |
| 29 | 56d444 | `md5` | 55cec2 | 0xc015c3cd | 1094cc |
| 30 | 56d454 | `mesg` | 55cf1e | 0xc015c609 | 109708 |
| 31 | 56d464 | `mkboot` | 55d01f | 0xc015c741 | 109840 |
| 32 | 56d474 | `mkdir` | 560595 | 0xc015c775 | 109874 |
| 33 | 56d484 | `morph` | 55cf29 | 0xc015c8c5 | 1099c4 |
| 34 | 56d494 | `mv` | 5613d7 | 0xc015c989 | 109a88 |
| 35 | 56d4a4 | `flashdb` | 55cecc | 0xc015cc7d | 109d7c |
| 36 | 56d4b4 | `nice` | 55cef5 | 0xc015ccc1 | 109dc0 |
| 37 | 56d4c4 | `poweroff` | 55cf05 | 0xc015ce11 | 109f10 |
| 38 | 56d4d4 | `pref` | 55edf9 | 0xc015cf0d | 10a00c |
| 39 | 56d4e4 | `ps` | 56084a | 0xc015cfb1 | 10a0b0 |
| 40 | 56d4f4 | `pwd` | 55cef1 | 0xc015da31 | 10ab30 |
| 41 | 56d504 | `ramdisk` | 55cf2f | 0xc015da49 | 10ab48 |
| 42 | 56d514 | `readb` | 55cec6 | 0xc015bcdf | 108dde |
| 43 | 56d524 | `readl` | 55cf3c | 0xc015bcf3 | 108df2 |
| 44 | 56d534 | `readw` | 55d032 | 0xc015bce9 | 108de8 |
| 45 | 56d544 | `reboot` | 55d018 | 0xc015dcf9 | 10adf8 |
| 46 | 56d554 | `reset` | 55d012 | 0xc015dd61 | 10ae60 |
| 47 | 56d564 | `resume` | 5603fa | 0xc015ddd5 | 10aed4 |
| 48 | 56d574 | `rm` | 55cf71 | 0xc015deb1 | 10afb0 |
| 49 | 56d584 | `rmdir` | 5605a0 | 0xc015e06d | 10b16c |
| 50 | 56d594 | `savebin` | 55cf77 | 0xc015e245 | 10b344 |
| 51 | 56d5a4 | `sleep` | 55cf9a | 0xc015e3cd | 10b4cc |
| 52 | 56d5b4 | `suspend` | 5603d8 | 0xc015e409 | 10b508 |
| 53 | 56d5c4 | `sysmon` | 55cf7f | 0xc015e53d | 10b63c |
| 54 | 56d5d4 | `t` | 56269d | 0xc015e73d | 10b83c |
| 55 | 56d5e4 | `test` | 55ff35 | 0xc015e8ad | 10b9ac |
| 56 | 56d5f4 | `time` | 56076a | 0xc015e8d1 | 10b9d0 |
| 57 | 56d604 | `touch` | 55cf23 | 0xc015ea6d | 10bb6c |
| 58 | 56d614 | `trap` | 55cf92 | 0xc015eba1 | 10bca0 |
| 59 | 56d624 | `true` | 55cf00 | 0xc015ec9d | 10bd9c |
| 60 | 56d634 | `vol` | 55cf61 | 0xc015eca1 | 10bda0 |
| 61 | 56d644 | `writeb` | 55ced4 | 0xc015bcc1 | 108dc0 |
| 62 | 56d654 | `writel` | 55cf42 | 0xc015bcd5 | 108dd4 |
| 63 | 56d664 | `writew` | 55d038 | 0xc015bccb | 108dca |
| 64 | 56d674 | `yyinfo` | 55cf86 | 0xc015eff5 | 10c0f4 |
| 65 | 56d684 | `usbclass` | 55cffa | 0xc015f10d | 10c20c |
| 66 | 56d694 | `ver` | 55cfc0 | 0xc015f225 | 10c324 |
| 67 | 56d6a4 | `vin` | 562273 | 0xc01614ff | 10e5fe |
| 68 | 56d6b4 | `sm` | 55cf74 | 0xc0162b17 | 10fc16 |
| 69 | 56d6c4 | `corefreq` | 55cfa5 | 0xc0162c21 | 10fd20 |
| 70 | 56d6d4 | `dramfreq` | 55cfae | 0xc015a8b5 | 1079b4 |
| 71 | 56d6e4 | `idspfreq` | 55cfb7 | 0xc015b925 | 108a24 |
| 72 | 56d6f4 | `dll` | 55cf58 | 0xc0162cf9 | 10fdf8 |
| 73 | 56d704 | `cleandir` | 55cfd6 | 0xc016725d | 11435c |
| 74 | 56d714 | `volcfg` | 55cf0e | 0xc01672a1 | 1143a0 |
| 75 | 56d724 | `firmfl` | 55cf49 | 0xc0163151 | 110250 |
| 76 | 56d734 | `nvd` | 55ceed | 0xc01634b5 | 1105b4 |
| 77 | 56d744 | `nftl` | 55cf65 | 0xc0167097 | 114196 |
| 78 | 56d754 | `bbt` | 55d00e | 0xc0163365 | 110464 |
| 79 | 56d764 | `romfs` | 55cff1 | 0xc016799b | 114a9a |

**二级子命令表（8 B 二元组 `{name VA, handler VA}`，以 `0/0` 终止）【已证】**：

| 子表 F+ | 归属（引用指令 F+） | 子命令→处理函数 F+ |
|---|---|---|
| `0x5736bc` | `firmfl` 辅助（`0x110254`，`firmfl` 处理器 `0x110250`+4） | `prog→0x10fe28`、`prog_only→0x10feb8`、`prepro→0x10ff82`、`postpro→0x110010`、`gen→0x110160`、`fail_safe→0x1101ca` |
| `0x5736f4` | `bbt`（`0x110468`，`bbt` 处理器 `0x110464`+4） | `en→0x110384`、`dis→0x1103a8`、`cmp→0x1103b2`、`erase→0x1103ba`、`rescan→0x1103c2` |
| `0x573694` | `sm`（`0x10fc9a` 引用，处理器 `0x10fc16`） | `status→0x10f448`、`rs→0x10f51a`、`ws→0x10f8ba`、`erase→0x10fb98` |
| `0x573724` | `firmfl` 辅助（`0x1103ce`） | `nand→0x1103ca` |
| `0x5735dc` | `help`/`valid commands`（`0x10810c`） | `openlog→0x107ad2`、`closelog→0x107b12`、`disp_all→0x107e10`、`stat→0x107b44`、`display→0x107d2e`、`ver→0x107f00`、`set_debug→0x107fb4` |
| `0x573660` | 系统监控辅助（`0x10a4c0`） | `info→0x10df88`、`sbrg→0x10e0d6`、`irq→0x10e1f4`、`rct→0x10e33c`、`dsp→0x10e4de` |
| `0x57375c` | `nftl`（`0x1142da`） | `rs→0x111140`、`ws→0x1114aa`、`verify→0x111666`、`pr→0x111a4e`、`pw→…` |
| `0x5734c8..0x573530` | 分区名/升级结果字面量表（`0x56d180..0x56d208` 同构） | `bst/ptb/bld/hal/pba/pri/sec/bak/rmd/rom/dsp/raw/stg/prf/cal/stg2/nftl_*` ＋ `program ok`/`wrong magic number`/`invalid CRC32 code`/`can't access firmware file` 等 12 条错误串 |

**BOSS 能力边界【已证】**：
- **有**：`ambsh` 80 项顶层命令，其中启动/升级/存储域为 `firmfl`（含 `prog/prog_only/prepro/postpro/gen/fail_safe/nand`）、`bbt`（`en/dis/cmp/erase/rescan`）、`nvd`、`sm`（`status/rs/ws/erase`）、`nftl`、`romfs`、`bbt/ptb`、`reboot`、`reset`、`poweroff`、`mkboot`、`hotboot`、`suspend`、`resume`、`format`、`read[bwl]/write[bwl]`、`config`、`dsputil`、`savebin`、`flashdb`、`hal`、`ver`、`help`；并含 D3/D5/T6 已证的 ATAG 构造器 `0xc7c8..0xc84c`、内核引导 `0x466684 blx r3`、升级主流程 `0xd9478..0xd9e18` 与 `0x1af74a` 状态机。
- **无（顶层）**：BOSS 80 项表中**没有 `diag`、`erase`、`show`、`usbdl`、`xmdl`、`exec`**；`erase` 仅作为 `firmfl`/`bbt`/`sm` 子命令存在。这些顶层命令属于**槽2 Amboot** 的 `0x21a94` 表（含 `diag`/`erase`/`show`/`reboot`/`usbdl`/`xmdl`/`exec`/`hal`/`nand_erase`）。此差异清晰划分了 **Amboot（USB 下载/诊断/烧录）** 与 **BOSS（运行态 ambsh/系统控制/升级分发）** 的能力边界。

---

## 5｜闭合清单：已闭合 vs 仍须板上证据

| 项 | 判定 | 依据／缺口 |
|---|---|---|
| 槽0 `0x900..0x1100` 全量 Thumb/ARM 指令、参数池、两段搬移、SDRAM/DDR 初始化语义 | **已闭合（字节/指令）** | §1；装入地址 `0xc0f00000` 与低地址 `0x0` 别名关系为【条件】 |
| `0x9b4/0x9bc` 确无静态读取者、8:1 比例、两版唯一差异 | **已闭合（静态无读取者）** | §1.4、D5 §4；字段名/真实读出者仍【未证】 |
| 槽2 映像格式、向量、复位入口、23 项 CLI 命令表→处理函数 | **已闭合【已证】** | §2.1；`ΔA=0xbfffe700` 装入为【条件】 |
| 槽3/7 全同、HAL 头、PIC 派发器、151 项 API 跳表 | **已闭合【已证】** | §2.2；`+0x10=0xc00a0000` 装入为【条件】 |
| 槽4 gzip 解压、819,200 B PBA 结构、73 命令名池、两条升级路径与日志串 | **已闭合（存在性/字符串）** | §3；**静态 name→handler 映射【未证】**（运行期 PIC 注册） |
| BOSS `0x1af74a` 入口、`0x1b33fc` 跳表、case 4→`0x1b3464`、`0x1b370c→0x334e8a→0x122be8→0xd9478`、`fw_upgrade_complete` | **已闭合【已证】** | §4.1–4.2；case 6 落数据岛疑似不可达【未证】 |
| BOSS `ambsh` 80 项命令表＋7 张子命令表映射、与槽2 Amboot 能力差异 | **已闭合【已证】** | §4.3 |
| 仍须板上/外部证据 | **【未证】** | ①BootROM/PTB/物理 NAND 布局与 12 槽目录解析者（D3 断环1）；②槽0 `0xc0f00000` 与 `0x0` 别名、BIOS `0xc01a0000`、HAL `0xc00a0000`、BOSS `0xc0100000` 实机装入／MMU/remap 生效；③`0x9b4/0x9bc` 真实读出者与字段名；④BIOS `ambsh` 运行期命令链表与 `B+0x50` PIC 首跳实际路径；⑤`0x1af74a` 全局标志 `0xc0de9dc4/0xc0dfbc74` 运行态值、跳表 case 6 与 `[r5+1]` 状态机迁移条件；⑥BIOS PBA 与 BOSS 之间升级交接标志／触发链（`fw_upgrade_failed`/`fw_upgrade_complete` 实际写入结果）；⑦`0x1b370c` 之后 `0xd9478` 实际传参及运行态 ATAG/内核交接（D3 断环2/3） |

> **边界重申**：以上全部为离线只读反汇编与内存解压结果；未运行、加载、仿真、挂载、访问设备、刷写或生成镜像，未写出解压 BIOS，未修改任何既有报告。
