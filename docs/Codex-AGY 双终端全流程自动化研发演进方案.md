# Codex CLI × AGY 双终端全流程自动化研发演进方案

> **适用仓库**：`lksharing0208/ai-software-workbench` 及接入工作台的业务仓库（首批试点：`lksharing0208/ai-financial-investment-assistant`）  
> **基准分支**：`main`  
> **配套规范**：`docs/多模型路由与成本控制规范.md`、`docs/网页端与客户端协同接力规范.md`、`docs/基于 LangGraph 的 AI 研发助手演进方案.md`  
> **文档日期**：2026-12-02  
> **定位**：承接当前 `handoffs/`（协议 `v1.1.0`）手工接力基线，作为通往 `LangGraph`（`SDLCOrchestratorGraph`）的实战中间态，落地 **“Codex CLI 设 Goal 拆解 → 0 Token 状态机监控 → AGY 按任务动态切模型开发 → 确定性门禁拦截 → 隔离 Codex CLI 自动盲审”** 的全流程自动化闭环。

---

## 一、 当前仓库核验基线与核心缺口

### 1. 六仓核验基线（截至 2026-12-02）

| 仓库 | 当前 `main` 基线 SHA | 现有核心资产 | 在本演进方案中的定位 |
| :--- | :--- | :--- | :--- |
| `ai-software-workbench` | `3a437d24ce96543a765c4d585e2eb6775dd6430e` | 18 个通用 Skills、`.codex/agents/*.toml`、`docs/多模型路由与成本控制规范.md`、`scripts/build_handoff.py`、`templates/handoff-state.schema.json`（v1.1.0） | **自动化编排内核与路由策略单一事实源**（新增 `runtime/` 承载调度与 CLI 桥接） |
| `ai-financial-investment-assistant` | `5ace38b2dc72431210765bee9e8bcdc927875f5b` | `handoffs/ACTIVE_TASK.json`、`TASK-20261130-SCREENER`、`TASK-20261201-BACKTEST-TRADING-DESIGN`、五仓迁移与人工门禁规范 | **首批多仓自动化试点总控仓**（通过 `orchestrator.config.json` 接入，零业务代码侵入） |
| `ai-finance-backend` | `b8783966264d65d1d71a1d31da52e2b5a3ddb18d` | FastAPI 业务后端、交易预检、已对齐统一 `handoffs` 规范 | 试点子仓（提供 `pytest` 确定性门禁） |
| `ai-finance-front` | `9a27153a384d983e417beffc4c30ce5242d8fd54` | Vue 3 + Vite 前端、已对齐统一 `handoffs` 规范 | 试点子仓（提供 `npm run typecheck && npm run build` 门禁） |
| `mcp-server-finance-data` | `6e97439ce0fbe0ff075c15c8463ada5ce88352df` | 策略引擎、状态机与数据 MCP、已对齐统一 `handoffs` 规范 | 试点子仓（提供干净检出导入检查 + `pytest` 门禁） |
| `ai-finance-assistant` (`specs`) | `de39ae1fbc876364ea36faa974eb7d49b279324a` | 需求规格、状态机与回测契约 | 只读契约基准仓（严禁编码阶段静默篡改） |

### 2. 现有基线到“全流程自动化”的四大缺口

1. **交接仍依赖人工触发**：`scripts/build_handoff.py` 已实现多仓 SHA 采集、分仓 Diff 统计和三件套生成，但“开发完成 → 打包 → 切终端启动评审 → 打回修复”仍需人工手动切换窗口与粘贴触发。
2. **模型身份无法自动取证（已触发实际阻塞）**：在 `ai-financial-investment-assistant` 最新提交 `5ace38b2`（`docs/screener/工程设计独立复审.md`）中，因缺少可核验的运行模型 ID 与思考档位记录，`state.json` 中 `identity_verified` 长期为 `false`，导致独立签署门禁保持 `WAITING_INPUT`。
3. **缺少 CLI 桥接层与路由执行器**：`docs/基于 LangGraph 的 AI 研发助手演进方案.md` 已规划 `runtime/config.py` 与 `runtime/tools/cli_bridge.py`，但目前仓库内尚未落地任何 `runtime/` 运行时代码。
4. **Windows 下非交互 CLI 存在隐性故障模式**：`agy -p` 在权限不足时可能出现“软拒绝但返回退出码 0”；默认 `--print-timeout` 为 `5m`，复杂开发易被截断；若监控与评审共用同一 `codex` 会话，会破坏异构盲审隔离性并导致上下文成本失控。

---

## 二、 目标架构：四层解耦闭环（不破坏现有规范）

为同时满足 **“Codex 设目标并把关评审 + AGY 动态切模型开发 + 0 Token 监控省成本 + 严格异构盲审”**，采用四层解耦架构：

```text
[层 1：目标入口]  Codex CLI（交互会话 · Astra High）
                    │ 1. 接收 Goal → 核验多仓基线 → 判定 L1/L2/L3 风险
                    │ 2. 生成/更新 handoffs/<TASK_ID>/state.json 与文件白名单
                    │ 3. 触发本地调度器（不占用 Codex 会话轮询）
                    ▼
[层 2：监控内核]  runtime/orchestrator.py（0 Token Python 确定性状态机）
                    │ 4. 校验 writer_lease 写锁与工作区基线
                    │ 5. 查 runtime/config.py 路由表，决定本轮模型与思考档位
                    ├──► [层 3：动态执行] agy -p（按阶段切换 Hydrogen / Orchestrator / Neon / Carbon）
                    │      └─ 校验退出码 + stderr 无软拒绝 + 真实 git diff 非空
                    │      └─ 自动回填 runtime_model_id 与 identity_verified = true
                    │
                    ├──► [0 Token 确定性门禁] pytest / typecheck / build / validate_skills.py
                    │      └─ 失败 → 截断报错前后 30 行 + 归一化错误签名哈希
                    │      └─ 同错连续 2 次或 retry >= 3 → 熔断挂起（requires_human = true）
                    │      └─ 未熔断 → 按阶梯升档打回 AGY 修复（0 评审 Token 浪费）
                    │
                    ├──► [打包证据] scripts/build_handoff.py 刷新 state.json 与 evidence-bundle.md
                    │
                    └──► [层 4：隔离盲审] codex exec（全新无历史子进程 + .codex/agents/reviewer.toml）
                           └─ 仅输入：冻结裁定路径 + 契约指针 + 真实 Diff + 实测日志
                           └─ 强制输出符合 review-verdict.schema.json 的结构化 JSON
                           ├─ PASS    → 释放 writer_lease → waiting_merge（等人工合并）
                           ├─ REVISE  → P0/P1 写入 next-prompt.md → retry+1 回流 AGY 修复
                           └─ BLOCKED → 写入阻断原因 → requires_human = true 暂停
```

### 核心架构不变量（Hard Invariants）
1. **监控与盲审物理隔离**：`orchestrator.py`（0 Token）负责状态机循环与进程监控；每次评审必须拉起**全新无状态 `codex exec` 子进程**，彻底杜绝“看过开发过程再自审”的盲区。
2. **可核验身份自动闭环**：`cli_bridge.py` 强制记录每次调用的实际 CLI 命令、解析后的真实模型 slug、思考档位、起止时间戳与输出摘要，自动写入 `state.json`，将 `identity_verified` 升级为 `true`。
3. **L3 金融红线硬阻断**：当 `state.json` 中 `risk_level == "L3"` 且存在未确认裁定（如 `P-01~P-08`）、DDL 变更或生产启用请求时，自动化闭环仅允许在“设计修订 ↔ 独立盲审”内流转，**严禁自动执行代码落库、DDL 或生产发布**。

---

## 三、 动态模型路由与阶梯升级契约

完全对齐 `docs/多模型路由与成本控制规范.md` 的 **3.2 跨池升级路由（Gemini 主力开发 + GPT 独立评审）** 与 **HYBRID** 模式，并映射到实际 CLI 参数：

| 阶段 / 触发条件 | 目标 CLI | 模型别名（动态解析 slug） | 思考档位 / 模式 | 触发条件与失败升级路径 |
| :--- | :--- | :--- | :--- | :--- |
| **Goal 拆解与规划** | `codex`（入口） | `Astra` | `High` / `Extra High` | 人工下达 Goal 时启动，写入 `state.json` 后交出控制权 |
| **常规开发 / 单测 / UI 微调** | `agy -p` | `Hydrogen` | `--effort medium --mode=accept-edits` | L1 任务或单文件改动起步；单测失败升档至 `Neon` |
| **常规多文件开发** | `agy -p` | `Orchestrator` | `--effort high --mode=accept-edits` | L2 跨文件常规开发起步 |
| **核心业务开发 / 缺陷修复** | `agy -p` | `Neon` | `--effort high --mode=accept-edits` | 核心业务逻辑实现，或 Attempt 1 确定性门禁/评审打回修复 |
| **高难度开发 / 疑难排障 / 设计盲审** | `agy -p` | `Carbon` | `--effort high`（评审加 `--mode=plan`） | Attempt 2 升级攻坚、重大架构改造、或评审 Codex 产出的设计稿 |
| **0 Token 确定性门禁** | Python 子进程 | 无（0 Token） | 确定性脚本 | 每次 `agy` 修改后强制执行；不通过绝不唤醒 Codex 评审 |
| **常规代码独立盲审（L1/L2）** | `codex exec` | `Astra` | `Medium` | 隔离新进程，挂载 `.codex/agents/reviewer.toml` |
| **核心代码盲审（L2 复杂 / L3）** | `codex exec` | `Astra` | `High` | 隔离新进程，严格校验冻结裁定与分仓 Diff |
| **金融安全 / 最终验收（L3）** | `codex exec` | `Astra` | `Extra High` | 仅限 L3 终审；输出 `PASS` 后仍需人工门禁合并 |

---

## 四、 目录扩展与状态契约演进

严格复用 `docs/基于 LangGraph 的 AI 研发助手演进方案.md` 已预留的 `runtime/` 路径，确保后续迁入 LangGraph 零返工。

### 1. `ai-software-workbench` 增量目录结构

```text
ai-software-workbench/
├── runtime/                             # 【新增】轻量确定性编排运行时（未来 LangGraph 直接挂载）
│   ├── config.py                        # 落地 WORKBENCH_ROUTING_CONFIG、agy models 动态别名映射
│   ├── orchestrator.py                  # 0 Token 状态机主控（Lease、Gate、熔断、闭环循环）
│   └── tools/
│       └── cli_bridge.py                # agy -p 与 codex exec 受控子进程适配器（含软拒绝检测）
├── templates/
│   ├── handoff-state.schema.json        # 【升级 v1.1.0 → v1.2.0】补齐 execution_telemetry 与 file_whitelist
│   └── review-verdict.schema.json       # 【新增】强制 codex exec 盲审输出的结构化裁决 Schema
├── clients/antigravity/
│   └── settings.example.json            # 【新增】Windows 最小权限 permissions.allow 白名单模板
├── scripts/
│   └── build_handoff.py                 # 【升级】支持自动写入 runtime_model_id / identity_verified / verified_at
└── skills/ai-rd-workflow/
    └── SKILL.md                         # 【升级】增加 Codex CLI 接收 Goal 后触发 orchestrator.py 的标准指令
```

### 2. 业务项目仓接入配置（以 `ai-financial-investment-assistant` 为例）

在项目根目录新增轻量化 `orchestrator.config.json`（不侵入业务源码）：

```json
{
  "project_id": "ai-financial-investment-assistant",
  "vertical_domain": "finance",
  "default_mode": "HYBRID",
  "repos": {
    "primary": ".",
    "backend": "../ai-finance-backend",
    "front": "../ai-finance-front",
    "mcp": "../mcp-server-finance-data",
    "specs": "./specs"
  },
  "deterministic_gates": {
    "backend": ["pytest -q"],
    "front": ["npm run typecheck", "npm run build"],
    "mcp": ["pytest -q"],
    "workbench_skills": ["python ../ai-software-workbench/scripts/validate_skills.py"]
  },
  "l3_human_gate_paths": [
    "**/migrations/**",
    "**/config/rules/**",
    "docs/screener/当前演进基线与人工裁定.md"
  ]
}
```

### 3. `handoff-state.schema.json`（v1.1.0 → v1.2.0）兼容扩展字段

保持对现有 `v1.1.0` 完全向后兼容，仅增量补充 3 个可选块：
- `execution_telemetry`：记录每轮调用的 `cli`（`agy`/`codex`）、`requested_profile`、`resolved_model_slug`、`effort`、`exit_code`、`soft_denied`、`duration_sec`、`changed_files_count`。
- `review_verdict`：结构化记录最新一轮盲审结论（`verdict`、`p0_count`、`p1_count`、`p2_count`、`review_report_path`、`reviewer_verified_identity`）。
- `file_whitelist`：由 Goal 入口层锁定的本轮允许改动文件 glob 列表；`agy` 写完后由 `orchestrator.py` 校验 `git diff --name-only`，越界修改直接回滚并拦截。

---

## 五、 四阶段分步演进路线图

### Phase 1 · CLI 桥接与可核验身份底座（第 1 周）
**核心目标**：在 Windows 环境下跑通 `agy -p` 与 `codex exec` 的非交互确定性调用，彻底解决 `identity_verified: false` 问题。
- **交付项**：
  1. 实现 `runtime/config.py`：内置 `WORKBENCH_ROUTING_CONFIG` 与启动期 `agy models` 自动探针，将逻辑别名（`Hydrogen`/`Neon`/`Carbon`/`Orchestrator`）动态映射为本地真实可用 slug。
  2. 实现 `runtime/tools/cli_bridge.py`：
     - `run_agy(...)`：支持 `--model`、`--effort`、`--mode`、`--output-format json`、`--print-timeout`（默认 15m–20m，父进程超时 = `print-timeout + 60s`）；强制解析 `stderr` 与 `git diff`，识别 Windows 下“退出码 0 但权限软拒绝”的假成功。
     - `run_codex_review(...)`：以隔离无状态进程调用 `codex exec`，加载 `.codex/agents/reviewer.toml` 并按 `review-verdict.schema.json` 校验输出。
  3. 输出 `clients/antigravity/settings.example.json`：固化工作区最小权限白名单，明确禁止 `git push --force`、DDL 执行、破坏性删除。
  4. 升级 `scripts/build_handoff.py`：新增 `--runtime-model-id`、`--identity-verified`、`--verified-at` 参数，自动写入 `state.json`。
- **退出标准**：单条命令可验证 `agy` 只读/修改与 `codex exec` 盲审均能无人工交互完成，且 `state.json` 自动产出 `identity_verified: true`。

### Phase 2 · 0 Token 状态机闭环与自动盲审（第 2 周）
**核心目标**：实现“Goal → AGY 开发 → 确定性门禁 → Codex 自动盲审 → 不通过自动打回修复”的无人值守闭环。
- **交付项**：
  1. 实现 `runtime/orchestrator.py`：
     - 启动前校验 `handoffs/ACTIVE_TASK.json`、多仓 `base_sha` 与 `writer_lease` 互斥锁；
     - 串联 `IMPLEMENTING → DETERMINISTIC_GATE → BUILD_HANDOFF → BLIND_REVIEW → (PASS | REVISE | BLOCKED)` 状态机；
     - 实现报错堆栈前后 30 行截断 + 归一化哈希写入 `retry_control.last_error_signature`（连续 2 次同错或 `retry_count >= 3` 自动熔断）；
     - 实现 `file_whitelist` 越界改动检测。
  2. 新增 `templates/review-verdict.schema.json` 并升级 `templates/handoff-state.schema.json` 至 `v1.2.0`。
  3. 更新 `skills/ai-rd-workflow/SKILL.md` 与 `clients/codex/README.md`：固化 Codex CLI 接收 Goal 后的标准启动指令。
- **退出标准**：在 `ai-software-workbench` 自身挑一个 L1/L2 改造任务，跑通“故意引入单测报错 → 0 Token 门禁拦截 → AGY 升档自修 → Codex 隔离盲审通过”全链路。

### Phase 3 · 金融五仓试点与分级自治（第 3–4 周）
**核心目标**：在 `ai-financial-investment-assistant` 及关联四仓上线运行，验证多仓联动与金融 L3 合规门禁。
- **交付项**：
  1. 在 `ai-financial-investment-assistant` 落地 `orchestrator.config.json`，绑定五仓本地路径与各仓确定性校验命令。
  2. **L1/L2 全自动闭环试点**：优先选取前端组件微调、单元测试补齐、契约校验等任务，允许 `agy (Hydrogen/Orchestrator/Neon)` 与 `codex exec (Astra Medium/High)` 在 3 轮内自动收敛，最终停在 `waiting_merge` 等待人工合并。
  3. **L3 半自动安全闭环试点**：针对 `TASK-20261130-SCREENER` 与 `TASK-20261201-BACKTEST-TRADING-DESIGN`，启用“设计修订 ↔ 独立盲审”自动循环，但对 `l3_human_gate_paths`（DDL、规则阈值、生产启用）强制硬阻断并写入 `requires_human: true`。
- **退出标准**：完成至少 3 个真实多仓任务交付；跨仓 SHA 锚定零错乱；L3 敏感路径拦截率 100%。

### Phase 4 · 平滑升迁至 LangGraph 编排引擎（第 2 个月及以后）
**核心目标**：与 `docs/基于 LangGraph 的 AI 研发助手演进方案.md` 汇合，从单线顺序闭环升级为可并行、可时间旅行、带长期记忆的组织级工作台。
- **交付项**：
  1. **零返工迁移**：将 Phase 1–2 的 `runtime/tools/cli_bridge.py` 与 `runtime/config.py` 直接挂载为 LangGraph `Implementation Subgraph` 与 `Verification Subgraph` 的执行节点；`handoff-state.schema.json` 直接映射为 `WorkbenchState`。
  2. **多仓并行扇出**：引入 LangGraph `Send API`，在 `backend` / `front` / `mcp` 无强依赖的契约实现阶段并行调度多个 `agy` 工作进程（各自持有独立文件白名单）。
  3. **持久记忆与断点续传**：接入 PostgreSQL/SQLite `Checkpointer`（替代纯文件断点）与 `BaseStore`（将 `codex` 盲审高频发现的缺陷模式自动沉淀为项目级规范，反向注入后续 `agy` 提示词）。

---

## 六、 量化验收基线与风险控制清单

### 1. 阶段验收指标矩阵

| 阶段 | 核心量化指标 | 验收达标线 |
| :--- | :--- | :--- |
| **Phase 1（CLI 桥接）** | 模型身份核验率；Windows 软拒绝漏报数 | `identity_verified == true` 占比 **100%**；软拒绝漏报为 **0** |
| **Phase 2（自动闭环）** | 0 Token 门禁前置拦截率；同错死循环次数 | 确定性脚本前置拦截率 **≥ 70%**；同错无限循环为 **0** |
| **Phase 3（五仓试点）** | L1/L2 任务 3 轮内自动收敛率；L3 红线越权数 | 自动收敛率 **≥ 65%**；高成本模型调用占比 **≤ 25%**；L3 越权为 **0** |
| **Phase 4（LangGraph）** | 多仓并行提速比；长链路上下文 Token 降幅 | 多模块并行耗时降低 **≥ 35%**；上下文 Token 浪费降低 **≥ 40%** |

### 2. 关键落地红线
- **禁止跳过确定性门禁**：`orchestrator.py` 代码层面硬编码校验，凡 `DETERMINISTIC_GATE` 未全绿，禁止调用 `run_codex_review()`。
- **禁止未授权覆盖与越界写**：每轮 `agy` 执行前记录 `git status`，执行后校验改动路径必须完全落于 `file_whitelist` 内；超出白名单立即提示并阻断提交。
- **禁止自动合并主分支与自动执行 DDL**：自动化闭环的终点严格锁定在特性分支的 `waiting_merge` 状态，最终合并与数据库变更永远保留在人工门禁之后。
