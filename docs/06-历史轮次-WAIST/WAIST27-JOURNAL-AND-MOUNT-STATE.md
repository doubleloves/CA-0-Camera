# 第二十七轮：持久标志、日志区与挂载所需状态

仅静态读取[原片](<D:/360行车记录仪/analysis/j501_parts/A7LS-Firmware.bin>)和已保存的公开Linux v2.6.38资料。未运行、仿真或挂载固件，未写回、通知设备或生成新镜像。原片SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24c4c5c677268dad`。

## 1｜主节点的位和标准恢复路径

原片四枚512 B主节点形态记录均把 `flags` 写成2。[标准媒体头](<D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L384-L414>)将1定义为DIRTY、2定义为NO_ORPHS、4定义为RCVRY。2不是DIRTY；记录里的`cmt_no=0`也不能单独证明挂载完成。 [标准挂载代码](<D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__super.c#L1256-L1300>)会先读并检查主节点，再把DIRTY转换为内存中的`need_recovery`。某些非只读分支会写DIRTY或调用恢复辅助函数，之后仍进入LPT、索引大小、日志重放与读取根inode的流程；这不是把位值或内存标志当成写入许可。[UBI的 writers/readers/exclusive](<D:/360行车记录仪/analysis/rewrite26_indexfix/REPORT.md>)属于卷打开时的运行时状态，与盘内的文件系统标志不能混为一谈。**本轮未确认原片是否执行过恢复、是否曾经挂载、是否以只读方式启动。** 即使某块保存的旧标志无DIRTY，其恢复决策仍依赖真实提交、源码版本、读路径和盘上事务状态；不能凭一个位保证根索引存在或重放可成功。

## 2｜固定日志区内的可复算结构

[日志源码范围复核](<D:/360行车记录仪/analysis/rewrite27_journal/REPORT.md>)区分了日志**写入**与已取得的Linux源码资料：保存的 `journal.c` 是完整的写入、事务及预留代码，但未包含重放函数正文，不能据此声称本轮已验证 `read_head`、重放bud或日志错误处理。本文件仅以[标准CS/节点格式](<D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L110-L121>)和[SC/padding结构](<D:/360行车记录仪/analysis/rewrite21_ubi/refs/fs__ubifs__ubifs-media.h#L562-L605>)核对固定字节。

- A组已在[标准SB字段](<D:/360行车记录仪/analysis/WAIST23-UBI-IDENTITY-AND-VOLUMES.md>)声明的日志区从逻辑LEB3起，共5块；四枚主记录里的`log_lnum`均为3。B组声明日志区LEB3..6共4块，其主记录同样写3。相应起始的卷块可定位到原片 `0x1701100`、`0x2ce1100`；这仍是直址观察，不是UBI已附着或在线读根的证明。
- 上述位置的头字段给出type10、length32 B、group0、CRC有效；头后8 B的commit number为0，A记录头`sqnum=9010`，B为7，与其组主节点记录号分别不同。两处后续是独立的有效28 B type5 padding，字段声明pad_len1988，正好覆盖 `0x800+32+28+1988=4096 B` 起点到该LEB末端；两枚日志数据起点的后2048 B和余下空间均为FF。**可确认这些校验和数据形状，不能因为CS与其他头号不同就直接判提交事务坏，也不能把存在CS当成日志已经回放成功。**

[日志区整理](<D:/360行车记录仪/analysis/rewrite27_journal/REPORT.md>)的辅助探针遗漏原片起点、使用另一套坐标，因而其早期的日志/GC字节命中不能用于本报告；主线程改用 `0x1660900+LEB×0x20000+0x800` 直接读取该处及其紧邻节点，保留的是这条独立核查结果。尚无实际重放读头代码、完整有效提交或已验收的日志序列，不把FF当作缺少应写字节、或把日志中的空间账直接与主记录账相减。主节点几何的[第二十六轮核对](<D:/360行车记录仪/analysis/WAIST26-MASTER-CONSISTENCY-LIMITS.md>)仍保留；把更多已验形状拼起来不等于重建了可挂载的提交。

## 3｜本轮交付的条件与未闭项

当前可确认的是持久位、部分固定日志结构和真实校验关系，而不是有效根、最后一次成功提交或原厂挂载历程。实际事务要能重放、受影响节点要能校验及索引，仍须结合标准reader、有效的UBI/LEB映射与完整性数据；本轮没有把主机推导代替这些条件，也没有启动相机框架或算法接入。没有可刷写全套固件交付，仍保持原片只读、未接设备。
