# r14-fs 保存与退出说明

- [定点报告](REPORT.md)、[脚本原文](check_round14.py)：仅固定地址、旧表定点回查、原片前段计算，不扫全盘。原片 SHA 由 PowerShell 读取复证；未改旧证、未写恢复件或镜像。
- [最终 stdout](check.stdout.txt) **0 B**，[最终 stderr](check.stderr.txt) **1,520 B**；对应 PowerShell 原生调用真实 `$LASTEXITCODE=1`。末尾断言误把 inode145 的 `0x1b41100` 与 71 次记录的 `0x1823160` 对照，属本脚本自己的衔接断言；没有改脚本追绿。失败亦保留为 `failed-16.*`。无 `checks.json`，不把未生成 JSON、早期失败、中间结果、名字或 CRC 当作验收。
- [诊断 stdout](probe.stdout.txt) 空，[诊断 stderr](probe.stderr.txt) 保留了实际不符值 `0x1823160` / `0x1b41100`，非通过。编号 1 的早期本地 `-c` 入口与 `failed-2..7` 的部分退出发生在脚本外/早期 SHA 常量的排版或载入错误，均不纳入最终结果。后续 `failed-8..16` 包括旧键名、坐标、十六长度和节点列表比较引起的主机端断言，未维修加测。每次均在本目录，未覆盖旧源。直接报告所用定点原字及标准反例不是依赖这些错误输出。

命令（`python.exe` 为已安装的宿主 Python，`-I -B` 不装包、不写字节码）：`python -X utf8 -I -B analysis/static_round14_fs/check_round14.py --output analysis/static_round14_fs/checks.json` 在 wd `D:\360行车记录仪`；PowerShell 合并/重定向 stderr 会按 UTF-16LE 记录 Traceback，读时选该编码。本轮未修复该脚本后再次运行。
