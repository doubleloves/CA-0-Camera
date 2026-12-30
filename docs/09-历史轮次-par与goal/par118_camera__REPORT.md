# par118_camera｜有限主机合同：退出 1，部分场景通过，已封存

**结论：** 当前是独立的纯主机 Python 建模，不进入目标固件／实机／存储验收。已有 `ACTIVE → PENDING → STORED` 正常序列进入保存的内部测试证据；最终 **9 项里只有“预览与重复回执”1 项整项通过，其余失败或报错，未被测试通过的场景不标为已证**。同因的跨模块 fixture 和故障接线错误已定位，按范围和时间本轮不继续修复。

## 读旧与范围

只读了 `analysis\par117_camera` 的报告与两份源码作失败学习，不导入、不续修、不改动旧程序。旧报告记载：共享一次性会话让首条 UI 断言阻断后段，测试先编码再改错对象；验证封套摘要与载荷本身相等不是必须的规则。本模型省掉摘要封套、容量配额、内存池、恢复机制，使用普通 `bytes` 与不透明数字 ID，写入只在对生效帧字节快照的独立主机副本上进行。没有模型、硬件、真实 JPEG／视频／存储或目标执行；不声称断电安全、原子 rename、OS 进程隔离、真实线程竞态。另一测试线程读取本机内存对象，仅用于确定性调度尝试。文件写入只限本目录。

## 实际运行

2026-12-29 11:58:45 +08:00，在 `D:\360行车记录仪`，使用 Python 3.12.14（下面命令的绝对路径），`-X utf8 -B`，无下载依赖，仅跑原 9 项：

```powershell
& 'C:\Users\yp\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe' -X utf8 -B 'analysis\par118_camera\test_camera.py'
```

**最终退出码 `1`；unittest `Ran 9 tests in 0.010s; FAILED (failures=9, errors=5)`。** 计数为子测试项；退出 1 因剩余失败和“成功路径抛错”，不是硬件故障或声称存储损坏。可复查同轮输出的 [exit-evidence.txt](exit-evidence.txt)。`settle` 已按主线程指出的缺口传入 `shot.epoch`（[test_camera.py:20–22](test_camera.py#L20-L22)）；轮内也试过重复投递断言，但它会在第二项前置检查之外改变项语义，已回退，只保留主线程指定的一处。旧检查的问题不是抽象状态定义被新测试推翻。

## 合同与已有执行证据

- **同一请求只拿到一个生效帧：** [Driver](../par118_camera/camera_model.py) 仅认可当前 epoch 的生效帧，预览变化不改变已进入 `PENDING` 的普通字节快照，重复或错 epoch 的调用只返回拒绝值；`receive()` 与实际生效帧有独立入口。9 项中 **`test_preview_ticks_and_duplicate_callbacks_do_not_bind_or_rebind` 通过**，验证了预览不抢先绑定、未生效请求不接收伪回执、错 epoch 不改，以及首个有效帧不被重复帧替换。
- **只对生效帧制作不可变照片：** [Photo、Host](../par118_camera/camera_model.py) 以 `bytes` + 照片 ID 建模，已正常走 `host.save` 和 `host.acknowledge` 的测试运行到 `read_stored` 校验，随后才遇到跨步骤 fixture 或不兼容的断言。最终证据是 [test_camera.py](test_camera.py) 的执行轨迹，而非全场景绿；这些运行不构成照片不可变的全称证明。
- **旧 epoch 与已发布字节：** 读端有意拒绝过期 epoch、未确认或非当前照片；下一张照片不重写旧 ID。相关整项最终为失败／错误（失败中仍有明确断言通过的早段；不能按子断言计数）。首次多拍回用当前驱动被拒绝；另有错误地把新 `Driver()` 当成同一主机的新 epoch。不能把 `ACTIVE/PENDING/STORED/FAILED` 的有意拒绝计为保存成功。
- **确认提交前失败不发布:** 模型在已登记任务遇到提交前异常时设 `FAILED`、清空该投递帧，不增加稳定照片 ID。当前故障钩子是 `Host.phase`；有四项测试仍将注入器放在 `Host.phase = fail`。最终未在此后继续修正，不能计作受控故障场景通过；公开运行显示这些失败由错误注入点本身引起。
- **已发布预览、算法副本：** `Host` 没有将驱动器 `latest` 交给存储；`Algorithm` 只读取照片表，并将返回的不可变字节复制到自己的 `bytearray`。最终算法／覆盖项在收尾 fixture 断言处失败，未证明整项通过；并发线程计划测试也失败，不据此声称完成了稳定竞态证明。

## 本轮的明确失败与下一步

当前 [test_camera.py](test_camera.py) 是未修订全部夹具的最后快照：部分测试过早引入第二拍摄，复用同一驱动但未进入重启后的新 epoch；`Host.open(Driver())` 不是主机重启；把 `b"".join(bytes)` 用于字节串本身；注入器没有在 `Host.phase` 上触发，以及一次线程名检查与事实不符。这些是**建模／测试自身**的剩余问题，不能据此推断相机需求已经满足。另，驱动调用由 `Host.receive` 在锁内转交 `post`；为排除已验证的重入死锁，本版 `post` 是用外层锁的调用约定建模，而非独立可重入设备接口。没有做真实持久层、硬件或系统级验收；后续需重整契约与测试的职责及故障注入边界，再读明确退出码。本轮到此封存，不继续加入场景。
