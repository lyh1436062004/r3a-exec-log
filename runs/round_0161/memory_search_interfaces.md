# 智能体接收的记忆检索结果

范围限于面向应用的记忆检索接口。下列公开文档展示了带可读内容的常规命中结果。

| 接口 | 可读内容 |
|---|---|
| [MemOS Search Memory](https://memos-docs.memtensor.net/api_docs/core/search_memory) | memory_value |
| [Mem0 Search Memories](https://docs.mem0.ai/api-reference/memory/search-memories) | memory |
| [Memobase Search Events](https://docs.memobase.io/api-reference/events/search_events) | event_data 中的事件信息 |
| [Supermemory Search](https://supermemory.ai/docs/llms.txt) | 记忆事实、文本片段或二者 |

没有发现这些接口在常规调用下仅返回向量或 ID 的文档依据。Mem0 的 fields 参数可限制返回字段。仅凭此说明无法确认仅指定 id 时会否保留其他字段。本轮没有调用线上账号实测。

建议 A2 在收到可读记忆或结构化事实时接入。缺少内容的引用不作为事实依据。历史冻结样本统计见 round_0160，无法代表所有系统配置。
