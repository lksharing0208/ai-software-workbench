# AI 金融实盘选股模块：GPT + Gemini 双引擎实施提示词

> 模板版本：1.0  
> 模型路由核对日期：2026-11-30（每次执行必须重新核对客户端实际菜单）  
> 适用工作台：ai-software-workbench  
> 适用领域：Finance  
> 默认模式：HYBRID  
> 用途：可直接复制到 ChatGPT、Codex、Gemini 或 Antigravity，按阶段执行选股模块的需求、设计、跨仓实现、独立审查、测试、联调与验收。

## 1. 使用说明

1. 先填写本模板的「任务参数」，再将完整提示词交给对应阶段的执行终端。
2. 以目标业务仓库当前 Adapter、main 分支真实源码、已确认 Specs 和用户决策为事实来源；本模板不预设本地路径或未经核验的接口、表、字段。
3. 模型名称和思考等级是推荐路由，不是账号权限承诺。执行前核对客户端菜单，并记录实际模型、实际等级、客户端和会话。
4. ChatGPT 网页端不默认拥有本地文件系统、终端或 localhost 访问能力；本地代码、Git、构建和服务调用由已获授权的 Codex / Antigravity 工作区执行。
5. 每个阶段只指定一个主执行者和一个主写者。辅助模型只提供分析，不并行修改同一批文件。
6. 不需要每次加载全部 Skills。由 ai-rd-workflow 选择一个主通用 Skill，再按需加载 1–2 个 Finance Skills。
7. 不得把模型规划、静态阅读、代码修改、测试执行、服务联调和业务验收混为同一完成状态。

## 2. 任务参数（执行前填写）

| 参数 | 值 |
|---|---|
| task_id | <TASK-YYYYMMDD-SCREENER-XXX> |
| 项目 | AI 金融投资助手 |
| 目标模块 | 实盘选股 / <具体子模块> |
| 研发模式 | HYBRID（可人工改为 GPT_FULL / GEMINI_FULL） |
| 任务复杂度 | S3（跨阶段 / 跨仓任务） |
| 风险等级 | L3；涉及真实资金、账户写入、真实委托或生产变更时升为 L4 |
| Finance Domain | verticals/finance/DOMAIN.md |
| Finance Adapter | verticals/finance/adapter.yaml |
| 项目 Adapter | <业务仓库中的实际 Adapter 路径> |
| Frontend 仓库 | <从项目 Adapter 和 Git remote 核验> |
| Backend 仓库 | <从项目 Adapter 和 Git remote 核验> |
| MCP 数据仓库 | <从项目 Adapter 和 Git remote 核验> |
| Specs 仓库 / 目录 | <从项目 Adapter 和真实仓库核验> |
| 目标分支 | main |
| 允许修改范围 | <仓库、模块、目录或文件白名单> |
| 禁止修改范围 | <明确列出> |
| 测试环境 | <已授权环境；未知则 UNKNOWN> |
| 业务确认人 | <真实交易员 / 风控负责人 / 产品负责人> |

仓库名称曾出现不同历史命名。必须从当前项目 Adapter、Git remote、默认分支和实际 HEAD 解析真实仓库，不得仅凭本模板或历史聊天猜测路径。

## 3. 现有终端与模型路由

### 3.1 GPT 引擎（Engine C）

| 客户端 | 推荐模型 | 推荐思考等级 | 主要职责 |
|---|---|---|---|
| ChatGPT Plus 网页 | GPT-6.2 Sol | High；日常整理可用 Medium | 需求、交易员场景、PRD、UI/UX、业务视角验收 |
| Codex | GPT-6.2 Astra | High | 本地源码盘点、架构/契约核验、任务拆分 |
| Codex | GPT-6.2 Astra | Extra High（仅当当前菜单实际提供） | 跨仓独立盲审、金融算法/账本/风控复核、最终技术验收 |

限制：
- Plus 网页端 Sol 不假设拥有 Extra High；不得把 Codex 的档位推定为网页端可用。
- Codex 的 API 参数或其他客户端档位，不等于 Codex 当前界面一定提供。
- 如果 Astra Extra High 不可选，使用 High，按仓库、模块和风险点拆分审查；不得降低门禁标准。
- ChatGPT 网页端只使用当前对话已提供、已连接或明确可访问的资料；需要本地源码时交由 Codex 读取。

### 3.2 Gemini 引擎（Engine G）

| 客户端 | 推荐模型 | 推荐思考等级 | 主要职责 |
|---|---|---|---|
| Gemini 网页 | Gemini 4 Neon | High | 可选的技术方案辅助分析；不承担本地工程执行 |
| Antigravity | Gemini 4 Neon | High；复杂诊断可用 Extra（如菜单提供） | 多仓实施规划、依赖分析、复杂根因诊断 |
| Antigravity | Gemini 4 Carbon | High；常规修改可用 Medium | 核心业务代码实施、修复 |
| Antigravity | Gemini 4 Hydrogen | Medium；复杂联调可用 High | 常规实现辅助、构建、测试、HTTP/MCP/E2E 服务执行 |

限制：
- Carbon 是核心编码首选；Neon 负责规划/疑难分析，Hydrogen 负责执行验证。
- Antigravity Orchestrator 可在客户端确实支持时用于 Neon/Carbon 规划 + Hydrogen 执行；它不替代独立 Reviewer。
- Argon 不纳入新任务的长期默认路由。若存量环境仍可选，仅允许人工明确指定并记录，不得依赖其作为持续可用模型。
- Extra / xhigh 仅在当前客户端菜单实际提供时使用；不要把一个客户端的思考等级映射到另一个客户端。

### 3.3 按任务选择模型

| 阶段 / 任务 | 首选客户端与模型 | 思考等级 | 选择理由 |
|---|---|---|---|
| P0 四仓基线盘点、调用链 | Codex / Astra | High | 需要本地仓库、Git 和源码访问 |
| P1 需求、交易场景、MVP | ChatGPT / Sol | High | 需求综合、用户视角和业务规则收敛 |
| P1 需求事实核对 | Codex / Astra | High | 用真实源码和现有接口校验可行性 |
| P2 UI/UX 与页面交互 | ChatGPT / Sol | High | 信息架构、页面任务流和业务解释 |
| P2 原型实现/本地验证 | Codex / Astra | High | 本地文件、浏览器和原型验证 |
| P3 跨仓架构、数据/API/MCP 契约 | Codex / Astra | High；重大设计可 Extra High | 契约一致性、依赖与风险分析 |
| P3 可选规划复核 | Antigravity / Neon | High | 提供独立可行性意见，不修改冻结基线 |
| P4 跨仓实施规划 | Antigravity / Neon | High；复杂依赖可 Extra | 拆分顺序、依赖、实施风险 |
| P4 MCP/指标/策略核心实现 | Antigravity / Carbon | High | 核心金融业务代码 |
| P4 Backend 账本/权限/风控实现 | Antigravity / Carbon | High | 高风险业务逻辑 |
| P4 Frontend 常规页面/DTO | Antigravity / Carbon | Medium；复杂交互 High | 受控范围内实现 |
| P5 独立代码盲审 | Codex / Astra | Extra High（可用时），否则 High | 评审 Gemini 产出的真实 Diff |
| P6 明确问题修复 | Antigravity / Carbon | Medium；核心逻辑 High | 按 Finding 最小修复 |
| P6 构建、测试、HTTP/MCP/E2E | Antigravity / Hydrogen | Medium；复杂异步/异常 High | 执行命令并保留真实证据 |
| P6 复杂根因分析 | Antigravity / Neon | Extra（可用时），否则 High | 只负责诊断；修复由 Carbon 执行 |
| P7 独立技术验收 | Codex / Astra | High；金融关键闭环 Extra High（可用时） | 核对最新 Diff、证据和验收矩阵 |
| P7 业务视角复核 | ChatGPT / Sol | High | 复核需求覆盖、用户场景和风险解释 |
| P8 交付整理 | Codex / Astra 或 Antigravity / Hydrogen | Medium | 核对提交、归档、未完成项；提交需授权 |

### 3.4 思考等级选择原则

- Instant / Low：短小、确定性、低风险任务；仅当当前终端实际提供。
- Medium：常规 DTO、样式、简单查询、明确修复、常规测试。
- High：多文件实现、业务规则、跨模块设计、普通代码 Review。
- Extra High / Extra：跨仓复杂依赖、金融计算、账本/风控、疑难诊断和最终关键验收；仅当当前客户端提供。
- Max：不作为固定配置；只有当前终端确实提供、任务重大且有实测收益时才临时采用。

失败时先排查事实、权限、环境、数据和测试输入；确认是推理复杂度不足后再升级模型等级。额度不足可拆分任务或等待额度恢复，但不能降低质量门禁、伪造证据或由低等级模型代签阻断项。

## 4. Skills 路由

通用研发流程唯一来源是根目录 skills/。Finance Skills 只提供专业领域检查，不重复通用流程。

| 阶段 | 主通用 Skill | 按需 Finance 辅助 Skill |
|---|---|---|
| P0 工程勘探 | project-analysis | finance-data-validation |
| P1 需求与功能 | requirement-analysis | finance-trader-expert |
| P2 UI/UX | ui-prototype | finance-trader-expert；必要时 finance-quant-research |
| P3 概要/详细设计 | architecture-design 或 design-detail | finance-strategy-design、finance-mcp-integration、finance-account-ledger-review |
| P3 API/数据库契约 | api-design / database-design | 按实际涉及加载 MCP / 账本检查 |
| P4 实现/重构 | code-implementation / code-refactoring | 只加载当前仓库对应的 Finance 专项 Skill |
| P5 代码审查 | code-review | finance-quant-research、finance-account-ledger-review、finance-production-readiness |
| P6 测试/联调 | test-design / service-integration | finance-data-validation、finance-strategy-validation、finance-mcp-integration |
| P7 独立验收 | acceptance-review | finance-trader-expert、finance-production-readiness |
| P8 交付 | project-delivery | 按需加载生产就绪检查 |

规则：每个阶段一个主通用 Skill，通常只增加 1–2 个领域辅助 Skill；只有任务确实涉及账户、资金、MCP 或生产时才加载相应专业 Skill。

## 5. 全局执行约束

### 5.1 事实与基线

- 先读取目标业务仓库的项目 Adapter、README、AGENTS、当前 Specs、源码、API/DDL 契约和已有测试。
- 记录每个仓库的 remote、默认分支、目标分支、HEAD SHA、工作区状态、未跟踪文件和实际 Diff。
- 以当前确认的 Specs 和真实实现为准；历史摘要仅用于定位，不替代源码。
- 所有结论标记为 CONFIRMED、INFERRED、UNKNOWN 或 MIRROR_ONLY。
- 不得编造仓库路径、接口、字段、表、行情、指标、测试结果或提交记录。
- 若 Specs、Adapter 和源码冲突，列出冲突及证据，暂停受影响阶段并请求裁定。

### 5.2 代码与 Git 约束

- 目标分支使用 main；不创建新分支。
- 不执行 CI/CD。
- 遵循本项目已确认的重构边界：不新建数据表、不做物理隔离；删除旧版接口和旧版内容，以已确认的新版本策略为准。若当前任务的人工确认基线另有变更，必须先记录并确认。
- 优先复用现有实现、依赖、框架、表和接口；不得为完成任务随意引入新框架。
- 不修改白名单以外文件；发现必要的范围外变更时先提交变更请求。
- 不自动提交或推送；只有用户明确授权后，才将通过门禁的变更提交到 main。
- 不触发 CI/CD、部署或生产操作。

### 5.3 金融与安全约束

- Frontend 只调用 Backend；不得直连 MCP，不得复制指标、评分、仓位、止损和风控计算。
- Backend 是用户、工作空间、账户、持仓、交易计划/日志、资金及风控的权威入口。
- MCP 提供行情、指标和研究证据；不得持有账户/成交账本或执行委托。
- 所有关键数据记录来源、交易日/时区、截止时间、频率、复权、单位、精度、数据版本、规则/参数版本和质量状态。
- 缺失、过期、冲突、停牌、退市、样本不足和数据修订必须显式表达；关键输入不完整时 fail-closed。
- 策略信号、候选资格、交易计划、账户预检、交易授权、券商委托和实际成交是不同状态。
- 不自动下单，不写入真实账户/资金，不执行未经授权的行情同步、历史回填、生产迁移或部署。
- 策略阈值、风险放行规则、账户/资金边界、历史数据重写和生产操作必须由有权限的真实负责人确认。

## 6. 分阶段执行指令

### P0：真实工程基线盘点

执行：Codex / Astra High。  
主 Skill：project-analysis。  
辅助：按需 finance-data-validation。

执行：
1. 读取项目 Adapter 和所有目标仓库当前 main。
2. 核验仓库名称、remote、HEAD、工作区、模块入口、依赖版本和构建/测试命令。
3. 盘点 Front 选股页面、组件、状态、API、DTO 和调用链。
4. 盘点 Backend 候选查询、业务规则、权限、账户预检和风控边界。
5. 盘点 MCP 行情、证券池、指标快照、策略状态机、数据质量和工具契约。
6. 盘点 Specs 当前版本、历史版本和已确认决策。
7. 输出可复用能力、差异、风险、未知项和跨仓依赖图。

交付：四仓基线表、HEAD SHA、工作区状态、真实调用链、差异清单、允许修改范围。  
门禁：基线不可核验或仓库/Specs 冲突未解决时，不进入实施。

### P1：需求、交易员场景与功能清单

执行：ChatGPT / Sol High；由 Codex / Astra High 用真实源码核验工程事实。  
主 Skill：requirement-analysis。  
辅助：finance-trader-expert。

执行：
1. 复用已确认的选股需求和规则，不重复生成已有内容。
2. 明确目标用户、交易场景、入口、输入、输出、状态和非目标。
3. 将需求拆为 Feature ID，并映射到页面、API、字段、规则、测试和验收编号。
4. 区分研究候选、硬性策略资格、形态状态、交易计划和账户风控预检。
5. 明确数据截止时间、来源、覆盖、质量、版本和证据展示。
6. 覆盖无候选、数据过期/缺失、停牌、涨跌停、流动性不足、策略失效、风险拦截和权限不足。
7. 记录真实交易员、量化和风控意见；AI 专家输出不能伪装成真实人员签署。

交付：PRD、功能清单、Feature 追踪矩阵、规则清单、非目标、异常场景、待人工决策。  
门禁：交易规则、计算口径和风险边界未确认时不得冻结需求。

### P2：UI/UX 与原型

执行：ChatGPT / Sol High 负责信息架构；Codex / Astra High 或现有设计工具负责原型落地和本地验证。  
主 Skill：ui-prototype。  
辅助：finance-trader-expert；按需 finance-quant-research。

执行：
1. 根据冻结 Feature 设计页面信息架构、用户旅程和导航。
2. 设计选股条件、筛选结果、候选列表、评分/形态证据、详情和交易计划的展示。
3. 明确每个字段的数据来源、单位、时间、质量状态和规则版本。
4. 覆盖加载、空态、错误、数据过期、权限不足、交易受限和风险拦截。
5. 用真实业务任务验证原型流程；示例数据必须标记 MOCK，不冒充真实行情。
6. 记录交易员 Review、问题等级、修复结果和人工冻结状态。

交付：UI_SPEC、页面/组件清单、交互状态矩阵、原型文件/截图、交易员评审记录。  
门禁：关键交易场景和异常状态未覆盖时不得冻结 UI。

### P3：跨仓架构、数据与接口设计

执行：Codex / Astra High；高风险复杂设计可用 Extra High（如可选）。  
主 Skill：architecture-design 或 design-detail。  
辅助：按需 finance-strategy-design、finance-mcp-integration、finance-account-ledger-review。

执行：
1. 以真实调用链明确 Front、Backend、MCP、Specs 的职责和数据所有者。
2. 核对已有 API、DTO、数据表、索引、任务和 MCP 工具；优先复用。
3. 明确分页、快照/批次版本、状态机、数据证据、异常语义、权限和幂等。
4. 明确策略计算与风险计算的唯一权威归属，禁止多层重复计算。
5. 设计兼容、迁移、回滚、监控和可复现测试向量。
6. 输出每个子任务的基线 SHA、文件白名单、依赖、验收 ID 和证据要求。

交付：概要/详细设计、API/MCP 契约、数据映射、状态机、风险与回滚方案、实施任务卡。  
门禁：独立 Design Review 未通过或重大业务决策未确认，不得开始相关实现。

### P4：实施规划与代码实现

实施规划：Antigravity / Neon High。  
代码主写者：Antigravity / Carbon High。  
主 Skill：code-implementation；纯结构重构使用 code-refactoring。  
Finance 辅助 Skill 仅加载与当前仓库/模块直接相关者。

执行：
1. 读取冻结设计、任务卡、当前 checkpoint 和最新真实 HEAD。
2. Neon 只负责实施顺序、依赖和风险规划，不修改冻结规则。
3. 每次只指定一个主写者；按 MCP → Backend → Front 的实际依赖顺序实施，不并行改同一文件。
4. 每个子任务先完成最小可验证切片，再进入下一子任务。
5. 保持业务语义，遵守现有包结构、异常、日志、事务、精度和测试规范。
6. 不允许 Front 自行计算策略评分、仓位、止损或交易风险。
7. 不允许 MCP 越过业务边界写入账户账本或执行委托。
8. 保存真实 Diff、修改文件、测试命令、退出码、日志和未验证项。

交付：逐仓代码变更、修改明细、真实 Diff、自测证据、剩余问题。  
门禁：超出白名单、与冻结设计冲突或缺少授权时暂停相应任务。

### P5：GPT 独立代码盲审

执行：Codex / Astra Extra High（如不可选则 High，并按风险拆分）。  
主 Skill：code-review。  
辅助：按需 finance-quant-research、finance-account-ledger-review、finance-production-readiness。

执行：
1. 使用独立审查会话，先核对任务 ID、设计基线、仓库 SHA 和真实 Diff。
2. 读取完整 Diff、受影响调用链、测试代码和必要上下文；实施总结仅作为导航。
3. 排除所有对被审代码有实质贡献的模型/子代理；不同会话或客户端名称不代表模型独立。
4. 检查需求覆盖、跨仓契约、数据时序、指标/状态机、权限、幂等、精度、事务、异常和历史兼容。
5. 每个 Finding 包含 ID、严重度、文件/行号、证据、触发条件、影响和最小修复建议。
6. 只读审查，不修改被审实现，不把开发方自测视为独立验证。

严重度：
- P0 / Blocker：资金、权限、安全、严重数据完整性或核心流程重大风险。
- P1 / Major：核心功能、契约、计算或风控阻断。
- P2 / Minor：非核心缺陷。
- P3 / Info：建议与可维护性问题。

交付：Review 报告、Findings 清单、修复门禁。  
门禁：P0/P1 未关闭不得放行；Reviewer 身份不独立或无法核验时标记 WAITING_HUMAN。

### P6：修复、构建、测试和真实服务联调

修复执行：Antigravity / Carbon Medium；核心逻辑使用 High。  
测试/服务执行：Antigravity / Hydrogen Medium；复杂异步或多步异常使用 High。  
复杂根因诊断：Neon High / Extra（如可选），只诊断不代替修复。  
主 Skill：test-design 或 service-integration。

执行：
1. 按 Finding ID 逐项修复，保持最小 Diff。
2. 修复后运行项目已有构建、单元测试、集成测试和必要静态检查。
3. 在明确授权的测试环境执行真实 HTTP、RPC、MCP 和浏览器 E2E。
4. 对异步任务记录 run_id、轮询过程和终态。
5. 记录环境、服务版本、时间、脱敏请求/响应、退出码、日志引用、截图和可复现命令。
6. 不调用未经授权的生产工具，不触发真实委托，不写入真实资金或账户。
7. 未执行项明确标记 not_run；环境/权限缺失标记 BLOCKED。
8. 修复后将最新 Diff 重新交给独立 Reviewer，不能沿用旧 Diff 的 PASS。

交付：修复 Diff、Finding 关闭证据、测试报告、服务联调证据、未执行项。  
门禁：任何 P0/P1 未关闭、证据与候选 SHA 不一致或必验项 BLOCKED 时不得最终放行。

### P7：独立技术验收与业务验收

技术验收：Codex / Astra High；关键金融闭环可用 Extra High（如可选）。  
业务视角复核：ChatGPT / Sol High。  
主 Skill：acceptance-review。  
辅助：finance-trader-expert、finance-production-readiness。

执行：
1. 核验最新候选 SHA、工作区、Diff、需求/设计基线和证据归属。
2. 按验收 ID 逐项核对需求、代码、接口、测试和真实业务结果。
3. 有权限时独立重放只读请求、固定测试向量和必要 E2E。
4. 无权限时明确只完成材料审阅，不声称独立执行通过。
5. 分别检查交易员场景、量化证据、风险边界、数据质量、页面行为和生产就绪项。
6. 输出 PASS / FAIL / BLOCKED；列明未验证项、风险和证据。

交付：需求追踪矩阵、独立验收报告、业务确认待办。  
门禁：候选代码变化后，受影响的 Review、测试和验收必须重做。

### P8：交付与归档

执行：Codex / Astra Medium 或 Antigravity / Hydrogen Medium；复杂差异可 High。  
主 Skill：project-delivery。

执行：
1. 汇总各仓真实 HEAD、Diff、修改文件和提交状态。
2. 核对 P0/P1 Finding 关闭、测试/联调/验收证据及未执行事项。
3. 更新同一 task_id 下的任务、checkpoint、review 和 delivery 记录。
4. 不自动提交或推送；只有用户明确授权后，按 main 单主干策略提交。
5. 不执行 CI/CD、部署或生产操作。
6. 输出回滚说明、剩余风险、未完成项和唯一 next_action。

## 7. 金融选股专项审查清单

按当前确认的策略 Specs 和规则版本审查；以下是检查类别，不是未经核验的固定参数。

- 证券池：市场范围、证券状态、停牌/退市、上市时长、风险警示和覆盖率。
- 行情证据：交易日历、数据截止时间、来源、复权、频率、缺失和质量状态。
- 技术指标：EMA、ADX、MACD、RSI、ATR、OBV、量能、布林的公式、周期、参数、单位和暖机数据。
- 形态状态机：突破有效性、回踩状态、再启动确认、失效条件、重复触发和状态迁移。
- 评分分级：硬性门槛与软性评分分开；分数可解释、可复算，不能以总分覆盖硬性失败。
- 行业/概念：分类来源、统计时点、成分变更和强度口径可追溯。
- 交易计划：入场、止损、目标、ATR 风险、RR、流动性、涨跌停和计划过期条件按冻结规则核验。
- 账户预检：账户归属、仓位、资金、风险预算和拒绝原因必须由 Backend 权威处理。
- 回测/验证：避免未来函数、幸存者偏差、错误可见时点和不现实成交假设。
- UI：展示数据时点、规则版本、命中/未命中原因、证据、异常状态和风险提示。

指标具体参数、权重、阈值、评分和交易规则必须引用当前确认的 Specs；缺少来源时标记 UNKNOWN，不得从模型记忆补齐。

## 8. 任务状态、证据与恢复

任务状态：PENDING / RUNNING / WAITING_INPUT / WAITING_APPROVAL / PAUSED / FAILED / COMPLETED / CANCELLED。

阶段状态：NOT_STARTED / IN_PROGRESS / READY / NEED_INPUT / NEED_DECISION / WAITING_HUMAN / REVISE / PASS / COMPLETED。

每个阶段切换、模型接力、失败、用户决策和交接时更新 checkpoint，至少包含：
- task_id、项目、领域、模式、当前阶段和阶段状态；
- 仓库、分支、HEAD SHA、工作区状态和实际 Diff；
- 产物路径/哈希、产物作者模型集合、客户端和思考等级；
- Reviewer 模型/客户端及独立性核验；
- 已确认决策、Findings、未验证项和风险；
- 测试/联调环境、命令、退出码和证据引用；
- 唯一 next_action。

恢复任务必须重新核验当前 HEAD、工作区和最新 Diff。基线变化时，重新评估受影响的设计、Review、测试和验收。外部写操作必须使用幂等机制，不得盲目重放。

## 9. 人工审批门禁

以下事项必须暂停并请求有权限的真实负责人确认：
- 资金、账户、租户、身份或权限边界变化；
- 策略阈值、交易规则、止损或风险放行逻辑变化；
- 破坏性 DDL、历史数据回填/重算、不可逆数据修改；
- 外部 API、事件、历史规则语义的不兼容变化；
- 生产数据写入、真实交易、券商委托、发布和部署；
- 真实交易员/风控负责人尚未确认的关键业务规则；
- 任何超出本任务授权范围的操作。

AI 角色的 PASS 不是人工审批。用户知悉风险不能替代 P0/P1 缺陷修复。

## 10. 最终交付清单

1. 任务目标、范围和需求完成明细。
2. 各仓基线 SHA、修改文件和真实 Diff。
3. 架构、API、DTO、MCP 和数据契约变化。
4. 页面、组件、交互和异常状态变化。
5. 策略规则、指标证据、状态机和风险检查结果。
6. 测试命令、环境、退出码和测试报告。
7. HTTP/MCP/E2E 真实联调证据。
8. 独立 Code Review、Findings 和修复复审结果。
9. 独立验收结论：PASS / FAIL / BLOCKED。
10. 人工审批状态、未验证项、剩余风险、回滚方案和唯一 next_action。
11. 真实 Git 提交 SHA（仅当已授权且实际提交）。

禁止把设计完成、代码修改完成、测试通过、服务联调通过、业务验收通过和生产就绪混为一个状态。

## 11. 可直接发送的阶段启动指令

### 发给 ChatGPT 网页（Sol High）：需求与 UI

~~~text
【HYBRID / Engine C / 需求与 UI 设计】
task_id：<TASK_ID>
请读取本任务提供的当前 Specs、Finance Domain 和已确认决策。
按本模板 P1/P2 执行需求与交易员场景梳理、Feature 追踪、
UI_SPEC、交互状态矩阵和原型验收标准。
不得假设可访问本地仓库；未知事实列为 UNKNOWN。
不得自行确认策略阈值或风险放行规则。
输出可供 Codex 核验、人工冻结的设计产物。
~~~

### 发给 Codex（Astra High）：基线与技术设计

~~~text
【HYBRID / Engine C / P0 + P3】
task_id：<TASK_ID>
请先读取项目 Adapter、工作台通用 Skills 和 Finance Domain。
核验四仓真实 main、HEAD、工作区、源码、调用链和 Specs。
只基于真实文件输出基线、复用清单、跨仓契约、风险和实施任务卡。
不要创建分支、不要修改未授权文件、不要执行 CI/CD。
~~~

### 发给 Antigravity（Neon High）：实施规划

~~~text
【HYBRID / Engine G / P4-PLAN】
task_id：<TASK_ID>
读取已冻结的需求、UI、架构、任务卡和 checkpoint。
核验当前 HEAD 与允许修改范围。
仅输出依赖顺序、子任务、主写者、文件白名单、验证命令、
风险和唯一 next_action。不得修改代码或改变冻结基线。
~~~

### 发给 Antigravity（Carbon High）：代码实施

~~~text
【HYBRID / Engine G / P4-IMPLEMENT】
task_id：<TASK_ID>
读取冻结设计、任务卡和最新 checkpoint。
核验真实 HEAD、工作区和文件白名单。
只按批准范围实施；每个子任务保留真实 Diff、自测命令、
退出码和日志。遇到设计冲突、越权或数据风险立即暂停。
不自动提交、不执行 CI/CD、不执行生产写入或真实交易。
~~~

### 发给 Codex（Astra Extra High / High）：独立盲审

~~~text
【HYBRID / Engine C / P5-INDEPENDENT-REVIEW】
task_id：<TASK_ID>
使用独立审查会话，读取冻结设计、完整真实 Diff、测试代码和必要上下文。
先核验所有产物作者，排除参与被审代码实质编写的模型/子代理。
只读审查；按 P0/P1/P2/P3 输出带文件位置、证据、影响和最小修复建议的 Findings。
不修改实现，不把实施者自测当独立验收。
~~~

### 发给 Antigravity（Carbon + Hydrogen）：修复与联调

~~~text
【HYBRID / Engine G / P6-FIX-VERIFY】
task_id：<TASK_ID>
按独立 Review Findings 逐项最小修复。
Carbon 负责代码修改；Hydrogen 在授权测试环境执行构建、
测试、HTTP/MCP/E2E 联调。保留真实命令、退出码、脱敏请求响应、
run_id、终态、日志和截图。未执行项标记 not_run；
缺少权限/环境标记 BLOCKED。修复后生成最新 Diff 供独立复审。
~~~

### 发给 Codex（Astra High / Extra High）：独立验收

~~~text
【HYBRID / Engine C / P7-INDEPENDENT-ACCEPTANCE】
task_id：<TASK_ID>
核验最新候选 SHA、真实 Diff、需求/设计基线和原始验证证据。
逐项检查验收 ID；有权限时独立重放只读请求、固定测试向量和必要 E2E。
无权限时只做证据审阅，不声称独立执行通过。
输出 PASS / FAIL / BLOCKED、未验证项和依据，不代替人工审批。
~~~

### 发给 ChatGPT（Sol High）：业务最终复核

~~~text
【HYBRID / Engine C / BUSINESS-FINAL-REVIEW】
task_id：<TASK_ID>
基于冻结需求、交易员场景、最新 Review、测试和验收报告，
检查用户目标、页面行为、业务规则解释、风险提示和未完成项。
区分 AI 专业建议与真实交易员/风控负责人签署。
输出业务验收意见及需要人工确认的事项，不代替最终授权。
~~~

## 12. 模板维护规则

- 通用流程变更更新根级 skills/ 和通用链路规范；本模板只维护 Finance 专项模型路由和任务提示词。
- Finance 领域规则变更以 DOMAIN.md、adapter.yaml、当前 Specs 和对应 Finance Skill 为准；不得在本模板复制一份易过期的指标参数。
- 模型名称、可选等级、额度和终端权限变化时，先核验客户端实际菜单和官方文档，再更新路由表。
- 每次真实任务必须记录实际调用的模型/等级；不得把推荐配置写成已执行事实。
- 新增模型或终端不意味着必须增加新的 Agent、Skill 或插件；优先更新路由表和客户端适配。
- 本模板是执行提示词，不是已实施、已测试或已通过生产验收的证明。
