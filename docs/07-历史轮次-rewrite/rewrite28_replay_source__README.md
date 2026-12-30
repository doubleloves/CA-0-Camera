# R28 replay source probe

tree: `tree-22686783e2164a4f/fs-contract`（仅按最新委派消息记录，未修改 PLAN）。

## 结论

**未找到 `ubifs_replay_journal`、`ubifs_read_head`、`replay_bud` 或 `replay_log_leb` 的正文。不要把本目录探针作为日志恢复正文或推导依据。**我未定位可验证包含这些实现的标准 Linux 源码；这是本次短查的缺口，不等于证明这些函数在任何版本都不存在。未在本次任务取得独立 A7LS 全固件标签/变体证据。

## 已实测

以下两份响应均为有效 UTF-8 源码而非错误页。解析以源文件字节为据，未执行源码、编译、链接、安装软件或操作设备/固件。旧文件未改动，写入仅限本目录。

| 官方 URL | 实测大小 | SHA-256 | 与已有源的关系 | 指定函数实测 |
|---|---:|---|---|---|
| https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/plain/fs/ubifs/log.c?h=v2.6.38 | 20,825 B | `e0d95b5c00c02ff2b8c4ba8d975490c976f10971c13ca95d3af3dfe1b8f89f72` | 与 `../rewrite28_logread/log.c` 的 SHA-256 相同；保留为 `probe_log_kernel.txt`，不主张另一份实现 | `ubifs_scan_leb` 仅 [1 处类型引用](probe_log_kernel.txt#L685)；没有上述四个重放命名的完整词匹配 |
| https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/plain/fs/ubifs/journal.c?h=v2.6.38 | 42,766 B | `e16411b99775b7bd6797d92cf824289eb6c61b1bcddaa2025b9783c9c205903fd` | 与 `../rewrite21_ubi/refs/fs__ubifs__journal.c` 的 SHA-256 相同；保留为 `probe_journal_kernel.txt`，未改既有文件 | 指定四个命名以及 `ubifs_scan_leb`、`ubifs_recover_leb`、`ubifs_lpt_start_commit` 均为零匹配 |

这两份文件头及 HTTP 200 头分别保存在 `probe_log_kernel_headers.txt`、`probe_journal_kernel_headers.txt`，不是提交签名证明；R21 既有元数据指向版本 tag 解析的提交 `521cb40b0c44418a4fd36dc633f575813d59a43d`。本次从官方 `git.kernel.org` 的 `plain` 接口按 `v2.6.38` 文件路径取得，没有取得独立提交签名/对象 ID。

## 已知边界

- **命名/版本限定**：只核实上述官方 tag 的两份文件及 R21 本地源码集中若干 `*.c` 的精确标识符和调用。未确认另一个官方版本、驱动实现或厂商源码含所需函数；函数可能改名、内联、由不同辅助函数实现，不能从命名缺失推出日志不需要恢复。
- **局部旁证（不是正文字典）**：R21 [super.c:1289](../../analysis/rewrite21_ubi/refs/fs__ubifs__super.c#L1289) 有 `ubifs_replay_journal(c)` 调用；[recovery.c:780](../../analysis/rewrite21_ubi/refs/fs__ubifs__recovery.c#L780) 为 `ubifs_recover_log_leb` 的声明；[master.c:38](../../analysis/rewrite21_ubi/refs/fs__ubifs__master.c#L38) 有扫描上下文类型。未取得调用目标/读取器的完整函数体或等价实现，不能缝接其余函数改写，也不能以 `ubifs_recover_log_leb` 代替 `replay_log_leb` 作为命名证据。
- **路径/位置边界**：`log.c` / `journal.c` 的名称未定位出实现，不改用另一函数段落或错误响应；四函数未定位，不推定行号或签名。仅对两份成功响应做了精确符号扫描和哈希，未做全套链接、语义或行为验证。
- **请求失败（保留，非源码）**：GitHub `raw.githubusercontent.com` 本次返回 HTTP 429，保存到 `probe_refs_v2.6.38_journal.txt`（313 B，限流声明）；GitHub contents API 返回 HTTP 403（`X-RateLimit-Remaining: 0`），保存到 `probe_refs_v2.6.38_tree.json`（279 B），无法据此得到目录或“文件不存在”的结论。初次 `git.kernel.org` 的 `journal.c` 请求超时（curl 28，8 s），后续重试成功，留存 `probe_journal_kernel_headers.txt` 与源码。WSL `--list --verbosity verbose` 返回输出编码/参数错误且未取得可用于 git 的发行版；本机 PATH 无可用的 `git`，没有从该检查推论源码缺失。没触发大规模搜索/仓库下载。
- **后续最小入口**：读官方 `fs/ubifs/Makefile` 或同 tag 的 `recovery.c`、`super.c`，再确证实际提供 `ubifs_replay_journal` 的编译单元；若它们也无实现，明确停止于未闭合边界，或由有本地源码访问权的线程查实测固件版本。

## 请求留存提示

成功取回的官方响应已存为以上两份 `*.txt`。自建探针 HTTP 头和两份 GitHub 限流响应不是官方源码证据；初次 `probe_journal_kernel_headers.txt` 已被成功重试的响应头覆盖。`probe_journal_codeload_headers.txt`、`probe_journal_codeload.bin` 未产生（成功请求跳过了回退）。
