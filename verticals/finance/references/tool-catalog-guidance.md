# Finance MCP 工具目录核验指南

以下工具名来自现有金融研发资料，只能作为检索线索；每次任务必须在当前环境重新读取实际 MCP 工具注册、输入/输出 Schema、scope 和服务版本。工具不存在、改名或权限不符时标记 UNKNOWN，不猜测参数。

| 业务目的 | 历史工具名线索 | 核验重点 |
|---|---|---|
| 数据就绪度 | get_data_status | 目标交易日、覆盖、新鲜度、质量和证券池 |
| 证券解析 | resolve_security | 市场、交易所、证券代码和唯一标识 |
| K线查询 | get_kline / get_index_kline | 频率、复权、时间范围、单位和分页 |
| 指标证据 | get_indicator_evidence / get_indicator_outcome_evidence | 算法/参数版本、输入快照、质量状态 |
| 行情修订 | get_market_bar_revisions | revision_id、可见时点和历史快照 |
| 策略候选 | get_strategy_candidates | 交易日、规则版本、状态、排序和分页 |

同步、快照写入、历史重算、策略写入、账户或交易路径属于独立操作。默认只读；只有任务明确授权后才能执行。调用结果必须保留环境、服务版本、时间、请求 ID、脱敏结果和实际状态。
