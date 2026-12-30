# SUB_E｜slot6_kernel.bin 中 `[0xf1170000+0x124]=0x3f770000` / `[+0x12c]=0x00069300` 两处常量写的定性

> 对象：`nand_dumps/slot6_kernel.bin`（4,126,124 B，VA 基址 0x80008000，VA→文件偏移 = VA−0x80008000）
> 方法：纯离线 python+capstone；word 级全镜像扫描 + ARM/Thumb 分支编码扫描 + 内置 kallsyms 解码。未接触任何 USB/设备。

## 0｜结论先行

1. **这两个函数不是 FIO/NAND 代码，而是 Ambarella RCT（reset/clock tree，时钟/复位/PLL）驱动的音频 PLL 辅助函数**（由 kernel 自带 kallsyms 解出符号名）：
   - `0x80035f00` = **`rct_set_pll_frac_mode`**：`[0xf1170000+0x12c] = 0x00069300`
   - `0x80035f24` = **`rct_set_aud_ctrl2_reg`**：`[0xf1170000+0x124] = 0x3f770000`
2. **在 kernel 镜像内，这两个函数没有任何真正的调用者/函数指针引用**：全镜像各只出现 1 个 32 位字（`0x8032c05c`、`0x8032c060`），且都落在 `kallsyms_addresses` 符号地址表里；ARM BL、Thumb BL/BLX 扫描均无命中（唯一 Thumb 命中是压缩 kallsyms 数据里的假阳性）；没有 `__ksymtab` 导出字符串。即它们是"仅存在于符号表中的全局函数"（死代码，或由镜像外的模块按名查找）。
3. **`0xf1170000` 不是 FIO/NAND 控制器，而是 RCT 寄存器块**。kernel 真正的 FIO 控制器在 **`0xf0012000`**（对应 a7l 的 `0x60001000`：+0x3f0/+0x30c/+0x300 DMA 等），另有 `0xf0001000`（fio_select_lock）与 `0xf000a000/0xf000b000`（fio dma 使能）。此前 HANDOFF §7.6 把"kernel 里写 +0x80/+0x30c/+0x3f0 的 FIO 块"和"写 +0x124/+0x12c 的 RCT 块"都记成了 0xf1170000，是两块混淆；`+0x124/+0x12c` 与 a7l FIO 命令/时序寄存器只是**偏移数字巧合**。
4. `+0x124`（符号名给出的寄存器名：**AUD_CTRL2**，音频 PLL 控制寄存器 2）与 `+0x12c`（**PLL 小数分频模式寄存器**，函数名 `rct_set_pll_frac_mode`）在整个 kernel 文本里**只有这两条 `str` 访问它们**；没有其它代码（包括全部 NAND/FIO 路径）读写这两个偏移。
5. **性质**：两个无参数、无锁、无读-改-写的"一次性固定配置"叶子函数（固定常量写 RCT 音频 PLL 寄存器），和同区的 `rct_pll_init` / `rct_set_audio_pll_fs` / `rct_set_audio_pll_hal` 同属音频 PLL 初始化体系。**不是 NAND 读/写/擦前必须的配置，也不可能是 a7l 写/擦被静默忽略的"漏掉的解锁步骤"**——它们连 FIO 寄存器（0xf0012000）都没碰。

---

## 1｜符号名还原（kallsyms 解码，关键证据）

`slot6_kernel.bin` 末尾带完整 kallsyms（未压缩地址表 + 压缩名字流）：

| 结构 | VA | 说明 |
|---|---|---|
| `kallsyms_addresses` | `0x8032a600` | 23992 个 u32，升序，覆盖 0x80008000..0x803cd000 |
| `kallsyms_num_syms` | `0x80341ce0` | `0x00005db8` = 23992 |
| `kallsyms_names` | `0x80341cf0` | 每条 1 字节长度 + 长度个 token 下标 |
| `kallsyms_markers` | `0x803817a4` | 94 个 u32（每 256 符号一个） |
| `kallsyms_token_table` | `0x80381920` | 256 个 NUL 结尾子串 |
| `kallsyms_token_index` | `0x80381cd0` | 256 个 u16 偏移 |

解码后 `0x80035f00/0x80035f24` 所在的符号序列（地址 = `0x8032a600 + 4*idx`）：

| idx | 地址 | 符号名（首字母为 kallsyms 类型：T=global text，t=local） |
|---|---|---|
| 1681 | 0x80035dcc | `rct_disable_ms` |
| 1682 | 0x80035e14 | `rct_set_ms_pll` |
| 1685 | 0x80035e80 | `rct_set_adc_clk_freq_hz` |
| 1686 | 0x80035ecc | `get_audio_freq_hz` |
| **1687** | **0x80035f00** | **`rct_set_pll_frac_mode`** |
| **1688** | **0x80035f24** | **`rct_set_aud_ctrl2_reg`** |
| 1689 | 0x80035f48 | `rct_set_audio_pll_hal` |
| 1690 | 0x800360a8 | `rct_set_audio_pll_fs` |
| 1691 | 0x800360cc | `fio_amb_sd2_check_owner` |
| 1692 | 0x800360e0 | `ambarella_detect_sd_slot` |

交叉验证：0x800360a8（`rct_set_audio_pll_fs`）内 `bl 0x80035f48`（`rct_set_audio_pll_hal`）；0x80030c30（`set_audio_pll`）内 `bl 0x800360a8`；0x80035ecc（`get_audio_freq_hz`）走 HAL 取音频频率——名字与代码行为一致，排除错位。

---

## 2｜引用搜索：只有 kallsyms，没有调用者

### 2.1 32 位数据字扫描（全镜像）

| 目标地址 | 出现次数 | 文件偏移/VA | 所在结构 |
|---|---|---|---|
| `0x80035f00` | **1** | 0x32405c / **0x8032c05c** | `kallsyms_addresses[1687]` |
| `0x80035f24` | **1** | 0x324060 / **0x8032c060** | `kallsyms_addresses[1688]` |
| `0x80035f01` / `0x80035f25`（Thumb 位变体） | 0 | — | — |

`kallsyms_addresses` 区间为 `0x8032a600..0x80341ce0`；`0x8032c05c = 0x8032a600 + 4*1687`。除此之外无任何函数指针表/initcall 表/ops 结构引用它们。

对照：真被 ops 表引用的同区函数会有第二个数据引用，例如
- `0x800360cc` 出现在 `0x803d5914`（结构体：`+0=check_owner, +4=request, +8=release`，是 SD2 owner ops）
- `0x800360e0` 出现在 `0x803b4570`（`{函数指针, 名字字符串}` 成对表，名字 `ambarella_detect_sd_slot`）
- `0x80030c30 set_audio_pll` 出现在 `0x803d46d8`（音频 aucodec/i2s ops 表，紧邻资源 0xf000a000）
- `0x80035060 rct_pll_init` 也只有 kallsyms 一个引用

### 2.2 分支/间接调用扫描

- **ARM BL**（`(w>>24)==0xEB`，全镜像 4 字节对齐）：指向 `0x80035f00`/`0x80035f24` 的 **0 条**。指向 0x80035f48 的只有 0x800360c0；指向 0x800360a8 的只有 0x80030c3c。
- **Thumb-2 BL/BLX**（`h1&0xF800==0xF000 && h2&0xD001==0xD000`，全镜像 2 字节对齐）：仅 1 条"命中" `0x80365144: h1=0xf4d0 h2=0xfeee`，但该地址在 `kallsyms_names` 压缩数据区（0x80341cf0..0x8038179d）内，周围字节是 token 流（`... 60 d0 f4 ee fe 69 6c ...`），**不是代码，假阳性**。
- 任何 `ldr rX,=0x80035f00` 形式都会在字面量池留下该字，已被 2.1 的扫描覆盖：无。
- 无 `__ksymtab` 导出：镜像中不存在明文 `rct_set_pll_frac` / `rct_set_aud_ctrl2` 字符串（`__ksymtab_strings` 若导出必为明文），且 2.1 无 ksymtab 指针引用。

**结论**：在 kernel 镜像内，这两个函数没有任何调用点（直接/间接/表驱动都没有）。镜像外模块若要用，只能经 kallsyms 按名查找（kernel 内有 `module_kallsyms_lookup_name` @0x80076110、`get_ambarella_hal_vp` @0x800385f4 这套 HAL vtable 机制），或它们是链接进来的遗留全局 API。

---

## 3｜两个函数本体（逐字节）

```
80035f00  e1a0c00d  mov  ip, sp
80035f04  e92dd800  push {fp, ip, lr, pc}
80035f08  e24cb004  sub  fp, ip, #4
80035f0c  e59f3008  ldr  r3, [pc, #8]     ; [0x80035f1c] = 0xf1170000
80035f10  e59f2008  ldr  r2, [pc, #8]     ; [0x80035f20] = 0x00069300
80035f14  e583212c  str  r2, [r3, #0x12c] ; RCT[0x12c] = 0x69300
80035f18  e89da800  ldm  sp, {fp, sp, pc}
80035f1c  f1170000  (literal)   80035f20  00069300 (literal)

80035f24  e1a0c00d  mov  ip, sp
80035f28  e92dd800  push {fp, ip, lr, pc}
80035f2c  e24cb004  sub  fp, ip, #4
80035f30  e59f3008  ldr  r3, [pc, #8]     ; [0x80035f40] = 0xf1170000
80035f34  e59f2008  ldr  r2, [pc, #8]     ; [0x80035f44] = 0x3f770000
80035f38  e5832124  str  r2, [r3, #0x124] ; RCT[0x124] = 0x3f770000
80035f3c  e89da800  ldm  sp, {fp, sp, pc}
80035f40  f1170000  (literal)   80035f44  3f770000 (literal)
```

- 常量 `0x69300` 全镜像只出现 1 次（0x80035f20）；`0x3f770000` 只出现 1 次（0x80035f44）→ **没有任何被内联/复制的副本**。
- 都是"无参数、单条 str 固定常量、直接返回"的 setter；无 RMW、无屏障、无锁、无返回值。
- 数值位型（仅事实，具体位域无头文件可证实）：`0x3f770000` = 高 16 位 `0x3f77`、低 16 位全 0；`0x69300` = `0x60000 | 0x9300`（bit17/18 与 bit8/9/12/15 置位）。

---

## 4｜`0xf1170000` 是 RCT，不是 FIO（纠正 HANDOFF §7.6）

### 4.1 0xf1170000 字面量共 15 处，使用者全是 RCT/时钟/系统控制

字面量池位置：`0x800287a4`(arm_machine_restart)、`0x80030820`(ambarella_adc_stop)、`0x80030ac4/0x80030b4c/0x80030c18`(adc start/suspend/resume)、`0x800351b8`(rct_pll_init)、`0x80035204/0x80035224`(rct_set/get_pwm_clock_source)、`0x800352b0`(rct_get_core_clock_frequency)、`0x800355d8`(rct_power_down)、`0x800358e4`(_rct_set_sd_pll)、`0x80035f1c`、`0x80035f40`、`0x80036bac`(tambarella_wdt0_start)、`0x802fceb4`(tambarella_nand_probe)。

- RCT 函数用它的偏移包括：+0x0c（sd pll）、+0x34（芯片版本）、+0x50/+0x54（电源/时钟）、+0x198（adc）、+0x1c4（pwm clk src）、+0x124/+0x12c（本报告）等，与时钟/PLL 语义一致。
- **`tambarella_nand_probe`（0x802fc250）只读 `[0xf1170000+0x34]`**（0x802fc580..0x802fc5a0：`ldr r3,=0xf1170000; ldr r3,[r3,#0x34]; tst r3,#0x20 / #0x40` 用来判芯片版本/总线宽度与时序标志），不碰任何控制器寄存器。

### 4.2 kernel 真正的 FIO 控制器在 0xf0012000（+0x30c/+0x3f0 与 a7l 0x60001000 对应）

- `tambarella_dma_fios_int_handler` 0x80031440：`ldr r3,=0xf0012000`（字面量 0x800314bc）；`ldr r2,[r3,#0x3f0]; tst r2,#1`；`ldr r2,[r3,#0x30c]; str r5,[r3,#0x30c]` —— 与 a7l 的 `0x600013f0/0x6000130c` DMA 语义一致。
- `Tambarella_dma_xfr` 0x80030c98 在 0x80030d1c/0x80030d38 加载 `0xf0012000`。
- 另有 `__fio_select_lock` 0x8003155c 用 `0xf0001000`（+0x00/+0x80/+0x8c，引脚占用/锁）；`enable_fio_dma` 0x80031818 用 `0xf000b000`、`0xf000a000`。
- 即 a7l `0x60001000+0x124`（命令寄存器，写 `offset|9`/`0xc`/`0xa`/`0x2`）与 `+0x128..0x13c`（时序）在 kernel 里对应的应是 **0xf0012000+0x124/+0x128..**，而不是 0xf1170000。全 kernel 文本里对 `0xf1170000+0x124/+0x12c` 的访问只有本节 §3 的两条 `str`（我按 `ldr rX,=0xf1170000` 后使用点逐条核对，并用全文本 `#0x124/#0x12c` 立即数扫描复核：在这两个偏移上除 0x80035f14/0x80035f38 外，RCT 区没有第二条）。

---

## 5｜周边函数与真实调用链（0x80035f48 起）

### 5.1 `rct_set_audio_pll_hal`（0x80035f48）

- 入参 r0、r1；`r3 = uxtb(r0-2)`，≤2 时查表 `[0x80036094]=0x8030590c`（`CSWTCH.176`）得 `r4`：
  - `0x8030590c` 表前三字 = `{2, 4, 3}` → r0=2/3/4 分别映射 r4=2/4/3。
- 调 `get_ambarella_hal_vp()`（0x800385f4，返回全局 HAL vtable 基址，HAL 主体在镜像外/运行期填入，镜像里该全局为 BSS 0）：
  - `ip = [hal+0x338]`，`ip(r0=r4, r1=r6, r2=0, r3=0)`；失败则 `printk("new audio pll reference clock source is not supported")`（字符串 0x803853b8 来自池 0x80036098）。→ HAL 槽 **+0x338 = 设置音频 PLL 参考时钟源**（与 0x80035060 里失败文案 `amb_set_audio_clock_source() failed` 对应）
  - 成功后 `ip = [hal+0x340]`，`ip(r0=r6, ...)`；若返回 -2（忙，`cmn r0,#2`）则 `__const_udelay(0x66665b0)` 休眠重试最多 0x64 次；失败文案 `"new audio pll frequency requested is not supported"` / `"a previous audio pll frequency change request is still outstanding"`（0x80385384 / 0x80385340）。→ HAL 槽 **+0x340 = 设置音频 PLL 频率**（对应 `amb_set_audio_clock_frequency() failed`）
- **注意：0x80035f48 并不调用 0x80035f00 / 0x80035f24**；它走 HAL 回调。

### 5.2 `rct_set_audio_pll_fs`（0x800360a8）与 `set_audio_pll`（0x80030c30）

- `rct_set_audio_pll_fs(r0, r1)`：`r3=0x8030590c; r1=[r3+0xc+r1*4]; bl 0x80035f48`。表 `0x80305918..` = `{0x1194000, 0x1026600, 0xbb8000}` = **18.432 MHz / 16.9344 MHz / 12.288 MHz**（典型音频 MCLK/384fs·256fs 频点）→ 由工作模式索引换成音频 PLL 频率再调 `rct_set_audio_pll_hal`。
- `set_audio_pll`（0x80030c30）只有 `bl 0x800360a8`；其地址被数据表 `0x803d46d8` 引用（同结构含 `aucodec_digitalio_on_0/1/2`、`i2s_channel_select`，资源 0xf000a000），即**音频 codec/i2s 驱动在切音频时钟时调用**。kernel 文本内没有对 0x80030c30 的直接 BL（靠该表间接调用）。

### 5.3 `rct_pll_init`（0x80035060）

- 启动时初始化 PLL：依次调 HAL 槽 +0x228、**+0x338（source，r0=0）**、**+0x340（frequency，r0=0xbb8000=12.288 MHz）**、+0x668、+0x2b0（r0=0x16e3600=24 MHz）、+0x638（r0=2）；随后 `ldr r3,=0xf1170000; ldr r2,[r3,#0x54]; orr r2,#0x100000; str r2,[r3,#0x54]`。
- 该函数在镜像内也只有 kallsyms 一个数据引用（无 BL 调用者），说明 **RCT 对外 API 大多是给镜像外组件/模块按名调用的**——和 0x80035f00/0x80035f24 的处境一致。

---

## 6｜"这两个常数是什么、什么时候写、少了它会怎样"

| 项 | `0x80035f00 rct_set_pll_frac_mode` | `0x80035f24 rct_set_aud_ctrl2_reg` |
|---|---|---|
| 写哪里 | RCT 块 `0xf1170000 + 0x12c`（PLL 小数分频模式寄存器） | RCT 块 `0xf1170000 + 0x124`（**AUD_CTRL2**，音频 PLL 控制寄存器 2） |
| 写什么 | 常量 `0x00069300` | 常量 `0x3f770000` |
| 语义（据函数名/邻接代码） | 配置音频 PLL 的小数分频模式（frac mode） | 配置音频 PLL 的 CTRL2（源/分频/偏置类固定配置字）；低 16 位全 0 |
| 何时写 | 设计意图上属"音频 PLL 初始化/模式配置"阶段的一次性寄存器写入；**本镜像里没有任何调用点**，无法给出运行期时机；没有任何 NAND 读/写/擦路径会走到它 | 同左 |
| 少了它 | kernel 内 FIO/NAND 控制器（0xf0012000）及 a7l 兼容寄存器语义**完全不受影响**；音频 PLL 路径在本镜像中走 HAL +0x338/+0x340，也不依赖它们；只有当镜像外代码按符号名调用它们时，音频 PLL 的 frac/ctrl2 默认配置才会缺 | 同左 |

**最终判断**：
- 这两处不是"新代 FIO 的 init/magic"，不是 NAND 控制器的命令/时序寄存器（`0xf1170000` 不是 FIO；a7l 的 +0x124 命令寄存器在 kernel 对应块 0xf0012000 上，且 kernel 里对 0xf0012000 的访问也不经过这两个函数）。
- 它们是 RCT 音频 PLL 的两个固定常量 setter，与 `rct_set_audio_pll_*` / `rct_pll_init` 同组；在本 kernel 中属于**未被引用的全局 API**（只保留在 kallsyms 里，供镜像外模块按名解析或纯遗留）。
- **不可能是"写/擦前必须但漏掉"的配置**：既不在任何调用链上，也不触碰 FIO 寄存器；对 a7l 的擦/写静默失败问题无解释力。

> 说明：寄存器位域含义（`0x3f770000` 各位、`0x69300` 各位）离线无头文件可逐位证实，本报告只按符号名（`rct_set_pll_frac_mode` / `rct_set_aud_ctrl2_reg`）与同区音频 PLL 代码定性，未臆造位定义。
> 复核要点：`kallsyms_addresses` 0x8032a600（idx 1687/1688 → 0x8032c05c/0x8032c060）；`kallsyms_names` 0x80341cf0；`token_table` 0x80381920；`token_index` 0x80381cd0；FIO 真基址 `0xf0012000` 字面量池 0x800314bc / 0x80030dfc。
