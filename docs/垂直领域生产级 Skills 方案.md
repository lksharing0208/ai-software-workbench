# 垂直领域生产级 Skills 方案

## 1. 设计原则
垂直领域 = DOMAIN 规则 + Adapter + 专属 Skills + References + Templates + Scripts + 验收门禁。通用研发流程仍由根级 18 个 Skills 承担。领域 Skill 必须有明确触发条件、输入、步骤、输出、证据、停止条件和不适用范围。

## 2. 当前领域
| 领域 | 当前能力 | 处理策略 |
|---|---|---|
| Finance | 12 个金融专业 Skills | 重点建设生产级投资研发能力 |
| Zhida | 项目适配与专属边界 | 复用通用 18 Skills，不复制七阶段流程 |
| Legal | 4 个法律研究/审查 Skills | 保留辖区、时效、官方来源和律师复核边界 |
| Writing | 4 个写作 Skills | 保留研究、起草、事实核查、编辑分工 |
| Short Drama | 4 个短剧 Skills | 保留选题、分集、剧本分镜、连续性审查 |
| Programming | 通用研发 | 不再建立第二套 programming vertical |

## 3. Finance 生产级 Skills
| Skill | 主要职责 | 典型触发 |
|---|---|---|
| finance-trader-expert | 交易场景、PRD/功能清单、交易员 UI/UX 与原型模拟审查 | 需求设计、选股/交易工作流、原型评审 |
| finance-data-validation | 行情/财报/宏观数据来源、时间、单位、复权、修订和质量 | 数据接入、指标/策略前置校验 |
| finance-market-research | 宏观、行业、公司研究及多情景证据 | 市场/行业/个股研究 |
| finance-quant-research | 指标公式、参数、统计口径、样本和可复现性 | 技术指标、量化假设、评分 |
| finance-strategy-design | 股票池、过滤、突破/回踩/再启动状态机、入出场和失效规则 | 新策略或策略重构 |
| finance-strategy-validation | 回测时序、PIT、幸存者偏差、成交模拟、费用滑点和稳健性 | 策略验证、回测审查 |
| finance-scenario-risk | 基准/乐观/悲观情景、触发/失效和风险事件 | 投资研究、交易计划 |
| finance-portfolio-risk | 集中度、相关性、仓位、风险预算、回撤和压力情景 | 组合/账户风险设计 |
| finance-account-ledger-review | 账户隔离、资金/持仓/成交流水、精度、事务、幂等、并发和对账 | Backend 账本、交易、账户模块 |
| finance-mcp-integration | MCP 工具契约、scope、只读/写隔离、分页、内部网关和数据溯源 | MCP 工具或 Backend 接入 |
| finance-trade-review | 计划与实际成交对照、费用/滑点、执行偏差和复盘 | 交易记录、复盘、绩效归因 |
| finance-production-readiness | 数据新鲜度、质量监控、规则版本、回放、迁移/回滚和运行手册 | 生产化评审、上线准备 |

### 3.1 Finance 通用阶段映射
| 通用研发阶段 | 通用 Skill | Finance 领域辅助 |
|---|---|---|
| 勘探 | project-analysis | Finance Adapter / DOMAIN.md |
| 需求 | requirement-analysis | finance-trader-expert、finance-market-research |
| UI/UX | ui-prototype | finance-trader-expert、finance-quant-research、finance-portfolio-risk |
| 概要/详设 | architecture-design / design-detail | finance-strategy-design、finance-mcp-integration、finance-account-ledger-review |
| 设计 Review | design-review | finance-data-validation、finance-strategy-validation、finance-portfolio-risk |
| 实现 | code-implementation | 领域规则作为约束，不替代实现 Skill |
| 代码 Review | code-review | finance-account-ledger-review、finance-mcp-integration、finance-production-readiness |
| 测试/联调 | test-design / service-integration | finance-data-validation、finance-strategy-validation |
| 验收 | acceptance-review | finance-trader-expert、finance-trade-review、finance-production-readiness |
| 交付 | project-delivery | Finance Adapter 与风险门禁 |

### 3.2 Finance 知识包
- DOMAIN.md：金融领域通用硬约束与模块责任。
- adapter.yaml：目标项目仓库、模块、任务目录、模型/客户端、权限与验证命令。
- references/：数据契约、交易制度、策略基线、风险不变量、质量检查清单。
- templates/：需求简报、Feature 审查、交易员 UI 审查、策略规格、验收表。
- scripts/：确定性数据结构/指标/统计校验，说明输入输出、单位、失败码和局限。
- skills/：只放可复用金融专业工作流。

### 3.3 Finance 生产红线
1. 行情/指标/策略证据可追溯到来源、市场、交易日、时区、数据截止时间、单位、复权、修订、算法/参数/规则版本。
2. 缺失、过期、冲突、停牌或样本不足显式表达并 fail-closed；禁止静默填零。
3. 回测核对当时证券池、数据可见时点、信号时点、可成交时点、费用、滑点、涨跌停和流动性；禁止未来函数和幸存者偏差。
4. Front 只调用 Backend；不得直连 MCP，不复制指标、评分、仓位或风控计算。
5. Backend 是用户/工作空间/账户/持仓/交易计划和组合风控权威入口。
6. MCP 提供行情、指标和研究数据，不持有账户/成交账本，不执行委托。
7. 金额精度、舍入、事务、幂等、并发、部分成交、撤单和对账必须可验证。
8. AI 输出区分观测事实、确定性计算、模型推断和建议；不保证收益，不自动下单。
9. 真实数据同步、历史重算、账户/资金写入、交易、生产迁移和发布均单独授权。

## 4. AI 职达领域适配
AI 职达七阶段能力与通用 Skills 映射，不复制第二套需求/设计/实现/Review 工作流。保留四个项目域：kunlun-tenant、kunlun-client、pangu-crm-mgt、zhuanxu-assets。专项边界包括可信用户/租户身份、C 端 ApiResult 与管理端 Result<T>、管理端 Kl Controller 命名、求职追踪状态机、资产额度/冻结/流水/幂等/并发，以及各模块 Java/Spring/SQL 方言。详情见 verticals/zhida/DOMAIN.md。

## 5. Legal / Writing / Short Drama
法律：司法辖区、适用日期、官方来源、条文版本、合同附件、律师复核。
写作：读者/用途、研究来源、事实/观点/推断区分、事实核查和编辑。
短剧：受众/平台/时长、概念、分集节奏、剧本/分镜、连续性、版权和制作可行性。

## 6. 质量与发布
领域 Skills 明确 frontmatter、触发/不触发边界、输入、输出、证据和停止条件；长资料放 references，模板放 templates，确定性处理放 scripts。运行 validate_skills.py；领域脚本需要测试样例。分领域打包，不把所有垂直领域无差别塞入每个客户端。

## 7. 垂直领域同时支持交互式助手与自动化研发

垂直领域资产只维护一份事实源，不为自动化流程复制一套行业知识或专业 Skills。

- 现有 `adapter.yaml` 继续描述交互式 AI 研发助手的领域适配。
- 可选 `automation-adapter.yaml` 描述自动化研发产品入口、独立状态根、执行权限、行业质量门禁和人工门禁。
- 自动化 Adapter 必须显式引用同一领域的 DOMAIN、Skills、References、Templates 和确定性 Scripts。
- 自动化 Adapter 默认关闭；Runtime 未实现、未完成 P0/P1 或未通过领域门禁时不得启用。
- 两种流程各自维护任务状态、ACTIVE_TASK、租约、计划、Review 历史和授权；领域知识与源码事实可以共享。
- 一个行业的自动化实现不能改变其他行业或现有助手的默认流程。
