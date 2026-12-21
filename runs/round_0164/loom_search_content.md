# ClickHouse Loom 最终搜索接口的正文可见性

[Loom 的接口参考](https://loom.clickhouse.com/docs/reference/operations/memory)将 memory.search 的 bodies 默认值列为 full，也可以指定 none。具体请求应核对命名空间默认设置及实际回包。记忆正文和原始对话全文属于不同内容。

[检索与排序](https://loom.clickhouse.com/docs/concepts/retrieval-and-ranking)说明了另一项设置。floor_mode 默认为 readmit，设为 ids_only 时，低于相似度门槛而仍保留的命中正文为空。该规则不要求所有命中都省略正文。另见[搜索说明](https://loom.clickhouse.com/docs/features/memory/search-and-ask)。

在固定证据的对照实验里，A2 只解析同批可见证据。另行读取正文会增加可见信息，若需改变配置，应在冻结前统一处理。仅核对官方文档，未测试特定部署。
