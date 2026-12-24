# 从“记忆已经找回”到“每个结论都有依据”

2026 年 12 月 25 日 · 开题答辩用文献与实验备查

## 主线

**一条记忆里的不同内容可能有不同用途，一个结论又可能依赖多条记忆。** 这就是为什么只按整条记录取舍，或对整道问题统一作答和拒答，都有可能造成损失。统一框架要把每项回答同它用到的具体信息联系起来。跨模态对齐核实信息属于谁，跨模态协作核实这些信息能否合用。文本用于先行验证。冲突是对齐后判断证据适用性的一种情形，同一标识指向不同对象还可能出现表面矛盾。

**科学问题**　当所需记忆已经检索到时，智能体如何依据图文记忆中各项信息的归属及其相互依赖关系，确定哪些信息能够共同支持当前问题的各项回答？

这个问题有两个可以独立验证的判断。给出正确的对象和属性对应，仍可能发生联合条件判断错误。反过来，只问某个对象的一个属性，也可能因认错图中对象而答错。两种错误需要分开计数，不能只看最后答对了几题。

## 为什么值得研究

[Mem-Gallery 的图 17](https://aclanthology.org/2026.acl-long.1892.pdf#page=34)展示了一个复试以外的真实评测案例。系统找回了朋友所养宠物的犬种，仍判断错了图中狗是否和它同品种。这能支持“成功检索后仍会出错”。要分清是读错图像、错认对象还是推理出错，需要分别检查原始线索、局部对应与组合过程。图 17 本身无法估计三类错误的发生率。

以复试安排为例，本轮考号 C17 对应 B 组下午。另一轮也有 C17，图中还有其他考生。问题中的“我”究竟指向哪条记录、该记录的时段是否属于本人，需要对齐。现场左边印着“B 组上午”和“A 组下午”，右边印着“A 组上午”和“B 组下午”。即使已经核准本人为 B 组下午，仍需检查同一条指引是否同时满足组别和时段。若随后仅撤销原时段，组别仍可答，方向须暂缓判断。

这一例子只说明三个判断在逻辑上可以分开。要证明方法有新增价值，还要和具备表格结构、完整对象标识和条件筛选能力的方法实测。下面的实验均属于研究设计。

## 面对直接复用的质疑

| 评委可能追问 | 认真复用什么 | 只改变什么 | 值得单独报告的结果 |
| --- | --- | --- | --- |
| 为什么还需要框架 | 复用版本识别、回答控制、按内容准入和原图保留 | 仅更新或撤销一条记录中的某个属性，其余字段不变 | 应改变的结论是否修正，无关的正确结论是否保留，仅部分可答时有无多答和漏答 |
| 对齐已有大量成果 | 能定位对象的模型、保留行列与区域的结构化转写、能处理指代的记忆系统 | 图不变只换提问轮次，再固定轮次与文字只换两条标记的指向，组成两因素实验 | 各自统计实体对应、属性归属、存疑时错误采信和最终幻觉。只在换轮次时有提升，支持事件消歧的贡献 |
| 协作能否用已有多跳或程序解决 | 用同样的对象归属，对照普通多跳、完整条件连接与求交、已有证据选择方法 | 固定条件集合，只改变是否有同一对象同时满足。再撤掉一个必要步骤，保持无关信息不变 | 是否错拼条件，是否随变更更新依赖项，是否依旧回答有独立支持的部分 |

固定检索结果只能排除检索集合改变这一因素。各方法应获得相同的原始图文、时间及来源，尽量对齐作答模型、调用次数和输入预算。标准答案、证据完整标签、题型和干扰项标签只用于离线分层或评分。人工核准的对应用于隔离协作实验，另报自动对齐下的真实结果。若仅复用了论文中的模块或改了输入边界，应明确称为适配对照。

如果直接复用效果一样好，就用现有组件。若增益仅来自额外输入原图、更长的提示或更多调用，就要相应调整贡献表述。即使方法尚待验证，开题仍可以说清楚检验什么、哪种结果会让当前假设不成立。

## 文本前期核查

冻结的 HaluMem-Medium 记录经历史自动支持标注筛选后有 1,368 题，其中 302 题属于当轮开发集。既有结果的离线复算见 [逐项统计](text_check.json) 和 [复算代码](data_check.py)。没有新增模型调用。证据标注为事后筛选条件，未经逐题人工确认。前期文本方案与新拟框架的性能需要分开表述。

| 全子集 | 正确 | 幻觉 | 漏答 |
| --- | ---: | ---: | ---: |
| 直答 | 1,039 | 265 | 64 |
| 保留整理和按问法生成的指令，关闭准入 | 1,200 | 112 | 56 |
| 前期完整方案 | 1,181 | 104 | 83 |

直答的 265 个幻觉中，155 个转正确，32 个转漏答，78 个仍为幻觉。其他题新增 26 个幻觉。与关闭准入相比，完整方案的幻觉和正确之间各有 17 题双向变化，幻觉转漏答 11 题，漏答转幻觉 3 题，正确转漏答 24 题，漏答转正确 5 题。这个比较下，净少 8 题幻觉，同时净少 19 题正确、净多 27 题漏答。它揭示了逐项保留有效信息的研究动机，不能证明新框架已解决这个问题。

仅看 1,066 道当轮复核题，三种条件对应 212、90、84 题幻觉，48、46、66 题漏答。该集合只相对该轮调试隔离。历史项目曾使用这套基准。没有据此宣称各模块有显著因果效应或已验证图文方法。

## 文献评述

长期记忆使智能体能够借助过去的交互回答当前问题。随着交互持续，同一对象的不同记录可能彼此补充，也可能只有部分内容发生变化。HaluMem 将记忆提取、更新与问答分开评测，Sufficient Context 将上下文是否充分与模型是否答对分开考察 [1·HaluMem](https://aclanthology.org/2026.emnlp-main.220/) [2·Sufficient Context](https://proceedings.iclr.cc/paper_files/paper/2025/file/33dffa2e3d2ab74a783d1a8c292f66d9-Paper-Conference.pdf)。在多模态记忆场景中，Mem-Gallery 还展示了系统找回相关对话后，仍未能正确结合图像作答的案例 [3·Mem-Gallery](https://aclanthology.org/2026.acl-long.1892.pdf#page=34)。这些研究提示，除考察能否找回所需信息外，还应在检索结果固定的条件下，单独检验智能体如何使用这些信息。

### 记忆使用与回答范围

CoMMA 依据当前问题处理同一属性的不同版本，并选择直接回答、限定回答、澄清或拒答 [4·CoMMA](https://aclanthology.org/2026.aacl-long.88.pdf#page=4)。另有研究对记忆中的具体内容分别规定用途 [5·What to Admit and How to Present](https://arxiv.org/html/2610.11188v1)，或在固定检索结果下考察原图和时间信息对回答的影响 [6·DeliverMem](https://arxiv.org/html/2609.32590v1)。一条记录的部分内容可能已被修正，其余内容却仍是回答某一问题的必要依据。若按整条记录取舍，就可能沿用旧值，或遗漏仍然有效的信息。因此，怎样根据每一项请求的需要判断记忆中哪些内容可用，并据此确定回答范围，仍值得研究。

### 跨模态记忆对齐

视觉定位研究已能依据语言描述识别图像区域，并将属性、对象关系及目标缺失纳入考察 [7·MDETR](https://arxiv.org/abs/2104.12763) [8·FineCops-Ref](https://pubmed.ncbi.nlm.nih.gov/40522790/)。MemRR 将指代推理拓展到跨会话的实例、事件与情境，MHG-Mem 则将实体的历史状态与原始图文证据关联起来 [9·MemRR](https://arxiv.org/html/2611.40794v1) [10·MHG-Mem](https://arxiv.org/html/2610.29995v1)。当标识在多次交互中重复出现时，多个图像区域都可能与文字描述相符。即使每个区域都定位正确，仍需结合所问事件确定应当使用哪一处记录，并核对该区域内各项属性值的归属。对应关系尚不明确时，还需判断哪些回答依赖这一对应关系。

### 跨模态记忆协作

MultiModalQA 研究了图文与表格之间的链式组合和求交 [11·MultiModalQA](https://openreview.net/pdf?id=ee6W5UgQLa)。Compose and Fuse 考察了关键线索所在的模态怎样影响多步推理与互补信息的使用 [12·Compose and Fuse](https://openreview.net/pdf?id=oIvIsK5AwB)。GraphMemix 则依据候选记忆对问题的直接支持和相对已有线索的新增作用组织证据 [13·GraphMemix](https://arxiv.org/html/2608.26983v1)。在长期记忆中，两条记录即使各自提供了所需信息，也可能分属不同对象或不同阶段。因此，还需检验各步推理所依赖的对应关系能否成立，并在部分依据变更时，区分需要重新判断的结论和仍有充分依据的结论。

## 拟创新点

本课题拟研究智能体如何依据已检索的图文记忆，确定不同信息的使用方式及其共同支持的回答范围。研究围绕一个统一框架展开，先以文本记忆检验基本思路，再针对跨模态记忆中的信息归属与联合使用问题，研究相应的对齐和协作方法。

### （1）基于证据关系与充分性判定的记忆使用幻觉缓解框架

针对同一条历史记录中部分内容失效、部分内容仍可使用的情况，拟以记忆中的具体内容为单位判定证据用途，以问题中的各个待答项为单位核验依据是否充分。在统一表示问题与记忆的基础上，区分能够支持结论、能够纠正问题前提以及不适用于当前情境的内容。重组可用证据后，分别确定各项请求可以回答到什么程度，使智能体能够纠正已知错误、保留仍然有效的信息，并说明尚缺的依据。

### （2）结合事件信息与视觉依据的跨模态记忆对齐方法

针对不同交互中同一标识反复出现、图中属性值易归入错误对象的问题，拟结合文字指代、记录所属事件及原图中的空间关系，分别核验文字与图像是否指向同一对象、各项属性值是否属于该对象。对表格和清单核对行列位置，对物体与标签核对边界及标记指向。对仍有歧义的对应关系保留候选及出处，限定其参与推理的范围，避免将尚未确认的对应关系作为确定依据。

### （3）基于证据依赖关系与适用条件核验的跨模态记忆协作方法

针对多条记忆分别满足部分条件、组合后却不能支持目标结论的问题，拟从待答项出发确定所需信息及其依赖关系。对链式推理，核对每一步传递的对象、属性及适用条件。对需要同时满足的互补条件，检验其能否在指定情境下对同一对象成立。当某项依据发生变更或仍有歧义时，沿依赖关系复核受影响的结论，保留具有独立依据的回答。

### 验证思路

固定每题的检索结果和回答模型，以已有方法的直接组合作为对照。分别检验细粒度准入、图文归属核验和联合条件核验的作用，并在相近回答覆盖率下同步考察幻觉率、正确率和漏答率。文本验证与图文实验分别报告，受控样例与自然样本分别分析。

## 论文怎样把已有能力转化为研究问题

先承认已有方法在什么条件下能做对，再只改变一个条件，说明原来的评价为什么不足，最后给出能够推翻自己假设的对照。以下是对各篇论文论证方式的归纳。

### 把原来混在一起的两个问题分开测

Sufficient Context（ICLR 2025） [2·Sufficient Context](https://proceedings.iclr.cc/paper_files/paper/2025/file/33dffa2e3d2ab74a783d1a8c292f66d9-Paper-Conference.pdf) 将材料能否支持答案和模型能否答对分开。表 4(a) 的人工标注充分子集中，GPT-4o 仍有 12.7% 的输出被计为幻觉，按该文口径即答错且未拒答。Mem-Gallery（ACL 2026）图 17 [3·Mem-Gallery](https://aclanthology.org/2026.acl-long.1892.pdf#page=34) 又给出多模态记忆中的个案。

> 对应的实验　先核查证据是否可见且足以作答，再研究使用方法。检索结果固定不等于证据齐全，答错也不能一律归为使用错误。

### 让两个候选位置都符合描述

Yang 等（TPAMI 2025） [8·FineCops-Ref](https://pubmed.ncbi.nlm.nih.gov/40522790/) 已经能用专用模型提候选区域，再用多模态模型选择。他们把属性、多跳关系和目标不存在的情况做成可控难度的指代任务，检验普通定位成绩没有解释的错误。

> 对应的实验　让两次复试的安排表都出现 C17，两个位置都能正确找到。只改变“哪一轮”这条历史信息，检验选中的表和属性值是否随之改变。

### 让正确答案真正依赖关键步骤

MuSiQue（TACL 2022） [14·MuSiQue](https://aclanthology.org/2022.tacl-1.31.pdf#page=7) 选择后一步必须用到前一步结果的问题，并移除其中一步的必要支撑。Compose and Fuse（ICLR 2026） [12·Compose and Fuse](https://openreview.net/pdf?id=oIvIsK5AwB) 则控制线索所在模态及线索间的关系。两项工作都提醒我们，答对一道题未必证明模型完成了预期的推理。

> 对应的实验　保持“B 组”和“下午”都出现在左侧，只改变它们是否属于同一条指引。图中出现过两个词与两项条件同时成立，可以由这对样例区分。

### 检验局部变化能否影响恰当的结论

MQuAKE（EMNLP 2023） [20·MQuAKE](https://aclanthology.org/2023.emnlp-main.971/) 考察知识变化后，依赖它的多跳答案能否相应改变。对应到本研究，时段改为上午时，B 组不变、方向由右变左。若只撤销旧时段，尚未公布新时段，组别仍可答，方向应暂缓判断。这里改变的是测试输入，不编辑模型或长期记忆库。

## 直接复用能解决到哪一步

若场次、对象标识、属性归属和规则都已经准确给出，普通表格连接与条件筛选就能解决复试示例。这一简单情形应作为正对照。研究要解释的是这些对应关系来自哪里、何时可信，以及错误会影响哪些结论。

### 框架　拆分记录和限定回答已有先例

CoMMA [4·CoMMA](https://aclanthology.org/2026.aacl-long.88.pdf#page=4) 已控制回答方式，What to Admit and How to Present [5·What to Admit and How to Present](https://arxiv.org/html/2610.11188v1) 已比较整条与细粒度准入，mtRAG [19·mtRAG](https://aclanthology.org/2025.tacl-1.36.pdf#page=18) 已区分部分可答。更接近本课题的对照还包括按来源和时间加权的 MMA [23·MMA](https://aclanthology.org/2026.aacl-long.85.pdf#page=4)、成对约束选取记忆的 MemGov [25·MemGov](https://aclanthology.org/2026.aacl-long.246.pdf#page=3)。因此，可插拔、拆分、限定回答和使用证据图均不宜单独宣称首创。

> 拟检验的增量　保持原图、文字、时间、模型和预算一致，比较整条取舍、按内容取舍以及进一步按待答项核验。统计错误是否变少，同时记录本来能回答的内容是否丢失。

### 对齐　应当给已有定位器最有利的条件

MDETR [7·MDETR](https://arxiv.org/abs/2104.12763)、FineCops-Ref [8·FineCops-Ref](https://pubmed.ncbi.nlm.nih.gov/40522790/) 已处理短语定位和复杂属性，TACR [21·TACR](https://aclanthology.org/2023.findings-acl.409/) 直接处理表格单元选择。MemRR [9·MemRR](https://arxiv.org/html/2611.40794v1) 考察跨轮指代，MHG-Mem [10·MHG-Mem](https://arxiv.org/html/2610.29995v1) 已用实体状态和原图回查。对照应共享同一批识别结果、标识和时间，允许直接使用保留行列与图像位置的强结构化方法。

> 拟检验的增量　交叉改变两种因素，一是编号是否跨场次重复，二是图中标注的空间归属是否改变。若优势只出现在场次变化上，证据只能支持时间或事件消歧，不能单独证明视觉核验有效。

### 协作　必须与能正确求交的程序比较

MultiModalQA [11·MultiModalQA](https://openreview.net/pdf?id=ee6W5UgQLa) 已有组合和求交，VisProg [22·VisProg](https://arxiv.org/abs/2211.11559) 能编排视觉程序，GraphMemix [13·GraphMemix](https://arxiv.org/html/2608.26983v1) 已核验增量支持。各组先使用相同的人工核准对应，再比较多跳推理、按完整键连接的程序与加入依赖核验的方法。另用自动对齐结果检验真实使用效果。

> 拟检验的增量　只改变一处条件，检查依赖它的结论是否同步改变、无关结论是否保留。若直接方案在同等覆盖与开销下同样可靠，应保留简单方案并收窄创新主张。

### 答辩时怎样区分研究边界与研究贡献

固定检索、保留原图和不改写记忆库，说明了插件在哪里工作。方法贡献要落在加入了哪一种可独立检验的判断。若性能只来自看到了原图、输入更长或多调用一次模型，应如实归因。

## 查看原始文献

采用针对性的文献核查。以 ACL Anthology、ICLR 正式论文、CVF、期刊记录和作者公开版本为主，沿引用关系补充方法和评测研究。下列 26 项涵盖问题定义、对齐与组合方法、可答性和对照设计。期刊会议论文与预印本分别标注。分数只反映与当前问题的相关程度，不衡量论文质量。未做穷尽性查新。直接推断论文局限时要以其输入、输出、验证范围为界。

### 1　[HaluMem: Evaluating Hallucinations in Memory Systems of Agents](https://aclanthology.org/2026.emnlp-main.220/)

EMNLP 2026 主会　问答评分说明，PDF 第 25 页

区分记忆提取、更新与问答，问答评审区分正确、幻觉和遗漏。

**引用边界**　分阶段评测不自动定位每个回答错误的成因。

### 2　[Sufficient Context: A New Lens on Retrieval Augmented Generation Systems](https://proceedings.iclr.cc/paper_files/paper/2025/file/33dffa2e3d2ab74a783d1a8c292f66d9-Paper-Conference.pdf)

ICLR 2025　表 4(a)、附录评分标准

把材料是否足以回答与模型是否答对分开。人工标注上下文充分的挑战子集，GPT-4o 正确 82.5%、拒答 4.8%、按论文口径幻觉 12.7%。

**引用边界**　通用问答的未拒答错误率不能外推为智能体记忆使用幻觉率。

### 3　[Mem-Gallery: Benchmarking Multimodal Long-Term Conversational Memory for MLLM Agents](https://aclanthology.org/2026.acl-long.1892.pdf#page=34)

ACL 2026 主会　附录 A.2.1、PDF 第 28、34 页图 17

1,711 道题里 487 道显式关联视觉输入。图 17 中 UniversalRAG 取到朋友所养犬种的线索，仍答错与照片中犬种的比较。

**引用边界**　个案证明现象存在，487 是题量，不能当作对齐失败数或协作失败数。

### 4　[CoMMA: Conflict-Aware Read-Time Control for Conversational Memory QA](https://aclanthology.org/2026.aacl-long.88.pdf#page=4)

AACL-IJCNLP 2026　§3、图 2

按实体与属性组织候选陈述，按问题处理多版本，在直接回答、限定回答、澄清和拒答之间选择。

**引用边界**　读时控制、版本处理与限定回答均有先例。拟比较多项请求下的独立依据保留与漏答。

### 5　[What to Admit and How to Present: Governing Persistent Memory in LLM Agents](https://arxiv.org/html/2610.11188v1)

预印本 2026　§3，准入与呈现的对照

研究按整条或拆分后的内容作记忆准入和用途限制，并控制呈现形式做比较。

**引用边界**　拆分记录或标注用途本身不足以构成创新。应比较每项用途与多条依据联合后的可答范围。

### 6　[Retrieved but Not Delivered: Multimodal Memory Delivery for Long-Term Agents](https://arxiv.org/html/2609.32590v1)

预印本 2026　摘要、固定证据的消融

在固定返回证据的对照中，检验原图、条目标识与时间信息的作用。完整系统还含检索侧适配。

**引用边界**　所有组应获得同样可见的原图及元数据。不能把首次保留原图、固定检索当作创新。

### 7　[MDETR – Modulated Detection for End-to-End Multi-Modal Understanding](https://arxiv.org/abs/2104.12763)

ICCV 2021　摘要、方法与指代表达理解实验

用文本条件定位物体，学习文字短语和图像区域的对应。

**引用边界**　可作为视觉定位组件，不能将视觉定位笼统描述为只计算整图相似度。

### 8　[New Dataset and Methods for Fine-Grained Compositional Referring Expression Comprehension via Specialist-MLLM Collaboration](https://pubmed.ncbi.nlm.nih.gov/40522790/)

IEEE TPAMI 2025　第 47 卷第 10 期，8598–8612 页，DOI 10.1109/TPAMI.2025.3580090

控制类别、属性和多跳关系难度，构造无目标样本，并研究专用模型给候选、多模态模型选区域的方法。

**引用边界**　定位、属性推理、目标缺失与二次选择都有先例。还要检验多个记录各自有效时对本次事件的归属以及不确定性如何影响回答。

### 9　[MemRR: Benchmarking Cross-Modal Referential Reasoning in Long-Term Multimodal Memory](https://arxiv.org/html/2611.40794v1)

预印本 2026　任务定义 RR-IR、RR-ER、RR-SR

评测跨轮指代解析，涵盖实例、事件和情境，并考察随时间变化的关联。

**引用边界**　与本课题的挑战直接重叠，重点区分评测任务与面向具体待答项的干预方法。

### 10　[Remembering Through Change: Provenance-Preserving Hypergraph Memory for Multimodal Agents](https://arxiv.org/html/2610.29995v1)

预印本 2026　图 1、方法与案例分析

以跨轮实体及其状态变化组织长期记忆，保留原图区域和出处，支持沿图检索与回查。

**引用边界**　实体追踪、图结构、视觉回查均有先例。限制到单次返回记录时需要说明对齐证据从何而来、存疑关系如何限制回答。

### 11　[MultiModalQA: Complex Question Answering over Text, Tables and Images](https://openreview.net/pdf?id=ee6W5UgQLa)

ICLR 2021　§2.4，COMPOSE 与 INTERSECT，表 5

在图像、表格和文本间构造组合、比较与求交问题，比较隐式分解等方法。

**引用边界**　组合和求交是已有操作。比较重点是记忆经历局部更新后是否仍可执行某一组合。

### 12　[Compose and Fuse: Revisiting the Foundational Bottlenecks in Multimodal Reasoning](https://openreview.net/pdf?id=oIvIsK5AwB)

ICLR 2026　§2.2、§3.2–3.3

控制关键线索放在哪种模态、需要怎样组合，区分跨模态的链式依赖与合取式互补等交互。

**引用边界**　受控推理研究不能给出长期记忆中的错误频率。可借鉴保持线索不变、改变关联的对照思路。

### 13　[GraphMemix: Query-Aware Evidence Forests for Long-Term Multimodal Agent Memory](https://arxiv.org/html/2608.26983v1)

预印本 2026　式 7–8，Evidence-Chain Verifier 与证据选择

扩展候选图，核验节点直接支持和相对锚点的增量作用，按预算选择证据及关系。

**引用边界**　增量支持与整组条件共同成立是两个不同判断。只在固定池内实现其思想时要标注为适配对照。

### 14　[MuSiQue: Multihop Questions via Single-hop Question Composition](https://aclanthology.org/2022.tacl-1.31.pdf#page=7)

TACL 2022　方法 S8 及对照实验

要求后续步骤确实依赖前一步，并构造关键一步无答案的配对样本来排查捷径。

**引用边界**　可借其设计检验跨模态证据是否确实必要。原研究以文本为主。

### 15　[SMMBench: A Benchmark for Source-Distributed Multimodal Agent Memory](https://arxiv.org/html/2605.15710v1)

预印本 2026　图 5、错误分析和诊断提示

对来自多种系统的 600 例抽样错误用 GPT-4.1 归类，61.8% 为分散证据缺失，16.5% 为跨来源组合错误。

**引用边界**　分母是抽样错误记录，范围包含跨来源、跨模态和跨材料。不能说 16.5% 的所有图文题出现协作幻觉。

### 16　[EvalMem: An Operation-Level Diagnostic Framework for Long-Term Memory Systems](https://aclanthology.org/2026.findings-emnlp.1134.pdf#page=4)

Findings of EMNLP 2026　Generation Examiner，式 4

通过独立的标准上下文诊断记忆问答，区分忽略线索、读到后推理错误等原因。

**引用边界**　这里沿用诊断思想。仅凭一次回答错误，不足以把责任归给检索后某个模块。

### 17　[OmniMemBench: Towards Scalable Evaluation of Long-Term Omni-Modal Agent Memory](https://arxiv.org/html/2611.41580v1)

预印本 2026　检索诊断、表 13、表 15

以线索覆盖与条目相关性诊断检索结果，另评估问答表现。

**引用边界**　有助区分线索缺失与使用问题。使用图文子集前还要核对原始媒体、可见性及所需依赖。

### 18　[CrossModalQA: A Cross-modal and Multi-hop Benchmark for Multimodal Retrieval-augmented Generation](https://arxiv.org/html/2609.05518v1)

预印本 2026　表 2，Overall EM

GPT-4o 整体 EM 在无外部证据、只给标准文本、只给标准图像、两者同时给出时分别为 24.3%、49.8%、50.2%、66.1%。

**引用边界**　15.9 个百分点是图文相对仅图的整体 EM 差值，不是记忆使用幻觉降幅。

### 19　[mtRAG: A Multi-Turn Conversational Benchmark for Evaluating Retrieval-Augmented Generation Systems](https://aclanthology.org/2025.tacl-1.36.pdf#page=18)

TACL 2025　问题标注与部分可答定义，PDF 第 18 页

区分完全可答、部分可答和不可答等情形。

**引用边界**　不能把“部分可答”作为新概念。研究价值要落在怎样识别、保留并验证每个有依据的内容上。

### 20　[MQuAKE: Assessing Knowledge Editing in Language Models via Multi-Hop Questions](https://aclanthology.org/2023.emnlp-main.971/)

EMNLP 2023 主会　摘要与任务定义

检验某项知识变化后，依赖该知识的多跳答案能否相应变化。

**引用边界**　可借鉴变更前后的依赖测试。这里不编辑模型或记忆库，只改变对照样本中的一条记录。

### 21　[TACR: A Table Alignment-based Cell Selection Method for HybridQA](https://aclanthology.org/2023.findings-acl.409/)

Findings of ACL 2023　摘要与方法

将问题与表格对齐并定位细粒度单元格，结合表格与文本作答。

**引用边界**　对复试安排表，须比较结构保留良好的表格方法，不能只比整图相似度或一句图像描述。

### 22　[Visual Programming: Compositional Visual Reasoning Without Training](https://arxiv.org/abs/2211.11559)

CVPR 2023　摘要、系统设计

让语言模型生成程序，组合现有视觉模块与操作以完成复杂任务。

**引用边界**　组合可复用组件也能成为研究，但要说清如何组合并验证相对直接复用的附加价值。

### 23　[MMA: Multimodal Memory Agent](https://aclanthology.org/2026.aacl-long.85.pdf#page=4)

AACL-IJCNLP 2026　图 2、来源与时间加权

综合来源可信度、时间衰减和相邻记忆共识，调整多模态证据的影响及拒答。

**引用边界**　可比较按整条记录权重调节与分别核对同条记录中的不同属性。

### 24　[Self-Correction Can Amplify Hallucinations: Fact-Level Repair with Graph-Based Evidence Routing in Multimodal Generation](https://aclanthology.org/2026.emnlp-main.641/)

EMNLP 2026 主会　摘要、方法

分别构造输入观察图和输出陈述图，定位并修复现有回答中的高风险内容。

**引用边界**　图上的局部核验已有先例。对比应指出此处在原回答生成前约束各项依据。

### 25　[Beyond Retrieval: Deterministic Memory Governance with Pairwise Constraints and Certified Repair for Long-Term Language Agents](https://aclanthology.org/2026.aacl-long.246.pdf#page=3)

AACL-IJCNLP 2026　§3，成对约束与集合调整

利用成对的同取同舍、互斥等约束修复候选记忆集合。

**引用边界**　候选集合满足成对约束不自动保证某项结论的全部必要条件共同成立。

### 26　[Investigating Compositional Challenges in Vision-Language Models for Visual Grounding](https://openaccess.thecvf.com/content/CVPR2024/papers/Zeng_Investigating_Compositional_Challenges_in_Vision-Language_Models_for_Visual_Grounding_CVPR_2024_paper.pdf)

CVPR 2024　摘要与引言

将复杂描述拆成指向不同对象的部分，研究属性和关系对视觉定位的影响，并提出组合感知微调方法。

**引用边界**　对齐面临的对象、属性和关系混淆已经有人研究。研究增量要具体说明历史出处如何影响证据用途。
