# SUB_D：DirectUSB「固件烧写」正规流程 & BLD 侧对应逻辑（离线静态分析）

> 输入：`decompiled/DirectUSB.decompiled.cs`（下称 DU）、`extracted/app/bld/a7l.bin`（载入 0xC0000000，VA→文件偏移 = VA-0xC0000000）、`_a7l_ann.txt`、`extracted/app/DirectUSB.exe`（提取 chip 表用）、`extracted/app/board.ini` / `part_table.txt` / `console_help.txt`。
> 未触碰 USB/硬件。结论先行：**正规烧写链路里没有任何“解锁/使能”类前置**（无 GPIO、无时钟/RTC、无 magic 寄存器写、无 DRAM flag 门闸）；BLD 的擦/写函数本身也不检查任何 unlock 位。DirectUSB 的“Firmware Programming”根本不让 BLD 的 NAND 驱动去写 flash，而是把一份“烧写器镜像”收到 **0xC0100000** 后**跳过去执行**。

---

## 1. DirectUSB 侧：Firmware Programming 调用链

### 1.1 入口与默认参数

- 主窗体构造：`m_iBootType = 1`（FirmwareProgramming）、`m_iDownloadDSP = 1`、`m_checkPreDownload = false`、`m_iPatchCheckFW = 1`（DU:18977-18982）。
  → 默认一次 Download 的 `flag = 1 | 2 | 4 = 7`。
- `amba_main.SetupBootFile`（DU:5462）：按 boot_type 0/1/2 把对应文件写进 `boot_file[]`（`AMBA_Set_Boot_File(file_type, path)`，每种 512 字节，`boot_file+0`=BLD，`+512`=FirmwareProgramming 文件，`+1024`=Kernel）；先 `ConvertELF()`：`.elf` 会被 `DumpELFSegments` 摊平为同名 `.e2b` 纯二进制（按 p_paddr 升序拼接 PT_LOAD 段，DU:21018-21184）。
- `console_help.txt`：`/BL`=Boot Loader 文件；`/FP`=Firmwave Programming File（例：`amboot_hal_kernel_romfs_dsp_release.elf`）；`/KP`=Kernel。即 **/FP 选的就是“固件包”**。

### 1.2 调用链

```
DownloadProcess (DU:7808)
  ├─ SetupBootFile()
  ├─ GetPreDownload()→AMBA_Set_FWPROG_Cmd(data,count=8)   ; 仅勾选 "Enable Pre-Download Data" 时
  ├─ flag = 1(boot_type) |2(DSP) |4(Verify) |0x20(LoadHAL) |8(PreDownload)
  └─ CreateThread(DownloadProcessDevice) per device
DownloadProcessDevice (DU:7777)
  └─ AMBA_USB_Download(dev, boot_type=1, flag) (DU:9883)
        flag |= 1;  state==0(BootROM) → AMBA_USB_BLD_First()  ; 载 HAL(若芯片表[129])+a7l.bin 到 0xC0000000 并 exec，等 usbdl(state=1)
        state==1(usbdl) → flag |= 0x10
        → AMBA_Load_Kernel(dev, flag) (DU:11135)
             AMBA_Chip_Get_Firmware_Address(null,null,&memfwprog,&kernel)
  ...
  if (num==0 && boot_type==1 && (flag&4)) AMBA_USB_Check_FWPROG(dev)  ; 轮询/解码结果
```

`AMBA_Load_Kernel`（flag&1 分支，DU:11148-11169）拿到的地址（A7L）：`amboot=0xC0000000, hal=0xC00A0000, memfwprog=0xC0100000, kernel=0xC0100000`
（`AMBA_Chip_Init` DU:4771：`chip[790]=dram_start+0x0FFFFFFF, [791]=dram_start, [792]=+0xA0000, [793]=+0x100000, [794]=+0x100000`；`board.ini [a7lbub]` 里 `MEMFWPROG_OFFSET` 被注释掉，故保持默认；`arch_ver=7500`，chip 结构体在 DirectUSB.exe 的 RVA `0x52428`，[0]=7500、+4="bld\a7l.bin"、+0x204[129]=1、+0x208="sv\a7l"、+0x314…=0x60000000/0x70000000/0xC0000000）。

两条分支：
- `checkFW(flag&4)==0` 或 `flag&0x10`（本来就在 usbdl）：直接
  `AMBA_Load_Kernel_File(boot_file[1], &sz, 7, flag, dst=0xC0100000, jump=0xC0100000)`；
- `checkFW!=0 && flag&0x10==0`（默认场景：从 BootROM 起步）：
  1. `AMBA_Load_Kernel_File(boot_file[1], &sz, flag=2, flag2=flag, dst=0xC0100000, jump=0)`（只拷贝）；
  2. `AMBA_Patch_FWPROG(handle)`；
  3. `AMBA_Clear_FWPROG_Result(dev)`；
  4. `AMBA_USB_Simple_Jump(handle, 0xC0100000)`（cmd0 p0=21,p2=0xC0100000）。

### 1.3 线上命令（simple 协议）

`AMBA_USB_Simple_Send(handle, buf, size, flag, p0=dst, p1=jump)`（DU:10587）：
1. `AMBA_USB_Simple_Command(handle, cmd=0, p0=flag, p1=dst, p2=jump, p3=0)`；32B 包 `<0x55434D44 "DUCM",0,flag,dst,jump,0>+0xFF`
2. 读 16B `<0x55525350 "PRSP",…>` 应答
3. `AMBA_USB_Simple_Command(handle, 1, crc32(buf,size),0,0,0)`
4. `AMBA_USB_Simple_Data(buf, size)` bulk OUT 整包数据
5. 反复读 16B PRSP（设备端“烧写中/完成”状态），直到 `rsp.err==0`

`AMBA_USB_Simple_Memory_Read/Write` = `cmd0 p0=8, p1=1/2, p2=addr, p3=data`；`Simple_Jump` = `cmd0 p0=21(0x15), p2=addr`。

### 1.4 FWPROG 两个内存块（“命令块 / 结果块”）

由 `AMBA_Parse_FWPROG_Address(buffer)`（DU:10367）决定，`buffer`=待烧文件头：
- `result_addr = buffer[16]`（文件偏移 0x40），`cmd_addr = buffer[20]`（文件偏移 0x50），
- 若不在 `[dram_start, dram_end]` 则回退默认：
  - arch 9000/12000：result=`dram_start+0xFFE00`；
  - 其它（**含 A7L 7500**）：result=`0xC00A0000`（dram_start+0xA0000）；
  - cmd=`0xC00FFB00`（dram_start+0xFFB00）。
- 存入 `amba_download+376`（result）与 `amba_download+380`（cmd）（struct `amba_download_info_s`，384B）。

**结果块**（`AMBA_USB_Check_FWPROG` DU:10258，读 22 个 word，`AMBA_Clear_FWPROG_Result` DU:9791 启动前清零 22 word）：
- 格式 A（`result[0]==0xB0329AC3`）：`result+8` 起 20 个 part 结果字，对应 `fwprog_part_name` = `BST,PTB,BLD,HAL,PBA,PRI,SEC,BAK,RMD,ROM,DSP,LNX,SWP,ADD,ADC,RAW,STG2,STG,PRF,CAL`（从 DirectUSB.exe 提取；arch≥9000 且 ssp_part_tab 解析成功时改用自定义表）。
- 格式 B（`result[8]==0xB0329AC3`）：`+0 BST,+4 BLD,+8 PBA,+12 PRI,+16 BAK,+20 RMD,+24 ROM,+28 DSP,+32 magic,+40 HAL,+44 SEC`。
- 首 word 不是 magic → 整体判失败。

**命令块**（仅 `flag&8` 即勾选 Pre-Download 时）：`AMBA_Set_FWPROG_Cmd(data,count≤8)` 把 8 个 u32 存到 `amba_download+4..+36`；
`AMBA_Load_FWPROG_Cmd`（DU:9816）写 `cmd_addr`：`[+0x00..+0x1C]`=8 个预置字，`[+0x20..+0x2C]`=4 个 0（清零回执区），`[+0x30..+0x6C]`=64B 序列号串（`amba_download+36`，来自 `AMBA_Get_FWPROG_SerNum`：`AMBA_Set_FWPROG_Serial_String` 或 "…%010u"）。
`AMBA_Check_FWPROG_Cmd`（DU:10112）烧完后读 `cmd_addr+0x20..+0x2C` = `{err, data, str_len, str_ptr}`；`str_len>0` 时再按 `str_ptr` 读回 ≤256B 错误串到 `amba_download+116`（`AMBA_Get_FWPROG_Result_String`）。
→ 结论：**命令块只承载“预置 8 字 + 序列号”，回执 4 字 + 字符串指针；没有任何 magic/密码/解锁字段。**

### 1.5 AMBA_Patch_FWPROG（DU:11009）到底做什么

- 在 `memfwprog(0xC0100000)+32 .. +32+336` 与 `+344 .. +344+336` 各扫 84 个 word，找 `0xE1200070`；
- 找到后把该处 2 个 word 覆盖为：`mov r4, #(amboot & 0xC0000000)`（模板 `0xE3A04100 | (amboot>>30)`，A7L→`0xE3A04103`=`mov r4,#0xC0000000`）+ `bx r4`（`0xE12FFF14`）；
- 然后用 `cmd0 p0=8,p1=2`（simple mem write）逐个写入。
即：**把上传镜像里的一个跳板（原本 bkpt 占位/回 boot 的桩）改成“跳回 0xC0000000（BLD 复位向量 → 0xC0000040）”**。属于回跳补丁，不是解锁，且只在“Verify 打开 + 从 BootROM 进入”分支才用到。

### 1.6 AMBA_Check_FWPROG_flag（DU:10159）与那串名字

```
flag = 低24位 code | 高8位 reason
reason = flag>>24：非0 → 打印 "<name>:\tFAILED!\t(code, reason)\t<原因串>"，返回 -1
reason == 0 且 code != 0 → 打印 "<name>:\tsuccess\t(code)"（仅提示，不算失败）
```
`reason(1..18)` 对应原因串：`1 Invalid magic / 2 Invalid length / 3 Invalid CRC / 4 Invalid version number / 5 Invalid version date / 6 Too many bad blocks / 7 Get PTB failed / 8 Set PTB failed / 9 Invalid file / 10 Invalid flag / 11 Not enough memory / 12 FIFO open failed / 13 FIFO read failed / 14 Invalid payload / 15 Illegal header / 16 Invalid extra magic / 17 Pre process failed / 18 Post process failed`（BLD 侧同一套枚举：`0xc001fd50` 表 `[0]="program ok",[1]="wrong magic number",[2]="invalid length",[3]="invalid CRC32 code",[4]="invalid version number",[5]="invalid version date",[6]="program image failed",[7]="get ptb failed",[8]="set ptb failed"`）。

名字含义（与 `part_table.txt` 的 `PART_*` 一致，是**Ambarella flash 分区名**，不是 BLD 能力位）：
`BST`(0 引导头/≤2KB 的 boot strap)、`PTB`(1 分区表)、`BLD`(2 引导加载器 usbdl)、`HAL`(3)、`PBA`(4)、`PRI`(5 主固件)、`SEC`(6 第二/安全镜像)、`BAK`(7 备份)、`RMD`(8 ramdisk)、`ROM`(9 romfs)、`DSP`(10)、`LNX`(11 内核) + (12..19) `SWP/ADD/ADC/RAW/STG2/STG/PRF/CAL`。
每个字表示**该分区本次烧写的成功/失败（原因码）**，不是“编程能力/状态机”位。BLD 的 `diag nand part`/`erase` 帮助文本里的分区列表也是同一组名字（a7l.bin `0xc001a738` 处 21 个字符串表，最后一个是 `all`）。

---

## 2. BLD（a7l.bin）侧的对应实现

### 2.1 simple 协议分发（与 HANDOFF §4 对照）

- `0xc0003fc8`：校验 `0x55434D44`，按 `cmd` 跳转：`0→0xc000339c(cmd0) 1→0xc0002b6c(crc) 2→0xc00035f4(upload) 3→0xc0002c40 4→0xc00037c0(inquiry)`。
- cmd0（`0xc000339c`）字段映射（packet `[+8]=p0 [+0xc]=p1 [+0x10]=p2 [+0x14]=p3`）：
  - `[0xc0033c18+0] = p0`（flags，状态机用）
  - `p0&2`：`[state+0x1c] = p1`（接收/目标地址，须在 0xC0000000..0xCFFFFFFF，否则回退 0xC0100000，打印 "Invalid recv address"）
  - `p0&4`：`[state+8] = p2`（跳转地址，同样校验、回退 0xC0100000）
  - `p0&8`：`p1=1` 读 `[p2]`；`p1=2` 写 `[p2]=p3`；`p1=3` → `0xc0014e80/0xc001429c/0xc0005b28` 初始化 NAND（打印 "Init Nand"）；`p1=4` → `0xc0012968(3)`（"Init sm_dev"）
  - `p0&0x10`：`[state+4]=1`
  - 回应 `0x55525350` + r0(root=读到的值) + r1。
- cmd0 flags 在 DirectUSB 里的用法：`1`=需要“取地址后执行/下载”，`2`=设 dst，`4`=设 jump，`8`=内存读写子命令，`0x10`=置 [state+4]，`0x15`=直接跳（1|4|0x10）。
- usbdl 主循环 `0xc0004984`：`while ([state]&1)==0: usb_task(0xc00043e8)`；退出后 `r4 = ([state]&4) ? [state+8] : 0xC0100000`；做 USB 掉线寄存器写、关 cache/IRQ → 打印 **"Start to run...\r\n"**（`0xc0019eb0`）→ `blx r4`。
  → **DirectUSB 的 `cmd0 p0=7, p1=p2=0xC0100000` 效果 = 把镜像收进 0xC0100000 后 `blx 0xC0100000`**。这就是“正规烧写”的触发点。
- 另有 CLI 入口 `0xc00047c4(buf, jump, mode)`（仅由 CLI `usbdl` 命令 `0xc000fa54` 调用，UART/命令行走）：mode=1 → `0xc000468c(1)` 打印 **"Download 1 firmware programming file\r\n"** → `0xc0004570(0xC0100000)`（打印 "Target address: 0x…"，把 0xC0100000 写入 `state+0x1c`，跑 usb_task 收数据）→ "firmware program is loaded\r\n" → "Start to run..." → `blx 0xC0100000`；mode=2 → "Download 4 kernel files"（收 4 个文件到 0xC0100000/0xC3E00000/0xC3F00000/0xC3EB9C00）；mode=0 → `usbdl exec`。
  `0xc0004984(mode=0x80)` 也同样走 `0xc000468c(1)` 后 `blx 0xC0100000`（另一条 CLI/工厂入口 "Entered USB download mode"）。
  **注意：这两处 "Download 1 firmware programming file" 字符串属于 CLI/`usbdl fwprog` 路径；DirectUSB 走 simple cmd0 时不打印它。**

### 2.2 0xC0100000 上跑的是什么

- 地址 0xC0100000 = 芯片表里的 `memfwprog`（内存驻留烧写器），也是 BLD 的 fwprog 引擎 `boot firmware` 命令（CLI，XMODEM 收到 0xC0100000 后调用）的图像缓冲。
- 从 `AMBA_USB_Check_FWPROG` 的行为看，该镜像运行后仍响应 simple 协议（`cmd0 p0=8,p1=1` mem read），并把 22-word 结果结构写到 result_addr、把回执写到 cmd_addr+0x20 → 它是 **Amboot 家族的 “fwprog/memfwprog” 构建（链接在 0xC0100000）**。`extracted/` 里没有这份镜像（只有 `bld/a7l.bin` 各芯片与 `sv/ambhal.bin`），故其内部无法逐条核对；但 BLD 内保留了同源代码的 fwprog 引擎（下节），可以代表其逻辑。

### 2.3 BLD 自带的 fwprog 引擎 `0xc00088ac(image_ptr, size, flag)`（“boot firmware”）

调用者仅 `0xc001007c`（CLI `boot firmware` 分支：XMODEM 收到 0xC0100000 后 `bl 0xc00088ac(0xC0100000, size, 0)`）。
流程（字符串序列见脚本输出）：
1. 校验镜像容器：每分区 0x100 字节头块（`flpart_t`: `+0 crc32,+4 ver_num,+8 ver_date,+0xc img_len,+0x10 mem_addr,+0x14 flag,+0x18 magic=0x8732DFE6`），图像数据在 `头+0x100`；打印 `\tcrc32/ver_num/ver_date/img_len/mem_addr/flag/magic`；"… code found in firmware!"/"… code is not correct!" 检查 4 个 "code" 位（0x307 / 0x100f0 掩码）；
2. `0xc0013514()`（RCT/sector-media 状态）、`0xc0012728()/0xc001284c()`（sector-media 启动参数 `0x90ABC314` 描述符，打印 "program sm boot parameters"）；
3. 在**栈上**（`sp+0x210`，22 word）构造结果结构：`[0]=0xB0329AC3`，`+8..+0x44`=各分区结果字（`reason<<24 | detail`，reason 1..8，detail 由 `0xc0004e60` 打印），打印 `\r\n------ Report ------\r\n` 与每分区 `name:\t success / *** FAILED! ***`，失败则 `\r\n\t- Program Terminated -\r\n` 退出；
4. 通过后对 15 个分区依次 `0xc0004f80`（进度/CRC）→ `0xc0008184(分区号, 头指针, 标志)`（擦+写+回读校验）；
5. 全部成功 → `0xc0004e60(0)` 打印 **"program ok"**。

### 2.4 `0xc001fd50` 附近两处引用（回答“到底干嘛”）

- `0xc001fd50` 是**错误/状态字符串指针表**：`[0]="program ok" [1]="wrong magic number" [2]="invalid length" [3]="invalid CRC32 code" [4]="invalid version number" [5]="invalid version date" [6]="program image failed" [7]="get ptb failed" [8]="set ptb failed"`；紧邻的 `0xc001fd74` 是分区名表 `bst,ptb,bld,hal,pba,pri,sec,bak,rmd,rom,dsp,lnx,swp,add,adc,raw,stg2,stg,prf,cal,all`（`0xc001a738` 起）。
- `0xc0004e60(index)`：**纯打印函数**。`index>0` → `"\r\nfailed: (" + 表[index] + ")!\r\n"`；`index==0` → 打印 `"program ok"`；`index<0` → 打印 `表[-index]`。**不写任何寄存器/内存标志**。
  调用者：`0xc00088ac`（15 处，报告各分区失败原因）、`0xc000968c`（1 处，收尾打印）。
- `0xc0008184`（"program ok" 所在引擎里真正干活的分区烧写函数，14 次调用）：见下节，**它也没有解锁动作**。

### 2.5 烧写路径逐层（含寄存器/标志核查）

```
0xc00088ac → 0xc0008184(part_idx r5, flpart 头 r4, ...)
   0xc00081d4: ldrb r3,[r4,#0x14]      ; flpart.flag 低字节
   0xc00081f0: lsr r3,#3; and #1
   0xc0008200: str #1,[0xc0033e2c + part_idx*20 + 0x104]
   0xc0008208: str r3,[0xc0033d40 + 0xe4]   ★ 唯一写进 NAND 上下文的“烧写前状态”
   0xc000820c..: 打印 "program <name> to NAND flash ...\r\n"(0xc001a4a4/0xc001a4d0)
   → 0xc00051cc 头/CRC 校验；0xc0005bcc/0xc00074bc 读回比对
   → 分派：分区0(bst) / 其它：
       0xc0006030(buf,len,blk,nblk,cb,0)   ; 逐块擦→逐页写→回读→memcmp
       0xc000533c / 0xc0006314 / 0xc00074bc ; 变体（sector-media / 带 spare / 带 PTB 等）
0xc0006030 → c0013a88(block) 擦 ; c0013d94/c0013bc8 批量擦 ; c0013f5c(blk,page,cnt,buf) 写页 ; c0014740 读页
0xc0013a88 擦: [0x60001080]=0x800000 ; [0x60001000]=1 ; [0x60001120]=[0xc0033d40] ; [0x60001124]=(block*pages_per_block<<11)|9 ; [0x60001150]=0 后轮询 bit0 ; 读 [0x6000108c]；再 [0x60001124]=0xc 收尾
0xc0013f5c 写: sl=[dev+0x70]（HY27U1G8F2B 表项=1）→ 取 0x11 分支： [0x60001000]=0x11, [0x60001120]=[0xc0033d40]|0x4000000|0x20000；
               DMA 描述符 0x60012300|=0x9E000000|0x800000, +304=len, +308=0x60000000, +30c=0；[0x60001084]=列/行地址, [0x60001080]=(page*0x800)|0xC6000000|0x800000；[0x60001124]=0xc
```

**对 `[0xc0033d40+0xe4]`**：是从镜像头 `flpart.flag` bit3 抄进来的“每分区特性位”；在 `0xc0007a5c-0xc0007ac0` 里会被临时清 0 再恢复（写 PTB/meta 阶段）；在 `0xc0006490` 里 `tst #1` 决定写完后再处理 spare/OOB。**与写保护无关。**

**调用图可及集的“外设字面量”扫描（0xc00088ac 起 BFS 3 层）**：只有 `0x60001000`（NAND 控制器）、`0x60012000`（NAND DMA）、`0x70005000`（UART 打印）三处。**没有任何 `0x7000b000`(GPIO)、没有 `0x7000xxxx` 其它块、没有 RTC/时钟/PLL、没有一次性 magic 写、没有读芯片表/OTP/efuse 的安全校验分支**。写入 NAND 控制器的寄存器集合与“读页 `0xc0014740`”完全对称（只是 opcode/地址不同）。

---

## 3. 结论 & 对“擦了/写了返回 0 但 flash 不变”的意义

1. **正规链路**：BootROM(0008) →(BST 协议载 a7l.bin 到 0xC0000000 并执行)→ usbdl(state=1) → simple `cmd0 p0=7,p1=p2=0xC0100000` + `cmd1(crc32)` + bulk OUT → BLD 把固件烧写器镜像收到 **0xC0100000** → "Start to run..." → `blx 0xC0100000`。**写 flash 的是 0xC0100000 上那份镜像（memfwprog），不是 BLD 的 NAND 驱动**；DirectUSB 之后只做 `AMBA_USB_Reinit_Wait(state=1)` + 读 22-word 结果块（magic `0xB0329AC3`）解码。可选的“预置数据/序列号块”在 `0xC00FFB00`（8 个 u32 + 4 字回执 + 64B SN），不是解锁数据。
2. **没有“解锁类”前置**：整个可及集内唯一的非易失状态副作用是 `[0xc0033d40+0xe4] = (flpart.flag>>3)&1`；没有任何解锁寄存器、GPIO 拉高、时钟使能、magic key 写或安全校验“先解锁再写”的分支。`AMBA_Patch_FWPROG` 只是把镜像里的回跳桩改写成 `mov r4,#0xC0000000; bx r4`。
3. 因此：既然连 Amboot 自带的 `0xc0006030`（擦→写→回读→memcmp）都返回 -6，且擦/写寄存器序列与正常读路径同构、状态寄存器干净而介质不变，问题**不在 BLD 软件缺少使能**。排查应转向 BLD 之外：NAND 芯片 WP# 引脚/焊盘状态与上电时序、BootROM 阶段/时钟（`0xc0000f58(0x21,4)` 之类的时钟使能是否在裸机流程里就绪）、以及“绕过 DirectUSB/BootROM 初始化”时是否漏了 BootROM 会做的控制器/引脚设置。提示：DirectUSB 自身在 BootROM 态只额外做过 `AMBA_Init_Frequency` / `AMBA_Init_GPIO`（写 APB `0x70000000+0x9000/0xa000/0xe000/0xf000/0x11000/0x12000` 的 GPIO 块，`a7lbub` 的默认值全是 dir=0 输入、AFSEL 0xfffdc1ff，并不驱动 WP#）。
4. 若要在“正规”路径上复刻：最省事的做法是直接按 §1.6 的 32 字节包发 `cmd0(0, 7, 0xC0100000, 0xC0100000, 0)` → `cmd1(crc32)` → bulk OUT 一份 **memfwprog 镜像**，再按 magic `0xB0329AC3` 的结果块读状态；而不是去直调 `0xc0013a88/0xc0013f5c`。

### 附：关键地址/常量速查

| 项 | 值 |
|---|---|
| simple 包 magic / 应答 magic | `0x55434D44`("DUCM") / `0x55525350`("PRSP") |
| BLD cmd 分发 / cmd0 | `0xc0003fc8` / `0xc000339c` |
| usbdl 主循环（Start to run + blx） | `0xc0004984` |
| CLI usbdl 处理 / "Download 1 firmware programming file" | `0xc00047c4` / `0xc000468c`（串 `0xc0019df4`, `0xc0019e1c`） |
| BLD fwprog 引擎 | `0xc00088ac`；分区烧写 `0xc0008184`；批量烧写 `0xc0006030`/`0xc0006314` |
| 擦 / 写页 / 读页 | `0xc0013a88` / `0xc0013f5c` / `0xc0014740` |
| NAND ctx / 特性位 | `0xc0033d40`（+0x00→`0x60001120`；+0xe4=flpart.flag bit3） |
| 错误串表 / 分区名表 | `0xc001fd50` / `0xc001fd74`（`"program ok"`@`0xc001a68c`，`"program image failed"`@`0xc001a700`）；打印函数 `0xc0004e60` |
| fwprog 结果 magic | `0xB0329AC3`；flpart magic `0x8732DFE6` |
| DirectUSB：FWPROG result/cmd 默认地址(A7L) | `0xC00A0000` / `0xC00FFB00`（来自文件 +0x40/+0x50） |
| A7L 地址：amboot/hal/memfwprog/kernel | `0xC0000000 / 0xC00A0000 / 0xC0100000 / 0xC0100000` |
