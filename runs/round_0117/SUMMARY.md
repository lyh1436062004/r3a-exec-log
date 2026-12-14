# A2 所在阶段的文献名称

**检索后处理（Post-Retrieval Processing）** 是文献明确列出的阶段名。对 A2，可以把范围限定为上游检索器已经返回候选记忆，回答模型尚未开始生成答案。**检索后使用资格控制（post-retrieval eligibility control）** 是已有论文用来描述其中一项决策的术语。

## 直接出处

| 原文术语 | 论文中的具体含义 | 所在位置 |
| --- | --- | --- |
| Post-Retrieval Processing | 作为记忆检索流程的第四阶段，将初始检索结果整理成供推理使用的上下文，覆盖重排、过滤、聚合和压缩。 | Hu 等，[Memory in the Age of AI Agents，图 10 与 §5.3.4](https://arxiv.org/html/2512.13564v2#S5.SS3.SSS4) |
| Post-retrieval eligibility control | 对检索器返回的候选记忆，依据当前问题判断每条能否进入工作上下文。CALM 第三阶段名为 Query-Conditioned Memory Gating，式 (6) 给出二值决策，式 (7) 给出准入集合。前两阶段还负责记忆适配和生命周期管理。 | Li 等，CALM 预印本，[§2.2–2.3](https://arxiv.org/html/2610.38573v1#S2.SS2) 和 [§3.3](https://arxiv.org/html/2610.38573v1#S3.SS3) |
| Context-side admission | 决定已召回的信息中哪些进入工作上下文。研究还区分准入与呈现，后者指已选内容怎样组织和表述。 | Liu 与 Ding，[What to Admit and How to Present，§2.2、图 1 及 §3.1–3.3](https://arxiv.org/html/2610.11188v1#S2.SS2) |
| Post-retrieval calibration | 判断已召回的记忆能支持哪些结论、可影响回答的哪些部分。§3.2 为每条记忆生成使用指令，§3.3 才用记忆和指令作答。 | Ning 等，MemAdapter 预印本，[§1](https://arxiv.org/html/2610.05162v2#S1) 和 [§3.2–3.3](https://arxiv.org/html/2610.05162v2#S3.SS2) |

## 与 A2 的对应

沿用综述的阶段名，A2 可以表述为“在检索后处理阶段，A2 依据当前问题判断候选记忆能否进入回答上下文，以及获准使用的记忆能支持或反驳哪些主张”。这是结合本项目实现的表述。R3a 的具体问题是，已经取回的记忆能否作为反证，纠正问题中的错误前提。

例如，记忆显示用户取消了去上海的行程。提问是“我在上海住的哪家酒店？”如果该记忆明确对应提问中的那趟行程，就可以据此质疑成行前提。仅凭取消记录无法推出酒店名称。

## 其他相近表述

- MemGov 把检查单条记忆资格和多条记忆相容性的模块称作治理层（governance layer）。图 2 画出了从候选证据到治理层、上下文组装和生成的顺序。[Christou 等，AACL-IJCNLP 2026，图 2](https://aclanthology.org/2026.aacl-long.246.pdf#page=5)
- CoMMA 使用读时控制（read-time control），在回答当前问题时处理已召回主张之间的冲突，并选择直接回答、附条件回答、澄清或拒答。[Wang 等，AACL-IJCNLP 2026，§1](https://aclanthology.org/2026.aacl-long.88.pdf#page=2)
- Reddy 与 Challaram 使用检索后组装（post-retrieval assembly），将候选证据识别与策略执行分开。其式 (1) 的策略执行可直接产生答案，研究的具体策略按显式版本号选取最新值。[Reliable Post-Retrieval Assembly for Agent Memory，§3](https://arxiv.org/html/2606.01435v2#S3)
