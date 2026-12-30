# 第3轮（主机）：独立算法接口与失败验收

**结论：接口草案和两份参考像素变换可被 Python 导入，边界用例已实际运行；当前套件没有通过，不能标为完成。**

Timeline：`tree=4d9550d543b57650; tasks=t-camera`；共享领受任务 `task-24`。范围仅为 `analysis/goal_r3_algorithm_host`；只读复用 [旧模型](</D:/360行车记录仪/analysis/goal_r1_host_machine/camera_state_machine.py>)，没有修改它或旧测试/旧报告。不运行或装载原固件、不改原片、不访问设备、不生成固件、不声明真实的相机或 Google 算法。该单元是新写的可替换 Python 接口与两个普通 RGB 像素变换的宿主内存草稿，**不是相机代码或产品模块**。

## 源码、运行与验收

- [算法网关](</D:/360行车记录仪/analysis/goal_r3_algorithm_host/host_algorithm_gateway.py>) 对旧模型 `Phase.CAPTURED` 的候选尝试 `bind`、显式副本/复制输入结果、管理租约/代际/输出槽、捕获异常并返回其失败标签。注册表按名称替换，旧模型未通过参数确认的 `STORING/STORED` 没有被网关暗示为相机端协议；此新接口没有调用旧模型的存储/提交方法。结果与旧 `Photo` 分离，不是真实持久化。
- [参考变换](</D:/360行车记录仪/analysis/goal_r3_algorithm_host/pixel_algorithms.py>) 为逐通道整数加偏移并饱和，以及三通道整数亮度参考；[两个可替换插件](</D:/360行车记录仪/analysis/goal_r3_algorithm_host/pixel_plugins.py>) 仅实现窄 `run(sample, settings, submit, poll)`。它们没有编解码、ISP、颜色校准或厂商质量承诺。
- [宿主测试](</D:/360行车记录仪/analysis/goal_r3_algorithm_host/test_algorithm_gateway.py>) 共 **18 个 unittest 测试方法**，包含故意让算法抛异常、返回非 `bytes`、写坏输入、在同调用内改写旧模型状态、用完轮询以及重复使用的反向路径。这是测试探针/单元内存行为，不是实际硬件并发。

```powershell
Set-Location 'D:\360行车记录仪\analysis\goal_r3_algorithm_host'
& 'C:\Users\yp\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe' -X utf8 -B -m unittest -v test_algorithm_gateway
```

**最终实际结果：自然退出 `1`。** unittest 报告 `Ran 18 tests in 0.007s`、`FAILED (failures=25)`；25 含带参数子测试的失败，**不是 25 个测试方法**。可读完整结果在 [UTF-8 测试输出快照](</D:/360行车记录仪/analysis/goal_r3_algorithm_host/unittest.stderr.log>)，本套件 stdout 空白。同一命令分别重定向时的原生输出保留为 [stdout 原件](</D:/360行车记录仪/analysis/goal_r3_algorithm_host/unittest.success.stdout.log>)、[PowerShell 重定向的 UTF-16 stderr 原件](</D:/360行车记录仪/analysis/goal_r3_algorithm_host/unittest.failures.stderr.log>)。另存的 [最终目录实跑联合日志](</D:/360行车记录仪/analysis/goal_r3_algorithm_host/unittest.full.log>) 是 PowerShell 合并管道的原样内容，不能直接按 UTF-8 解码。[命令后的独立退出码记录](</D:/360行车记录仪/analysis/goal_r3_algorithm_host/unittest.exit_code.txt>) 证实 Python 以失败状态退出。

| 当前结果 | 已验证范围 |
|---|---|
| 6 个测试方法通过（含未注册名称、只读注册表、两种普通变换的参考数值与输入校验、旧宿主代际变化拒绝取用输入且旧存储可读、未协作用满轮询预算也能返回的边界） | **只限这些断言**；这 6 项的通过不能覆盖下面负向验收 |
| 其余 12 个测试方法含 25 个子测失败；日志没有 unittest `ERROR`，详见日志 | 新接口的端到端隔离、只接受一次、结果所有权和某些陈旧/撤回边界仍有失败；不得用测试中的预期标签替代实际观察值 |

日志中较具代表性的未通过点：`_poll_budget=0` 的边界无法返回已提交结果；有些测试先用了不可接受的声明形状而影响后续取用；部分伪造/旧租约、输入篡改、提前改写宿主机状态或异常路径的失败标签和调用次数与预期不同；两插件示例输出与参考值不一致的断言出现在注册和重复使用路径。它们是**本次实际草稿的验收障碍，不应删减测试或把失败改称成功**。未在最终日志中观察到 `ERROR`，这不改变非零退出和 `FAIL`。

## 已覆盖与未证明

- 两个插件确实均已导入且能被调用；参考函数有单独标量/饱和测试通过。没有声称两条算法的调度集成、旧模型硬件适配、同步/异步边界或隔离现已全部校验通过。
- `poll_budget` 是调用内协作轮询计数，配合一次 `TimeoutError` 探测标签，不是计数器驱动的定时器、OS 截止时间或能够抢占挂死插件的线程/进程隔离；无法抢占的恶意实现、进程崩溃、内存耗尽和并发情形未覆盖。该模型假定受限的可信宿主输入与算法作者不绕过 Python 私有引用；没有权限/沙箱边界。
- 新网关不写盘、不启动进程或线程、不联网、不导入原固件，不访问实际设备，不叫 Google 或 JPEG 编解码，也不声称修复或扩展了原机存储/恢复。未实测原片、真实像素画质、性能、并发、掉电、设备验收或任何由工具生成的固件产物。

主线收束时停止扩展：未增加额外测试、硬件验证或恢复工作。共享 task-24 的正式状态以任务板为准；测试日志里的 `FAILED` 明确保留为当前草稿的验收事实。
