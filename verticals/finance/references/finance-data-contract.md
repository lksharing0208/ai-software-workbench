# 金融数据与证据契约

以下字段是设计/审查时的语义清单，不表示每个现有 API/表都已实现这些字段。必须先核验当前源码与契约。

| 语义 | 需要确认的内容 |
|---|---|
| Instrument | 市场、交易所、证券标识、证券类型、当时有效证券池 |
| Time | trade_date、event_time、market_timezone、data_cutoff/as_of |
| Market data | frequency、adjustment、currency、unit、corporate action |
| Provenance | source/provider、batch_id、revision_id、ingested_at |
| Quality | freshness、coverage、missing_count、sample_count、quality_status |
| Calculation | algorithm_id、parameter_hash、rule_hash |
| Reproducibility | input_snapshot_ref、content_hash、calculation_at |

审查时区分事件发生时间、数据到达时间、可见时间、信号时间和可成交时间。数据修订后需要能解释旧快照与新快照，不允许旧批次覆盖新修订。

现有 API/数据库若使用 rule_version、indicator_version、param_version 等机器字段，必须按当前代码契约保留并正确透传；这些字段不是人类文档的版本声明，不应将其值写入新文档标题或报告。

质量状态可以区分 VALID、STALE、MISSING、CONFLICT、INSUFFICIENT_SAMPLE、SUSPENDED、DELISTED、ERROR 等语义；具体枚举以目标项目为准。
