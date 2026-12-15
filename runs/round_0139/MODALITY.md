# A2 对照实验中的数据模态

截图有七行，PersistBench 的跨域失误率与迎合失误率来自同一数据集，共六个不同数据集。

| 数据集 | 原始数据 | Round 0138 实测输入 |
| --- | --- | --- |
| MemSyco-Bench | 单模态，文本对话、用户偏好和记忆 | 历史对话与记忆条目的文本。[数据卡](https://github.com/XMUDeepLIT/MemSyco-Bench/blob/main/data/README.md) |
| PersistBench | 单模态，文本记忆与文本问题 | 同一格式分别评估跨域失误和迎合。[官方输入格式](https://github.com/ivaxi0s/PersistBench#input-format) |
| MemTrapBench | 单模态，文本多轮对话 | 历史消息内容与最终问题。[官方数据格式](https://github.com/zjunlp/MemTrapBench#benchmark-json-shape) |
| LongMemEval-Oracle | 单模态，文本证据会话 | 在 Oracle 证据会话中检索文本发言，共 500 题。[官方数据格式](https://github.com/xiaowu0162/LongMemEval#-dataset-format) |
| LoCoMo | 多模态，文本对话和图片 | 单模态文本问答，读取日期、说话人和 `text`，不读取 `img_url` 或 `blip_caption`。1,986 题。[发布格式](https://github.com/snap-research/locomo) |
| FactConsolidation 单跳 | 单模态，带序号的文本事实 | 文本事实与文本问题，共 400 题。[MemoryAgentBench 原论文 §3](https://openreview.net/pdf/2b14e3fecd25cd9511348c6a9ad470c2a2161634.pdf#page=5) |

[LoCoMo 原论文 §5](https://aclanthology.org/2024.acl-long.747.pdf#page=6) 的问答和事件总结用图片说明替换图片，原图用于多模态对话生成。Round 0138 使用 [`external_data.py` 的 `loc()`](https://github.com/lyh1436062004/r3a-exec-log/blob/4934120b470aaf36c8c9ec09234720469ee623fc/runs/round_0138/%E8%84%9A%E6%9C%AC/2.0-%E4%BF%AE%E5%A4%8D%E7%89%88/a2_cross_eval_v2/external_data.py#L89-L102)，读取对话正文，图片说明字段也未单独拼接。截图中的全部 A2 结果均对应文本输入，适用于文本记忆评估。

本次核对使用论文、官方数据格式和现有加载器。没有运行新的模型实验。
