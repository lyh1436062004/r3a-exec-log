# 多模态检索返回的记忆结构与图文归属

2026-12-14

## 哪一层能看到哪些信息

存储时可以把事件当作图节点，把同轮文字和图片放在这个节点里。检索可以沿时间或语义边扩展。到了回答模型之前，框架往往只传递入选节点的内容。要判断图文能否错绑，需要分别核查节点内部的附件归属、记录间的事件关系、模型实际接收的文字与图片。

| 观察位置 | 已核实的返回结构 | 对使用资格判断的影响 |
| --- | --- | --- |
| 向量检索函数 | [Mem-Gallery](https://github.com/YuanchenBei/Mem-Gallery/blob/a93959e1e978a6a7d77798ae92c2ffe41c538c62/benchmark/memengine/function/MultiModalRetrieval.py#L86-L114) 与 [OmniMemBench](https://github.com/jshmshijh/OmniMemBench/blob/6c7b8446c40756decc3b8293dafda8c242c3bb34/omnimembench/engine/function/MultiModalRetrieval.py#L88-L116) 默认返回有序内部索引，开启 with_score 时同时返回分数。 | 内部索引、对话轮次 ID、图片 ID 需要分别记录。 |
| 图检索选中节点后 | [Mem-Gallery NGMemory](https://github.com/YuanchenBei/Mem-Gallery/blob/a93959e1e978a6a7d77798ae92c2ffe41c538c62/benchmark/memengine/operation/Recall.py#L800-L822) 与 [AUGUSTUS](https://github.com/YuanchenBei/Mem-Gallery/blob/a93959e1e978a6a7d77798ae92c2ffe41c538c62/benchmark/memengine/operation/Recall.py#L1037-L1059) 按选中节点取出记忆内容，调用格式化函数。 | 选中节点依次进入列表，遍历路径和边权没有随列表传出。 |
| 组装多模态上下文 | [Mem-Gallery 的返回值](https://github.com/YuanchenBei/Mem-Gallery/blob/a93959e1e978a6a7d77798ae92c2ffe41c538c62/benchmark/memengine/function/Utilization.py#L107-L128)为条目列表，每条有 text、image、timestamp、dialogue_id。[OmniMemBench](https://github.com/jshmshijh/OmniMemBench/blob/6c7b8446c40756decc3b8293dafda8c242c3bb34/omnimembench/engine/function/Utilization.py#L89-L134)还可保留 audio 和 video。 | 图片槽可为空。OmniMemBench 的描述模式将媒体标识及描述并入文字，原始媒体字段置空。 |
| 送入回答模型 | [Mem-Gallery](https://github.com/YuanchenBei/Mem-Gallery/blob/a93959e1e978a6a7d77798ae92c2ffe41c538c62/benchmark/run/run_bench.py#L276-L297) 与 [OmniMemBench](https://github.com/jshmshijh/OmniMemBench/blob/6c7b8446c40756decc3b8293dafda8c242c3bb34/benchmark/run_bench.py#L317-L353) 逐条构造文本和媒体内容。原图模式下有图片的记录按文字、图片标识和图片组织。 | 记录内的图片归属在构造输入时仍被使用，模型收到的内容块与内存中的完整字典有区别。 |

### 一个简化的结构示意

以下内容为构造示例，字段取自 Mem-Gallery 公开代码。

```json
[
  {"dialogue_id":"D8:2","timestamp":"2026-08-03","text":"这是今天重新布置的书桌。","image":{"img_id":"I8","path":"aug.jpg","caption":"书桌上有一盏蓝灯。"}},
  {"dialogue_id":"D7:1","timestamp":"2026-07-08","text":"上次拍的书桌。","image":{"img_id":"I7","path":"jul.jpg","caption":"书桌上有一盏白灯。"}}
]
```

[原始对话转换](https://github.com/YuanchenBei/Mem-Gallery/blob/a93959e1e978a6a7d77798ae92c2ffe41c538c62/benchmark/run/run_bench.py#L453-L528)将同轮文字及图片信息放入同一记录，时间取自会话日期。若一轮给出图片列表，该入口取第一张。会话日期不能直接当成拍摄时间或事实有效时间。图中的[时间相邻或语义相似边](https://github.com/YuanchenBei/Mem-Gallery/blob/a93959e1e978a6a7d77798ae92c2ffe41c538c62/benchmark/memengine/operation/Store.py#L340-L395)也不能单独证明图片属于另一个节点里的那句话。

### 容易混淆的两处差异

1. [OmniMemBench NeuralGraph](https://github.com/jshmshijh/OmniMemBench/blob/6c7b8446c40756decc3b8293dafda8c242c3bb34/omnimembench/engine/operation/Recall.py#L726-L750) 先记录用于评测的候选 ID 和文字，再按可选的 context_topk 截取下发的记录。设置较小上限后，评测命中八月图所在记录与模型实际看到八月图是两件事。
2. [CrossModalQA 附录 B](https://arxiv.org/html/2609.05518#A2)按文本文章和图片等证据项的有序 ID 计算检索指标。该定义没有规定回答端必须收到成对图文或完整知识图。

## 其他系统如何处理图和层级

- [GraphMemix 附录 A.4–A.5](https://arxiv.org/pdf/2608.26983#page=17)在候选图中筛选节点和可信关联，按树的根和广度优先顺序展开。回答模型收到有序的证据块，带排名、记忆 ID、来源、模态、文字及选中的媒体。
- [MemDreamer 表 2](https://arxiv.org/pdf/2606.07512#page=6)是长视频领域的层级图记忆实例。不同工具可返回父事件、子事件、局部子图和显式关系边。输出粒度由工具接口决定。
- [MIRIX 第 3.2 节](https://arxiv.org/html/2507.07957#S3.SS2)从多个记忆组件检索并按来源标记内容，注入系统提示。它展示了按记忆类型分组的另一种形式。

## 与检索后控制器的关系

先固定原始候选顺序、轮次和媒体标识、可用的时间及关系元数据，再保存实际发给模型的上下文。对于七月和八月的两张图，检查原始记录的配图、最终呈现及生成答案三处。若图文一直正确配对，回答却引用七月内容，应单独核验视觉识别、时间理解和错误引用。只有出现可观察的关联变化才能定位组装错绑。跨轮的“上周发的那张图”则需要另行核实文字指向哪一个事件。优先利用现有记录，不强制从库里重查关系或修改检索流程。

以上为论文与固定提交的静态源码核查，未执行模型推理。公开实现所描述的结构不能直接推广至所有记忆系统。
