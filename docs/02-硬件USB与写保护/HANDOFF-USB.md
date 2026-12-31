# J501／A7LS 硬件侧接力交接：USB → BootROM → a7l.bin → usbdl → dump/读写

> 更新时间：2026-12-30 23:55
> 状态：**拉全 flash 已完成；payload 执行后回 usbdl 已打通（payload_reinit3，1s 回）；NAND 擦/编程函数可调且返回 0，但擦/写实测都不生效（报成功、flash 不变），疑硬件写保护 → 见 §7。设备当前在 usbdl 上存活（`4255:0001`），可直接继续。**
> 设备当前状态：活着（usbdl 4255:0001，如断线则第 0 节按键插电）。

---

## 0｜开新会话第一步（恢复 usbdl）

1. 请用户**按键插电**（按住进入 0008 的键上电）→ `4255:0008`。
2. `python -X utf8 -B a7l_ddr_init.py init`
3. `python -X utf8 -B bld_run.py --patch-usb-irq --patch-mode --patch-gate --load-hal --watch 15`
   → 应出现 `4255:0001`（usbdl）。
4. 之后用 `usbdl_simple.py` 的 `Usbdl`；`init_nand` 之后 `0xc0033d40` 槽表才有内容（见 §7）。

---

## 1｜设备与驱动

- 360 行车记录仪 J501，Ambarella **A7LS**（CPU **Marvell PJ4 / ARMv6 兼容**；**不要用 movw/movt**，Amboot 里 0 条）。
- NAND：SK hynix **H27U1G8F2BTR-BC**，128MiB，TSOP-48。几何（实测 `0xc0033d40`）：`+0x30=0x400`、`+0x34=0x800`(page)、`+0x38=0x40`、`+0x3c=0x40`(pages/block)、`+0x40=0x20000`(block)。
- BootROM 模式：`4255:0008`（iProduct=A7L）；usbdl：`4255:0001`（EP 0x01 Bulk OUT 512 / 0x81 Bulk IN 512）。
- 驱动：Zadig WinUSB 绑过 0001 与 0008。枚举用 PnP：`Get-PnpDevice -PresentOnly | ? {$_.InstanceId -match 'VID_4255'}`。
- **坑：只能 mem_read DDR 地址**（0xc0000000 区域的 RAM）。读非法/外设地址（0x840、0x6000xxxx 等）会卡死设备（本会话被 `mem_read(0x840)` 卡死过一次）。

## 2｜BootROM 命令模式（0008）

- 读 4B：`ctrl IN 0xC0, bReq=0, wValue=addr>>16, wIndex=addr&0xffff`；写 4B：`ctrl OUT 0x40` 12B `<0x30000000,addr,val>`；exec：`ctrl OUT 0x40` 12B `<0x00010000,addr,0>`。
- 读 `0x60000000`/`0xFEE00000` 会卡死。

## 3｜进 usbdl 的关键（bld_run.py）

（同前，未变）
- 载 a7l.bin 到 `0xC0000000`，exec `0xC0000040`；必须补丁 `--patch-usb-irq`（0xc0004db8→stub 0xC0021640）、`--patch-mode`、`--patch-gate`、`--load-hal`。
- 备用补丁 `--patch-extosc`、`--patch-norom` 未用。

## 4｜usbdl simple 协议（usbdl_simple.py）

`OUT 32B=<0x55434D44, cmd, p0, p1, p2, p3>+0xFF → EP 0x01`；`IN 16B=<PRSP, err, r0, r1> ← EP 0x81`

- cmd0（`0xc000339c`）：`p0`=flags 写入 `[0xc0033c18]`；
  - bit1 `p1`=dst（校验在 [0xC0000000,0xD0000000)）→ `[state+0x1c]`
  - bit2 `p2`=jump（同样校验）→ `[state+8]`
  - bit3：`p1=1` 读内存 `[p2]`→r0；`p1=2` 写 `[p2]=p3`；`p1=3` init nand；`p1=4` 其它
  - bit4 → `[state+4]=1`
  - `flag=7`：send（下载执行）三步：cmd0(p0=7,p1=dst,p2=jump) → cmd1(crc) → bulk data；`flag=2`：只拷贝不执行；**`p0=21(0x15), p2=addr`：直接跳转**（bit0|bit2|bit4）。
- cmd1（`0xc0002b6c`）：p0=crc → `[state+0x24]`，置 `[0xc0033c44]=1`。
- cmd2（`0xc00035f4`）：p1=upload 码。码 10..15 → 槽 0,2,5,8,9,10（槽号写死在 `0xc0003170` 跳转表）；码 16/17 → 0x1000 PTB。内部 `0xc000af20(槽, buf=0xc3d00100(+?), len=PTB槽len, flag)`：
  **offset = `[0xc0033d40+0x40] × [0xc0033d40+(槽+0x11)*4]`** → `0xc0014c84(buf, offset, len)`（按字节偏移读 flash，遇坏块跳过）。
- cmd3：触发 bulk IN（用 `[state+0x10]`=buf、`+0x14`=len；即“bulk 读任意 DDR”）。
- **upload 返回体**：`len+0x100` 字节，**前 0x100 字节是该槽的 PTB 描述符头**，镜像从 `+0x100` 开始（cmd10..16 都如此）。
- 跳转（cmd0 p0=21）：应答先回，然后 exec。

## 5｜已 dump 的数据（`nand_dumps/`）

- （旧）cmd10/11/12/14/15/16（槽 0,2,5,9,10,PTB）——含 0x100 头。
- **新**：`slot6_via15.bin`(原样 0x419100B)、`slot6_kernel.bin`(0x3ef5ac)、`slot11_ubi.bin`(0x17a0000，189 PEB / 187 VID：vol0=174、vol1=13；PEB0/1 仅 EC 头)、`ubi_00..05.bin`(6×0x419000 的读块)、`full_00..31.bin`(32×0x419000 = 全 128MB 逻辑读流)。
- 几何/槽表（实测，`init_nand` 后）：`unit=0x20000`；块号 s0=0,s1=1,s2=3,s3=6,s4=8,s5=20,s6=81,s7=145,s8=0(空),s9=147,s10=199,s11=235,s12=556,s15=749 → 偏移=块×0x20000（s6=0xa20000, s11=0x1d60000）。
- **坏块跳过**：`0xc0014c84`/`0xc0014b40` 读时经 `0xc00057cc` 判坏块并跳过，大请求跨坏块内容前移（chunk1→2 overlap 不一致即此；probe 63/64/65 验证）。kernel/UBI 是按 Amboot 逻辑语义读的、结构自洽可用；全片备份的物理对齐待坏块表校正。
- 写测试目标选 **block 700**（offset 0x5780000）：处于全 0xFF 空白区（block 672..768 全 FF）。

## 6｜payload 执行后回 usbdl（已打通 ★）

exec 路径（`0xc00049d8` 循环）：`[0xc0033c18]&1` → 取 `[state+8]` → `0xc0004a08..4a48` 写 USB 控制器寄存器（`[c0033c60+4]=0x60006400`：`[P]=4,[P+4]=0x400,[P+0x10]=-1,[P+0x18]=-1`，**设备会从总线掉**）→ cache clean/关 I/D → 关 IRQ（cpsr I/F）→ `[0xc00ffffc]=0xc0004a08` → `blx target`。

**成功 payload 配方（`payload_reinit3.bin`，96B，实测设备 1 秒回到 usbdl，marker 0xc00f0000=0x1234 ✓）**：
1. `bl 0xc0000534`（I-cache on）；`bl 0xc0000578`（D-cache on）
2. **先开中断**：`mrs r3,cpsr; bic r3,r3,#0xc0; msr cpsr_c,r3`
   —— `0xc000418c` 内部 `bl 0xc0001fe0(2)` 轮询 `[0xc0033c08]`（中断处理置位），**没开 IRQ 会死等**（payload_reinit2 就是这错）
3. `bl 0xc000418c`（USB PHY）→ `mov r0,#0xc; bl 0xc00010c4` → `[0xc0033c48]=1` → `bl 0xc0003cdc`（USB dev init）
4. 写 marker → `[0xc0033c18]=0` → `b 0xc00049d8`（r4=state）

**失败教训**：`payload_ret`(bx lr) → 0xc0004a80 → pop 回 CLI 调用者；`payload_jumpback` 不清 state 会立刻再 exec 死循环；只清 state 不重初始化 USB（payload_min）回不来（控制器被 exec 改掉）。`0xc0000ed8`（清 INTC）不必要、别用（用 msr cpsr 直接开即可）。
- 主机侧：`write_words` mem_write payload → `u.cmd(0,21,0,0xc0100000,0)` → 关句柄 → 轮询 `Usbdl()`+mem_read 等回来（约 1s），读 DDR 里 mailbox/缓冲即可。
- 另：payload 代码里 **Windows 下务必把运行输出落盘**（别用 tail 截断），否则失败时看不到关键打印（wtest 第一次就是这样丢的日志）。

## 7｜NAND 写：函数都能调、都报成功，但擦/写都不生效（未解）

- 擦：`0xc0013a88(block)` → 返回 0（内部 `[0x60001000]=1`、`[0x60001124]=offset|9`、`[0x60001120]=[c0033d40]`、轮询 `[0x60001150]`、状态 `[0x6000108c]` 测 0x6000000）。
- 页编程：`0xc0013f5c(block, page, count, buf)` → 返回 0（`0xc0000744(buf,len)` clean cache → DMA 描述符 `0x60012300/304/308/30c`（前缀 0x9e000000|0x800000，src=buf、dst=0x60000000）→ `[0x60001084]=offset`、`[0x60001080]=0xc6000000|len|0x800000` → 等中断 → 状态校验 → `[0x60001124]=0xc` 第二段 → 返回）。
- `sl/fp`：`[0xc0036500]=10` → 设备描述符表 `[0xc0020e04+10*4]=0xc001d1c8` = "HYNIX HY27U1G8F2B_128MB_PG2K"（in a7l.bin 文件内），`+0x70=1` → 读走 op=0x15、写走 op=0x11 分支（正常，非加密）。
- 高层 `0xc0006030(buf, len_bytes, start_block, block_count, cb, 0)`（Amboot 自己的“program … to NAND flash”路径：擦→逐页 `0xc0013f5c`→`0xc0014740` 读回→`0xc0001e90` memcmp→坏块跳过；`cb=0` 跳过回调；栈上两字）：**返回 -6（mvn r6,#5，即校验失败/内部失败）**。
- 坏块扫描（payload 调 `0xc00057cc(block)`，`0xc0013554()`=1 已初始化）：block 680..839 的坏块 = **683(类型1)、804(2)、807(2)**；**block 700 是好块**（所以不是坏块跳过问题）。
- **实测**（`payload_wtest2` 直调 / `payload_regs` 抓寄存器 / `payload_erase500` 擦+读）：
  - 直调擦 700→编程 page0→读回：erase_ret=0、prog_ret=0、read_ret=2048，读回全 FF；upload 读 entry 699/700 也搜不到 pattern。
  - 寄存器快照（0x60001000 区块）：擦后 `1080=00800000 1084=05780800 1120=02e00140`；编程后 `1080=46800800 1084=05780800 1120=06e20140 12300=1e800800 12304=c0101800 12308=60000000`，`108c=0`(无错)，`1150=0` —— DMA 指针推进了（+0x800，高位 bit31 被硬件清掉），状态干净，**但 flash 内容没变**。
  - **擦块 500（原含 UBI EC 头，非空）→ 返回 0，但块 500 的 `UBI#` 头原封不动** → 擦除同样不生效。
- 结论：写/擦“面”整体静默空转。嫌疑：**硬件写保护**（NAND WP# 引脚/GPIO、状态寄存器 block-protect）或控制器写禁能状态，Amboot 的常规流里应该有某步“解锁/使能”没做（`init_nand` 三函数 0xc0014e80/0xc001429c/0xc0005b28 只做识别/几何，只碰 0x60001000 没碰 GPIO）。
- 下一步：找写保护/使能路径（GPIO/寄存器）；核对 Amboot "program" 入口 0xc0008184 的参数/前置（它把 [r4+0x14]>>3 写进 `[c0033d40+0xe4]`）；对照 DirectUSB 正常刷机流程。注意 `0xc00025ac` 是“等按键”不是解锁。

### 7.1｜2026-12-30 深夜 四路并行离线分析结论（SUB_A..D.md）

- **SUB_A（2016 版 Amboot 对照）**：从 A7LS-Firmware.bin 0x1900 提取 PRK#1 → `amboot_2016.bin`(0x21ea8, crc dbf61afc) + `_amboot2016_ann.txt`。擦(a:0xc0013a88 / 2016:0xc0013a9c)、页编程(0xc0013f5c/0xc0013f70)、读页(0xc001494c/0xc0014dc8)、高层 0xc0006030/0xc0006250 **逐条 0 差异**；无任何解锁步骤。差异仅：兜底默认表项不同（a7l 默认 ST 32MB_PG512，2016 默认 Hynix 1G）、2016 多一个时序装载函数 0xc0014430。
- **SUB_B（0x60001000 区块全寄存器地图）**：无任何 unlock/key/保护寄存器。`0x60001000` bit0=NAND 占用使能(NAND 驱动=1，只有 SD/MMC 驱动会清)，bit1=BootROM 遗留(本机=0)，bit8 硬件置位；实测 0x101。`0x60001124` 命令只写 0x9(擦)/0xa(读ID)/0xc(收尾)/0x2；`0x6000108c`：bit24=完成、bit25/26=错；`0x60001140`：bit0=失败(实测 0x60 = 无失败，若按 Hynix SR 读还含 ready=1/WP=0)；`0x60001080`：bit31=忙、bit30=方向、低=长度；`0x60001084`=地址自增；`0x60012000+300..30c` DMA 描述符。`0xc0011450/0xc0011ad0/0xc0011b88/0xc0011308/0xc001155c/0xc00116f4/0xc0011970` 全是 **SD/MMC 驱动**(0x60002000/0x6000c000/0x7000b000)，不是 SPI/NOR。`0xc00008cc/0xa8c/0xb84/0xc1c`=对 `0x70009000/0x7000a000/0x7000e000/0x7001e000` 四个 GPIO bank 的单比特读改写。
  - **唯一“写类专属”动作**: `0xc0000b84(0x27)`（擦/编spare/编页开头；读页不调）→ `0x7000a000` bit7 置位；结束 `0xc0000c1c(0x27)` 清 0。init(0xc001429c)里 `0xc0000a8c(0x27)` 先配（+0x04 bit7 置 1、+0x18 bit7 清 0、+0x28 bit7 置 1）。
- **SUB_C（CLI/diag）**：CLI 命令表 0xc001fa20；diag nand erase/read/prog/verify/rclm=0xc0015b34/0xc0015d30/0xc0015efc/0xc00160f0/0xc0016678；无解锁。`[c0033d40+0xe4]` 不是锁，是“同时写 spare/OOB”特性位（=镜像头 flag>>3）。`xmdl`/`boot firmware` 的 fwprog 引擎 0xc00088ac 走 0xc0008184→0xc0006030，无前置解锁。
- **SUB_D（DirectUSB 正规链路）**：DirectUSB 烧写 = 载 BLD→usbdl→`cmd0(p0=7,dst=jump=0xC0100000)`+cmd1(crc)+bulk 数据 → BLD 把**独立的“烧写器镜像”(memfwprog, 链接在 0xC0100000)**收到後 `Start to run...`→`blx 0xC0100000`，**写 flash 的是那份镜像，不是 BLD 的 NAND 驱动**；结果块在 0xC00A0000(magic 0xB0329AC3)+命令块 0xC00FFB00。整条链无 unlock/magic/GPIO 前置。`AMBA_Patch_FWPROG` 只是改回跳桩。**但**：DirectUSB 在 BootROM 阶段会先做 `AMBA_Init_Frequency`/`AMBA_Init_GPIO`——按 board.ini `[a7lbub]` 往 6 个 GPIO bank(0x70009000/0xa000/0xe000/0xf000/0x11000/0x12000) 写默认(AFSEL/DIR/MASK/DATA；a7lbub: GPIO0 AFSEL=0xfffdc1ff DIR=0, GPIO1..3 AFSEL=0xffffffff DIR=0)；而我们的 bld_run.py 直载路径**没做这一步**。
- **新佐证（kernel）**：slot6_kernel.bin VA 基址=0x80008000。kernel DT/板级配置表(0x3cc800 区)里 `wp_gpio` 的允许值就是 **0x27(39)**（`ambarella-nand` 驱动的 wp_gpio）——与 a7l 的 `0xc0000b84(0x27)` 对上：**GPIO39 = NAND WP# 线**。GPIO bank 寄存器布局(由 DirectUSB 代码推)：+0x00 DATA、+0x04 DIR、+0x18 AFSEL、+0x28 MASK、+0x2c。即 a7l init 已把 GPIO39 设成输出+GPIO 功能，擦写前拉高、过后拉低。

### 7.2｜下一步硬件实验候选（设备在 usbdl 时跑 payload；每项均可一次 payload 做完）

1. **读寄存器快照（先做，纯只读）**：`0x7000a000 +0x00/+0x04/+0x18/+0x28/+0x2c`、`0x60010000 +0x24/+0x28/+0x2c`（pinmux）、`0x6000b04c`、`0x60001084/8c/1140/1150/1144/1000`，擦/编前后各一份存 DDR。
2. **pinmux 扫描**：payload 循环 m=0..4：`0xc0000f58(0x27, m)` → `0xc0013a88(700)` → `0xc0013f5c(700,0,1,buf)` → `0xc0014c84(0xc0103000,0x5780000,0x800)` → 记结果（每个 m 一组 mailbox）。看哪个 m 让写生效。
3. **模仿 DirectUSB 的 GPIO 初始化**：按 board.ini a7lbub 值写 6 个 bank（AFSEL/DIR/MASK/DATA），再擦/编。
4. **0x60001120 组合试**：擦时把 config 从 0x02e00140 改成 |0x04000000（同编/读）、|0x00040000、|0x00080000、|0x00000400。
5. 全失败 ⇒ 判定板级 WP# 不归 GPIO39 / 硬件层面限制，转查板子。

### 7.3｜本轮新增文件

| 文件 | 说明 |
|---|---|
| `amboot_2016.bin` / `_amboot2016_ann.txt` / `SUB_A.md` | 2016 Amboot 提取+反汇编+对照 |
| `SUB_B.md` | 0x60001000 区块全寄存器地图 + 解锁排查 |
| `SUB_C.md` | CLI/diag/fwprog 流程 |
| `SUB_D.md` | DirectUSB 烧写链路分析 |

### 本轮新增文件

| 文件 | 说明 |
|---|---|
| `mk_payload_wtest3.py` / `payload_wtest3.bin` | 调 0xc0006030 的写测试（-6） |
| `mk_payload_bbscan.py` / `payload_bbscan.bin` | 扫 block 680..839 坏块（结果见上） |
| `mk_payload_regs.py` / `payload_regs.bin` | 擦/编程后寄存器快照到 0xc0100820/0xc0100880 |
| `payload_erase500.bin` | 擦 block 500 + 读其头部（擦不生效实证） |
| `run_payload.py` | 通用注入+jump+等回+读 mailbox |

## 8｜文件（`D:/360行车记录仪/analysis/unattended/directusb/`）

| 文件 | 说明 |
|---|---|
| `a7l_ddr_init.py` / `bld_run.py` | 同前（进 usbdl） |
| `usbdl_simple.py` | usbdl 协议封装 |
| **`usbdl_table.py`** | **零执行取数**：`table`/`selftest`/`slot <idx> <out>`/`chunk <idx> <total> <prefix>`/`flashall <prefix>`（改槽10表项当读头） |
| `mk_payload_reinit3.py` / `payload_reinit3.bin` | **成功的回 usbdl payload**（先开 IRQ 再 418c…） |
| `mk_payload_reinit2.py` / `payload_reinit2.bin` | 顺序错（IRQ 后开）→ 死等，留档 |
| `mk_payload_min.py` / `payload_min.bin` / `jumpback_test.py` | 最小 jumpback（不回；留档）；`jumpback_test.py <payload.bin>` 通用注入+jump+等回 |
| `mk_payload_wtest.py` / `payload_wtest.bin` | 旧写测试 payload（顺序错，勿用） |
| `mk_payload_wtest2.py` / `payload_wtest2.bin` / `wtest2.py` | 写测试（擦/编/读回；返回成功但没落地），mailbox@0xc0100800、page@0xc0101000、读回@0xc0103000 |
| `mk_payload_wtest.py` 里 `Asm` 类 | 小 ARM 汇编器（ldr 字面量/str/add/mov/bl/b/blo），其它 payload 脚本都复用它 |
| `nand_dumps/` | cmd10..16、slot6_kernel.bin、slot11_ubi.bin、ubi_00..05.bin、full_00..31.bin、probe_33/63/64/65.bin、badblocks_u8.bin(空) |
| `_a7l_ann.txt` | a7l.bin 带字面量注释的全量反汇编（34251 行，grep 用） |
| `extracted/app/bld/a7l.bin` | BLD |

## 9｜速查

```bash
cd D:/360行车记录仪/analysis/unattended/directusb
python -X utf8 -B a7l_ddr_init.py init
python -X utf8 -B bld_run.py --patch-usb-irq --patch-mode --patch-gate --load-hal --watch 15

# 表/取数（需先 init_nand；table 会自动 init？不——table 前先跑一次 init_nand 或 wtest 里会做）
python -X utf8 -B -c "from usbdl_simple import Usbdl; u=Usbdl(); u.init_nand()"
python -X utf8 -B usbdl_table.py table
python -X utf8 -B usbdl_table.py selftest

# 注入 payload + jump + 等回
python -X utf8 -B jumpback_test.py payload_reinit3.bin
python -X utf8 -B wtest2.py
```


### 7.4｜官方 SD 升级包（B 路）与真包对照（2026-12-30 深夜）

- 官方包 = 项目根 `A7LS-Firmware-251 (1).zip` → `A7LS-Firmware.bin`（47,204,352 B，sha256 b41fb92b…，版本日期 2015-08-03）。与 REF(`analysis/j501_parts/A7LS-Firmware.bin` 2016-06/07) 的逐槽对比见 `analysis/unattended/COMPARE-251-vs-REF.md`。**251 比板上固件(2015-11/12)还早**——直接刷是降级。
- SD 升级代码在 **槽5 “Bootloader 升级程序”(0x728004 大块)镜像** 内：SD 检查候选 F+15d9ac（读 0x800 → F+d83f0 头检查）、升级主流程 F+d9478（T6 874 指令）、烧录分发器 F+d8934（PROM/NAND/SDMMC，2048B，擦-写-读-校验）。
- 真包复核（对 `d84b2` 逐条 Thumb 反汇编 + 251/REF 实测）：条件为 **B[i]>A[i] 时 D=B[i]−A[i] 须 >0xff**（此前“1..255”是旧误读）；两包 15 组全部满足（D 恰为“槽长+0x100”，如 251 i=2: 0x23278−0x1800=0x21a78=0x21978+0x100）。`+0x18` 魔数 0xA324EB90、CRC32、`+0x0c`=len−0x100 也全部通过。`+0x624` 型号名字段在 251/REF 都是全 0（空），说明空名可通过（或该字段语义需再看）。
- 结论：全系统重写是官方正经路径（SD 升级）；B 路可行但需补完触发/交接链。
- A 路本轮：`mk_payload_gpio.py` / `payload_gpio.bin`(2008B) / `gpio_run.py` 就绪——6 段寄存器快照存 `0xc0110000`（**输出必须避开 0xc0100000..0xc0100800 的 payload 本体；payload 超过 0x800 就会自毁**）。设备待再次插电后跑。

### 7.5｜2026-12-31 凌晨 A 线实测：GPIO39 快照 + pinmux 扫描（均未解决）

- 新 payload：`mk_payload_gpio.py`/`payload_gpio.bin`(2008B)+`gpio_run.py`（6 段快照存 0xc0110000）；`mk_payload_pmux.py`/`payload_pmux.bin`；`mk_payload_ctl.py`/`payload_ctl.bin`。
- **GPIO39 快照（重插电后 init_nand 完、payload 内实测）**：
  - `0x7000a000`(GPIO32..63 DATA)：S0/S1=0 → 调 `0xc0000b84(0x27)` 后 **=0x80(bit7 置位)** → `0xc0000c1c(0x27)` 后回 0 → 擦/写后 0。**拉高/拉低确实发生**。
  - `+0x04`=0x80(DIR 输出) `+0x28`=0x80(MASK) `+0x18`=0(AFSEL) 恒定；`+0x00` DATA 随 b84/c1c 变。
  - pinmux `0x60010024/28/2c = 0x02/0/0x02`（只有 pin33=bit1 mode4）；**pin39(bit7) 三位全 0**（=mode1 编码态）。`0x60003024/28/2c=0x11/0/0x3011`（pin0/4 mode4，pin12/13 mode0）。
  - `0x60001000`：S0=**0x105**(bit0|bit2|bit8，上一个是读 op=0x15 留下的 bit2) → 擦/写后 0x101；`0x60001140` 恒 0x60；`0x6000b04c` 恒 0x72。
- **pinmux 扫描（负结果）**：对 pin39 试 `0xc0000f58(0x27, m)` m=0..4，每个 m 擦700→编程页→读回：**全部 erase=0 prog=0 read=2048 但读回首字 FFFFFFFF（没写进去）**。
- **控制器整块 dump**（`payload_ctl.bin`）：`0x60001000..0x60001160` 只有 0x1000/0x1080/0x1084/0x1120/0x1128..13c(时序)/0x1140=0x60 非零；**另见 0x114c=0x7fff0000、0x1154=0x00300000、0x1158=0x00100080 三个 a7l 不引用的非零字段**（来源/含义未定）。`0x60012000` 块是 **4 份相同 DMA 描述符副本**（+0x000/+0x100/+0x200/+0x300：`2e800800 / 60000000 / c0103800`）。
- 结论：GPIO39 的 DATA/DIR 在寄存器层面完全按驱动预期工作；pinmux 0..4 也救不了 → “GPIO39=WP# 但没拉高”的假设不成立（要么这条线不是 WP#/未连到芯片、要么写失败另有原因）。设备本轮结束仍在 usbdl 活着。
- 剩余候选：① 擦除时给 `0x60001120` 加 `0x04000000`（或 0x40000/0x80000）配置位；② 换 op 值（擦用 0x11/0x15）；③ 研究 +0x114c/+0x1154/+0x1158；④ 模仿 DirectUSB AMBA_Init_GPIO 默认（a7lbub: GPIO0 AFSEL 0xfffdc1ff…）。若都不行 ⇒ 硬件层限制，转 B 路（SD 升级）。
- **2026-12-31 00:30 实验 1/2（负结果）**：`mk_payload_erasetest.py`/`payload_erasetest.bin`(1452B) 对 block 500 做 8 个擦除变体：① std `0xc0013a88` + 改全局 cfg 为 orig|0x04000000、|0x40000、|0x80000、|0x400；② 自定义寄存器序列 op=0x11/0x15 × cfg orig / cfg|0x4000000。**全部 st(0x108c)=0、resp(0x1140)=0x60、block500 首字仍 0x23494255（UBI# 未被擦）**。另查了 2016 Amboot 多出的 `0xc0014430`：只是从另一张表(desc+0x74..)经 `0xc0001598` 取时序字节，不是写 +0x114c/+0x1154/+0x1158 的。⇒ 到此为止 A 路可调的点基本试完（GPIO 拉高 OK、pinmux 0..4 无效、配置位/op 变体无效）；剩余只有 +0x114c/+0x1154/+0x1158 未解（疑硬件 strap/默认值），倾向硬件级限制，主推 B 路（官方 SD 升级）。设备本轮结束仍在 usbdl 活着。

### 7.6｜2026-12-31 凌晨 离线深挖：kernel FIO 驱动对照（未闭合，但线索更新）

- **kernel(slot6) 里的 FIO/NAND 驱动**（VA 基 0x80008000）：寄存器基址映射到 **0xf1170000**（虚拟），偏移语义与 a7l 的 0x60001000 一致（+0x80 状态/控制、+0x30c/+0x3f0 DMA、+0x124/+0x12c 等）；DMA 描述符结构同 a7l（0x300 带 bit31、+304 源、+308 目的、+30c 计数）；状态位同样 0x1000000/0x2000000/0x4000000（函数 0x80031790 判错 -1/-2）。
- **kernel pinctrl 的 GPIO “func” 语义**：func0 = 输入（+0x18&=~, +0x28|=, +4&=~）；func1 = 输出（+0x18&=~, +0x28|=, +4|=）；func2 = 复用（+0x18|=, +0x28&=~）。a7l 的 `0xc0000a8c` == func1(输出)，`0xc00008cc` == func2 → **a7l 确实把 GPIO39 配成了输出**（与快照一致）。
- **kernel FIO 里有两处常量写**：`[FIO+0x124]=0x3f770000`（函数 0x80035f24）与 `[FIO+0x12c]=0x00069300`（0x80035f00）——a7l 的 +0x124 是命令寄存器（写 offset|9、0xc、0xa、2），kernel 却写这俩常数（可能是新版 fio 的 init/magic；BL 扫描没找到调用者，可能经指针调用）。**待查**。
- LKML 有 2023 Ambarella S6LM 的 mainline nand 驱动补丁（不同代，未取到原文，价值有限）。
- 结论：寄存器语义、GPIO 输出配置、DMA 结构、状态判定都与 a7l 代码吻合，没有找到“漏了一步”的硬证据；写/擦被芯片静默忽略仍是最可能解释（WP#/保护），但 GPIO39 驱动已证实为高→待解释为什么芯仍然拒绝。

### 7.7｜2026-12-31 00:30 三路并行：SUB_E/F/G + erasetest2（均负）——FIO 寄存器语义终于有官方来源

- **SUB_E**：前一轮的 `0xf1170000` 常量写（0x3f770000/0x69300）是 **RCT 音频 PLL**（kallsyms: rct_set_pll_frac_mode / rct_set_aud_ctrl2_reg），不是 FIO——作废；kernel 的真正 FIO 数据口/寄存器是 DT resource 里的 `0xe0001000`（物理 0x60001000）/`0xe0012000`。
- **SUB_G（重要，找到公开源码）**：GitHub 有 Ambarella BLD/内核源码（hello/kasa: `amboot/src/bld/nand.c`+`ambhw/nand.h`；sin5678/DJI_Ambarella_Linux: `ambarella_nand.c`+`plat/{fio,nand}.h`，含 A7L 分支）。寄存器语义：
  - `FIO_CTR(+0x00)`: bit0 XD, bit1 RR(必须0), bit2 CO, bit3 SE, bit4 RS, bit5-6 ECC 6/8bit, bit7 SKIP_BLANK, bit8 SX, bit16 DR, bit17 DA；a7l 的 op 0x11=XD|RS、0x15=XD|RS|CO、0x1=XD 与 kernel RMW 语义吻合。
  - `FLASH_CTR(+0x120)` = NAND_CTR: A(addr_hi)<<28, SA 0x08000000, SE 0x04000000, C2 0x02000000, P3 0x01000000, I4 0x00800000, RC 0x00400000, CC 0x00200000, CE 0x00100000, EC_MAIN 0x80000, EC_SPARE 0x40000, EG_MAIN 0x20000, EG_SPARE 0x10000, **WP 0x200**, IE 0x100, XS 0x80, SZ_1G 0x40, 2BANK 0x4, WAS 0x400 …
  - `FLASH_CMD(+0x124)` 低 4 位命令码: 9=erase, 0xa=readid, 0xc=readstatus, 0xe=read, 0xf=program（高位地址）；FIO 硬件自己发 NAND 时序（不需要 0x06）。
  - `FLASH_STA(+0x140)` bit0=FAIL bit6=READY；实测 0x60 = READY=1 FAIL=0（芯片说“就绪、无失败”——与 WP# 有效时“忽略命令但状态照常”一致）。
  - BLD 源码里擦/写函数有 `//gpio_set(FL_WP); //gpio_clr(FL_WP);` 都**被注释掉**（板级 WP GPIO，NAND WP# 低有效→高=解除）；Linux 则用 `NAND_CTR_WP`(0x120 bit9)：平时置1，擦写前清0、事后恢复。两套 WP 机制并存。
  - 另外 kernel 初始化会 `ambarella_fio_rct_reset()`（RCT FIO_RESET 0x74=0x8）并清 FIO_CTR.RR。
- **SUB_F（kernel vs a7l 逐项对比）**：几乎逐条一致（DMA word0、+0x80、+0x84、+0x124、+0x8c、+0x150、WP=GPIO39 拉高都一致）；差异只有：
  - **D1**：kernel 每次请求 `[FIO+0x120] |= 0x400(WAS)`（读/写/擦都有）；a7l 只有读页带 0x400，擦&写没有。
  - **D2**：kernel 基值 = 0x02800140 或 0x03800140（可 |0x400000），a7l ctx=0x02e00140（多 0x600000、无 bit24）。
  - D4: kernel 对 FIO_CTR 用 RMW；a7l 整字写。D5: kernel probe 写 6 个时序寄存器（现场已有值）。
- **erasetest2 实测（负）**：`mk_payload_erasetest2.py`/`payload_erasetest2.bin`(1760B) 对 block 500 试 kernel 精确 `[0x120]` 值：0x03800540（op 0x11/0x15/净/0x105）、0x02800540、0x03c00540、0x02c00540、0x03800740(WP=1) —— **8 个变体全部 st=0、resp=0x60、UBI# 未变**。
- ⇒ 寄存器层面 a7l 与 kernel 已对齐到“同一套语义 + 同一套常数”，仍被芯片静默忽略 → 剩下的嫌疑就是 BLD 源码里被注释掉的那条 **FL_WP 板级 GPIO**（或板级 WP# 未接在 GPIO39 上/极性不符），以及 FIO_CTR.XD/ RR、RCT FIO reset 等未测小项。

### 7.8｜2026-12-31 00:45 继续：erasetest3/4 + gpio sweep（又挂了）

- **erasetest3**（`mk_payload_erasetest3.py`，2052B 可跑因输出在 0xc0110000）：试 FIO_CTR 的 XD 位=0：op=0x10/0x14/0x00/0x04（cfg=0x03800540）、op=0x10+ctx 0x02e00140 —— **全失败**（st=0 resp=0x60 UBI# 不变）。加 `FIO_STA(0x1004)`、`ECC_RPT(0x10a4)` 记录：全 0。
  - 附：RCT FIO reset（[0x70170074]=8→delay→0）后没重写时序的 V6/V7 显示 `st1=0x800`（新位），但无效。
- **erasetest4**（`mk_payload_erasetest4.py`，1244B）：RCT reset → ① 手写 6 个时序(原值) 再 op10 erase；② 调 init_nand 三函数(0xc0014e80/0xc001429c/0xc0005b28) 后走官方 0xc0013a88(500)（ret=0）；③ 同①换 op11。**全失败**（blk500 仍 UBI#；顺手确认 block0=0xea0000cb、block1=0x7ecb3cac 未动 → 擦除没有打到别的块）。
- **gpio sweep**（`mk_payload_gpiosweep.py`，456B loop）：逐根 g=0..127（跳 dir 已是输出的），设 DIR|=bit、DATA|=bit → op10/cfg 0x03800540 擦 block 500 → 读回首字 → 清 DATA。**设备在 loop 中途挂掉没回来**（唤醒不了 → 某根被拉的 GPIO 触发了副作用/复位，需按键插电）。盲扫风险大，弃用此法；若还要试需逐根单独跑。
- 状态：设备不在 USB 上（等用户按键插电）。写问题仍未闭环。

### 7.9｜2026-12-31 01:00 **关键实锤：FLASH_STA=0x60 → bit7=0 = Protected（Hynix 状态寄存器 WP 位）**

- 查 Hynix H27U1G8F2B 数据手册 Rev1.2 Table13（状态寄存器编码）：**IO7 Write Protect：Protected='0'，Not Protected='1'**；IO6 Ready=1；IO0 Fail。
- 我们每次擦除后读到的 `FLASH_STA(0x60001140) = 0x60` → bit6=1(Ready)、**bit7=0 → Protected（写保护生效）**、bit0=0(无 Fail)。
  ⇒ **芯片自己在说“写保护”，所以 ERASE/PROGRAM 被忽略、状态不报 Fail——之前所有“静默失败”都跟这吻合。**
- a7l 的擦除函数顺序：`0xc0000b84(0x27)` 拉高 → 擦 → **先 `0xc0000c1c(0x27)` 拉低** → 才发 0xc 读状态，所以从前读到的 0x60 不能区分“拉高时是否真解除”。
- **pmux3 实验**（`mk_payload_pmux3.py`/`payload_pmux3.bin` 516B）：把 pin39 的 pinmux 3 位（0x60010024/28/2c bit7）**8 种组合全试**，每轮在 GPIO39 拉高期间（gpio high → op=0x10 cfg=0x03800540 擦 → st → 0xc 读状态 → sr）读 `FLASH_STA`：**8 个 code 的 sr 全是 0x60 → bit7 恒 0 = Protected**，block500 未变。
  ⇒ 改 pin39 pinmux 不管用；**GPIO39 拉高在寄存器层生效，但芯片的 WP 状态没变**（信号没到 WP# 或 WP# 由别处拉低）。
- 另: 重插电后 `init_nand` 前 `0xc00057cc` 会全报 1（未初始化），**做坏块相关操作前必须先 init_nand**。block500 确认是好块（480..719 只有 683 坏）→ 之前 erase500 的读回有效、擦除确实没生效。设备当前在 usbdl 活着。
### 7.10｜2026-12-31 01:20 WP 深挖（wp1..wp4）+ 设备又掉线

- **wp1**（`mk_payload_wp1.py`/`payload_wp1.bin` 960B + `run_wp1.py`）：
  - READID 成功：`FLASH_ID=0xadf1001d`（Hynix 1Gb H27U1G8F2B，ID 与手册 Table15 完全对：AD F1 00 1D）→ FIO 总线/命令通路正常。
  - GPIO 快照：**只有 gpio39 是输出**（bank1 0x7000a000 DIR=0x80 MASK=0x80 DATA=0/0x80），其余 GPIO(0..31,64..127) 全 0（输入/未用）。
  - 真值表（cfg 0x03800540/0x03800740 × gpio39 low/high）4 组 **SR 全 0x60**。
  - 教训：`Asm` 里前向 `bne` 的偏移要用 **a.pc(地址)** 作目标，不能拿 `len(a.ins)`(索引)（第一次写错跳到 0xc0000020，设备居然绕回 usbdl、且留下了 `FLASH_CTR=0x03400300/FIO_CTR=0x100` 的脏状态）。
- **wp2**（`mk_payload_wp2.py`，580B，`run_out.py` 通用 runner 新建）：pin39 pinmux 3 位 8 码 × WP 位 0/1 = **16 组全 0x60**；mux 回读 0x80/0x80/0x80 确认写入生效。⇒ pin39 与 NAND_CTR_WP 位都不是 WP# 的驱动源。
- **dump2**（`mk_payload_dump2.py`）：只读 dump 0x7000a000/0x70009000 全 0x100B、0x6000b000（每字 0x72 恒定，疑总线回声/非寄存器，忽略）、0x60010000（现全 0；之前记的 0x02 已被那次乱跳改掉）、0x60003000（+08=0x11001, +10=0x2010, +24=0x11, +2c=0x3011）。
- **wp3**（`mk_payload_wp3.py`，2312B，表在 0xc0100800，66 组）：FLASH_CTR 单比特翻转扫描。只有 **bit7(NAND_CTR_XS 0x80) 置 1 → SR=0xFF(bit7=1)**；bit0(XD)/bit1(RR) 翻转读到的是错位垃圾(0x6000 / 0x60000000)。已查公开 `plat/nand.h`：**没有任何 XS 注释**，厂商 a7l ctx(0x06e80540)/kernel(0x02800140/0x03800140) 全都不置 XS → **判 0xFF 为假信号**。
- **wp4**（`mk_payload_wp4.py`，460B）：把 BLD ctx[0](@0xc0033d40) 或上 0x80，调官方 `0xc0013a88(896)` 擦 + `0xc0013f5c` 编程 block896(0x7000000，全 FF 空闲块，已核对 full_27) → **设备没回来，USB 枚举为 0（设备掉线）**。疑点：BLD 擦除函数里等 INT 是**无超时死循环**（0xc0013af8 / 0xc0013b34），XS=1 后 FIO 可能根本不发中断 → 挂死。
  - 结论：XS 不是解锁位（否则不会完成不了命令）。**下一步：单针扫描 GPIO**——`mk_payload_scan1.py <pin>` + `scan_gpio.py <start> <end>`（每针存/改/恢复 bank 4 寄存器，驱动拉高→读 SR→打印，掉线即停）。待用户重插电回 usbdl。

### 7.11｜2026-12-31 01:10 ★★★ 写保护根因找到，NAND 擦/写打通 ★★★

- **in39**（`mk_payload_in39.py`，注意当时有个 r1 被 op_sr 改掉的 bug 导致掉线一次，已修）：GPIO39 高阻输入/输出低/输出高 → SR 全 0x60。⇒ 不是上拉问题。
- **wp5**（`mk_payload_wp5.py`）：FIO_CTR(0x60001000) 单比特翻转 66 组（基值 0x105/0x100）→ SR 全 0x60；另确认写 `FLASH_CTR=0x03800740` 回读=`0x03800740`（bit9 可写）。
- **wp6**（`mk_payload_wp6.py`）——**关键突破**：pin39 的 mux 测试这次带上 **AFSEL/MASK 交接**（调 `0xc00008cc(0x27)`：`AFSEL|=b, MASK&=~b` 把 pad 交给复用功能）：
  - `FLASH_CTR.WP=0` → **SR=0xE0（bit7=1 Not Protected）**
  - `FLASH_CTR.WP=1` → SR=0x60（Protected）
  - 8 种 mux 3 位码结果相同。⇒ **WP# 是 FIO 的 NAND_WP# 复用功能引脚（pin39），由 FLASH_CTR bit9 驱动**；之前所有失败是因为 MASK=1 时 GPIO 抢走了 pad（GPIO DATA=0 一直把 WP# 拉低），复用功能根本没接到引脚上。
- **根因**：a7l 启动 GPIO 初始化 `0xc00007a0` 把 bank1(32..63) 的 **AFSEL 写成 0xFFFFFFFF**（全部默认复用功能）——这是对的；但后续初始化又调 `0xc0000a8c(0x27)` 把 pin39 配成了普通 GPIO 输出低（`DIR|=b, AFSEL&=~b, MASK|=b`），把 FIO 的 WP 信号断开、改用 GPIO 拉低。厂商 BLD/kernel 里“GPIO39=WP”是**错路**（至少对这块板/这批料）。
- **wp7**（`mk_payload_wp7.py`）——**验证通过**：
  - 调 `0xc00008cc(0x27)` 交回复用功能（AFSEL=0x80,MASK=0）→ 调 BLD `0xc0013f5c(896,0,1,buf)` 编程 → 读回 `a5a50000..03`（ret=0）→ 调 `0xc0013a88(896)` 擦除 → 读回 `ffffffff`（ret=0），SR=0xE0。
  - 测试块 896(0x7000000) 为全 FF 空闲块，测完已擦回 FF，未动其他数据。
- **写 flash 正确配方**（任何要写的 payload）：
  1. 先 `bl 0xc00008cc(0x27)`（释放 WP，之后别调 0xc0000a8c(0x27) 或写 MASK=0x80/AFSEL=0 的 GPIO 配置）
  2. 确认 `FLASH_CTR` bit9=0（BLD 的 ctx[0] 本来就不带 0x200；自己写寄存器时用 0x03800540）
  3. 调 BLD 函数：擦 `0xc0013a88(block)`、编程 `0xc0013f5c(block,page,cnt,buf)`、读 `0xc0014c84(buf,off,len)`、高层编程 `0xc0006030(buf,len,start_blk,cnt,cb,0)`
  4. 写完若要恢复保护：`0xc0000a8c(0x27)` + `0xc0000c1c(0x27)`（或直接 MASK|=0x80）
- 设备结束状态：正常在 usbdl 存活，pin39 已恢复原样（GPIO 输出低=受保护）。


### 7.12｜2026-12-31 上午 写入能力验证 + ca0tool 软件

- **wp9a/b/c 全 PASS**（`mk_payload_wp9.py a|b|c` + `run_wp9.py`）：a 单页写+读回 0x800；b `cnt=3` 多页写；c 高层 `0xc0006030`（0x1000/897）返回 0 且读回正确（此前 -6 是 WP 挡的）。测完块 896/897 已擦回 FF。
- **踩坑四连**：① payload 里 `ldr` 读 `0x07000000` 这类 flash 偏移地址不是内存映射→数据异常挂死（读 flash 必须 `0xc0014c84`）；② `0xc0014c84` 写入 DDR 缓冲走的是 CPU 写（在 D-cache），主机 usbdl 看不到→要 `0xc0000744(buf,len)` 刷 cache；③ 测试脚本的尾部 `peek` 和读回用同一 RB 缓冲→把 RB 前 16B 盖成 FF（是假 bug）；④ `0xc0014c84` 返回码=字节数（不是 0）。
- **大量写入**：`0xc0013f5c` 的 `cnt` 是多页合并成**一次 DMA**（`pagesize*count`）；`cnt=64`（128KB）会写坏（首错 @0x600c）→ 必须**逐页 `cnt=1`**（与 `0xc0006030` 内部做法一致）。主机端校验改为**设备端逐页读回比对**（只回 mismatch 数 + 首个位置），不再主机逐字读（32768 字要 1 分钟）。
- **bulk 下载（提速）**：`cmd0(flag=2,dst) → 应答 → cmd1(crc) → 一次 bulk(≤8KB) → [长度%512==0 时补 ZLP] → 应答`；**一轮一传输**：单次 8KB 0.01s；128KB 单次写或同轮分块写会 `Pipe error` 挂设备；大文件用多轮循环（每轮 8KB 独立）。**ZLP 必需**（cmd1 不带长度，设备靠 short packet 判结束）。
- **ca0tool.py**（`tools/ca0tool.py`，本机副本在 directusb/）：`status / protect on|off / erase / read / write / badblocks / writeimg / verifyimg / flashimg / backup` 全部实机通过。实测：128KB 整块写+校验 1.58s；3 块跨块写 5.2s；坏块表 `[36,459,683,804,807]`；差分写第二次全 skip；整片备份 32 块（每块 19s），与旧 dump 31/32 一致（第 24 块 2 个单比特差，ECC 弱位）。
- **备份位置**：`D:/360行车记录仪/backup_20261231/ca0_00..31.bin`（+manifest 同目录）。
- **坑**：`recv(15)` 备份在设备做过大量操作后连续拉 16 块以上可能卡死（重插电后 15..31 正常）；重插电后先做备份较稳。句柄关闭要 `usb.util.dispose_resources + managed_close`，否则退出码变 1。
