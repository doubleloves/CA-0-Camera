# r22-boot｜task-136：返回尾线与拷贝旁路只到静态边界

树 `tree-4d9550d543b57650`，`task-136`；本轮只写本目录。只读原片 [A7LS-Firmware.bin](../j501_parts/A7LS-Firmware.bin)（48,369,664 B，SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24c4c5c677268dad`）与 [R21 主线](../static_round21_report/REPORT.md)、[R21 boot](../static_round21_boot/REPORT.md)。复用旧 A32 辅助脚本的短窗只读包叶的静态主机拼接，134,316 B，SHA-256 `4a7b36b943f56c46931eecb0bda2af695686ebf86899eb3ccd7a2bb6d2ac77e1`。G 不等同 RAM、原片同址、有效内存或可加载镜像。未加载或执行目标、未仿真或操作设备、未写镜像或改旧证。

## 1｜`1a290` 的真实局部返回，不把保存值等同运行结果

- [旧辅助窗口](r21-window-copy-mid.log) 首次在 `1a330` 按旧脚本的停止标记停下，**该次仅核对身份，未产出指令**。去掉该标记后，[[1a290,1a384) 的窗口](r21-window-copy-body.log#L39-L45) 核到 `1a314/318` 为 `subs r2,r2,#0x20; blo 1a33c`；超前一字的 `1a32c` 是条件 `ldrhi r3,[ip],#0x20`，不是无条件从旁边字池读取的指令。[补读段](r21-window-after-tail.log#L6-L9) 则从 `1a384` 开始，条件为 `cmp r2,#4; blo 1a570`，该补读窗还把后续 `1a594 bx lr` 与独立 `1a5a0` 开始、含 `svc #0` 的代码相邻字节分开，两者没有合并成一条连续流。
- [短复制及三个常规返回字](r21-window-copy-short.log#L6-L15)：`1a570` 是 `lsls r2,r2,#0x1f`，后有 `ldrbmi/ldrbhs`、`strbmi/strbhs`，未据此认某次长短复制成功。`1a58c add sp,sp,#0x1c; 1a590 pop {r0,r4,lr}; 1a594 bx lr` 是可见出口；`1a378/37c/380` 也为 `pop r5..fp; pop r0,r4,lr; bx lr`，但本窗未由此证明 `1a378` 的每条前驱都返回那里。入栈保存的 `r0` 与 `pop` 后的实际调用者只在静态控制关系和栈可写等前提成立时相联系，没有证明 `16d80` 跳达或其因、果。

## 2｜仍缺的关系，封存而不补填

`16d74` 对返值的减 `6`、`16d80 b 1a290` 在 R21 已核；本轮新增窗口只说明拷贝代码的后续边界。调用者栈槽是否实际由 `16e1c` 写入可读第五参、旧 `r1` 是否仍是可用源、以及复制的地址范围均未闭合。**没有新增成功的 G 重定位、真实读写、日志、设备或完整启动证据。**

## 3｜主机实退与封存

- 本目录另建 [静态探针](boot_static.py)，前三个录制尝试都不是 ARM 或设备失败：第一次复制原片 SHA 时误写末段，[stdout/stderr 汇总](first-copy.log) 在 `identity()` 的 SHA 断言退出，[退出码 1](first-copy.exit.txt)；把原片常字修正到 64 位后仍用错误的当前文件前缀，追加一个长度切片没有改变误写的串，[第二次日志](copy-after.log) 仍退 1，[退出码](copy-after.exit.txt)；加 `-X utf8` 未修正常字，[第三次日志](copy-utf8.log) 仍退 1、[退出码](copy-utf8.exit.txt)。原片的实际 SHA 在同组独立 PowerShell 校验和旧脚本窗口中一致。错误的探针未删，不以其为基础宣称完成原片核验或取得新增解码。一次更正性主机命令本身也失败，未形成有效校验记录，不计作成功。
- 旧脚本 [短复制补读](r21-window-after-tail.log)、[原脚本长窗](r21-window-tail.log)、[显式短尾](r21-window-copy-mid.log)、[短复制后段](r21-window-copy-short.log) 与有效的 [长窗本体](r21-window-copy-body.log) 均为原片/静态 G 身份核对后的有限 Capstone 文本。前几份是**同一长窗的窄读或早停**，包括仍被其旧函数体阻断的读取；[两次实际退出汇总](r21-window.exit.txt)为 0、[第三次单读](r21-window-third.exit.txt)为 0，[更早一次试图读中段](r21-window-second.exit.txt)为 0。成功仅指原字节读取/局部译码；不再追加设备或运行实验。原片未改，整项仍未完成。
