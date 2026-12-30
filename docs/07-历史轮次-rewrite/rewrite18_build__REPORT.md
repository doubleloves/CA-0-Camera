# 第十八轮｜J501/A7LS 主机 ARM 构建方法验收

树 `tree-22686783e2164a4f` / `platform-contract`；worker `r18-build`。共享任务表授权未返回独立 ID。仅写本轮目录与临时探针目录；未提取或运行原厂镜像、未加载/映射/仿真/刷写任何产物、未操作设备。只有作者新写源码经主机编译和静态读取；未交付可刷固件或可运行 ARM 程序。

## 1. 结论与最短复算

**可构建最小 ARM ET_REL：通过。** [probe.c](probe.c) 是无头文件的两个纯整数函数，含一个由未定义符号调用的真实函数；不读取地址、内存、设备、浮点环境或系统接口，不是原厂实现。本机 LLVM 的 ARM 前端和 ELF 后端实际写出 ARMv6 ABI 对象，能被独立解析出机器码、段、符号和重定位。**主机 LLD ET_EXEC：不通过；交叉 libc/sysroot/可执行运行时未证实可用。**

复算（PowerShell 中 `$OUT` 为本报告目录、`$TMP` 为一个全新的空白临时目录；从原始源码重建，勿沿用下方旧产物 SHA）：

```powershell
$OUT = (Get-Location).Path
$TMP = Join-Path $env:TEMP ('rewrite18_recheck_' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $TMP | Out-Null
$CLANG='C:\msys64\mingw64\bin\clang.exe'; $LD='C:\msys64\mingw64\bin\ld.lld.exe'
$READ='C:\msys64\mingw64\bin\readelf.exe'; $PY='C:\msys64\mingw64\bin\python.exe'
$FLAGS=@('--target=armv6-none-eabi','-mfloat-abi=soft','-mabi=aapcs','-O2','-fPIC','-ffreestanding','-fno-builtin','-fno-stack-protector','-fno-asynchronous-unwind-tables','-fno-unwind-tables','-nostdlib','-nostdinc','-isystem','C:/msys64/mingw64/lib/clang/22/include')
& $CLANG @FLAGS -mno-thumb -c (Join-Path $OUT probe.c) -o (Join-Path $TMP probe.o)
if ($LASTEXITCODE -ne 0) { throw 'ARM A32 compile' }
& $CLANG @FLAGS -mthumb -c (Join-Path $OUT probe.c) -o (Join-Path $TMP probe.thumb.o)
if ($LASTEXITCODE -ne 0) { throw 'ARM T32 compile' }
& $READ -h -S -A -s -r -W (Join-Path $TMP probe.o)
# 通过验收仅要求以下 Clang、readelf（上述 A32 产物）。辅助脚本和 LLD 不在本次成功门槛。
# 下面仅重现错误前端/归档缺失，不声明产物成功，也不用于生成固件。
& $LD -m armelf -r (Join-Path $TMP probe.o) -o (Join-Path $TMP unused)
```

A32 版本有实际编译、readelf 转储和由此直接推导的机器码证据；T32 仅为附带的另一次编译对象，未保留其主机 readelf 转储作为验收证据。`-ffreestanding`、排除 builtin 和系统头让代码只依赖自身与一个应另行供给的 callee，不证明已经解决该依赖。

## 2. 实际对象与既有草稿区分

关键原始输出：[A32 readelf 转储](probe.elf.txt)、[驱动明细](cc-driver.log)、[零字节编译日志](compile.log)。复查时临时目录的 LLVM IR 有 `target triple armv6-unknown-none-eabi` 和 `+armv6,+soft-float`，但已清理该临时目录；**复算以本节命令和保留的 readelf 转储为准**。

| 项目（A32 `.text`） | 实际值 |
|---|---|
| ELF 与目标 | ELF32 LSB；`e_type=ET_REL(1)`，`e_machine=EM_ARM(40)`，`e_flags=0x05000000`（Version5 EABI）|
| 段与端部 | 11 个节头，40 B/条，`e_shoff=612`；`e_entry=0`, `e_phnum=P=0`, `e_phentsize=0`。`.text` 文件 `0x34`、相对节偏移 `0`、大小 `0x38`、`PROGBITS`、`AX`、对齐 4 |
| 定义符号 | `rewrite18_mix`：`STT_FUNC, GLOBAL, shndx 2`，相对 `.text+0`，长 20 B |
| 定义符号 | `rewrite18_call`：`STT_FUNC, GLOBAL, shndx 2`，相对 `.text+0x14`，长 36 B（含尾部字池）|
| 未解析符号 | `rewrite18_callee`：`STT_NOTYPE, GLOBAL, UND`，值 0，长 0；无名字伪装成已解决库函数 |
| `.rel.text` | 文件 `0x1ac` 一条 `R_ARM_CALL`（类型 28），`r_offset=0x20`，`r_info=0x0000071c`，符号索引 7 = `rewrite18_callee`。补丁工具须按规则写入指令；**并未移动到 callee，并未求出外部地址** |
| 额外的框架节 | `.ARM.exidx` 有两条 `R_ARM_PREL31`（相对 `.text` 节符号）；不是我放置的 unwinder，也不表示实际可进行异常栈展开。无 PT_LOAD、PT_INTERP、PT_DYNAMIC |

原片 kconfig 已查[CPU 和 ABI 相关项](../j501_parts/J501-A7LS-688.kconfig#L429-L446)：`CONFIG_CPU_V6=y`, `CONFIG_ARM_THUMB=y`, `CONFIG_AEABI=y`；[浮点项](../j501_parts/J501-A7LS-688.kconfig#L512-L518) `CONFIG_VFP is not set`，[MMU 项](../j501_parts/J501-A7LS-688.kconfig#L224-L229) `CONFIG_MMU=y`，并标明旧 Linux/arm。这是目标配置/编译器选择的依据，不是实机验证。

## 3. A32 机器码证据：代码与调用重定位

[readelf 原始转储](probe.elf.txt) 实际分出以下指令；末尾字池是数据，不将它的原始字打印成反汇编。

| `.text` 相对偏移 | 文件字节（LE） | 指令/含义 |
|---:|---|---|
| `0x00` | `80 00 80 e0` | `add r0, r0, r0, lsl #1`，即乘三 |
| `0x04` | `01 00 80 e0` | `add r0, r0, r1` |
| `0x08` | `a0 03 20 e0` | `eor r0, r0, r0, lsr #7` |
| `0x0c` | `11 00 80 e2` | `add r0, r0, #0x11` |
| `0x10` | `1e ff 2f e1` | `bx lr`，返回 |
| `0x14` | `06 00 5f e3` | `cmp r0, #0x5a000000`（常数可为旋转立即数）|
| `0x18` | `78 56 34 12` | 数据；由移位和零值低位构成比较用立即数 |
| `0x1c` | `00 00 00 eb` | A32 `BL`，编码保留为相对调用占位（PC 为 `0x24`），不能将该初值当成外部 callee 的最终地址；`R_ARM_CALL` 将改写此指令 |
| `0x20` | `06 00 5f e3` | `cmp r0, #0x12000000`（即 #0x12345678）|
| `0x24` | `1e ff 2f e1` | `bx lr` |
| `0x28` | `06 ff ff ff` | 填充/字池，`0xffffff06`；不是有效返回指令 |

上述字节可由下列只读 Python 命令独立读取实际对象，对照表内偏移与已保存的 [readelf 符号、重定位和属性](probe.elf.txt)；指令解释是静态 A32 语义，不是已运行结果。特别区分 `r_offset`：`.rel.text` 的 `0x20` 相对于 `.text` 开头，不是文件偏移 `0x20`；文件位置为 `0x34+0x20=0x54`。`readelf` 已实际给出一条未定义符号 `rewrite18_callee` 的 `R_ARM_CALL`。其中 `Tag_CPU_name=arm1136jf-s`、`Tag_CPU_arch=v6` 是目标静态声明；不声称用独立运行证明其算术或强访存安全。下面的命令是数据读取，非链接器或运行器复测。

```powershell
$b=[IO.File]::ReadAllBytes((Join-Path $TMP probe.o)); $b[0x34..0x6b] | ForEach-Object { $_.ToString('X2') }
# 只读验证：段范围、符号索引 7、r_offset=0x20、r_info=0x0000071c。
& $PY -I -B -c "import pathlib,struct,sys; b=pathlib.Path(sys.argv[1]).read_bytes(); print(struct.unpack_from('<II',b,0x1ac)); assert struct.unpack_from('<II',b,0x1ac)==(0x20,0x0000071c)" (Join-Path $TMP probe.o)
```

`-mfloat-abi=soft` 与 `-mabi=aapcs` 实际进入 Clang 驱动；本次探针全为整数，未生成任何 VFP 运算或软件浮点运行时调用。目标 `arm1136jf-s` 是 Clang `armv6` triple 的解析结果，不是从原厂微架构提取得到的事实。若纳入更广泛 C 代码，浮点 helper 及对齐/异常范围应按新的验收单单独审。

**验证状态**：验收只按成功实际生成对象并读取的 [readelf 转储](probe.elf.txt) 及上面的原始字节/重定位复算。辅助检查器有断言/类型错误，其输出文件为空，已清理；不能算静态通过。试制临时对象已清理，其记录 SHA-256 为 A32 `0ed489594b8ef0f2703b7903d0b38bb39ada90954ab8c285010470d60c53d1c1`（1052 B）、Thumb `a96ba50e1a3ad16b58c5da2d423c7dd04f31b80362058106b59051e28ccb21f3`（1036 B）。后者仅是额外构建观察，不列为成功验收。不把目标运行、工具零退出码或未经保留的工具输出当作编译/ELF成功证据。

## 4. 已定位能力、失败、依赖与安全边界

| 路径/探测 | 版本与实际结果 |
|---|---|
| `C:\msys64\mingw64\bin\clang.exe` | [版本记录](clang-version.txt) LLVM 22.1.8，MSYS2 `mingw-w64-x86_64-clang 22.1.8-2`。`-print-targets` 含 arm/thumb；[驱动日志](cc-driver.log) 显示 `armv6-unknown-none-eabi`、`arm1136jf-s`、`+armv6`, `+soft-float`, `-vfp2`, `-neon`, `-fpregs` |
| `C:\msys64\mingw64\bin\readelf.exe` | [记录](readelf-version.txt) GNU Readelf 2.47.20260726；实际检验 ET_REL/ARM/段/符号/重定位。**可检 ARM 不等于此工具可链接 ARM** |
| `C:\msys64\mingw64\bin\ld.lld.exe` | LLVM/LLD 22.1.8；直接 `-r` 探测在工具响应中报 `lld: error: unknown argument: -r`、退出非零，[可读诊断](partial-link.log)注明是据该响应重存的文本（原重定向文件空白、已清理）。进一步实测归档输入，工具以 0 返回空壳输出，**不采纳为链接成功** |
| 现有 `ld.lld` + 归档前端 | 在临时目录用 `C:\msys64\mingw64\bin\ld.lld.exe -m armelf -static` 解析主机 `ar.exe rcs` 形成的归档，复现 0 退出。归档按原命令实际只含 8 B `!<arch>\n`，没进行有效的 ARM 成员入库校验；生成的 508 B ELF 头虽然 `ET_EXEC`，但没有 `.text`、仅在 `.comment` 有 LLD 文本；不能据此说形成可执行 ARM 程序。这是错误的负控制，未纳入交付，也未读取作运行或加载 |
| 主机 GNU objdump | 实查 BFD 版本 2.47.20260726，`-i` 仅注册 x86/PE/通用二进制，`-d` 报 `UNKNOWN!`/`can't disassemble`。空的原生输出/重定向未保留作证据，也不冒充 LLVM objdump |
| 静态读取与解码能力 | `C:\msys64\mingw64\bin\python.exe` 实测 Python 3.14.7；既有 [Capstone 5.0.7](../tools/python/capstone/__init__.py) 与 [pyelftools 0.33](../tools/python/elftools/__init__.py) 可辅助静态读取。本轮不以 GDB 或自写检查器的初步结果作为成品验证；只采用已保存的成功 readelf A32 转储、原始代码字节与原重定位，不改原片/不运行 ARM 指令 |
| 交叉 GCC/运行时 | 检索未发现可用的 `arm-none-eabi-*`；Clang 搜索目录为 x86_64-w64-mingw32 及资源头，因不是 ARM 编译备选，未用其 MinGW CRT/libgcc。kconfig `CROSS_COMPILE=""` 只是原配置文本，不意味着本机存在对应驱动 |

**严格能力边界**：ET_REL 是带段/符号/重定位的可链接输入，不是可执行映像。此次没有可用正式 LLD 链接步骤去形成独立的 ET_EXEC。若以后要验收 ET_EXEC，必须先提供明确的存储映射（MEMORY 或等价布局）、入口地址与 ARM/Thumb 状态、栈/sp、异常/中断与 BSS/零初始化/虚拟寻址边界（若使用）、清楚的启动调用接口及外部 callee/运行时依赖，再校验最终段映射、重定位和入口字。原厂应用 `0x87d0`/`0x88a8` 也是原厂独立布局字段，不是这套不含内核的探针的入口；不能把任何拟定的加载基址、SP 或外链地址硬编码成可刷镜像。没有可证可用的交叉 libc、sysroot、libgcc 或完整 ARM 用户态装载器/内核链；未进行系统调用或强访存行为承诺。

## 5. 提交与封存

交付仅为独立 C 探针、可复算命令和 A32 的 readelf 静态证据，位于 `analysis/rewrite18_build/`。无目标映像、可运行固件、可链接的新镜像、临时对象或反汇编草稿。失败的 LLD 与未通过的检查器不纳入成品；空归档/空壳 ELF 及辅助检查器产物已清理。按 lead 指示封存：不进一步追调 GDB、ELF 执行、内核或相机实现；剩余条件为上述启动/映射/运行时和硬件侧验证，均未宣称完成。
