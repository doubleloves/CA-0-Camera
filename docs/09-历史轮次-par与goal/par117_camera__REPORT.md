# par117_camera｜主机状态模型首轮：未通过验收

**结论：** 草稿行为模型已落到代码，但最终全场景未跑通。封装在 [run_core.py](run_core.py) 的所有场景共享一次 `core()` 调用；任一条断言失败，`results.json` 不写入，不能把已经执行到后面的场景当作验收通过。**本轮没有绿色结果，也没有可复用的实机/固件成果。**

## 实际执行

2026-12-29 11:29:40 +08:00，在 `D:\360行车记录仪`，用委派给定 Python，带 `-X utf8 -B`，无网络/额外包，运行：

```powershell
& 'C:\Users\yp\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe' -X utf8 -B 'analysis\par117_camera\run_core.py'
```

**退出 1；`results.json` 不存在。** 最后一次异常在 [run_core.py:183](run_core.py#L183)：`assert log[8]["sha256"] != log[8]["full_view_sha256"]` 的 AssertionError。这里将存储检验封套的摘要与载荷摘要的差异写成断言，最终未成立；该断言是草拟的检验规则，不是对摘要碰撞的证明，也不应当按通过计。此前一次到第 136 行的失败是测试先编码再改原始 bytes；已改为直接改暂存 bytearray，避免把未改的暂存误认成损坏。

运行前已读到核心场景的前半段断言，包括绑定序号沿用、旧 epoch 回调不重新绑定、坏暂存拒绝、提交失败不增加成品、确认失败不增加成品。这些是**局部执行事实**，不替代整套验收。最后一次只运行原场景，无新增故障点。

## 模型实际做了什么

- [host_model.py](host_model.py)：`Camera` 人工指定 request→serial 和 epoch；`PreviewPolicy` 用显式分配记录单拍保留帧及有限预算。`HostStore` 以内存暂存字典、合成校验封套（前缀 `JPG!` + SHA-256 + 原载荷）、独立成品记录和故障标志模拟阶段过程。`Algorithm` 使用私有候选字典抛异常或改副本，以测试派生结果不能搭到另一张图上。
- 刻意保留了一个**真实内存副本**：缩略/单拍准入把 `frame.pixels` 拷入独立对象（[host_model.py:164](host_model.py#L164)）；暂存与成品是 Python 对象表，不是 DMA buffer、重映射或存储零拷贝。没做真实文件同步、原子 rename、JPEG 解码、内容校验器或断电注入。
- 测试中的故障场景把 `stage_shot`、`commit_shot`、`confirm_shot` 分开；确认/提交失败不改写其他对象的记录。成功稳定照另用独立 `fault_shot()` 且 `fresh.write` 后检查视图载荷，之后才模拟预览覆盖及稳定记录不随之失效（[run_core.py:82](run_core.py#L82)、[run_core.py:113](run_core.py#L113)）。这些是隔离的主机夹具，没有证明所有输入或调用者都不会破坏这些不变量。
- 编码入口超过合成载荷 512 字节上限时明确 `MemoryError`（脚本结束前用 512/513 字节边值试点）；不是已测真实 JPEG 或设备内存预算。`full_view` 只返回已隔离字节，不伪装解码器。

## 下一轮最该先修/补的不是主机端口

状态字段、预算与释放记账在对账/恢复路径尚不一致：例如 `Shot.state` 由成功保存路径在测试中直接置 `STORED`；暂存字典按 epoch 区分与成品 token 的 serial 区分是两套登记，不能声称能按同一键重试任意崩溃；`recover_after_host_restart` 仅从同一内存 `shots` 重建计数，不会恢复真实持久层或原缓冲；`deliver` 旧 epoch 返回的哨兵本身达到超预算前也可能被误当普通预览。上述是已知的模型缺口，**下一轮应先限定并修正契约、单一 token/余额不变量与可观察恢复**。当前不要把它当独立相机固件、真实 J501 记录、SDK 适配或安全存储参考实现。

## 下一轮实际工程

实际产品尚缺独立相机套件选型与 BOM、受管 frame backend/驱动与 DMA、请求生效回执/时钟、硬件 JPEG/显示、按键、真实持久化文件系统/目录同步与防断电、独立进程/沙箱、真实算法插件和整机验收。它们没有在当前机器上运行或下载；本轮不承诺全部。

## 取舍参考与改动边界

读了 [上一轮设计](../par116_camera/DESIGN.md) 和 [待办清单](../par116_camera/BACKLOG.csv)，二者只读，未改。前者的生命周期、生效帧与持久提交是取舍来源，不是本轮结果。未读或修改原片；只在 `analysis\par117_camera` 写代码与本报告。原片及目标目录外工程留待下一轮以独立任务处理。该批代码与 [REPORT.md](REPORT.md) 封存在本轮，不进入集成验收。
