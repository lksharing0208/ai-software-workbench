# AI 自动化研发流程需求文档（PRD / SRS）

> **文档定位**：AI Software Workbench 全自动研发流程的需求与验收基线，统一三种研发模式、三种执行拓扑、Token 优化、模型路由、质量门禁与安全交付。
> **适用范围**：`lksharing0208/ai-software-workbench`；首批接入项目以各项目 Adapter 和冻结的业务 Specs 为准。
> **本次评审基线**：`ai-software-workbench@main` / `4d2fa2a9b4bb547a6b57cfa63df6c4b54434e4d0`。
> **关联规范**：
> - [多模型路由与成本控制规范](多模型路由与成本控制规范.md)：模型池、思考等级、风险路由和独立 Review 的唯一策略来源。
> - [多引擎多终端自动化研发执行架构方案](多引擎多终端自动化研发执行架构方案.md)：执行拓扑、终端组织和统一命令入口。
> - [多引擎多终端自动化研发实施计划](多引擎多终端自动化研发实施计划.md)：阶段、依赖和实施验收顺序。
> - [Codex-AGY 双终端全流程自动化研发演进方案](Codex-AGY%20双终端全流程自动化研发演进方案.md)：状态安全、权限、隔离、证据与恢复约束。
> **更新日期**：2026-12-03
> **文档状态**：已完成静态独立评审及设计修订；不代表 Runtime 已实现或已通过运行验证。

---

## 一、评审结论与设计目标

### 1.1 独立评审结论

**结论：原设计方向可行，但原稿不宜直接进入无人值守 Runtime 实施；按本次修订后的约束有条件可行。**

Gemini Neon 网页端提出的核心方向成立：优先通过上下文工程、确定性脚本、阶段化交接、任务合并和增量审查减少无效模型调用，而不是为了节省 Token 直接降低核心研发模型的能力或思考等级。

但“Token 消耗下降”与“工程质量不下降”不是天然等价关系。必须同时建立：
1. 可复核的真实用量基线；
2. 与任务风险相匹配的模型路由；
3. 不丢失必要事实的上下文压缩；
4. 与作者隔离的独立 Review；
5. 不可绕过的确定性验证和人工授权；
6. 同等任务、同等质量条件下的对照验收。

### 1.2 核心目标

- 保留既有手工研发与网页端/客户端接力流程。
- 支持双引擎、单引擎，以及单终端、多终端执行。
- 优先消除重复读取、重复提示、无效模型调用和无效重试。
- 依据任务复杂度、风险和产物职责选择模型，不因 Token 预算压力自动降档。
- 通过真实测试、独立 Review、证据和授权控制交付质量。
- 自动化只在用户预先授权的范围内运行；高风险操作继续保留人工门禁。
- 不创建新分支；隔离实施使用冻结 SHA 对应的 detached worktree，最终按授权提交 main。
- 不执行 CI/CD，不自动部署，不自动执行生产操作。

### 1.3 “不降智”的准确含义

“不降智”不是所有任务都必须使用最高档模型，也不是禁止使用 Hydrogen 等轻量 Profile。

正确含义是：

1. 模型能力由任务复杂度、风险、推理要求和独立 Review 规则决定。
2. 低风险、边界清楚、可确定性验证的任务，可以使用现有路由规范允许的轻量 Profile。
3. 核心业务、复杂架构、跨模块故障和高风险审查，必须保留对应的高能力模型和思考等级。
4. 不得因 Token 消耗、额度接近阈值或执行时间过长，静默降低模型能力、思考等级、Review 强度或测试范围。
5. 模型或能力不可用时，只能采用既有规范明确允许的替代路由；没有合格替代项时暂停，不得静默降级。

---

## 二、当前项目基线与已知问题

### 2.1 已核验的现有资产

本次核验的 main HEAD 与指定提交一致。当前工作台已经具备以下基础：

| 资产 | 当前事实 | 本次设计约束 |
|---|---|---|
| `AGENTS.md` | 已有统一入口、领域分层、权限和接力要求 | 继续作为仓库统一入口 |
| `skills/ai-rd-workflow` | 已有唯一主控、研发模式、阶段流程、风险与门禁 | 继续作为唯一全流程协调 Skill |
| `skills/intent-router` | 已有主 Skill 路由和渐进加载规则 | 继续复用，不新增重复 Router |
| `skills/` | 已有 18 个通用研发 Skills | 按阶段和任务需要加载，不全量注入 |
| `.codex/agents/` | 已有 explorer、architect、implementer、tester、reviewer | 先验证运行时是否真实加载，不以文件存在代替生效证据 |
| `clients/codex`、`clients/antigravity` | 已有客户端接力说明 | 通过 Adapter 增量扩展 |
| `docs/多模型路由与成本控制规范.md` | 已有 HYBRID / GPT_FULL / GEMINI_FULL、L1–L3 路由和独立评审配对 | 作为模型策略唯一事实源 |
| `scripts/build_handoff.py` | 已有仓库快照、Diff、state 和证据包生成 | 必须先完成状态安全整改 |
| `templates/handoff-state.schema.json` | 当前固定为 schema_version 1.1.0 | 保留旧 Schema，升级走独立 Schema 和迁移器 |
| `scripts/validate_skills.py` | 已有 Skills 元数据校验 | 作为工作台自身适用的确定性校验 |
| `scripts/package_clients.py` | 已有客户端打包脚本 | 保留现有职责，不作为 Runtime 调度器 |

### 2.2 当前尚未实现的能力

截至本次基线核验，仓库中尚未发现以下完整实现：

- `runtime/` 自动化执行内核；
- `config/` 下统一的自动化策略配置；
- 计划任务 Schema、模型能力探测和 CLI Adapter；
- 状态 CAS、可靠 Writer Lease、进程树监管和自动恢复；
- 自动化 Runtime 的单元测试、集成测试和故障注入测试。

因此，本文所有 Runtime、路由和自动化能力均属于待实施设计，不能写成已实现、已运行或已验证。

### 2.3 当前代码基线的 P0 整改状态

本轮已针对原独立 Review 的 P0 Findings 实施以下修复：

1. F01：`build_handoff.py` 改为 create-only 初始化；重复运行只刷新证据；状态更新改由独立 CAS 工具完成，保留已有租约、授权、Review 策略、重试计数和未知扩展字段。
2. F01：新增跨进程锁、原子写入、revision + SHA 校验；普通证据刷新不修改 ACTIVE_TASK，任务切换必须显式 CAS。
3. F02：请求模型写入 `requested_model_id`；`runtime_model_id` 默认 UNKNOWN；命令行布尔参数和普通状态 Patch 均不能伪造身份核验。
4. F03：当前仓库尚无 Runtime、CLI Adapter 和 OS Sandbox Probe；无人值守 AGY 执行继续 BLOCKED，不能因文档设计而开放。

内容级敏感信息扫描仍是原独立 Review 的 P1 整改项，不在本轮宣称已关闭。F01 本轮补充了证据基线保护、双文件失败回滚和状态根路径约束；新增测试尚未复跑。上一轮 23 项测试结果不代表本轮修改已通过。F02 防伪造机制已实现，但可信 Provider 身份仍 UNKNOWN；F03 必须等 Runtime/CLI/OS Adapter 完成真实跨平台能力探测后才能关闭。
---

## 三、对 Neon 原设计的评审 Findings

| ID | 级别 | 原设计问题 | 修订要求 |
|---|---|---|---|
| F01 | P1 | 将 80% Token 浪费作为既定事实，缺少运行数据 | 删除未经测量的比例，建立真实用量基线 |
| F02 | P1 | 将预索引描述为全流程 0 Token | 改为“零模型调用的本地预处理”，区分模型输入 Token |
| F03 | P1 | 每阶段物理重启可能丢失必要上下文 | 引入结构化 Context Manifest 和版本化产物引用 |
| F04 | P1 | 为减少调用而固定合并任务 | 按依赖、内聚度、风险和上下文规模决定合包 |
| F05 | P1 | 复审仅输入最新修复 Diff | 同时核对累计 Diff、历史 Findings 和受影响上下文 |
| F06 | P0 | 单引擎同模型换会话可能被误判为独立 Review | 按真实作者集合排除 Reviewer；身份不独立则 BLOCKED |
| F07 | P0 | AI 仲裁可能替代需求澄清和高风险人工授权 | 只允许处理低风险、可逆、无业务语义变化的细节 |
| F08 | P0 | “人类只做首尾”与现有 human-gate 冲突 | 按风险等级和操作授权决定人工参与 |
| F09 | P1 | 新模型矩阵与既有路由规范重复且有冲突 | 删除重复路由事实，引用现有模型路由规范 |
| F10 | P1 | `auto/<TASK_ID>` 命名分支与 main-only 约定冲突 | 使用 detached worktree，不创建命名分支 |
| F11 | P0 | 请求 Profile、模型列表和实际运行身份混淆 | 增加 requested/resolved identity 与可信证据校验 |
| F12 | P1 | CLI 模式、超时和沙箱能力被写成固定可用 | 启动时探测版本、平台、账号、参数和实际执行模式 |

级别说明：P0 表示无人值守写入前必须关闭；P1 表示对应功能启用前必须关闭。文档修订不等于代码层 Findings 已关闭。

---

## 四、统一架构边界与配置维度

### 4.1 研发模式、执行拓扑、终端组织必须分开

| 维度 | 字段 | 取值 | 职责 |
|---|---|---|---|
| 研发模式 | `workflow_mode`，兼容现有 state 的 `mode` | `HYBRID` / `GPT_FULL` / `GEMINI_FULL` | 决定模型生态与独立评审规则 |
| 执行引擎 | `execution_topology` | `CODEX_ANTIGRAVITY` / `CODEX_ONLY` / `ANTIGRAVITY_ONLY` | 决定 Runtime 可调用哪些 CLI |
| 终端组织 | `terminal_layout` | `SINGLE_TERMINAL` / `MULTI_TERMINAL` | 决定任务串行或多 Worker 接力 |
| 复杂度 | `complexity` | `S0`–`S3` | 决定任务拆分和推理深度 |
| 风险 | `risk_level` | `L1`–`L4` | 决定授权、验证、Review 和人工门禁 |

不得把执行引擎写入现有 `mode` 字段，也不得把终端数量当成模型生态模式。

### 4.2 三种执行拓扑

| 拓扑 | 能力范围 | 约束 |
|---|---|---|
| `CODEX_ANTIGRAVITY` | Codex 与 AGY 按角色分工，可交叉 Review | 记录每个产物的真实作者；Reviewer 必须排除所有作者 |
| `ANTIGRAVITY_ONLY` | 使用 Gemini/AGY 模型池完成任务 | 按 Neon、Carbon、Hydrogen 等不同 Profile 配对；必须核验实际模型 ID 不重叠 |
| `CODEX_ONLY` | 使用 Codex 执行工程流程 | 若只能使用同一个实际模型，不能宣称独立 Review；须调用已批准的不同模型评审者，否则 BLOCKED 或转人工门禁 |

同一拓扑可以运行在单终端或多终端。多终端只是执行组织方式，不代表自动获得更多模型能力或独立性。

### 4.3 统一命令入口

- `wb plan`：只读取真实基线，生成计划，不修改业务源码。
- `wb goal`：执行已冻结且已授权的计划。
- `wb refine`：对已交付任务创建增量修改计划。
- `wb resume`：核验基线、状态、授权和租约后恢复任务。
- `wb status`：展示任务阶段、门禁、仓库和下一步动作。

`/plan`、`/goal`、`/refine` 仅作为客户端支持时的快捷映射，不假设所有 CLI 原生支持同样的 Slash Command。

---

## 五、生产级模型路由与不降智规则

### 5.1 模型路由单一事实源

`docs/多模型路由与成本控制规范.md` 是模型职责、思考档位、研发模式、风险路由和独立评审配对的唯一事实源。

本文件不另建一套平行的 `role_profiles`，Runtime 只负责：

1. 读取既有路由配置；
2. 结合任务复杂度、风险、作者集合和当前 CLI 能力解析路由；
3. 探测当前可用模型、思考档位和执行参数；
4. 执行已批准的路由；
5. 记录请求值、实际身份和使用证据；
6. 不满足路由或身份要求时阻断，而不是自行降级。

### 5.2 风险与模型选择

| 风险 | 默认路由原则 | 质量要求 |
|---|---|---|
| L1 | 可采用既有 GEMINI_FULL 轻量路径；标准任务使用 Hydrogen Medium 等已批准 Profile | 确定性门禁通过；按现有规范执行 Neon 抽检或配对 Review |
| L2 | 采用既有 Orchestrator / Neon 等适配路径 | 多文件、共享契约和核心逻辑必须使用合格的独立 Reviewer |
| L3 | 按现有规范采用 HYBRID 或跨模型池高等级 Review | 保留 human-gate；高风险业务决策和操作必须人工授权 |
| L4 | 由项目 Adapter 和专项授权策略控制 | 默认暂停自动实施；仅允许明确授权的只读分析和证据整理 |

复杂度与风险分开判断。高复杂度任务即使风险较低，也可能需要高能力模型；低复杂度任务若涉及资金、权限、生产数据或不可逆操作，仍须提高风险门禁。

### 5.3 模型身份和 Reviewer 资格

每次模型调用至少区分：

- `requested_profile`：工作台逻辑角色 Profile，例如 Neon、Carbon、Astra。
- `requested_model_id`：实际传给 CLI/Provider 的模型选择值。
- `resolved_model_id`：可信运行证据提供的实际解析模型 ID。
- `provider`、`client`、`cli_version`、`effort`。
- `session_id`、`run_id`、`started_at`、`completed_at`。
- `identity_source`、`identity_evidence_sha256`、`identity_verified`。

`agy models` 只能发现可用模型；`--model` 只能表达请求选择。二者均不能单独证明本次运行的真实模型身份。

Reviewer 资格必须按整个产物的作者集合判定：

1. Reviewer 不得参与被审产物的实质性编写。
2. `Neon` 与 `Carbon` 只有在实际解析模型 ID 不同且身份可核验时，才可按 GEMINI_FULL 既有配对规则评审。
3. `Orchestrator` 按其实际参与的所有子模型计入作者集合。
4. 同一模型不同会话或不同进程只提供会话隔离，不构成不同模型身份。
5. 无法证明 Reviewer 独立性时，标记 BLOCKED；不得输出独立 PASS。

---

## 六、纯流程 Token 优化策略

### 6.1 优化优先级

Token 优化按以下顺序实施：

1. 减少不必要的模型调用；
2. 减少重复上下文传递；
3. 提高单次调用的任务内聚度；
4. 用确定性工具处理可机械验证的事项；
5. 减少无效修复和重复 Review；
6. 最后才考虑在既有路由允许范围内调整模型选择。

不得通过缩减必要的业务事实、测试证据、调用链或 Review 范围换取 Token 下降。

### 6.2 本地静态预索引

由确定性脚本生成任务级索引，不调用模型：

- 目录结构、Git 状态、冻结 SHA 和变更文件；
- 项目构建配置与依赖摘要；
- 按任务关键词检索到的类、接口、方法、配置和测试路径；
- 必要的符号引用、调用关系和行号；
- 索引生成命令、工具版本、生成时间和输入 SHA。

输出为 `context-index.md` 或等价结构化文件。

约束：

- 预索引是导航线索，不是源码事实的替代品。
- 不能因索引未命中就认定不存在相关实现。
- 需要判断业务行为时必须读取真实源码、配置和调用链。
- 只向模型提供与当前阶段相关的索引片段和源码指针。
- 索引生成不消耗模型 Token，但被注入模型上下文的内容仍然消耗 Token。
- 不使用未经真实对照测量的“节省 50%–70%”等固定承诺。

### 6.3 结构化上下文与阶段隔离

每个阶段通过 Context Manifest 传递：

- task_id、workflow_mode、execution_topology、terminal_layout；
- 仓库 URL、冻结 base SHA、当前 observed HEAD；
- 当前阶段目标、文件白名单、操作授权；
- 相关 Skills、项目 Adapter、冻结 Specs 和人工裁定；
- 上游产物路径及 SHA-256；
- 必须继承的未关闭 Findings、风险和未知项；
- 本阶段预期产物和验收标准。

会话隔离规则：

1. 设计、设计 Review、实施、代码 Review 和最终验收按职责隔离。
2. 作者与 Reviewer 必须使用独立进程/会话和只读边界。
3. 阶段切换时不复制完整聊天历史，只传递已固化的结构化产物。
4. 同一阶段内连续操作可在上下文仍有效时复用会话，不为每个微小操作机械重启。
5. 没有可靠交接产物时不得清空旧上下文并继续执行。

### 6.4 高内聚任务合包

允许合包的条件：

- 同一仓库、同一业务模块或同一明确契约边界；
- 文件范围相容且只有一个主写者；
- 契约、实现、测试之间具有直接依赖；
- 单次任务的复杂度和上下文规模仍可控；
- 失败时可以明确定位和回滚。

以下情况必须拆分：

- 跨仓且存在上游/下游依赖；
- 同时修改多个独立领域；
- 高风险操作与普通代码变更混合；
- 任务上下文过大或验收标准无法清晰表达；
- 不同任务需要不同授权或不同 Reviewer。

跨仓按契约依赖顺序推进，不为减少调用而把 `mcp → backend → front` 等有依赖关系的任务合并成一个不可验证的大任务。

### 6.5 确定性门禁和错误上下文压缩

- 优先执行项目 Adapter 声明的格式、静态检查、类型检查、单测、构建和安全扫描。
- 只执行当前项目实际适用且已授权的命令，不在通用 Runtime 中硬编码所有项目的 Maven、npm 或 Python 命令。
- 未执行、环境不支持、部分执行和执行失败必须分别记录，不得把 N/A 当作 PASS。
- 失败时保留完整原始日志文件；传给模型的是失败用例、关键异常、根因堆栈和必要上下文指针。
- “前后 30 行”只能作为默认摘要窗口，不得截断唯一根因证据；需要时按调用链扩大范围。
- 同错签名应结合异常类型、失败用例、关键堆栈帧和命令环境归一化，避免仅因日志文本差异漏判或误判。

重试规则：

1. 首次失败允许原实施模型进行一次定向修复。
2. 同一根因连续复现两次时，停止原路径空转，触发高能力根因诊断。
3. 根因诊断只给出修复建议或明确实施任务，不直接绕过授权写入。
4. 自动修复总轮数受既有 retry_control 和项目策略约束；达到上限仍失败时 BLOCKED / human-gate。
5. 不因重试次数或预算压力自动改用低能力模型。

### 6.6 Pointer-First 与增量 Review

Review 采用“增量优先、累计完整、按需展开”，而不是 Diff-Only。

每轮 Review 至少提供：

- 冻结 base SHA、当前 head SHA；
- 从冻结基线到当前 head 的累计 Diff 及 SHA-256；
- 本轮新增修复 Diff；
- 上轮所有未关闭 Findings 及逐项处置；
- 相关接口、Schema、配置、调用链和测试指针；
- 确定性门禁的真实命令、环境、退出码和证据；
- 作者集合、Reviewer 身份和独立性证据。

复审时优先定位新增修复 Diff 和 Findings，但 Reviewer 必须能够核对累计变更及受影响上下文。任何基线变化、接口变化或上游契约变化，都必须使受影响的旧 Review 失效并重新审查。

---

## 七、AI 仲裁与人工门禁

### 7.1 AI 仲裁允许范围

AI Arbiter 只处理同时满足以下条件的事项：

- 属于已批准的任务范围；
- 影响可逆；
- 不改变外部 API、数据 Schema、权限、安全策略和业务语义；
- 不改变金融策略、风控阈值、资金或交易规则；
- 现有 Specs 和代码惯例足以给出唯一稳健选择；
- 决策及依据可写入 `auto-decisions.md`。

### 7.2 必须暂停并请求人工确认的事项

- 需求验收标准存在实质歧义；
- 业务规则、策略阈值或风险偏好需要裁定；
- DDL、数据迁移、生产配置和生产数据写入；
- 身份、权限、鉴权、密钥和安全边界变化；
- 资金、账户、券商订单和真实交易；
- 未授权的 Git push、main 提交、部署或 CI/CD；
- 基线冲突、模型身份未知、Reviewer 不独立或证据缺失；
- 自动修复达到上限仍无法定位根因。

AI 可以整理选项、风险和建议，但不能把建议当作授权。

### 7.3 决策留痕

每项 AI 自主决策至少记录：

- 决策 ID、任务 ID、阶段和时间；
- 问题描述、事实依据和 UNKNOWN 项；
- 候选方案、选择结果及理由；
- 风险、可逆性和影响范围；
- 使用模型 Profile、实际模型身份和证据；
- 是否需要人工审批及审批结果。

---

## 八、自动化主流程与状态要求

### 8.1 主流程

`BASELINE_CHECK → PRE_INDEX → PLAN → DESIGN_REVIEW → IMPLEMENT → DETERMINISTIC_GATE → EVIDENCE → CODE_REVIEW → FIX_OR_ACCEPT → FINAL_ACCEPTANCE → DELIVERY`

流程必须区分：

- `stage`：当前研发阶段；
- `task_status`：任务生命周期；
- `gate_status`：当前门禁状态；
- `validation_status`：测试和构建实际结果；
- `review_verdict`：独立 Review 结论；
- `authorization_status`：操作授权结果。

模型只能提出下一动作建议。Runtime 依据状态、证据和授权执行状态迁移，模型不能自行把 BLOCKED 改为 PASS 或降低风险等级。

### 8.2 计划文件

新增 `auto-plan.json` 及其独立 Schema，至少包含：

- task_id、任务目标、范围、验收标准；
- workflow_mode、execution_topology、terminal_layout；
- complexity、risk_level；
- 各仓库 URL、冻结 SHA、当前 HEAD、工作区状态；
- 文件读写白名单、允许操作和禁止操作；
- 任务 DAG、依赖关系、主写者和 Reviewer 资格；
- 角色 Profile、请求模型、实际身份取证要求；
- Context Manifest、上游产物和 SHA-256；
- 项目 Adapter 门禁命令和验证证据要求；
- 重试策略、失败转人工条件和预期交付物。

计划冻结后，实施阶段不得擅自扩大文件范围、修改风险等级或改变人工裁定。

### 8.3 handoff 兼容

- 保留当前 `templates/handoff-state.schema.json` 的 1.1.0 契约。
- 不在原 Schema 中直接替换版本常量并声称完全向后兼容。
- 新增拓扑、上下文清单、身份取证和遥测字段时，走独立 Schema、版本路由和迁移器。
- 状态更新必须采用字段级 Patch、revision / SHA CAS、原子写入和历史保留。
- ACTIVE_TASK 只能由明确的任务创建、切换或终态归档动作修改。
- 未知扩展字段必须保留；旧任务不得因普通证据打包被重建或重置。

---

## 九、安全、工作区与 Git 交付约束

### 9.1 main-only 与 detached worktree

1. main 是唯一长期分支，不创建 `auto/<TASK_ID>` 等临时命名分支。
2. 读取并冻结远端 main 完整 SHA。
3. 从冻结 SHA 创建 detached worktree，作为隔离实施目录。
4. AGY/实施者仅在授权 worktree 和文件白名单内写入。
5. Reviewer 使用独立只读工作区，不与实施者共享可写目录。
6. Review PASS 后等待用户授权，再将已审查变更提交到 main。
7. main 已前进时重新比较基线、冲突、门禁和 Review；不得直接应用旧结论。
8. 不自动 push、force push、merge 或部署；不得清理用户原有工作区改动。

### 9.2 执行前后双重审计

执行前核对：

- 仓库根目录、真实路径、符号链接和子模块；
- 当前 main SHA、worktree SHA、Git 状态；
- 文件白名单、允许的新增/修改/删除/重命名操作；
- writer lease、进程身份、授权和沙箱能力。

执行后核对：

- staged、unstaged、untracked、deleted、renamed 文件；
- Windows 大小写冲突、符号链接目标和子模块变化；
- 变更文件是否全部位于白名单；
- 原有用户改动是否完整保留；
- 是否存在越权子进程、残留写入或敏感信息。

越界时 BLOCKED 并保留证据；不得使用全工作区 reset/clean 自动清理。

### 9.3 风险操作

默认禁止 Runtime 自动执行：

- 生产数据库 DDL、迁移和数据回填；
- 生产凭证、生产配置和生产数据写入；
- 真实账户、资金和券商交易；
- 部署、发布、CI/CD；
- 未经授权的 Git push / merge；
- 破坏性删除、越权访问和沙箱逃逸操作。

---

## 十、CLI Adapter 与真实能力探测

### 10.1 Antigravity CLI

启动时按当前环境探测：

- CLI 版本、操作系统、账号类型；
- `agy models` 返回的可用模型；
- 当前模型支持的 effort；
- `--output-format`、`--json-schema`、`--print-timeout` 等参数；
- `default`、`plan`、`accept-edits`、`auto` 模式；
- Terminal Sandbox 是否真实可用；
- 当前权限规则是否允许所需操作。

官方 CLI 参考支持 print 模式的 text/json/stream-json 输出、JSON Schema 结构化输出、模型选择、effort 和显式 print-timeout。Runtime 必须以实际安装版本的帮助信息和能力探测结果为准，不得假设所有环境完全一致。

### 10.2 执行模式边界

- `accept-edits` 仅代表工作区文件编辑自动批准，终端命令仍受命令权限规则控制。
- `auto` 只有在当前 CLI 版本、操作系统、账号和 Terminal Sandbox 满足官方要求时才可使用。
- 如果 `auto` 不可用或实际退回 `default`，必须识别并暂停无人值守执行。
- 禁止使用 `--dangerously-skip-permissions` 绕过安全审批。
- `--sandbox` 不代表任何平台上都一定成功启用沙箱；必须核验实际能力。
- `--print-timeout` 默认 `0s`，表示不设置 CLI 内部时限。Runtime 必须按任务设置显式超时，父进程 watchdog 应晚于 CLI 超时并负责终止完整子进程树。

### 10.3 模型 Profile 与 CLI 参数映射

Neon、Carbon、Hydrogen、Astra、Sol、Orchestrator 是工作台逻辑 Profile，不是固定 Provider 模型 ID。

- `Orchestrator` 是 Neon + Hydrogen 的组合调度 Profile，不得直接当作单一模型 slug。
- 真实模型 slug、effort 和 mode 由当前 CLI 能力探测确定。
- 逻辑 effort 与 CLI 实际参数必须通过 Adapter 映射。
- 模型不支持指定 effort 时，不得静默改为更低档；应使用既有批准的替代路由或 BLOCKED。
- 模型列表和请求参数不能作为本次调用身份核验的唯一证据。

官方参考：
- https://antigravity.google/docs/cli/reference
- https://antigravity.google/docs/cli/headless
- https://antigravity.google/docs/cli/modes
- https://antigravity.google/docs/cli-permissions

---

## 十一、Token 与质量的量化验收

### 11.1 用量采集

每次模型调用尽可能记录：

- task_id、stage、run_id、attempt_id；
- provider、client、requested_profile、requested_model_id、resolved_model_id；
- thinking/effort、session_id；
- input_tokens、output_tokens、cached_tokens、reasoning_tokens（Provider 可提供时）；
- 实际费用或额度数据来源；
- 调用次数、耗时、重试次数和升级原因。

平台不提供某项真实用量时记为 N/A，不得按字符数或模型自述推算为真实 Token。

### 11.2 Token 优化对照

以相同或难度相当的任务建立对照：

- 对照组：现有基线流程；
- 实验组：预索引、结构化上下文、阶段隔离、高内聚任务合包、确定性前置门禁和累计 Diff 增量 Review。

比较指标：

| 指标 | 统计方式 |
|---|---|
| 单任务输入 Token | 记录真实 Provider usage |
| 单任务输出 Token | 记录真实 Provider usage |
| 单任务模型调用数 | 按 run_id 统计 |
| 重复上下文占比 | 对重复注入的上下文内容做可复核统计 |
| 无效重试数 | 同根因重复调用次数 |
| 任务完成耗时 | 从冻结计划到交付的实际时间 |
| 单任务真实费用 | 按平台账单或用量面板记录 |

使用中位数和 P90 等统计观察分布。样本数量和对照口径由试点计划确定；未实测前不承诺固定节省比例。

### 11.3 质量不下降验收

Token 下降必须同时满足：

- 必需确定性门禁均有真实执行记录；
- P0 / P1 Findings 无未关闭项；
- Review 的 base SHA、head SHA、Diff SHA 完全对应；
- Reviewer 作者排除和身份独立性通过；
- 需求验收项覆盖率不下降；
- 首轮 Review 有效问题、误报、返工和交付后缺陷均有记录；
- 高风险任务仍执行既有 human-gate；
- 不因压缩上下文而遗漏关键调用链、业务规则、接口或安全证据。

若 Token 下降但缺陷逃逸、返工、误报或验收遗漏增加，则该优化策略判定失败，应恢复原上下文或模型路由配置。

### 11.4 成本保护

- 不设置为了降低成本而自动降级模型的策略。
- 可以设置用量告警、单阶段预算观察和用户配置的任务预算。
- 达到显式预算或重试上限时暂停、汇报和请求授权，不自动切换弱模型。
- 同错熔断、超时、进程残留和异常调用必须有确定性保护。
- 成本优化不能覆盖安全、质量和独立 Review 门禁。

---

## 十二、分阶段实施路线与退出门禁

实施顺序遵循现有《多引擎多终端自动化研发实施计划》，不得因为 Token 优化需求绕过状态与安全底座。

| 阶段 | 核心工作 | 退出条件 |
|---|---|---|
| P0 | 状态协议、CAS、ACTIVE_TASK、Writer Lease、身份取证、白名单和敏感信息扫描 | 状态不会丢失或并发覆盖；权限和身份门禁失败关闭 |
| P1 | Codex / AGY CLI Adapter、模型探测、超时、沙箱和进程树管理 | CLI 能力、拒绝、超时、结构化输出和身份未知均有测试 |
| P2 | `wb plan`、auto-plan Schema、三拓扑路由和 Context Manifest | 只规划、不修改业务源码；路由不改变既有模式语义 |
| P3 | 单终端 `wb goal` 全流程 | 完成设计、实施、确定性门禁、独立 Review、修复和交付 |
| P4 | 多终端、多 Worker、多仓协调和恢复 | 租约互斥、部分失败可恢复、基线漂移会阻断 |
| P5 | Windows / macOS / Linux 和 Finance / Zhida 项目 Adapter | 各平台真实验证；领域授权和风险门禁通过 |
| P6 | 可选 LangGraph 演进 | State Adapter、Reducer、Checkpointer 和恢复语义经契约测试 |

P0–P5 按依赖推进。P6 是可选编排增强，不是 MVP 的前置条件。

### P0–P2 之前禁止

- 开放无人值守源码写入；
- 自动覆盖已有 handoff 状态；
- 自动将身份未知的模型标记为已核验；
- 自动绕过人工门禁；
- 自动提交 main 或触发 CI/CD。

---

## 十三、验收标准

| 验收维度 | 通过标准 |
|---|---|
| 三拓扑 | CODEX_ANTIGRAVITY、CODEX_ONLY、ANTIGRAVITY_ONLY 均能正确识别能力与限制 |
| 终端组织 | SINGLE_TERMINAL、MULTI_TERMINAL 状态互不混淆 |
| 路由一致性 | 不修改 HYBRID / GPT_FULL / GEMINI_FULL 原有语义，不静默改变模型配对 |
| 不降智 | 预算压力不触发自动降档；不支持当前 Profile 时按批准路由或暂停 |
| 上下文优化 | 交接只传递必要结构化产物，关键事实和证据仍可追溯 |
| 任务合包 | 合包依据依赖和内聚度，失败可以定位，不扩大授权范围 |
| 独立 Review | 作者集合排除、实际模型身份、只读和 SHA/Diff 对齐均通过 |
| 确定性门禁 | 适用检查真实执行；未执行项不得标记 PASS |
| 仲裁 | 仅在批准范围内处理可逆细节；高风险歧义进入人工门禁 |
| 状态安全 | 并发冲突、崩溃、恢复和重复调用不会覆盖状态或授权 |
| Git 安全 | 不创建命名分支，不自动 push/merge，不破坏用户工作区 |
| 成本验收 | 使用真实 Provider 用量，按同等任务对照统计 |
| 质量验收 | P0/P1 无未关闭项，验收覆盖和缺陷指标不因优化退化 |
| 交付边界 | 不执行 CI/CD、生产部署、生产 DDL 和实盘交易 |

---

## 十四、实施边界与变更控制

本文件定义通用自动化研发需求，不代表新增 Runtime、状态 Schema、CLI Adapter 或业务项目代码已经完成。

以下内容必须建立独立实施任务并通过对应评审：

- 修改 `build_handoff.py` 和 ACTIVE_TASK 更新语义；
- 新增 handoff Schema 和迁移器；
- 新增 Runtime、CLI Adapter、Writer Lease、State Store；
- 修改模型路由职责和独立 Review 配对；
- 修改项目 Adapter、文件权限和操作授权；
- 接入数据库、生产数据、生产凭证、资金或真实账户；
- 启用自动提交、自动推送、部署或发布。

当本文与现有业务 Specs、人工裁定或项目 Adapter 冲突时，以当前冻结的业务事实和明确授权为准；冲突必须记录，不允许模型自行选择风险更大的解释。

本次文档修订只更新需求基线，不代表上述 Runtime P0–P6 阶段已实施，也不代表任何测试、构建、CLI、沙箱或模型身份已通过实测。

## 十五、双轨研发流程隔离与行业扩展

### 15.1 现有 AI 研发助手保持独立

现有 AI 研发助手仍以根级 `skills/ai-rd-workflow` 为交互式主控，保留自然语言协作、用户阶段控制、人工门禁、网页端/客户端接力和原有交付方式。自动化研发流程不是其替代品，不改变其默认入口，不强制迁移现有任务。

### 15.2 自动化研发流程独立运行

自动化研发流程由独立 Runtime 和独立入口承载。只有用户明确选择自动化入口，且 Runtime、权限、模型身份、沙箱和任务计划均满足门禁时才运行。当前仓库尚无 Runtime 执行内核，`wb plan` / `wb goal` 仍是目标接口，不得宣称已可无人值守运行。

### 15.3 共享能力与状态隔离

| 能力 | 共享策略 |
|---|---|
| 根级通用 Skills、角色规范、Review 规则 | 共享只读能力源；变更需兼容性测试 |
| 垂直领域 DOMAIN、Skills、References、Templates | 共享领域知识；按项目 Adapter 显式加载 |
| 项目事实、源码、Specs、API 契约 | 同一真实事实源，按任务冻结 SHA 读取 |
| 确定性工具 | 可复用，但每个流程独立授权、独立验收 |
| 任务状态、活动指针、租约、计划、执行日志 | 必须隔离，不共享写入 |
| Review 历史、授权历史、自动决策 | 按流程和 task_id 分别留存 |

现有助手状态根保持 `handoffs/`；自动化流程状态根使用 `automation/handoffs/`。同一 task_id 可以在不同状态根独立存在，彼此不覆盖。共享状态工具必须显式接收状态根路径，默认值继续指向现有助手的 `handoffs/`。

### 15.4 修复范围判定

- 同一缺陷同时影响两套流程，且语义确实相同：修复共享基础能力，并分别验证两套流程。
- 缺陷只存在于交互式助手：只修复助手流程，不引入 Runtime 专属行为。
- 缺陷只存在于自动化 Runtime：只修复 Runtime，不改变助手默认行为。
- 两套流程表面相似但权限、状态或生命周期不同：保留独立实现，通过稳定接口复用能力，不强行统一。

### 15.5 垂直领域扩展

每个行业复用通用流程能力，通过 `verticals/<domain>/` 扩展：

- `DOMAIN.md`：行业事实、业务边界和不可变约束；
- `adapter.yaml`：现有交互式助手的领域适配；
- `automation-adapter.yaml`：可选的自动化研发适配，默认关闭；
- `skills/`、`references/`、`templates/`、`scripts/`：行业专业能力和确定性校验；
- 行业验收门禁与必须人工确认的操作。

自动化领域适配必须引用既有领域资产，不复制第二套需求、设计、实现、Review、测试和交付流程。

### 15.6 Finance 演进

当前 AI 金融投资研发助手继续使用既有 Finance Adapter 和 12 个金融专业 Skills。下一阶段新增独立的 AI 金融投资自动化研发助手，复用 Finance 领域知识和金融专项门禁，但使用独立 Runtime、独立计划、独立任务状态和独立活动指针。自动化金融研发不获得自动下单、资金写入、生产 DDL、生产发布或 CI/CD 权限。


## 十六、自动化执行安全底座

自动化 Runtime 必须通过操作级权限、内容敏感信息扫描、可信 OS Sandbox Capability、CLI 能力探测、进程树管理和 Writer Lease fencing。现有交互式助手不强制迁移或改变默认流程。

- 现有助手状态根：`handoffs/`。
- 自动化状态根：`automation/handoffs/`。
- 未知动作、未知风险、路径越界、模型身份未知、沙箱 UNKNOWN 均 fail closed。
- Codex / AGY 仅通过受控 Adapter 构造参数；禁止绕过审批、全权限和未经授权网络。
- 自动化状态、Lease、计划和执行日志独立于助手任务。
- 当前安全底座仅有代码原语；可信 Sandbox Provider、Runtime Orchestrator 和跨平台验证尚未完成，F03 保持 BLOCKED。
