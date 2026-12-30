# task-25：TF 升级路径的静态反例与边界

**范围。** `tree-4d9550d543b57650；tasks=t-update`。只读原片与旧材料，只写本目录；未运行、仿真、装载或调用原片，未接触设备或卡，未改既有报告、写固件。`F+` 是[原片](<D:/360行车记录仪/analysis/j501_parts/A7LS-Firmware.bin>)文件偏移，裸目标不是硬件地址。SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24c4c5c677268dad`（核对 sha256，不是升级资格）。

**结论：** 保留局部 Thumb/A32 标识、分支及写入候选；纠正旧文的三处过度推断，并记录一处新增位段疑点。**无证据证明 TF 文件真实读入、整包验真、可写卡、实际刷写或恢复；也未证明上述程序不会成立。**

## 1. 已有可证的原片语句与明确反例

| 位置 | 原字节及可核事实 | 不采用 / 未证 |
|---|---|---|
| `F+d83f0` 及 `d87d0` 附近 | [底本摘录](<D:/360行车记录仪/analysis/goal_r3_update_static/last-raw-out.txt.readable.txt#L3-L30>)：稳定 Thumb 前缀，`d83fe: BL d7f30`，`d8412: BLX 24d658`；`d8416: cmp r0,#0`；**`d8418: 06 d0` 是 `BEQ d8428`，不是 `BX LR` 或整检查器的返回**。`d8426: pop {r4,r5,r6,r7,pc}` 属另一条路径。匹配器 `F+24d658` 的独立 A32 入口是 `010010e3`=`tst r0,#3`，紧邻 `tsteq r1,#3`、`bne`；不能把它读为 Thumb。 | 不由 `F+d8428` 的共同列表提取及范围/递增条件宣称完整认证或成功；不把`24b5a0`命为设备/加密接口。实际选定文件、输入对象与硬件效果未闭。 |
| `F+1420b0` | [底本摘录](<D:/360行车记录仪/analysis/goal_r3_update_static/last-raw-out.txt.readable.txt#L59-L85>)：`1420b6: movs r0,#0; 1420b8: movs r5,#1; 1420ba: str r0,[r4,#0x18]`，然后 `1420bc: ldr r0,[r1,#0xc]`、`cmp r0,#6`、`beq 142188`、`bgt 1420d6`。原 `142188..142190` 五条跳转指令分别到 `1422b2/142420/1422e0/1422be/1422ca`，其后即为数据。 | **`r2`、`r2=0/1` 以及此页 `1420d6+` 的日志参数/十六进制值判定不能用**；前页 r1/r2 读与写入不成立。这里能证的是状态 dispatcher 的真实前缀和 `6` 的跳转，不等同于目标已到达或有有效校验返回。 |
| `F+142200` 附近 | [底本摘录](<D:/360行车记录仪/analysis/goal_r3_update_static/last-raw-out.txt.readable.txt#L86-L133>)：按明确 Thumb 页开头读到 `70 b5`，随后 32 位指令配对改变；新窗按 A32 的 `F+142208+` 是 `20 73 2c 20 49 50 43 5f…`，相关位置接 ASCII `%s, …`，不是已证有 `142206` 和 `142216` 两个重复调用。 | **上一轮 `142200 push` 后的 `142204` 等具体日志调用也不要直接沿用**。不能因遇到另读就断言 CPU 运行过 A32 段，也不能由 `IPC_...` 字面证明真实升级结果或设备写入。 |
| SD 读取/头检查候选 `F+15d9ac` | [底本摘录](<D:/360行车记录仪/analysis/goal_r3_update_static/decode.probe.txt#L164-L204>)及[调用与后段](<D:/360行车记录仪/analysis/goal_r3_update_static/decode.probe.txt#L205-L268>)：确有 `15da3a: BL 24d448`、`15da42: BL 25649c`、`15da54: BLX 25671a` 候选以及 `15da60..15da70` 分支。另一头检查调用候选位于 **`15da76: BL d83f0`**，前有 `15da72: ldr r0,[sp,#4]`、`15da74: movs r1,#0`，后有 `15da7a: cmp r0,#0`。`15dae2` 等读式全局、`15db22: strb r1,[r4]` 和尾部清理调用均属局部控制流。 | `15da3c` 并非上表的 `BL` 位置；旧文所报 `15da72..15da7a` 的 BL 标错，`r2=1/r3=r6` 与`r1/r2=1` 是不同调用。`24d448/25649c/25671a` 的精确函数作用、所传缓冲来源、返回、读入真实 TF 字节未闭。 |
| 状态写入候选 | [底本摘录](<D:/360行车记录仪/analysis/goal_r3_update_static/decode.probe.txt#L8-L43>)及[后段](<D:/360行车记录仪/analysis/goal_r3_update_static/decode.probe.txt#L65-L106>)：`1285ea` 的 `ldrb/str [r2,#0x3c]` 及后续 `12861e beq`、`128620 BL 12ceea`；`12ceea` 传 `r0=1`，`12ced4`传 `r0=0`，二者分别调用 `12e3f6`。它按选择值实际存在 `12e42e movs r2,#4`、`strb r2,[r1,#6]`、`strb r2,[r0,#0x1f]`；另一路用 `0xa`，并有共享尾。 | 证明的是静态对象写和分支调用，不等于文件授权、写入已成功或物理闪存/可回滚操作。调用者资格与真实对象指向也未闭。 |

## 2. 底本支持的新更正（位段与偏移）

1. **`F+d83f0` 的 `d83fa` 不能用“r1 bit7”概括。** [旧 R66](<D:/360行车记录仪/analysis/rewrite66_header_check/REPORT.md#L9>)写的是 `(r1<<20)>>28` 与 `+0x80`。但这里是**两条分离的移位**：`d83f2 lsls r0,r1,#20` 后再 `d83f6 lsrs r0,r0,#28`，不等于直接对原始 r1 取高四位；原 bit7 移到结果的 bit27，最终高四位来自原 r1 的 **bits 8..11**。`d83fa BNE` 实际以该结果非零跳过 `d83fc`，等价于 `(r1 & 0xf00)!=0`，而不是 `r1&0x80`。故 `r1=0x80` 在该语句非零，旧判读相反。底本 `f2 08 / 06 0f` 可复核；本次另用无原码执行的 bit 公式检查。没有证明调用者实参或由此推出任何文件/校验公式。上述函数地址及取参说明，不抹去旧报告中仍正确的区间/堆栈事实。
2. **旧 R65 两组字串偏移不能串用。** 复核 `15da60 ADR #ec` 按 PC 对齐计算得基址 `15db50`，但完整可读字串起点是 `15db52`，前两字节与前池共用；`15da9c ADR #e8` 指向 `15db88` 的 `Nick check…` 字面，而非 `firmware header is illegal!`。后一完整文本从 `15db6e` 起，和 R65 提及的 `15da8e` 对应；不将所见文本视为已输出。原字节见 [TXT底稿的161..175](<D:/360行车记录仪/analysis/goal_r3_update_static/decode.probe.txt#L161-L176>)；[旧 R65](<D:/360行车记录仪/analysis/WAIST65-TF-UPGRADE-STATIC-REVIEW.md#L17>)。

## 3. 静态复核的真实退出和硬边界

执行命令（从 `D:\360行车记录仪\analysis`）：`C:\Users\yp\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe -X utf8 -B goal_r3_update_static/audit.py`。PowerShell 重定向把 stderr 记成 UTF-16；**原捕获不是 UTF-8，保留不重写**。另存了仅转码的[可读副本](<D:/360行车记录仪/analysis/goal_r3_update_static/run-test-err.txt.readable.txt>)。

- [本次原样 stdout](<D:/360行车记录仪/analysis/goal_r3_update_static/run-test-out.txt>)（[可读副本](<D:/360行车记录仪/analysis/goal_r3_update_static/run-test-out.txt.readable.txt>)）/ [原样 stderr](<D:/360行车记录仪/analysis/goal_r3_update_static/run-test-err.txt>)；[真实退出码 1](<D:/360行车记录仪/analysis/goal_r3_update_static/exit-code.txt>)。降级发生在 `audit.py` 的 `F+142200` 断言：核对曾期待 `push`，这份输出内 Capstone 给出 `strb r6,[r1,r1]`；未运行到 PASS。旧试跑、含生成器括号错误或早期地址/格式错误断言的原样日志在同一目录 `trial-*.txt`、`run.stdout.txt`、`run.stderr.txt`，**不作通过证据**。另一个未得到可核目标的 A32 重叠目标算术检查已从本次脚本移出；未将该算术目标列为已证结果。该脚本的单独断言/工具行为错误不是原片损坏、不存在跳转或硬件失败的证明。
- [本次字节/操作摘录](<D:/360行车记录仪/analysis/goal_r3_update_static/decode.probe.txt>)来自固定小窗的只读解码；窗口外的邻近数据行不是代码证据。另有[底本锚点摘录](<D:/360行车记录仪/analysis/goal_r3_update_static/last-raw-out.txt.readable.txt#L1-L85>)。既往 R65/R66 的未通过断言或早期脚本不作为本次通过结果；按当前硬停止，没有靠重新跑整套测试把这张局部表变成整份验收。
- **实际限制：** 脚本失败发生在 `last-raw` 的 `F+142200` 断言以后继续作调整，故 `F+142200` 成功日志行与较早 `last-raw` 的指令标注不一致。采用这里的实际字节（`4e54 5854 5f4f 4b00…` = `NTSO`/`%s, IPC…` 区域原文），不把成功日志或旧工具页重写成“实机地址”。本报告不使用该未成功分支后的任何 SD 或状态校验输出作通过依据。

**仍缺的硬件证据：** TF 挂载/目录到文件名、读取返回值到检查缓冲区、完整头/包校验与签名依据、优先级/版本/失败策略、实际 NAND/分区写入及只读回验、同板断电/回滚恢复。此次没有从固件/字面推断真实可写卡、已验真或已恢复。
