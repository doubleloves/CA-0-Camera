# 第3轮｜v214 导入槽与 PLT 的静态复核

只读[原片](</D:/360行车记录仪/analysis/j501_parts/A7LS-Firmware.bin>)及其五块节点、[ELF 名称表](</D:/360行车记录仪/analysis/rewrite46_elf_static_imports/REPORT.md>)、[R49](</D:/360行车记录仪/analysis/rewrite49_file_access_static/REPORT.md>)、[R118 更新](</D:/360行车记录仪/analysis/par118_update/REPORT.md>)。原片 48,369,664 B，SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24c4c5c677268dad`；不执行/仿真/装载原片指令，不访问设备或卡，未改旧报告。

[静态核对脚本](</D:/360行车记录仪/analysis/goal_r3_import_recheck/verify_plt.py>)只在主机解析原片字节并做整数运算。最终主线程用指定 Python `-X utf8 -B` 实跑，自然退出 **0**；保存[一次性运行输出](</D:/360行车记录仪/analysis/goal_r3_import_recheck/plt_stdout.txt>)、[原字节与算例 JSON](</D:/360行车记录仪/analysis/goal_r3_import_recheck/plt_evidence.json>)。该脚本是有限核对草稿，不是链接器、ARM 解释器或完整 ELF 校验。

**已证：**五块头与 CRC 的覆盖域是 `q+8..q+48+n`，先取按位取反的 zlib CRC32 再与 `q+4` 比；拼接 16,672 B ELF 的 SHA-256 是 `f9dc954fb0fa4c1ee872efecde52e97ef88ebb7e3eebfadc2b38cf08e494a94c`。表里确有 `fopen`（RVA `0x13b70`）、`read`（`0x13b74`）、`getenv`（`0x13b88`）的静态导入名，`.rel.plt` 文件 `0x624` 长 200 B。名来自原片动态符号记录；未启动动态链接器，也未解析库实体。

**要修正：**[R49](</D:/360行车记录仪/analysis/rewrite49_file_access_static/REPORT.md>) 和后续沿用的 `0x7f0 → getenv`、`0x7fc → atoi` 不能作为已核调用关系。按节表里真实符号项，`getenv` 的 relocation 在 **`0x13b88`**，`puts` 在 `0x13b8c`；这是静态记录，不是运行时取得的环境值。桩尾 `LDR` 的后索引算术和重定位槽必须分开核。按节表假定代码基准为 `0x8000`、文件内坐标计算，`0x7f0` 附近的 `ADD ip,pc`、`ADD ip,ip,#0xb000` 和 `LDR pc,[ip,#0x3b8]!` 首次读到 `ip+0xee0`；在这个假定基址下再加 `0x8000` 才得 `0xc6d8`。若 LDR 写回后再以 `ip` 取，对应 `0xd5b8`；这两个算例均不匹配该假定下的 GOT 槽。不能把该算例当作独立证明了代码入口、运行时映射或链接失败。以下四个原报告所举入口的数例保留在 JSON，便于下一份报告纠正或继续追装载基准：

| 文件内入口 | LDR 立即数 | 首次算例 | 后索引写回算例 |
|---|---:|---:|---:|
| `0x754` | `0x420` | `0xc7dc` | `0xd85c` |
| `0x760` | `0x418` | `0xc7c8` | `0xd828` |
| `0x7f0` | `0x3b8` | `0xc6d8` | `0xd5b8` |
| `0x7fc` | `0x3b0` | `0xc6c4` | `0xd584` |

这里仅是给定节表的文件内地址算例，不代表运行时地址或已证绑定失败；实际加载基址、GOT 初/末态和符号解析仍未验。原指令的窗口扫描有 25 个连续 12 B 模板，另含头/解析器；本次脚本直接按出现位置计，不复写作为入口，也不以旧表头当作调用目标。`0x9ac..0xb5c`、`0xb5c..0xcc0` 的真实直接 BL 仅指向该范围内桩，仍没有据此确认实际 `fopen`、`getenv` 返回值、打开路径、TF 来源、写卡或升级成功。之前把静态名和调用入口连成文件流程的说法不成立；新整理并未生成任何映像或整机运行契约。
