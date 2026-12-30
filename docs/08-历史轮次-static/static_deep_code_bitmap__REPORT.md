# J501／A7LS 位图：仍缺读取到像素的代码边

**结论：有实证的 GUI／资源诊断、布局处理和资源索引函数在具有图形文件名的高段区域附近；未把其中任何一处绑定为 `bitmaps.bin` 的读取者或像素解码器。** 本支为 `tree-dfca3662a408b95f / task-38`，只写本目录，未覆盖旧报告。原片只读，SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`；未执行/加载/仿真目标 ARM 或固件，未运行解码器，未访问设备或生成可安装映像。下列全为**物理文件偏移**，不是运行时地址或装载基址。

## 1. 已核实什么

- 旧[位图索引](../bitmap_format/REPORT.md)、[消费者探针](../tasks_bitmap/REPORT.md)及[词关系报告](../static_deep_bitmap/REPORT.md)只作为前置。本次原始重读 `bitmaps.bin` 目录行 `0xbd8380`：名后的 `+0x74` 为 `00 f0 00 00` (0xf000)、`+0x78` 为 `bc e4 2a 00` (0x2ae4bc)；`0xbd7900+0xf000=0xbe6900`。该数据起点是旧已核目录关系，不是某条新读指令的返回值。名称在 `0xbd8380` 与 `0x7be650` 各有一份。`0x7be650` 前附近确有逗号分隔的 `z:\`、文件名和 `d:\resource\`；按连续字节算不是规则 4B 指针数组。检查的 `0x7be650/0x7be65c/0x7be698` 及 `0xc07be650/0xc07be65c/0xc07be698`，以及 `0x7be680/0xc07be680/0xc07bd700`，在**原片全字节的未重定位 4B 字面**统计均 **0**。这些否定不能排除索引、相对引用、重定位、压缩或运行复制，亦不能将附近数字的反向假设算作指针命中。
- **GUI 服务附近确有代码链。** 从 `0x297596: 24 a3` 解出 `adr r3,#0x90`，PC 基 `0x297598` 加 `0x90` 指到 `0x297628` 的完整源码路径字串；`0x297598: 32 a1` 的 `adr r1,#0xc8` 实际指到 `0x297664` 的 `%d,%s`（中间 `0x297650` 是 `g2_gui_service.c` 字串的一部分；它是 `0x297628` 内 `+0x28`，不是另一直接 ADR 对象）。`0x29759a: b5 f7 0d fb` BL `#0x24cbb8`，来自非零/索引扫描结束分支；初段以 `0x29758c cmp r4,r5; 0x29758e bne` 分开分支。这里的日志函数入口具自身的参数转传形态，而非只凭错误文字认定。附近多组 ADR/BL 还有类似候选参数转传。`0x297650` 未经复制就用 ADR 直接命中；**PC 相对字面指到它，不等于读 `bitmaps.bin`**。
- **另一组布局算术的证据边界。** 同区 `0x2976d6` 之后，`0x2976f2 ldr r0,[r0,r1]; 0x2976f4 cmp r0,#1; 0x2976f6 bne`；`0x2976fe adds r0,r0,r7; 0x297700 muls r0,r1,r0; 0x297704 lsls r0,r0,#2; 0x297706 adds r0,r0,r1`（`0x297702` 从 `[sp,#0xc]` 重载 `r1`；`0x297703` 附近为 `99 03` 等已对齐半字，不能跨半字截读）。`0x297708 : ldr r1,[r6,#4]`、`0x29770a : str r0,[r1,r2]` 实际向由 `r6/r1/r2` 所指的**该路径内部数组/对象槽**写值；不能为它附上 ROMFS、位图区块或输出缓冲的唯一身份。邻近 `0x2976cc: ldr r3,[pc,#0x254]` 经 `(0x2976cc+4)&~3+0x254=0x297924`，原字 `0xc02ea528`、`0xc02ea564`；`0x297768` 的 `ldr r0,[pc,#0x1c0]` 落 `0x29792c` 得 `0xc02ea570`。这些是**函数附近的初始字池**；字池值不能拿来直接换算 `bitmaps.bin` 的文件偏移。本次未证明配套 `printf` 格式化实参的运行时绑定，也未证明布局输入源/消费者所有权。
- ****BMP 路径与诊断附近有字面证据，但没有消费链。**** `0x551904` 处读到 `g2_render_impl_top_bmp.c`，`0x551990` 的 `g2_resource_impl_bmp.c`，紧接的 `0x5519d4` 读到 `ERR: Unsupport BMP resource version in G2, please use new generation tool`。`0x551904` 前一部分还包含同区形状文件路径；这个字符串区的相邻半字可解成看似有效的比较/存储指令，不能当作真代码。`0x551b60..0x551b70` 所见 `ands/movs/cmp/adds/subs` 等只是更远的局部解码；**无已建立到报错字符的调用或读链，不将它命名为 BMP 解码器**。BMP 名、形参数字及 `G2` 标签不是容器内的有效位图声明。经原字比较，`0x5519d4/0x5519bd` 的未重定位 4B 字面亦 0 命中。
- **能看到真正的资源搜索出口，但不是位图搜索的证成。** `0x3576b4` 起有 `resource_impl.c` 路径和 `Assertion failed!(%s:%d)` 等字面；`0x3575e4` 有普通帧进入，`0x3575fe` 的字面池 `0xc0de7f64` 经后续条件分支和断言标签，`0x357758` 读的是栈内 `r6=0` 的写入。`0x357774` 的字面池对应 `0xc0de81e4/0xc0de8200/0xc0de82ac`，见到 `0x357780 blx #0x2510a4` 的常规源/目的/长参加载实码，后续才进入错误标签引用。就近独立的 `0x357892` 搜索函数中，`0x3578b0..0x3578bc` 按一索引读 `base+idx*20+0x18` 与 `[r6]` 比较；`0x3578be..0x3578ca` 由 `base+idx*20+0x1c` 取一字写到 `[r7]`，不匹配循环至 `0x3578ce..0x3578d2`，`0x3578d4..0x3578de` 收尾。这是**读/比较/返回的静态函数片段**，定位到源表格的一部分，不读到本片位图头，也没有唯一调用；`r5` 的基值不能拿字面串猜定。`0x3578ac` 是某分支入口，不把它标成任意索引安全的函数总入口。

## 2. 未闭边与保留

- 实际读取者仍需连接 **`bitmap` 被选择、`0xbe6900+off` 或经基址/对象间接取得字节、解析记录头、输出缓冲及显式/隐式调用**。本次材料中这些环节尚无同一调用者边界可复算；高段字符串接近、原片出现 `0x100020`、原头的固定位模式，都不是它们的使用证明。
- 在任务档的限定检索中观察到 `romfs.c` 的 `0x502a58`、`decompress.c` 的 `0x507d44`、`freetype_font.c` 的 `0x52d668` 等源码路径候选。前缀范围到 `0x80000` 的小型源名扫描只作路径线索；本次**没有把它们或其他同目录的通用字体/JPEG 路径归为 `bitmaps.bin` 的读取者**。PC 相对字符串命中、未重定位字统计与资源节点关系只能各自约束静态可达性，不能互相补成一段运行证明。
- 无新像素图、无可确认色深/行序/调色板/压缩算法，未把本任务的已存词形/诊断图当像素解码。未重跑压缩猜测或原图像全容器解码，不写回、不构造整机或模拟程序。

## 3. 核验与退出

脚本以已装 Python 3.12 和 Capstone，`-I -B -X utf8` 实际复跑。各块为定点读入的原字节、线性反汇编或整数/字面计数；未把读出的原始字串或任何内存切片当软件指令运行。

| 命令（均在工作区根，解释器为 `C:/Users/yp/AppData/Local/Programs/Python/Python312/python.exe`） | 实际退出与输出 |
|---|---:|
| `analysis/static_deep_code_bitmap/missing_chain_probe.py` | **0**；[路径算术与目录/字面探针](missing_chain_probe.stdout.txt)，[退出码](missing_chain_probe.exit.txt)；断言当前数案例，不保证一般寻址模型 |
| `analysis/static_deep_code_bitmap/graphics_slice.py listing` | **0**；[初稿窗口（含误作代码的数据字）](staging/graphics_slice.listing.txt)、[退出码](staging/graphics_slice.listing.exit.txt)；仅作字串定位，未用来证函数入口 |
| `analysis/static_deep_code_bitmap/graphics_slice.py emit` | **0**；[窗口原字/扫描](staging/graphics_slice.emit.stdout.txt)，结果 [slices.json](slices.json)；不是资源树遍历或解码 |
| `analysis/static_deep_code_bitmap/staging/probe_function_draft.py` | **0**；[分窗反汇编和原子窗哈希](staging/static_code_windows.txt)、[退出码](staging/static_code_windows.exit.txt)；只含所列可定位片段 |
| `analysis/static_deep_code_bitmap/static_refs.py --output staging/refs_address_checked.json` | **0**；[最后修订的（不是首轮的）逐窗读法/字池/计数](staging/refs_address_checked.stdout.txt)、[自然退出](staging/refs_address_checked.exit.txt)、[机器可读表](staging/refs_address_checked.json)；输出已加地址范围检查及不覆写保护 |

首次/早段探针有自然非零：编译发现草稿缩进 `1`；`listing` 漏回卷后 SHA 复核 `1`；`refs` 早期有未设 `detail`、错误的半字/字寻址与首条错误字符串偏移，均留作反例，成功输出来自更正后的运行与地址界限断言。探针脚本可重跑但默认不覆盖已有文件，需用新的 `--output staging/…` 名。脚本内对载体的限制是**按偏移读字节、字面/运算、Capstone 反汇编**，未链接/装入原程序。日志无新图片或修改原片；原始对比值仍为 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`。
