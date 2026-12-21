# 面向不同检索接口的 A2 输入边界建议

按每条命中的实际内容选择处理方式。一个响应内可以同时出现有正文和无正文的记录。

| 输出 | 可核查的实例 | 接入建议 |
|---|---|---|
| 可读文档 | [LangChain Retriever](https://docs.langchain.com/oss/python/integrations/retrievers) | 解析已返回的文档，保留来源和字段对应关系。 |
| 事实、图关系或摘要 | [Zep](https://help.getzep.com/searching-the-graph) | 字段明确时直接映射。用自然语言表达的关系仍需事实提取。 |
| 部分命中缺少正文 | [ClickHouse Loom](https://github.com/ClickHouse/loom/blob/main/docs/concepts/retrieval-and-ranking.md) | floor_mode 设为 ids_only 时，低于相似度阈值的命中正文为空。可标识结果不一定包含证据。 |
| 标识符列表 | [Gmail messages.list](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/list) | 通用应用检索实例。按查询返回消息和会话编号，获取正文需要另一个调用。 |
| 潜在向量 | [SkillMem](https://arxiv.org/html/2610.37935v1) 和 [xRAG](https://arxiv.org/abs/2405.13792) | 论文展示的是模型消费向量的机制，不代表公开的记忆搜索 API 只返回向量。文本 A2 需要上游提供相应的可读证据。 |

建议在两级事实解析前检查每条命中是否提供可解释内容。引用或向量本身不构成可核验的事实。记录缺失原因并交由上游按原有接口约定处理，避免额外扩大 A2 的证据范围。对照实验在相同访问权限下固定同一份输入。保留缺失统计，不将其当作无关、失效或反证。当前方案尚未测试所有接口。
