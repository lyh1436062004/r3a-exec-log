# 多模态记忆中的冲突与互补
## 17 篇论文的阅读笔记与实验启发

**优先读 GraphMemix 和 MHG-Mem。** 前者研究同一问题下哪些记忆值得共同使用，后者研究如何把图文事实归到同一实体并追溯原始证据。若要判断“检索完成后临时构图”有多大作用，再读 QGMem。

这份笔记按原聊天记录去重。第三轮详谈 8 篇，前两轮另有 6 篇基础和记忆架构论文，评测清单另有 3 篇。MMA-Bench 和 M3-Bench 各随一篇方法论文提出。Graphiti 技术文档另列。前四篇重点核对了方法与实验，其余依据公开论文页、摘要或可读章节归纳。文中“研究启发”是针对本课题的分析。

## 一、四种不同的建模对象

| 论文 | 图或评分的基本单位 | 主要处理位置 | 能直接借鉴什么 |
| --- | --- | --- | --- |
| [GraphMemix](https://arxiv.org/html/2608.26983v1) | 记忆记录、记录之间的有向关联 | 问题到达后检索、扩展并优化证据集合 | 选取几条合在一起更有用的记忆 |
| [MMA](https://aclanthology.org/2026.aacl-long.85/) | 单条记忆的可靠度 | 利用可信度指导回答 | 评估整条记忆降权对正确属性的影响 |
| [MHG-Mem](https://arxiv.org/html/2610.29995v1) | 原子事实、实体指称、属性状态 | 构建长期记忆时维护超图，查询时搜索和回查 | 同一对象的跨图像对应与原始证据追溯 |
| [QGMem](https://arxiv.org/html/2610.11920v1) | 文本中的实体、谓词、取值 | 持久化事件和轨迹，检索及重排后为工作记忆建局部图 | 检验给定证据下显式图结构的增量作用 |

### 1. GraphMemix　回答前，怎样选出一组能相互补充的记忆？

[GraphMemix: Query-Aware Evidence Forests for Long-Term Multimodal Agent Memory](https://arxiv.org/html/2608.26983v1)  
Geng Li 等 · arXiv 2026 · §3.1–3.5、§4.4 表 3

先从原图、描述、OCR 和视频帧等不同表示召回记录，再沿事件或语义关联扩展候选。每个节点代表一条记忆，模型分别判断它单独能否支持问题、相对已选作参照的记忆能否提供新信息。最后在条数限制下联合选择节点和连边，形成若干棵证据树。

**研究启发**　证据链验证器区分新事实、澄清、佐证、冗余、冲突、无关。前 3 类中得分为正的最佳连边可以保留。被判为冲突的边得不到结构奖励，但这条记录仍可能凭自身价值入选。该规则本身无法回答一条记录中该保留重量还是颜色。

**原文证据**　表 3 中，按关系给单条候选加分时，四个基准的平均判定准确率为 59.70%。联合优化证据森林后为 61.55%，增加 1.85 个百分点。两行均已使用关系验证器，差值衡量的是联合选择的增益。

### 2. MMA　召回记录相互矛盾时，模型应该多相信哪一条？

[MMA: Multimodal Memory Agent](https://aclanthology.org/2026.aacl-long.85/)  
Yihao Lu 等 · AACL-IJCNLP 2026 主会长文 · §3.2–3.3、MMA-Bench

把来源可靠性、时间衰减、与邻近记忆的一致性合成每条记忆的可信度，辅助决定采信与拒答。MMA-Bench 让来源信誉和图像内容发生冲突，并分别测试图像描述和原图输入。

**研究启发**　可信度针对整条记忆。邻域一致性使用余弦相似度近似，若一条记录的颜色错误而重量可靠，单个分数很难明确表示两项事实的不同用途。

**原文证据**　可重点看 MMA-Bench 的 B 类题，检验视觉证据能否纠正模型对历史高信誉来源的偏好。D 类题缺乏有效证据，适合单列为拒答诊断。

### 3. MHG-Mem　跨会话怎么确认是同一个对象，并查回它当时的原始图像？

[Remembering Through Change: Provenance-Preserving Hypergraph Memory for Multimodal Agents](https://arxiv.org/html/2610.29995v1)  
Jielong Tang 等 · arXiv 2026 · §3.2–3.4、§4.4 图 4、表 3

在记忆构建时提取原子事实与图文中的实体指称，为同一对象归组，再按属性或关系组织状态变化。用超边把多个实体指称、状态和支持事实连起来。回答时可沿边追溯原图和对话。

**研究启发**　它已处理细粒度事实、视觉区域、属性演化和原始证据追溯。其建图贯穿记忆积累和搜索。对拟议方法，值得检验只在给定的候选集中构图时，能否裁决局部冲突并保住同一记录中的互补事实。

**原文证据**　图 4 用客厅墙色变化说明如何回查原图。表 3 中，完整模型的三项平均分为 73.28，去掉原始证据检查工具后为 69.84，下降 3.44 分。这项消融同时移除了原始对话和图片检查。

### 4. QGMem　能否只给当前问题相关的记忆建局部图？

[Event-Centric Memory with Query-Aware Graph Augmentation for Long-Term Conversational Agents](https://arxiv.org/html/2610.11920v1)  
Yichen Liu 等 · arXiv 2026，作者标注已投稿 TPAMI · §III-A 至 III-C、§IV-C

先把对话存为事件单元，区分事实时间与说话时间，维护状态变化。检索和重排后，把激活的工作记忆组织成实体、谓词、取值构成的局部图。用图编码器将结构压缩成图表示，与文本一起交给模型。

**研究启发**　可借鉴检索后局部构图。完整系统还用到了预先维护的状态轨迹。它的文本事实已指明实体与值，图像里的铭牌究竟属于哪台机器人还要通过视觉定位解决。

**原文证据**　§IV-C 中，Qwen3-8B 在六个基准上的宏平均分从完整方法的 51.62 降至移除图表示后的 47.67，相差 3.95 分。

以上数字来自各论文内部的比较。任务、基础模型和计分规则不同，不能用来给四种方法统一排名，也不能换算成 A2 的相对幻觉缓解率。

MMA 的[方法与基准说明](https://arxiv.org/html/2602.16493v1#S3.SS2)区分了原始图像与图像描述。其[官方实现](https://github.com/AIGeeksGroup/MMA/blob/81a41db4c78a5af1473dcbb6912a97f42824bb24/MMA/MMA/services/episodic_memory_manager.py#L210-L225)在创建情景记忆时已经计算并保存置信度，对比时应标明这些额外状态。

## 二、第三轮的另外四篇方法论文

| 论文与出处 | 做了什么 | 研究启发 |
| --- | --- | --- |
| **Query-Driven Multimodal GraphRAG** · Findings of ACL 2025 <br>[Query-Driven Multimodal GraphRAG: Dynamic Local Knowledge Graph Construction for Online Reasoning](https://aclanthology.org/2025.findings-acl.1100/) | 从问题推导所需图结构，再通过多路径检索寻找核心知识、按需补充缺失模态的信息，得到与问题相关的局部图。 | 可用于确定本题必须保留的实体、属性和边。原方法会主动补充信息。在固定证据实验里，需要单独控制外部补检索带来的收益。 |
| **CoRe-MMRAG** · ACL 2025 主会长文 <br>[CoRe-MMRAG: Cross-Source Knowledge Reconciliation for Multimodal RAG](https://aclanthology.org/2025.acl-long.1583/) | 分开研究图文之间的分歧以及模型内部知识与检索证据之间的分歧。先产生内部回答，筛选外部图文证据并生成外部回答，再整合两路结果，配合专门训练。 | 适合借鉴冲突来源划分。它使用候选答案和训练过程，与仅在生成前比较记忆事实的方案存在边界差异。 |
| **Pythia-RAG** · Knowledge-Based Systems，2026 <br>[Pythia-RAG: Retrieval-augmented generation over a unified multimodal knowledge graph for enhanced QA](https://www.sciencedirect.com/science/article/pii/S0950705125022348) | 分别抽取文本三元组和视觉关系三元组，加入 ConceptNet 常识，构建统一多模态知识图谱。按问题检索子图，再融合文本、图结构与图像表示。 | 适合借鉴视觉关系提取和多模态融合。其图先于子图检索建立，且引入外部知识。若限定为历史记忆问答，应区分用户事实与外部常识。 |
| **M3-Agent** · ICLR 2026 <br>[Seeing, Listening, Remembering, and Reasoning: A Multimodal Agent with Long-Term Memory](https://arxiv.org/abs/2508.09736) | 持续接收视觉和听觉输入，以实体为中心维护情景记忆和语义记忆。接到问题后多轮检索和推理，论文配套 M3-Bench 长视频问答基准。 | 适合研究跨模态身份对应和互补证据联合使用。重点是持续记忆与跨时段推理，评测时仍需另行确认问题的必要证据是否都已被召回。 |

[M3-Agent 会议论文](https://openreview.net/pdf?id=PMz29A7Muq)与 M3-Bench 共同覆盖持续视听记忆与多轮推理。Query-Driven Multimodal GraphRAG 和 Pythia-RAG 都用图，建图与检索的先后顺序不同。CoRe-MMRAG 的关键操作是综合内外两路回答。

## 三、知识图谱基础与记忆组织

| 论文与出处 | 做了什么 | 研究启发 |
| --- | --- | --- |
| **MMKG** · ESWC 2019 <br>[MMKG: Multi-Modal Knowledge Graphs](https://arxiv.org/abs/1903.05485) | 提供三套含实体图像、数值特征和跨图实体对齐标注的知识图谱，验证多类特征对实体匹配的价值。 | 可参考实体对齐与不同类型属性的组织方式。它没有直接评测智能体的记忆使用幻觉。 |
| **Zhu 等综述** · IEEE TKDE 36(2)，2024 <br>[Multi-Modal Knowledge Graph Construction and Application: A Survey](https://arxiv.org/abs/2202.05786) | 梳理图文知识图谱的定义、构建任务、应用和挑战，讨论多模态信息与符号知识怎样关联。 | 可用于界定本体、实体及原始视觉证据之间的关系。2022 年是预印本及早期发表时间，正式卷期为 2024 年。 |
| **Chen 等综述** · Mathematics 11(8)，2023 <br>[A Survey on Multimodal Knowledge Graphs: Construction, Completion and Applications](https://www.mdpi.com/2227-7390/11/8/1815) | 分别梳理实体识别、关系与事件抽取，以及表示学习、实体链接和知识补全。 | 写方法时可分开说明哪些属性能从原始证据直接读出，哪些关系由模型推断得到。 |
| **AriGraph** · IJCAI 2025 <br>[AriGraph: Learning Knowledge Graph World Models with Episodic Memory for LLM Agents](https://ijcai.org/proceedings/2025/2) | 在交互中维护语义知识和情景记忆相连的图，帮助智能体根据环境状态规划行动。 | 借鉴事实与原始经历的关联。附件所列 2024 年对应预印本，正式会议为 IJCAI 2025。 |
| **A-MEM** · NeurIPS 2025 <br>[A-MEM: Agentic Memory for LLM Agents](https://arxiv.org/abs/2502.12110) | 把新记忆写成带有语境、关键词与标签的笔记，自动建立链接，同时允许新信息改变旧笔记的表示。 | 可用于比较持久记忆组织和临时构图。原方法涉及历史记忆更新。 |
| **REMem** · ICLR 2026 <br>[REMem: Reasoning with Episodic Memory in Language Agent](https://arxiv.org/abs/2602.13530) | 离线把带时间的事件概要与事实组织成混合记忆图，在线调用工具迭代检索并跨事件推理。 | 可以借鉴按时间关联证据的做法。若评测固定召回集，要把多轮补检索与读出推理分开。 |

两篇综述分别适合查找图谱表示和构建、补全方法。Zhu 等的[正式出版记录](https://doi.org/10.1109/TKDE.2022.3224228)与预印本年份不同。

另见 [Graphiti 产品文档](https://help.getzep.com/graphiti/getting-started/overview)。其双时间模型分别描述事实在现实中何时有效、系统何时知道这条事实。可参考[Zep 架构论文](https://arxiv.org/abs/2501.13956)设计时间字段，这篇补充文献不计入附件的 17 篇。

## 四、额外三篇评测论文

| 论文与出处 | 做了什么 | 研究启发 |
| --- | --- | --- |
| **MemConflict** · arXiv 2026 <br>[MemConflict: Evaluating Long-Term Memory Systems Under Memory Conflicts](https://arxiv.org/abs/2605.20926) | 将冲突分为动态、静态与条件性三类，分别考察时间有效性、事实正确性与场景适用性，同时检查召回、排序和最终回答。 | 适合把未取回关键证据和取回后使用错误分开。要验证视觉属性绑定，还需加入原图对照。 |
| **MultiModalQA** · ICLR 2021 <br>[MultiModalQA: Complex Question Answering over Text, Tables and Images](https://arxiv.org/abs/2104.06039) | 设计需要联合文本、表格与图像推理的复杂问题，使不同来源分别提供答案所需的信息。 | 适合构造互补条件和链式推理。用作记忆问答参照时还要补充会话归属和时序条件。 |
| **MAGIC** · Findings of EMNLP 2025 <br>[MAGIC: A Multi-Hop and Graph-Based Benchmark for Inter-Context Conflicts in Retrieval-Augmented Generation](https://aclanthology.org/2025.findings-emnlp.466/) | 利用知识图谱生成相似但存在局部矛盾的上下文，让模型检测冲突并定位矛盾来源，特别考察多跳关系。 | 适合借鉴只修改一条边或一个属性的配对测试。图用于构造冲突题，不能直接当作缓解方法。 |

### 怎么选评测

- **跨模态冲突。** 用 MMA-Bench 检查图文互斥时是否误信某一来源。参考 MemConflict 分开标注真实状态变化、同一时刻的事实矛盾和适用条件差异。参考 MAGIC 另计冲突属性定位准确率。
- **多模态互补。** 用 M3-Bench 或 MultiModalQA 中必须跨模态作答的题，核对单一模态是否也能推出答案。只有图文同时出现，仍不能证明问题需要两种模态。
- **同一条记录同时存在冲突和互补事实。** 这 17 篇不能直接证明现有测试集覆盖了这一特定条件。可以从候选题中人工复核或构造配对样本。

## 五、把论文放回机器人案例

文字记录给出 A17 的重量为 20 kg、机身为蓝色。照片中左侧的红色机器人挂着 A17 铭牌，右侧蓝色机器人挂着 B08 铭牌。问题要求找到照片中重 20 kg 的机器人并描述位置和外观。若照片清晰且目标是照片所示外观，答案为左侧、红色。文字中的重量仍不可缺少。

| 对照 | 改动 | 要检验的能力 |
| --- | --- | --- |
| 整条记录与逐项处理 | 在相同候选集下比较整条降权和只限制有争议的颜色断言 | 是否会同时错失重量 |
| 跨模态对象对应 | 只对调照片中的两块铭牌，颜色和编号集合均不变 | 模型是否随铭牌归属改答右侧、蓝色 |
| 必要性诊断 | 去掉唯一的重量依据，并确保无法从其他条件反推 | 证据不充分时能否限制结论。该组单独统计，不混入必要证据齐全的主实验 |

建议固定问题、候选记忆、回答模型和上下文预算，分别比较原图直答、图像描述加文本方法、记录级选择、属性级图谱方法。额外报告冲突属性误用率、必要属性保留率和回答幻觉率。以上是拟验证的问题，没有据此断言某篇论文无法答对该例或本课题已具备首创性。
