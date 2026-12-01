# 基于 LangGraph 的 AI 研发助手演进方案

> **适用仓库**：`lksharing0208/ai-software-workbench`  
> **基准分支**：`main`  
> **文档日期**：2026-12-01  
> **定位**：在不破坏现有多客户端（`clients/`）与通用/垂直 Skills 资产的前提下，提供以 LangGraph 作为核心状态机与多智能体编排引擎的架构映射、目录演进与分阶段落地方案。

---

## 一、 现有仓库资产盘点与演进目标

当前仓库已沉淀完整的提示词规范、交付模板与垂直领域插件体系，可直接作为 LangGraph 编排层的“领域知识、工具契约与交付标准”底座：

| 现有目录 / 文件 | 当前资产内容 | 在 LangGraph 方案中的角色 |
| :--- | :--- | :--- |
| `skills/`（18 个通用 Skills） | 覆盖 `intent-router`、`ai-rd-workflow`、`human-gate`、`project-analysis`、`requirement-analysis`、`architecture-design`、`api-design`、`database-design`、`design-detail`、`ui-prototype`、`design-review`、`code-implementation`、`code-refactoring`、`service-integration`、`test-design`、`code-review`、`acceptance-review`、`project-delivery` | 拆分为各 Subgraph 节点的 Prompt/Skill 注入源与阶段流转契约 |
| `.codex/agents/`（5 个角色定义） | `architect.toml`、`explorer.toml`、`implementer.toml`、`reviewer.toml`、`tester.toml` | 映射为 LangGraph 持久化角色 Subgraph 与异构模型路由配置 |
| `templates/`（6 个标准模板） | `requirements.md`、`task.md`、`checkpoint.md`、`review.md`、`worker-report.md`、`release.md` | 作为 Pointer-First 全局状态引用的标准化研发工件格式 |
| `verticals/`（5 个垂直领域） | `finance`（含 `DOMAIN.md`、`adapter.yaml`、`基线演进与中文交付规范.md` 及 12 个金融专属 Skills）、`legal`、`short-drama`、`writing`、`zhida` | 作为领域插件动态加载至 `BaseStore` 命名空间与领域子图 |
| `projects/adapter-template.md` | 外部目标项目接入适配模板 | 映射为 `Intake & Context Node` 启动时读取的项目级配置契约 |
| `scripts/` | `validate_skills.py`、`package_clients.py` | 纳入确定性校验节点与 CI 门禁，同时保持多端分发兼容 |
| `clients/`、`.claude-plugin/` | `antigravity`、`chatgpt`、`codex`、`gemini` 客户端适配与插件清单 | 作为上层多端入口或通过原生 Coding CLI 适配器桥接调用 |
| `docs/`、`.github/` | 工作台运行手册、实施规范、复盘记录、Issue/PR 模板 | 作为 `BaseStore` 组织规范底座及 Webhook/PR 自动交付模板 |

**演进总目标**：遵循**“单链路可控闭环 → 角色化多子图团队 → 记忆与沙箱工程加固 → 组织级事件自治”**四步走，将静态 Skill/模板工作台升级为**可持久化、可回溯、可人工干预、可量化评测**的 LangGraph 研发流水线。

---

## 二、 核心架构映射：AI Software Workbench × LangGraph

将工作台的核心概念逐层映射到 LangGraph 原生编排原语，避免重复造轮子：

| Workbench 架构层 | 核心职责与设计意图 | LangGraph 对应实现原语 | 对接当前仓库资产 |
| :--- | :--- | :--- | :--- |
| **Role Agents（持久化角色代理）** | 将通用模型封装为固定职责的研发角色（架构师、探索者、开发、测试、审查、文档、流程管理员） | 独立 `Subgraph` + 角色级 System Prompt / Skill 注入 + 专用 Tool 集 | `.codex/agents/*.toml`、`skills/*` |
| **Team Workspace（团队共享工作区）** | 维护需求规格、代码上下文、Diff、测试报告与评审意见的统一视图 | 强类型 `StateGraph` Schema（`TypedDict` / `Pydantic`）+ 自定义 Reducer 归并策略 | `templates/*.md` 标准工件路径 |
| **Durable Memory（持久记忆与压缩）** | 跨会话保留研发上下文，沉淀团队级架构规范与排障经验 | `Checkpointer`（SQLite/PostgreSQL 线程级断点状态）+ `BaseStore`（跨线程长期语义记忆）+ 摘要压缩节点 | `docs/工作台治理与复盘记录.md`、`verticals/*/DOMAIN.md` |
| **Tool & Native CLI Layer（执行与工具层）** | 挂载代码仓库、终端、测试框架、MCP 服务及原生 Coding CLI（如 Codex、Claude Code 等） | `ToolNode` + MCP Client Adapter + 隔离执行沙箱（Docker / E2B / 受控本地目录） | `clients/`、`scripts/validate_skills.py` |
| **SDLC Orchestration（流程编排引擎）** | 驱动“需求拆解 → 编码 → 测试验证 → 缺陷修复 → 交付”闭环 | `Conditional Edges`（条件路由）+ `Send API`（动态并行扇出）+ 确定性规则子代理 | `skills/intent-router`、`skills/ai-rd-workflow` |
| **Human Oversight（人机协同门禁）** | 人类担任战略与最终审批角色，掌控架构定稿、高危命令与 PR 合并 | `interrupt()` 静态/动态断点 + `Command(resume=...)` + Time-Travel 状态回滚 | `skills/human-gate`、`templates/checkpoint.md` |
| **Rhythm & Triggers（节奏与事件驱动）** | 定时巡检、CI 失败唤醒、GitHub Issue/PR Webhook 自动触发 | LangGraph Server Cron / Background Runs + Webhook 网关接入 | `.github/ISSUE_TEMPLATE/`、`.github/pull_request_template.md` |

---

## 三、 目标图拓扑、状态契约与目录扩展设计

### 1. 分层多智能体拓扑（Supervisor + Subgraphs）

主控图（`SDLCOrchestratorGraph`）负责生命周期流转与全局门禁，具体执行下沉到可独立测试、可灰度替换的领域子图：

1. **Intake & Context Node（需求接入与上下文装载）**  
   对应 `skills/intent-router`、`skills/project-analysis` 与 `projects/adapter-template.md`。解析 GitHub Issue 或需求单，从 `BaseStore` 检索组织规范、目标垂直领域规则（如 `verticals/finance/adapter.yaml`）与历史踩坑记录，扫描代码目录结构并创建独立特性分支。
2. **Planning Subgraph（方案与任务拆解子图）**  
   对应 `.codex/agents/architect.toml` 及 `requirement-analysis`、`architecture-design`、`api-design`、`database-design`、`design-detail`、`ui-prototype`、`design-review` 等 Skills。产出遵循 `templates/requirements.md` 与 `templates/task.md` 的结构化规格与子任务 DAG 清单；完成后调用 `interrupt()` 挂起（对应 `skills/human-gate`），等待人工确认或直接编辑后恢复。
3. **Implementation Subgraph（并行编码子图）**  
   对应 `.codex/agents/implementer.toml` 及 `code-implementation`、`code-refactoring`、`service-integration`。主控图通过 `Send API` 将无依赖的子任务扇出（Fan-out）给多个编码节点并行执行；支持工具直接修改文件，或通过适配器桥接外部 Coding CLI 执行局部重构，并产出 `templates/worker-report.md` 格式汇报。
4. **Verification Subgraph（确定性校验与异构审查子图）**  
   对应 `.codex/agents/tester.toml`、`reviewer.toml` 及 `test-design`、`code-review`、`acceptance-review`。
   - **确定性子代理（Deterministic Sub-Agents）**：直接运行编译、单测、集成测试、Lint、安全扫描及 `scripts/validate_skills.py` 等校验脚本，不依赖大模型主观判断。
   - **异构审查代理（Cognitive Diversity Review）**：刻意选用与编码阶段不同家族的模型担任测试与代码审查角色，产出 `templates/review.md`，降低同源模型“自写自查”的系统性盲区。
   - **熔断回环**：校验失败时将结构化报错日志写入状态并路由回 Implementation Subgraph；若 `retry_count` 达到上限（如 3 次）或连续两次错误签名高度一致，立即熔断并触发 `interrupt()` 交由人工排障。
5. **Delivery & Knowledge Sync Node（交付与记忆沉淀）**  
   对应 `skills/project-delivery` 与 `templates/release.md`。依据 `.github/pull_request_template.md` 自动生成规范的 PR 描述与变更文档，经 `interrupt()` 人工批准合并后，将本次任务的关键架构决策（ADR）与缺陷模式异步提炼并写入 `BaseStore`。

### 2. 核心全局状态设计（Pointer-First 原则）

为防止代码原文和长日志撑爆上下文窗口，State 中仅保存结构化元数据、门禁状态与文件路径指针，全量内容按需通过工具读取：

```python
from typing import Annotated, Literal, TypedDict
from langgraph.graph.message import add_messages
import operator


class SubTask(TypedDict):
    task_id: str
    module: str
    spec_path: str
    status: Literal["pending", "in_progress", "verified", "failed"]
    diff_ref: str | None


class WorkbenchState(TypedDict):
    # 对话与协作轨迹（配合 Compaction 节点定期裁剪）
    messages: Annotated[list, add_messages]
    # Git 系统记录锚点与领域上下文
    repo_url: str
    base_branch: str
    working_branch: str
    issue_id: str
    vertical_domain: str | None  # 如 "finance" / "legal" / None
    # 结构化研发工件引用（对应 templates/*.md 产物路径）
    plan_doc_path: str | None
    subtasks: list[SubTask]
    # 校验与熔断控制
    test_report_path: str | None
    review_findings: Annotated[list[dict], operator.add]
    last_error_signature: str | None
    retry_count: int
    max_retries: int
    # 人机审批门禁状态（对应 skills/human-gate）
    gate_status: Literal["waiting_plan", "waiting_merge", "approved", "rejected"]
```

### 3. 建议增量目录规划（与现有仓库平滑共存）

在不改动现有 `skills/`、`verticals/`、`clients/`、`templates/` 目录契约的前提下，后续实施阶段建议新增 `runtime/`（或 `workbench_graph/`）承载 LangGraph 运行时代码：

```text
runtime/
├── state.py                # WorkbenchState / SubTask 等强类型状态与 Reducer 定义
├── config.py               # 多模型路由配置、verticals 与 projects adapter 加载器
├── graphs/
│   ├── orchestrator.py     # SDLCOrchestratorGraph 主控图与条件路由
│   ├── planning.py         # Planning Subgraph（需求/架构/设计审查）
│   ├── implementation.py   # Implementation Subgraph（Send API 并行扇出）
│   ├── verification.py     # Verification Subgraph（确定性校验 + 异构审查 + 熔断）
│   └── delivery.py         # Delivery & Knowledge Sync（PR 生成 + BaseStore 沉淀）
├── tools/
│   ├── mcp_adapter.py      # MCP Server 工具封装（Git/文件/测试/GitHub）
│   ├── sandbox_runner.py   # Docker / E2B 沙箱执行器与高危命令拦截
│   └── cli_bridge.py       # 外部 Coding CLI（Codex/Claude Code）受控子进程桥接
└── memory/
    ├── checkpointer.py     # SQLite / PostgreSQL Checkpointer 工厂
    ├── store.py            # BaseStore 三层命名空间（org / project / troubleshooting）
    └── compaction.py       # 上下文摘要压缩节点
```

### 4. 多模型路由策略（认知多样性与成本分层）

* **高推理层（架构设计 / 边界用例设计 / 深度 Code Review）**：分配旗舰推理模型，追求架构完整性与漏洞检出率。
* **代码合成层（功能实现 / 单元测试编写 / 重构）**：分配代码工具调用稳定性高、长上下文表现突出的主力编程模型或原生 CLI。
* **确定性与调度层（SDLC 路由 / CI 调度 / 日志摘要 / Git 记录同步）**：分配低延迟、高指令遵循度的轻量模型，将编排开销压缩至最低。

---

## 四、 分阶段实施与演进路径

### Phase 1 · MVP 闭环：单链路可控编码助手（第 1–3 周）
* **目标**：跑通单一仓库的“需求 → 规划 → 编码 → 单测 → PR”最小可控闭环。
* **核心任务**：
  * 搭建基础 `StateGraph`，包含 Plan、Code、Test、Fix 四个核心节点与条件回环，复用 `templates/requirements.md`、`templates/task.md` 与 `templates/checkpoint.md`。
  * 接入 SQLite/PostgreSQL `Checkpointer`，在 Plan 确认与 PR 提交前设置 `interrupt()` 人工门禁（对齐 `skills/human-gate`）。
  * 封装标准文件读写、Git 操作与测试执行工具（优先以 MCP Server 形式解耦，便于后续复用）。
  * 接入 LangSmith 或 OpenTelemetry，建立基础链路追踪与 Token 监控，并通过 LangGraph Streaming 输出节点级实时进度。

### Phase 2 · 角色化团队：多子图与异构审查体系（第 4–7 周）
* **目标**：从单体 Agent 演进为多角色研发团队（Team 层），引入并行执行与质量门禁。
* **核心任务**：
  * 按 `.codex/agents/` 与 `skills/` 拆分独立 Subgraphs：Program Manager、Architect、Product Engineer、Test Engineer、Code Reviewer、Tech Writer、SDLC Process Manager。
  * 引入 LangGraph `Send API`，实现多模块/前后端无依赖子任务的并行编码与结果归并。
  * 落地多模型路由网关，实现编码模型与审查/测试模型的异构分离，打破同源幻觉。
  * 引入确定性 CI/CD 与 Git Records 子代理，将编译、安全扫描、`scripts/validate_skills.py` 校验及 Issue 状态同步彻底标准化。

### Phase 3 · 工程加固：持久记忆、沙箱隔离与 CLI 桥接（第 2–3 个月）
* **目标**：解决复杂存量项目的上下文腐烂、安全边界与跨会话知识复利问题。
* **核心任务**：
  * 上线 LangGraph `BaseStore`，按“组织规范 / 项目架构 / 历史排障”三层命名空间沉淀长期记忆，支持任务启动前自动检索与结束后异步提炼。
  * 增加 Context Compaction（上下文压缩）与 Pointer-First 工件管理，支撑大型多模块仓库长链路运行。
  * 将代码执行与测试迁入容器化沙箱（Docker/E2B），落实最小权限原则与高危命令拦截。
  * 扩展外部原生 Coding CLI 适配器（通过 PTY/受控子进程桥接），保留各厂商原生工具链的迭代红利，同时兼容 `clients/` 既有分发体系。

### Phase 4 · 组织级自治：事件驱动、跨团队协作与评测飞轮（第 4 个月及以后）
* **目标**：从“人工触发的助手”演进为“持续运转的研发组织（Organization 层）”。
* **核心任务**：
  * 接入 GitHub Webhook 与定时调度器（Cron Runs），实现新 Issue 自动分诊、CI 失败自动提交修复草案、依赖升级定期巡检。
  * 打通跨团队 Subgraph 通信协议（如业务研发团队按需调用基建/DBA/安全团队或 `verticals/*` 垂直领域子图，各自保持记忆与职责边界不泄露）。
  * 建立内部 SWE-Bench 风格回归评测集（基于真实历史 Issue/PR），实现 Prompt、模型版本与工作流变更的自动化评测与灰度发布。

---

## 五、 垂直领域接入范式（以 `verticals/finance` 为标杆）

`verticals/finance/` 已具备最完整的领域规范与 12 个专属 Skills，可作为 Phase 2–3 垂直领域接入 LangGraph 的首个标杆样板：

1. **领域规则装载**：`Intake & Context Node` 读取 `verticals/finance/adapter.yaml`、`DOMAIN.md` 与 `基线演进与中文交付规范.md`，注入对应 `BaseStore` 命名空间（如 `("verticals", "finance", "rules")`）。
2. **领域子图扩展**：将金融研究与风控类 Skills（如 `finance-market-research`、`finance-quant-research`、`finance-strategy-design`、`finance-strategy-validation`、`finance-portfolio-risk`、`finance-scenario-risk`）按“研究 → 策略设计 → 数据校验 → 回测/风控审查”挂载为可插拔子图。
3. **强制合规门禁**：在策略上线或关键数据变更前，结合 `finance-data-validation`、`finance-production-readiness` 与 `interrupt()` 强制触发人工复核。

---

## 六、 阶段验收指标矩阵

为避免项目陷入“Demo 惊艳、生产不可用”的陷阱，各阶段绑定以下量化验收门禁：

| 演进阶段 | 核心验收指标 | 建议达标基线 |
| :--- | :--- | :--- |
| **Phase 1（MVP）** | 简单需求/Bugfix 端到端 PR 一次通过率；断点恢复能力 | PR 一次编译及单测通过率 **≥ 60%**；断点恢复成功率 **100%** |
| **Phase 2（多角色）** | Review 阶段拦截有效缺陷率；多模块任务并行加速比；熔断稳定性 | 异构审查有效缺陷检出率提升 **≥ 30%**；无熔断失控事件 |
| **Phase 3（工程加固）** | 存量复杂仓库规范遵循率；上下文 Token 浪费率；沙箱逃逸事件 | 跨会话规范遵循率 **≥ 85%**；安全越权与沙箱逃逸事件为 **0** |
| **Phase 4（组织自治）** | 自动化 Issue 分诊/修复占比；评测集回归稳定性 | 常规维护类任务自动化处理占比 **≥ 40%**；模型升级评测波动可控 |

---

## 七、 关键落地风险与架构避坑要点

* **避免把 LangGraph 当成“重度聊天框架”**：研发工作台的本质是状态机驱动的工程流水线，凡是能用确定性脚本完成的事情（AST 解析、Lint、单测、Git 冲突检测、`validate_skills.py` 校验），必须做成确定性工具节点，绝不交由 LLM 猜测执行。
* **严格区分“线程状态”与“长期记忆”**：`Checkpointer` 负责单次任务的断点续传与时间旅行调试，任务结束后即可归档；真正有复利价值的架构决策（ADR）、接口约定与常见坑位，必须经过提炼后写入 `BaseStore` 或标准化 Markdown 知识库，避免把脏对话日志直接塞进长期记忆。
* **防御修复死循环与成本雪崩**：在 Implementation ↔ Verification 闭环中，除设置 `max_retries` 硬上限外，还应引入错误签名比对（`last_error_signature`）——若连续两次报错堆栈高度一致，直接提前熔断并触发 `interrupt()` 请求人工指导，避免无意义消耗 Token。
* **人机协同界面与状态透明化**：人类只有在“看得清进度、改得了中间产物”时才会信任 AI 研发团队。应在 Phase 1 末期即配合 LangGraph Streaming 输出节点级实时事件，并允许用户在 `interrupt()` 节点直接编辑 PRD 或任务列表后恢复执行。
