# r15-fs 退出和文件留痕

- [REPORT](REPORT.md) 是本轮采纳的短报告；所有事实为 [原片](../j501_parts/A7LS-Firmware.bin) 定点原字节和主机整数/CRC 复算。未修改任一原文件，未全盘扫描，未生成镜像/恢复件/可执行件。定点尝试脚本 [check_round15.py](check_round15.py) 仅对固定地址取值，不承担挂载或版本恢复。
- **最终主机脚本真实退出 `1`**：见 [check.exit.txt](check.exit.txt)、[check.stdout.txt](check.stdout.txt) 0 B、[check.stderr.txt](check.stderr.txt)。stderr 由 PowerShell 按 UTF-16LE 记录，含 `KeyError: 'pad_at_p_512'`。`checks.json` 不存在；本次无通过完整的脚本执行。`failed-7.*` 对该最终失败的副本保留。关键原字的实证不取自此失败执行，取自已读的直接切片及 REPORT 表。
- `failed-1..7.*` 的 stdout/stderr/exit 保留各次中途的真实失败/捕获状态，不用于任何固件事实。依次出现 PowerShell 原生命令报错、脚本 for 块缩进、SHA 常量误抄（原片 SHA 的 PowerShell 复核正确）、`pad_at_p_512` 键名错误或相同错误的后续尝试。结束后未继续修补/重跑。[failed-6.exit.txt](failed-6.exit.txt) 是 PowerShell 非终止捕获可能留下的 `0`，不能当 Python 的输出验收；回传的实际退出以 [check.exit.txt](check.exit.txt) 和其副本 [failed-7.exit.txt](failed-7.exit.txt) 为准。
- 原片独立 SHA-256 为 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`，长度 48,369,664 B。旧报告、标准参考和原片只读；本轮只改本目录内的新增输出。
