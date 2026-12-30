# par117-build｜主机适配器与退出记账：未验收封存

`tree-7ca354cbdfc4639a` / `task-11`。只写 `analysis\par117_build`；没有改写旧报告、旧 R38 gate 或原片。没有设备操作、ARM/固件编译、加载、仿真或执行，也没有安装软件。

**结论：当前新适配器未验收。最后一次实际编译成功，但未取得主测试或自检有效执行结果；最后负控运行前置检查失败。没有可报告的绿色通过数。**

## 代码核查

- 旧 [read_host_words 与样例计数](</D:/360行车记录仪/analysis/par116_build/host_atag_reads.c#L20-L64>) 先 `calls++`，随后用已递增的 `calls` 访问 `present` 和 `writes`；第二次读可能离开两项数组。循环中写的 `present` 只预置 `{0,0}`、`{0,1}`，没有把 `{1,1}` 实例真正送入这个回调。返回标记不能与调用次数或写入次数共用一个计数器。
- 新 [测试适配器与结果计算](</D:/360行车记录仪/analysis/par117_build/host_atag_reads.c#L10-L57>) 将单词输入、逐调用完成记录、实际写入字、写入返回分开。实际 R38 核心不修改。[形状门](</D:/360行车记录仪/analysis/rewrite38_gate_model/atag_gate.c#L3-L31>) 的当前源码证实：仅检查对齐、可选的读回调、写入返回和两字形状，没有直接解引用候选地址。旧目录原件仍是头 `fe42747e4d7eeb18b475c94ef2bad54024e0d5a93fffd268f0627d9922eaa41d`、实现 `c60675759bf217d9710d68af7bbf1c9e5118eda2b86bfe5da40f67c78daa1ab4`。
- 这是有限主机记账模型，不是对实际硬件的可访问性、原函数全路径、所有返回值域或 C 类型/ABI 的证明。先前更宽的中间试验（含固定探针与脚本失误状态）保留在本目录供追溯，不作为本编验收证据。

## 实际最后记录

| 步骤 | 可复查输出 |
|---|---|
| 最后主测试构建 | [final_read_evidence](</D:/360行车记录仪/analysis/par117_build/final_read_evidence.txt#L8-L19>)：Clang 22.1.8；编译原 gate、新测试、负控替身及两次链接各有报告的 `exit=0`。主测试启动经错误 shell 包装，报告 `tests.exe ... is not recognized`，之后才读得包装层状态 1。**没有取得主测试或自检退出状态，也没有有效结果数。** |
| 最后独立负控 | [final_negative_control_evidence](</D:/360行车记录仪/analysis/par117_build/final_negative_control_evidence.txt#L1-L6>)：上一阶段残留目录，前置检查就拒绝复跑，因而不存在新负控运行。 |
| 较早主机尝试 | [较早运行](</D:/360行车记录仪/analysis/par117_build/host_read_evidence.txt>) 有实际原生退出 1 与 `N0 ... reads=3` 的读数；该版本重复读取且把完成码混入返回计数，发现不一致后仅改了新文件；不把该结果归为 R38 的失败，也不用作最终版本通过。 |
| 较早替身 | [较早负控](</D:/360行车记录仪/analysis/par117_build/negative_control_evidence.txt>) 只说明独立的无效构造通过了其断言，不是对 R38 的验证。另一处明确反例：把 `uint32_t 0x54410001` 强行收窄为 16 位是 `0x0001`，不能与完整标签匹配；只作否定控制。 |

脚本仍在失败的 CMD 调用位置，最后没有完成脚本状态传播的独立核对；某次工具打印 `exit=0` 不等于该脚本成功，不能用来覆盖实际证据行。重复修改的临时启动路径和 PowerShell 退出码读取曾出现空值、错路径，不能用那些读数报通过。

唯一已创建的自用临时目录 `C:\Users\yp\AppData\Local\Temp\par117_atag_only` 已清理并复查不存在。最后一轮失败 stdout/stderr 复制到本目录（[stdout](</D:/360行车记录仪/analysis/par117_build/failed_final_run-suite-default.stdout.txt>)、[stderr](</D:/360行车记录仪/analysis/par117_build/failed_final_run-suite-default.stderr.txt>)）；没有重建或追加运行编译/测试。保留最后由主线程审阅的两项 [新测试文件](</D:/360行车记录仪/analysis/par117_build/host_atag_reads.c>) 与 [负控文件](</D:/360行车记录仪/analysis/par117_build/test_mutations.c>)，有缺陷未通过的原型脚本不应当作成功的复算命令。
