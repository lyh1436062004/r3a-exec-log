# 三个多模态基准能否复用固定检索结果

2026-12-14 · 论文、官方评测入口与公开数据核查

## 结论

建议先用 Mem-Gallery 验证图文冲突与互补两种机制，用 OmniMemBench 128K 复核跨会话知识更新、错误前提与多跳推理。CrossModalQA 可用于开放域的图文互补实验。当前核查没有确认三者提供可直接重放的完整逐题 Top-K 图文记忆文件。

要区分三种对象。标注线索说明一道题需要哪些证据。实际检索结果记录某个检索器返回了什么以及排名。生成前上下文记录回答模型能看到的文字、媒体和关联关系。评测检索效果需要前两者，但论文可以只发布聚合分数和计算代码。只用标准证据可构造理想证据对照，无法代替含有真实噪声和缺失的检索输出。

## Mem-Gallery

[ACL 2026 论文](https://aclanthology.org/2026.acl-long.1892/) · [公开数据](https://huggingface.co/datasets/Ethan-Bei/Mem-Gallery/tree/main/data/dialog) · [作者代码](https://github.com/YuanchenBei/Mem-Gallery)

[论文附录 A.2 表 6 和 A.3](https://arxiv.org/html/2601.03515#A1.SS2)列出 20 个场景，240 场会话，3,962 轮对话，1,711 道问题。历史对话中的图和问题自带的图是两种不同的输入来源。

| 筛选方向 | 题型与题量 | 筛选时要问的问题 |
| --- | --- | --- |
| 冲突与过期 | KR 知识修订 81，CD 冲突检测 81 | 是同一对象的同一属性吗？旧状态和当前状态是否都能从候选中读出？图片是否参与修订或冲突？ |
| 互补与联合推理 | VR 视觉推理 174，MR 多实体推理 206 | 单独看图或看文字能否得到唯一答案？图在当前问题里还是历史记忆里？ |
| 时间和拒答对照 | TR 时间推理 123，AR 拒答 184 | 回答哪个时点？证据缺失时是否应当拒答？ |
| 其他 | FR 事实检索 219，VS 视觉检索 306，TTL 测试时学习 337 | 按研究需要抽取辅助对照。 |

[论文附录 A.7 图 17、18](https://arxiv.org/html/2601.03515#A1.SS7)给出两种不同失败。UniversalRAG 找到了犬种相关对话，却没有把犬种和图片对应好。另一个例子中用户更新了喜欢的犬种，有的系统还在使用旧偏好，有的系统虽更新了文字仍未正确识别图片。前者有助于分析检索完成后的证据运用，后者还需排查存储更新、检索和视觉识别。

### 抽查原始标注

在[犬类研究场景的问答文件](https://huggingface.co/datasets/Ethan-Bei/Mem-Gallery/blob/main/data/dialog/Dog_Behavior_Research_Academic_Life.json)中，两道 VR 题问的都是图中的狗与 Milo 是否同品种，标注线索都是 D1:1 至 D1:4。题图 QA_IMG_001.jpg 的答案为是，QA_IMG_003.jpg 的答案为否。可以主动给这两道题相同的历史候选，测试回答是否随题图变化。原始检索也接收题图，因而相同的线索集合并不保证两次实际召回相同。保存结果时用场景、题目序号和题图标识共同区分样本。

同一文件中的一条 KR 问的是人物情绪变化，标注指向 D4:1、D4:14、D4:15，三轮均为文本。不能将所有 KR、CD 直接计入跨模态冲突样本。只变题图可检测视觉敏感性，还需另做替换文字、核验局部事实的对照，才能判断证据协同情况。

[评测入口](https://github.com/YuanchenBei/Mem-Gallery/blob/a93959e1e978a6a7d77798ae92c2ffe41c538c62/benchmark/run/run_bench.py#L660-L756)先取 memory_context，再调用回答模块。开启 --eval_retrieval_metrics 和 --save_results 时会记录 retrieved_ids 与 clue。部分记忆方法无法提供 ID，结果可能为空。现有结果结构不保留完整 memory_context 和题图，重放前要另存原始输入关联。

## OmniMemBench

[论文表 6](https://arxiv.org/html/2611.41580#A2.SS3) · [数据卡](https://huggingface.co/datasets/jshmsjh/OmniMemBench) · [官方代码和格式](https://github.com/jshmshijh/OmniMemBench#data-format)

- 文本、图片、音频、视频构成多轮历史。128K 覆盖 103 个角色、2,719 题。256K、512K、1M 各复用 51 位角色的 1,312 题。四档合计 6,655 个评测实例，跨长度实验应按相同题目配对。
- 128K 中 UPD 更新 340 题、ADV 错误前提 347 题、MH 多跳 547 题、CR 因果 323 题、TR 时间 375 题、REF 拒答 165 题、SH 单跳 315 题、SUM 总结 307 题。根据[附录表 17](https://arxiv.org/html/2611.41580#A5.SS3)，涉及图像证据的 1,414 题与其他模态可重叠。仅做图文时还需剔除必需音频或视频的题，再核验文字和图是否都必需。
- 线索覆盖率 CC 衡量标准线索中多少被返回内容支持。条目相关率 ER 衡量返回条目中有多少与标准线索相关。不同长度下的额外干扰主要用于扩大上下文，不能视作自然的冲突标注。
- [运行入口](https://github.com/jshmshijh/OmniMemBench/blob/6c7b8446c40756decc3b8293dafda8c242c3bb34/benchmark/run_bench.py#L731-L781)能写出 retrieved_ids、retrieved_texts、clue 和 clue_texts。[检索评审](https://github.com/jshmshijh/OmniMemBench/blob/6c7b8446c40756decc3b8293dafda8c242c3bb34/omnimembench/engine/evaluate/evaluation.py#L814-L867)使用文本字段。因此即使 CC 达到 1，也要单独检查媒体是否实际交给回答器，关键视觉细节是否在场。
- [附录 F.3](https://arxiv.org/html/2611.41580#A6.SS3)中图片已送达，但模型把紫色旗杆认成灰色。它提示我们要把感知失败和跨模态组合失败分开。原始媒体需按[官方说明](https://github.com/jshmshijh/OmniMemBench/blob/main/scripts/rebuild_multimodal/README.md)重建，可按样本选择。本轮未取得这套数据的单条原始 JSON 正文，字段核查依据官方格式、论文、数据卡和代码。

## CrossModalQA

[论文](https://arxiv.org/abs/2609.05518)含 1,863 道开放域问答，覆盖图到文、文到图、图文图、多图交集与图片集合推理。[附录 B](https://arxiv.org/html/2609.05518#A2)为每题区分标准证据 ID 集合与检索器返回的有序列表。正文报告 Recall@5、Recall@10、Precision@5 和 Hit@5。[表 2](https://arxiv.org/html/2609.05518#S4)另设标注文字、图片和联合证据对照。未核实作者公开了逐题排序文件。开放域实验可以测试互补推理，在缺少个人记忆时间线时无法直接评估旧状态是否仍适用。

## 推荐的固定检索实验

1. 每题使用同一版本的既有检索器运行一次。在检索返回、调用回答器之前保留原始候选及顺序、来源 ID、时间、文字、历史媒体指针和配对关系。单独保存问题和题图。记录实际送达的媒体形式与失败状态。
2. 每道题分别重放原始输入、仅冲突裁决、仅互补组合、同时启用。共享该题的候选、预算、回答器与生成参数。配对换图实验另作标记。
3. 离线标注证据是否齐全，冲突题报告过期值采纳率，互补题报告无依据组合断言率，另列正确、遗漏和拒答。将未召回、没有把图送给模型、视觉误读分开报告。标准答案、标准线索和证据链不送入被测控制器。
4. 两套记忆基准的题量是候选池规模。未清洗前不把它们作为过期图文错绑或协同幻觉的样本数。本轮未执行检索或模型评测，未变更记忆库、检索器或主项目文件。
