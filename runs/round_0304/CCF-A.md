# 智能体记忆使用幻觉研究｜CCF A 类会议论文导读

截至 2026-12-27。以下仅整理前期讨论、26 篇答辩清单、9.0 版报告及答辩稿中涉及的工作。正文按论文所研究的对象与问题归类。“课题联系”是结合本课题所作的分析。

## 筛选口径

- 依据 [CCF 第七版说明](https://www.ccf.org.cn/Academic_Evaluation/By_category/)、[人工智能类会议表](https://lib.ecnu.edu.cn/_upload/article/files/e2/d9/dd45764345088869915f6b3617a4/28891f1f-eb8a-4000-a279-6e7141d92488.pdf#page=57)和[人机交互类会议表](https://lib.ecnu.edu.cn/_upload/article/files/e2/d9/dd45764345088869915f6b3617a4/28891f1f-eb8a-4000-a279-6e7141d92488.pdf#page=64)。仅保留正式会议长文，排除期刊、短文、演示、Findings、研讨会及仅有预印本的工作。
- 共 37 篇，含 34 篇主赛道论文和 3 篇 NeurIPS 2026 Evaluations & Datasets（E&D）论文。[官方说明](https://neurips.cc/Conferences/2026/EvaluationsDatasetsFAQ)确认 E&D 论文与主赛道论文同入正式论文集，可在[会议名单](https://neurips.cc/Downloads/2026)按英文题名检索。仅限主赛道时可跳过标有 E&D 的三篇。
- 原 26 篇答辩清单中，主会长文为原编号 2、3、7、11、12、22、26。另有两篇 E&D 论文，原编号 15 和 17。前两节逐篇列出这 9 篇。
- “报告 [n]”沿用开题报告 9.0 参考文献编号，“PPT 7”指答辩稿第 7 页。各来源有重叠。

## 1　记忆已检索到，为什么还会答错？

原清单中的 4 篇论文把检索、材料充分性与回答表现分开考察。其中两篇来自 NeurIPS 评测与数据集赛道。

### 01　Sufficient Context ｜ ICLR 2025

[Sufficient Context: A New Lens on Retrieval Augmented Generation Systems](https://proceedings.iclr.cc/paper_files/paper/2025/hash/33dffa2e3d2ab74a783d1a8c292f66d9-Abstract-Conference.html)

文本 RAG · 评测与方法　｜　原清单 2  ·  报告 [16]

作者把“给定材料足以作答”与“模型答对”分开评估。在人工标注上下文充分的挑战子集上，GPT-4o 的正确率为 82.5%，拒答率为 4.8%，幻觉率为 12.7%。

**课题联系**　可借鉴其充分性分组。12.7% 是特定 RAG 子集上的幻觉率，不能用来估算智能体记忆系统的幻觉率或相对缓解率。

[表 4(a)](https://proceedings.iclr.cc/paper_files/paper/2025/file/33dffa2e3d2ab74a783d1a8c292f66d9-Paper-Conference.pdf#page=19)

### 02　Mem-Gallery ｜ ACL 2026

[Mem-Gallery: Benchmarking Multimodal Long-Term Conversational Memory for MLLM Agents](https://aclanthology.org/2026.acl-long.1892/)

多模态长期记忆 · 基准　｜　原清单 3  ·  报告 [17]

评测多轮图文对话中的记忆提取、推理和更新。图 17 中，系统找回了主人提及的宠物犬品种，却仍未正确判断照片中的狗是否属于该品种。

**课题联系**　这个案例直接说明图文记忆检索成功后仍会答错。定位原因时还需区分图像识别、信息归属和联合推理。单个案例不能说明发生频率。

[图 17](https://aclanthology.org/2026.acl-long.1892.pdf#page=34)

### 03　SMMBench ｜ NeurIPS 2026 · E&D

[SMMBench: A Benchmark for Source-Distributed Multimodal Agent Memory](https://arxiv.org/abs/2605.15710)

多源多模态记忆 · 基准　｜　原清单 15

将信息分布在对话、截图、表格等独立来源中。作者从各基线随机抽取 600 个失败样例，用 GPT-4.1 判定主要错误，其中 16.5% 被归为跨来源组合错误。

**课题联系**　已有相关线索却未正确组合，是协作研究的直接依据。分母为抽样的失败案例，且跨来源可能发生在同一模态之内。

[错误分析](https://arxiv.org/pdf/2605.15710#page=29) · [会议记录](https://neurips.cc/virtual/2026/poster/139761)

### 04　OmniMemBench ｜ NeurIPS 2026 · E&D

[OmniMemBench: Towards Scalable Evaluation of Long-Term Omni-Modal Agent Memory](https://arxiv.org/abs/2611.41580)

文本、图像、音频、视频 · 基准　｜　原清单 17  ·  报告 [65]  ·  PPT 7

用线索覆盖度和条目相关性分别衡量检索结果是否涵盖所需信息、返回内容是否相关。案例分析还记录了模型误读已正确检索到的媒体内容。

**课题联系**　这些指标有助于区分检索遗漏与使用错误。高覆盖度仍需配合逐题核验，才能认定某题的必要证据齐全。

[作者数据页](https://huggingface.co/datasets/jshmsjh/OmniMemBench) · [会议记录](https://neurips.cc/virtual/2026/poster/138886)

## 2　图文对象对应后，如何联合推理？

原清单中的另外 5 篇论文分别研究视觉定位和组合推理。可先核准图文对应，再检验推理中使用的条件。

### 05　MDETR ｜ ICCV 2021

[MDETR – Modulated Detection for End-to-End Multi-Modal Understanding](https://openaccess.thecvf.com/content/ICCV2021/papers/Kamath_MDETR_-_Modulated_Detection_for_End-to-End_Multi-Modal_Understanding_ICCV_2021_paper.pdf)

图文定位 · 方法　｜　原清单 7  ·  PPT 7

以文字描述为条件检测图像中的目标，训练模型将文本片段与目标区域对应起来。

**课题联系**　可用于定位文字所指的视觉对象。若多轮记录反复使用同一编号，还需判断它属于哪次事件。

[作者版](https://arxiv.org/abs/2104.12763)

### 06　ARPGrounding ｜ CVPR 2024

[Investigating Compositional Challenges in Vision-Language Models for Visual Grounding](https://openaccess.thecvf.com/content/CVPR2024/papers/Zeng_Investigating_Compositional_Challenges_in_Vision-Language_Models_for_Visual_Grounding_CVPR_2024_paper.pdf)

图文定位 · 诊断与方法　｜　原清单 26

在同一幅图中设置易混淆的候选对象，从属性、关系和优先级三个方面考察模型能否根据完整描述定位目标，并提出相应的微调方法。

**课题联系**　可以设计只交换属性归属、其余内容不变的对照，检验模型是否把甲的属性误归给乙。

[作者仓库](https://github.com/TyroneZ3/ARPGrounding)

### 07　MultiModalQA ｜ ICLR 2021

[MultiModalQA: Complex Question Answering over Text, Tables and Images](https://openreview.net/forum?id=ee6W5UgQLa)

文本、表格、图像 · 基准与方法　｜　原清单 11  ·  报告 [60]  ·  PPT 7

构造需要多步推理的跨模态问题，区分用前一步的结果继续查询与对多个条件求交，并评估问题分解方法。

**课题联系**　可将协作分为两类任务。前者要求沿用上一步确定的实体，后者要求同一对象同时满足所有条件。

[作者版](https://arxiv.org/abs/2104.06039)

### 08　Compose and Fuse ｜ ICLR 2026

[Compose and Fuse: Revisiting the Foundational Bottlenecks in Multimodal Reasoning](https://proceedings.iclr.cc/paper_files/paper/2026/hash/13192e17060e78eee6c5425740989181-Abstract-Conference.html)

多模态推理 · 受控实验　｜　原清单 12  ·  报告 [19]  ·  PPT 7

控制关键线索分布在何种模态、需要如何组合，考察六种交互关系。模型即使能够单独处理线索，也可能在跨模态链式推理或互补条件组合时出错。

**课题联系**　适合设计对照实验。保持线索内容与逻辑关系不变，仅改变模态分布，检验组合错误是否随之变化。

[第 3.3 节](https://proceedings.iclr.cc/paper_files/paper/2026/file/13192e17060e78eee6c5425740989181-Paper-Conference.pdf#page=7)

### 09　VisProg ｜ CVPR 2023

[Visual Programming: Compositional Visual Reasoning Without Training](https://openaccess.thecvf.com/content/CVPR2023/papers/Gupta_Visual_Programming_Compositional_Visual_Reasoning_Without_Training_CVPR_2023_paper.pdf)

视觉推理 · 方法　｜　原清单 22

将自然语言指令转成可执行程序，逐步调用现有视觉模型和逻辑操作，保留各步中间结果。

**课题联系**　可作为分步组合的对照，查看错误首次出现在哪一步，以及该步是否使用了正确对象的结果。

[作者版](https://arxiv.org/abs/2211.11559)

## 3　长期记忆如何评测？

从文本会话到多模态交互，注意区分评测任务、实际输入模态与检索条件。

### 10　LongMemEval ｜ ICLR 2025

[LongMemEval: Benchmarking Chat Assistants on Long-Term Interactive Memory](https://proceedings.iclr.cc/paper_files/paper/2025/hash/d813d324dbf0598bbdc9c8e79740ed01-Abstract-Conference.html)

文本长期记忆 · 基准　｜　报告 [9]  ·  PPT 7

从信息提取、跨会话推理、时间推理、知识更新和拒答五方面评估记忆。图 3(b) 中只给含证据的会话时，未用 Chain-of-Note 的 GPT-4o 正确率为 87.0%。

**课题联系**　Oracle 排除了无关会话，仍有会话内干扰。不能将未答对的 13.0% 直接算成幻觉率。

[图 3(b)](https://proceedings.iclr.cc/paper_files/paper/2025/file/d813d324dbf0598bbdc9c8e79740ed01-Paper-Conference.pdf#page=6)

### 11　LoCoMo ｜ ACL 2024

[Evaluating Very Long-Term Conversational Memory of LLM Agents](https://aclanthology.org/2024.acl-long.747/)

多会话记忆 · 基准　｜　报告 [8]

用人物设定和事件时间线构造长对话，涵盖图片分享。论文问答等任务用图像描述替代原图，多模态对话生成则直接用图像。

**课题联系**　汇报时要区分原始数据的模态和具体实验向模型提供的输入。图像描述版问答难以检验图像区域定位。

[第 5 节](https://aclanthology.org/2024.acl-long.747.pdf#page=6)

### 12　MemoryAgentBench ｜ ICLR 2026

[Evaluating Memory in LLM Agents via Incremental Multi-Turn Interactions](https://proceedings.iclr.cc/paper_files/paper/2026/hash/fd1eff9dd295df50a41f2521942fa31d-Abstract.html)

多轮记忆 · 基准　｜　报告 [10]

将输入分批加入对话，评测准确检索、测试时学习、长程理解和选择性遗忘。

**课题联系**　可用先后出现的更新信息检验模型是否保留仍有效的部分，同时停止使用已失效的内容。

### 13　BEAM / LIGHT ｜ ICLR 2026

[Beyond a Million Tokens: Benchmarking and Enhancing Long-Term Memory in LLMs](https://proceedings.iclr.cc/paper_files/paper/2026/hash/d7f0cfa0fe759b033d5262e1bb7d4065-Abstract-Conference.html)

超长对话 · 基准与方法　｜　报告 [29]

BEAM 在连贯的超长对话中评估多种记忆能力。LIGHT 结合长期情景记忆、短期工作记忆和临时记录完成推理。

**课题联系**　适合查明超长背景中的性能变化。整套系统的问答结果与固定检索结果的干预效果应分别报告。

### 14　WorldMemArena ｜ NeurIPS 2026 · E&D

[WorldMemArena: Evaluating Multimodal Agent Memory Through Action–World Interaction](https://arxiv.org/abs/2605.29341)

多模态智能体 · 基准　｜　报告 [70]

通过行动会改变环境状态的多会话任务，分别分析记忆的写入、维护、检索和使用。

**课题联系**　可借鉴其分环节诊断，观察上一轮行动改变了哪些状态，以及旧信息怎样影响当前回答。

[作者记录](https://yichenguo0904.com/) · [会议记录](https://neurips.cc/virtual/2026/poster/139051)

### 15　M3-Agent ｜ ICLR 2026

[Seeing, Listening, Remembering, and Reasoning: A Multimodal Agent with Long-Term Memory](https://proceedings.iclr.cc/paper_files/paper/2026/hash/ec370e882e8a02be955679ddbd2731b8-Abstract-Conference.html)

视听长期记忆 · 方法与基准　｜　前次讨论

从视觉和听觉输入持续积累情景与语义记忆，以实体为中心组织历史信息，结合多轮检索进行推理。

**课题联系**　可借鉴以实体关联多次经历的做法。本课题还需在固定候选记录中核验某项属性的归属。

## 4　怎样确定哪些信息可以支持回答？

这些工作以检索增强生成或开放域问答为主，适合借鉴证据选择、前提纠正与评价方法。

### 16　SetR ｜ ACL 2025

[Shifting from Ranking to Set Selection for Retrieval Augmented Generation](https://aclanthology.org/2025.acl-long.861/)

文本 RAG · 方法　｜　报告 [40]

识别问题需要哪些信息，再联合选择能覆盖这些需求的一组段落，避免单独排序时反复选到内容相似的段落。

**课题联系**　适合作为固定候选集合下的证据选择对照。应另查所选段落中的条件是否属于同一对象。

### 17　FaithfulRAG ｜ ACL 2025

[FaithfulRAG: Fact-Level Conflict Modeling for Context-Faithful Retrieval-Augmented Generation](https://aclanthology.org/2025.acl-long.1062/)

文本 RAG · 方法　｜　报告 [43]

将模型内部知识具体化，逐项比对检索内容与内部知识之间的分歧，再引导模型依据上下文生成回答。

**课题联系**　可借鉴逐项比较的粒度。模型内部知识与材料不一致，和多次交互中记忆内容更新，需要分开评估。

### 18　CREPE ｜ ACL 2023

[CREPE: Open-Domain Question Answering with False Presuppositions](https://aclanthology.org/2023.acl-long.583/)

开放域问答 · 基准　｜　报告 [36]

标注自然问题中的隐含前提及其更正，分别考察系统识别前提、判断其真伪的能力。

**课题联系**　可将“纠正提问前提”与“直接回答”分开评价，并检查纠正后能否继续回答有依据的部分。

### 19　RAGTruth ｜ ACL 2024

[RAGTruth: A Hallucination Corpus for Developing Trustworthy Retrieval-Augmented Language Models](https://aclanthology.org/2024.acl-long.585/)

文本 RAG · 语料与评测　｜　报告 [13]

对检索增强生成的回答进行样例级和词语级人工标注，定位与检索材料矛盾或缺少支持的内容。

**课题联系**　可在整题准确率之外记录哪个回答片段缺乏依据，避免把遗漏和编造混为一类。

### 20　RAG ｜ NeurIPS 2020

[Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks](https://proceedings.neurips.cc/paper/2020/hash/6b493230205f780e1bc26945df7481e5-Abstract.html)

知识密集型问答 · 方法　｜　报告 [20]

把生成模型与可检索的外部文档库结合，比较整段生成共享文档和随词元使用不同文档两种方案。

**课题联系**　给出检索与生成联合建模的基础。检验记忆使用环节时，应保证各方法接收相同的候选内容。

### 21　CoRe-MMRAG ｜ ACL 2025

[CoRe-MMRAG: Cross-Source Knowledge Reconciliation for Multimodal RAG](https://aclanthology.org/2025.acl-long.1583/)

多模态 RAG · 方法　｜　前次讨论

分别依据内部知识和检索到的图文证据形成回答，再协调两类回答，处理图文来源间及内外知识间的不一致。

**课题联系**　可作为跨来源回答融合的参照。比较前先区分信息属于不同实体，还是确实描述同一对象。

## 5　怎样判定图像对问题的作用？

比较整图相关、局部定位、可回答性和模型实际依赖的区域。每个任务能提供的证据不同。

### 22　CLIP ｜ ICML 2021

[Learning Transferable Visual Models From Natural Language Supervision](https://proceedings.mlr.press/v139/radford21a.html)

图文表征 · 方法　｜　报告 [54]  ·  PPT 7

通过图文对比学习获得可比较的图像和文本表示，用相似度衡量整图与文字的匹配程度。

**课题联系**　适合作为整体相关性基线。要确认一项数值属于谁，还需局部区域或布局信息。

[作者版](https://arxiv.org/abs/2103.00020)

### 23　VGOQ ｜ CVPR 2026

[Visual Grounding for Object Questions](https://martin-ev.github.io/vgoq/)

图像与问题 · 定位方法　｜　前次讨论

输入原图和问题，模型同时预测图像相关性分数与相关区域的分割结果。

**课题联系**　可直接判断某张图及图中哪些区域可能有用。区域相关仍需和“足以作答”区分。

[论文 PDF](https://cdn.amazon.science/10/df/c386a5184ff6a6036e5beaf53c4d/visual-grounding-for-object-questions-camera-ready-20260320.pdf)

### 24　VizWiz ｜ CVPR 2018

[VizWiz Grand Challenge: Answering Visual Questions From Blind People](https://openaccess.thecvf.com/content_cvpr_2018/papers/Gurari_VizWiz_Grand_Challenge_CVPR_2018_paper.pdf)

真实图像问答 · 基准　｜　前次讨论

收集视障用户拍摄的图像和提出的问题，研究图像质量或内容不足时的可回答性。

**课题联系**　可借鉴可回答性评测，区分“图像本身看不清”与“图像清晰但仍需其他记录”。

[作者版](https://arxiv.org/abs/1802.08218)

### 25　VisFIS ｜ NeurIPS 2022

[VisFIS: Visual Feature Importance Supervision with Right-for-the-Right-Reason Objectives](https://proceedings.neurips.cc/paper_files/paper/2022/hash/6cdb2cbb2083477cca5243843d6dad06-Abstract-Conference.html)

视觉问答 · 方法　｜　前次讨论

利用人工标注的重要视觉特征，约束模型仅保留关键线索或改变无关线索后的预测表现。

**课题联系**　可通过遮挡关键区域、改变无关区域的对照，检查模型是否依赖预期的图像信息。

### 26　VLM-DeflectionBench ｜ ACL 2026

[Benchmarking Deflection and Hallucination in Large Vision-Language Models](https://aclanthology.org/2026.acl-long.1307/)

图文检索问答 · 基准　｜　报告 [64]

在检索材料不完整或图文相互矛盾时，考察视觉语言模型能否避免给出无依据的确定回答。

**课题联系**　可在回答率以外同时报告不当作答与过度拒答，避免单靠减少作答降低幻觉率。

### 27　NS-VQA ｜ NeurIPS 2018

[Neural-Symbolic VQA: Disentangling Reasoning from Vision and Language Understanding](https://proceedings.neurips.cc/paper_files/paper/2018/hash/5e388103a391daabe3de1d76a6739ccd-Abstract.html)

视觉推理 · 方法　｜　前次讨论

将图像转成结构化的场景描述，将问题转成程序，再执行程序得到答案。

**课题联系**　能把视觉解析与后续推理分开检验。可固定实体属性输入，单独考察组合步骤。

## 6　已有记忆系统在哪个环节干预？

写入、组织、检索和回答前的使用都可能影响结果。比较时应说明哪些环节发生了改变。

### 28　A-MEM ｜ NeurIPS 2025

[A-Mem: Agentic Memory for LLM Agents](https://proceedings.neurips.cc/paper_files/paper/2025/hash/19909c36f51abc4856b4560aff3d36d6-Abstract-Conference.html)

智能体记忆 · 方法　｜　报告 [22]

为新记忆生成结构化笔记，与历史笔记建立关联，并允许既有记忆随新信息调整。

**课题联系**　可参考它如何建立记忆间联系。公平比较时要区分写入与组织阶段的改进和回答前处理带来的改进。

### 29　REMem ｜ ICLR 2026

[REMem: Reasoning with Episodic Memory in Language Agent](https://proceedings.iclr.cc/paper_files/paper/2026/hash/5b93eda3b396a7f665a26fbf53655adc-Abstract-Conference.html)

情景记忆 · 方法　｜　前次讨论

在记忆图中关联带时间信息的事件概要与具体内容，利用工具在图上迭代检索并推理。

**课题联系**　可参考时间关系表示和证据追溯。设置固定候选集时，应单独控制额外检索带来的收益。

### 30　AgeMem ｜ ACL 2026

[Agentic Memory: Learning Unified Long-Term and Short-Term Memory Management for Large Language Model Agents](https://aclanthology.org/2026.acl-long.981/)

智能体记忆 · 方法　｜　报告 [27]

将长期和短期记忆管理统一成可调用的操作，利用强化学习训练智能体决定何时存储、更新、检索或丢弃信息。

**课题联系**　适合解释记忆管理和回答前使用判断的区别。该方法同时改变了多个操作环节。

### 31　ACE ｜ ICLR 2026

[Agentic Context Engineering: Evolving Contexts for Self-Improving Language Models](https://proceedings.iclr.cc/paper_files/paper/2026/hash/8a94ff6f922d995d7d3f4ebf4143e442-Abstract-Conference.html)

上下文管理 · 方法　｜　报告 [51]

通过生成、反思和整理逐步积累可复用的策略，研究多次改写导致有用细节丢失的问题。

**课题联系**　可用来讨论上下文组织方式如何影响可见信息，并控制压缩、改写等因素。

### 32　Generative Agents ｜ UIST 2023

[Generative Agents: Interactive Simulacra of Human Behavior](https://doi.org/10.1145/3586183.3606763)

交互式智能体 · 方法　｜　报告 [1]

记录智能体经历，按相关性、时间远近和重要性提取记忆，通过反思和规划支持持续行为。

**课题联系**　适合作为长期记忆研究的背景。对行为可信度的评价与回答级幻觉率属于不同指标。

[DBLP](https://dblp.org/rec/conf/uist/ParkOCMLB23.html)

## 7　哪些图文研究适合作为对照？

图文表征、图像文字化和模型先验各有作用。把它们纳入对照有助于判断改善来自哪里。

### 33　Deep Fragment Embeddings ｜ NeurIPS 2014

[Deep Fragment Embeddings for Bidirectional Image Sentence Mapping](https://papers.neurips.cc/paper_files/paper/2014/hash/fe31664311a4a44314c89321386a20f6-Abstract.html)

细粒度图文匹配 · 方法　｜　前次讨论

学习图像局部区域与句子片段之间的匹配关系，用于图文双向检索。

**课题联系**　解释为何整体图文相似之外，还要研究局部短语与视觉对象的对应。

### 34　ViLT ｜ ICML 2021

[ViLT: Vision-and-Language Transformer Without Convolution or Region Supervision](https://proceedings.mlr.press/v139/kim21k.html)

图文联合表示 · 方法　｜　前次讨论

将图像块和文本词元输入同一 Transformer 联合编码，省去预先提取目标区域的步骤。

**课题联系**　可作为直接处理图像和问题的编码方案。联合表示仍需通过定位任务验证其属性归属判断。

[作者版](https://arxiv.org/abs/2102.03334)

### 35　BLIP-2 ｜ ICML 2023

[BLIP-2: Bootstrapping Language-Image Pre-training with Frozen Image Encoders and Large Language Models](https://proceedings.mlr.press/v202/li23q.html)

视觉语言预训练 · 方法　｜　报告 [55]

借助可训练的查询模块连接冻结的图像编码器与语言模型，使模型能够根据图像执行语言任务。

**课题联系**　可用于构建图像描述后接文本推理的对照，比较保留原图和仅用文字描述的差异。

[作者版](https://arxiv.org/abs/2301.12597)

### 36　Insight Over Sight ｜ ACL 2025

[Insight Over Sight: Exploring the Vision-Knowledge Conflicts in Multimodal LLMs](https://aclanthology.org/2025.acl-long.872/)

图像与常识 · 诊断　｜　前次讨论

构造视觉信息与模型已有常识不一致的样本，研究模型是否忽略图中线索以及提示能否改善表现。

**课题联系**　有助于排查回答错误是否源于模型沿用先验知识，避免都归因于历史记忆错配。

### 37　MMMC ｜ ICML 2025

[Robust Multimodal Large Language Models Against Modality Conflict](https://proceedings.mlr.press/v267/zhang25dq.html)

图文不一致 · 基准与方法　｜　前次讨论

围绕输入模态之间的不一致构造数据，比较提示、监督微调和强化学习的缓解效果。

**课题联系**　适合作为相邻研究。实验中需区分同一对象的信息确实不一致与错误匹配不同对象造成的表面矛盾。
