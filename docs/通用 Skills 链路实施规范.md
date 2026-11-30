# 通用 Skills 链路实施规范

## 1. 目标
建立跨项目、跨客户端的单一通用研发流程：一个主控、一个意图路由、18 个通用 Skills、统一任务状态和质量门禁。垂直领域只提供业务事实与专业判断，不复制通用研发阶段。

## 2. 通用 Skills 清单
| Skill | 职责 | 阶段 |
|---|---|---|
| ai-rd-workflow | 唯一主控、模式、任务状态、门禁与恢复 | 全流程 |
| intent-router | 自然语言意图映射一个主 Skill | 全流程 |
| project-analysis | 工程勘探、调用链、Bug 根因证据 | 勘探 |
| requirement-analysis | 需求、场景、功能、规则、验收 | 需求 |
| ui-prototype | UI/UX、页面、交互、原型 | 产品设计 |
| architecture-design | 模块职责、架构、依赖、数据流 | 概要设计 |
| design-detail | 可实施规格、状态、异常和兼容 | 详细设计 |
| design-review | 独立审查需求覆盖与设计正确性 | 设计门禁 |
| api-design | API/RPC、DTO、权限、幂等与兼容 | 详细设计 |
| database-design | DDL、SQL、索引、事务、迁移 | 详细设计 |
| code-implementation | 按确认设计实现 | 实现 |
| code-refactoring | 保持业务语义的结构优化 | 实现 |
| code-review | 基于真实 Diff 的独立静态审查 | 代码门禁 |
| test-design | 测试策略、用例、执行证据 | 测试 |
| service-integration | 授权服务调用与跨服务联调 | 集成 |
| acceptance-review | 独立需求/业务验收 | 验收 |
| human-gate | 缺事实、重大取舍和高风险暂停 | 门禁 |
| project-delivery | 交付、归档、Git 与发布准备 | 交付 |

## 3. 标准链路
~~~text
自然语言 + 研发模式
  -> 项目/领域识别与真实基线
  -> 需求澄清与功能清单
  -> UI/UX 原型（适用时）
  -> 概要设计 -> 独立设计 Review
  -> 详细设计 -> 独立设计 Review
  -> 实现/重构 -> 独立代码 Review
  -> 修复与最新 Diff 复审
  -> 测试 + 授权服务联调
  -> 独立验收
  -> 交付、归档和复盘
~~~

单项任务只执行适用阶段；跨阶段任务按顺序推进。设计语义变化返回设计门禁；实现变更使受影响的 Review、测试和验收失效。

## 4. 角色与职责
| 角色 | 职责 |
|---|---|
| Coordinator | 意图/项目/阶段/模型/权限和恢复 |
| Product Analyst | 需求、Feature、优先级和验收 |
| UI/UX Designer | 信息架构、交互、状态和原型 |
| Architect | 模块边界、数据流、接口和风险 |
| Implementer | 唯一主写者，按批准设计修改 |
| Reviewer | 对未参与编写的产物独立审查 |
| Tester | 测试设计和实际执行证据 |
| Integrator | 授权环境服务调用、契约和联调 |
| Acceptance Reviewer | 需求到真实结果独立验收 |
| Gatekeeper | 缺事实、重大决策和高风险暂停 |
| Delivery | 归档、提交检查、未验证项与交付 |

角色是职责标签，不是独立插件或必须独立 Agent。辅助角色只在任务确实需要时调用。

## 5. 任务分级与上下文
- S0：简单问答，不加载 Skills。
- S1：一个主 Skill。
- S2：一个主 Skill + 必要辅助 Skill，通常不超过 3 个。
- S3：跨阶段任务，渐进加载、阶段门禁。
- L1–L4：风险等级独立于复杂度；资金、身份、权限、数据迁移和生产变更提高审查等级。

先读取任务与项目 Adapter，再读取当前阶段 Skill、相关 references、真实 Diff/调用链。不得一次性加载所有领域和全仓文件。

## 6. 模型与客户端模式
- HYBRID：GPT 与 Gemini 按阶段分工。
- GPT_FULL：所有阶段仅 GPT；同引擎不同模型交叉审查。
- GEMINI_FULL：所有阶段仅 Gemini；同引擎不同模型交叉审查。

产物记录作者模型集合。审查者必须未参与被审产物编写；新会话、不同客户端名称不代表不同模型。无合格审查者或模型身份无法核验时暂停/人工审查。网页端、Codex、Antigravity 的文件、网络和执行能力必须分别核验。

## 7. 统一任务状态
任务：PENDING、RUNNING、WAITING_INPUT、WAITING_APPROVAL、PAUSED、FAILED、COMPLETED、CANCELLED。
阶段：NOT_STARTED、IN_PROGRESS、READY、NEED_INPUT、NEED_DECISION、WAITING_HUMAN、REVISE、PASS、COMPLETED。

每次阶段切换记录产物、证据、作者、Reviewer、未验证项和唯一 next_action。PASS 只表示该阶段通过，不代表全任务完成。

## 8. 质量门禁
- G1 需求：目标、范围、用户场景、Feature ID、验收标准明确。
- G2 UI/UX：页面、交互、异常状态与需求追踪完整（适用时）。
- G3 设计：概要/详设通过独立 Review，契约与数据边界明确。
- G4 代码：最新 Diff 无未关闭 P0/P1，修复后复审。
- G5 验证：测试、服务调用和实际结果有证据；未执行必须标注。
- G6 验收：需求到真实结果可追溯，必要人工签署完成。
- G7 交付：文件、提交、风险、未验证项和归档完整。

## 9. 删除重复能力的规则
通用需求/架构/实现/Review/测试/交付只能维护在根级 skills。垂直领域不得再创建一份通用 Coordinator、Code Review 或 Test Plan；应提供领域检查清单和专业证据规则，由通用 Skill 调用。
