# 智能体记忆选读 · 2026 年 12 月 8 日

想了解领域版图，先读 Tang 等的综述。围绕 A2 选基准，先读 Huang 等的表 4，再读 MemGov。如果关注智能体如何从做过的任务中学习经验，则先读 Luo 等的综述。下列日期采用会议论文集刊期或 arXiv 标明的版本日期。

## 四篇综述

| 论文 | 推荐理由与阅读重点 |
|---|---|
| Huang 等，*A Survey of Agent Memory in the Second Half: Towards Self-Evolving and Long-Horizon Agents*，TMLR 2026，arXiv 第四版 8 月更新 | 第 7.2.1 节表 4 用十种能力比较面向用户的长期记忆基准。尤其值得对照的是，哪个基准测模型能否跟上事实更新，哪个专测它能否识别信息缺失或问题里的错误前提。[全文与表 4](https://arxiv.org/html/2602.06052v4#S7.SS2.SSS1) · [期刊记录](https://openreview.net/forum?id=XycbogUAeJ) |
| Tang 等，*LLM Agent Memory: A Survey from a Unified Representation–Management Perspective*，AACL–IJCNLP 2026 主会长文，11 月 | 把两个容易混在一起的问题拆开。记忆可以用自然语言、中间表示或参数保存，每种表示又各有构建、更新、查询的方法。读 A2 相关工作可先看自然语言记忆的查询阶段，画出候选何时被取回、何时交给生成器。[ACL Anthology](https://aclanthology.org/2026.aacl-long.169/) |
| Luo 等，*From Storage to Experience: A Survey on the Evolution of LLM Agent Memory Mechanisms*，ACL 2026 Findings，7 月 | 关注智能体怎样从一次经历中学到能在另一项任务复用的策略。阅读主线是保存轨迹、反思单次轨迹、跨轨迹提炼经验。值得细看最后一步，尤其是多次任务记录如何共同支持一条可迁移规则。[ACL Anthology](https://aclanthology.org/2026.findings-acl.2069/) |
| Jiang 等，*Anatomy of Agentic Memory: Taxonomy and Empirical Analysis of Evaluation and System Limitations*，arXiv 预印本，2 月首发、5 月修订 | 第 4 节讨论基准饱和、指标与语义正确性的差距、裁判敏感性和底座模型的影响。看记忆系统排行榜之前值得读这一节。对 A2 尤其有用的问题是，裁判能否稳定区分泛泛质疑和用正确事实纠错。[arXiv](https://arxiv.org/abs/2602.19320) |

## 四篇研究论文

### MemGov · 和 A2 比方法

Christou 等，*Beyond Retrieval: Deterministic Memory Governance with Pairwise Constraints and Certified Repair for Long-Term Language Agents*，AACL–IJCNLP 2026 主会长文，11 月。MemGov 位于现有检索器和模型上下文之间。它识别哪些条目必须一起使用、哪些不能共用，按这些约束修复候选集合，或者报告无法满足的约束。在作者的受控评测中，违反已识别约束的组合从 47%–51% 降至 0%。这个指标衡量候选组合，纠正最终答案中的错误前提还需要单独测量。读这篇时值得问，一条已经作废的地址，什么时候该排除，什么时候反而该留下，用来解释用户的问题为什么过时？[ACL Anthology](https://aclanthology.org/2026.aacl-long.246/)

### TimlMemBench · 看怎样隔离记忆使用错误

Zhou 等，*TimlMemBench: A Diagnostic Benchmark for Governed Use of Long-Term Memory in Dialogue Agents*，EMNLP 2026 Findings，10 月。作者提供 208 个经审查的中英文样本，设两种测试。一种让各方法看到同一样本的固定记忆池，另一种让系统从原始会话开始处理。重点看两种设定在撤回、更新、私密范围上的差异。对已做过 HaluMem 的读者，最值得借鉴的是这个控制变量的办法。[ACL Anthology](https://aclanthology.org/2026.findings-emnlp.507/)

### The Compliance Trap · 看错用记忆从哪一步开始

Chen、Bai、Yuille，*The Compliance Trap: Diagnosing How AI Agents Consume Conflicting Memory*，NeurIPS 2026。作者在 WebArena 和受控的 MemTrapBench 上追踪冲突记忆第一次改变动作的位置、错误是否传播，以及智能体能否恢复。它让你看到“最后没完成任务”背后的具体决策。实证对象是多步行动轨迹，迁移到对话纠错时需要重新定义观察指标。[论文](https://arxiv.org/abs/2607.10608)

### DC-Bench · 看记忆有没有真正改变决策

Oks 等，*DC-Bench: Does Agent Memory Keep What Decisions Depend On?*，arXiv 预印本，12 月 1 日。800 对轨迹覆盖八个领域，每对保持任务和当前观察相同，只改变足以翻转正确下一步的历史信息。作者分别测能否读回这条信息、能否据此执行正确动作，每对两侧都正确才得分。12 个已有方法在两项上的最高配对准确率分别为 57.5% 和 27.9%。这是两个指标各自的最高值。对 A2 可以借用的是配对思路，例如在相同问句下让两段历史分别支持与推翻前提，看系统是否两侧都答对。[arXiv](https://arxiv.org/abs/2612.01503)
