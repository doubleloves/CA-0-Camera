# firmware/ — 固件镜像与实机 dump

> 仅供自有设备的研究/维护使用。均为作者从官方渠道下载的固件包或从自有设备读出的镜像。

## 大文件（GitHub Release 附件）

因 GitHub API 对单文件体积有限制，以下两个 >20 MB 的镜像放在本仓库的 **Releases（标签 `firmware-v2`）** 附件里下载：

- `A7LS-Firmware-688.bin`（48,369,664 B，参考固件样本）
- `slot11_ubi.bin`（24,772,608 B，slot 11 UBI 实测 dump）

其余文件直接在仓库树内。

## 官方固件包 / 参考样本

| 文件 | 说明 |
|---|---|
| `A7LS-Firmware-251.zip` | 官方升级包（2015-08 版），解压后 `A7LS-Firmware.bin` 47,204,352 B |
| `A7LS-Firmware-688.bin` | 参考样本 `A7LS-Firmware.bin`（48,369,664 B，SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`），原 `analysis/j501_parts/A7LS-Firmware.bin` |
| `j501_parts/prkbios_release.bin` | 从固件中拆出的 PRK BIOS 段（0x800 槽） |
| `j501_parts/rom-c0008000-to-rom-a80000.bin` | 主 ROM 段切片（VA 0xc0008000..0xc0a80000 共 11 MiB 的一部分） |
| `j501_parts/J501-A7LS-688.kconfig` | 从固件 IKCFG 区解出的内核配置（34,351 B） |
| `j501_parts/console-bootargs.txt` | 固件里的启动参数串（`console=ttyS1 ubi.mtd=lnx root=ubi0:linux rootfstype=ubifs`） |
| `j501_parts/manifest.json` | 切片/清单记录 |

## 实机 dump（`nand_dumps/`，来自 usbdl 读取，设备 2015-11/12 固件）

- `full_00.bin` … `full_31.bin`：全片逻辑读 32 块 × `0x419000` B，覆盖 128 MiB（按坏块跳过的逻辑视图）
- `slot6_kernel.bin`（0x3ef5ac）、`slot11_ubi.bin`（0x17a0000；189 PEB/187 VID：vol0=174、vol1=13）
- `cmd10..16.bin`、`slot6_via15.bin`：usbdl upload 各槽/取数命令的返回
- `ubi_00..05.bin`、`probe_33/63/64/65.bin`：探针读取片段

## 提取物（`ubifs_extracted/`，离线只读重建的 UBIFS 文件证据）

从 UBI 卷 0 重建并核验的关键文件副本（`etc/`、`usr/` 等 15 个只读副本，含 `fwup`、`rcS` 等；**非可刷写镜像**）。
