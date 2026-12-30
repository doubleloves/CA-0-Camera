# J501／A7LS 现有功能清单（字节级证据盘点）

对象：`analysis/j501_parts/A7LS-Firmware.bin`（48,369,664 B，2016 版）及 251 对照版。依据：UBIFS 405 个普通文件／20,059,407 B 完整重建（[T3](</analysis/unattended/T3-ubifs.md>)、[T7](</analysis/unattended/T7-ubifs-files.md>)）、启动脚本原文、PRK 容器与 Bootloader 反编译（[T6](</analysis/unattended/T6-bytecode-disasm.md>)）。图中每项均可按给出的文件路径与原片偏移回查。

## 总览：这台设备是什么

**Ambarella A7LS 平台的车载 WiFi 视频／行车记录设备**，运行 Buildroot 2011.11-svn58 + Linux 2.6.38.8，根文件系统为 UBIFS（卷 `linux`），另有 `pref` 卷；通过 `vffs`/`ambafs` 把 SD／内部存储暴露成 `/tmp/fuse_a`、`/tmp/fuse_d`、`/tmp/fuse_z` 三个用户可见盘符；支持 Web 配置、手机配网、云端 OTA 与 Bootloader 烧录。

## 1｜启动与存储

| 功能 | 证据（文件／原片偏移） | 说明 |
|---|---|---|
| 10 槽 PRK 容器引导 | `0x0..0xac` 双目录表、`0x800..0x2e20900` | CRC32 全部自洽；含 BIOS、Bootloader、内核区、ROMFS、UBI |
| Linux 启动链 | `/etc/inittab`、`/etc/init.d/rcS` @`0x2be43d0` | `::sysinit:/etc/init.d/rcS`，依次拉起 `S00bsp`、`S10mdev`、`S20urandom`、`S40network`、`S50service`、`S51hibernation`、`S52wifi`、`S60postservice` |
| 用户盘符映射 | `/etc/init.d/S50service` @`0x2be4d50`；`/usr/bin/vffs` | `vffs /tmp/fuse_a -l m/a`、`/tmp/fuse_d -l d -C 1`、`/tmp/fuse_z -l z`；检测 `/dev/mmcblk0p12` 选择模式；`ubi0:pref` 挂载行被注释，`/pref` 改 bind mount |
| UBIFS 根文件系统 | UBI 起点 `0x1660900`，根 `0x2c70ce0` | 126 目录、405 文件、411 符号链接、20,059,407 B |
| 休眠／唤醒 | `/etc/init.d/S51hibernation` → `ambernation.sh`；`wowlan.sh` | 休眠与 WoWLAN |
| 启动完成上报 | `/usr/bin/boot_done`、`/usr/bin/cec_reboot` | 由 `S60postservice` 调用 |

## 2｜视频、录像与流媒体（Ambarella 核心业务）

| 功能 | 证据文件 | 说明 |
|---|---|---|
| 视频流服务 | `/usr/bin/AmbaStreamSVC`、`/usr/bin/atc_streamer`、`/usr/bin/example_framer` | Ambarella 编码／流媒体服务 |
| RTSP 点播（含音频与 RTCP） | `/usr/bin/AmbaOnDemandRTSPServer`（`S60postservice` 以 `--en_audio --en_rtcp` 启动） | 手机／PC 实时预览 |
| 视频客户端／Wi-Fi 视频 | `/usr/bin/wivideo`、`/usr/bin/mobile_notification` | `S60postservice` 拉起 `wivideo &` |
| 分辨率／画质档位 | `/usr/share/cgi/picture/{1080p30,720p30,720p60,960p30,5M,wvga}.jpg` | Web 端可选档位图（6 档） |
| 事件／邮件通知 | `/usr/bin/atc_mailer`、`SendToItron`、`mobile_notification` | ATC／Itron 协议上报与邮件 |
| QR／消息队列 | `/usr/bin/amba_qrconfig`、`amba_mq_handler` | Ambarella 配置与消息处理 |

## 3｜WiFi、网络与无线通信

| 功能 | 证据文件 | 说明 |
|---|---|---|
| WiFi 主控与 IPC | `/usr/bin/cec_wifi_ipc`、`/usr/bin/iw`、`/sbin/iwconfig` | 由 `S60postservice` 拉起；同时负责配网与升级消息中转 |
| AP／STA／P2P 模式 | `cec_ap_start.sh`、`cec_station_start.sh`、`cec_pure_sta.sh`、`cec_p2p_start.sh`、`ap.sh`、`sta.sh`、`p2p.sh`、`gen_*_conf.sh` | 支持热点、站点、Wi-Fi Direct 三种工作模式 |
| WiFi 驱动配置与固件 | `/usr/local/share/script/wifi*.conf`、`wpa_supplicant*.conf`、`hostapd.conf`、`/usr/local/bcmdhd/fw_apsta.bin` | Broadcom 芯片固件与 wpa_supplicant/hostapd 配置 |
| DHCP／DNS | `/usr/sbin/dnsmasq`、`/etc/udhcpd.conf`、`/etc/udhcpd_p2p.conf`、`watchdog_dhcpd.sh` | 热点 DHCP 与 P2P 分配 |
| 4G LTE | `lte_start.sh`、`lte.conf` | LTE 拨号／连接脚本 |
| 蓝牙 | `bt_start.sh`、`bt.conf`、`bt_le_connect_hook.sh`、`bt_speakergain.sh`、`bt_preload.sh` | 蓝牙／BLE 与音频增益 |
| 网络诊断与监控 | `iperf`、`bandwidth-arm`、`monitor_conn_status`、`rssi-reporter`、`pcba_wifi_ping.sh`、`wpa_event.sh` | 吞吐、信号强度、连接状态监控 |

## 4｜Web 服务、CGI 与手机配网

| 功能 | 证据文件／原片偏移 | 说明 |
|---|---|---|
| Web 服务器 | `/usr/sbin/cherokee-worker`、`/etc/cherokee.conf` @`0x2bea198` | `/CGI/` → `/usr/share/cgi`，`script_alias=/usr/share/cgi/cgi` |
| Web 管理／升级 CGI | `/usr/share/cgi/cgi`、`/usr/bin/cgiBridge`、`cherokee_monitor.sh`、`restart_webserver.sh`、`web.sh` | `CGI_FirmwareUpdate` 上传固件到 `/tmp/fuse_d/OTA_A7LS-Firmware.bin.tar.gz` |
| 手机配网／绑定 | `/usr/bin/pairing`、`pairing_fast`、`/usr/bin/ombra`、`network_message_daemon` | 设备与手机配对、网络消息守护 |
| 页面与控制 | `/usr/local/share/script/amba.html`、`web_ctrl.html`、`/var/www/*` | 简易 Web 控制页 |

## 5｜OTA 升级（用户态 + Bootloader 两段）

| 阶段 | 证据 | 说明 |
|---|---|---|
| 触发 | `/usr/bin/cec_wifi_ipc` `0x4bf0..0x4c8c`；`/usr/share/cgi/cgi` `CGI_FirmwareUpdate` | `sprintf "fwup %d %s %s &"` → `system`；Web 上传写同一路径 |
| 下载与解包 | `/usr/bin/fwup` `.rodata` @`0x2610cda/0x2610e3a/0x2610fc9` | `wget http://vipfwus.wivideo.net(备 121.197.0.87)/FWUpgrade/..._OTA_A7LS-Firmware.bin.tar.gz` → `/tmp/fuse_d/`；读 `fwver.txt` 的 `<GZIPSIZE>/<BINSIZE>` 校验；`tar -zxvf` 解包 |
| 状态上报 | `fwup` → `/tmp/wifi/ipc.sock`、`/tmp/pipe/pipe%03d` | `us_connect/us_disconnect` 与 MR 通信、`send_fwup_status_to_itron` |
| Bootloader 校验 | PRK `0xad000`：`d9478` 874 条指令、`d83f0`、`d84b2` | 0x800 总头 `+0x624` 型号名、15 组 code、魔数 `0xA324EB90`、CRC32、2048 上限 |
| 烧录 | `d8934` | PROM／NAND／SDMMC 分派，写→读→校验三步，fail-safe 跳过 `{0,2,4,7}` |

**已证断环**：`fwup` 解包完成到 Bootloader `122c7a`/`122d32` 打开路径之间的重启／标志交接未在字节层闭合。

## 6｜系统工具与开发测试残留

- 通用工具：`/bin/busybox`（含 ubiattach/ubimkvol/ubiupdatevol 等软链接）、`openssl`、`/etc/ssl/*`、`strace`、`fusermount`、`/usr/bin/ATC.sh`、`ATC_fast.sh`、`pcba_wifi_ping.sh`。
- 内核模块：`/lib/modules/2.6.38.8/`（30 个普通文件，含 `modules.builtin` 声明 `ubi`/`ubifs`/`ambarella_nand`）。
- 开发／产测残留（可裁剪以腾空间）：`/usr/bin/client_example_send`、`client_example_receive`、`example_framer`、`libambastoragenotifier_test`、`libambastream_test`、`lnxfio_stream_ln_test`、`lu_example_util`、`Nick_AP_test.sh`、`Nick_WD_test.sh`、大量 `.svn` 元数据文件。

## 7｜功能边界（明确"没有"的）

- UBIFS 405 个文件中 **`fw_upgrade`、`fw_upgrade_complete`、`0xA324EB90`、`J501`、`enforce_update` 均 0 命中**；`/etc/br-version` 只有 `2011.11-svn58`，无独立型号／整机版本文件；型号 `J501`/`A02`/`702-`/`0AD245L` 字面在 Bootloader 段 `0x136f1c`（251 版 `0x1de08c`）。
- 未见加密签名验证、安全启动、HTTPS OTA、A/B 双系统回滚；OTA 为明文 HTTP + 大小／CRC 校验。
