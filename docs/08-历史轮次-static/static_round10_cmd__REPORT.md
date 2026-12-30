# task-88｜`0x114a20` / `0x11462c` 定点复核：未证外部调用者，补清匹配分支

**结论：本轮没有找到 `0x114a20` 的新外部调用边或真实注册点。** 已复核原指令及池字；新边是 `0x11462c` 的列表命中分支：`0x1146e0` 和 `0x1146f4` 都读取局部 `sp+0x3f4`，该字为零的一支保留表项并进入名称检查，不为零的一支进入写字段后的汇合点。它是条件内的局部状态读取，不是 ROMFS 改写，也不是对回调参数的调用。树 `01eeb7768b1c9bc0`，任务 `task-88`。只写本目录；对照[第八轮](../static_round8_cli/REPORT.md#L7-L24)与[第九轮](../static_round9_cli/REPORT.md#L5-L19)，未改旧证。原片 [A7LS-Firmware.bin](../j501_parts/A7LS-Firmware.bin)，48,369,664 B，SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`。[目标读数与同对象 SHA](target.frompython.log#L1-L6)同次取得，[原生退出 0](target.frompython.exit.txt)、[stderr 0 B](target.frompython.stderr.txt)。

## 1｜定点原字与取址对象（仅静态字）

- **入口与参数。** [起头及传参全窗](branches_utf8.stdout.txt#L120-L136)：`0x114a22 mov r4,r0`；[`0x114a24` 是 2 B `b148` 的 Thumb LDR](bound_check3_stderr_utf8.txt#L8-L10)，其池槽 `0x114a24+4+0x2c4=0x114cec`，实字 `0xc0de6f8c`（[字窗](target.frompython.log#L2)），`0x114a26 ldr r1,[r0]` 确实解引用该字。判零分支只读；为零才在 `0x114a32` 写入 1。原字常量只说明若按其内存模型读，地址落在静态数据范围；没有执行该读取。仍不把此字认作寄存器、锁、命令、函数或 ROMFS 节点。
- **不要拿代码字节或 ARM 宽当成这张字池的地址。** `0x114a20..33` 的原始字节为 `10 b5 04 46 b1 48 01 68 00 29 01 d0 00 20 10 bd 01 21`；把 `0x114a24` 的模 4 地址当作池槽会错拿 `0x680148b1`。`0x114cf0` 的 `6c 6f 67 5f` 寻址按小端读为 **`0x5f676f6c`（`log_`）**，池槽地址仍为 `0x114cec`。Thumb [相同 LDR 文本对应的池槽](discovery_utf8.stdout.txt#L126-L130)已独立核对。`0x11462c` 的 `0x114668` 与 `0x1146c4` 分别以 `ldr r4/r7,[pc,#0x2f4/#0x298]` 取到 **同一 `0x114960` 池字 `0xc05c66fc`**；不能把字池里紧接着的代码表四字当指令执行。
- **`r1`、`r3`、`r2` 分别指哪。** `0x114a3c adr r3,#0x2b0` 与 `0x114a3e adr r1,#0x2bc` 是两条不同的 `ADR`，分别给出 `0x114cec`（上项池字位置）和 `0x114cf7`。后者落在 `0x114cf0` 起始的名串 `log_init` 的 **`t`** 上，字节 `74 00`；名串后是 `log_init.txt`，再后到 `0x114d34` 才为 `save` 的指令字面（[定点原字窗](discovery_utf8.stdout.txt#L126-L130)）。`r0` 是调用前保存的实参；`r2` 是 `0x114a34 BL #0x12e798` 的返回。以上支持静态传参形态，不等于已观察调用或成功结果。

## 2｜命中的保存分支与另一个返回零分支

1. **[从行首对齐到命中点](branches_utf8.stdout.txt#L50-L96)**：`0x1146b6 BL #0x25649c` 的返回写入 `sp+0x11c`；[返回零跳至 `0x11476e`](branches_utf8.stdout.txt#L95-L106)。该支有具体的 `bl #0x24b5a0`（指向 `0x11476e` 处的 `adr r0,#0x258`），恢复栈后返回 `-1`；不是列表为空时假定成功。非零时，`0x1146c0..c6` 将 `sp+0x114` 的索引置为 `r5`、清零 `r6`，取表基址为 `r7`，以 `8*r5` 为字节偏移，`[r7,r4]` 读行首。
2. **分支先查串，再读取 `sp+0x3f4`。** `0x1146c8 ADR r1` 得 `0x114980`（`w` 串）；`0x1146ca..cc` 将该行的 `r0` 与 `r1` 交 `0x24d658`，返回零在 `0x1146d2` 跳到写字段支。返回非零，同串再次比较后，`0x1146e0 ldr r0,[sp,#0x3f4]`：**零则在 `0x1146e4` 跳 `0x114708`**。不相等再比对 `0x1146f4` 的 `sp+0x3f4`：**非零同样跳 `0x114708`**。`0x114708..1a` 读取表项名字及第二字，按 `r7+r4`、`r6`（此前初值零）构造写到 `sp+0x16c` 的字串。因而此支不是调用 `0x1146fa` 的存储指令；后者只在另外的命中分支给 `[r7+r4+4]` 写 1。
3. **两处为零的汇合条件保留后续。** 在 `0x114702..706`，当另一分支 `0x1146f2` 不跳转时，会再 `ldr r0,[r7,r4]` 并判名称指针是否为零。该 `ldr` 的对象与每行的第二字是相邻的不同字。这条零值保持路径没有可由本轮静态字节推出的实数值、锁所有权或回调调度；[第八轮](../static_round8_cli/REPORT.md#L14)的字段写入和包装器未证边界不变。这里没有把 `w` 串或尾部的 `save` 行名自动认成同一条实际命中路径。

## 3｜仍缺的上层入口与有界结论

原指令中只有 `0x114a40 BL #0x11462c` 的参数准备，没有新的上层调用者。`0x114cf7` 指向名串内部，更不能据相邻名推调用契约或上下层。本轮未重扫全固件，未由静态字 `0xc0de6f8c`、`0xc05c66fc` 等作全片引用否定，也未将 `0x12e798` 返回的配置值、`sp+0x3f4` 的实值、进入设置后的返回值或任何命令是否运行视为已观察。所有程序分析仅为原片读取、固定窗 Capstone 和主机算术；无 ARM 执行、加载或仿真、设备或镜像。

## 4｜原输出、实际退出与失败留档

- 成功窗：[首轮原字与 Capstone 文本](discovery.stdout.txt)（[UTF-8 视图](discovery_utf8.stdout.txt)）、[分支边界](branches.stdout.txt)（[UTF-8 视图](branches_utf8.stdout.txt)）、[池字读取](literals.stdout.txt)（[UTF-8 视图](literals_utf8.stdout.txt)）。各次 Python 实际报告退出 0，分别见[首轮](discovery.exit.txt)、[分支](branches.exit.txt)、[池字](literals.exit.txt)，各对应 `.stderr.txt` 0 B。[首轮原始窗](discovery_utf8.stdout.txt#L103-L125)故意展示表中同列字一起解码可形成错误指令，**只取原始字节与表界，不以这些伪解码认定实际控制流**。
- 初始独立校验多次实际报断言失败；[首失败](bound_check.stderr.txt)、[再试](bound_check3.stderr.txt)、[元数据试](bound_check4.stderr.txt)、[细节试](bound_check5.stderr.txt)及[复发](bound_rerun.stderr.txt)未删，真实[退出 1](bound_check.exit.txt)等保留。定位及文本编码曾干扰观察，不能用那些记录替代可用字节。后续[目标实际读数与退出](target.frompython.log)、[首轮窗输出](discovery_utf8.stdout.txt)、[分支窗输出](branches_utf8.stdout.txt)来自复核过的 `probe.py`，没有用退出 0 反推原片运行。先前空窗、重复假值和主机 SHA 比较的差异仍属于待独立复核的观测异常，不改写旧退出。
- [最终定点重放校验器](bound.py)未改成通过：它以 `0x114cec` 作 `0x114a24` 的 LDR 池槽，但 `0x114cec` 是解引用所得对象，不是 PC 相对加载的字池槽；最终[实际重放退出 1](bound_rerun.stderr.txt)保留。读出的地址算式只作为[独立复核记录](bound_check3_stderr_utf8.txt#L8-L10)，取证采用正确等宽 `ADR` 规则与[首轮原字节窗](discovery_utf8.stdout.txt#L2-L19)，不改写失败退出。
