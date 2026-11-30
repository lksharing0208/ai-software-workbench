# 使用通用 Skills 生成垂直领域的教程

## 目标
从稳定的通用研发核心扩展专业领域能力。新增领域时不复制主控、需求、架构、代码实现、Review、测试和交付流程，只增加该领域不可替代的事实、专业判断、专属检查和验收标准。

## 第一步：定义领域边界
回答：领域服务哪些项目/用户？哪些事实必须来自真实项目/权威资料？领域关键业务流程和决策是什么？哪些高风险动作必须停止并人工确认？哪些通用 Skills 已能完成，哪些专业能力确实缺失？输出 DOMAIN.md，区分领域规则和单一项目规则。

## 第二步：建立 Adapter
从 projects/adapter-template.md 复制到业务仓库，声明 project_id、vertical_domain、仓库/模块、领域知识源/版本/负责人、启用 Skills、默认模式、模型/客户端、工具权限、测试和验收入口。没有核验的路径/接口/字段写 UNKNOWN。

## 第三步：映射通用 Skills
| 通用能力 | 领域扩展方式 |
|---|---|
| project-analysis | 提供领域模块图、术语、关键调用链 |
| requirement-analysis | 提供领域场景、规则、专家角色和验收字段 |
| ui-prototype | 提供领域页面检查清单和关键异常状态 |
| architecture/design-detail | 提供领域数据模型、状态机、边界和风险 |
| design-review/code-review | 提供领域专项审查 Checklist |
| test-design/service-integration | 提供领域测试数据、契约和运行限制 |
| acceptance-review | 提供领域任务脚本、验收标准和人工签署 |
| human-gate | 提供领域高风险暂停条件 |
| project-delivery | 提供领域交付证据和归档要求 |

## 第四步：只创建真正缺失的领域 Skills
新 Skill 必须有唯一稳定 ID、清楚的 name/description、触发与不适用场景、必需输入和可信来源、可执行步骤、结构化输出、证据要求、停止/人工门禁和通用 Skills 调用关系。不要为每个领域角色都创建全能 Agent；优先把角色作为领域 Skill 的职责视角，复杂领域才拆成多个独立专业 Skills。

## 第五步：按需拆分资源
- references：领域规范、参数、数据契约、法规、状态机等长资料。
- templates：需求简报、审查表、验收单等重复格式。
- scripts：确定性、可复现的计算/校验/转换；不能替代专业判断。
- assets：真正会出现在生成产物中的文件。
避免同一规则重复写在 DOMAIN.md、SKILL.md 和 README。

## 第六步：建立领域门禁
定义输入材料完整性、专业规则/证据校验、独立审查、运行验证、领域业务验收和关键风险人工确认。领域 AI 专家意见不等于真实专业人员签署。

## 第七步：接入路由与校验
在 verticals/<domain>/adapter.yaml 声明领域入口，在 skills/intent-router/references/routes.yaml 登记路由。validate_skills.py 校验 Skill 元数据、ID 唯一性、DOMAIN.md 和 Adapter 文件。

## 第八步：打包和客户端适配
运行 scripts/package_clients.py，分别生成通用包与领域包。客户端是否原生支持 Skill 目录、插件清单、子 Agent 或 MCP，必须根据当前官方能力核验。网页端不具备仓库/终端权限时用任务接力，不宣称自动实施。

## 第九步：做一个垂直切片验收
选择真实业务场景，跑通需求 → 领域专家评审 → 功能清单 → UI/原型 → 设计 → 实现 → 独立 Review → 测试/联调 → 领域验收 → 交付。记录误触发、返工、遗漏异常场景、证据缺口和重复加载。

## 示例：金融领域
- requirement-analysis 负责需求规格。
- finance-trader-expert 负责交易场景、交易规则和交易员 UI/UX 审查。
- finance-quant-research 负责指标公式和统计口径。
- finance-portfolio-risk 负责组合/账户风险约束。
- ui-prototype 负责页面与交互原型。
- finance-data-validation 负责行情和指标证据。
- design-review/code-review 负责独立审查，加载 Finance Checklist。
- finance-strategy-validation 负责回测时序与成交约束。
- finance-production-readiness 负责数据新鲜度、监控、回放和回滚审查。

由此获得金融专业能力，而不复制 finance-requirement、finance-architecture、finance-code-review 的通用阶段副本。

## 标准参考
- Agent Skills 规范：https://agentskills.io/specification
- Agent Skills 客户端接入指南：https://github.com/agentskills/agentskills/blob/main/docs/client-implementation/adding-skills-support.mdx

规范定义 SKILL.md 元数据和资源组织；Skill 的安装位置、发现方式、模型身份、工具授权和执行能力仍由各客户端分别决定。
