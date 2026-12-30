# par118-build：R38 主机 gate 最小验证

**当前共享目标** `tree-4d9550d543b57650` / `task-22`（主线程指派）。开头实际执行日志中的 `tree-7ca354cbdfc4639a` 是原委派引用，下面共享目标以本行为准。

工作区 `D:\360行车记录仪`。只读旧来源，只写 `analysis\par118_build`；一个纯 x86_64 主机测试用未改动的 R38 C 文件编译、链接并执行。未运行原厂固件、ARM、模拟器、设备或旧全套测试；未改旧报告及 R38 的证据。以下是有限形状/记账验证，不是整机、真实 ATAG 内存、栈指针、内存对齐、ABI 或启动验收。

## 核对了什么

- [R38 头](</D:/360行车记录仪/analysis/rewrite38_gate_model/atag_gate.h#L8-L19>) 与 [实现](</D:/360行车记录仪/analysis/rewrite38_gate_model/atag_gate.c#L3-L30>)：非空输出、非空回调、候选值按低两位对齐，回调非零后只接受 `word0∈{2,5}`、`word1=0x54410001`。成功保留输入 32 位值，否则输出清零；没有用候选值寻址，也不是读回调重试层。旧 [704 例记录](</D:/360行车记录仪/analysis/rewrite38_gate_model/verification.txt>) 保留，未把它重算成当前绿色。
- [R117 适配器](</D:/360行车记录仪/analysis/par117_build/host_atag_reads.c#L19-L72>) 把调用序号写进两次 `writes`；失败返回与双字写入不是同一事实，R117 的最终记录无有效执行。本测试不用那个适配器，采用 R38 原有类型签名和独立替身。
- [当前新测试](</D:/360行车记录仪/analysis/par118_build/gate_read_test.c>)：每例有独立 `struct event`；先记录调用、再按已选的固定夹具模式写两个输出槽；记录本次实际写槽、完成、回调返回和显式终止，不把它们合成一个计数，也不以调用序号作为数组索引。写完两字后返回失败是独立模式；短读情形保留明确的哨兵不写入，避免假定“没写”等价于零；检验完成不以终止或返回值代替。单次读取对照不证明真实接口的重试语义。

## 原始执行证据

用已安装 Clang 22.1.8 直接编译 **当前** [主机测试](</D:/360行车记录仪/analysis/par118_build/gate_read_test.c>) 与旧的 [gate 实现](</D:/360行车记录仪/analysis/rewrite38_gate_model/atag_gate.c>)，且仅使用合成输入：

```text
C:\msys64\mingw64\bin\clang.exe --target=x86_64-w64-windows-gnu -std=c11 -O2 -Wall -Wextra -Werror -Wpedantic -I analysis\rewrite38_gate_model analysis\par118_build\gate_read_test.c analysis\rewrite38_gate_model\atag_gate.c -o C:\Users\yp\AppData\Local\Temp\par118_final_host.exe
```

| 实测 | 结果与原记录 |
|---|---|
| 编译/链接 | 原生退出 **0**；最终编译无诊断。以上调用的原始控制台诊断见本次工具记录；没有单独空编译输出文件。 |
| `par118_final_host.exe --witness` | 原生退出 **1**。[原始 stdout](</D:/360行车记录仪/analysis/par118_build/host_witness.stdout#L1>)：`cases=1 qualified=1 rejected=0 results_received=1 test_failures=0`。仅一例“读结果为零但两字继续被 gate 接受”的负向见证；未与正常事件合并。这是该见证不满足 gate 返回预期，不是编译失败或原机故障。 |
| `par118_final_host.exe`（不带参数） | 原生退出 **0**。[原始 stdout](</D:/360行车记录仪/analysis/par118_build/host_normal.stdout#L1>)：`cases=980 qualified=2 rejected=978 results_received=980 test_failures=0`；两个最终 stderr 文件均为 0 字节。结果是选定 4 个对齐地址偏移 × 7 个替身模式 × 7 个尺寸 × 5 个标签，含对齐失败的读前拒绝。通过断言全部成立不代表覆盖所有地址/所有回调或硬件。 |

**执行方式：** 用 PowerShell 直接调用 Clang 和 `--witness`/无参 EXE，不用 `cmd.exe` 引号包装、空数组展开或空的 PowerShell 进程退出码推断成功；分别把两个 EXE 模式的原生 stdout 用文件重定向保存。编译控制台：`native_compile_exit=0`；见证控制台：`native_witness_exit=1`；正常控制台：`native_normal_exit=0`。两个模式都在一个测试源内，错误见证不另链接替代 gate。

**证据读取入口：** 两个主机的末次 stdout 用 UTF-16LE（带 BOM）写入，通用文本读取器可能误认作二进制；`read` 报二进制不等于结果缺失，也不需重跑测试。补记目标时的只读回读确认完整结果及 SHA-256：正常 `5c8ba17b089a857f35833d793f1f9b5fd98eb962544ac26eb0a76f68eb4e84c0`；见证 `818bab0ab2742d8dbb476573f6fd3c0400d622dad1c43bb2c14f8c8f8e39117f`。最终可执行文件已清理。

**已见过程问题（非最终证据）：** 直接尝试在中文工作区输出 EXE 时链接器报输出找不到；较早用 PowerShell `2>&1` 捕获编译诊断时捕获逻辑随 stderr 抛异常，工具打印的 `-1` 或未打印的 `$LASTEXITCODE` 不等于最终工具退出码；含空数组参数的包装曾产生空引号，跨命令临时路径也产生过缺失或旧二进制。保留这些失败日志于本目录的 `*.raw.txt` 与 `final_normal.*`。最终采用上面已回读的主机 stdout、无空参的实际调用和独立退出行；不把旧失败或中间配方说成通过。`--normal` 只是为诊断保留的 CLI 别名，最终验证不带参数。主脚本 [run_host.ps1](</D:/360行车记录仪/analysis/par118_build/run_host.ps1>) 的 `normal`/`witness` 阶段在本次入口故障后明确拒绝冒充最终证据，重建也不自动重跑；最终编译/调用是工具记录中的直接命令，不靠该脚本的退出码。`direct_normal.txt` 是早期尝试将 stdout 改写到中文路径，没有产生，不属于通过证据。

## 封存与未闭合

本目录的无关历史日志和失败编译原样保留供追溯；`*.raw.txt` 为当时捕获的文件，其中 PowerShell 错误记录是编码化固定宽度的原生 JSON，并非无错误回执。最终采用 `host_normal.stdout`、`host_witness.stdout`、两个零字节 `host_*.stderr` 及直接命令退出记录。最终独立主机程序已清理，复查不存在；没有重建或改写旧 R38、R117 或原片。源 SHA-256：R38 头 `fe42747e4d7eeb18b475c94ef2bad54024e0d5a93fffd268f0627d9922eaa41d`，gate `c60675759bf217d9710d68af7bbf1c9e5118eda2b86bfe5da40f67c78daa1ab4`，最终测试 `362820e6a1f8d99b06f82bbc99fc9d6cb9df202dbff0591977fb1f9cf3743000`。尚未验证的是原固件的读入、具体硬件可读性、输入产生方式、外设和启动；980 例上限仅限本地 gate 契约。此有限案例已封存，不再扩展。
