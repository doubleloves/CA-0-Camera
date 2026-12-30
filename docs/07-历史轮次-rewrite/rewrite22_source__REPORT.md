# R22／J501 A7LS：UBIFS dent 的官方同版兼容核实

树 `tree-22686783e2164a4f / platform-contract`；本轮源级工作命名 `r22-source`（未声称独立的共享任务 ID）。**只读**既有官方源码与元数据，只写 [rewrite22_source](<./REPORT.md>)。未见本次写入目标固件或设备；所有结论均为静态，不执行原片、固件、源码或测试，不生成或挂载镜像。原片 SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24c4c5c677268dad` 沿用已核实标识；本轮不靠重扫原片、CRC 试算、未知旧布局猜测或历史别产品来补证据。

## 1｜优先验证：官方 `v2.6.38.8` 的 dent 布局是什么

**取得同版官方源码文件的强证据。** 本轮在 [Greg Kroah-Hartman 的 stable 仓库](https://github.com/gregkh/linux)对 [v2.6.38.8 tag ref](https://api.github.com/repos/gregkh/linux/git/refs/tags/v2.6.38.8)取得 annotated tag `dd822dd405e5528f2f7bbefa1846a364a6a10002`。其 [tag 对象](https://api.github.com/repos/gregkh/linux/git/tags/dd822dd405e5528f2f7bbefa1846a364a6a10002)的 tagger 是 Greg Kroah-Hartman、说明为 `This is the 2.6.38.8 stable release`，解引用到 commit [`4b7a6d2528bfb625cc359d89ac16439b0ec744ea`](https://github.com/gregkh/linux/commit/4b7a6d2528bfb625cc359d89ac16439b0ec744ea)。该 commit 的 [API 记录](https://api.github.com/repos/gregkh/linux/commits/4b7a6d2528bfb625cc359d89ac16439b0ec744ea)标题是 `Linux 2.6.38.8`。随后对该 **确切 commit** 请求 [fs/ubifs/ubifs-media.h](https://api.github.com/repos/gregkh/linux/contents/fs/ubifs/ubifs-media.h?ref=4b7a6d2528bfb625cc359d89ac16439b0ec744ea)，返回：

- Git blob **`191ca7863fe7a94bcca45ab2b2ba2ab6dae74e7b`**，字节数 **23380**。
- 同值、同大小亦由 r21 的官方 mainline [v2.6.38 头元数据](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h.meta.json)及本轮 mainline v2.6.38 文件 API 返回。由此能核对 **指定源文件** 是同一 blob，而非只凭发行号或文件大小推定。未声称已对本地保存的文件重算 Git blob SHA；Git blob ID 不是文件内容的裸 SHA-256。
- GitHub API 对 tag body 的 `verification.verified=false` 保留记录，未独立验签。这属于服务验签结果，不等同于没有 Greg 的发行对象。不是一处主机缓存的猜测，也不是仅凭仓库名认定厂商版本。

**精确字段。** 取自 r21 已保存的 [v2.6.38 官方头文件](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L515-L537)，所指 blob 与上面的 stable 同版文件 ID 一致；这里的成员偏置按声明顺序和 packed 布局算术，不是对固件使用含主机器指针的 `struct`。`ubifs_ch` 见[同头:429–437](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L429-L437)。

| 节点相对 p 的偏移 | 成员 | 大小与依据 |
|---|---|---:|
| `+0` | 公共头 `ch`（magic / crc / sqnum / len / node_type / group_type / padding） | 24 B |
| `+24` | `key` | 16 B（`UBIFS_MAX_KEY_LEN`） |
| `+40` | `inum`，目标 inode | 8 B |
| `+48` | `padding1` | 1 B |
| `+49` | `type`，目标 inode 的类型 | 1 B |
| `+50` | `nlen`，`__le16` 名称长度，不是 `len` 总长 | 2 B |
| `+52` | `padding2[4]` | 4 B |
| `+56` | `name[]`，以 NUL 结尾 | `nlen+1`；**不是另一个已核旧版字段** |
| — | 固定前缀 `ubifs_dent_node` | **56 B**；`ubifs_media.h` 的 `packed` 和 `UBIFS_DENT_NODE_SZ` 定义共证，见该文件 [280](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L280)、[528–537](../rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L528-L537) |

**相应读写链不止表格。** r21 所存的 v2.6.38 [journal.c:556、573、590–597](../rewrite21_ubi/refs/fs__ubifs__journal.c#L556-L597)以 `UBIFS_DENT_NODE_SZ + nm->len + 1` 构 dent，按成员写 key/inum/type/nlen，再写名称到 `dent->name`，清零 padding，交 `ubifs_prep_grp_node(..., dlen, 0)`；[io.c:239–258](../rewrite21_ubi/refs/fs__ubifs__io.c#L239-L258) 取调用者 `len` 写通用 `ch->len`，以逻辑长度定 CRC，再按参数另加对齐填充；[journal.c:262–264](../rewrite21_ubi/refs/fs__ubifs__journal.c#L262-L264) 的写节点封装显式 `pad=0`，随后写该节点的 **逻辑 `len`**。因此无需通过假想“兼容头”或改 padded 字节来让标准字段成立；不把上述固定前缀当任意长字段或试配所有原厂 dent。

**这是版本范围证据，不是“旧格式”证据。** 官方 stable 在 [v2.6.38..v2.6.38.8 的 API compare](https://api.github.com/repos/gregkh/linux/compare/v2.6.38...v2.6.38.8)报告前移 636 个提交，返回的前 300 个文件条目未见 `fs/ubifs`；**[NO MATCH IN TRUNCATED LIST，不是全量 diff 证明]**。较直接的定点核对是两版 `ubifs-media.h` 的稳定 blob 同号，与本次针对同版文件的历史查询相容。因此，目前有直接证据的是 **官方 v2.6.38.8 的所核结构与公开 v2.6.38/v3.0 边界**，尚无同版旧布局证据。

## 2｜上游 2.6.38 → 3.x：只给取得差异的边界

| 所问版本 | 对 `fs/ubifs/ubifs-media.h` 的实际观察 | 差异的范围与不能据此推出的内容 |
|---|---|---|
| mainline v2.6.38、v3.0、v3.1、v3.2、v3.3；stable v2.6.38.1、v2.6.38.8 | 同一个路径的 [mainline v3.0 history](https://api.github.com/repos/torvalds/linux/commits?path=fs/ubifs/ubifs-media.h&per_page=100&sha=v3.0) 和 [stable history](https://api.github.com/repos/gregkh/linux/commits?path=fs/ubifs/ubifs-media.h&per_page=100&sha=v2.6.38.8) 查询均取得 7 条旧提交，最早是 2008-07-14 引入 UBIFS 的 [`1e51764`](https://github.com/torvalds/linux/commit/1e51764a3c2ac05a23a22b2a95ddee4d9bffb16d)。该提交 API 返回 `fs/ubifs/ubifs-media.h` 为 **added 745 行**。mainline v3.0/v3.1/v3.2/v3.3 查询另见 `cc64f774…`（`use __packed`）和 `9f58d350…`（superblock 标志），在这两个 sha 下仅标题可证；未取得固定 patch，未推断具体行变。 | 仅证明查到的官方仓、这一路径与对应 ref 的提交清单，**不证**全树/所有 UBIFS 文件逐字未变，不能把提交标题当 diff，也不能从标题推测 dent 历史。 |
| mainline v3.0 | [contents 文件查询](https://api.github.com/repos/torvalds/linux/contents/fs/ubifs/ubifs-media.h?ref=v3.0)返回 **`e24380cf46ed4b0506dcc2f2e9258f04e4367a28`，23266 B**。其与已确认的 2.6.38.8 blob **不同**。 | **有变更**，但此轮未保留转换后整头或固定小 patch，不能声称哪一行、是否 `ubifs_dent_node` 本身以及存在任何旧布局。不是仅因“现代样件不匹配”便猜测它来自另一版。 |
| Ubuntu/Launchpad 或上游后续发行 tar.gz | 未拿到可配对固定版本的官方 tar.gz 或 vendor patch；本次未在 Launchpad 核实到同版归档。 | 不将未查到的旧格式定性为不存在；同样，不把 Ubuntu 的通用旧内核补丁包当作 J501 厂版源码。 |

**来源可追的小留档。** 外部小文件没有伪装成完整内核或实际 diff，而是 [verified-git-blobs.json](<refs/verified-git-blobs.json>)；其中分列 tag/ref/commit 查询、已核 blob、仅查询出现的 commit 列表与失败尝试。原始固定 v2.6.38 材料留存在 r21 链接，不另下载一百多 MB。`kernel.org` 的 `v2.6/incr/patch-2.6.38.8-2.6.38.9.xz` 在 `cdn` 与 `www` 均返回 HTTP 404；该次只验证此具体 URL，不推断整个归档不存在或下载它。部分 GitHub raw/patch 端点本轮 403 或超时，未重试到取得小 patch，未运行服务器或安装任何软件。较早临时保存的 [fetch_log](<refs/fetch_log.json>) 空清单只代表当时日志写入失败，不作资料依据。有效的静态证据在 `verified-git-blobs.json`、r21 原件与相应固定 URL。

## 3｜对原厂 dent 与可恢复性如何定界

1. **已排除“凭历史别产品可以直接套用”的推理。** 可追溯的同版稳定头及其成员链提供固定标准：dent 前缀 56 B 及字段排布见上。现源若以另一套主文本字段代表 J501 的 dent，需要目标侧证据（例如明确版本的厂方头、实际读写指令或符号级契约）。本轮没有证实任何可供它的官方旧结构。改读法只为适配来源未明样件不算版本结论。
2. **无具体旧结构，不等于宣称厂版一定干净。** 未对给定原片的非标准 dent 样本重新抽取/验算，不据他人描述推断其字节、是否可用于恢复，亦不称其为已确认损坏。若以后从原片核得具体差异，应绑定原始文件名、节点偏移、通用 `ch`、同一版本的读写路径；本轮不写候选布局、偏移或值。r21 的 SB/索引边界在此轮未被新证据抹去，也未获得实际挂载或恢复的许可。
3. **可写进重建契约的是有证据的标准，不是未定位的兼容分支。** 待恢复部分可按稳定 2.6.38.8 的 56 B dent 前缀/实际 `nlen`/NUL 结尾/CRC 域来做静静态检查或设计；只有在明确的目标源/调用链契约下才能署名或定为该固件行为。当前未证明“应该加哪一条旧版兼容路径”、其数值范围、是否出厂/是否重建、是否需要保留某一旧字节区。不得用自填 padding、截断节点或过度宽化的长度/名称/crc 规则静默接受不匹配。**最终边界：官方同版 dent 布局已定位；未定位与它不同的原厂旧 dent 布局，也无资格认定任意差异的成因。**

本分支资料止于静态可追溯证据，未做任何刷写、运行、修复、恢复或后续验证；把源级边界交回 `lead`。
