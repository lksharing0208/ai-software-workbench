# AI Finance 项目边界核对清单

- 从 Adapter 核验 Frontend、Backend、MCP、Specs 的真实仓库名、路径、分支和提交。
- Frontend 通过 Backend API 访问业务数据，不直连 MCP；不复制金融计算逻辑。
- Backend 持有用户/工作空间/账户/持仓/交易计划和风险权威逻辑。
- MCP 持有市场数据、指标、策略筛选和研究证据，不持有账户账本、不下单。
- MCP 工具层不得绕过 application/domain 边界直接写 SQL 或直连供应商。
- 内部凭证仅服务端持有；核验认证、scope、toolset、路径/方法白名单、超时和 fail-closed。
- Specs 是策略、数据、接口和验收基线；代码与 Specs 冲突时记录差异并请求确认。
- 不以目录名推断实际存在的 UI 工程、服务或数据库；不以历史摘要代替当前源码。
