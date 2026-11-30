# AI 金融投资研发助手 — 自动化全链路实施升级计划

> 适用范围：AI Software Workbench 通用研发能力，以及通过项目 Adapter 扩展的 AI 金融投资研发助手、AI 职达研发助手和其他业务项目。
> 文档性质：升级实施规范与计划，非已实现功能清单。本文不改变现有客户端权限、业务代码或发布策略。

## 1. 目标与现有基线

用户只选择研发模式并输入自然语言；研发协调器自动识别项目、任务意图、风险、阶段、角色、Skill、客户端、模型、思考等级和交付要求，组织设计、实施、独立评审、服务调用、测试、验收与归档。不能直接执行的阶段生成可恢复的接力任务，而非宣称已完成。

工作台以 [AGENTS.md](../AGENTS.md)、[研发协调器](../skills/ai-rd-workflow/SKILL.md)、[主控配置](../skills/ai-rd-workflow/references/manifest.yaml)、[意图路由](../skills/intent-router/references/routes.yaml) 为入口。当前根级有 15 个 Skills、客户端分发、项目适配器模板及任务/检查点/审查/交付模板。延续 [工作流](workflow.md)、[资料存储](storage.md)、[项目接入](project-onboarding.md) 和 [发布回滚](release-and-rollback.md)，不复制新的主控或任务状态源。

依据已读取的金融插件（`finance-dev-coordinator` 等 8 个 Skills）与 AI 职达插件（`ai-zhida-dev-workflow` 及七个阶段 Skills），抽取共性：真实源码优先、按需加载、项目规则隔离、唯一写者、独立评审、P0–P3 门禁、任务恢复、证据交付。领域插件现有显式指定执行引擎时默认异引擎评审；升级后的单引擎全链路模式改为同引擎不同模型评审，必须同步修改相应规则和分发产物。静态 Review 不扩大为执行权限。

## 2. 唯一用户入口

| 模式 | 可用引擎 | 实施 | 独立评审 |
|---|---|---|---|
| HYBRID / 混合引擎研发 | GPT + Gemini | GPT 主导设计，Gemini 主导代码、修复、联调与测试 | 设计由 Gemini 审查；代码、运行证据由 GPT 审查 |
| GPT_FULL / GPT 全链路研发 | 仅 GPT | Sol + Astra | Sol 与 Astra 相互审查各自未编写的交付物 |
| GEMINI_FULL / Gemini 全链路研发 | 仅 Gemini | Neon + Carbon + Hydrogen | 从未参与被审交付物的同引擎不同模型中选取 |

示例：

```text
【混合引擎研发】
从 0 到 1 重构指标选股模块，完成产品设计、UI 原型、系统设计、开发、联调与验收。
```

```text
【GPT全链路研发】
修复当前项目的账户查询权限问题，核对调用链并完成独立评审与回归。
```

```text
【Gemini全链路研发】
新增求职追踪页面功能，复用现有接口和组件，完成开发与验收。
```

支持自然语言同义表达；模式未指定时沿用当前任务 checkpoint，其次项目已配置默认模式，最后工作台默认 HYBRID。恢复不得默默改变模式。用户可显式修改范围或指定模型作为高级覆盖，但不得越过模式、权限及独立性门禁。普通任务只需模式和需求；项目无法定位、真实基线缺失或存在重大决策时才请求必要输入。/plan 仅勘探和规划；单项 Review 不自动写代码。既有「双引擎:实现/审设计/审代码/收口」接力语义保留，按任务模式解析，而不是强制双引擎。

## 3. 角色与职责

| 角色 | 职责 | 边界 |
|---|---|---|
| AUTO / COORDINATOR | 意图、项目、风险、阶段、模型、权限和检查点 | 不代替阶段审查签署 PASS |
| PRODUCT | 需求、PRD、功能清单、业务流程、验收 ID | 不写生产代码 |
| UI_UX | 页面、交互、异常状态、设计规范、可交互原型 | 原型不是生产实现 |
| ARCHITECT / DETAIL_DESIGN | 架构、接口、数据、状态、事务、兼容与回滚 | 契约冻结后变更必须重新审查 |
| DESIGN_REVIEW | 产品、原型、概要、详细设计独立审查 | 只读被审对象 |
| DEVELOPER | 任务拆分、代码实现、缺陷修复、自检 | 同批文件唯一主写者 |
| CODE_REVIEW | 真实 Diff、调用链、P0–P3 Findings | 静态只读，不执行测试或改业务源码 |
| INTEGRATION | 授权环境启动、HTTP/MCP/其他接口联调 | 不隐式授权生产或数据写入 |
| TESTER | 测试计划、用例、执行及回归证据 | 未执行不得报告通过 |
| VALIDATOR | 独立业务验收、契约及实际结果校验 | 不复用实施者自评作为验收 |
| DELIVERY | 证据汇总、提交检查、归档、交付 | Git/发布按授权单独控制 |
| GATEKEEPER | 缺输入、重大取舍、风险、权限与恢复 | 暂停下游直到满足条件 |
| FULL | 完整任务的编排入口 | 不是额外的万能执行 Skill |

角色是职责标签，Skill 是执行规范，模型与客户端是执行资源。一个阶段只有一个主 Skill，辅助按需加载；角色不等于插件或新 Agent。S0 直接解释，S1 单能力，S2 分阶段且通常不超过 3 个 Skills，S3 渐进加载及质量门禁。风险 L1–L4 与任务复杂度 S0–S3 分开；风险决定审查强度，复杂度决定编排范围。

金融投资项目在 Adapter 中增加领域角色，不把它们强制加入所有项目：

| 领域角色 | 责任 | 参与阶段 |
|---|---|---|
| TRADER_DOMAIN_EXPERT / 专业交易员 | 真实交易场景、策略可执行性、交易决策流程、实盘异常与操作体验 | 需求发现、功能清单、策略规则、UI/UX、原型模拟验收 |
| QUANT_RESEARCHER / 量化研究员 | 指标公式、参数、统计口径、策略证据、回测与样本有效性 | 需求规则、功能清单、数据与指标设计、验收 |
| RISK_EXPERT / 风控专家 | 仓位、风险预算、止损、账户约束、交易前检查与异常保护 | 需求、功能、交易计划、风控交互、验收 |
| HUMAN_TRADER / 真实交易员确认人 | 对关键交易规则、实盘场景和产品可用性作人工确认 | 关键业务决策、需求冻结、原型验收 |

领域角色由金融 Adapter 启用。AI 交易员专家是基于项目事实、规则和证据执行的专业分析角色，不得声称模型具有真实从业经历、真实交易权限或真实市场经验。涉及策略取舍、风险阈值、资金及实盘操作的关键决定，须由有权限的真实业务负责人确认。模型可以提出建议和阻断意见，不可伪造人工签署。

## 4. 模型及客户端路由

以下为当前 GPT/Gemini 模型池的推荐配置示例，须根据实际客户端可选模型、档位、访问能力和配额校验，不表示工作台已实现模型调用。模型名称、实际 ID、档位映射及备用顺序集中维护，禁止硬编码到每个 Skill。

缩写：CW=ChatGPT 网页端，CX=Codex，GW=Gemini 网页端，AG=Antigravity；S=GPT-6.2 Sol，A=GPT-6.2 Astra，N=Gemini Neon，C=Gemini Carbon，H=Gemini Hydrogen；M=Medium，Hi=High，X=Extra High/Extra（仅当对应客户端支持）。Orch=Antigravity Orchestrator，目标规划 N Hi、执行 H M；实际可配置性以客户端能力检测为准。Argon 不作为默认候选。

| 阶段 | HYBRID | GPT_FULL | GEMINI_FULL |
|---|---|---|---|
| 工程勘探 | CX A Hi | CX A Hi | AG N Hi |
| 产品需求、金融/业务规则 | CW S Hi | CW S Hi | GW N Hi |
| 产品需求独立审查 | AG C Hi | CX A Hi | AG C Hi |
| UI/UX 设计 | CW S Hi | CW S Hi | GW N Hi |
| 交互原型实现 | CX A Hi | CX A Hi | AG H M（复杂 N Hi） |
| 原型独立审查 | AG C Hi | CW S Hi 审实现；CX A Hi 审独立设计稿 | AG C Hi |
| 概要、详细设计 | CX A Hi | CX A Hi | AG N Hi |
| 高风险架构设计 | CX A X | CX A X | AG C Hi |
| 技术设计独立审查 | AG C Hi | CW S Hi | AG C Hi；若 C 编写则 N Hi/X |
| 实施规划 | AG N Hi | CX A Hi | AG N Hi |
| 常规开发 | AG Orch 或 H M | CX A M | AG Orch 或 H M |
| 核心开发 | AG N Hi | CX A Hi | AG N Hi |
| 重大复杂开发 | AG C Hi | CX A X | AG C Hi |
| 常规代码独立审查 | CX A M/Hi | CW S Hi | AG N/C Hi（排除作者） |
| 核心代码独立审查 | CX A Hi/X | CW S Hi | AG C Hi；若 C 编写则 N Hi/X |
| 缺陷修复 | 原实施者 AG N/C/H | CX A Hi | 原实施者 AG N/C/H |
| 本地服务调用、测试执行 | AG H M | CX A M | AG H M |
| 复杂联调 | AG N Hi；疑难 C Hi | CX A Hi/X | AG N Hi；疑难 C Hi |
| 独立运行结果校验 | CX A Hi | CW S Hi | AG N/C Hi（排除执行者） |
| 高风险最终业务验收 | CX A X | CW S Hi | AG C/N Hi（排除相关作者） |
| 交付归档 | CX A M；CW S M 总结 | CX A M | AG H M；GW N M 总结 |

表格为候选优先级，实际评审须按交付物贡献记录重新计算，不允许同模型评审自己编写的内容。

金融需求阶段的交易员专家不是固定绑定某个模型，而是按研发模式和产物作者动态分配：

| 模式 | 产品/需求主笔 | 交易员专家参与及独立审查候选 | UI/原型作者 | UI/原型独立审查候选 |
|---|---|---|---|---|
| HYBRID | CW Sol | AG Neon/C 做交易场景共创；对 GPT 主笔产物可独立审查 | CX Astra | AG Carbon（若未参与该原型） |
| GPT_FULL | CW Sol | CX Astra 做交易员视角共创/审查；若 Astra 参与产物编写，则由 Sol 审查 Sol 未编写的对象或暂停 | CX Astra | CW Sol |
| GEMINI_FULL | GW Neon | AG Carbon 做交易员视角共创/审查；若 Carbon 参与产物编写，则由 Neon 审查 Neon 未编写的对象或暂停 | AG Hydrogen / Neon | AG Carbon / Neon（按作者排除） |

上表是候选分工，不是预先授予独立 PASS。交易员专家参与共创即计入对应产物作者集合；只有未参与该产物实质编写的不同模型，才可担任该产物独立评审者。若候选模型均参与编写，须拆分产物边界或暂停等待同引擎合格模型/人工审查。人工交易员审查与模型独立评审分别记录，不相互冒充。GPT_FULL 中 Sol 的产品需求由 Astra 审；Astra 的设计、代码及测试证据由 Sol 审。最终验收需引用已独立通过的需求与设计结论，Sol 不重新为自己编写的需求签独立 PASS。若同一交付物两个 GPT 模型均实质参与，拆分可独立审查对象或等待合格评审者；不能用新会话冒充不同模型。Gemini 下 N→C、C→N、H→N/C、Orch(N+H)→C；若所有候选均已贡献，则暂停。编排器实际参与模型不可核实时亦暂停。

L1 简单文档和确定性执行用 Medium（简单样板可 Low）；L2 常规开发用 Medium/High；L3 跨模块、核心业务用 High；L4 资金、权限、安全、并发和重大架构用可用最高必要档位。两轮有效修复仍失败时升级同引擎模型或暂停；升级不能破坏评审资格。Extra 档不可用时，已批准的 High 加分片审查可作为备选，不能伪造档位或降低关键门禁。无需默认 Max/Ultra 或假设订阅包含 API 额度。

## 5. 自动化工作流

```mermaid
flowchart TD
  A[模式 + 自然语言] --> B[项目与真实基线识别]
  B --> C[意图 风险 阶段计划 权限检查]
  C --> D[需求 产品 UI]
  D --> E[概要设计与独立评审]
  E --> F[详细设计与独立评审]
  F --> G[实现与自检]
  G --> H{独立代码审查}
  H -->|REVISE| I[原写者修复]
  I --> H
  H -->|PASS| J[授权服务联调与测试]
  J --> K{独立验收}
  K -->|FAIL| L[按根因回退至设计或实现]
  L --> E
  K -->|PASS| M[最终交付与归档]
  H -->|P0 或缺证据| Z[门禁与检查点]
  K -->|未授权或缺证据| Z
```

上图为完整研发路径。适用阶段可按任务裁剪；设计审查失败回原作者修订，所有改变设计、接口或安全语义的修复回退到对应设计门禁。单项 Review 止于审查结果，局部 Bug 不强制 PRD 与 UI，已有确认产物可以引用但必须核验当前基线。高风险或跨仓变更不能跳过必要门禁。联调期间修改源码后必须使受影响的静态审查、测试与验收失效，重新审查最新 Diff，再执行回归。任务可在每次门禁、模型切换和阶段交付处安全恢复。

| 自然语言意图 | 自动链路 |
|---|---|
| 新项目、跨仓重构、新功能 | 勘探→需求/产品→适用 UI→概要审查→详设审查→实施→代码审查→联调/测试→验收→交付 |
| 局部优化、Bug | 勘探→定位/最小设计→实现→独立评审→适用回归及验收 |
| UI 优化 | 页面与状态核对→原型/设计→实施→视觉及交互验收 |
| Review 最新提交 | 核对基线→独立静态审查→修复建议 |
| 验证接口/MCP | 授权和环境→真实调用→独立结果校验 |
| 继续任务 | 同 task_id 读取 checkpoint→重核基线与证据→唯一 next_action |

## 6. Skill 复用与最小扩展

工作台已有 15 个根级 Skills。沿用稳定 ID，不另建 finance 前缀的通用副本。金融和 AI 职达插件用映射或生成式分发适配现有入口，而非同时运行两套主控。

| 能力 | 工作台入口 | 金融插件对应 | AI 职达插件对应 | 升级动作 |
|---|---|---|---|---|
| 主控、勘探、意图 | ai-rd-workflow / intent-router / project-analysis | finance-dev-coordinator | ai-zhida-dev-workflow | 增加三模式、路由、风险、阶段状态 |
| 需求与产品 | requirement-analysis | finance-req-clarify | req-clarify | 增加 PRD、功能、流程、验收追踪；复杂时分子阶段 |
| UI 原型 | ui-prototype（拟新增） | 领域适配 | 领域适配 | 补齐交互、设计稿、可运行原型 |
| 概要设计 | architecture-design | finance-design-outline | design-outline | 复用真实工程与数据边界 |
| 详细设计 | design-detail / api-design / database-design | finance-design-detail | design-detail | 契约冻结、跨仓依赖、测试设计 |
| 设计评审 | design-review | finance-design-review | design-review | 产品/原型/概要/详设独立评审 |
| 开发与修复 | code-implementation / code-refactoring | finance-code-implement | code-implement | 唯一写者、任务卡、实际 Diff |

| 金融交易员专家 | 金融 Adapter 专属 `finance-trader-expert`（建议新增） | finance-trader-expert | 领域规则按需适配 | 交易场景、策略规则、功能/原型审查；不是通用根级 Skill |
| 静态审查 | code-review | finance-code-review | code-review | 评审资格、Finding 生命周期 |
| 服务联调 | service-integration（拟新增） | 领域适配 | 领域适配 | 授权环境、接口调用与故障定位 |
| 测试执行 | test-design | 当前验证受限 | 当前验证受限 | 复用现有授权执行能力，明确测试结果证据 |
| 独立验收 | acceptance-review（拟新增） | 领域适配 | 领域适配 | 独立重放与验收，不改源码 |
| 交付 | project-delivery | Coordinator / 修复收口 | 主控 / 修复收口 | 复用交付、归档、Git 授权规范 |
| 人工门禁 | human-gate | finance-human-gate | human-gate | 统一缺输入、权限、模型冲突、风险与恢复 |

建议新增 3 个通用 Skill（ui-prototype、service-integration、acceptance-review），而非为产品设计、测试执行、最终交付再创建重复入口；目标根级 18 个 Skills，以实际实施评审为准。项目确有特殊职责时，可定义领域子阶段或专用 Skill 并登记依赖。金融原先讨论的 14 个能力入口是领域组织方式，不是工作台根级数量要求。

## 7. 独立评审及质量门禁

评审者选择：读取任务模式与目标交付物；按有效模型身份列出实际作者集合（包括编排器、子代理与修复作者）；限制候选引擎；排除作者；核验客户端能力、独立会话、必要输入与证据；按风险选择档位；若无合格候选，进入 WAITING_INPUT/WAITING_APPROVAL，不得签 PASS。别名、客户端不同或新会话不等于模型不同。若无法验证身份，仅记录声明身份和证据不足。

盲审第一轮提供需求、冻结设计、真实 Diff、必要调用链和规范，不将实现者的结论当作证据；先形成独立 Findings，再对照旧 Findings 复审。审查者只写审查产物，修复由主写者完成。模型参与设计评审但未编写代码，并不自动丧失代码评审资格；按被审对象实际贡献判断。

| 门禁 | 必要条件 | 失败处理 |
|---|---|---|
| G01 产品及 UI | 验收 ID、交互状态、独立审查及必要确认 | 回产品/UI 修订 |
| G02 概要及详细设计 | 各自审查通过、契约与基线冻结 | 回相应设计阶段 |
| G03 静态代码 | 当前 Diff 与调用链充分，独立评审无未关闭 P0/P1 | 原写者修复，最新 Diff 复审 |
| G04 服务与测试 | 已授权环境中所需验证执行且通过 | 定位根因、修复、回归；未执行不算通过 |
| G05 独立业务验收 | 需求→用例→实际结果可追溯；独立校验 | 按影响范围回退 |
| G06 交付 | 适用门禁完成、未验证项与风险、提交授权及归档完整 | 暂停交付或限定为静态范围完成 |

每项门禁绑定输入/输出哈希与各仓提交；代码、设计、环境、数据基线变化时重新评估并使受影响 PASS 失效。审查等级沿用 Blocker/P0、Major/P1、Minor/P2、Info/P3：P0 暂停及人工确认后修复，P1 必须修复并独立复审；P2/P3 可记录接受/延期理由。Finding 记录 ID、路径/行号、证据、触发条件、影响、建议、作者、修复 Diff、复审结论。状态 OPEN→IN_FIX→FIXED_PENDING_REVIEW→VERIFIED；可 REOPENED；仅 P2/P3 可 ACCEPTED/DEFERRED。人工知悉风险不能关闭 P0/P1。

## 8. 任务、状态及交付契约

延续 [任务模板](../templates/task.md)、[检查点模板](../templates/checkpoint.md)、[审查模板](../templates/review.md) 和工作台 storage 规范；业务任务权威记录留在业务仓库。扩展字段示例：

```yaml
task_id: TASK-YYYYMMDD-001
project: example-project
module: example
workflow_mode: GPT_FULL
intent: MODULE_REFACTOR
risk: L3
task_status: PENDING
current_stage: ai-rd-workflow
current_substage: exploration
stage_status: NOT_STARTED
requires_human: false
stage_plan: []
allowed_engines: [GPT]
review_policy:
  independence: CROSS_MODEL
  exclude_artifact_authors: true
  independent_session: true
  max_auto_fix_rounds: 2
artifact_provenance: []
# 每个产物：artifact_id, path, hash, baseline_refs,
# author_models, session_refs, review_model, evidence_refs
gates: {}
permissions:
  source_write: false
  local_build: false
  local_test: false
  service_start: false
  http_read: false
  mcp_read: false
  database_read: false
  test_data_write: false
  mcp_write: false
  production_write: false
  git_commit: false
  git_push: false
  cicd: false
  deployment: false
next_action: 核对工程基线
```

字段由协调器自动生成，所有权限默认拒绝，实际授权应记录动作、环境、目标、范围、有效期与来源。任务状态继续使用 PENDING/RUNNING/WAITING_INPUT/WAITING_APPROVAL/PAUSED/FAILED/COMPLETED/CANCELLED；阶段状态与门禁分别维护。若需跨客户端接力，用当前阶段及唯一 next_action 标识待接力，不必引入冲突状态。COMPLETED 仅表示已约定范围完成，静态任务完成不等于运行验收通过。

| 交付阶段 | 通用业务任务材料 | 金融既有/拟扩展接力入口 |
|---|---|---|
| 勘探与需求 | task.md、explore.md、requirements.md / PRD | LATEST_EXPLORE.md、LATEST_CLARIFY.md、拟 LATEST_PRD.md |
| UI | prototype.md、原型源码与验证证据 | 拟 LATEST_PROTOTYPE.md |
| 概要/详设 | design.md、契约、IMPLEMENT_PACK | LATEST_DESIGN.md、LATEST_IMPLEMENT.md |
| 设计审查 | design-review.md（分轮次/对象） | LATEST_DESIGN-REVIEW.md |
| 实现 | implementation.md、真实 Diff、仓库 SHA、CODE_REVIEW_PACK | LATEST_CODE-REVIEW.md |
| 评审与修复 | review.md、FIX_VERIFY_PACK、新 Diff | LATEST_FIX.md |
| 联调 | integration.md、调用证据 | 拟 LATEST_INTEGRATION.md |
| 测试 | test.md、命令、退出码、报告 | 拟 LATEST_TEST.md |
| 独立验收 | acceptance.md、预期/实际及独立校验 | 拟 LATEST_ACCEPTANCE.md |
| 最终交付 | delivery.md、各仓提交及门禁状态 | LATEST_DELIVERY.md |
| 人工门禁 | gate.md、task.md、checkpoint.md | LATEST_GATE.md |

保留金融五段式 IMPLEMENT_PACK（任务、参考、新事实、约束、验收与输出），通用工作台复用 worker-report、review、release 等模板。接力包只包含 task_id、阶段、实际作者/目标客户端模型与档位、输入路径及哈希、授权、输出路径、唯一 next_action。LATEST 仅为便捷索引/兼容入口，以 task_id 归档和产物哈希为权威；不同任务不得互相覆盖。静态修复阶段不提前发布最终 LATEST_DELIVERY；兼容旧收口文件时明确其为中间交付。恢复前核对分支、SHA、工作区、权限及实际远端结果；写入后回读校验。

## 9. 项目扩展路径

遵循工作台 [项目适配器模板](../projects/adapter-template.md)，业务项目自己管理事实、源码与交付证据。新增项目无需复制完整 Skills，也无需将私有工程配置写入公共工作台。

| 层级 | 现有入口 / 建议扩展位置 | 职责 |
|---|---|---|
| 通用主控 | skills/ai-rd-workflow/ | 角色、流程、阶段和安全规则 |
| 意图路由 | skills/intent-router/references/routes.yaml | 自然语言场景和主 Skill |
| 公共模型/客户端配置 | 建议 skills/ai-rd-workflow/references/model-routing.yaml | 模式、模型池、风险档位、客户端能力和候选策略 |
| 公共评审与交接 | 建议主控 references/review-policy.md、handoff-contract.md | 独立性、证据、状态和门禁 |
| 客户端适配 | clients/chatgpt/、clients/codex/；建议 clients/gemini/、clients/antigravity/ | 加载格式、实际能力、接力、受支持的调用配置 |
| 项目接入模板 | projects/adapter-template.md | 扩展项目登记字段 |
| 领域能力 | 业务项目已有 Adapter / 领域插件 | 金融、招聘、资产等专项约束 |
| 任务与证据 | 业务仓库 tasks/active/<task_id>/ 或既有任务根 | 任务、检查点、证据、审查与验收 |
| 归档 | 业务仓库 tasks/archived/<task_id>/ 或既有归档根 | 同任务 ID 的完整历史 |

建议业务项目 Adapter 扩展（相对路径示例，实际路径由项目确认）：

```text
<business-repo>/
  AGENTS.md
  <project-adapter-root>/
    project.md              # 项目标识、真实仓库/基线、模块与技术栈
    module-map.md           # 调用链、所有权、依赖方向
    project-rules.md        # 工程规范及领域风险
    model-profile.yaml      # 默认模式、可用客户端/模型、允许档位
    integration-profile.yaml # 环境、服务入口、工具/命令及授权范围
    acceptance-profile.yaml  # 领域验收规则、测试数据和证据
  <existing-task-root>/
    <task_id>/
      task.md
      checkpoint.md
      review.md
      delivery.md
```

Adapter 需要声明：项目 ID、仓库和分支、各仓基线、源码入口、文档根、任务与归档根、依赖顺序、角色/Skill 映射、风险升级规则、模型可用性、允许工具、真实验证命令、验收标准、证据保留位置与发布约束。路径不存在时不得猜测。项目配置可以收紧公共安全约束，不能扩大授权或绕过独立评审。

### 9.1 金融投资项目适配

金融现有协调器和八个 Skills 保留原项目入口，通过映射复用通用能力。四仓顺序只用于已确认的项目：mcp-server-finance-data → ai-finance-backend → ai-finance-frontend → specs。Frontend 只能经 Backend；Backend 是账户、持仓、交易账本、资金及风控的权威入口；MCP 提供行情、指标、确定性研究数据，不执行委托。Adapter 可登记现有 .agents/handoff-packs/ 与 specs/docs/ 作为交接和长期设计路径。

验收要求：数据来源、交易日、时区、复权、截止时间、修订、算法/参数版本、质量状态、历史回放；缺失/过期/冲突/样本不足 fail-closed；禁止未来函数；资金精度、舍入、事务、幂等、账户隔离与对账；MCP 权限、分页及内部凭证安全。以确定性代码、真实源数据或明确标记的 fixture 对照预期值，不由模型心算或伪造行情。真实同步、历史重算、策略写入、资金/账户写入及生产操作不属于默认研发授权；禁止自动真实交易。项目 Git 策略可登记为 main、不创建新分支、不主动执行 CI/CD。



#### 9.1.1 专业交易员参与需求设计与 UI/UX

**目标：** 将传统的「产品经理完成需求后再找交易员 Review」改为交易员从需求发现开始参与的业务共创流程。产品经理负责组织与需求追踪；AI 交易员专家提供基于证据的业务分析；量化和风控专家分别审查计算有效性与风险约束；真实交易员/业务负责人确认关键业务决策。

**角色边界**

| 角色 | 主要职责 | 结论边界 |
|---|---|---|
| PRODUCT | 组织访谈问题、PRD、功能清单、优先级及需求追踪 | 维护需求基线，不代替专业业务签署 |
| TRADER_DOMAIN_EXPERT | 交易场景、决策动作、交易规则、实盘异常、可操作性 | 对业务缺口给出 PASS/REVISE/BLOCK 建议；关键规则须人工确认 |
| QUANT_RESEARCHER | 指标定义、参数、统计口径、数据有效性和策略证据 | 对公式、样本、数据和统计逻辑提出阻断 |
| RISK_EXPERT | 仓位、风险预算、止损、交易前检查、账户与极端场景 | 对风险缺口提出阻断，不擅自更改冻结阈值 |
| UI_UX | 信息架构、页面布局、交互、状态、原型 | 负责体验设计，不自行定义交易规则 |
| DESIGN_REVIEW | 对需求、原型和技术设计进行独立审查 | 排除实际产物作者，输出独立 Findings |
| HUMAN_TRADER | 对策略取舍、实盘流程及关键 UI 场景作人工确认 | 对明确授权范围签署业务确认；不得由 AI 代签 |

**交易业务知识包（Trading Domain Pack）**

知识包以项目真实资料为唯一事实基线，优先读取金融项目 `specs/docs`、已确认的策略基线、项目 Adapter、实际代码及经确认的历史决策。建议在金融 Adapter 中登记以下资料位置（文件名是建议扩展项，创建前先检查是否已有同义资料，避免重复）：

```text
<finance-project-adapter>/
  trading-domain/
    market-rules.md                 # A股交易制度、交易日历及限制
    strategy-baseline.md            # 已确认策略、状态机及硬性条件
    indicator-catalog.md            # 指标公式、周期、参数、数据要求
    risk-rules.md                   # 仓位、止损、风险预算及账户约束
    trading-scenarios.md            # 真实交易场景与异常场景
    product-workflows.md            # 六大模块与端到端交易旅程
    trader-review-checklist.md      # 交易员业务审查清单
    trader-ui-review-checklist.md   # 交易员 UI/UX 审查清单
    decision-records.md             # 已确认、否决、待确认决策
```

每条知识须标记来源、适用版本/日期、确认状态（CONFIRMED / PROPOSED / UNKNOWN / DEPRECATED）及责任人。模型不得把推断、历史旧规则或未验证行情当成当前规则。资料冲突时列出冲突及出处，交由业务负责人裁定；不得静默覆盖当前基线。对真实行情、指标和回测结论必须引用数据证据，不能根据模型记忆或网页推断编造结果。

**需求阶段工作流**

```mermaid
flowchart TD
  A[自然语言需求与工程勘探] --> B[PRODUCT 需求澄清]
  B --> C[TRADER 交易场景共创]
  C --> D[QUANT 指标与策略规则审查]
  D --> E[RISK 风险及账户约束审查]
  E --> F[PRD 与功能清单]
  F --> G[交易员业务完整性审查]
  G --> H[UI_UX 页面信息架构与交互]
  H --> I[交易员任务驱动原型审查]
  I --> J[独立设计评审]
  J --> K{关键业务与风险规则已确认?}
  K -->|否| L[记录问题并返回对应角色]
  L --> C
  K -->|是| M[人工确认与需求/原型冻结]
  M --> N[概要及详细设计]
```

交易员必须在 PRD 和功能清单形成前参与场景共创，不能只在 UI 完成后才出现。量化与风控审查可并行，但未解决的公式、数据口径和风险约束不得进入冻结基线。产品经理维护需求 ID 与功能 ID，后续 UI、API、数据字段、测试和验收均引用这些 ID。

**需求及功能清单字段**

每个 Feature 至少记录：Feature ID、交易场景、用户目标、触发条件、前置状态、业务规则/规则 ID、输入数据及来源/时效、判断逻辑、输出与解释证据、用户动作、权限/风控限制、正常及异常状态、UI 页面/交互、验收标准、优先级、来源引用、交易员结论、量化结论、风控结论、人工确认状态。结论统一为 PASS / REVISE / BLOCK / NOT_APPLICABLE；意见必须带理由和证据。未决项记录 owner、截止条件及影响，不能通过删掉问题实现假性通过。

**交易员驱动的 UI/UX 设计**

UI/UX 设计师负责信息架构和交互，交易员判断页面是否支持正确的交易决策，量化专家检查指标与信号解释，风控专家检查风险与限制呈现。围绕项目已定义的六大模块逐页设计：

| 模块 | 交易员重点审查 |
|---|---|
| 大盘与市场 | 市场环境、指数/行业强弱、数据更新时间/质量、风险状态是否清晰 |
| 策略选股 | 入池原因、硬性条件逐项证据、突破/回踩/再启动状态、淘汰原因及数据版本 |
| 交易管理 | 入场/止损/目标、ATR 与追价限制、RR、计划失效条件、账户风险预检；信号不等于交易授权 |
| 交易复盘 | 计划与实际成交偏差、执行纪律、策略原因与结果归因、证据追溯 |
| 策略配置 | 参数含义、边界、版本、生效范围、变更审计及回滚 |
| 绩效分析 | 胜率、盈亏比、期望、回撤、样本量、费用/滑点及市场环境分组 |

每个页面需覆盖加载、空数据、数据过期/缺失、错误、权限不足、交易受限、策略失效和风险拦截等状态。每个关键信号需展示数据截止时间、规则/参数版本、命中/未命中条件和解释依据。不得用颜色或文案将研究信号暗示为确定收益或交易指令。

**原型模拟交易验收**

原型评审不只看截图，应使用任务脚本让交易员完成一条端到端任务：查看市场环境 → 找到候选股票 → 核对突破/回踩状态及量价证据 → 查看个股分析 → 生成/检查交易计划 → 查看账户风险预检 → 记录执行或明确不执行 → 进入复盘。另覆盖无候选、数据过期、停牌、涨跌停、跳空、流动性不足、突破失效、计划过期、RR 不达标、账户风险不通过、策略版本不一致等异常情景。

验收问题：交易员能否解释为什么入选/淘汰；数据是否足够新且可追溯；能否发现信号失效和交易限制；下一步动作是否明确；是否可能误把信号当成授权；是否可以从计划追溯到真实执行与复盘。记录任务完成率、错误操作、信息缺口、严重程度和修复结果。AI 模拟结果只能作为辅助，关键业务验收仍由真实交易员/负责人确认。

**策略基线引用原则**

可将已确认的 A 股趋势突破—回踩—再启动基线作为审查输入示例，但每次任务必须回读最新 Specs 确认版本与状态，不得把历史摘要直接当成现行参数。现有基线涉及 EMA、ADX、MACD、RSI、ATR、OBV、量能、布林、突破有效性、回踩状态机、再启动确认、五组硬性检查及评分分级。具体参数、阈值、止损/追价/RR、市场制度和仓位规则均以当前确认文件为准；冲突或缺失时标记 UNKNOWN 并请求确认，不能在需求文档中自行补值。

**需求阶段交付物**

- `TRADING_DOMAIN_PACK.md` 或领域知识目录及来源/版本登记。
- `LATEST_PRD.md`：业务目标、用户场景、范围、约束和需求 ID。
- `LATEST_FEATURES.md`：功能清单、Feature ID、规则映射及专家结论。
- `LATEST_TRADER_REVIEW.md`：交易场景、业务规则、实盘异常及阻断项。
- `LATEST_UI_SPEC.md`：六大模块页面、组件、信息优先级、交互及异常状态。
- `LATEST_PROTOTYPE.md` 与原型文件：可操作流程、状态和模拟任务。
- `LATEST_DOMAIN_REVIEW.md`：交易员、量化、风控意见及问题闭环。
- `LATEST_REQUIREMENT_GATE.md`：人工确认、未决项、冻结范围及基线引用。

以上均为金融 Adapter 交付建议，若项目已有等价文件则复用现有路径，不创建重复文件。需求/原型冻结须满足：需求到功能、规则、UI、测试和验收的追踪完整；关键规则无 UNKNOWN；P0/P1 问题关闭；关键策略/风险决策有授权人工确认；未决 P2/P3 有明确接受人、影响和计划。

### 9.2 AI 职达项目适配

保留 ai-zhida-dev-workflow 与七个阶段 Skills 的项目规则；分别登记 kunlun-tenant、kunlun-client、pangu-crm-mgt、zhuanxu-assets 的真实路径和边界。不能由 kunlun Maven 聚合工程推断已获取移动/桌面 UI 源码；快照和镜像证据标记 MIRROR_ONLY。

专项验收：可信用户及租户上下文、对象归属、C 端 ApiResult 与管理端 Result<T> 边界、管理端 Kl Controller 规范、求职追踪独立状态机、资产额度/冻结/流水/幂等/并发、不同模块 Java/Spring 版本与 SQL 方言。跨域任务按真实接口、身份传播和数据所有者核对；资产写入、历史数据修改和生产操作单独授权。不得将这些特定命名或数据规则泛化到其他项目。

### 9.3 新项目扩展步骤

1. 从 adapter-template 登记真实仓库、工程入口、模块和任务目录，核验当前提交。
2. 选择领域规则与允许的客户端，映射现有 Skills；仅在缺能力时新增领域 Skill。
3. 配置执行权限、测试/联调环境、验收规则、模型可用性与分支策略。
4. 运行一个小垂直切片，验证三种模式中的实际可用模式与独立评审。
5. 将任务证据和回归记录归档于项目；通用能力改进回到工作台单一源维护。

## 10. 客户端自动化、权限及工具

分两层：Skills 自动规划和接力先实现；真正跨客户端自动执行是后续独立工程能力。网页端优先需求设计或文档/证据审查，Codex/Antigravity 优先实际工作区操作。客户端访问、模型身份/档位、文件写入、执行环境和网络权限分别检测。没有网页端直接调度能力时生成接力包与短提示词；不能证明跨模型身份时不签独立 PASS。只有已验证受支持的 CLI/API/原生委派且授权足够时才自动调度，不假定网页订阅等于 API 权限。

工具优先复用项目已有 Git、构建与测试框架、curl、OpenAPI/契约校验。UI/E2E 按需使用 Playwright MCP；MCP 服务按需使用 MCP Inspector 及项目自有 MCP；Context7 查询依赖文档，Mermaid 维护流程/架构，GitHub MCP 按需访问真实仓库；数据库工具使用最小权限，默认只读；Figma/Penpot 仅在需要设计稿工作流时接入。不得为通用工作台强制安装金融数据源或向量数据库。工具安装与授权分开，依赖来源和版本先核验。

授权后的联调记录环境、服务版本、请求 ID、脱敏参数/返回、退出码、时间、日志引用和测试报告。独立校验优先重新读取或在授权环境重放，不能重放则注明仅证据审查，达不到验收要求时阻塞。禁止记录密钥、真实账户敏感信息或内部凭证。生产、不可逆数据、权限、Git push/merge、发布与 CI/CD 均由项目和用户单独授权；不主动触发 CI/CD，远端提交可能触发既有自动化时先核对配置。

## 11. 实施计划及差异

| 顺序 | 升级范围 | 交付与验收 |
|---|---|---|
| P0 基线与契约 | 核对根级 15 Skills、两领域插件映射、现有分发与任务模板 | 现状清单、目标文件白名单、兼容计划；不修改业务项目 |
| P1 主控与路由 | 更新 ai-rd-workflow 主控配置、intent-router、模式/模型/客户端与角色配置 | 三种模式 + 自然语言生成确定性阶段计划；禁止越引擎与同模型自审 |
| P2 产品与设计 | 扩展 requirement-analysis；金融 Adapter 增加 finance-trader-expert 知识包和交易员/量化/风控协作；新增 ui-prototype；复用架构/详设/设计评审 | PRD、Feature 清单、规则追踪、交易员评审、六大模块 UI_SPEC、可运行原型、任务驱动模拟验收、人工冻结；其他项目不加载金融专家规则 |
| P3 开发与评审 | 实现/重构、code-review、human-gate、任务与检查点模板 | 作者集合、真实 Diff、Finding 闭环、PASS 失效及模型不可用门禁 |
| P4 联调与验收 | 新增 service-integration、acceptance-review，扩展 test-design、project-delivery | 区分静态与动态、真实测试/调用证据、独立业务验收及交付 |
| P5 领域与客户端 | 补 Adapter 字段、金融/AI职达规则同步、Gemini/Antigravity 接入与接力模板 | 现有入口兼容、两领域小切片、项目扩展示例 |
| P6 分发及回归 | 维护 scripts/validate_skills.py、scripts/package_clients.py 的发现与校验逻辑，核对各客户端清单 | 授权后运行工作台校验与打包；包内容一致、无私有数据；实际客户端能力单独验证 |
| 后续 | 可选本地执行编排器 | 仅基于可验证 CLI/API 能力实现自动派发、状态恢复和幂等；不承诺跨网页端自动调用 |

实施前先审设计，逐阶段小步修改，保持现有 Skills ID 与接力兼容；不可把计划中的 3 个新 Skill 或模型调度能力标为已完成。工作台主控为单一来源，领域分发若需独立 references 则构建同步并校验一致性。每阶段生成真实 Diff，按研发模式选择独立评审模型，再进入下一阶段。

## 12. 验收矩阵与完成标准

| 场景 | 预期 |
|---|---|
| 混合模式完整任务 | GPT 设计，Gemini 审设计/开发，GPT 审代码及运行证据 |
| GPT 全链路 | 所有阶段仅 GPT；Sol/Astra 对未参与的产物独立评审 |
| Gemini 全链路 | 所有阶段仅 Gemini；Neon/Carbon/Hydrogen 按贡献排除 |
| 多模型共同编写、无合格评审者 | 停止门禁，不允许同会话或同模型自评替代 |
| 模型不可用、档位不支持、客户端无权限 | 明确原因、同引擎已批准备选或接力/暂停 |
| 小任务、仅 Review、/plan | 仅执行适用阶段，不自动扩大范围 |
| P0/P1、设计变更、Diff 更新 | 暂停/修复/复审，失效结论不得沿用 |
| 未授权测试、生产数据或 Git | 拒绝相关动作，记录未执行；不宣称最终运行验收通过 |
| 跨会话、多任务、远端重试 | 同 task_id 安全恢复，不重复写入、不串用 LATEST |
| 金融及 AI 职达项目 | 专项规则正确加载，不污染通用阶段规则 |
| 金融需求与 UI/UX | 交易员从需求发现阶段参与；PRD/功能/UI/原型任务可追踪；量化/风控独立审查；关键规则人工确认；原型模拟正常及异常交易场景 |
| 新项目 | 只登记 Adapter 与能力配置即可扩展，不复制公共 Skills |
| 分发与真实运行 | 静态校验、包内容验证与实际客户端测试分别记录 |

最终交付包括升级文件清单、真实变更及提交、独立评审记录、实际测试证据、已验证/未验证项与剩余风险。金融需求阶段还须交付交易领域知识包及来源、PRD、Feature 清单、交易员/量化/风控评审、六大模块 UI_SPEC、可操作原型、模拟交易任务记录及人工冻结记录；没有真实交易员参与时必须明确标记 HUMAN_TRADER_PENDING，不得把 AI 交易员专家输出写成真实交易员签署。只有适用阶段和必要门禁均满足才 COMPLETED。当前本文仅为实施计划；未改动工作台 Skills、领域插件、客户端或业务项目，未执行模型切换、安装、构建、测试、服务调用及发布。

## 参考入口

- [工作台 README](../README.md)、[主控配置](../skills/ai-rd-workflow/references/manifest.yaml)、[意图路由](../skills/intent-router/references/routes.yaml)
- [客户端接入](../clients/README.md)、[项目适配器模板](../projects/adapter-template.md)、[资料存储](storage.md)
- [任务模板](../templates/task.md)、[检查点模板](../templates/checkpoint.md)、[代码审查](../skills/code-review/SKILL.md)、[测试设计](../skills/test-design/SKILL.md)、[项目交付](../skills/project-delivery/SKILL.md)
- 已安装领域插件：ai-finance-investment-dev / finance-dev-coordinator；ai-zhida-dev-assistant / ai-zhida-dev-workflow。其项目事实与当前执行边界以实际插件和目标项目规范为准。
- 金融 Adapter 的专业交易员专家 Skill、Trading Domain Pack、PRD/Feature/UI_SPEC/交易员评审及模拟验收文件为本计划建议新增内容；实施前检查金融仓库是否已有等价资料并复用。


## 工作台目录落地约定

通用能力在根级 skills/ 单一维护，垂直领域扩展统一位于 verticals/finance/：
- 通用研发阶段：ai-rd-workflow、requirement-analysis、ui-prototype、architecture-design、design-detail、design-review、code-implementation、code-review、test-design、service-integration、acceptance-review、human-gate、project-delivery。
- 金融专业能力：verticals/finance/skills/ 下的交易员、数据、量化、策略、风险、账户账本、MCP、交易复盘和生产就绪 Skills。
- Finance DOMAIN、Adapter、数据契约、项目边界、生产检查清单和交易员评审模板统一放在 verticals/finance/。
- 项目仓库的真实 Specs、源码、任务和运行证据仍由业务仓库维护；工作台不复制业务代码。
- AI 职达、法律、写作和短剧通过各自 verticals/<domain>/Adapter 扩展，不复制通用主控。

本目录落地仅建立结构、Skill、Adapter、文档和打包规范；模型调用、服务联调、业务构建、真实行情同步、数据库操作、交易及 CI/CD 均须按任务单授权并单独验证。
