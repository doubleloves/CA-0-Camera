# T7｜J501/A7LS：从 UBIFS 树重建并字节级解析升级／启动／配置相关文件内容

> **对象**：`analysis/j501_parts/A7LS-Firmware.bin`，48,369,664 B，SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`（本轮只读复算一致）。
> **边界**：仅对原片作只读字节解码、UBIFS 线格式 CRC 校验、ELF 结构读取与离线 Capstone 静态反汇编；**未运行、加载、仿真固件或 ARM（未执行任何提取出的 ELF），未挂载、访问设备、刷写或生成整片镜像，未修改原片、HANDOFF.md 或任何既有报告**。仅向 `analysis/unattended/extracted/` 写入 15 个"离线只读重建证据，非可刷写镜像"副本与一份标注说明。文中“文件内偏移”均以各重建文件首字节为 0；“原片偏移”均指 `A7LS-Firmware.bin` 的绝对字节偏移；`VA` 为 T2 静态地址模型推导值，不是已证实机 MMU 状态。

## 0｜结论速览

| 项目 | 级别 | 落点 |
|---|---|---|
| 按 T3 第 95 行复现要点独立只读重建：**405 个普通文件、20,059,407 B**，与 T3 §2.5 总数／总字节精确相符；942 inode 全部从根 1 可达，126 目录、405 普通文件、411 符号链接 | **已证** | 见 §1.1、附录 A |
| 真正决定 **OTA 升级包名／下载路径／解包命令** 的是 Linux 用户态 ELF **`/usr/bin/fwup`**：`vipfwus.wivideo.net` + `/FWUpgrade/%s%s_OTA_A7LS-Firmware.bin.tar.gz` → `/tmp/fuse_d/OTA_A7LS-Firmware.bin.tar.gz`，`tar -zxvf ... -C /tmp/fuse_d`，`<GZIPSIZE>`/`<BINSIZE>` 校验 | **已证（静态字面＋指令引用）** | 见 §2.2、§3.2 |
| 真正触发 `fwup` 的是 **`/usr/bin/cec_wifi_ipc`**（`handler_fwup_request` / `ITRON_SETUP_FWUPGRADE` 邻域）：sprintf `"fwup %d %s %s &"` → `system`；**`/usr/share/cgi/cgi`** 的 `CGI_FirmwareUpdate` 把上传写至 `/tmp/fuse_d/OTA_A7LS-Firmware.bin.tar.gz` | **已证（静态字面＋指令引用）** | 见 §2.3、§2.4 |
| UBIFS 405 文件内容中 **`fw_upgrade`、`fw_upgrade_complete`、`0xA324EB90`（`90 eb 24 a3`）、`J501`、`enforce_update` 全部 0 命中**；`ptb`/`meta`/`erase`/`model` 仅有通用库/驱动误命中。这些属于 Bootloader PRK `0xad000` 层而非 Linux rootfs 层 | **已证（0 命中）** | 见 §3.1、§3.3 |
| UBIFS 内 139 个 ELF 的动态符号表中，**名称含 upgrade/firmware/OTA/bst/nand 的符号为 0 项**；`/usr/bin/fwup` 是 stripped ET_EXEC，升级逻辑体现在 `.rodata` 命令串＋`system/snprintf/fopen64` 导入 | **已证** | 见 §2.2.4 |
| T1/T5/T6 汇编入口 `d9478/d83f0/d8934/122ca6/25649c` 全部在 PRK `0xad000` 段内，按 T2 规则 B `VA = 文件偏移 + 0xc0052f00` 换算；与 UBIFS ELF 的 0 基/0x8000 基地址空间**不重叠**，UBIFS 文件中也未出现这些 VA 常量 | **已证（静态换算）** | 见 §2.5 |
| OTA 包下载完成后如何重启并进入 Bootloader 烧录、是否真实成功、设备实际是否从该 UBIFS 启动 | **未证** | 见 §5 |

---

## 1｜重建方法与文件清单／筛选

### 1.1 只读重建复现与总量核对（已证）

严格按 `T3-ubifs.md:95` 复现：EC 头自 `0x1660900`、步长 `0x20000` 共 190 槽；EC/VID CRC 为 `~zlib.crc32(p[:60],0)&0xffffffff`，**注意 UBI 的 CRC 字段按大端 `>I` 存放**（如首 EC `0x1660900` 尾 4 B `9c c7 28 60` = `0x9cc72860`）；VID 位于 `PEB+0x200`，`vol_id` 在 `+8`、`lnum` 在 `+12`（均大端）。卷 0（linux）175 块、卷 1（pref）13 块、layout `0x7fffefff` 2 块；卷 0 `LEB→PEBidx = LEB+2`。UBIFS 节点 CRC 为 `~zlib.crc32(node[8:len],0)&0xffffffff`，节点 magic `0x06101831`。

A 组 MST 取高 SQ `9009`：`0x16e1100`（LEB2），`root_lnum=174, root_offs=64480(0xfc00), root_len=68` → 根 `0x2c70ce0`。递归遍历卷 0 索引树：**1,010 个 type9 索引节点**（加卷 1 根共 1,011，与 T3 §2.3 一致），**7,054 个叶节点** = 942 inode(type0) + 941 DENT(type2) + 5,171 data(type1)，全部 CRC 相符。DENT `+24` 父键、`+40` 目标 inum、`+49` type、`+50` nlen、`+56` 名字；inode `+48` size、`+104` mode、`+112` data_len、`+160` 内联数据；data `+24` inum、`+28` `(1<<29)|block`、`+40` size、`+48` 载荷。

| 统计项 | 本轮实测 | T3 对照 |
|---|---:|---:|
| 普通文件数 | **405** | 405 ✓ |
| 普通文件总字节 | **20,059,407 B** | 20,059,407 B ✓ |
| 目录 / 普通文件 / 符号链接 | 126 / 405 / 411 | 126 / 405 / 411 ✓ |
| inode 总数 / 从根 1 可达 | 942 / 942（0 孤立、0 环） | 942 ✓ |
| data 节点 / 稀疏文件零洞块 | 5,171 / 8（仅 `/usr/lib/libfuse.so.2.8.7` 25..31、`/usr/local/bcmdhd/mfg_fw_apsta.bin` 52） | 同 ✓ |

顶层普通文件分布：`/usr` 311、`/lib` 45、`/etc` 41、`/root` 3、`/var` 2、`/bin` 1、`/sbin` 1、`/tmp` 1。

### 1.2 升级／启动／分区／版本／配置关键文件筛选（59 项）

筛选口径：① `/etc` 下全部 41 个脚本与配置文件；② `/bin/busybox`、`/sbin/init`(→busybox)、`/linuxrc`(→busybox) 启动核心；③ `/usr/bin`、`/usr/sbin`、`/usr/local/sbin`、`/usr/share/cgi` 下升级、IPC 触发、重启、启动、分区挂载、Web/CGI 相关程序；④ 内核内建模块清单 `modules.builtin`（声明 `ubifs`/`ubi`/`ambarella_nand`）与 WiFi 固件 `fw_apsta.bin`（与整机升级包区分）。

| 文件路径 | 大小(B) | SHA-256 | ino | inode 原片偏移 |
|---|---:|---|---:|---|
| `/bin/busybox` | 937400 | `7aaf664f79d84813d94ecd10694e72938ce753fad32aeb6c63ab1679095045b1` | 791 | `0x2bc4f78` |
| `/etc/TZ` | 8 | `402dc83a4f9b073cb92912819ad9893ce391c050a11745f2d048848fb77a270e` | 908 | `0x2be9638` |
| `/etc/br-version` | 14 | `1be186fbf7aabd06fd9dc07cb76450ae9b4c6eaefab71cbe46a5a1ab28355fda` | 935 | `0x2bf6a80` |
| `/etc/cherokee.conf` | 2636 | `85c7b7b18079d5392f6445d4c39a8be4ca43157cde43409d3fb62badf6c85591` | 909 | `0x2bea198` |
| `/etc/fstab` | 466 | `1ef15938940069a30f66b0f2267ca6bae348654dc04c276796988279f4357bcd` | 882 | `0x2be3c28` |
| `/etc/group` | 224 | `aeb15a0a594b49b5422a2a7adc938cfe22f9959b154c380d80773399b2e56d25` | 932 | `0x2bf3c40` |
| `/etc/hostname` | 10 | `b75d7f28772f71715a941c77e07e3922815391dd9cc5718ad21f2231c2da09bb` | 894 | `0x2be6d10` |
| `/etc/hosts` | 67 | `6a6b97b734ec7434c5442285c3f47f72336654267421744ebba2868193a270f0` | 911 | `0x2bea3f8` |
| `/etc/init.d/S00bsp` | 259 | `f23a09bff7fc2647ab1af1e1ab5395f7b132890d8b467954777cee9fd51c5eed` | 885 | `0x2be3f50` |
| `/etc/init.d/S10mdev` | 199 | `d088e6e94762ed991f509a9e4270c682f7c5678a7f305675f6f8a53bb5c34bad` | 886 | `0x2be4128` |
| `/etc/init.d/S20urandom` | 1365 | `4cca0e403bf60cdb86e138a2e955a69832917cda4fa994903ad11a5e41129a36` | 891 | `0x2be5988` |
| `/etc/init.d/S40network` | 282 | `72282991e99088498fa5a8f0497e474fb69dc5d94a2a7ff862f2ddd17e53b5fc` | 890 | `0x2be5318` |
| `/etc/init.d/S50service` | 2155 | `311aa59db062de82fe44840bcf856b49c14f1e907ba7db014866c1bac566b281` | 888 | `0x2be4d50` |
| `/etc/init.d/S52wifi` | 3332 | `1112d56578301544fc35697ecb55051ab8d3be1eea38fe58aee4f190784d7d2f` | 892 | `0x2be67a8` |
| `/etc/init.d/S60postservice` | 631 | `81602d0263bbd51a3f2c50fdc882fc3c962dd65c910df913a19126b9380b1fbe` | 889 | `0x2be50e0` |
| `/etc/init.d/rcS` | 408 | `dc1615df9f2012b20b81ffad8e07e16293039ba7fd897854ca3646d6cfea0c0f` | 887 | `0x2be43d0` |
| `/etc/inittab` | 833 | `8d506027eed204b21d795c8fdb449117010e309f0ee182d2d856b7671064e082` | 927 | `0x2bf31c0` |
| `/etc/inputrc` | 1180 | `8fa60adbfc6e58e2fd054c98a0b0d7ce6b1411f4e5d32a59c979ba5dce9248f2` | 925 | `0x2bf2af8` |
| `/etc/issue` | 21 | `c31ead5d5c5abe9d7ce41809a006e7e6645261ac59b71d580ff09f6db73e4f3f` | 933 | `0x2bf3d68` |
| `/etc/ld.so.cache` | 3774 | `3349c014c21af2c5fd29dd89e6e95dce920c52b4320b32d8500464509b6053fd` | 905 | `0x2be9228` |
| `/etc/ld.so.conf` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | 928 | `0x2bf32a0` |
| `/etc/libnl/classid` | 1130 | `812cc071fd86a2746fb3cb18cb69dbbed88c07209545d16eaf8cd3db4c861a33` | 896 | `0x2be7298` |
| `/etc/libnl/pktloc` | 1532 | `61fbcb2a51e03ed82dcda67d7a4c94c62eabf57c544b6a182f0ce43c75b6bdae` | 897 | `0x2be79a8` |
| `/etc/mdev.conf` | 876 | `f279cf2e983bd9f2a2bf2f9e17ac337bc30fd26a824ae5c4fd31029fa0d2877b` | 924 | `0x2bf2540` |
| `/etc/network/interfaces` | 53 | `c10c67f471e0525f173026b8965b1ae7d87a6999bba1d2ad097bbd58ec27621a` | 903 | `0x2be7f68` |
| `/etc/nsswitch.conf` | 17 | `ada33a0f1f6b68b8f3ac87cbb9d796869ccb7cdc1c74f823ecbed7525e02b007` | 880 | `0x2be3378` |
| `/etc/passwd` | 596 | `16cd77a47698d4929643f7fc9077c185a9998090ef322f36e82cce49452bbabe` | 893 | `0x2be6bf0` |
| `/etc/protocols` | 1191 | `09d2389e19222535c39bb0b68f360b5b3a6d1b2190c283e442db0d41b0432a96` | 881 | `0x2be3938` |
| `/etc/random-seed` | 512 | `37a36381914d5e26e53919491f563176771854baea6408b369b56fd47bff0efa` | 931 | `0x2bf3a48` |
| `/etc/services` | 10873 | `9305257b1d026853ea63166ad48ccdbbab6edb6db92c0f26cd751d90b5e1a5a4` | 934 | `0x2bf6958` |
| `/etc/shadow` | 346 | `b16df14e0863a3e440406d5166e2f13ae823ad5a52ce3a65833524dadd5755d6` | 926 | `0x2bf2d68` |
| `/etc/ssl/misc/CA.pl` | 5679 | `5f6ca05ac40fa2ad32818be7b073171affee2d4de870c6d499b4934ea4383a59` | 915 | `0x2bee738` |
| `/etc/ssl/misc/CA.sh` | 5175 | `e3498565c807f32574f11b10a29afa7462fb556b09de77d9bd631ec24b6ebba8` | 920 | `0x2bf1b98` |
| `/etc/ssl/misc/c_hash` | 119 | `ad7354e44d8b30fbf151691dff0032d3d4c9aa622b264ccf5760d6495eeeaaa4` | 918 | `0x2bf0498` |
| `/etc/ssl/misc/c_info` | 152 | `82117236e134a04bf3d1cdaec8b8e3d2fef69e1badb4335e3fc948166ac77a8d` | 921 | `0x2bf1d40` |
| `/etc/ssl/misc/c_issuer` | 112 | `edf51769d41ad6ace7e5d885aed7a22c5d5abafbe8ee26e94bd2850492c1d727` | 919 | `0x2bf0618` |
| `/etc/ssl/misc/c_name` | 110 | `9f6b9e3ffb35358503bbdb87d11d7f7e051a22a001978b45419c06df008608de` | 917 | `0x2bf0310` |
| `/etc/ssl/misc/tsget` | 6419 | `eeb39d9e6c27f76b654d0c8eda2f534bfb40ff34175cb351a71b2ffe29b66937` | 916 | `0x2bf0190` |
| `/etc/ssl/openssl.cnf` | 10835 | `6b88bbe56c275889f93a5daf9d0e9bb1d253467febd5806c23c562b89e3a2031` | 913 | `0x2becfc0` |
| `/etc/sysctl.conf` | 655 | `e65c45aff17441c5a5290bf38a077aecbe8864d2df4ac389a24a34280f67a99b` | 930 | `0x2bf3730` |
| `/etc/udhcpd.conf` | 230 | `81b3573e6d98bc63be6b0a3904b9bbceddabddb032d3b9663c0a7b1f13e271b8` | 906 | `0x2be9428` |
| `/etc/udhcpd_p2p.conf` | 235 | `04a293c7e248b5a35cb76f036d37b18585e34aa1921e486fbc6163b7594effc6` | 904 | `0x2be8250` |
| `/lib/modules/2.6.38.8/modules.builtin` | 2273 | `9117cff720b21b9f1d59580e7049908187c9eb007d6529d769239b7727e3ba93` | 126 | `0x1a1af20` |
| `/usr/bin/ATC.sh` | 128 | `beb4e71ad4154c6342b2b6f662b2d67759640032566330f2da2cb09b639c67ca` | 318 | `0x24db200` |
| `/usr/bin/ATC_fast.sh` | 118 | `0ebd53abdcf659c2de347809621e49b7d574a211a2509391e0bcb0e50b90044a` | 309 | `0x24da890` |
| `/usr/bin/SendToItron` | 5320 | `4854dcd6a197b94de499ff4c9588170bff9fdb61e7f71c886cc124d8da68f4fa` | 330 | `0x256fe40` |
| `/usr/bin/atc_mailer` | 9996 | `e1746f177b2ebd43eda4ad75502e8092abe3e3dccec18a5f4135b643e8fb3091` | 450 | `0x262d800` |
| `/usr/bin/boot_done` | 4500 | `4c1009c7fcf2c6d2187529e3376cd78e9cad4376163268862aea3def9a5e4e8d` | 402 | `0x2619d60` |
| `/usr/bin/cec_reboot` | 4388 | `1c072c7464f7e445b36216ed4770a53bfce439bdcc84bb9d63f3c5ffe272bd7c` | 451 | `0x262ea70` |
| `/usr/bin/cec_wifi_ipc` | 72556 | `822463ce368c144ab3a06884a66696ca5b271882c8976a1257109b66f7ec39df` | 321 | `0x24edee0` |
| `/usr/bin/cgiBridge` | 21152 | `b67a641ac110be315bb15a20cab413c287db149cd629cdd36e11184f56925147` | 357 | `0x25d0820` |
| `/usr/bin/fwup` | 17260 | `ed8abede49ac068148421c8b50516e56a570301186add6f22166bbf59579b6b2` | 367 | `0x2611a00` |
| `/usr/bin/monitor_conn_status` | 15428 | `0561ec10117592d059bbc5369dd8ff8a4e3364aaecfc93e6f3b659614e4ee8b1` | 328 | `0x24ff500` |
| `/usr/bin/pcba_wifi_ping.sh` | 1400 | `4f704518bdd794116736638efcf9cccf1757f9804a6c326fa4b0081278d58b79` | 418 | `0x261c670` |
| `/usr/bin/vffs` | 30708 | `aec5c62d95aae5390c89b1193917db3cca80bd2df7fc46fd644f2f8b6b700855` | 343 | `0x25aeec8` |
| `/usr/local/bcmdhd/fw_apsta.bin` | 394867 | `95ab7816294cdb79fc9a1df8a781dce75ecd66171c20979ef85c4a9d25c4ee23` | 470 | `0x28ac9b8` |
| `/usr/local/sbin/kill.sh` | 270 | `faea40b3afc2d952a199e65166f8946e4bfcd85e8ef36f65380b7739496dadf2` | 555 | `0x29d41c0` |
| `/usr/local/sbin/launcher.sh` | 509 | `912bf1957220111430e405324f4c17507c211314213ee0377d188fe229ffd7fb` | 556 | `0x29d44d0` |
| `/usr/share/cgi/cgi` | 30632 | `13ddeca84ba9144139f4f1b1fc96429ea5206a00bc8a5da9209da5d7e7b63cd9` | 703 | `0x2a0d508` |

**关键软链接（启动链，已证）**：`/linuxrc -> bin/busybox`；`/sbin/init -> ../bin/busybox`；`/etc/init.d/S51hibernation -> /usr/local/share/script/ambernation.sh`；`/usr/sbin/ubiattach|ubidetach|ubimkvol|ubirsvol|ubiupdatevol -> ../../bin/busybox`；`/etc/mtab -> ../proc/mounts`；`/etc/resolv.conf -> ../tmp/resolv.conf`。

**明确排除的“同名但非整机升级”文件**：`/usr/local/bcmdhd/fw_apsta.bin`、`mfg_fw_apsta.bin`、`bt.hcd` 是 Broadcom WiFi/蓝牙芯片固件；`/lib/modules/2.6.38.8/updates/.../*.ko` 是内核模块；`/etc/ssl/*`、`/etc/ld.so.cache` 属通用 Buildroot/OpenSSL 配置。

---

## 2｜关键文件字节级内容

### 2.1 启动／挂载／版本文本文件（完整原文 + hexdump）

#### 2.1.1 `/etc/inittab`（833 B，SHA-256 `8d506027...`，inode `0x2bf31c0`）

关键原文：
```text
::sysinit:/etc/init.d/rcS
::respawn:-/bin/sh
::ctrlaltdel:/sbin/reboot
null::shutdown:/usr/bin/killall klogd
```
```text
`/etc/inittab` 内偏移 `+0x1a0..+0x220`（原片文件偏移 `0x2bf3018`，所在 data 节点 `0x2bf2e48`，节点长 833 B）
  01a0  72 73 74 2c 20 77 61 69  74 2c 20 61 6e 64 20 6f  |rst, wait, and o|
  01b0  6e 63 65 0a 23 20 70 72  6f 63 65 73 73 20 20 20  |nce.# process   |
  01c0  3d 3d 20 70 72 6f 67 72  61 6d 20 74 6f 20 72 75  |== program to ru|
  01d0  6e 0a 0a 23 20 53 74 61  72 74 75 70 20 74 68 65  |n..# Startup the|
  01e0  20 73 79 73 74 65 6d 0a  23 20 6e 6f 77 20 72 75  | system.# now ru|
  01f0  6e 20 61 6e 79 20 72 63  20 73 63 72 69 70 74 73  |n any rc scripts|
  0200  0a 3a 3a 73 79 73 69 6e  69 74 3a 2f 65 74 63 2f  |.::sysinit:/etc/|
  0210  69 6e 69 74 2e 64 2f 72  63 53 0a 0a 23 20 50 75  |init.d/rcS..# Pu|
```

#### 2.1.2 `/etc/fstab`（466 B，SHA-256 `1ef15938...`，inode `0x2be3c28`）

```text
# /etc/fstab: static file system information.
#
# <file system> <mount pt>     <type>	<options>         <dump> <pass>
/dev/root       /              ext2	rw,noauto         0      1
proc		/proc	       proc     defaults	  0	 0
devpts		/dev/pts       devpts   defaults,gid=5,mode=620	  0	 0
tmpfs           /dev/shm       tmpfs    mode=0777         0      0
tmpfs           /tmp           tmpfs    defaults          0      0
sysfs		/sys	       sysfs    defaults	  0	 0

```
已证要点：`/dev/root / ext2 rw,noauto` 为模板默认项，**没有 UBIFS/ubi0 挂载项**；真实分区挂载发生在 `/etc/init.d/S50service` 脚本内（vffs/ambafs）。
```text
`/etc/fstab` 内偏移 `+0x0..+0x80`（原片文件偏移 `0x2be3a50`，所在 data 节点 `0x2be3a20`，节点长 466 B）
  0000  23 20 2f 65 74 63 2f 66  73 74 61 62 3a 20 73 74  |# /etc/fstab: st|
  0010  61 74 69 63 20 66 69 6c  65 20 73 79 73 74 65 6d  |atic file system|
  0020  20 69 6e 66 6f 72 6d 61  74 69 6f 6e 2e 0a 23 0a  | information..#.|
  0030  23 20 3c 66 69 6c 65 20  73 79 73 74 65 6d 3e 20  |# <file system> |
  0040  3c 6d 6f 75 6e 74 20 70  74 3e 20 20 20 20 20 3c  |<mount pt>     <|
  0050  74 79 70 65 3e 09 3c 6f  70 74 69 6f 6e 73 3e 20  |type>.<options> |
  0060  20 20 20 20 20 20 20 20  3c 64 75 6d 70 3e 20 3c  |        <dump> <|
  0070  70 61 73 73 3e 0a 2f 64  65 76 2f 72 6f 6f 74 20  |pass>./dev/root |
```

#### 2.1.3 `/etc/br-version`（14 B）、`/etc/TZ`（8 B）、`/etc/hostname`（10 B）、`/etc/issue`（21 B）

```text
/etc/br-version : b'2011.11-svn58\n'
/etc/TZ         : b'MST7MDT\n'
/etc/hostname   : b'buildroot\n'
/etc/issue      : b'Welcome to Buildroot\n'
```
型号/版本判读：`/etc/br-version` 内容仅 `2011.11-svn58`（Buildroot 版本标记），**UBIFS 内不存在 `A7LS`/`J501` 型号文件**；“A7LS”仅以 OTA 升级包文件名形式出现在 `/usr/bin/fwup`、`/usr/share/cgi/cgi`、`/usr/bin/cec_wifi_ipc` 的字符串中。
```text
`/etc/br-version` 内偏移 `+0x0..+0xe`（原片文件偏移 `0x2bf6a70`，所在 data 节点 `0x2bf6a40`，节点长 14 B）
  0000  32 30 31 31 2e 31 31 2d  73 76 6e 35 38 0a        |2011.11-svn58.|
```
```text
`/etc/TZ` 内偏移 `+0x0..+0x8`（原片文件偏移 `0x2be9630`，所在 data 节点 `0x2be9600`，节点长 8 B）
  0000  4d 53 54 37 4d 44 54 0a                           |MST7MDT.|
```

#### 2.1.4 `/etc/init.d/rcS`（408 B）与 `/etc/init.d/S00bsp`（259 B）

`rcS`（inode `0x2be43d0`）的核心循环：`for i in /etc/init.d/S??* ;do ... $i start ;; done` —— 按字典序拉起 `S00bsp, S10mdev, S20urandom, S40network, S50service, S51hibernation(符号链接), S52wifi, S60postservice`。
`S00bsp`（inode `0x2be3f50`）关键原文：`mount -t tmpfs none /dev`、`mkdir -p /dev/pts /dev/shm`、`mount -a`、`mkdir -p /tmp/lib /tmp/run /tmp/disk /tmp/log`、`hostname -F /etc/hostname`、`ln -sf /dev/urandom /dev/random`。

#### 2.1.5 `/etc/init.d/S50service`（2,155 B，inode `0x2be4d50`）——分区挂载核心

完整原文中关键段落：
```sh
mkdir -p /tmp/fuse /tmp/fuse_a /tmp/fuse_d /tmp/fuse_z /tmp/live /tmp/mjpeg /tmp/wifi
AMBA_VFS="vffs"
if [ "${AMBA_VFS}" == "vffs" ]; then
    if [ -x /usr/bin/vffs ]; then
        if [ -e /dev/mmcblk0p12 ]; then
            vffs /tmp/fuse_a -l 'm' -o big_writes -s
        else
            vffs /tmp/fuse_a -l 'a' -o big_writes -s
        fi
        vffs /tmp/fuse_d -l 'd' -C 1 -o big_writes -s
        vffs /tmp/fuse_z -l 'z' -s
    fi
elif [ "${AMBA_VFS}" == "ambafs" ]; then ... mount -t ambafs a:/d:/z: ... fi

#mount -o sync -t ubifs ubi0:pref /pref
touch /tmp/fuse_a/.exist
if [ -e /tmp/fuse_a/.exist ]; then
    mkdir -p /tmp/fuse_a/pref
    mount --bind /tmp/fuse_a/pref /pref
    rm -f /tmp/fuse_a/.exist
else ... mount --bind /tmp/pref /pref; fi
```
**已证**：真正的用户可见盘符是 `vffs`/`ambafs` 的 `/tmp/fuse_a`、`/tmp/fuse_d`、`/tmp/fuse_z`；`ubi0:pref` 挂载行是**注释掉的**，`/pref` 改为 bind mount。这与 T3 §2.7(d) 的“卷 1 运行时挂载关系仅属推测”一致，此处给出直接脚本证据。
```text
`/etc/init.d/S50service` 内偏移 `+0x2d0..+0x390`（原片文件偏移 `0x2be47b0`，所在 data 节点 `0x2be44b0`，节点长 2155 B）
  02d0  61 66 73 20 7a 3a 20 2f  74 6d 70 2f 66 75 73 65  |afs z: /tmp/fuse|
  02e0  5f 7a 0a 66 69 0a 0a 23  6d 6f 75 6e 74 20 2d 6f  |_z.fi..#mount -o|
  02f0  20 73 79 6e 63 20 2d 74  20 75 62 69 66 73 20 75  | sync -t ubifs u|
  0300  62 69 30 3a 70 72 65 66  20 2f 70 72 65 66 0a 74  |bi0:pref /pref.t|
  0310  6f 75 63 68 20 2f 74 6d  70 2f 66 75 73 65 5f 61  |ouch /tmp/fuse_a|
  0320  2f 2e 65 78 69 73 74 0a  69 66 20 5b 20 2d 65 20  |/.exist.if [ -e |
  0330  2f 74 6d 70 2f 66 75 73  65 5f 61 2f 2e 65 78 69  |/tmp/fuse_a/.exi|
  0340  73 74 20 5d 3b 20 74 68  65 6e 0a 09 6d 6b 64 69  |st ]; then..mkdi|
  0350  72 20 2d 70 20 2f 74 6d  70 2f 66 75 73 65 5f 61  |r -p /tmp/fuse_a|
  0360  2f 70 72 65 66 0a 09 6d  6f 75 6e 74 20 2d 2d 62  |/pref..mount --b|
  0370  69 6e 64 20 2f 74 6d 70  2f 66 75 73 65 5f 61 2f  |ind /tmp/fuse_a/|
  0380  70 72 65 66 20 2f 70 72  65 66 0a 09 72 6d 20 2d  |pref /pref..rm -|
```

#### 2.1.6 `/etc/init.d/S60postservice`（631 B，inode `0x2be50e0`）——启动 `cec_wifi_ipc` 与 `boot_done`

```sh
network_message_daemon
/usr/local/share/script/web.sh
echo "========== S60 script ================"
cec_wifi_ipc &
/usr/bin/wivideo &
/usr/bin/AmbaOnDemandRTSPServer --en_audio --en_rtcp &
boot_done
```
已证：`cec_wifi_ipc`（§2.3 的 `fwup` 触发者）由 S60 启动脚本拉起；`boot_done` 被注释为 `##send AMSG_CMD_BOSS_BOOTED` 之后调用。**未证**：`cec_wifi_ipc` 收到的具体升级消息是否来自实机按键/网络。

#### 2.1.7 `/etc/cherokee.conf`（2,636 B）与 `/usr/local/sbin/launcher.sh`（509 B）

`cherokee.conf` 关键行（已证）：`vserver!1!rule!4!match!directory = /CGI/`、`vserver!1!rule!4!document_root = /usr/share/cgi`、`vserver!1!rule!4!handler!script_alias = /usr/share/cgi/cgi`、`vserver!1!rule!4!handler = cgi`；另有注释掉的 `#... = /etc/firmware/cgi/cgi`。即 Web 升级 CGI 入口经 `/CGI/` 指向 `/usr/share/cgi/cgi`。
`launcher.sh` 关键行：`/usr/local/sbin/kill.sh $1; rm -f /var/run/$1.pid; /usr/bin/$1 wlan0 &`。

### 2.2 关键升级程序 `/usr/bin/fwup`（17,260 B，ELF32/ARM，ET_EXEC）

inode `0x2611a00`（ino 367），SHA-256 `ed8abede49ac068148421c8b50516e56a570301186add6f22166bbf59579b6b2`；内容首字节原片偏移 `0x260d5d0`。证据副本 `extracted/usr/bin/fwup`。

#### 2.2.1 ELF 头逐字段（52 B，已证）

```text
`/usr/bin/fwup` 内偏移 `+0x0..+0x40`（原片文件偏移 `0x260d5d0`，所在 data 节点 `0x260d5a0`，节点长 4096 B）
  0000  7f 45 4c 46 01 01 01 00  00 00 00 00 00 00 00 00  |.ELF............|
  0010  02 00 28 00 01 00 00 00  9c 8c 00 00 34 00 00 00  |..(.........4...|
  0020  34 3f 00 00 02 02 00 05  34 00 20 00 08 00 28 00  |4?......4. ...(.|
  0030  1b 00 1a 00 01 00 00 70  f0 3b 00 00 f0 bb 00 00  |.......p.;......|
```

| 字段 | 原值 | 说明 |
|---|---|---|
| `e_ident[0..15]` | `7f 45 4c 46 01 01 01 00 00...00` | ELF32、LSB、EV_CURRENT、SYSV ABI、ABI ver 0 |
| `e_type` | `0x0002` (`ET_EXEC`) | 可执行程序 |
| `e_machine` | `0x0028` (40, `EM_ARM`) | ARM |
| `e_version` | `0x00000001` | EV_CURRENT |
| `e_entry` | `0x00008c9c` (35996) | Thumb/ARM 入口；文件偏移 `0x8c9c-0x8000=0xc9c` |
| `e_phoff` | `0x00000034` (52) | 程序头表文件偏移 |
| `e_shoff` | `0x00003f34` (16180) | 节头表文件偏移 |
| `e_flags` | `0x05000202` (83886594) | EABI ver5 (`0x05000000`) + `EF_ARM_HASENTRY`(0x200) + `EF_ARM_ABI_FLOAT_SOFT`(0x2) |
| `e_ehsize` | `0x0034` (52) | ELF 头长 |
| `e_phentsize` / `e_phnum` | `0x0020` (32) / `8` | 8 个程序头 |
| `e_shentsize` / `e_shnum` / `e_shstrndx` | `0x0028` (40) / `27` / `26` | 27 个节，`.shstrtab` 为 26 |

#### 2.2.2 程序头表（8 项，已证）

| # | `p_type` | `p_offset` | `p_vaddr`=`p_paddr` | `p_filesz` | `p_memsz` | flags | align |
|---:|---|---:|---:|---:|---:|---:|---:|
| 0 | `PT_ARM_EXIDX` | `0x3bf0` | `0xbc10` | 104 | 104 | 4 | 0x4 |
| 1 | `PT_PHDR` | `0x34` | `0x8034` | 256 | 256 | 5 | 0x4 |
| 2 | `PT_INTERP` | `0x134` | `0x8134` | 19 | 19 | 4 | 0x1 |
| 3 | `PT_LOAD` | `0x0` | `0x8000` | 15452 | 15452 | 5 | 0x8000 |
| 4 | `PT_LOAD` | `0x3c5c` | `0x13c5c` | 452 | 604 | 6 | 0x8000 |
| 5 | `PT_DYNAMIC` | `0x3c68` | `0x13c68` | 272 | 272 | 6 | 0x4 |
| 6 | `PT_NOTE` | `0x148` | `0x8148` | 32 | 32 | 4 | 0x4 |
| 7 | `PT_GNU_STACK` | `0x0` | `0x0` | 0 | 0 | 6 | 0x10 |

段 3 (`PT_LOAD`, RX) 的 `p_vaddr - p_offset = 0x8000 - 0 = 0x8000`；段 4 (`PT_LOAD`, RW) 的 `p_vaddr - p_offset = 0x13c5c - 0x3c5c = 0x10000`（第二 64 KiB 对齐页，`.dynamic/.got/.data/.bss`）。文件内代码与 `.rodata` 字符串引用按主段 **`VA = 文件偏移 + 0x8000`** 换算，已在 `.rodata` 字面池逐项核实（见 §2.2.5）；`.got` 中的运行期指针落在 `0x13d78..0x13e18`，不能按 `+0x8000` 反推文件偏移。`PT_INTERP` 为 `/lib/ld-linux.so.3`。

#### 2.2.3 节表（27 项，已证）

| # | 名称 | 类型 | `sh_addr` | `sh_offset` | `sh_size` | flags |
|---:|---|---|---:|---:|---:|---:|
| 0 | `` | `SHT_NULL` | `0x0` | `0x0` | `0x0` | `0x0` |
| 1 | `.interp` | `SHT_PROGBITS` | `0x8134` | `0x134` | `0x13` | `0x2` |
| 2 | `.note.ABI-tag` | `SHT_NOTE` | `0x8148` | `0x148` | `0x20` | `0x2` |
| 3 | `.hash` | `SHT_HASH` | `0x8168` | `0x168` | `0x168` | `0x2` |
| 4 | `.dynsym` | `SHT_DYNSYM` | `0x82d0` | `0x2d0` | `0x330` | `0x2` |
| 5 | `.dynstr` | `SHT_STRTAB` | `0x8600` | `0x600` | `0x236` | `0x2` |
| 6 | `.gnu.version` | `SHT_GNU_versym` | `0x8836` | `0x836` | `0x66` | `0x2` |
| 7 | `.gnu.version_r` | `SHT_GNU_verneed` | `0x889c` | `0x89c` | `0x60` | `0x2` |
| 8 | `.rel.dyn` | `SHT_REL` | `0x88fc` | `0x8fc` | `0x8` | `0x2` |
| 9 | `.rel.plt` | `SHT_REL` | `0x8904` | `0x904` | `0x120` | `0x2` |
| 10 | `.init` | `SHT_PROGBITS` | `0x8a24` | `0xa24` | `0xc` | `0x6` |
| 11 | `.plt` | `SHT_PROGBITS` | `0x8a30` | `0xa30` | `0x1c4` | `0x6` |
| 12 | `.text` | `SHT_PROGBITS` | `0x8bf4` | `0xbf4` | `0x2738` | `0x6` |
| 13 | `.fini` | `SHT_PROGBITS` | `0xb32c` | `0x332c` | `0x8` | `0x6` |
| 14 | `.rodata` | `SHT_PROGBITS` | `0xb334` | `0x3334` | `0x87e` | `0x2` |
| 15 | `.ARM.extab` | `SHT_PROGBITS` | `0xbbb4` | `0x3bb4` | `0x3c` | `0x2` |
| 16 | `.ARM.exidx` | `SHT_ARM_EXIDX` | `0xbbf0` | `0x3bf0` | `0x68` | `0x82` |
| 17 | `.eh_frame` | `SHT_PROGBITS` | `0xbc58` | `0x3c58` | `0x4` | `0x2` |
| 18 | `.init_array` | `SHT_INIT_ARRAY` | `0x13c5c` | `0x3c5c` | `0x4` | `0x3` |
| 19 | `.fini_array` | `SHT_FINI_ARRAY` | `0x13c60` | `0x3c60` | `0x4` | `0x3` |
| 20 | `.jcr` | `SHT_PROGBITS` | `0x13c64` | `0x3c64` | `0x4` | `0x3` |
| 21 | `.dynamic` | `SHT_DYNAMIC` | `0x13c68` | `0x3c68` | `0x110` | `0x3` |
| 22 | `.got` | `SHT_PROGBITS` | `0x13d78` | `0x3d78` | `0xa0` | `0x3` |
| 23 | `.data` | `SHT_PROGBITS` | `0x13e18` | `0x3e18` | `0x8` | `0x3` |
| 24 | `.bss` | `SHT_NOBITS` | `0x13e20` | `0x3e20` | `0x98` | `0x3` |
| 25 | `.ARM.attributes` | `SHT_ARM_ATTRIBUTES` | `0x0` | `0x3e20` | `0x2c` | `0x0` |
| 26 | `.shstrtab` | `SHT_STRTAB` | `0x0` | `0x3e4c` | `0xe5` | `0x0` |

入口 `0x8c9c` 落在 `.text` (`0x8bf4..0xb32c`)；所有 OTA 命令字符串落在 `.rodata` (`0xb334..0xbbb2`)，即文件偏移 `0x3334..0x3bb2`。

#### 2.2.4 动态段与动态符号表（51 项）

`DT_NEEDED` 6 项（`.dynstr` 索引 1/149/175/188/245/305）：libc / libpthread / libnsl / libresolv / libgcc_s / ld-linux；`DT_INIT=0x8a24`、`DT_FINI=0xb32c`、`DT_SYMTAB=0x82d0`、`DT_STRTAB=0x8600`、`DT_STRSZ=566`、`DT_SYMENT=16`、`DT_PLTGOT=0x13dd8`、`DT_JMPREL=0x8904`、`DT_PLTRELSZ=288`。

**与升级／firmware／OTA／bst／nand 名称相关的动态符号：0 项**（已证）。文件被 strip 掉本地符号，全部 51 项 `.dynsym` 仅是 libc/NPTL 导入与 `_init/_fini/__bss_start/_edata/_end` 边界符号。与升级行为直接相关的导入符号及其 PLT 地址为：

| 符号 | PLT VA | 在 `fwup` 中的用途（已证调用点） |
|---|---:|---|
| `system` | `0x8b04` | 执行 `wget`、`sync`、`ls`、`rm -rf`、`tar -zxvf`、`rm -f` 命令串 |
| `sprintf` | `0x8b88` | 拼接 `wget http://%s/FWUpgrade/%s%s_OTA_A7LS-Firmware.bin.tar.gz ...` 等 |
| `snprintf` | `0x8b40` | 状态/进度串格式化 |
| `printf` / `puts` | `0x8a5c` / `0x8ae0` | 打印 `cmd: %s\n`、`FW BIN DL progress ...` 等 |
| `fopen64` / `fread` / `fseek` / `ftell` / `fclose` | `0x8ba0` / `0x8ab0` / `0x8bb8` / `0x8a80` / `0x8b70` | 读 `/tmp/fuse_d/fwver.txt`（`<GZIPSIZE>`/`<BINSIZE>`）与 OTA 包大小校验 |
| `__xstat64` | `0x8bc4` | 检查 `/tmp/fuse_d/OTA_A7LS-Firmware.bin(.tar.gz)` 存在/大小 |
| `pthread_create` / `pthread_join` | `0x8abc` / `0x8b7c` | `pthFwUpgrade...` 升级线程 |
| `us_connect` / `us_disconnect` | `0x8ad4` / `0x8b28` | 连接 `/tmp/wifi/ipc.sock` 与 MR（`cec_wifi_ipc`）通信 |
| `mkfifo` / `open64` / `write` / `unlink` | `0x8bb0` / `0x8ac8` / `0x8b64` / `0x8a8c` | `/tmp/pipe/pipe%03d` 管道发送 `send_fwup_status_to_itron` |
| `gethostbyname` | `0x8bac` | 解析 `vipfwus.wivideo.net` / 备用 `121.197.0.87` |

#### 2.2.5 `.rodata` 完整 OTA 命令串表（含原片偏移，已证）

| 文件内偏移 | 原片偏移 | VA (`+0x8000`) | 原文 |
|---:|---:|---:|---|
| `0x3338` | `0x2610998` | `0x0b338` | `send_fwup_status_to_itron` |
| `0x3352` | `0x26109b2` | `0x0b352` | `mkdir -p /tmp/pipe` |
| `0x3365` | `0x26109c5` | `0x0b365` | `/tmp/pipe/pipe%03d` |
| `0x3393` | `0x26109f3` | `0x0b393` | `!! Open Pipe:%s failed!` |
| `0x33de` | `0x2610a3e` | `0x0b3de` | `rm -f %s` |
| `0x33e7` | `0x2610a47` | `0x0b3e7` | `/tmp/fuse_d/fwver.txt` |
| `0x3408` | `0x2610a68` | `0x0b408` | `/tmp/wifi/ipc.sock` |
| `0x341b` | `0x2610a7b` | `0x0b41b` | `connect to MR failed` |
| `0x3453` | `0x2610ab3` | `0x0b453` | `write to MR failed` |
| `0x34ed` | `0x2610b4d` | `0x0b4ed` | `vipfwus.wivideo.net` |
| `0x3501` | `0x2610b61` | `0x0b501` | `gethostbyname() returned NULL` |
| `0x351f` | `0x2610b7f` | `0x0b51f` | `gethostbyname() succeeded` |
| `0x3587` | `0x2610be7` | `0x0b587` | `%d.%d.%d.%d` |
| `0x3593` | `0x2610bf3` | `0x0b593` | `fwver.txt open fail` |
| `0x35c7` | `0x2610c27` | `0x0b5c7` | `<GZIPSIZE>` |
| `0x35d2` | `0x2610c32` | `0x0b5d2` | `</GZIPSIZE>` |
| `0x35de` | `0x2610c3e` | `0x0b5de` | `<BINSIZE>` |
| `0x35e8` | `0x2610c48` | `0x0b5e8` | `</BINSIZE>` |
| `0x35f3` | `0x2610c53` | `0x0b5f3` | `rb` |
| `0x35f6` | `0x2610c56` | `0x0b5f6` | `OTA_A7LS-Firmware.bin.tar.gz fopen fail` |
| `0x361e` | `0x2610c7e` | `0x0b61e` | `ls /tmp/fuse_d/ -l` |
| `0x3631` | `0x2610c91` | `0x0b631` | `OTA_A7LS-Firmware.bin fopen fail` |
| `0x3652` | `0x2610cb2` | `0x0b652` | `sync` |
| `0x3657` | `0x2610cb7` | `0x0b657` | `fwver.txt download` |
| `0x366a` | `0x2610cca` | `0x0b66a` | `fw.bin download` |
| `0x367a` | `0x2610cda` | `0x0b67a` | `wget http://%s/FWUpgrade/%s%s_fwver.txt -O /tmp/fuse_d/fwver.txt &` |
| `0x36c6` | `0x2610d26` | `0x0b6c6` | `gethostbyname() fail` |
| `0x36db` | `0x2610d3b` | `0x0b6db` | `121.197.0.87` |
| `0x373e` | `0x2610d9e` | `0x0b73e` | `FWUP Version TXT OK` |
| `0x3760` | `0x2610dc0` | `0x0b760` | `killall wget` |
| `0x376d` | `0x2610dcd` | `0x0b76d` | `FWUP Version TXT NG` |
| `0x37bd` | `0x2610e1d` | `0x0b7bd` | `Firware bin download SIZE NG` |
| `0x37da` | `0x2610e3a` | `0x0b7da` | `wget http://%s/FWUpgrade/%s%s_OTA_A7LS-Firmware.bin.tar.gz -O /tmp/fuse_d/OTA_A7LS-Firmware.bin.tar.gz &` |
| `0x385b` | `0x2610ebb` | `0x0b85b` | `FW BIN DL progress stop over 30 seconds` |
| `0x3883` | `0x2610ee3` | `0x0b883` | `Firware bin download complete and start extract` |
| `0x38b3` | `0x2610f13` | `0x0b8b3` | `!! FW file is not exist` |
| `0x38f0` | `0x2610f50` | `0x0b8f0` | `!! FW gZ file size incorrect` |
| `0x390d` | `0x2610f6d` | `0x0b90d` | `rm -rf /tmp/fuse_d/OTA_A7LS-Firmware.bin.tar.gz /tmp/fuse_d/fwver.txt /tmp/fuse_a/fwver.txt` |
| `0x3969` | `0x2610fc9` | `0x0b969` | `tar -zxvf /tmp/fuse_d/OTA_A7LS-Firmware.bin.tar.gz -C /tmp/fuse_d` |
| `0x39ab` | `0x261100b` | `0x0b9ab` | `Before tar` |
| `0x39b6` | `0x2611016` | `0x0b9b6` | `After tar` |
| `0x39c0` | `0x2611020` | `0x0b9c0` | `error` |
| `0x39c6` | `0x2611026` | `0x0b9c6` | `!! FW compress failed` |
| `0x39dc` | `0x261103c` | `0x0b9dc` | `Go to Extract complete status ~` |
| `0x39fc` | `0x261105c` | `0x0b9fc` | `Enter Extracting check` |
| `0x3aa5` | `0x2611105` | `0x0baa5` | `!!!! extractsize=%llu` |
| `0x3abb` | `0x261111b` | `0x0babb` | `!!!! FwExtractBinSize=%llu` |
| `0x3ad6` | `0x2611136` | `0x0bad6` | `OTA_A7LS-Firmware.bin.tar.gz extract OK` |
| `0x3afe` | `0x261115e` | `0x0bafe` | `rm -f /tmp/fuse_d/OTA_A7LS-Firmware.bin.tar.gz` |
| `0x3b2d` | `0x261118d` | `0x0bb2d` | `Enter Extract complete check` |
| `0x3b4a` | `0x26111aa` | `0x0bb4a` | `!!OTA_A7LS-Firmware.bin size incorrect` |
| `0x3b71` | `0x26111d1` | `0x0bb71` | `rm -f /tmp/fuse_d/OTA_A7LS-Firmware.bin` |
| `0x3b99` | `0x26111f9` | `0x0bb99` | `Finish FW_Upgrade thread` |

#### 2.2.6 关键原字节 hexdump 与 ARM 指令引用（已证）

```text
`/usr/bin/fwup` 内偏移 `+0x367a..+0x36b7`（原片文件偏移 `0x2610cda`，所在 data 节点 `0x2610630`，节点长 4096 B）
  367a  77 67 65 74 20 68 74 74  70 3a 2f 2f 25 73 2f 46  |wget http://%s/F|
  368a  57 55 70 67 72 61 64 65  2f 25 73 25 73 5f 66 77  |WUpgrade/%s%s_fw|
  369a  76 65 72 2e 74 78 74 20  2d 4f 20 2f 74 6d 70 2f  |ver.txt -O /tmp/|
  36aa  66 75 73 65 5f 64 2f 66  77 76 65 72 2e           |fuse_d/fwver.|
```
```text
`/usr/bin/fwup` 内偏移 `+0x37da..+0x385a`（原片文件偏移 `0x2610e3a`，所在 data 节点 `0x2610630`，节点长 4096 B）
  37da  77 67 65 74 20 68 74 74  70 3a 2f 2f 25 73 2f 46  |wget http://%s/F|
  37ea  57 55 70 67 72 61 64 65  2f 25 73 25 73 5f 4f 54  |WUpgrade/%s%s_OT|
  37fa  41 5f 41 37 4c 53 2d 46  69 72 6d 77 61 72 65 2e  |A_A7LS-Firmware.|
  380a  62 69 6e 2e 74 61 72 2e  67 7a 20 2d 4f 20 2f 74  |bin.tar.gz -O /t|
  381a  6d 70 2f 66 75 73 65 5f  64 2f 4f 54 41 5f 41 37  |mp/fuse_d/OTA_A7|
  382a  4c 53 2d 46 69 72 6d 77  61 72 65 2e 62 69 6e 2e  |LS-Firmware.bin.|
  383a  74 61 72 2e 67 7a 20 26  00 0a 25 64 25 25 0a 00  |tar.gz &..%d%%..|
  384a  64 6c 70 65 72 63 65 6e  74 63 6e 74 3a 25 64 0a  |dlpercentcnt:%d.|
```
```text
`/usr/bin/fwup` 内偏移 `+0x3969..+0x39aa`（原片文件偏移 `0x2610fc9`，所在 data 节点 `0x2610630`，节点长 4096 B）
  3969  74 61 72 20 2d 7a 78 76  66 20 2f 74 6d 70 2f 66  |tar -zxvf /tmp/f|
  3979  75 73 65 5f 64 2f 4f 54  41 5f 41 37 4c 53 2d 46  |use_d/OTA_A7LS-F|
  3989  69 72 6d 77 61 72 65 2e  62 69 6e 2e 74 61 72 2e  |irmware.bin.tar.|
  3999  67 7a 20 2d 43 20 2f 74  6d 70 2f 66 75 73 65 5f  |gz -C /tmp/fuse_|
  39a9  64                                                |d|
```
```text
`/usr/bin/fwup` 内偏移 `+0x3ad6..+0x3ba8`（原片文件偏移 `0x2611136`，所在 data 节点 `0x2610630`，节点长 4096 B）
  3ad6  4f 54 41 5f 41 37 4c 53  2d 46 69 72 6d 77 61 72  |OTA_A7LS-Firmwar|
  3ae6  65 2e 62 69 6e 2e 74 61  72 2e 67 7a 20 65 78 74  |e.bin.tar.gz ext|
  3af6  72 61 63 74 20 4f 4b 00  72 6d 20 2d 66 20 2f 74  |ract OK.rm -f /t|
  3b06  6d 70 2f 66 75 73 65 5f  64 2f 4f 54 41 5f 41 37  |mp/fuse_d/OTA_A7|
  3b16  4c 53 2d 46 69 72 6d 77  61 72 65 2e 62 69 6e 2e  |LS-Firmware.bin.|
  3b26  74 61 72 2e 67 7a 00 45  6e 74 65 72 20 45 78 74  |tar.gz.Enter Ext|
  3b36  72 61 63 74 20 63 6f 6d  70 6c 65 74 65 20 63 68  |ract complete ch|
  3b46  65 63 6b 00 21 21 4f 54  41 5f 41 37 4c 53 2d 46  |eck.!!OTA_A7LS-F|
  3b56  69 72 6d 77 61 72 65 2e  62 69 6e 20 73 69 7a 65  |irmware.bin size|
  3b66  20 69 6e 63 6f 72 72 65  63 74 00 72 6d 20 2d 66  | incorrect.rm -f|
  3b76  20 2f 74 6d 70 2f 66 75  73 65 5f 64 2f 4f 54 41  | /tmp/fuse_d/OTA|
  3b86  5f 41 37 4c 53 2d 46 69  72 6d 77 61 72 65 2e 62  |_A7LS-Firmware.b|
  3b96  69 6e 00 46 69 6e 69 73  68 20 46 57 5f 55 70 67  |in.Finish FW_Upg|
  3ba6  72 61                                             |ra|
```

Capstone ARM32 静态解码的三处关键 `system@plt(0x8b04)` 调用（已证字面池→VA→指令闭合）：

```text
file 0x19b4: e59f13d4 ldr r1,[pc,#0x3d4] ; 池 0x1d90=0x0b7da = "wget http://%s/FWUpgrade/%s%s_OTA_A7LS-Firmware.bin.tar.gz -O /tmp/fuse_d/OTA_A7LS-Firmware.bin.tar.gz &"
file 0x19c0: ebffff70 bl #0x8b88 (sprintf)  -> sp+0x98
file 0x19c8: e59f0398 ldr r0,[pc,#0x398] ; 池 0x1d68=0x0b6bd = "cmd: %s\n"
file 0x19cc: ebffff22 bl #0x8a5c (printf)
file 0x19d4: ebffff4a bl #0x8b04 (system)  ; 执行 wget 下载 OTA 包

file 0x1b40: e59f0278 ldr r0,[pc,#0x278] ; 池 0x1dc0=0x0b90d = "rm -rf /tmp/fuse_d/OTA_A7LS-Firmware.bin.tar.gz /tmp/fuse_d/fwver.txt /tmp/fuse_a/fwver.txt"
file 0x1b44: ebfffbee bl #0x8b04 (system)
file 0x1b50: e59f126c ldr r1,[pc,#0x26c] ; 池 0x1dc4=0x0b969 = "tar -zxvf /tmp/fuse_d/OTA_A7LS-Firmware.bin.tar.gz -C /tmp/fuse_d"
file 0x1b58: ebfffbd1 bl #0x8aa4 (strcpy) ; 池 0x1dc8 = "Before tar"
file 0x1b7c: ebfffbe0 bl #0x8b04 (system) ; 执行 tar 解包

file 0x1cf8: e59f00fc ldr r0,[pc,#0xfc] ; 池 0x1dfc=0x0bad6 = "OTA_A7LS-Firmware.bin.tar.gz extract OK"
file 0x1d00: e59f00f8 ldr r0,[pc,#0xf8] ; 池 0x1e00=0x0bafe = "rm -f /tmp/fuse_d/OTA_A7LS-Firmware.bin.tar.gz"
file 0x1d04: ebfffb7e bl #0x8b04 (system)
file 0x1d10/0x1d18/0x1d20: "!!OTA_A7LS-Firmware.bin size incorrect" -> rm -f 两个路径 -> system
```

**已证的流程顺序（静态字面与调用）**：① `fopen64("/tmp/fuse_d/fwver.txt")` 读 `<GZIPSIZE>`/`<BINSIZE>`；② `wget .../FWUpgrade/%s%s_fwver.txt -O /tmp/fuse_d/fwver.txt`；③ 版本/大小检查通过后 `wget .../%s%s_OTA_A7LS-Firmware.bin.tar.gz -O /tmp/fuse_d/OTA_A7LS-Firmware.bin.tar.gz`；④ `sync` / 大小校验 / `tar -zxvf ... -C /tmp/fuse_d`；⑤ 解包后按 `<BINSIZE>` 检查 `OTA_A7LS-Firmware.bin` 大小并删除 `.tar.gz`；⑥ 经 `/tmp/pipe/pipe%03d` 与 `/tmp/wifi/ipc.sock` 向 itron/MR 发送状态。**未证**：下载/解包完成后哪条指令触发 reboot 或把 `OTA_A7LS-Firmware.bin` 交给 Bootloader 烧录。

### 2.3 触发者 `/usr/bin/cec_wifi_ipc`（72,556 B，ELF32/ARM，ET_EXEC）

inode `0x24edee0`，SHA-256 `822463ce368c144ab3a06884a66696ca5b271882c8976a1257109b66f7ec39df`；入口 `0x9bd8`（文件 `0x1bd8`）；`PT_LOAD` 主段 `p_vaddr=0x8000, p_offset=0`；证据副本 `extracted/usr/bin/cec_wifi_ipc`。

关键字符串（文件内偏移 / 原片偏移）：`0xdf47/0x24eaf07` `"MR: call handler_fwup_request"`；`0xe060/0x24eaf80` `"i_linux_itron_cmd"`；`0xe844/0x24eab24` `"MR: Start FW Upgrade Version Check process"`；`0xe86f/0x24eab4f` `"fwup %d %s %s &"`；`0xe87f/0x24eab5f` `"MR: Start FW Upgrade Download Bin process"`；`0xe8d3/0x24eabb3` `"killall fwup wget tar"`；`0xe8e9/0x24eabc9` `"rm -f /tmp/fuse_d/fwver.txt /tmp/fuse_d/A7LS-Firmware.bin.tar.gz /tmp/fuse_d/A7LS-Firmware.bin"`；`0xec59/0x24eaf39` `"MR: ITRON_SETUP_FWUPGRADE"`。
```text
`/usr/bin/cec_wifi_ipc` 内偏移 `+0xe844..+0xe8e8`（原片文件偏移 `0x24eab24`，所在 data 节点 `0x24ea2b0`，节点长 4096 B）
  e844  4d 52 3a 20 53 74 61 72  74 20 46 57 20 55 70 67  |MR: Start FW Upg|
  e854  72 61 64 65 20 56 65 72  73 69 6f 6e 20 43 68 65  |rade Version Che|
  e864  63 6b 20 70 72 6f 63 65  73 73 00 66 77 75 70 20  |ck process.fwup |
  e874  25 64 20 25 73 20 25 73  20 26 00 4d 52 3a 20 53  |%d %s %s &.MR: S|
  e884  74 61 72 74 20 46 57 20  55 70 67 72 61 64 65 20  |tart FW Upgrade |
  e894  44 6f 77 6e 6c 6f 61 64  20 42 69 6e 20 70 72 6f  |Download Bin pro|
  e8a4  63 65 73 73 00 4d 52 3a  20 53 74 6f 70 74 20 46  |cess.MR: Stopt F|
  e8b4  57 20 55 70 67 72 61 64  65 20 44 6f 77 6e 6c 6f  |W Upgrade Downlo|
  e8c4  61 64 20 42 69 6e 20 70  72 6f 63 65 73 73 00 6b  |ad Bin process.k|
  e8d4  69 6c 6c 61 6c 6c 20 66  77 75 70 20 77 67 65 74  |illall fwup wget|
  e8e4  20 74 61 72                                       | tar|
```

Capstone ARM32 解码：`fwup` 启动函数入口 `file 0x4bf0`（VA `0xcbf0`）：
```text
0x4bf0: e92d4003 push {r0,r1,lr}
0x4bf4: e1a04000 mov r4,r0
0x4bf8: e24dd20c sub sp,sp,#0x20c
0x4bfc: e59f0098 ldr r0,[pc,#0x98] ; 池 0x4c9c = "op_fwup_process %d \n"
0x4c04: ebffff6a bl #0x95b4 (printf)
0x4c0c: e3550001 cmp r5,#1 ; [r4+0x10] 操作码
0x4c10: 059f0088 ldreq r0,[pc,#0x88] ; "MR: Start FW Upgrade Version Check process"
0x4c18: e3550002 cmp r5,#2 ; ==2 进入下载分支
0x4c20: e59f007c ldr r0,[pc,#0x7c] ; "MR: Start FW Upgrade Download Bin process"
0x4c24: ebffffc8 bl #0x974c (puts)
0x4c30: e59f1070 ldr r1,[pc,#0x70] ; 池 0x4ca8 = 0x1686f = "fwup %d %s %s &"
0x4c34: e1a02005 mov r2,r5 ; op
0x4c38: e2843028 add r3,r4,#0x28 ; 参数2
0x4c3c: e28d0008 add r0,sp,#8 ; 命令缓冲
0x4c28: e2843028 add r3,r4,#0x28 ; 参数2；0x4c2c: e58d3000 str r3,[sp]
0x4c3c: e28d0008 add r0,sp,#8 ; 命令缓冲；0x4c38: e2843014 add r3,r4,#0x14 ; 参数1
0x4c40: ebfff339 bl #0x992c (sprintf)
0x4c44: e59f0060 ldr r0,[pc,#0x60] ; "MR: run %s\n" -> printf
0x4c50: e28d0008 add r0,sp,#8
0x4c54: ea00000c b #0xcc8c -> 0x4c8c: ebfffaba bl #0x977c (system) ; 后台启动 fwup
0x4c58..0x4c88: op==3 -> "killall fwup wget tar" + "rm -f ... A7LS-Firmware.bin..." -> system
```
已证：这是 UBIFS 层内唯一直接把 `"fwup"` 作为命令拉起的静态调用链；操作码来自 IPC 上下文 `[r4+0x10]`，其发送方与实机触发条件**未证**。

### 2.4 Web 上传入口 `/usr/share/cgi/cgi`（30,632 B，ELF32/ARM，ET_EXEC）

inode `0x2a0d508`，SHA-256 `13ddeca84ba9144139f4f1b1fc96429ea5206a00bc8a5da9209da5d7e7b63cd9`；入口 `0x958c`（文件 `0x158c`）；`PT_LOAD` 主段 `p_vaddr=0x8000`；证据副本 `extracted/usr/share/cgi/cgi`。

字符串 `0x5519` `"CGI_FirmwareUpdate"`、`0x5527` `"...itron..."`、`0x606e/0x2a0bc8e` `"/tmp/fuse_d/OTA_A7LS-Firmware.bin.tar.gz"`、`0x6097` `"CGI: %s():%d, dst path:%s \n"`、`0x0e462` `"w"`。
```text
file 0x2a28/0x2a2c: "CGI: %s():%d, invalid session key \n", "CGI_FirmwareUpdate" (会话密钥校验)
file 0x2a38: e59f626c ldr r6,[pc,#0x26c] ; 池 0x2cac = 0x0e06e = "/tmp/fuse_d/OTA_A7LS-Firmware.bin.tar.gz"
file 0x2a44: ebfff8ec bl #0x8dfc (strcpy) ; 复制目的路径到 sp+8
file 0x2a4c: e59f125c ldr r1,[pc,#0x25c] ; "CGI: %s():%d, dst path:%s \n"
file 0x2a54: e59f2240 ldr r2,[pc,#0x240] ; "CGI_FirmwareUpdate"
file 0x2a5c: ebfff916 bl #0x8ebc (fprintf)
file 0x2a64: e59f124c ldr r1,[pc,#0x24c] ; 池 0x2cb8 = "w"
file 0x2a68: ebfff934 bl #0x8f40 (fopen64) ; 以写模式打开 OTA 包
file 0x2aac: d8f8ffeb bl #0x8e14 (fread) ; 读取请求体 0x400 B 分块
```
已证：Web 端 `CGI_FirmwareUpdate` 的上传落盘路径与 `fwup` 下载路径**完全相同**（`/tmp/fuse_d/OTA_A7LS-Firmware.bin.tar.gz`）；`/etc/cherokee.conf` 把 `/CGI/` 映射到该 CGI。**未证**：该 CGI 上传后是否进一步调用 `fwup` 或重启。

### 2.5 T1/T5/T6 汇编入口与 T2 虚拟地址换算（跨层对照，已证换算）

T1/T5/T6 的入口均位于原片 PRK `0xad000` 容器载荷 `[0xad100, 0x7d5104)` 内，属 **Bootloader/ROM 侧 Thumb 代码**，不是 UBIFS ELF 内容。按 T2 规则 B（`0xad010=c0100000`、载荷起点 `0xad100`）：

**`VA = 文件偏移 + (0xc0100000 − 0xad100) = 文件偏移 + 0xc0052f00`**，有效域 文件 `[0xad100,0x7d5104)` ↔ VA `[0xc0100000,0xc0828004)`。

| 文件偏移 (`F+`) | 换算 VA | 原字节（8 B） | T1/T5/T6 语义 | UBIFS 中对应 VA 常量 |
|---:|---:|---|---|---|
| `0xd83f0` | `0xc012b2f0` | `f3b50805f64b000f` | 型号名检查/升级分发器（`d951a`/`15da76` 调用） | 0 命中 |
| `0xd8934` | `0xc012b834` | `ffb5a14c1f46a544` | PROM/NAND/SDMMC 烧录分发器（`d99aa`/`d9aa2` 调用） | 0 命中 |
| `0xd9478` | `0xc012c378` | `ffb5f1b001220021` | 升级包总头处理器；`push {r0..r7,lr}; sub sp,#0x1c4` | 0 命中 |
| `0xd951a` | `0xc012c41a` | `fef769ff00280bd0` | `fef769ff bl #0xd83f0`（型号名检查点） | 0 命中 |
| `0x122ca6` | `0xc0175ba6` | `b6f7e7fb041e04da` | `b6f7e7fb bl #0xd9478`（`F_122be8` 内，前置 `25649c`） | 0 命中 |
| `0x122d4e` | `0xc0175c4e` | `b6f793fb002803da` | `b6f793fb bl #0xd9478`（`F_122d0e` 内，前置 `25649c`） | 0 命中 |
| `0x15da76` | `0xc01b0976` | `7af7bbfc002807d0` | `7af7bbfc bl #0xd83f0`（`SDcard update check` 路径） | 0 命中 |
| `0x1af74a` | `0xc020264a` | `f0b50024b5b06d48` | 录像/存储状态机，`[r5+1]==4` → `fw_upgrade_complete` | 0 命中 |
| `0x25649c` | `0xc02a939c` | `f3b581b000240025` | `fopen(path,"r")` 实现（T1 静态判定） | 0 命中 |
| `0x25671a` | `0xc02a961a` | `f8b5002805461c46` | `fread(buf,1,0x800,fp)` 读 0x800 总头 | 0 命中 |
| `0x13be6a` | `0xc018ed6a` | `f7b584b003a80c46` | CRC32 校验助手 | 0 命中 |
| `0x25042a` | `0xc02a332a` | `954a70b500208e49` | `d9968` 烧录前置门读取的状态字来源 | 0 命中 |

**跨层边界结论（已证）**：① 表中 12 个 VA 常量 `0xc012b2f0..0xc02a332a` 在 405 个 UBIFS 文件内容中 **0 命中**；② 反之，UBIFS ELF 的 `0x8000` 基地址与 `0xc0xxxxxx` 常量也不同；③ 因此 T1/T5/T6 的 Bootloader 升级链（读 `D:\OTA_A7LS-Firmware.bin`／`D:\A7LS-Firmware.bin`、验 `+0x624` 型号名、验 `+0x18==0xA324EB90`、调 `d8934` 烧录 bst/ptb 等分区）与 T7 的 Linux 用户态 OTA 下载链是**两层独立机制**，不能用 UBIFS 的 `/tmp/fuse_d/OTA_A7LS-Firmware.bin.tar.gz` 直接替代 Bootloader 侧 SD 卡包路径。

---

## 3｜跨证据对照：关键词命中、文件路径与字节偏移

### 3.1 关键词命中总表（405 个普通文件全量字节搜索）

| 关键词 | 命中文件数 | 命中次数 | 判定 |
|---|---:|---:|---|
| `OTA_A7LS-Firmware.bin` | 2 | 11 | **已证**：`/usr/bin/fwup`(10)、`/usr/share/cgi/cgi`(1) |
| `A7LS-Firmware.bin` | 3 | 13 | **已证**：`/usr/bin/fwup`(10)、`/usr/share/cgi/cgi`(1)、`/usr/bin/cec_wifi_ipc`(2，清理串) |
| `fw_upgrade` | 0 | 0 | UBIFS 内 0 命中（仅 PRK `0x1b3554`/`0x1b3a04`，T1 §4.1） |
| `fw_upgrade_complete` | 0 | 0 | UBIFS 内 0 命中（仅 PRK `0x1b3a04`，T1 §4.1） |
| `0xA324EB90` / `0xa324eb90` / 字节 `90 eb 24 a3` | 0 | 0 | UBIFS 内 0 命中（PRK `0xd98d0` 与 10 个 PRK 头 `+0x18`，T5/T2） |
| `model` | 4 | 11 | 仅 `modules.*map` 列名、`wpa_cli`/`wpa_supplicant` 的 WPS `model_name`；**无 A7LS/J501 型号文件** |
| `version` | 140 | 194 | 均为 glibc/OpenSSL/busybox/内核模块通用版本串；`/etc/br-version` 内容是 `2011.11-svn58` |
| `ptb` | 3 | 4 | **全部误命中**：busybox `substr`、Broadcom `phy_setrptbl`；无分区表文件 |
| `meta` | 11 | 40 | 仅 `input-meta`/WPS/GLib metadata/libnl meta |
| `erase` | 6 | 24 | 仅 busybox 终端/ATA `enhanced erase`、libstdc++/glib/内核符号 `rb_erase`；无 NAND 擦除升级串 |
| `fwup` | 2 | 6 | `/usr/bin/cec_wifi_ipc`(3 条运行串)、`/usr/bin/fwup`(2 条状态串，含 `send_fwup_status_to_itron`) |
| `OTA` | 8 | 52 | 仅 3 个文件有业务意义（上列），其余为 `libresolv`/`strace`/`Q_V1_QUOTAON` 等子串 |
| `firmware` | 18 | 48 | 主要为 WiFi 驱动 `firmware_path`、busybox `/lib/firmware`、cherokee 注释 |
| `upgrade` | 4 | 6 | Broadcom `wl`、cherokee-worker HTTP Upgrade、iw 提示；**`fwup` 中不含单词 `upgrade`** |
| `J501` | 0 | 0 | UBIFS 内 0 命中 |
| `A7LS` | 3 | 13 | 全为升级包/清理文件名，见上 |
| `enforce_update` / `badfw` | 0 | 0 | 仅 PRK `0x14d0fc`/`0x15dbdc` 存在（T1 §4.1/4.2） |

### 3.2 `OTA_A7LS-Firmware.bin` 全部 11 处逐点对照（文件偏移 + 原片偏移 + 上下文）

| # | 文件 | 文件内偏移 | 原片偏移 | 上下文原文 |
|---:|---|---:|---:|---|
| 1 | `/usr/bin/fwup` | `0x35f6` | `0x2610c56` | `OTA_A7LS-Firmware.bin.tar.gz fopen fail` |
| 2 | `/usr/bin/fwup` | `0x3631` | `0x2610c91` | `OTA_A7LS-Firmware.bin fopen fail` |
| 3 | `/usr/bin/fwup` | `0x37f8` | `0x2610e58` | `OTA_A7LS-Firmware.bin.tar.gz -O /tmp/fuse_d/OTA_A7LS-Firmware.bin.tar.gz &` |
| 4 | `/usr/bin/fwup` | `0x3824` | `0x2610e84` | `OTA_A7LS-Firmware.bin.tar.gz &` |
| 5 | `/usr/bin/fwup` | `0x3920` | `0x2610f80` | `OTA_A7LS-Firmware.bin.tar.gz /tmp/fuse_d/fwver.txt /tmp/fuse_a/fwver.txt` |
| 6 | `/usr/bin/fwup` | `0x397f` | `0x2610fdf` | `OTA_A7LS-Firmware.bin.tar.gz -C /tmp/fuse_d` |
| 7 | `/usr/bin/fwup` | `0x3ad6` | `0x2611136` | `OTA_A7LS-Firmware.bin.tar.gz extract OK` |
| 8 | `/usr/bin/fwup` | `0x3b10` | `0x2611170` | `OTA_A7LS-Firmware.bin.tar.gz` |
| 9 | `/usr/bin/fwup` | `0x3b4c` | `0x26111ac` | `OTA_A7LS-Firmware.bin size incorrect` |
| 10 | `/usr/bin/fwup` | `0x3b83` | `0x26111e3` | `OTA_A7LS-Firmware.bin` |
| 11 | `/usr/share/cgi/cgi` | `0x607a` | `0x2a0bdaa` | `OTA_A7LS-Firmware.bin.tar.gz` |

补充：`A7LS-Firmware.bin` 在 `/usr/bin/cec_wifi_ipc` 的 `0xe8e9`（原片 `0x24eabc9`）清理串中出现 2 次（`A7LS-Firmware.bin.tar.gz` 与 `A7LS-Firmware.bin`）；`/usr/share/cgi/cgi` 的 `0x606e`（原片 `0x2a0bc8e`）与 `/usr/bin/fwup` 的 10 处重叠。

### 3.3 哪个文件真正决定升级文件名／路径／触发方式（分层判定）

**已证（Linux 用户态层，即本 T7 重建出的 UBIFS 文件内容）**：

1. **文件名与下载路径由 `/usr/bin/fwup` 决定**：URL 模板 `http://%s/FWUpgrade/%s%s_OTA_A7LS-Firmware.bin.tar.gz`、主机 `vipfwus.wivideo.net`（备 `121.197.0.87`）、本地落盘 `/tmp/fuse_d/OTA_A7LS-Firmware.bin.tar.gz`、解包目标 `/tmp/fuse_d`、版本文件 `/tmp/fuse_d/fwver.txt`、大小标记 `<GZIPSIZE>`/`<BINSIZE>`。
2. **Web 上传路径由 `/usr/share/cgi/cgi` 决定**：`CGI_FirmwareUpdate` 写同一个 `/tmp/fuse_d/OTA_A7LS-Firmware.bin.tar.gz`；`/etc/cherokee.conf` 提供 `/CGI/` → `/usr/share/cgi/cgi` 路由。
3. **触发与清理由 `/usr/bin/cec_wifi_ipc` 决定**：`handler_fwup_request` / `ITRON_SETUP_FWUPGRADE` 语境下，`sprintf("fwup %d %s %s &")` + `system()`；op==3 时 `killall fwup wget tar` 并清理 `fwver.txt`、`A7LS-Firmware.bin(.tar.gz)`。
4. **盘符挂载由 `/etc/init.d/S50service` 决定**：`/tmp/fuse_a`、`/tmp/fuse_d`、`/tmp/fuse_z` 由 `vffs`（或注释分支 `ambafs`）挂载；`ubi0:pref` 行被注释。

**已证（Bootloader／PRK `0xad000` 层，来自 T1/T2/T5，非 UBIFS）**：

5. SD/存储卡升级包文件名由 PRK 内字面 `D:\OTA_A7LS-Firmware.bin`（`F+0x1290b4/0x141e14`）、`D:\A7LS-Firmware.bin`（`F+0x14d12c/0x28f1e8`）决定；`F+0x15d9ac` 拼 `<盘符>:\<0xc05ce270>` 后读 0x800 头并调 `d83f0`（`15da76`）；`F+0xd9478` 验 `+0x624` 型号名、`+0x18==0xA324EB90` 后调 `d8934` 烧录分区；`F+0x1af74a` case 4 含 `fw_upgrade_failed`/`fw_upgrade_complete`。

**未证（两层之间的闭合缺口）**：`fwup` 完成 `/tmp/fuse_d/OTA_A7LS-Firmware.bin` 校验后，没有可证的“写 `D:\enforce_update.txt` → reboot → Bootloader 读取该包 → 设置 `[r5+1]==4` / `0xc05ce270`”指令链；`0xc05ce270`、`0xc0db2570` 的静态初值仍未找到。因此不能把 UBIFS 的 OTA 下载链和 Bootloader 的 SD 升级链写成已闭合的单一实机路径。

---

## 4｜证据副本（离线只读重建证据，非可刷写镜像）

目录：`D:/360行车记录仪/analysis/unattended/extracted/`。其中 `README-离线只读重建证据-非可刷写镜像.txt` 明确标注"离线只读重建证据，非可刷写镜像"；15 个副本均为 405 文件重建结果中的逐字节拷贝，SHA-256 与附录 A 一致，仅供静态分析，不得刷写、挂载或运行。

| 证据副本相对路径 | 大小(B) | SHA-256 |
|---|---:|---|
| `extracted/bin/busybox` | 937400 | `7aaf664f79d84813d94ecd10694e72938ce753fad32aeb6c63ab1679095045b1` |
| `extracted/etc/br-version` | 14 | `1be186fbf7aabd06fd9dc07cb76450ae9b4c6eaefab71cbe46a5a1ab28355fda` |
| `extracted/etc/cherokee.conf` | 2636 | `85c7b7b18079d5392f6445d4c39a8be4ca43157cde43409d3fb62badf6c85591` |
| `extracted/etc/fstab` | 466 | `1ef15938940069a30f66b0f2267ca6bae348654dc04c276796988279f4357bcd` |
| `extracted/etc/init.d/S00bsp` | 259 | `f23a09bff7fc2647ab1af1e1ab5395f7b132890d8b467954777cee9fd51c5eed` |
| `extracted/etc/init.d/S50service` | 2155 | `311aa59db062de82fe44840bcf856b49c14f1e907ba7db014866c1bac566b281` |
| `extracted/etc/init.d/S60postservice` | 631 | `81602d0263bbd51a3f2c50fdc882fc3c962dd65c910df913a19126b9380b1fbe` |
| `extracted/etc/init.d/rcS` | 408 | `dc1615df9f2012b20b81ffad8e07e16293039ba7fd897854ca3646d6cfea0c0f` |
| `extracted/etc/inittab` | 833 | `8d506027eed204b21d795c8fdb449117010e309f0ee182d2d856b7671064e082` |
| `extracted/usr/bin/boot_done` | 4500 | `4c1009c7fcf2c6d2187529e3376cd78e9cad4376163268862aea3def9a5e4e8d` |
| `extracted/usr/bin/cec_reboot` | 4388 | `1c072c7464f7e445b36216ed4770a53bfce439bdcc84bb9d63f3c5ffe272bd7c` |
| `extracted/usr/bin/cec_wifi_ipc` | 72556 | `822463ce368c144ab3a06884a66696ca5b271882c8976a1257109b66f7ec39df` |
| `extracted/usr/bin/fwup` | 17260 | `ed8abede49ac068148421c8b50516e56a570301186add6f22166bbf59579b6b2` |
| `extracted/usr/bin/vffs` | 30708 | `aec5c62d95aae5390c89b1193917db3cca80bd2df7fc46fd644f2f8b6b700855` |
| `extracted/usr/local/sbin/launcher.sh` | 509 | `912bf1957220111430e405324f4c17507c211314213ee0377d188fe229ffd7fb` |
| `extracted/usr/share/cgi/cgi` | 30632 | `13ddeca84ba9144139f4f1b1fc96429ea5206a00bc8a5da9209da5d7e7b63cd9` |

---

## 5｜已证与未证界线

**已证**：405 文件内容逐字节重建、总量 20,059,407 B、所有 inode/data/DENT CRC 与稀疏零洞；`/usr/bin/fwup` 的 ELF 结构与 OTA 命令串及 `system()` 调用链；`cec_wifi_ipc` 的 `fwup %d %s %s &` 启动链；`cgi` 的 OTA 上传落盘路径；`/etc` 启动/挂载/版本文本；UBIFS 内 `0xA324EB90`/`fw_upgrade`/分区表相关字面的 0 命中；T1/T5/T6 入口按 T2 的 VA 换算及与 UBIFS 地址空间不重叠。

**未证**：实机是否按该 UBIFS 启动、OTA 下载完成后到 Bootloader 烧录的闭合链路、`0xc05ce270`/`0xc0db2570` 运行期字符串、触发 `handler_fwup_request` 的上游消息源、升级是否真实成功或可刷写；以及 T3 §2.7 保留的卷 1 SB 几何差异等。本报告不构成刷写、挂载或恢复依据。

---

## 附录 A｜405 个普通文件完整清单（路径／大小／SHA-256／ino／inode 原片偏移）

合计 **405 项、20,059,407 B**；按路径字典序排列。

| 路径 | 大小(B) | SHA-256 | ino | inode 原片偏移 |
|---|---:|---|---:|---|
| `/bin/busybox` | 937400 | `7aaf664f79d84813d94ecd10694e72938ce753fad32aeb6c63ab1679095045b1` | 791 | `0x2bc4f78` |
| `/etc/TZ` | 8 | `402dc83a4f9b073cb92912819ad9893ce391c050a11745f2d048848fb77a270e` | 908 | `0x2be9638` |
| `/etc/br-version` | 14 | `1be186fbf7aabd06fd9dc07cb76450ae9b4c6eaefab71cbe46a5a1ab28355fda` | 935 | `0x2bf6a80` |
| `/etc/cherokee.conf` | 2636 | `85c7b7b18079d5392f6445d4c39a8be4ca43157cde43409d3fb62badf6c85591` | 909 | `0x2bea198` |
| `/etc/fstab` | 466 | `1ef15938940069a30f66b0f2267ca6bae348654dc04c276796988279f4357bcd` | 882 | `0x2be3c28` |
| `/etc/group` | 224 | `aeb15a0a594b49b5422a2a7adc938cfe22f9959b154c380d80773399b2e56d25` | 932 | `0x2bf3c40` |
| `/etc/hostname` | 10 | `b75d7f28772f71715a941c77e07e3922815391dd9cc5718ad21f2231c2da09bb` | 894 | `0x2be6d10` |
| `/etc/hosts` | 67 | `6a6b97b734ec7434c5442285c3f47f72336654267421744ebba2868193a270f0` | 911 | `0x2bea3f8` |
| `/etc/init.d/S00bsp` | 259 | `f23a09bff7fc2647ab1af1e1ab5395f7b132890d8b467954777cee9fd51c5eed` | 885 | `0x2be3f50` |
| `/etc/init.d/S10mdev` | 199 | `d088e6e94762ed991f509a9e4270c682f7c5678a7f305675f6f8a53bb5c34bad` | 886 | `0x2be4128` |
| `/etc/init.d/S20urandom` | 1365 | `4cca0e403bf60cdb86e138a2e955a69832917cda4fa994903ad11a5e41129a36` | 891 | `0x2be5988` |
| `/etc/init.d/S40network` | 282 | `72282991e99088498fa5a8f0497e474fb69dc5d94a2a7ff862f2ddd17e53b5fc` | 890 | `0x2be5318` |
| `/etc/init.d/S50service` | 2155 | `311aa59db062de82fe44840bcf856b49c14f1e907ba7db014866c1bac566b281` | 888 | `0x2be4d50` |
| `/etc/init.d/S52wifi` | 3332 | `1112d56578301544fc35697ecb55051ab8d3be1eea38fe58aee4f190784d7d2f` | 892 | `0x2be67a8` |
| `/etc/init.d/S60postservice` | 631 | `81602d0263bbd51a3f2c50fdc882fc3c962dd65c910df913a19126b9380b1fbe` | 889 | `0x2be50e0` |
| `/etc/init.d/rcS` | 408 | `dc1615df9f2012b20b81ffad8e07e16293039ba7fd897854ca3646d6cfea0c0f` | 887 | `0x2be43d0` |
| `/etc/inittab` | 833 | `8d506027eed204b21d795c8fdb449117010e309f0ee182d2d856b7671064e082` | 927 | `0x2bf31c0` |
| `/etc/inputrc` | 1180 | `8fa60adbfc6e58e2fd054c98a0b0d7ce6b1411f4e5d32a59c979ba5dce9248f2` | 925 | `0x2bf2af8` |
| `/etc/issue` | 21 | `c31ead5d5c5abe9d7ce41809a006e7e6645261ac59b71d580ff09f6db73e4f3f` | 933 | `0x2bf3d68` |
| `/etc/ld.so.cache` | 3774 | `3349c014c21af2c5fd29dd89e6e95dce920c52b4320b32d8500464509b6053fd` | 905 | `0x2be9228` |
| `/etc/ld.so.conf` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | 928 | `0x2bf32a0` |
| `/etc/libnl/classid` | 1130 | `812cc071fd86a2746fb3cb18cb69dbbed88c07209545d16eaf8cd3db4c861a33` | 896 | `0x2be7298` |
| `/etc/libnl/pktloc` | 1532 | `61fbcb2a51e03ed82dcda67d7a4c94c62eabf57c544b6a182f0ce43c75b6bdae` | 897 | `0x2be79a8` |
| `/etc/mdev.conf` | 876 | `f279cf2e983bd9f2a2bf2f9e17ac337bc30fd26a824ae5c4fd31029fa0d2877b` | 924 | `0x2bf2540` |
| `/etc/network/interfaces` | 53 | `c10c67f471e0525f173026b8965b1ae7d87a6999bba1d2ad097bbd58ec27621a` | 903 | `0x2be7f68` |
| `/etc/nsswitch.conf` | 17 | `ada33a0f1f6b68b8f3ac87cbb9d796869ccb7cdc1c74f823ecbed7525e02b007` | 880 | `0x2be3378` |
| `/etc/passwd` | 596 | `16cd77a47698d4929643f7fc9077c185a9998090ef322f36e82cce49452bbabe` | 893 | `0x2be6bf0` |
| `/etc/protocols` | 1191 | `09d2389e19222535c39bb0b68f360b5b3a6d1b2190c283e442db0d41b0432a96` | 881 | `0x2be3938` |
| `/etc/random-seed` | 512 | `37a36381914d5e26e53919491f563176771854baea6408b369b56fd47bff0efa` | 931 | `0x2bf3a48` |
| `/etc/services` | 10873 | `9305257b1d026853ea63166ad48ccdbbab6edb6db92c0f26cd751d90b5e1a5a4` | 934 | `0x2bf6958` |
| `/etc/shadow` | 346 | `b16df14e0863a3e440406d5166e2f13ae823ad5a52ce3a65833524dadd5755d6` | 926 | `0x2bf2d68` |
| `/etc/ssl/misc/CA.pl` | 5679 | `5f6ca05ac40fa2ad32818be7b073171affee2d4de870c6d499b4934ea4383a59` | 915 | `0x2bee738` |
| `/etc/ssl/misc/CA.sh` | 5175 | `e3498565c807f32574f11b10a29afa7462fb556b09de77d9bd631ec24b6ebba8` | 920 | `0x2bf1b98` |
| `/etc/ssl/misc/c_hash` | 119 | `ad7354e44d8b30fbf151691dff0032d3d4c9aa622b264ccf5760d6495eeeaaa4` | 918 | `0x2bf0498` |
| `/etc/ssl/misc/c_info` | 152 | `82117236e134a04bf3d1cdaec8b8e3d2fef69e1badb4335e3fc948166ac77a8d` | 921 | `0x2bf1d40` |
| `/etc/ssl/misc/c_issuer` | 112 | `edf51769d41ad6ace7e5d885aed7a22c5d5abafbe8ee26e94bd2850492c1d727` | 919 | `0x2bf0618` |
| `/etc/ssl/misc/c_name` | 110 | `9f6b9e3ffb35358503bbdb87d11d7f7e051a22a001978b45419c06df008608de` | 917 | `0x2bf0310` |
| `/etc/ssl/misc/tsget` | 6419 | `eeb39d9e6c27f76b654d0c8eda2f534bfb40ff34175cb351a71b2ffe29b66937` | 916 | `0x2bf0190` |
| `/etc/ssl/openssl.cnf` | 10835 | `6b88bbe56c275889f93a5daf9d0e9bb1d253467febd5806c23c562b89e3a2031` | 913 | `0x2becfc0` |
| `/etc/sysctl.conf` | 655 | `e65c45aff17441c5a5290bf38a077aecbe8864d2df4ac389a24a34280f67a99b` | 930 | `0x2bf3730` |
| `/etc/udhcpd.conf` | 230 | `81b3573e6d98bc63be6b0a3904b9bbceddabddb032d3b9663c0a7b1f13e271b8` | 906 | `0x2be9428` |
| `/etc/udhcpd_p2p.conf` | 235 | `04a293c7e248b5a35cb76f036d37b18585e34aa1921e486fbc6163b7594effc6` | 904 | `0x2be8250` |
| `/lib/ld-2.17.so` | 134316 | `4a7b36b943f56c46931eecb0bda2af695686ebf86899eb3ccd7a2bb6d2ac77e1` | 133 | `0x1aeaf90` |
| `/lib/libc-2.17.so` | 1254532 | `b64dea9496594108bab67440cd53527ff72e0502d2cc40ae5d6ea8bdf8ce224d` | 71 | `0x194e828` |
| `/lib/libcrypt-2.17.so` | 38480 | `4e23bf602207a8b9e7c6cf434f2ba44c3ae3b66355ec23d1f8a4a11657861378` | 136 | `0x1af4aa0` |
| `/lib/libdl-2.17.so` | 18008 | `4c1550147762f3af0a63cced96567e49cc003ddd25fbf6c2b042e1b7fdc607c8` | 76 | `0x1959bf0` |
| `/lib/libgcc_s.so.1` | 133660 | `76b9b4a58720faeba2320e248026a08d87d1599c9e3c382964cb704f4c2419ea` | 137 | `0x1b16f40` |
| `/lib/libipc.so.1` | 14296 | `224ac58cb97f88cb0fa9ffba3ad1ebc72cbb6bff0ee8f362881f62becd0f1fad` | 132 | `0x1ac8ca8` |
| `/lib/libiw.so.29` | 28732 | `9c9e71dc17b89b39488dab707d9f5ebba42d4148f14f80078e1e8693bb3e45a4` | 130 | `0x1ac5230` |
| `/lib/libm-2.17.so` | 632404 | `0b9df8ac46e47052fbd66dff31ca1040ba1612c20c35fb91b3e44ded3ee717b1` | 129 | `0x1abcc98` |
| `/lib/libnsl-2.17.so` | 79808 | `7a95473d2e7309d44d2978eafe23f25b003c25ba52f694a29df056ad94397c03` | 77 | `0x196eb60` |
| `/lib/libnss_dns-2.17.so` | 26224 | `a117c73cc86b3063cb3b06c662315f5e89feee723e950c3e31232153f0f11fc2` | 73 | `0x19551c8` |
| `/lib/libnss_files-2.17.so` | 51124 | `5fabf9539e06ff6d9ee25d53e98abadfa4496668ed01184c7b9e52fff7e73d1a` | 70 | `0x18115e8` |
| `/lib/libpthread-2.17.so` | 92080 | `f9976e3316aa0a03b866ab18f358e3985d484b39f0501e3906d120fe6f8520b1` | 142 | `0x1b35ca0` |
| `/lib/libresolv-2.17.so` | 83820 | `5549ca6b2abf1aa65ded37b125f5d5f80cee795c9249331d5d73338427d70ad6` | 145 | `0x1b4ba80` |
| `/lib/librt-2.17.so` | 26528 | `57d5213423e59066a5cc7a472719ee0036638b1212d219ef5666f1b7ab38e8d5` | 139 | `0x1b1da10` |
| `/lib/libutil-2.17.so` | 13944 | `dcd59170b373d39bcd30efcffb07a8063af3f1dd32873d50fed97e3447e14100` | 69 | `0x1804ad8` |
| `/lib/modules/2.6.38.8/modules.alias` | 113 | `646ff39bc344f15e7ee347053f401030d0b0af640a6368db761459eb0d4d231f` | 98 | `0x1973068` |
| `/lib/modules/2.6.38.8/modules.alias.bin` | 83 | `20e6bcdde1840b7c7b13d5156d3a827b8de4f33aaf85f38bd5b922518e9c65f5` | 127 | `0x1a1b090` |
| `/lib/modules/2.6.38.8/modules.builtin` | 2273 | `9117cff720b21b9f1d59580e7049908187c9eb007d6529d769239b7727e3ba93` | 126 | `0x1a1af20` |
| `/lib/modules/2.6.38.8/modules.builtin.bin` | 2923 | `88869a58e9a3bed64fe2bad454f26f3c7922f54a8086208da1c8ffb4c27d49da` | 100 | `0x1973e58` |
| `/lib/modules/2.6.38.8/modules.ccwmap` | 69 | `0cfbc4a7b284aa7102b219062fe608fe76360784965d67d9bf8b7d140b6ec392` | 97 | `0x1972ed8` |
| `/lib/modules/2.6.38.8/modules.dep` | 895 | `ffe440d8e597657e95ac14dc85aa49a35744742f27dd641047f93ecac246825b` | 102 | `0x19744d0` |
| `/lib/modules/2.6.38.8/modules.dep.bin` | 1362 | `6e4166f84f07767dbb5b0e9b2b4c8dbce27b2cec595874bfcd168739459c2e2d` | 95 | `0x1972c00` |
| `/lib/modules/2.6.38.8/modules.devname` | 52 | `dc68824aae6638d62566b49cb75ae21a5f5a96bb92996336a0f80dcaf49fb4b6` | 125 | `0x1a1a520` |
| `/lib/modules/2.6.38.8/modules.ieee1394map` | 73 | `c85ca19a97163b961341ecda45218601874507dcbfb67a63139e79b569071373` | 84 | `0x196f0c8` |
| `/lib/modules/2.6.38.8/modules.inputmap` | 141 | `862b0c027acb96ffd715e8fd2b28c06768e78f6897ad16c8a8ce65643ccca1cc` | 93 | `0x1972408` |
| `/lib/modules/2.6.38.8/modules.isapnpmap` | 81 | `f602a2c5a99cec906b18e6df7f153163b80f49321da233981650377003e43b03` | 96 | `0x1972d70` |
| `/lib/modules/2.6.38.8/modules.ofmap` | 74 | `e6054efbc20c99a77924bdf3fbd6a2f77abe382cac8c3e253b4d99ae31cb3b93` | 99 | `0x19731d0` |
| `/lib/modules/2.6.38.8/modules.order` | 64 | `07d208aeeafce73d90377d3d3d2f806410862eeb8a0de90ef9202f3d932db398` | 85 | `0x196f228` |
| `/lib/modules/2.6.38.8/modules.pcimap` | 99 | `7232682ba529a1e8dae0281f5f3da5d0993eb634bd62d22ad4554fe0d8ca4da4` | 94 | `0x1972590` |
| `/lib/modules/2.6.38.8/modules.seriomap` | 43 | `d1ae8ccb4eac8b7a59fd6053272c491483094c9f43edb8546a402eccac599be5` | 88 | `0x1971ec8` |
| `/lib/modules/2.6.38.8/modules.softdep` | 131 | `e291fc645fedb30739b76c4fa17922e6e61d25b1a9a87afc8f11f256dcb6672f` | 87 | `0x1971d80` |
| `/lib/modules/2.6.38.8/modules.symbols` | 9011 | `7ede84704cc9a22eb4b0661d1488348e0598013c39054b0150e1ff7d5d7f27bb` | 128 | `0x1a1d548` |
| `/lib/modules/2.6.38.8/modules.symbols.bin` | 10291 | `8d9c0a7f300f921ad57ea9d1b7fb611137ecdcc7ffa450f3eb5ba121b503c13c` | 86 | `0x1971bd8` |
| `/lib/modules/2.6.38.8/modules.usbmap` | 189 | `4a5b3f37d5c599e0d536d315bc93410a39bf9574f521ef918255e342d81defc7` | 101 | `0x1974038` |
| `/lib/modules/2.6.38.8/updates/compat/compat.ko` | 11184 | `e1cb8d7012131c78ca95dbc6f45157b5f1410a434fd81fb590f02e8c485a4d3c` | 122 | `0x1a15968` |
| `/lib/modules/2.6.38.8/updates/compat/sch_codel.ko` | 6912 | `02c154496e6f69c31e522218d11eaf573eb5037e05b77b5bb06eb5c99c389915` | 124 | `0x1a1a210` |
| `/lib/modules/2.6.38.8/updates/compat/sch_fq_codel.ko` | 10980 | `23432acf456113dddbe8a6c33742c846fc0f885882d0a7a475adfdead609fb41` | 123 | `0x1a185c8` |
| `/lib/modules/2.6.38.8/updates/drivers/net/wireless/brcm80211/brcmfmac/brcmfmac.ko` | 97792 | `0e2b155778ae7ed2b009c5e24fb2695c3e00fbf01d3abf17d92485e8e7bea572` | 111 | `0x198f1a0` |
| `/lib/modules/2.6.38.8/updates/drivers/net/wireless/brcm80211/brcmutil/brcmutil.ko` | 4508 | `853fc47624b7ec541eec38745c747cb140d6716fa655ec3ef2a6cea42c745778` | 109 | `0x19757b8` |
| `/lib/modules/2.6.38.8/updates/net/mac80211/mac80211.ko` | 288280 | `78126134af0315143ab2b92d0ef25b1cc995d04d907f8aea065aa9ebcd8476d3` | 120 | `0x1a12a78` |
| `/lib/modules/2.6.38.8/updates/net/wireless/cfg80211.ko` | 200024 | `ea83c2ee0aeaa8e6198365c649cb386cf185ce1c00cdd9ac46cc2c56e8ca23dc` | 117 | `0x19c6f78` |
| `/lib/modules/2.6.38.8/updates/net/wireless/lib80211.ko` | 7024 | `d3c7ecd488acff87db5968e8aa419d93d1954a77ae92f4a84718b8a371c7deb5` | 116 | `0x1994480` |
| `/lib/modules/2.6.38.8/updates/net/wireless/lib80211_crypt_ccmp.ko` | 7520 | `907ed97fdeede8e32421ff55deae6934c7ca902c4affc8f92ef5ce927d73d10d` | 114 | `0x19914c0` |
| `/lib/modules/2.6.38.8/updates/net/wireless/lib80211_crypt_tkip.ko` | 11124 | `b73f34488166f60d765d6d1affe68864bb63edaa73d0ef7778269a785ffac9b8` | 118 | `0x19c9c68` |
| `/lib/modules/2.6.38.8/updates/net/wireless/lib80211_crypt_wep.ko` | 4524 | `980be264d79d3160540d08bd41ca2cecd02c5673f42604a646db10489ac6cbb1` | 115 | `0x19927c0` |
| `/root/.bash_history` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | 751 | `0x2ad6310` |
| `/root/.bash_logout` | 175 | `198ad15b31b342a282b1f9ab918f86cb57ead174a45a259068e70ca2a38b87af` | 749 | `0x2ad6068` |
| `/root/.bash_profile` | 161 | `0fc33c24ea931fcadcb7a5e26b6757ab314189a70bc4949e5d88ffb0036ccfbc` | 750 | `0x2ad6228` |
| `/sbin/iwconfig` | 65264 | `7149f3c50f30cfd717bc7400fbe242a9e1e918b111fc3bf2b4fd25ebc96ab821` | 973 | `0x2c0a1a0` |
| `/tmp/ldconfig/aux-cache` | 3589 | `63948ccebab4af4c0f9de5136248fac3fa46deb4d139de5d1b4bd7b21f80d9de` | 854 | `0x2bc9618` |
| `/usr/bin/ATC.sh` | 128 | `beb4e71ad4154c6342b2b6f662b2d67759640032566330f2da2cb09b639c67ca` | 318 | `0x24db200` |
| `/usr/bin/ATC_fast.sh` | 118 | `0ebd53abdcf659c2de347809621e49b7d574a211a2509391e0bcb0e50b90044a` | 309 | `0x24da890` |
| `/usr/bin/AmbaOnDemandRTSPServer` | 53236 | `a1a56bd05eb02de8637604b3b3b086dcb1fee6af5262a837a28170454191d1ec` | 325 | `0x24fb518` |
| `/usr/bin/AmbaStreamSVC` | 105900 | `b3842f4d8d54055d5ca5449627d99225219e6052562c49159a7069c6fb520d86` | 353 | `0x25cb090` |
| `/usr/bin/SendToItron` | 5320 | `4854dcd6a197b94de499ff4c9588170bff9fdb61e7f71c886cc124d8da68f4fa` | 330 | `0x256fe40` |
| `/usr/bin/amba_mq_handler` | 18664 | `6df8d681acde2b2402378cecebbacde8170b406461eb373dc9bccbf5b96437c4` | 264 | `0x2434fe0` |
| `/usr/bin/amba_qrconfig` | 27316 | `99455ceee4425235db385f04e1432108795d2a7b392c01bf1952f97c288c2f92` | 331 | `0x2576b30` |
| `/usr/bin/apple_cert.pem` | 4063 | `ae6d3f51ba282ae7f00fb3eff09d076c1faa9412c329c8660a74b6abee88589d` | 304 | `0x24977d0` |
| `/usr/bin/atc_mailer` | 9996 | `e1746f177b2ebd43eda4ad75502e8092abe3e3dccec18a5f4135b643e8fb3091` | 450 | `0x262d800` |
| `/usr/bin/atc_streamer` | 44152 | `e9a9170d3b953c60539e05b0c319754ca9a04886a9de21f04980c1652fe01f1f` | 336 | `0x25a6e98` |
| `/usr/bin/baidudisk` | 11240 | `c9ac71190c364367a6cc85b0da60b0e3052450960a54e9982cd6dbbf9598daae` | 270 | `0x24457a0` |
| `/usr/bin/bandwidth-arm` | 34792 | `6fce73da913380f41aff97d38b234aea20d9b781e3101690ed025a704915c481` | 268 | `0x2442948` |
| `/usr/bin/boot_done` | 4500 | `4c1009c7fcf2c6d2187529e3376cd78e9cad4376163268862aea3def9a5e4e8d` | 402 | `0x2619d60` |
| `/usr/bin/cec_reboot` | 4388 | `1c072c7464f7e445b36216ed4770a53bfce439bdcc84bb9d63f3c5ffe272bd7c` | 451 | `0x262ea70` |
| `/usr/bin/cec_wifi_ipc` | 72556 | `822463ce368c144ab3a06884a66696ca5b271882c8976a1257109b66f7ec39df` | 321 | `0x24edee0` |
| `/usr/bin/cgiBridge` | 21152 | `b67a641ac110be315bb15a20cab413c287db149cd629cdd36e11184f56925147` | 357 | `0x25d0820` |
| `/usr/bin/client_example_receive` | 5812 | `24ad4ce32cf017159bec8e52908c22cf919fcb95be43e6c7347a8889bf3eb781` | 278 | `0x2447678` |
| `/usr/bin/client_example_send` | 5816 | `469783ba4fc610f9f613d8456da6914ed5b55947a42a7f80c8948c91dddc3c26` | 384 | `0x26141a0` |
| `/usr/bin/example_framer` | 24540 | `25783842ed68db6c84f300e65c9217e8f94f6e669a51a9500f588e48296ccffb` | 306 | `0x249dab0` |
| `/usr/bin/fusermount` | 22396 | `3c77eaee106b2be6482838975bbd0a9d9d77b13dd0ca05262657d5bcb959ea51` | 457 | `0x26348d8` |
| `/usr/bin/fwup` | 17260 | `ed8abede49ac068148421c8b50516e56a570301186add6f22166bbf59579b6b2` | 367 | `0x2611a00` |
| `/usr/bin/iperf` | 48192 | `cb9b47f8abd98b1a937fb864759798f5fe9a64645fe9c2cb4c13a1d245d45d0f` | 432 | `0x2629ef0` |
| `/usr/bin/libambastoragenotifier_test` | 16364 | `e1e4a52e7d4289b77be9a6736aa1272668ec43f68e4265811620abe9487c32eb` | 289 | `0x24523c8` |
| `/usr/bin/libambastream_test` | 27752 | `8341a14c635bd7c99dfe15483b65327aedfeb8b148a29fb2dd626ac3ec5545b9` | 263 | `0x2430518` |
| `/usr/bin/lnxfio_stream_ln_test` | 5000 | `638e6972b5537201f94eb7d7f2dacc1b17d9f5a767bdd8def70874f8225a0ec4` | 406 | `0x261b518` |
| `/usr/bin/lu_example_util` | 14348 | `a1ae4e2a55114b7ed249e1b6c93af00110a525d9d18762b400090d0537ceb427` | 267 | `0x2438b88` |
| `/usr/bin/lu_lnxfio_stream` | 19864 | `36906a1df128cdbca71b6ce36f92dbffcc1dab27a5b27b4f9ad1fa2a98b52069` | 288 | `0x244e228` |
| `/usr/bin/mobile_notification` | 14216 | `1a7d42a870e7745d851617a8af37ce41367da1247e98d000fe5e80ad3224776d` | 399 | `0x2618880` |
| `/usr/bin/monitor_conn_status` | 15428 | `0561ec10117592d059bbc5369dd8ff8a4e3364aaecfc93e6f3b659614e4ee8b1` | 328 | `0x24ff500` |
| `/usr/bin/network_message_daemon` | 53312 | `ac32925be972dc623f63c464ab4b34ed4be9e8afdd1f956d5b47e381c7076d78` | 296 | `0x2496000` |
| `/usr/bin/ombra` | 131304 | `8ed9db1423e77f75c0e269c726a3ca7678769f645f14b9d702ffe85924655194` | 333 | `0x2598668` |
| `/usr/bin/openssl` | 439444 | `308717fcb25aeb0d32a4a431c165bf39d3847e60b3beea6452cb558d95ec33a3` | 329 | `0x256e838` |
| `/usr/bin/pairing` | 237864 | `34e7d43ade2c88fca46e761026102c5cf89c96ea55db5cb8b48372190777b614` | 308 | `0x24da708` |
| `/usr/bin/pairing_fast` | 236448 | `8f6f9a3eab5b7b5c846565b28dd7dedf0eb51651521fd9ecf0aa24ec767e4733` | 360 | `0x260cee0` |
| `/usr/bin/pcba_wifi_ping.sh` | 1400 | `4f704518bdd794116736638efcf9cccf1757f9804a6c326fa4b0081278d58b79` | 418 | `0x261c670` |
| `/usr/bin/rssi-reporter` | 4892 | `054b9672691d058032711dcb3018db2e20b382697845a5527e14cca7c7111ef4` | 287 | `0x24492b8` |
| `/usr/bin/strace` | 211144 | `de9412c3f7d441cf00c5df6157c3097749b5af3cb19eaee9d40afa091309076b` | 294 | `0x2488b48` |
| `/usr/bin/vffs` | 30708 | `aec5c62d95aae5390c89b1193917db3cca80bd2df7fc46fd644f2f8b6b700855` | 343 | `0x25aeec8` |
| `/usr/bin/wivideo` | 8864 | `cd5951e7ea91fb30645911f73f1a4489a8cc3aa3a5fc558b5a4a47a8d2385765` | 334 | `0x259aa78` |
| `/usr/lib/cgi-bin/cgi` | 16672 | `f9dc954fb0fa4c1ee872efecde52e97ef88ebb7e3eebfadc2b38cf08e494a94c` | 214 | `0x1ca7840` |
| `/usr/lib/cgi-bin/video.cgi` | 9140 | `d257cc0194e062a198ac35925a945552c265ebdaf99c30321d8959c6001e01c3` | 213 | `0x1ca3548` |
| `/usr/lib/engines/.svn/entries` | 2069 | `31d5dbcd3f51d87ff2447d09561e94637fa0437ac4fbfe54ae8c520ac2273f80` | 181 | `0x1bdfc48` |
| `/usr/lib/engines/.svn/prop-base/lib4758cca.so.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 197 | `0x1be1830` |
| `/usr/lib/engines/.svn/prop-base/libaep.so.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 192 | `0x1be1100` |
| `/usr/lib/engines/.svn/prop-base/libatalla.so.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 187 | `0x1be0138` |
| `/usr/lib/engines/.svn/prop-base/libcapi.so.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 189 | `0x1be0418` |
| `/usr/lib/engines/.svn/prop-base/libchil.so.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 195 | `0x1be1550` |
| `/usr/lib/engines/.svn/prop-base/libcswift.so.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 190 | `0x1be0588` |
| `/usr/lib/engines/.svn/prop-base/libgmp.so.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 193 | `0x1be1270` |
| `/usr/lib/engines/.svn/prop-base/libgost.so.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 188 | `0x1be02a8` |
| `/usr/lib/engines/.svn/prop-base/libnuron.so.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 196 | `0x1be16c0` |
| `/usr/lib/engines/.svn/prop-base/libpadlock.so.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 198 | `0x1be19a0` |
| `/usr/lib/engines/.svn/prop-base/libsureware.so.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 191 | `0x1be06f8` |
| `/usr/lib/engines/.svn/prop-base/libubsec.so.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 194 | `0x1be13e0` |
| `/usr/lib/engines/.svn/text-base/lib4758cca.so.svn-base` | 19837 | `9a85967960d9a0bc56d76d47bb831af66d03e50838b87f241b68c416caf89e11` | 179 | `0x1bddaa0` |
| `/usr/lib/engines/.svn/text-base/libaep.so.svn-base` | 19741 | `7864c02f2b70c58a98594b35bfe96e48cd41f78f7308d3f6605d8fec3c9488db` | 174 | `0x1bc8490` |
| `/usr/lib/engines/.svn/text-base/libatalla.so.svn-base` | 15449 | `9d16a45e14cca4bd088af2a4b4442d86bc2fc8364c0bf8e07282e3874f03c144` | 169 | `0x1b99728` |
| `/usr/lib/engines/.svn/text-base/libcapi.so.svn-base` | 5676 | `e080bf311b6d7b597ee4160957091b8444795ac93f7bc78ace06bb9e06556f25` | 171 | `0x1bb6130` |
| `/usr/lib/engines/.svn/text-base/libchil.so.svn-base` | 25681 | `c342a3b926cc54f2fbcd470d6f503b3ef628ae7e2900deb3d8cd80d91fdd9291` | 177 | `0x1bd53d8` |
| `/usr/lib/engines/.svn/text-base/libcswift.so.svn-base` | 23966 | `76fe2afa0b6770e7a438b09b3272a5540303a8e35af0773a5e7193ee8480ddfd` | 172 | `0x1bbc0e0` |
| `/usr/lib/engines/.svn/text-base/libgmp.so.svn-base` | 5675 | `783082f65b2e9345660ffc1f805159218695cebccbc0d9bdf3246d40e8288bcc` | 175 | `0x1bc9c10` |
| `/usr/lib/engines/.svn/text-base/libgost.so.svn-base` | 103662 | `51f1f160b262255ffe674c75f8b12c5ff8425e5a3a8e0c87d308afcb5f9373c2` | 170 | `0x1bb49b0` |
| `/usr/lib/engines/.svn/text-base/libnuron.so.svn-base` | 13745 | `e17cdb85db336e30d9128b13fbd29e8fb149d1a63915c23ca8d1d2095c128111` | 178 | `0x1bd8b40` |
| `/usr/lib/engines/.svn/text-base/libpadlock.so.svn-base` | 5683 | `87be87b905d20b88584e07b307ee387c17263dd44d33066f62cdba3c45a27a10` | 180 | `0x1bdf228` |
| `/usr/lib/engines/.svn/text-base/libsureware.so.svn-base` | 25600 | `14451737ebe0867f192599d9b7abe9384204d9c67f128d1930c17ebf72d56efa` | 173 | `0x1bc3590` |
| `/usr/lib/engines/.svn/text-base/libubsec.so.svn-base` | 20303 | `346a4c522f35d571acf463c638a1b609696deb24658eced38fe3d09051416a26` | 176 | `0x1bced40` |
| `/usr/lib/engines/lib4758cca.so` | 14372 | `0fb91d4fc457437938200b4ac97398970e0b46e44fe11258ef1464e840aada0e` | 200 | `0x1be5620` |
| `/usr/lib/engines/libaep.so` | 14476 | `1c4cd1a7ac991ad89e7d9248dc4c734152fd5a02e0fcbbdd9111075941c9dc07` | 158 | `0x1b6a230` |
| `/usr/lib/engines/libatalla.so` | 10500 | `638faa1099886cf7e191364a956fcc5fd72aa4f5d110274b90b996fedb181a1b` | 160 | `0x1b707f0` |
| `/usr/lib/engines/libcapi.so` | 3336 | `7f94c9dcd82671301773d9c0da22a5a2b9104f4166591514d887ae82cdad8e59` | 163 | `0x1b8b520` |
| `/usr/lib/engines/libchil.so` | 18808 | `9ff81ac578170dd3eb5d1de875303060ace31f095cd1aa572ac2e36ac85ed142` | 165 | `0x1b94af8` |
| `/usr/lib/engines/libcswift.so` | 18604 | `3da7e539eb59d5d842161207a211eca300ab77284b5ee9ece83b2feb4b0e22ed` | 164 | `0x1b8ffa8` |
| `/usr/lib/engines/libgmp.so` | 3336 | `2d3f675e5bd257875ff5af25e1607cd551595c2fc4d9d2bf965933ba7b6d0453` | 156 | `0x1b642f0` |
| `/usr/lib/engines/libgost.so` | 82972 | `144f6d46c2a579ff84edbac760fdd154e062b93570599526d734c820195fe24d` | 162 | `0x1b8a700` |
| `/usr/lib/engines/libnuron.so` | 9100 | `7c0c451437c2f4f6e8227ea05fc5670bcaeef72ddcfcda16a2fbb379c8d4728d` | 157 | `0x1b667f8` |
| `/usr/lib/engines/libpadlock.so` | 3340 | `4263ac93429072b14b5c1a2a82e2a9220142d016af1e0279c3d77295849cb749` | 166 | `0x1b95920` |
| `/usr/lib/engines/libsureware.so` | 18664 | `b15d88b9b3b603492667ce0c8f73cc63feda288cc175bcc16c564370e5648108` | 161 | `0x1b752b0` |
| `/usr/lib/engines/libubsec.so` | 14744 | `ee86508a560049caa33b22661b877e39b9c31bbba924125afd7f8dc2671cfdb5` | 159 | `0x1b6dd70` |
| `/usr/lib/libamba_msg_framework.so` | 9900 | `7fcdf302775b89c06f306c6d218967f11718029246c28272a529345dbfc9bbc6` | 236 | `0x21c9a28` |
| `/usr/lib/libamba_msg_framework.so.1` | 9900 | `7fcdf302775b89c06f306c6d218967f11718029246c28272a529345dbfc9bbc6` | 248 | `0x22417e0` |
| `/usr/lib/libambastoragenotifier.so` | 16948 | `69091309e89d0405ba14748651d1f50acb13a8eff1b33a0b2a569dc470e92e6a` | 245 | `0x221f828` |
| `/usr/lib/libambastoragenotifier.so.1` | 16948 | `69091309e89d0405ba14748651d1f50acb13a8eff1b33a0b2a569dc470e92e6a` | 153 | `0x1b633c8` |
| `/usr/lib/libambastream.so` | 31920 | `2211f1a0bb4868ea3845c57f796022a6f8b68b038ca874ae5b5502eff030ca6f` | 218 | `0x1cba620` |
| `/usr/lib/libambastream.so.1` | 31920 | `2211f1a0bb4868ea3845c57f796022a6f8b68b038ca874ae5b5502eff030ca6f` | 207 | `0x1c4c688` |
| `/usr/lib/libcrypto.so.1.0.0` | 1275532 | `5afd1c845ff993403ac1025e25ef5ec950479ed551b56de873d6fba7d2a03184` | 219 | `0x1dfbca0` |
| `/usr/lib/libcurl.so.4.2.0` | 234920 | `60336bafec51492aab57ab13810c4abd53eca8b68f20aa2e56c934e625e089a8` | 206 | `0x1c44768` |
| `/usr/lib/libev.so.4.0.0` | 39468 | `69e74934286f12e121494b17c0da915ac6bcfcc1ba3fe156f43960ca007816be` | 215 | `0x1cb1610` |
| `/usr/lib/libexpat.so` | 131812 | `f7d69d39c96996ad1a0539a3d3c5c519e9cf8ae30a3c9ff3670409f1f0a2653a` | 261 | `0x2429598` |
| `/usr/lib/libexpat.so.1` | 131812 | `f7d69d39c96996ad1a0539a3d3c5c519e9cf8ae30a3c9ff3670409f1f0a2653a` | 201 | `0x1c07538` |
| `/usr/lib/libexpat.so.1.6.0` | 131812 | `f7d69d39c96996ad1a0539a3d3c5c519e9cf8ae30a3c9ff3670409f1f0a2653a` | 254 | `0x226f6b8` |
| `/usr/lib/libffi.so` | 27504 | `97c63b2bd0b0508d2fbce330739b5a5d17cbd946a4bb7dce9faab39cfb08fb90` | 152 | `0x1b5dee0` |
| `/usr/lib/libffi.so.6` | 27504 | `97c63b2bd0b0508d2fbce330739b5a5d17cbd946a4bb7dce9faab39cfb08fb90` | 259 | `0x2407dc0` |
| `/usr/lib/libffi.so.6.0.1` | 27504 | `97c63b2bd0b0508d2fbce330739b5a5d17cbd946a4bb7dce9faab39cfb08fb90` | 230 | `0x1ee5d60` |
| `/usr/lib/libfuse.so.2.8.7` | 135748 | `382400fb0ce6f430183d514b849d16de67feeec28396677cdc385a80ca89f4dc` | 255 | `0x228b558` |
| `/usr/lib/libglib-2.0.so` | 1461984 | `05f18efae677b038fd9969f3ca39464ddc004d8e0ed1918a10f293dd9acdeb67` | 234 | `0x21c7100` |
| `/usr/lib/libglib-2.0.so.0` | 1461984 | `05f18efae677b038fd9969f3ca39464ddc004d8e0ed1918a10f293dd9acdeb67` | 256 | `0x23fc4f0` |
| `/usr/lib/libglib-2.0.so.0.3400.3` | 1461984 | `05f18efae677b038fd9969f3ca39464ddc004d8e0ed1918a10f293dd9acdeb67` | 231 | `0x20563d0` |
| `/usr/lib/libgmodule-2.0.so` | 12500 | `033702ccc4dce8b12767480fedcb8fb7ffbf54080e30935ed3de125b15741da6` | 257 | `0x23ff778` |
| `/usr/lib/libgmodule-2.0.so.0` | 12500 | `033702ccc4dce8b12767480fedcb8fb7ffbf54080e30935ed3de125b15741da6` | 249 | `0x2244a70` |
| `/usr/lib/libgmodule-2.0.so.0.3400.3` | 12500 | `033702ccc4dce8b12767480fedcb8fb7ffbf54080e30935ed3de125b15741da6` | 211 | `0x1c9fab8` |
| `/usr/lib/libgthread-2.0.so` | 3976 | `6e7ca1de4af2971c3d7a71252cc7e47495497859d3228f51427ed91c89fd0709` | 244 | `0x221b410` |
| `/usr/lib/libgthread-2.0.so.0` | 3976 | `6e7ca1de4af2971c3d7a71252cc7e47495497859d3228f51427ed91c89fd0709` | 203 | `0x1c086d0` |
| `/usr/lib/libgthread-2.0.so.0.3400.3` | 3976 | `6e7ca1de4af2971c3d7a71252cc7e47495497859d3228f51427ed91c89fd0709` | 225 | `0x1ed2df8` |
| `/usr/lib/libjson.so.0.0.1` | 22592 | `0ff1c28e11885df9eb229a4c220937ca7477aa1f195ce78b3451b7ad90aa32ef` | 251 | `0x224a5b8` |
| `/usr/lib/libmsgprocess.so` | 45032 | `7a78e8e26af4be7d3677fcbabde65ce39752c9939b6753d1d5fa23b6fd942377` | 148 | `0x1b56e48` |
| `/usr/lib/libmsgprocess.so.2` | 45032 | `7a78e8e26af4be7d3677fcbabde65ce39752c9939b6753d1d5fa23b6fd942377` | 241 | `0x221a168` |
| `/usr/lib/libnl-genl.so.3.0.0` | 12708 | `6610f25a2a88cbe792f59e3cceb660d6048918ace927d292410f64b0af1187be` | 253 | `0x224da18` |
| `/usr/lib/libnl-nf.so.3.0.0` | 45800 | `bcaa6011b474f7c6641324dfba40f6ef4801be63b7d080a90d5b2e220efabe0d` | 228 | `0x1ede608` |
| `/usr/lib/libnl-route.so.3.0.0` | 190732 | `a679d3cbb3ef5423a37a55a7520e9d474eb5a54f8aa8138093637768bf622608` | 238 | `0x21f9ec0` |
| `/usr/lib/libnl.so.3.0.0` | 70208 | `95ec224c0c0ba918077b0f102bf0e4543f26a6af0bc0012bc05554edc7137002` | 221 | `0x1e10640` |
| `/usr/lib/libpkgencap.so` | 3840 | `8568df56d9740503e58245e5bf896f4f63e28dc9598dd6c95a2a9970945b368c` | 217 | `0x1cb2708` |
| `/usr/lib/libpkgencap.so.1` | 3840 | `8568df56d9740503e58245e5bf896f4f63e28dc9598dd6c95a2a9970945b368c` | 208 | `0x1c4d6a8` |
| `/usr/lib/libssl.so.1.0.0` | 311540 | `43aac2653e60658fb1162c0df06486b172bc299a29d363f4eaf792869154b86c` | 209 | `0x1c9c738` |
| `/usr/lib/libstdc++.so.6.0.17` | 755684 | `5e8fce9f5ef2615fb95f2519374aa82913d613411198ce78c2c484d2137b88c0` | 222 | `0x1ecfbb8` |
| `/usr/lib/libusock.so` | 8012 | `3d2f02916f6ad75908df5ca75b28a0df5968e635598ae3b23dd1da62a531a65c` | 223 | `0x1ed1c58` |
| `/usr/lib/libusock.so.1` | 8012 | `3d2f02916f6ad75908df5ca75b28a0df5968e635598ae3b23dd1da62a531a65c` | 239 | `0x21fbf60` |
| `/usr/lib/libusock.so.1.0.0` | 8012 | `3d2f02916f6ad75908df5ca75b28a0df5968e635598ae3b23dd1da62a531a65c` | 220 | `0x1dfdd40` |
| `/usr/lib/libz.so.1.2.5` | 72420 | `88a80aabecb281d9c4ee72b3ead13a95b7ec0d5982c7a4b90ce2e46c3fe2674c` | 240 | `0x220ee88` |
| `/usr/lib/libzbar.so.0.2.0` | 117352 | `4973d038636b67618a0683eea170d3e9ff7c55c80f6fb985a0a2ccce47542270` | 247 | `0x223e0d8` |
| `/usr/local/bcmdhd/bcmdhd.ko` | 619632 | `148a189c39f59d92f95da09489d0b6f605d6bca4142e0c685e9bc1ea22a9f110` | 466 | `0x2726690` |
| `/usr/local/bcmdhd/brcm_patchram_plus` | 11080 | `731605a40e8abbbbf9e025f458dc88bfcf8b2898783feeb21fde9ac435be973a` | 463 | `0x2637968` |
| `/usr/local/bcmdhd/bt.hcd` | 18152 | `765ea905cd77d6371355ee321b7183439dea3576251d054fd5a218e5cf34ea6a` | 471 | `0x28b1278` |
| `/usr/local/bcmdhd/fw_apsta.bin` | 394867 | `95ab7816294cdb79fc9a1df8a781dce75ecd66171c20979ef85c4a9d25c4ee23` | 470 | `0x28ac9b8` |
| `/usr/local/bcmdhd/mfg_fw_apsta.bin` | 326846 | `4d068f965f700ac484c7a8198a29d07b3b2b167c5a076a457c5051bad50040f1` | 464 | `0x2689f70` |
| `/usr/local/bcmdhd/nvram.txt` | 1073 | `648632a41adc19e21fc83da11eb24c8a4787afe89893fc8fb8c00728f0c3e949` | 467 | `0x2726be0` |
| `/usr/local/bcmdhd/wifi_start_profile.sh` | 372 | `e71dc57d53e3e1a86d63ca9c7d5fce170f07cafdedaae9b109a1d5eced2b93dd` | 473 | `0x29b7ba8` |
| `/usr/local/bcmdhd/wl` | 1078488 | `00ae63694cd567704db0aa5c303b35b27e9230893675f14f9639b2a519556987` | 469 | `0x2848758` |
| `/usr/local/bcmdhd/wpa_cli` | 70336 | `0b5357df840b9413c06f71281edcd9d8c1447d953ecf48bc4ae471c49ee8bd58` | 468 | `0x27382e8` |
| `/usr/local/bcmdhd/wpa_supplicant` | 1041348 | `30a07db08f6cff25088acb556a2558232dfa1a617166079408b3b350f11224fb` | 472 | `0x29b7918` |
| `/usr/local/bcmdhd/wpa_supplicant.ap.conf` | 219 | `5c1c0b7d1e3aa0017cd359a9bd2cd08278a6b6d9c648e9a0dc749116f1fb98a4` | 465 | `0x268a170` |
| `/usr/local/sbin/kill.sh` | 270 | `faea40b3afc2d952a199e65166f8946e4bfcd85e8ef36f65380b7739496dadf2` | 555 | `0x29d41c0` |
| `/usr/local/sbin/launcher.sh` | 509 | `912bf1957220111430e405324f4c17507c211314213ee0377d188fe229ffd7fb` | 556 | `0x29d44d0` |
| `/usr/local/share/script/.svn/entries` | 1358 | `a47e35effb83cbba188c2855ecc82b161fcb7875b5050ac914275a354f21ae9d` | 537 | `0x29d1eb0` |
| `/usr/local/share/script/.svn/prop-base/amba_reconnection.sh.svn-base` | 30 | `3e8f073fcf7755203556b16a23e0547bf7f235f8fae4da5d12bb2fd8d780e988` | 547 | `0x29d2878` |
| `/usr/local/share/script/.svn/prop-base/ambernation.sh.svn-base` | 30 | `3e8f073fcf7755203556b16a23e0547bf7f235f8fae4da5d12bb2fd8d780e988` | 543 | `0x29d2370` |
| `/usr/local/share/script/.svn/prop-base/cherokee_monitor.sh.svn-base` | 30 | `3e8f073fcf7755203556b16a23e0547bf7f235f8fae4da5d12bb2fd8d780e988` | 549 | `0x29d2b00` |
| `/usr/local/share/script/.svn/prop-base/restart_webserver.sh.svn-base` | 30 | `3e8f073fcf7755203556b16a23e0547bf7f235f8fae4da5d12bb2fd8d780e988` | 546 | `0x29d2730` |
| `/usr/local/share/script/.svn/prop-base/sd_script.sh.svn-base` | 30 | `3e8f073fcf7755203556b16a23e0547bf7f235f8fae4da5d12bb2fd8d780e988` | 545 | `0x29d25f0` |
| `/usr/local/share/script/.svn/prop-base/tcp_script.sh.svn-base` | 30 | `3e8f073fcf7755203556b16a23e0547bf7f235f8fae4da5d12bb2fd8d780e988` | 544 | `0x29d24b0` |
| `/usr/local/share/script/.svn/prop-base/tcp_tuner.sh.svn-base` | 30 | `3e8f073fcf7755203556b16a23e0547bf7f235f8fae4da5d12bb2fd8d780e988` | 548 | `0x29d29c0` |
| `/usr/local/share/script/.svn/text-base/amba_reconnection.sh.svn-base` | 310 | `bfea315f2959cdf06966e9f62635835a73806a5e7e6f9f7a43e72d98f2ac02a2` | 534 | `0x29d0d18` |
| `/usr/local/share/script/.svn/text-base/ambernation.sh.svn-base` | 149 | `f40276bb7f64f4e4d2df54971229d1d7bbbb37ebf67412035d8c356368f8941e` | 530 | `0x29d0498` |
| `/usr/local/share/script/.svn/text-base/cherokee_monitor.sh.svn-base` | 1410 | `194248b1b728f2b1953079b9f63989c609b725b5c026413625320eab0dfe22bc` | 536 | `0x29d1750` |
| `/usr/local/share/script/.svn/text-base/restart_webserver.sh.svn-base` | 112 | `e9fce187fddce52260dd6283a02690e19478eefd5796990b5c63a5ea9894965f` | 533 | `0x29d0ab8` |
| `/usr/local/share/script/.svn/text-base/sd_script.sh.svn-base` | 473 | `da4f664581c3a3b44932ffdc6fc03950046406a837ba62c7ea72842afef01168` | 532 | `0x29d0928` |
| `/usr/local/share/script/.svn/text-base/tcp_script.sh.svn-base` | 107 | `303641e3f4a9b326c6f88e53cdf805e300438cf31b43c3549ad8e3748ccfee39` | 531 | `0x29d0628` |
| `/usr/local/share/script/.svn/text-base/tcp_tuner.sh.svn-base` | 611 | `f33ed5a764ce07b4cf0d3d60a3b37c4912a5348a5dcfcfccb6af21457caac090` | 535 | `0x29d10a8` |
| `/usr/local/share/script/Nick_AP_test.sh` | 193 | `ef75f24273e98045e711bb11e256db204dd1723cf3c6a4eb6ad202906cffa06f` | 484 | `0x29bbce8` |
| `/usr/local/share/script/Nick_WD_test.sh` | 195 | `21cd6c1466d83a10ebbc26a8b1ee07200a08c2d24e52e321832f75fbf093b0cc` | 525 | `0x29cf290` |
| `/usr/local/share/script/amba.html` | 470 | `164ad6368d67d860b7f18598e28c05533778f94383ac5ce4f044eda0a99ea559` | 478 | `0x29b8308` |
| `/usr/local/share/script/amba_reconnection.sh` | 310 | `bfea315f2959cdf06966e9f62635835a73806a5e7e6f9f7a43e72d98f2ac02a2` | 479 | `0x29b8558` |
| `/usr/local/share/script/ambernation.sh` | 149 | `f40276bb7f64f4e4d2df54971229d1d7bbbb37ebf67412035d8c356368f8941e` | 495 | `0x29bf860` |
| `/usr/local/share/script/ap.sh` | 2319 | `6511d182b296787fce296c72b6d425e0a7ec520b20879fef89d11ef9614e6cd6` | 516 | `0x29ca998` |
| `/usr/local/share/script/ap_start.sh` | 8636 | `2743dadc6ae34facfbe5917f5a326a9ab4fcb794ddac9c82576fe6d0ebdd6caa` | 522 | `0x29cde80` |
| `/usr/local/share/script/bt.conf` | 1034 | `4476f3c433adb9af929c8091803c6a5bca93e14821d2df86ce843a0bfcef5986` | 502 | `0x29c5200` |
| `/usr/local/share/script/bt_le_connect_hook.sh` | 1746 | `dd3ffa3c8b6cba237fc63eedc70ac1a277443028f343492e513f3efa83760595` | 517 | `0x29cb180` |
| `/usr/local/share/script/bt_preload.sh` | 522 | `a504d5d73a9a5b7fca7abd61f961ec7b011f9d833307ea0a8ff59e307929539d` | 487 | `0x29bc5f0` |
| `/usr/local/share/script/bt_sco_disconnect_hook.sh` | 182 | `7be167aa07109067b04bf52c37cfb093aa909f12f683934b7784cffe8013546f` | 506 | `0x29c6bc8` |
| `/usr/local/share/script/bt_speakergain.sh` | 868 | `7bab1967a333b59e2fa3e22fb87f14ecabc69826248aa95082dbd8ebceea5155` | 492 | `0x29be9c8` |
| `/usr/local/share/script/bt_start.sh` | 7923 | `215b8e8c39d22c04209755a34e97a0faeba9a6bea449a506b0fef22b681630f9` | 482 | `0x29bb948` |
| `/usr/local/share/script/bt_stop.sh` | 639 | `4eb962c6e680d3e7abdbd1de903a4a35d2b210a133b4117e377a9dc6a7c993e4` | 511 | `0x29c8ea8` |
| `/usr/local/share/script/cec_ap_start.sh` | 2747 | `c211de5b4d65149a2310b3f64198dc3abaa00622410ac29f0bfa1fd5763d6a71` | 508 | `0x29c8340` |
| `/usr/local/share/script/cec_load.sh` | 989 | `12bb7c8d27880e9003d53c62fdf94c49f3bd2166184f49cdcc6cd407a2353294` | 509 | `0x29c8838` |
| `/usr/local/share/script/cec_p2p_start.sh` | 1901 | `ae37549f41fa3ea07233f34edc154a9c36e0652125c7c1482447a4d63c002e46` | 490 | `0x29bde38` |
| `/usr/local/share/script/cec_pure_sta.sh` | 942 | `b43d87b07c35a0b6e6923b9bba7fcc600c58c89a35ae56a0487b7f319684d4e2` | 489 | `0x29bd5b0` |
| `/usr/local/share/script/cec_station_start.sh` | 1991 | `1704b67424506741764bb96cd872138f055963979777e4dc81dd8b4cb874b23e` | 504 | `0x29c6180` |
| `/usr/local/share/script/cec_wifi_stop.sh` | 470 | `f5ba2e867ffb6dcc5975dedf2bcab8497143772b52ea6a3cedbdc5a63640adbc` | 513 | `0x29c9320` |
| `/usr/local/share/script/cherokee_monitor.sh` | 1410 | `194248b1b728f2b1953079b9f63989c609b725b5c026413625320eab0dfe22bc` | 503 | `0x29c5898` |
| `/usr/local/share/script/gen_ap_conf.sh` | 1321 | `b947b78b93ef7e8c41b1a869e2abbd0bb0debe0f5f1188a9c91e66e4589d9d72` | 527 | `0x29d02e8` |
| `/usr/local/share/script/gen_p2p_conf.sh` | 3379 | `584617168495f2aefc01a4696ad19d06571068224ee3e91dd83097d5745e948a` | 523 | `0x29cecd0` |
| `/usr/local/share/script/gen_sta_conf.sh` | 707 | `b00eb08997f0e2a4b2b5cc02faab6d6972f1e14335f3e7216bf8f5b98e9e3d6a` | 524 | `0x29cf0b0` |
| `/usr/local/share/script/hostapd.conf` | 237 | `8a1ee2c0b501dee8ef764ea2ca9a08e32cf67c62a4cb80b8daa2ae062be87cab` | 521 | `0x29cbb48` |
| `/usr/local/share/script/load.sh` | 1114 | `c350be6052d895ac4748f45d0400aad89f929bb4f82298e07cc551f20007fdab` | 514 | `0x29c98a0` |
| `/usr/local/share/script/lte.conf` | 447 | `fd43e02a0dc0f72054193725384071524028f3728c9e3442aeb923e22ec240a1` | 510 | `0x29c8b10` |
| `/usr/local/share/script/lte_start.sh` | 2728 | `3ef104ade67d65e47ac497e541c61328a91e21f00afba06d2b3861849e484c65` | 498 | `0x29c1bd8` |
| `/usr/local/share/script/p2p.sh` | 2300 | `7b09fd4e8aa9bbe066c6edf2fd7c6e5a880369f8054cac53779d4ce81449709b` | 526 | `0x29cfca8` |
| `/usr/local/share/script/p2p_start.sh` | 3683 | `156b1b445b438be6fcc9e49a9fe39ace69cc9d50c04a6314bfdf6cd94f2c7d01` | 500 | `0x29c2ec8` |
| `/usr/local/share/script/preload.sh` | 315 | `36d9ee298137e92c5d1667039d352e540e58dd178c358cf1bdb485ae9f5c11be` | 481 | `0x29b9908` |
| `/usr/local/share/script/restart_webserver.sh` | 112 | `e9fce187fddce52260dd6283a02690e19478eefd5796990b5c63a5ea9894965f` | 486 | `0x29bc2c0` |
| `/usr/local/share/script/sd_script.sh` | 473 | `da4f664581c3a3b44932ffdc6fc03950046406a837ba62c7ea72842afef01168` | 519 | `0x29cb748` |
| `/usr/local/share/script/sta.sh` | 893 | `dc8a731cca33c08189b8d9fb2fb5053231a370b3ca66ebada328c0f886d56c3b` | 497 | `0x29bfed0` |
| `/usr/local/share/script/sta_start.sh` | 4099 | `0a98bf72fb9cbbfce48630ed8248cf0c3e0718e0ecccf2a305d2a8b62ba1246d` | 480 | `0x29b96b0` |
| `/usr/local/share/script/t_gpio.sh` | 1470 | `1d93a52b5400e60d17a5c47e0386849753321b01fd68248cee775b37ca8618e7` | 515 | `0x29c9f70` |
| `/usr/local/share/script/tcp_script.sh` | 107 | `303641e3f4a9b326c6f88e53cdf805e300438cf31b43c3549ad8e3748ccfee39` | 512 | `0x29c9030` |
| `/usr/local/share/script/tcp_tuner.sh` | 611 | `f33ed5a764ce07b4cf0d3d60a3b37c4912a5348a5dcfcfccb6af21457caac090` | 493 | `0x29bed50` |
| `/usr/local/share/script/unload.sh` | 99 | `37ddf08b93d349fc568b33ad2be388684baaf54bfbfeb3ad64635f850aad4dfa` | 552 | `0x29d3a30` |
| `/usr/local/share/script/watchdog_dhcpd.sh` | 2516 | `fd07c5a549aca6d47420bbd2577bf9bd79049ada350487c6522231954aed7fcd` | 488 | `0x29bd0e0` |
| `/usr/local/share/script/web.sh` | 304 | `87b40f14d8bf2f50ca098a30e6f85bdd1ea6b0ae56f57da5cfe74d366ecba4e5` | 477 | `0x29b8020` |
| `/usr/local/share/script/web_ctrl.html` | 221 | `c18297f81de2b974792285052c2b34234e3861e6bfe0a505df2b00d57d186011` | 520 | `0x29cb940` |
| `/usr/local/share/script/wifi.ap.conf` | 192 | `680f6f94d2861fdd74343a301c521ca1846893bad18baf971d1e70c4aa3bcc7e` | 496 | `0x29bfa38` |
| `/usr/local/share/script/wifi.conf` | 2114 | `a49e11b4cab4b02e16315fcf3c8b51c6cecccfb2e5e012163a9c968d0e5c5f71` | 494 | `0x29bf6b0` |
| `/usr/local/share/script/wifi.p2p.conf` | 161 | `a320d40b8cc6b9dec1f5f66fdb0d78c77376a0b624df04332d4678c8fac7cae0` | 483 | `0x29bbb08` |
| `/usr/local/share/script/wifi.sta.conf` | 47 | `4f1e87226190d797633feb26d31fc2c5315b8ab50e889adfecb83675c3e3c64b` | 476 | `0x29b7dd8` |
| `/usr/local/share/script/wifi_mdev_action.sh` | 589 | `2aa429c36a3fbfbb3295feccf2bf4c75098c8269c679a9f55be4633485173f8c` | 499 | `0x29c1f40` |
| `/usr/local/share/script/wifi_softmac.sh` | 425 | `4704c37231430b40f3d1e7f8e00a224fb1a2cc530d9d0a0c752ec5e45d70a2b1` | 518 | `0x29cb450` |
| `/usr/local/share/script/wifi_start.sh` | 2524 | `6b249d57e1e67042f9d00640ac75a152b92e0aed39093fc0855ff7aced583b14` | 551 | `0x29d38b0` |
| `/usr/local/share/script/wifi_status.sh` | 1879 | `70bd1eab6da69ad93a1dda23054405e3e87c0d23709d9fba5af1466d27ffeefd` | 505 | `0x29c69f8` |
| `/usr/local/share/script/wifi_stop.sh` | 2679 | `fbb6a4443de16746d81b651afc65a57a6e4666cd3b1ab30e9d4b74477de7a385` | 507 | `0x29c7768` |
| `/usr/local/share/script/wowlan.sh` | 1520 | `c15fbb40ae5eac8dfc5fdac5a1736a005755240ae5b82ac78dcc552a6c318dfb` | 491 | `0x29be548` |
| `/usr/local/share/script/wpa_event.sh` | 7368 | `0bec948e517c10960f52ab86442639416f13ee9916da1f0758e2300b2eaf95a3` | 501 | `0x29c4cd8` |
| `/usr/local/share/script/wpa_supplicant.ap.conf` | 813 | `0790a58d15a82db539729f5c34c14e37655552f178c8fb365aec04ef4dff8619` | 485 | `0x29bc130` |
| `/usr/local/share/script/wpa_supplicant.conf` | 647 | `9717a6fd6f6920b1a2909b39ec990f8ea9e2e56b01c5a6f6f4886e8072b934a6` | 553 | `0x29d3dd0` |
| `/usr/sbin/cherokee-worker` | 533444 | `0a474afa602e0ffe919d1596783c991a297e0384e66f9c15453c9ecac9cbc3eb` | 710 | `0x2aaf798` |
| `/usr/sbin/dnsmasq` | 141456 | `42714c632a7a761305f0fd0d65301c18f8a2b7258bb464ab9410d5ebb685693d` | 731 | `0x2ad4d50` |
| `/usr/sbin/iw` | 104972 | `4433e67c3de8c766f49024f3a3a23ffc99b7a16a6ecce34825e6d7c23d44b6f1` | 709 | `0x2a28c90` |
| `/usr/share/cgi/cgi` | 30632 | `13ddeca84ba9144139f4f1b1fc96429ea5206a00bc8a5da9209da5d7e7b63cd9` | 703 | `0x2a0d508` |
| `/usr/share/cgi/picture/1080p30.jpg` | 2050 | `f9e167a29413eeab39ce0ccce29c74672d6b1de13368cd2b009925acb67414c0` | 702 | `0x2a05a18` |
| `/usr/share/cgi/picture/5M.jpg` | 2054 | `38177666311ea9cc9153cffd30e10333fd856aab3874fad086caa0979dda7ed2` | 700 | `0x2a047c8` |
| `/usr/share/cgi/picture/720p30.jpg` | 1927 | `6ac2c4caab57f4eb49f8ad7cef6ff22828106eb8ef29190e748ceb7c276de532` | 699 | `0x2a03ea8` |
| `/usr/share/cgi/picture/720p60.jpg` | 2062 | `339f0d08fdb584d019690868e2f39a6c922ebc5d36424e5c09c79a61635cd83a` | 698 | `0x2a03608` |
| `/usr/share/cgi/picture/960p30.jpg` | 2719 | `534e5e31fcc41c67eebe346a6aa92e9a5ae41a684e97d01a951c5c38cca3d9d0` | 697 | `0x2a02ce0` |
| `/usr/share/cgi/picture/wvga.jpg` | 2075 | `376382148875e236250bed0cbfa41c53b4d12b4c2d824581253c017b94be6356` | 701 | `0x2a050f8` |
| `/usr/share/cherokee/.svn/entries` | 276 | `b6cdd96bb03ea03e00b7e21300a737517105f30989d326c9dd82e90c663c24f5` | 685 | `0x2a007f0` |
| `/usr/share/cherokee/icons/.svn/entries` | 4591 | `d42eaf29b64be326bb007cb552a8502db6ddb441e259b684e047ae8411695cfc` | 614 | `0x29f9a38` |
| `/usr/share/cherokee/icons/.svn/prop-base/amba_logo.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 643 | `0x29fc088` |
| `/usr/share/cherokee/icons/.svn/prop-base/arrow_turn_left.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 632 | `0x29fb090` |
| `/usr/share/cherokee/icons/.svn/prop-base/blank.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 625 | `0x29fa660` |
| `/usr/share/cherokee/icons/.svn/prop-base/bomb.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 646 | `0x29fc4d8` |
| `/usr/share/cherokee/icons/.svn/prop-base/camera.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 638 | `0x29fb948` |
| `/usr/share/cherokee/icons/.svn/prop-base/cd.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 642 | `0x29fbf20` |
| `/usr/share/cherokee/icons/.svn/prop-base/color_wheel.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 641 | `0x29fbda8` |
| `/usr/share/cherokee/icons/.svn/prop-base/control_play.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 621 | `0x29fa098` |
| `/usr/share/cherokee/icons/.svn/prop-base/css.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 647 | `0x29fc648` |
| `/usr/share/cherokee/icons/.svn/prop-base/cup.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 623 | `0x29fa380` |
| `/usr/share/cherokee/icons/.svn/prop-base/email.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 633 | `0x29fb208` |
| `/usr/share/cherokee/icons/.svn/prop-base/film.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 622 | `0x29fa210` |
| `/usr/share/cherokee/icons/.svn/prop-base/folder.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 628 | `0x29faac0` |
| `/usr/share/cherokee/icons/.svn/prop-base/font.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 644 | `0x29fc1f8` |
| `/usr/share/cherokee/icons/.svn/prop-base/html.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 645 | `0x29fc368` |
| `/usr/share/cherokee/icons/.svn/prop-base/music.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 631 | `0x29faf20` |
| `/usr/share/cherokee/icons/.svn/prop-base/package.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 637 | `0x29fb7d8` |
| `/usr/share/cherokee/icons/.svn/prop-base/page_white.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 624 | `0x29fa4f0` |
| `/usr/share/cherokee/icons/.svn/prop-base/page_white_acrobat.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 627 | `0x29fa948` |
| `/usr/share/cherokee/icons/.svn/prop-base/page_white_actionscript.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 640 | `0x29fbc28` |
| `/usr/share/cherokee/icons/.svn/prop-base/page_white_c.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 629 | `0x29fac30` |
| `/usr/share/cherokee/icons/.svn/prop-base/page_white_go.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 634 | `0x29fb378` |
| `/usr/share/cherokee/icons/.svn/prop-base/page_white_office.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 626 | `0x29fa7d0` |
| `/usr/share/cherokee/icons/.svn/prop-base/page_white_php.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 636 | `0x29fb660` |
| `/usr/share/cherokee/icons/.svn/prop-base/page_white_text.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 630 | `0x29fada8` |
| `/usr/share/cherokee/icons/.svn/prop-base/printer.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 639 | `0x29fbab8` |
| `/usr/share/cherokee/icons/.svn/prop-base/ruby.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 635 | `0x29fb4f0` |
| `/usr/share/cherokee/icons/.svn/prop-base/script.png.svn-base` | 79 | `f4e191ac577540a75ba4410f85d32542dff9838bf62f685d53834d252bb1a8d9` | 620 | `0x29f9f28` |
| `/usr/share/cherokee/icons/.svn/text-base/amba_logo.png.svn-base` | 47657 | `30521dde00a0f79ab3edabab4fd304211171febec6e0bc268ff2e19d83686b56` | 609 | `0x29f77e0` |
| `/usr/share/cherokee/icons/.svn/text-base/arrow_turn_left.png.svn-base` | 516 | `bd8d52663e80f9ec52f7959cef22942ac3ce390dfb1e73c12d44c0aa24df1ab9` | 598 | `0x29e9420` |
| `/usr/share/cherokee/icons/.svn/text-base/blank.png.svn-base` | 183 | `afeb2da14240b189387c0535845559db614a0b01da424659ed8a6cd1c813fa45` | 591 | `0x29e7d68` |
| `/usr/share/cherokee/icons/.svn/text-base/bomb.png.svn-base` | 793 | `9bdf00d993ab1eb4910ddc51f4afa5e0f90371a0137a7e64a355e39dbe82f331` | 612 | `0x29f82e0` |
| `/usr/share/cherokee/icons/.svn/text-base/camera.png.svn-base` | 665 | `e3d659f23445b0f80dce9de9454afc37a2bebc84c84a8207712e026d510b73a5` | 604 | `0x29eaa50` |
| `/usr/share/cherokee/icons/.svn/text-base/cd.png.svn-base` | 673 | `d925a3363886edd75eb3d6ac07ef2fc7f9541c2ac8f9e4007b49ba19dcede361` | 608 | `0x29eba88` |
| `/usr/share/cherokee/icons/.svn/text-base/color_wheel.png.svn-base` | 892 | `1b4e7f9926445cdda25e2b1260de815260c966c234605becde67a66433a77eef` | 607 | `0x29eb6b8` |
| `/usr/share/cherokee/icons/.svn/text-base/control_play.png.svn-base` | 592 | `2be1b8f223cd220b486512db9c4562f4274d1b83bf2f236ebce77edc008e2b7e` | 587 | `0x29e71f0` |
| `/usr/share/cherokee/icons/.svn/text-base/css.png.svn-base` | 524 | `230446b0394d63a3b11d56ab048995c44accdaeb12fe473de2a9f4b598288923` | 613 | `0x29f8610` |
| `/usr/share/cherokee/icons/.svn/text-base/cup.png.svn-base` | 633 | `85b54801920daa6c3ca943663de8ee78cb4ae16fe691c61fd7e1806e2bdb7198` | 589 | `0x29e7948` |
| `/usr/share/cherokee/icons/.svn/text-base/email.png.svn-base` | 641 | `a24928edf1879f7e3ca1e6b8213f12a7b8d229d1a134a5413299c86b31d53552` | 599 | `0x29e97d0` |
| `/usr/share/cherokee/icons/.svn/text-base/film.png.svn-base` | 653 | `e4f0c87893305615c526a1b7aea7dddc50e711d1bfa97b19bc04419968ff177c` | 588 | `0x29e75a8` |
| `/usr/share/cherokee/icons/.svn/text-base/folder.png.svn-base` | 537 | `d049b83cadc5ae55a1639837a7653db1def729761f1913ee5dc4e4eb47fbd2a6` | 594 | `0x29e8858` |
| `/usr/share/cherokee/icons/.svn/text-base/font.png.svn-base` | 567 | `6cb1b3cb85a08836e76fac5bed67c56249b52f9f4bc72d2631cbe7e0f2956953` | 610 | `0x29f7b38` |
| `/usr/share/cherokee/icons/.svn/text-base/html.png.svn-base` | 578 | `39120ed2f129bb1fc5c8140e6f60c01e8692fc7be7d3fc5ee13d2bce47275b65` | 611 | `0x29f7ea0` |
| `/usr/share/cherokee/icons/.svn/text-base/music.png.svn-base` | 385 | `398885985d023bc8fb7a056633775d9f32f67d187f73ac53d385c210bb4474a6` | 597 | `0x29e90f8` |
| `/usr/share/cherokee/icons/.svn/text-base/package.png.svn-base` | 853 | `3427654727cda23f9b123f314a8f21c6ebe0ba94c4828a4d69135cc1d048b832` | 603 | `0x29ea690` |
| `/usr/share/cherokee/icons/.svn/text-base/page_white.png.svn-base` | 294 | `55686d27b3fb5fd43abbae4afcbbebfe39b3f58bd1ef4babe39dd1939451933a` | 590 | `0x29e7b90` |
| `/usr/share/cherokee/icons/.svn/text-base/page_white_acrobat.png.svn-base` | 591 | `27420ea72e036ea1511bf0a0a4b263a02a2bf52ecd0e297c05ea1d50e7bb218a` | 593 | `0x29e8510` |
| `/usr/share/cherokee/icons/.svn/text-base/page_white_actionscript.png.svn-base` | 664 | `d50ec21e543143e64227ad6b81d0d2bf54b16769b875c13a12580969de7f91ee` | 606 | `0x29eb208` |
| `/usr/share/cherokee/icons/.svn/text-base/page_white_c.png.svn-base` | 587 | `46d20ba84dfa4a64d51f0db2c253b74b1f4d95ecf4d79da0cfbb65536357619c` | 595 | `0x29e8bc8` |
| `/usr/share/cherokee/icons/.svn/text-base/page_white_go.png.svn-base` | 612 | `918b2a2ba8bd4494b11c4a930fd2753434ebfc717e63961682c261281b5ad341` | 600 | `0x29e9b58` |
| `/usr/share/cherokee/icons/.svn/text-base/page_white_office.png.svn-base` | 779 | `542b1fa74168b613d0abcaf684e6190ae52432c267467c8346e56dfa6276620b` | 592 | `0x29e8198` |
| `/usr/share/cherokee/icons/.svn/text-base/page_white_php.png.svn-base` | 538 | `43feb0939cf820a2170fbbdb9a3099670ac424b71c58426d9efc71ecb20da2d7` | 602 | `0x29ea210` |
| `/usr/share/cherokee/icons/.svn/text-base/page_white_text.png.svn-base` | 342 | `41cfecf2bc4115c9f077c31f4034eec2df595a68d2a1177faed5bb2daffb91e7` | 596 | `0x29e8e48` |
| `/usr/share/cherokee/icons/.svn/text-base/printer.png.svn-base` | 731 | `0a0b4e23faf1f6fdecceeb8fec7d289293e33e2f85bc115d855d69877bcb2d3a` | 605 | `0x29eae50` |
| `/usr/share/cherokee/icons/.svn/text-base/ruby.png.svn-base` | 592 | `2147aee6630141d92a1ec804536737a9c5c68b66bcad0dd72e8edec587b10ab9` | 601 | `0x29e9ed0` |
| `/usr/share/cherokee/icons/.svn/text-base/script.png.svn-base` | 748 | `e8505eb0d391c398f6eac0cf68db8d2e5e013fc42ce2ddc05960e5a2c3bbb186` | 586 | `0x29e6e80` |
| `/usr/share/cherokee/icons/amba_logo.png` | 47657 | `30521dde00a0f79ab3edabab4fd304211171febec6e0bc268ff2e19d83686b56` | 565 | `0x29e2b90` |
| `/usr/share/cherokee/icons/arrow_turn_left.png` | 516 | `bd8d52663e80f9ec52f7959cef22942ac3ce390dfb1e73c12d44c0aa24df1ab9` | 564 | `0x29d5610` |
| `/usr/share/cherokee/icons/blank.png` | 183 | `afeb2da14240b189387c0535845559db614a0b01da424659ed8a6cd1c813fa45` | 570 | `0x29e3c10` |
| `/usr/share/cherokee/icons/bomb.png` | 793 | `9bdf00d993ab1eb4910ddc51f4afa5e0f90371a0137a7e64a355e39dbe82f331` | 577 | `0x29e56f8` |
| `/usr/share/cherokee/icons/camera.png` | 665 | `e3d659f23445b0f80dce9de9454afc37a2bebc84c84a8207712e026d510b73a5` | 568 | `0x29e3648` |
| `/usr/share/cherokee/icons/cd.png` | 673 | `d925a3363886edd75eb3d6ac07ef2fc7f9541c2ac8f9e4007b49ba19dcede361` | 652 | `0x29fd5a0` |
| `/usr/share/cherokee/icons/color_wheel.png` | 892 | `1b4e7f9926445cdda25e2b1260de815260c966c234605becde67a66433a77eef` | 575 | `0x29e4f70` |
| `/usr/share/cherokee/icons/control_play.png` | 592 | `2be1b8f223cd220b486512db9c4562f4274d1b83bf2f236ebce77edc008e2b7e` | 651 | `0x29fd1d8` |
| `/usr/share/cherokee/icons/css.png` | 524 | `230446b0394d63a3b11d56ab048995c44accdaeb12fe473de2a9f4b598288923` | 653 | `0x29fd8c0` |
| `/usr/share/cherokee/icons/cup.png` | 633 | `85b54801920daa6c3ca943663de8ee78cb4ae16fe691c61fd7e1806e2bdb7198` | 574 | `0x29e4ae0` |
| `/usr/share/cherokee/icons/email.png` | 641 | `a24928edf1879f7e3ca1e6b8213f12a7b8d229d1a134a5413299c86b31d53552` | 567 | `0x29e3290` |
| `/usr/share/cherokee/icons/film.png` | 653 | `e4f0c87893305615c526a1b7aea7dddc50e711d1bfa97b19bc04419968ff177c` | 561 | `0x29d4b18` |
| `/usr/share/cherokee/icons/folder.png` | 537 | `d049b83cadc5ae55a1639837a7653db1def729761f1913ee5dc4e4eb47fbd2a6` | 650 | `0x29fce70` |
| `/usr/share/cherokee/icons/font.png` | 567 | `6cb1b3cb85a08836e76fac5bed67c56249b52f9f4bc72d2631cbe7e0f2956953` | 576 | `0x29e52c0` |
| `/usr/share/cherokee/icons/html.png` | 578 | `39120ed2f129bb1fc5c8140e6f60c01e8692fc7be7d3fc5ee13d2bce47275b65` | 566 | `0x29e2ef0` |
| `/usr/share/cherokee/icons/music.png` | 385 | `398885985d023bc8fb7a056633775d9f32f67d187f73ac53d385c210bb4474a6` | 578 | `0x29e5998` |
| `/usr/share/cherokee/icons/package.png` | 853 | `3427654727cda23f9b123f314a8f21c6ebe0ba94c4828a4d69135cc1d048b832` | 562 | `0x29d4f88` |
| `/usr/share/cherokee/icons/page_white.png` | 294 | `55686d27b3fb5fd43abbae4afcbbebfe39b3f58bd1ef4babe39dd1939451933a` | 649 | `0x29fcb38` |
| `/usr/share/cherokee/icons/page_white_acrobat.png` | 591 | `27420ea72e036ea1511bf0a0a4b263a02a2bf52ecd0e297c05ea1d50e7bb218a` | 571 | `0x29e3f78` |
| `/usr/share/cherokee/icons/page_white_actionscript.png` | 664 | `d50ec21e543143e64227ad6b81d0d2bf54b16769b875c13a12580969de7f91ee` | 573 | `0x29e4738` |
| `/usr/share/cherokee/icons/page_white_c.png` | 587 | `46d20ba84dfa4a64d51f0db2c253b74b1f4d95ecf4d79da0cfbb65536357619c` | 580 | `0x29e6088` |
| `/usr/share/cherokee/icons/page_white_go.png` | 612 | `918b2a2ba8bd4494b11c4a930fd2753434ebfc717e63961682c261281b5ad341` | 579 | `0x29e5d18` |
| `/usr/share/cherokee/icons/page_white_office.png` | 779 | `542b1fa74168b613d0abcaf684e6190ae52432c267467c8346e56dfa6276620b` | 581 | `0x29e64b8` |
| `/usr/share/cherokee/icons/page_white_php.png` | 538 | `43feb0939cf820a2170fbbdb9a3099670ac424b71c58426d9efc71ecb20da2d7` | 583 | `0x29e6a70` |
| `/usr/share/cherokee/icons/page_white_text.png` | 342 | `41cfecf2bc4115c9f077c31f4034eec2df595a68d2a1177faed5bb2daffb91e7` | 582 | `0x29e6730` |
| `/usr/share/cherokee/icons/printer.png` | 731 | `0a0b4e23faf1f6fdecceeb8fec7d289293e33e2f85bc115d855d69877bcb2d3a` | 569 | `0x29e3a40` |
| `/usr/share/cherokee/icons/ruby.png` | 592 | `2147aee6630141d92a1ec804536737a9c5c68b66bcad0dd72e8edec587b10ab9` | 563 | `0x29d52f0` |
| `/usr/share/cherokee/icons/script.png` | 748 | `e8505eb0d391c398f6eac0cf68db8d2e5e013fc42ce2ddc05960e5a2c3bbb186` | 572 | `0x29e4388` |
| `/usr/share/cherokee/themes/.svn/entries` | 272 | `18200216eabed1ac0d8545914f486f923687cc469e611c2bd6782e61b3fde5f2` | 676 | `0x29ffdc8` |
| `/usr/share/cherokee/themes/default/.svn/entries` | 723 | `f96f13bf8b37e193757ed8dd2e150750984006a31eb190c918b59466850a4672` | 664 | `0x29fefe8` |
| `/usr/share/cherokee/themes/default/.svn/prop-base/entry.html.svn-base` | 30 | `3e8f073fcf7755203556b16a23e0547bf7f235f8fae4da5d12bb2fd8d780e988` | 672 | `0x29ff728` |
| `/usr/share/cherokee/themes/default/.svn/prop-base/footer.html.svn-base` | 30 | `3e8f073fcf7755203556b16a23e0547bf7f235f8fae4da5d12bb2fd8d780e988` | 671 | `0x29ff5e8` |
| `/usr/share/cherokee/themes/default/.svn/prop-base/header.html.svn-base` | 30 | `3e8f073fcf7755203556b16a23e0547bf7f235f8fae4da5d12bb2fd8d780e988` | 670 | `0x29ff4a8` |
| `/usr/share/cherokee/themes/default/.svn/text-base/entry.html.svn-base` | 432 | `bdd8641bc04b73d31d89f9ba8b8f7ed3a9d296831def69095c5b1a3a30d3360f` | 663 | `0x29feb08` |
| `/usr/share/cherokee/themes/default/.svn/text-base/footer.html.svn-base` | 95 | `7ef97e828f36e229045abb0cd6389e5351f2ca5a544e6d26e545e1ea3dc3685c` | 662 | `0x29fe838` |
| `/usr/share/cherokee/themes/default/.svn/text-base/header.html.svn-base` | 849 | `8e8c7d1e4d70723ea25df537c63d5e34aef0cb1e74bcc1e5aaafdc3cdae22a97` | 661 | `0x29fe6b8` |
| `/usr/share/cherokee/themes/default/entry.html` | 432 | `bdd8641bc04b73d31d89f9ba8b8f7ed3a9d296831def69095c5b1a3a30d3360f` | 658 | `0x29fe248` |
| `/usr/share/cherokee/themes/default/footer.html` | 95 | `7ef97e828f36e229045abb0cd6389e5351f2ca5a544e6d26e545e1ea3dc3685c` | 656 | `0x29fdb10` |
| `/usr/share/cherokee/themes/default/header.html` | 849 | `8e8c7d1e4d70723ea25df537c63d5e34aef0cb1e74bcc1e5aaafdc3cdae22a97` | 657 | `0x29fdf80` |
| `/usr/share/udhcpc/chicony.script` | 952 | `244488a9bd5edf2a78b83f34c1fd77eeb8de0589e131df9bbaa6e4e8e89208df` | 694 | `0x2a02048` |
| `/usr/share/udhcpc/default.script` | 801 | `70dc17c139ecf9798e02f5e9c85118585e8bb682d9659ffa86278dcaef3de6a9` | 693 | `0x2a01b78` |
| `/var/www/html/jquery.js` | 92629 | `c12f6098e641aaca96c60215800f18f5671039aecf812217fab3c0d152f6adb4` | 873 | `0x2be2b38` |
| `/var/www/html/rtsp.html` | 985 | `345ccba609d1f1a76ce69b9bf103cf16341572af29f122002a2f997f1297fe60` | 872 | `0x2bca960` |

附录 B｜复算要点：EC 起点 `0x1660900`、步长 `0x20000`、190 槽，EC/VID CRC=`~zlib.crc32(p[:60],0)&0xffffffff`（大端存储）；VID `vol_id/lnum` 在 `+8/+12`（大端）；卷 0 `LEB+2→PEBidx`；高 SQ MST `0x16e1100`（SQ 9009）根 `0x2c70ce0`；type9 长 `28+20*child_cnt`；DENT `+56` 取名；data `+48` 拼 4096 B 块、缺块为零洞；inode `+48` size / `+104` mode / `+112` data_len / `+160` 内联；UBIFS 节点 CRC=`~zlib.crc32(node[8:len],0)&0xffffffff`。
