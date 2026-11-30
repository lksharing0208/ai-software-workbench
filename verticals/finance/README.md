# Finance Vertical Pack

AI 金融投资研发助手领域扩展包。通用研发链路由根级 skills/ 承担；本目录只提供金融业务事实、专业审查和金融专项门禁。

## 加载顺序
1. 读取 DOMAIN.md 与 adapter.yaml。
2. 核验目标项目最新 Specs、AGENTS、源码和多仓调用边界。
3. 按任务加载一个主通用 Skill，再加载 1–2 个相关 Finance Skills。
4. 需求/功能/UI 任务优先 finance-trader-expert；量化/策略任务按需加载 quant/strategy Skills；账户/MCP/生产任务加载对应专项 Skills。
5. 所有数据、策略、账户和风险结论都必须保留来源、时点、版本和证据。

Finance Skills 见 skills/；生产级设计见 docs/垂直领域生产级 Skills 方案.md。
