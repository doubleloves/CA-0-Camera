# SUB_G：Ambarella A7LS NAND/FIO 寄存器与写保护检索

> 任务：只读联网检索，不接触 USB/硬件。  
> 日期：2026-12-31。  
> 结论：公开的 Ambarella SDK 内核/Amboot 源码已找到，FIO/NAND 寄存器表完整；**最值得怀疑的是写保护（`NAND_CTR_WP` 位和/或板级 `FL_WP` GPIO），而不是缺少某个“安全解锁”寄存器。**

---

## 0. 一句话结论

1. **FIO 是高层次 NAND 命令控制器**：擦除/编程只需往 `FLASH_CMD` 写“地址 + 低 4 位命令码”（`0x9`=ERASE、`0xf`=PROGRAM），控制器自己产生 NAND 总线上的 WRITE ENABLE / 0x60 / 0x80 / 0x10 等序列；**软件不需要单独发 0x06**。
2. **FIO 确实有写保护控制**：`FLASH_CTR`（偏移 `0x120`）的 bit 9 = `NAND_CTR_WP`（`0x00000200`）。Linux 驱动在 `amb,enable-wp` 时把它置 1，并在每次 ERASE/PROGRAM/COPYBACK/READSTATUS 前**清 0**、操作完成后**重新置 1**。
3. **Ambarella BLD 还暴露了另一种写保护：板级 GPIO `FL_WP`**。BLD 的擦除/编程函数里有：
   - `/* diable write protect */ //gpio_set(FL_WP);`
   - `/* Enable write protect */ //gpio_clr(FL_WP);`
   
   这两行在公开的 S2L SDK 里是**注释掉的**。若 A7LS 板级/BST 把 `FL_WP` 留成低电平（NAND WP# 低有效），BLD 直调擦/写就不会去释放它，现象正是“返回成功但 flash 不变”。
4. 公开驱动中没有 `wp_gpio` 这个字段；`wp_gpio` 是 Tegra/LPC32xx 等其它 NAND 驱动的命名。Ambarella 的对应机制是 **`NAND_CTR_WP` 位 + 可选的板级 `FL_WP` GPIO**。
5. 没找到 A7LS 专属的公开 SDK；但 `plat/fio.h` / `plat/nand.h` 明确包含 `CHIP_REV == A7L` 分支，寄存器块与 A7L/S2L/S3L 系列一致。下面的表来自带 A7L 分支的公开内核头文件，可作为 A7LS 的直接参考。

---

## 1. 找到的公开源码（可直接访问）

| 仓库 | 内容 | 说明 |
|---|---|---|
| `sin5678/DJI_Ambarella_Linux` | `drivers/mtd/nand/ambarella_nand.c`、`arch/arm/mach-ambarella/include/plat/{fio,nand,rct}.h`、`soc/a7l.c`、`arch/arm/boot/dts/ambarella-s2l.dtsi` | 2018 年 DJI 开源内核；代码含 2012-2015 年 Ambarella 驱动修改记录，是本次最完整的寄存器来源 |
| `hello/kasa` | `ambarella/kernel/linux-3.10/drivers/mtd/nand/ambarella_nand.c`、`ambarella/amboot/src/bld/nand.c`、`amboot/include/ambhw/{nand,fio,dma}.h` | S2L SDK + **Ambarella BLD 源码**；BLD 的擦/写函数和 `FL_WP` 注释就在其中 |
| CSDN `shichaog`《MTD子系统和NAND》 | 旧版 `ambarella_nand.c` 片段 | 含 `nand_amb_request` 的 WP 处理，可与内核源码互证 |
| CSDN `bang417`《安霸flash dma操作》 | 早期 BLD 风格 `nand_init/nand_reset/nand_wait_cmd_done` | 证明 NAND_CMD 低 4 位命令码和 FIO 寄存器用法 |
| LKML 2023-01 S6LM 系列 | 新代 `ambarella_combo_nand.c`，legacy 接口被 Miquel 拒绝 | 只能证明新代仍用 `ambarella-nand` 命名；**不是 A7LS 寄存器表来源** |

核心 URL：

- https://github.com/sin5678/DJI_Ambarella_Linux/blob/master/drivers/mtd/nand/ambarella_nand.c
- https://github.com/sin5678/DJI_Ambarella_Linux/blob/master/arch/arm/mach-ambarella/include/plat/nand.h
- https://github.com/sin5678/DJI_Ambarella_Linux/blob/master/arch/arm/mach-ambarella/include/plat/fio.h
- https://github.com/hello/kasa/blob/master/ambarella/amboot/src/bld/nand.c
- https://github.com/hello/kasa/blob/master/ambarella/amboot/include/ambhw/nand.h
- https://github.com/hello/kasa/blob/master/ambarella/amboot/include/ambhw/fio.h
- https://github.com/hello/kasa/blob/master/ambarella/amboot/include/ambhw/dma.h
- https://blog.csdn.net/shichaog/article/details/46239645
- https://blog.csdn.net/bang417/article/details/53767374
- https://lkml.iu.edu/2301.2/08787.html
- https://lists.infradead.org/pipermail/linux-mtd/2023-January/096769.html

---

## 2. 寄存器表

### 2.1 基址

`arch/arm/mach-ambarella/include/mach/memory.h`：

```c
#define AHB_PHYS_BASE   (0x60000000)
#define AHB_BASE        (0xf0000000)   /* 或 0xe0000000，取决于 CONFIG_AMBARELLA_PPM_SIZE */
#define APB_BASE        (0xf1000000)   /* 或 0xe8000000 */
```

`plat/fio.h`：

```c
#define FIO_FIFO_OFFSET   0x0000
#define FIO_OFFSET        0x1000
#define FIO_4K_OFFSET     0x30000
#define FIO_FIFO_BASE     (AHB_BASE + FIO_FIFO_OFFSET)
#define FIO_BASE          (AHB_BASE + FIO_OFFSET)
#define FIO_REG(x)        (FIO_BASE + (x))
```

因此：

| 块 | 物理地址（A7LS，`AHB_PHYS_BASE=0x60000000`） | 内核虚拟地址示例 |
|---|---:|---:|
| FIO FIFO（4 KB 数据口） | `0x60000000` | `0xe0000000` |
| FIO/NAND 寄存器 | **`0x60001000`** | `0xe0001000`（S2L DTS `nand@e0001000`） |
| FIO FDMA 寄存器 | `0x60012000`（`+0x12000`） | `0xe0012000` |
| RCT FIO 复位寄存器 | RCT 偏移 `0x170074` | — |

S2L 设备树（`ambarella-s2l.dtsi`）：

```dts
nand0: nand@e0001000 {
    compatible = "ambarella,nand";
    reg = <0xe0001000 0x1000>, /* fio reg address */
          <0xe0012000 0x1000>, /* fdma reg address */
          <0xe0000000 0x4>;    /* fifo base */
    interrupts = <16 0x4>, /* fio_cmd_irq */
                 <17 0x4>, /* fio_dma_irq */
                 <33 0x4>; /* fdma_irq */
    pinctrl-names = "default";
    pinctrl-0 = <&nand0_pins>;
    nand-on-flash-bbt;
    amb,enable-wp;
};
```

### 2.2 FIO 全局寄存器（基址 `0x60001000`）

来自 `plat/fio.h`：

| 偏移 | 名称 | 作用 / 位定义 |
|---:|---|---|
| `0x000` | `FIO_CTR` | FIO 控制：<br>`0x00020000` DA；`0x00010000` DR；`0x00000100` SX；<br>`0x00000080` SKIP_BLANK（仅 S3L）；<br>`0x00000060` ECC_8BIT；`0x00000040` ECC_6BIT；<br>`0x00000010` RS；`0x00000008` SE；`0x00000004` CO；<br>**`0x00000002` RR（random read 模式，必须清 0）**；<br>**`0x00000001` XD（FIO 数据通路选择；内核选 FLASH 时清 0）** |
| `0x004` | `FIO_STA` | `0x8` SI、`0x4` CI、`0x2` XI、`0x1` FI（flash interrupt） |
| `0x080` | `FIO_DMACTR` | `0x80000000` EN；`0x40000000` RM；`0x30000000` SD 目标（`0x10000000`=XD，`0x20000000`=CF，`0x00000000`=FL）；<br>`0x0f000000` block size（`0x0c`=32KB、`0x0b`=16KB、`0x0a`=8KB、`0x09`=4KB、`0x08`=2KB、`0x07`=1KB、`0x06`=512B、`0x05`=256B、`0x04`=128B、`0x03`=64B、`0x02`=32B、`0x01`=16B、`0x00`=8B）；<br>`0x00c00000` 传输宽度（`0x00c`=8B、`0x008`=4B、`0x004`=2B、`0x000`=1B）；<br>低 24 位 = 传输字节数 |
| `0x084` | `FIO_DMAADR` | FIO DMA 的 NAND 起始字节地址（页地址 × page size；某些芯片还用于 DSM bug workaround） |
| `0x08c` | `FIO_DMASTA` | `0x04000000` RE（读错误）、`0x02000000` AE（地址错误）、`0x01000000` DN（完成）；**写 0 清除** |
| `0x0a0` | `FIO_DSM_CTR` | `0x80000000` EN；`0x90` MAJP_2KB；`0x04` SPJP_64B；`0x05` SPJP_128B |
| `0x0a4` | `FIO_ECC_RPT_STA` | `0x80000000` ERR（可纠错）、`0x40000000` FAIL（不可纠错）；写 0 清除 |

### 2.3 FLASH/NAND 寄存器（`0x60001120` 起）

来自 `plat/nand.h`：

| 偏移 | 名称 | 作用 |
|---:|---|---|
| `0x120` | `FLASH_CTR` / `NAND_CTR` | NAND 控制器主控制寄存器，位表见 2.4 |
| `0x124` | `FLASH_CMD` / `NAND_CMD` | 写“地址/参数 + 低 4 位命令码”；bit3..0 是内部命令，见 2.5 |
| `0x128` | `FLASH_TIM0` | `TCLS[31:24] TALS[23:16] TCS[15:8] TDS[7:0]` |
| `0x12c` | `FLASH_TIM1` | `TCLH TALH TCH TDH` |
| `0x130` | `FLASH_TIM2` | `TWP TWH TWB TRR` |
| `0x134` | `FLASH_TIM3` | `TRP TREH TRB TCEH` |
| `0x138` | `FLASH_TIM4` | `TRDELAY TCLR TWHR TIR` |
| `0x13c` | `FLASH_TIM5` | `TWW TRHZ TAR` |
| `0x140` | `FLASH_STA` | NAND 芯片状态（读状态命令的结果）；bit0=FAIL，bit6=READY |
| `0x144` | `FLASH_ID` | 读 ID 结果（`id[31:24]=manid, [23:16]=devid, ...`） |
| `0x148` | `FLASH_CFI` | copyback 目标地址 |
| `0x14c` | `FLASH_LEN` | 长度（旧式/客户命令用） |
| `0x150` | `FLASH_INT` | 命令完成中断状态；写 0 清除 |
| `0x154` | `NAND_READ_CMDWORD` / `CPS1` | 客户命令 / copyback 源地址 1 |
| `0x158` | `NAND_PROG_CMDWORD` / `CPD1` | 客户命令 / copyback 目标 1 |
| `0x15c` | `FLASH_EX_CTR` | bit23 `I5`（第 5 个 ID 周期）；bit0 `SP_2X` |
| `0x160` | `FLASH_EX_ID` | 第 5 个 ID 字节 |
| `0x164` | `FLASH_TIM6` | 仅 S3L 起的客户命令时序 |
| `0x170`-`0x19c` | `FLASH_CC*` | 仅 S3L 起的客户命令接口，A7LS 可忽略 |

### 2.4 `NAND_CTR`（`0x60001120`）位定义

来自 `plat/nand.h`（`hello/kasa` 的 `ambhw/nand.h` 完全相同）：

```c
#define NAND_CTR_A(x)       ((x) << 28)   /* 地址高 4 位（addr_hi） */
#define NAND_CTR_SA         0x08000000    /* spare area */
#define NAND_CTR_SE         0x04000000    /* spare enable / dual-space */
#define NAND_CTR_C2         0x02000000    /* column 2 cycles */
#define NAND_CTR_P3         0x01000000    /* page/row 3 cycles */
#define NAND_CTR_I4         0x00800000    /* 4-cycle ID */
#define NAND_CTR_RC         0x00400000    /* read confirm */
#define NAND_CTR_CC         0x00200000
#define NAND_CTR_CE         0x00100000    /* copyback enable */
#define NAND_CTR_EC_MAIN    0x00080000    /* ECC check main */
#define NAND_CTR_EC_SPARE   0x00040000    /* ECC check spare */
#define NAND_CTR_EG_MAIN    0x00020000    /* ECC generate main */
#define NAND_CTR_EG_SPARE   0x00010000    /* ECC generate spare */
#define NAND_CTR_WP         0x00000200    /* <<< 写保护 */
#define NAND_CTR_IE         0x00000100    /* interrupt enable */
#define NAND_CTR_XS         0x00000080
#define NAND_CTR_SZ_8G      0x00000070
#define NAND_CTR_SZ_4G      0x00000060
#define NAND_CTR_SZ_2G      0x00000050
#define NAND_CTR_SZ_1G      0x00000040
#define NAND_CTR_SZ_512M    0x00000030
#define NAND_CTR_SZ_256M    0x00000020
#define NAND_CTR_SZ_128M    0x00000010
#define NAND_CTR_SZ_64M     0x00000000
#define NAND_CTR_4BANK      0x00000008
#define NAND_CTR_2BANK      0x00000004
#define NAND_CTR_1BANK      0x00000000
#define NAND_CTR_WD_64BIT   0x00000003
#define NAND_CTR_WD_32BIT   0x00000002
#define NAND_CTR_WD_16BIT   0x00000001
#define NAND_CTR_WD_8BIT    0x00000000
#define NAND_CTR_INTLVE     0x80000000
#define NAND_CTR_SPRBURST   0x40000000
#define NAND_CFG_STAT_ENB   0x00002000
#define NAND_CTR_2INTL      0x00001000
#define NAND_CTR_K9         0x00000800
#define NAND_CTR_WAS        0x00000400    /* 内核每次请求都会 OR 上 */
```

**关键点：`NAND_CTR_WP = 0x200`。** 内核驱动把 `1` 当作“写保护使能”，在真正擦/写前清 0；见第 3 节。

### 2.5 `NAND_CMD` 低 4 位命令码

`plat/nand.h`：

```c
#define NAND_AMB_CMD_COPYBACK   0x7
#define NAND_AMB_CMD_ERASE      0x9
#define NAND_AMB_CMD_READID     0xa
#define NAND_AMB_CMD_READSTATUS 0xc
#define NAND_AMB_CMD_READ       0xe
#define NAND_AMB_CMD_PROGRAM    0xf
```

BLD 里的同名宏：

```c
#define NAND_CMD_ERASE     0x9
#define NAND_CMD_READID    0xa
#define NAND_CMD_READSTATUS 0xc
#define NAND_CMD_READ      0xe
#define NAND_CMD_PROGRAM   0xf
```

也就是说，`writel(NAND_CMD_REG, addr | 0x9)` 就是“擦除这个地址所在的块”，`writel(NAND_CMD_REG, addr | 0xf)` 就是“把 DMA 数据编程到该页”。**低 4 位是命令码，高位是地址/参数。**

### 2.6 FDMA 寄存器（FIO FIFO ↔ 内存）

`plat/nand.h` / `ambhw/dma.h`，FIO 通道 0：

| 偏移（FDMA 基址 `0x60012000`） | 名称 | 作用 |
|---:|---|---|
| `0x300` | `FDMA_CTR` | `0x80000000` EN；`0x40000000` D；`0x20000000` WM；`0x10000000` RM；`0x08000000` NI；`0x07000000` block；`0x00c00000` beat；低 24 位长度 |
| `0x304` | `FDMA_SRC` | 源地址（读 NAND 时为 FIFO `0x60000000`；写 NAND 时为内存 buffer） |
| `0x308` | `FDMA_DST` | 目的地址（写 NAND 时为 FIFO `0x60000000`；读 NAND 时为内存 buffer） |
| `0x30c` | `FDMA_STA` | 状态；错误位 `0x40000000` OE、`0x04000000` ME、`0x02000000` BE、`0x01000000` RWE、`0x00800000` AE；完成 `0x00400000` DN |
| `0x200`/`0x204`/`0x208`/`0x20c` | `FDMA_SPR_{CNT,SRC,DST,STA}` | 只传 spare 的辅助通道（BCH 时使用） |
| `0x3f0` | `DMA_INT` | 各通道中断位；bit0 = 通道 0 |

`+0x3f0` 就是 `FDMA_INT_OFFSET`；`+0x300..0x30c` 是通道 0 的主 DMA 寄存器；`+0x200..0x20c` 是 spare DMA 寄存器。

---

## 3. 驱动关键代码与解读

### 3.1 命令分发：擦除/编程只是“写一条命令”

`drivers/mtd/nand/ambarella_nand.c`（DJI 版）：

```c
static void amb_nand_cmdfunc(struct mtd_info *mtd, unsigned command,
    int column, int page_addr)
{
    struct ambarella_nand_info *nand_info = mtd->priv;
    nand_info->err_code = 0;

    switch (command) {
    case NAND_CMD_RESET:
        nand_amb_reset(nand_info);
        break;
    case NAND_CMD_READID:
        nand_info->dma_bufpos = 0;
        nand_amb_read_id(nand_info);
        break;
    case NAND_CMD_STATUS:
        nand_info->dma_bufpos = 0;
        nand_amb_read_status(nand_info);
        break;
    case NAND_CMD_ERASE1:
        nand_amb_erase(nand_info, page_addr);
        break;
    case NAND_CMD_ERASE2:
        break;
    /* ... READ0 / READOOB / SEQIN ... */
    case NAND_CMD_PAGEPROG:
        nand_amb_write_data(nand_info,
            nand_info->seqin_page_addr,
            nand_info->dmaaddr, mn_area);
        break;
    }
}
```

`nand_amb_erase()` 只做参数整理后调用 `nand_amb_request()`：

```c
int nand_amb_erase(struct ambarella_nand_info *nand_info, u32 page_addr)
{
    addr64 = (u64)(page_addr * nand_info->mtd.writesize);
    addr_hi = (u32)(addr64 >> 32);
    addr = (u32)addr64;

    nand_info->cmd = NAND_AMB_CMD_ERASE;
    nand_info->addr_hi = addr_hi;
    nand_info->addr = addr;

    return nand_amb_request(nand_info);
}
```

`nand_amb_write_data()` 同样只是设置 `cmd = NAND_AMB_CMD_PROGRAM`、`addr_hi/addr/len/ecc/area`，然后 `nand_amb_request()`。

`nand_amb_request()` 里擦除分支：

```c
case NAND_AMB_CMD_ERASE:
    /* Move dual space mode work around from nand_amb_erase to here. */
    if (nand_amb_is_hw_bch(nand_info))
        amba_writel(nand_info->regbase + FIO_DMAADR_OFFSET, nand_info->addr);

    nand_ctr_reg |= NAND_CTR_A(nand_info->addr_hi);
    nand_cmd_reg = nand_info->addr | NAND_AMB_CMD_ERASE;
    amba_writel(nand_info->regbase + FLASH_CTR_OFFSET, nand_ctr_reg);
    amba_writel(nand_info->regbase + FLASH_CMD_OFFSET, nand_cmd_reg);
    break;
```

编程分支设置 ECC/DSM、DMA 源为内存，然后同样写 `FLASH_CTR` 和 `FLASH_CMD`：

```c
case NAND_AMB_CMD_PROGRAM:
    nand_ctr_reg |= NAND_CTR_A(nand_info->addr_hi);

    if (nand_amb_is_hw_bch(nand_info)) {
        nand_amb_enable_bch(nand_info);
        nand_ctr_reg |= NAND_CTR_SE;
        amba_writel(nand_info->regbase + FIO_ECC_RPT_STA_OFFSET, 0x0);
    } else if (nand_amb_is_sw_bch(nand_info)) {
        nand_amb_enable_dsm(nand_info);
        nand_ctr_reg |= NAND_CTR_SE;
    } else {
        /* 1-bit ECC 的 FIO_CTR/EC/EG 配置 */
    }
    amba_writel(nand_info->regbase + FLASH_CTR_OFFSET, nand_ctr_reg);
    nand_amb_setup_dma_memdev(nand_info);
    break;
```

`nand_amb_setup_dma_memdev()` 的关键：

```c
/* FDMA: 内存 -> FIFO */
amba_writel(nand_info->fdmaregbase + FDMA_SRC_OFFSET, nand_info->buf_phys);
amba_writel(nand_info->fdmaregbase + FDMA_DST_OFFSET, nand_info->dmabase);

/* FIO DMA: NAND 起始地址 + 使能，目标 FL */
amba_writel(nand_info->regbase + FIO_DMAADR_OFFSET, nand_info->addr);
size = nand_info->len + nand_info->slen;
ctrl_val = FIO_DMACTR_EN | FIO_DMACTR_FL | FIO_MN_BURST_SIZE | size;
amba_writel(nand_info->regbase + FIO_DMACTR_OFFSET, ctrl_val);
```

**解读：软件不手动发 0x06/0x80/0x10。FIO 收到 `0xf` 后自动完成整个 NAND 编程时序。** 所以“是不是漏了 WRITE ENABLE 命令”基本可以排除；要查的是 FIO 是否被写保护或数据通路被挡住。

### 3.2 Linux 的写保护处理（`NAND_CTR_WP`）

`ambarella_nand.c` 初始化（DJI 版 1734-1735 / kasa 版 1697-1698）：

```c
nand_info->nand_wp = !!of_find_property(np, "amb,enable-wp", NULL);
...
if (nand_info->nand_wp)
    nand_info->control_reg |= NAND_CTR_WP;
```

每次请求前（DJI 版 781-784，kasa 版 736-739）：

```c
if ((nand_info->nand_wp) &&
    (cmd == NAND_AMB_CMD_ERASE || cmd == NAND_AMB_CMD_COPYBACK ||
     cmd == NAND_AMB_CMD_PROGRAM || cmd == NAND_AMB_CMD_READSTATUS))
        nand_ctr_reg &= ~NAND_CTR_WP;
```

请求完成后（DJI 版 1088-1093，kasa 版 1046-1049）：

```c
if ((nand_info->nand_wp) &&
    (cmd == NAND_AMB_CMD_ERASE || cmd == NAND_AMB_CMD_COPYBACK ||
     cmd == NAND_AMB_CMD_PROGRAM || cmd == NAND_AMB_CMD_READSTATUS)) {
        nand_ctr_reg |= NAND_CTR_WP;
        amba_writel(nand_info->regbase + FLASH_CTR_OFFSET, nand_ctr_reg);
}
```

CSDN `shichaog` 旧版文章里也有同一段：

```c
if ((nand_info->nand_wp) &&
    (cmd == NAND_AMB_CMD_ERASE || cmd == NAND_AMB_CMD_COPYBACK ||
     cmd == NAND_AMB_CMD_PROGRAM || cmd == NAND_AMB_CMD_READSTATUS)) {
        nand_ctr_reg |= NAND_CTR_WP;
        amba_writel(nand_info->regbase + FLASH_CTR_OFFSET, nand_ctr_reg);
}
```

**解读：`NAND_CTR_WP=1` = 保护，`=0` = 允许擦/写。** Linux 的做法是“平时置 1 保护，擦/写前清零，完成后恢复 1”。  
如果 BLD 或寄存器初始化代码让 `NAND_CTR_WP` 保持为 1，而 BLD 的 `nand_amb_erase/write_data` 又没有清零，NAND 芯片会把 ERASE/PROGRAM 忽略，控制器/DMA 仍然正常完成并报告成功。

### 3.3 BLD 的第二个写保护源：`FL_WP` GPIO

`ambarella/amboot/src/bld/nand.c`（S2L SDK，2015）中：

```c
/* BLD nand_init() 里设置 flnand.control 来自 NAND_CONTROL */
fn->control = db.control;
```

`nand_reset()`：

```c
/* Setup FIO DMA Control Register */
writel(FIO_DMACTR_REG, FIO_DMACTR_FL | FIO_DMACTR_TS4B);
...
/* Setup NAND Flash Control Register */
writel(NAND_CTR_REG, flnand.control);
writel(NAND_INT_REG, 0x0);
/* Setup flash timing register */
writel(NAND_TIM0_REG, flnand.timing0);
...
```

`nand_prog_pages()`（1274 起）：

```c
/* Setup FIO DMA Control Register */
writel(FIO_DMACTR_REG, FIO_DMACTR_FL | FIO_DMACTR_TS4B);

clean_d_cache((void *) main_buf, mlen);

/* diable write protect */
//gpio_set(FL_WP);

/* Always enable ECC */
if (flnand.ecc_bits > 1) {
    /* Don't set NAND_CTR_EC_MAIN, because we use BCH */
    nand_ctr_reg = flnand.control | NAND_CTR_SE;
    ...
    writel(NAND_CTR_REG, nand_ctr_reg);
    writel(FIO_ECC_RPT_STA_REG, 0x0);
} else {
    writel(FIO_CTR_REG, FIO_CTR_RS | FIO_CTR_XD);
    writel(NAND_CTR_REG, flnand.control | NAND_CTR_SE | NAND_CTR_EG_MAIN);
}
...
/* Wait for interrupt for NAND operation done and DMA done */
while ((readl(NAND_INT_REG) & NAND_INT_DI) == 0x0 || ...);

/* Enable write protect */
//gpio_clr(FL_WP);
```

`nand_erase_block()`（1826 起）：

```c
/* Disable write protect */
//gpio_set(FL_WP);

/* Setup FIO DMA Control Register */
writel(FIO_DMACTR_REG, FIO_DMACTR_FL | FIO_DMACTR_TS4B);

/* Setup Flash IO Control Register */
writel(FIO_CTR_REG, FIO_CTR_XD);

/* Setup Flash Control Register */
writel(NAND_CTR_REG, flnand.control);

/* Erase block */
addr = addr_from_block_page(block, 0);

#ifdef ARCH_SUPPORT_BCH_ID5
/* Workround for DSM bug!*/
writel(FIO_DMAADR_REG, addr);
#endif

writel(NAND_INT_REG, 0x0);
writel(NAND_CMD_REG, NAND_CMD_ERASE | addr);
while ((readl(NAND_INT_REG) & NAND_INT_DI) == 0x0);

status = readl(FIO_DMASTA_REG);
...
/* Enable write protect */
//gpio_clr(FL_WP);
```

**解读：**

- BLD 作者明确知道有些板子用 `FL_WP` GPIO 控制 NAND WP#。按 NAND 的 WP# 低有效惯例：
  - `gpio_set(FL_WP)`（高）= 解除写保护；
  - `gpio_clr(FL_WP)`（低）= 使能写保护。
- 这段公开代码里 4 处 WP GPIO 调用全部被 `//` 注释掉（`nand_prog_pages`、`nand_prog_spare`、`nand_erase_block` 都是如此）。可能是该 S2L 板把 WP# 直接上拉/接地，不需软件控制；但如果 A7LS 板把 WP# 接到 GPIO 且复位后为低，BLD 就永远不会解除保护。
- 通用头文件里没有 `FL_WP` 定义，说明它是板级/BSP 宏，具体 GPIO 号由 A7LS 板级文件决定；本次没有找到 A7LS 板级文件，**无法给出具体 GPIO 号**。

### 3.4 BLD 的状态检查

`nand.c` 顶部宏：

```c
#define read_status()                       \
{                                           \
    /* Read Status */                       \
    writel(NAND_CMD_REG, NAND_CMD_READSTATUS); \
    while ((readl(NAND_INT_REG) & NAND_INT_DI) == 0x0); \
    writel(NAND_INT_REG, 0x0);              \
    status = readl(NAND_STA_REG);           \
    return (status & 0x1) ? -1 : 0;         \
}
```

`nand_prog_pages()` 末尾直接 `read_status();`，展开后会 `return (status & 1) ? -1 : 0;`。因此 BLD 确实检查 NAND 状态 bit0（FAIL）。  
但：

- 很多 NAND 在 WP# 有效时只是**忽略**擦/写命令，状态位可能仍是 READY 且 FAIL=0；于是 BLD 返回 0，但 flash 未变。
- BLD 的 `nand_prog_pages()` 对 `FIO_ECC_RPT_FAIL` 只 `putstr` 打印，不返回错误；真正失败时也可能“表面成功”。
- `nand_prog_pages_noecc()` 也是类似逻辑。

### 3.5 初始化前置条件（FIO reset / 退出 random read / 时序）

Linux 驱动 `ambarella_nand_init_hw()`：

```c
/* reset FIO by RCT */
ambarella_fio_rct_reset();

/* Exit random read mode */
amba_clrbitsl(nand_info->regbase + FIO_CTR_OFFSET, FIO_CTR_RR);

/* init fdma to avoid dummy irq */
amba_writel(nand_info->fdmaregbase + FDMA_STA_OFFSET, 0);
amba_writel(nand_info->fdmaregbase + FDMA_SPR_STA_OFFSET, 0);
amba_writel(nand_info->fdmaregbase + FDMA_CTR_OFFSET,
    DMA_CHANX_CTR_WM | DMA_CHANX_CTR_RM | DMA_CHANX_CTR_NI);

amb_nand_set_timing(nand_info);
```

`fio.c`：

```c
void ambarella_fio_rct_reset(void)
{
    amba_rct_writel(FIO_RESET_REG, FIO_RESET_FIO_RST);
    mdelay(1);
    amba_rct_writel(FIO_RESET_REG, 0x0);
    mdelay(1);
}
```

`plat/rct.h`：

```c
#define FIO_RESET_OFFSET    0x74
#define FIO_RESET_FIO_RST   0x00000008
#define FIO_RESET_FLASH_RST 0x00000001
```

如果 BLD 是通过 USB 引导后直接跳转、没有完整执行 `nand_init()`/`nand_reset()`，要先确认：

- RCT `FIO_RESET` 是否已经复位过 FIO；
- `FIO_CTR.RR`（`0x60001000` bit1）是否为 0；
- `NAND_TIM0..5` 是否已写入（否则命令可能根本没正确发到芯片）；
- `FIO_DMACTR` 的 FL 目标、`NAND_CTR` 的 `P3/I4/IE/SZ*` 是否与芯片匹配。

### 3.6 FIO 通路选择（`FIO_CTR.XD`）

`fio.c` 的 `fio_select_lock()`（仅 A5S/S2 共享 FIO 时有效；A7L 的 `FIO_INDEPENDENT_SD=1`，该函数基本为空）：

```c
case SELECT_FIO_FL:
    fio_ctr &= ~FIO_CTR_XD;
    fio_dmactr = (fio_dmactr & 0xcfffffff) | FIO_DMACTR_FL;
    break;
case SELECT_FIO_XD:
    fio_ctr |= FIO_CTR_XD;
    fio_dmactr = (fio_dmactr & 0xcfffffff) | FIO_DMACTR_XD;
    break;
```

- 内核选 NAND 时：`FIO_CTR.XD = 0`，`FIO_DMACTR[29:28] = 00 (FL)`。
- BLD 的 NAND 访问多处写 `FIO_CTR_REG = FIO_CTR_XD`（bit0=1）。这在 A5S/S2 上是“切到 XD”，但在 A7L/S2L 上因为 SD 独立，可能无实际影响。**若主代理在 A7LS 上读到 `FIO_CTR.XD=1`，可尝试清 0 后再试**，以排除 FIO 数据通路被占用的可能。

---

## 4. 对“擦/写返回成功但 flash 不变”的判断

### 4.1 最可能：写保护（按可能性排序）

1. **板级 `FL_WP` GPIO 仍处于“保护”电平。**
   - 公开 BLD 代码把 `gpio_set/gpio_clr(FL_WP)` 注释掉了；如果 A7LS 板沿用“WP# 接 GPIO”的设计，而 BST/上电默认输出低（或高阻被下拉），BLD 的擦/写命令会被 NAND 芯片忽略。
   - 现象吻合：DMA/命令都正常完成，NAND 状态可能不报 FAIL，BLD 返回 0，但内容不变。
2. **`NAND_CTR_WP`（`0x60001120` bit9）为 1。**
   - Linux 明确在 `amb,enable-wp` 时置 1，并在擦/写前清 0。若 BLD/自写代码没有清这一位，芯片会被控制器写保护。
   - 注意：公开 BLD 的 `nand_prog_pages/erase` 都直接写 `flnand.control`，没有显式操作 `NAND_CTR_WP`；`flnand.control` 来自 `NAND_CONTROL` 宏，A7LS 的实际值需要从 BLD 镜像反汇编/字符串或板级配置确认。

### 4.2 次可能：FIO 未处于正确工作状态

- `FIO_CTR.RR=1`（random read 模式未退出）——Linux 初始化明确清 `FIO_CTR_RR`；
- FIO 没有经过 RCT 复位，或 `FIO_CTR.XD=1` 占用了数据通路；
- `NAND_TIM0..5` 未初始化，命令/地址没有正确送到 NAND；
- `FIO_DMACTR` 目标不是 FL（`[29:28] != 00`）或 `FIO_DMACTR.EN` 未置位；
- `FDMA_SRC/DST` 配反（写 NAND 应 `src=内存, dst=0x60000000`；读 NAND 反之）。

### 4.3 基本可排除：漏发 NAND 0x06 / 0x80 / 0x10

- 所有公开驱动和 BLD 都只写 `addr | NAND_AMB_CMD_ERASE/PROGRAM` 到 `FLASH_CMD`，没有单独发 WRITE ENABLE；这是 FIO 硬件的职责。
- 因此不需要在 BLD 里额外插入 0x06 命令；应重点查 WP 和 FIO 配置。

### 4.4 `wp_gpio` 字符串

- 公开的 `drivers/mtd/nand/ambarella_nand.c`（DJI 2018 与 kasa 3.10 两版）中都没有 `wp_gpio` 字段或字符串；只有 `bool nand_wp`。
- `wp_gpio` 常见于 Tegra NAND、LPC32xx MLC 等上游驱动（例如 `nand->wp_gpio = of_get_named_gpio_flags(... "nvidia,wp-gpios")`）。
- 因此设备内核里的 `wp_gpio` 可能是：
  - 多平台内核中其它厂商 NAND 驱动的符号；或
  - Ambarella 板级私有补丁用 GPIO 控制 WP 时的变量名。
- 无论哪种，它指向的硬件动作与 `FL_WP` 相同：**擦/写前把 WP# 拉到无效电平，完成后恢复有效电平**。

---

## 5. 给主代理的寄存器级验证清单（本次未执行，不涉及 USB）

> 仅用于下一步只读/寄存器探测，按优先级排列。

1. 读 `0x60001120`（`FLASH_CTR`），检查 bit9 `NAND_CTR_WP`：
   - 若为 1，擦/写前写 `val & ~0x200`，完成后再恢复 `val | 0x200`。
2. 读 `0x60001000`（`FIO_CTR`）：
   - bit1 `RR` 必须为 0；
   - bit0 `XD` 建议为 0（至少与内核行为一致）；
   - 记录 `SE/SA/EC_*/EG_*` 是否合理。
3. 查 A7LS 板级 WP GPIO：
   - 在 BLD 镜像/内核字符串中找 `wp_gpio`、`FL_WP`、`nand_wp` 或 GPIO 号；
   - 确认该 GPIO 的方向与电平，并在擦/写前输出“解除保护”电平（NAND WP# 低有效，通常拉高解除）。
4. 记录 `0x60001080`（`FIO_DMACTR`）：
   - `[31]=1`、`[29:28]=00`（FL）、低 24 位=传输长度。
5. 擦除后读 `0x60001140`（`FLASH_STA`）：
   - bit0 是否为 0（READY/未报 FAIL）；若为 1，说明 NAND 芯片确实拒绝了操作。
6. 读 `0x600010a4`（`FIO_ECC_RPT_STA`）：
   - 编程/读回失败时是否 `FAIL=0x40000000`。
7. 若上述都正常但数据仍不变，再检查 `FIO_DMAADR` 是否等于 `page * writesize`（64 位乘法高 32 位放进 `NAND_CTR_A(addr_hi)`），以及 FDMA 源/目的地址是否写反。

---

## 6. 原文摘录与出处

### A. 旧版驱动 WP 处理（CSDN 文章，和内核源码一致）

URL: https://blog.csdn.net/shichaog/article/details/46239645

```c
if ((nand_info->nand_wp) &&
    (cmd == NAND_AMB_CMD_ERASE || cmd == NAND_AMB_CMD_COPYBACK ||
     cmd == NAND_AMB_CMD_PROGRAM || cmd == NAND_AMB_CMD_READSTATUS)) {
        nand_ctr_reg |= NAND_CTR_WP;
        amba_writel(nand_info->regbase + FLASH_CTR_OFFSET, nand_ctr_reg);
}
```

### B. BLD 的 `FL_WP` 注释（`hello/kasa`，BLD nand.c）

URL: https://github.com/hello/kasa/blob/master/ambarella/amboot/src/bld/nand.c

```c
/* diable write protect */
//gpio_set(FL_WP);
...
/* Enable write protect */
//gpio_clr(FL_WP);
```

```c
/* Disable write protect */
//gpio_set(FL_WP);
...
/* Enable write protect */
//gpio_clr(FL_WP);
```

### C. Linux 的 WP 解锁/恢复（DJI 内核 ambarella_nand.c）

URL: https://github.com/sin5678/DJI_Ambarella_Linux/blob/master/drivers/mtd/nand/ambarella_nand.c

```c
if ((nand_info->nand_wp) &&
    (cmd == NAND_AMB_CMD_ERASE || cmd == NAND_AMB_CMD_COPYBACK ||
     cmd == NAND_AMB_CMD_PROGRAM || cmd == NAND_AMB_CMD_READSTATUS))
        nand_ctr_reg &= ~NAND_CTR_WP;
```

```c
if ((nand_info->nand_wp) &&
    (cmd == NAND_AMB_CMD_ERASE || cmd == NAND_AMB_CMD_COPYBACK ||
     cmd == NAND_AMB_CMD_PROGRAM || cmd == NAND_AMB_CMD_READSTATUS)) {
        nand_ctr_reg |= NAND_CTR_WP;
        amba_writel(nand_info->regbase + FLASH_CTR_OFFSET, nand_ctr_reg);
}
```

### D. `NAND_CTR_WP` 定义

URL: https://github.com/sin5678/DJI_Ambarella_Linux/blob/master/arch/arm/mach-ambarella/include/plat/nand.h

```c
#define NAND_CTR_WP    0x00000200
```

### E. BLD 擦除命令

URL: https://github.com/hello/kasa/blob/master/ambarella/amboot/src/bld/nand.c

```c
writel(NAND_INT_REG, 0x0);
writel(NAND_CMD_REG, NAND_CMD_ERASE | addr);
while ((readl(NAND_INT_REG) & NAND_INT_DI) == 0x0);
```

### F. LKML 2023 只证明新代命名，未提供 A7LS 寄存器

- https://lkml.iu.edu/2301.2/08787.html
- https://lists.infradead.org/pipermail/linux-mtd/2023-January/096769.html

Miquel Raynal 回复：

```text
> +    host->chip.legacy.cmd_ctrl = ambarella_nand_cmd_ctrl;
> +    host->chip.legacy.cmdfunc = ambarella_nand_cmdfunc;
> +    host->chip.legacy.waitfunc = ambarella_nand_waitfunc;
...
Please be aware that we no longer accept legacy introductions upstream.
```

说明 S6LM 新驱动只提交了 legacy 接口，且被拒绝；没有公开可用的 S6LM/A7LS 寄存器文档。

---

## 7. 检索限制

- 没有找到 Ambarella 官方公开的 A7LS 数据手册/寄存器手册；以上寄存器表来自公开 GPL/泄露 SDK 源码中的 `plat/nand.h`、`plat/fio.h`、`ambhw/nand.h`、`ambhw/fio.h`。
- 没有找到 A7LS 板级 `FL_WP` 的具体 GPIO 号；`FL_WP` 定义不在通用头文件中，属于板级 BSP。
- 没有找到 `wp_gpio` 与 Ambarella NAND 驱动直接关联的公开代码；它更可能是其它平台驱动的符号或板级私有补丁。
- 本次未下载/运行任何可执行文件，未接触 USB/硬件；所有寄存器地址和操作建议均来自公开源码，需由主代理在设备上验证。
