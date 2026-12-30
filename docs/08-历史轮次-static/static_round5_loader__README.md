# task68 收口

工作项 `task68` 已收口；本目录是静态原片证据，不产生装载映像或运行验证。先读 [REPORT.md](REPORT.md)。

- 原文核对：48,369,664 B，独立哈希与[会话首读](first-check-20261229.readable.txt#L1-L4)一致。
- `window-loader.txt`、`elf-window.txt` 为原片字节窗，不是模拟存储器或重建的 ELF；`invariant.txt` 是注明假设的整数算术，不证明实机映射。
- `first-check-20261229.*`、`second.*`、`disp-first.*`、`last-*` 及 `final-check.*` 是各次运行的保留记录。部分 PowerShell 重定向为 UTF-16；带 `.readable.txt` 的文件为无字节变更的转码。`check_loader.py` 在本支线结束前多次因主机侧 PH 元组/偏移或范围错误而失败，末次 `_check68.py` 同样有字段偏移错误；最终 `final-check.exit.txt` 为 **1**，未声称整套检查通过。转换与实际退出保留，不把测试器错误归为原件损坏。未进一步修补或重跑该草稿。
- `explore.py` 及部分小读数窗是主机 Capstone 的检查记录，不执行或写入目标代码。中间失败输出不作为最终验证成功。源码、原片及旧报告均未改写；无设备、第三方映像或目标执行。
