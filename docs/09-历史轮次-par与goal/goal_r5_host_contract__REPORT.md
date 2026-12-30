# 第 5 轮：算法网关主机契约审计（未通过验收）

**结论：主机小测试不是绿色，不能作为 R4 修复后的验收。** 旧套件的 18 个方法未改；新独立探针实际输出为 **20 个方法、5 个 FAIL、8 个 ERROR，原生退出 1**（计数含带参数子测，不应当作方法数）；不应按通过子测数量将部分失败方法并入已验收。这里如实保留两次不同错误版本的小测试输出，最终结果不覆盖较早版本。没有实际执行原片、固件、设备、真实相机、Google SDK、JPEG 或持久存储；旧内存“已存”不等于文件落盘。

## 实际复跑（Python 3.12.14，`-X utf8 -B`及禁用字节码）

从工作区根目录执行仓库的 R1/R4 主机 Python 模块，不调用 ARM/固件或设备程序。`PYTHONUTF8=1`；此 PowerShell 捕获的 stderr 为 UTF-16LE。保存的 stderr 是实际原生输出，最初仅从脚本读诊断，后期才在内存转码读出；未改保存的输出或结果码。所有新文件仅在本目录。

| 运行 | 实际结果 | 证据 |
|---|---|---|
| 旧 R4 测试未改，直接加载并运行 | 原测试文件正常产出 **18 方法 / 11 方法 ok / 7 方法含 12 个失败子测 / 0 ERROR**。审计脚本自身汇总流程曾出现 0 个测试和退出 0，**不是有效通过**；脚本修复后仍读到无效摘要，未据此验收。保留该失败的审计工具证据，正文依据[旧最终日志](</D:/360行车记录仪/analysis/goal_r4_algorithm_repair/unittest_final.log>)与实际 traceback／AST。未将它标成绿色。 | [审计 stdout: 未绑定测试类](</D:/360行车记录仪/analysis/goal_r5_host_contract/audit.stdout.txt>)、[审计退出](</D:/360行车记录仪/analysis/goal_r5_host_contract/audit.exit.txt>) |
| 新 `invariants.py` 最终 | `Ran 20 tests … FAILED (failures=5, errors=8)`；[原生 stderr](</D:/360行车记录仪/analysis/goal_r5_host_contract/invariants.stderr.txt>)，[真实退出 1](</D:/360行车记录仪/analysis/goal_r5_host_contract/invariants.exit.txt>)。后期将日志按 UTF-16 读取摘要，未改 stderr。通过的子测不代表不变量完整验证；对 `WRONG` 测试的通过指观察到过宽契约有缺陷，也不等于实现正确。 |
| 较早独立探针/导入尝试 | 有 `setUp` 未绑定 Fixture 的 ERROR、一次模块顶层 `Owner` 尚未定义等；都保留或如实记录为**审计脚本问题**，未用它们评价被测库。试验旧测试变体的脚本、未执行计划与“新测全绿”推测都未采用，已从目录移除；[原记录](</D:/360行车记录仪/analysis/goal_r5_host_contract/RECORD.md>)旧结果与推测**作废**。 | 最终失败仍有测试夹具及部分独立断言问题，见下文；旧 `unittest_final.log` 原样保留。 |

## 旧 18 个方法的逐项对照

来源：[旧测试](</D:/360行车记录仪/analysis/goal_r4_algorithm_repair/test_algorithm_gateway.py>)、[旧最终日志](</D:/360行车记录仪/analysis/goal_r4_algorithm_repair/unittest_final.log>)、[网关与 R1 状态机](</D:/360行车记录仪/analysis/goal_r4_algorithm_repair/host_algorithm_gateway.py>)。下列失败号来自该最终日志；新探针的失败不作替代。标记 **F**＝夹具/测试假定不匹配，**E**＝契约扩大，**I**＝与实现/源码直接有关的断言差异，**P**＝部分断言通过。单方法内子测是独立报项，后续断言因前项失败而未运行，不宣称无缺陷。

| 方法与旧结果 | 原始失败位置/来源；是否仍失败 |
|---|---|
| RegistrationAndDispatch.test_substitutable_plugins_share_only_narrow_interface — 红 | 79：泛用 `Hook` 提交原输入而非选中变换；是 **F**。不能把旧方法算作两个插件都通过；普通参考插件另有函数级通过。**仍红**。 |
| RegistrationAndDispatch.test_exact_name_replacement_without_changing_previous_result — 红 | 98：期望 `Refusal`，但 `apply` 后已消费租约，`register` 要的是无活动租约；是 **E**。R4 自己的静态接口定义允许空闲登记，未证明存在漏检。**仍按旧断言红**。 |
| RegistrationAndDispatch.test_exact_unregistered_and_whitespace_names_never_alias — 绿 | 查表只接受同名记录；无回退或去空白改名。 |
| RegistrationAndDispatch.test_two_real_plugins_with_replacement_cleanup — 绿 | 两普通变换对照各自参考函数，历史输出保持内存副本；不等于实物相机的处理路径。 |
| CandidateAndEpochOwnership.test_duplicate_active_and_cancelled_leases_never_execute — 红 | 160：把 2×2=12 字节当非法，实际会话匹配的是 24 字节 2×4；是 **E**。独立新反例也表明同长度错误尺寸可以接受，见后文。**仍红**。 |
| CandidateAndEpochOwnership.test_single_launch_fresh_copy_and_original_buffer_unchanged — 绿 | 旧租约不能直接重放；新租约输出与源缓冲区独立，无外部回调重入。 |
| CandidateAndEpochOwnership.test_new_request_epoch_and_retraction_are_not_eligible_again — 绿 | 四种变化下无调用及新发布；每次都是新建内存宿主。部分旧状态机已先拒绝，不能把所有拒绝效应都归于网关。 |
| CandidateAndEpochOwnership.test_raw_session_or_copy_or_other_host_rejected — 绿 | 无合法租约或改过副本不触发成功结果；其他 host 虽共享 driver 也不使当下租约成立。 |
| CandidateAndEpochOwnership.test_old_photos_model_keeps_readable_saved_state_on_epoch — 绿 | 旧模型内存照片可继续 `view`，新 host 可处理独立新输入；非真正跨进程文件恢复。 |
| IsolationAndNegativePaths.test_failure_classes_return_without_result_or_retry — 绿 | 不提交与提交后异常均无输出且只一次运行；异常前已提交的值留在内部，不走成功返回，不再重跑。 |
| IsolationAndNegativePaths.test_returning_bytes_or_wrong_output_type_leaves_no_result — 红 | 319：对 24 字节已绑定样本期待 4×2 格式被拒；字节数匹配，是 **E**。错误尺寸不是事实。前面的直接 return/bytearray 断言在未绑定或正确格式场景没有抓到失败；整套依然红。 |
| IsolationAndNegativePaths.test_input_mutation_and_cooperative_poll_staleness_are_guarded — 红（6 子测） | 367 ×3 与 382 ×3 期望 poll 后才变化会立刻异常/第二 poll 返回 False，却得到提交前快照或只返 True；是 **E**/**I** 的协作语义分歧。源码 224–248、276–303 可见边界检查，不证明正在运行的算法线程立即被抢占。368 的同值子测并不在最终日志这 6 个失败里，勿按较早试跑改写。**仍红**。 |
| IsolationAndNegativePaths.test_poll_exhaustion_is_not_asynchronous_cancellation — 红 | 407：夹具期待两次 poll，而 `submit` 成功封槽或首 poll 后释放无立即二次 poll。属于测试与协作协议冲突，非真实异步取消证据。**仍红**。 |
| IsolationAndNegativePaths.test_rejected_submit_or_closed_slots_cannot_publish — 红 | 426：无提交返回 None，输出检查先拒绝，原因并非“polled budget exhausted”。第一项是夹具归因错误，但随后重入提交的子测尚未执行；**未完整验收**，旧方法仍红。 |
| IsolationAndNegativePaths.test_no_real_time_deadline_only_poll_counter — 绿 | 内部 `_poll_budget=0` 绕过构造器，不 poll 仍可提交；表示自报轮询数的适配器边界，不表示允许该构造参数或证明真实超时。 |
| IsolationAndNegativePaths.test_host_changed_before_bind_or_cancel_has_no_effect — 绿 | 旧 epoch 变动后 `cancel` / `store` 拒绝新宿主绑定；保留旧模型原字节可读的证据与再发布不是同一命题。 |
| PixelTransforms.test_invalid_pixel_input_is_rejected_by_reference — 绿 | 普通 RGB 函数拒绝可变输入、错误长度及非法格式；不是完整图像合法性验证。 |
| PixelTransforms.test_two_distinct_reference_outputs_and_adjust_saturation — 绿 | 两个独立变换在有符号加量饱和与亮度小算例有不同结果；不是编解码或颜色质量。 |

## 源码已核的缺陷边界、新探针实际覆到与未经证的部分

1. **已由旧源码核实，未经新反例完成也可复核**：[bind 121–128、apply 199–201、结果 288–303](</D:/360行车记录仪/analysis/goal_r4_algorithm_repair/host_algorithm_gateway.py#L121-L128>) 只证明 `SampleFormat` 类型、字节长度、预算，并保留声明形状。`SampleFormat(4,2)` 与 `SampleFormat(2,4)` 同为 24 字节且该值类不是正典输入；给定 24 字节，适配器接受候选后返回声明维度，不能凭字节长度辨别物理来源或真实帧型。旧 160/319 的拒绝断言因此不能作为已修好。
2. **已由源码和旧正常方法支持**：成功后的旧租约重放、替换插件空闲登记、失败输出未产生返回、正常输入保留为 `bytes`/独立会话对象及内存照片不变；[R4 L79 成功样本路径](</D:/360行车记录仪/analysis/goal_r4_algorithm_repair/host_algorithm_gateway.py#L286-L303>) 与旧日志相应绿色方法提供局部证据。部分新探针用标准 `unittest` 通过它们，不代表所有边界或所有子测已通。
3. **协作过时与回调的已证限制**：源码见 [网关 L215–319](</D:/360行车记录仪/analysis/goal_r4_algorithm_repair/host_algorithm_gateway.py#L215-L319>)。`poll()` 可以同步返回 True 并安排检查点；首个成功 `submit()` 封槽。异常代码路径只有有限边界检查，不是抢占或真实取消。旧断言期待“下一检查点 False”便不能断言本轮 `apply` 会抛异常；这只校正语义，仍保留旧 367/382 失败。
4. **最终新探针及反例的覆盖限制**：最终并存的是 5 个子测 FAIL、8 个 ERROR（例如夹具重建后又取旧的 `gateway`、`shape`、绑定前变更使后取租约拿到新请求）；输出中的通过子测是有限证据而非方法验收。保存的原始失败文件分别含 `INV` 与 `WRONG` 名字；后者通过时验的是待审代码的错误行为。**未将失败件或针对错误契约的通过件算成实现正确**。最终探针里的 `self.gateway`、`self.shape` 等名称及有重复赋值/不完整步骤还应在后续独立工作清理；本轮收到停测请求后停止改写，不声称旧试验已证明这些新失败只由夹具引起。初版 `owner/release` 等辅助程序名与流程也没有被当作有效证据。
5. **未验范围**：真实相机／SDK／ISP、真实像素、任意算法质量或平台性能、跨线程或进程内存隔离、超时中止、取消安全点外的等待、断电/文件/真实 JPEG、兼容原固件、可刷写/恢复。小模型中 `stable={}`、`STORE`、`host.view` 都只在纯主机内存内，不能把它当设备侧的已存文件。本次没有进行设备操作或原片执行，也未把独立模型结果当作实际相机结论。

## 共享任务和闭合状态

Timeline `tree=4d9550d543b57650; tasks=t-camera`；共享 `task-28` owner `par121-host`。交付为本次有限审计/反例、单列真实退出、逐项来源与未闭清单。目标只覆盖此主机审计；原失败记录保留，R1/R4 原文件没有写入。**可复核结论是未通过和有明确边界的局部证据，不是旧测试或全部主机契约通过。**
