# par116-build｜并行主机检查封存：新增适配器试验未通过

`tree-00e0fbfa836e0683` / `task-8`。本目录只保存本次新写/运行的脚本、测试与诊断；原片和旧的 `rewrite38_gate_model`、`rewrite18_build`、`rewrite23_host` 等均未修改。没有读取/执行/仿真/加载原片，未生成或执行 ARM 对象、固件、镜像、设备程序；没有网络访问、工具安装或设备操作。

## 1. 最终结果（可核对）

| 单元 | 实际状态与证据 |
|---|---|
| 原 R38 形状门模型主机回归 | **通过**：从只读原件另建 x86-64 PE 临时程序，严格 C11 编译/链接，实际输出 `local ATAG shape-check model: 704 cases, 0 failures`，进程退出 **0**。 |
| R18 的 ARM 编译探针 | **旧证据仍是 ET_REL 能力观察**：确认 `C:\msys64\mingw64\bin\clang.exe` 存在，实测 `--version` 为 22.1.8 / x86_64-w64-windows-gnu；本轮不重产 ARM 对象。没有可用整机链接与执行布局，不能成为构建固件的成功证据；不把旧 LLD 失败或空壳输出提升为通过。 |
| R23 主机等待/poll 接口试验 | **未验收**：旧报告保留原 159 个案例、136 不一致、退出 1，不纳入新的固件接口。 |
| R31/R32 主机位提取 | **未全通过**：旧 O0/O2 输出仍有错误；不能借本轮 ATAG 工作通过来宣称位提取或硬件接口完成。 |
| 本轮新增 `host_atag_reads.c` 适配器记账测试 | **失败，非完成品**：最新严格构建、链接均退出 0；实际运行 **884 例、882 例失败信息、退出 2**。脚本按该退出值传播成终态退出 **1**。未调低约束以取得绿色结果；保留失败和临时诊断，不把退出 0 的编译/链接或原始输出中的 `got=0` 当成功能通过。 |

最新结果的原始行位于 [最终执行 stdout](last_execute.stdout.txt)；[严格构建和运行证据](host_atag_verification.jsonl) 依次记录版本、编译 gate、编译 tests、链接与执行的退出（0、0、0、0、2）。最终脚本运行末行 `script exit=1`。Shell/脚本异常诊断与真正的断言失败分开记录。`failed_wrong_cast.jsonl` 的旧原型另曾在宿主运行抛出异常 `-1073741819`；已从最终 C 源移除错误签名强转和无效比较，不作为通过或合法 ABI 测试。

## 2. 复核实况与局限

- 本机实测 `clang.exe --version`、`readelf.exe --version`（GNU 2.47）；旧报告所指的 Clang/Readelf/LLD 路径均存在；只用已验证的 Clang 编 x86-64 主机程序。Clang 默认这一 Windows 目标的中间文件是 **PE/COFF**，不是 ELF；本轮用原生文件头检查 `gate.obj` / `tests.obj`（AMD64 `0x8664`），`host_atag_reads.exe` 是 MZ 头 PE。没有误用 `readelf` 检 PE（旧尝试报 `Not an ELF file` 未采纳为成功）。x86-ELF 的早期旁路探测因工具资源头不可用失败，不入通过范围；不安装替代库。
- 脚本将旧 gate 原文件哈希在运行前后比对，结果一致：头 `fe42747e4d7eeb18b475c94ef2bad54024e0d5a93fffd268f0627d9922eaa41d`、实现 `c60675759bf217d9710d68af7bbf1c9e5118eda2b86bfe5da40f67c78daa1ab4`；[只读原 gate 副本](gate_source_atag_gate.c)、[头副本](gate_source_atag_gate.h) 在本目录仅作打包与静态查看。未将未验收适配器提升为平台接口，也未回写旧目录。
- 新增 `read_host_words` 的 `calls++` 发生在读取任何用例字段之前；首次调用后 `fixture.present` 与 `writes` 可能不再对应预置值；异常用例中还曾观察到计数/返回值的对账不一致。新测试只比较了少量概要字段并增加了记账逻辑，未完成对全路径的独立验证。不能据此断言模型本身有问题，也不能用“候选返回正确”否定测试与适配器不匹配。诊断用 `mismatch example` 是局部差值提示，不是一致的全量跟踪或根因证明。
- [主脚本](run_host_atag.ps1) 是未验收试验的复现脚本，默认令新适配器试验从空临时台重编译、链接、执行后清临时代码；失败时保存摘要与该次输出到本目录。其尾部会以实际异常的子进程退出码结束 PowerShell；本次得到 **1**（测试本身 2）。诊断历史文件为保留不同编号的诊断，不是成功基线，部分过程文件记录不是本轮最终脚本版本；成功通过目录的可核对原件是上表原始 R38 回归和主脚本记录的四阶段结果。

## 3. 怎样复算

从工作区根目录以 **Windows PowerShell 5.1** 启动（没有安装第三方包；原模型头文件解析依赖同级旧目录，旧对象/固件均不链接）：

```powershell
& 'C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe' -NoProfile -STA -ExecutionPolicy Bypass -File 'D:\360行车记录仪\analysis\par116_build\run_host_atag.ps1'
# 预期复现实验性适配器的失败，非成功回归：执行进程退出 2、脚本退出 1。
```

如需另存证据，在尚无 `host_atag_verification.txt` 时可用 `-Log host_atag_verification.txt`；脚本不接受覆盖已有 `host_atag_verification.txt`/JSONL 失败记录。当前保留 `host_atag_verification.jsonl`（未验证失败证据）及实际最终 stdout。编译选项为 `--target=x86_64-w64-windows-gnu -std=c11 -O2 -Wall -Wextra -Werror -Wpedantic -I <旧R38目录>`；分别 `-c` 旧 `atag_gate.c` 与新 `host_atag_reads.c`，将两个 PE 对象链接为临时主机 exe。只编译和链接自己的新测试，无 `-m32`、无 ARM target、无固件链接、无 Flash 操作。一次临时 O0 尝试仍退出 1（失败复现），不以降低优化级宣称通过。

成功基线单独复算（仅旧 `atag_gate.c`/`test_gate.c`；当前另用已验证 Clang，同一严格主机目标/标志，临时 PE 程序）：

```powershell
$root = 'D:\360行车记录仪\analysis'
$tmp = Join-Path ([IO.Path]::GetTempPath()) 'par116_r38_final_reexec'
if (Test-Path -LiteralPath $tmp) { throw 'Choose an unused directory' }
New-Item -ItemType Directory -Path $tmp | Out-Null
try {
  $cc = 'C:\msys64\mingw64\bin\clang.exe'
  $flags = @('--target=x86_64-w64-windows-gnu','-std=c11','-O2','-Wall','-Wextra','-Werror','-Wpedantic','-I',"$root\rewrite38_gate_model")
  & $cc @flags -c "$root\rewrite38_gate_model\atag_gate.c" -o "$tmp\gate.o"
  if ($LASTEXITCODE -ne 0) { throw 'gate compile' }
  & $cc @flags -c "$root\rewrite38_gate_model\test_gate.c" -o "$tmp\tests.o"
  if ($LASTEXITCODE -ne 0) { throw 'test compile' }
  & $cc "$tmp\gate.o" "$tmp\tests.o" -o "$tmp\gate_test.exe"
  if ($LASTEXITCODE -ne 0) { throw 'link' }
  & "$tmp\gate_test.exe"
  if ($LASTEXITCODE -ne 0) { throw 'old model regression' }
} finally {
  $resolved = [IO.Path]::GetFullPath($tmp)
  if ($resolved -eq (Join-Path ([IO.Path]::GetTempPath()) 'par116_r38_final_reexec')) { Remove-Item -LiteralPath $tmp -Recurse -Force }
}
```

本次该基线以不同临时目录重复两次，实际均 `704 cases, 0 failures`、退出 0。两次仅针对主机 Python 辅助参数工具及调试命令的额外诊断不作为回归。

## 4. 边界与后续

有效的交付是**核对后的构建矩阵、原 R38 主机基线复核及失败的新扩展封存**，不是新的生产组件或整机成果。新增扩展未通过；不宣称覆盖全 ATAG、真实地址/物理存储映射、启动参数链、内核装载或原机 ABI。`C:\Users\yp\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe` 未在本次试验里成为构建依赖；无网络/安装操作。旧输入哈希和最后一轮日志留作复查；如有后续工作，须另行独立验证适配器条件与完整参考，不得将旧软件形状门推导为可部署固件，或设备/相机/算法已经完成。
