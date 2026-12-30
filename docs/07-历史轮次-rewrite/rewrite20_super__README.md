# rewrite20_super — J501/A7LS 文件系统字段、索引与校验复核

本目录是关于 [A7LS 原片](<../j501_parts/A7LS-Firmware.bin>) 的静态分析报告，只交付协议字段、原字节和校验结论；**不含固件、镜像、改包、挂载命令或可刷写产物**。以 `../rewrite20_super/REPORT.md` 起读。

运行 [check_super.py](<check_super.py>) 只读原片并核对 SHA-256，计算小范围内 CRC、解码已定位节点的字段和整数，向本目录写结果；普通 Python、标准库、内存字节切片。无执行或装载原片对象、仿真、挂载、设备操作、联网写回或镜像构造。
