复跑

`check_points.py` 只读输入和原片摘要；输出 JSON 和终端捕获都在脚本目录内。
采用固定点位，不扫描/遍历原片，不调用 UBI/UBIFS 挂载、不执行或加载固件/ARM、不产生可执行件，脚本不回写原片。
最终 Python 进程实退 0：PowerShell 在诊断输出后打印 `process exit=0`，`diagnostic.stderr.txt` 为 0 B。该退出仅表示脚本自己的受限点位断言走完。

```powershell
$py = 'C:\Users\yp\AppData\Local\Programs\Python\Python312\python.exe'
& $py -B -I analysis/static_round13_fs/check_points.py --output analysis/static_round13_fs/points.json 1> analysis/static_round13_fs/diagnostic.stdout.txt 2> analysis/static_round13_fs/diagnostic.stderr.txt
$LASTEXITCODE
```

- `points.json`：固定点位字段、直接原字节、两个 UBI 卷配对和已判别的节点范围。文件数据仅按记录中的有限 `+48,+40` 定义，不另外写出载荷文件。
- `diagnostic.stdout.txt`、`diagnostic.stderr.txt`：PowerShell 原样捕获；前者 UTF-16。`diagnostic.stdout.decoded.txt` 仅便于人读，不替代捕获。
- `failed-1.stderr.txt` 至 `failed-10.stderr.txt` 为各次实退 1 的原始诊断；相应 `*.decoded.txt` 只转码，不作修订。失败主因是 EC 与 VID 的 CRC 字段不是同一值、把旧零尾已知节点误写下一条、候选中段是否具新魔数的假设，以及调试时选错固定地址、步长、诊断键。每一失败由当时抓载支撑，不是原片判定损坏，也不作成功验收。
- `old_positions.py`、`read_old_slots.py`、`check_old_anchors.py` 仅用于定位旧日志里的定点候选；无必要运行。有限固定点的单独读数可在 `REPORT.md` 与 JSON 中复核。

不是可恢复清单、恢复器、可挂载卷或完整 ELF；在 `REPORT.md` 保留未闭条件。
