# JPEG 相关代码的有限复核

此页记录本轮主线对[实时支线](</D:/360行车记录仪/analysis/static_resolve_live/REPORT.md>)修正后证据的独立复核，**不证明产出 JPEG 或被压缩像素的有效值**。对象是只读[原片](</D:/360行车记录仪/analysis/j501_parts/A7LS-Firmware.bin>)；没有运行ARM、加载代码、连接设备或生成可刷镜像。

- `0x2aa458` 原字节 `fe f1 22 ed` 是一个 Thumb BLX 指令，Capstone 与从原字节独立算目标一致，静态坐标为 `0x4a8ea0`。之后的 `0x2aa45c` 实际读字池 `0x2aa64c`；`0x2aa460` 再读该字指向的内存字并条件判别。函数返回时确有 `0x2aa478 movs r4,r0` 与最后返回 `r0=r4`；**非零并不等于码流长度或成功编码**。看得到的动态分支只是调用结构，无实际分支历史。
- 附近是一个 `ERR: timer_mode_vdsp_period = %d too small` 计时器诊断串，起址 `0x2aa2d4`。这与原片 `0x2a9ef4` 起的 `ERR: jpeg encode quant matrix not set.` **不是同一原字节区间**；后者的 NUL 在 `0x2a9f1a`，UTF-8范围至 `0x2a9f1b` 排他。只可证这些文件内容存在，不能因字面含 JPEG 就把另一本地函数当压缩器或绑定实际执行。
- 原字 `0x2aa2a0/0x2aa2a4/0x2aa2a8/0x2aa2ac` 分别是 `0x1005/0x1006/0x1007/0xc0db66d4`。这些是不同槽的数值，不能把邻近一个字段的标签泛化为所有本函数头或指针。与 `0x2aa050` 简单记录的静态头/条件及 `0x2aa434` 局部窗口分开；[支线修正记录](</D:/360行车记录仪/analysis/static_resolve_live/CORRECTION.md>)及主线原字检查解释这一边界。
- [主线校验器](</D:/360行车记录仪/analysis/static_resolve_report/jpeg_check.py>)实跑 **退出0**，[输出](</D:/360行车记录仪/analysis/static_resolve_report/jpeg_check.stdout.txt>)和[实际退出](</D:/360行车记录仪/analysis/static_resolve_report/jpeg_check.exit.txt>)仅涵盖上述文字、局部池字与指令目标；此前测试坐标/字符串断言错误另保留，不作原件异常。从 JPEG 初始化前输入到像素通道、码流、长度和文件提交，仍未有同一调用实例把这组局部操作连接起来的证据；源码名、函数名和常量的静态匹配不代替。
