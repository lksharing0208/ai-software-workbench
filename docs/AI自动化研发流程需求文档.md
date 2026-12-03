# AI 自动化研发流程需求文档（PRD / SRS）

> **文档定位**：基于 `ai-software-workbench` 既有基线，追加一套“**双轨并行、去中间人工门禁、兼容双端与单端拓扑、纯流程降 Token + 生产级模型不降智**”的全流程自动化研发链路需求规格说明书。  
> **适用范围**：通用底座 `lksharing0208/ai-software-workbench`；首批接入试点 `lksharing0208/ai-financial-investment-assistant`（金融五仓）与 `lksharing0208/ai-recruitment-assistent`（AI 职达四域）。  
> **基准基线**：`ai-software-workbench@main`（含 `handoffs/` 协议 v1.1.0、18 个通用 Skills、`.codex/agents/*.toml`、`docs/多模型路由与成本控制规范.md`、`docs/多引擎多终端自动化研发实施计划.md`、`docs/Codex-AGY 双终端全流程自动化研发演进方案.md`）。  
> **更新日期**：2026-12-03

---

## 一、 需求背景与建设目标

### 1. 现状痛点
1. **跨端接力人工负担重**：当前“开发 → 打包证据 → 切终端启动评审 → 粘贴打回修复”仍需人工手动切换窗口与粘贴提示词，打断研发心流。
2. **中间人工门禁过多**：常规功能的方案确认、细节歧义、单测修复与代码评审均需人工介入拍板，导致人类被迫陷入过程微操，而非聚焦产品功能与交付效果。
3. **无效 Token 浪费严重**：80% 的 Token 消耗并非来自模型本身太强，而是来自“长对话 $O(N^2)$ 上下文滚雪球 + 盲扫代码库 + 碎步调用反复重传 + 带编译/单测报错进评审 + 同错空转”。
4. **模型身份取证缺失**：人工手填模型名无法证明异构独立性（如 `state.json` 中 `identity_verified: false` 导致独立签署门禁阻塞）。

### 2. 建设目标
在不破坏现有 **“网页端 + 人工门禁 + 客户端”** 工作流的前提下，复用现有 Skills、角色定义与交接协议，追加一套完整的 **全自动研发链路（Auto Track）**：
* **人类只做首尾两件事**：起点梳理并输入功能需求（`/plan` / `/goal`），终点审阅交付成果并提出改进想法（`/refine`）。
* **兼容双终端与单终端拓扑**：同一套 `wb` 确定性编排内核原生支持 **双端协同（`CODEX_ANTIGRAVITY`）** 以及 **单端独立运行（`ANTIGRAVITY_ONLY` / `CODEX_ONLY`）**。
* **不限额、不降智、纯流程压降 Token**：**不做硬性额度消耗限制，不强制降低模型思考等级或切换低能力模型**；严格按生产级代码质量要求为各阶段匹配最合适的强模型，依靠“0 Token 静态预索引 + 按阶段物理重置会话 + 高内聚任务合包 + 0 Token 前置门禁 + 增量 Diff 盲审”压低总 Token 消耗并确保一次高质量收敛。
* **安全可控、零侵入**：通过独立特性分支与沙箱白名单兜底安全，不修改既有手工流程，不侵入业务源码。

---

## 二、 双轨并行原则与多拓扑生产级模型矩阵

### 1. 双轨共存设计
| 对比维度 | Track A：既有基线（完全保留，零改动） | Track B：新增全自动链路（复用追加） |
| :--- | :--- | :--- |
| **适用场景** | 强合规/生产变更/需人工逐棒把关的任务 | 日常功能研发、原型验证、重构、缺陷批量修复 |
| **人类参与点** | 需求、设计、代码、合并各阶段人工门禁 | **仅首尾两端**：梳理功能 + 针对交付提改进意见 |
| **中间确认与评审** | `skills/human-gate` 暂停等人 | **高阶 AI 仲裁官**（`Astra Extra High` / `Carbon High`）自动评审拍板 |
| **复用资产** | 原始事实源（`skills/`、`.codex/agents/`、`verticals/`、`build_handoff.py`） | 只读复用同一套资产，仅新增 `runtime/auto/` 与 `.codex/prompts/` |
| **状态与分支隔离** | 沿用现有 `handoffs/` 与分支规则 | 强制独立分支 `auto/<TASK_ID>`（或 detached worktree）；`state.json` 标记 `execution_track: "FULL_AUTO"` |

### 2. 三拓扑生产级模型选型矩阵（按职责选最合适，不强制降配）

| 研发阶段 | 生产级职责要求 | 双端协同（`CODEX_ANTIGRAVITY`） | 纯 AGY 单端（`ANTIGRAVITY_ONLY`） | 纯 Codex 单端（`CODEX_ONLY`） |
| :--- | :--- | :--- | :--- | :--- |
| **需求拆解与架构设计** | 准确识别边界、契约、事务与并发风险 | Codex `Astra` (`High` / 复杂架构 `Extra High`) | AGY `Neon` (`High`) / 复杂架构 `Carbon` (`High`) | Codex `Astra` (`High` / `Extra High`) |
| **独立设计盲审** | 静态挑出接口冲突、遗漏边界与不可落地项 | AGY `Carbon` (`High`, `--mode=plan`) | AGY `Carbon` (`High`, `--mode=plan`) | 隔离 `codex exec` `Astra` (`High`) |
| **核心业务与高难编码** | 生产级健壮性、零幻觉、严格遵循项目规范 | AGY `Neon` (`High`) / 疑难攻坚 `Carbon` (`High`) | AGY `Neon` (`High`) / `Carbon` (`High`) | Codex `Astra` (`High`) |
| **多文件联动实现** | 跨模块接口/实现/单测协同落地 | AGY `Orchestrator` (`High + Medium`) | AGY `Orchestrator` (`High + Medium`) | Codex `Astra` (`High`) |
| **标准单测 / 局部微调** | 模式清晰、确定性高、追求响应速度 | AGY `Hydrogen` (`Medium`) | AGY `Hydrogen` (`Medium`) | Codex `Astra` (`Medium`) |
| **独立代码盲审与仲裁** | 零偏见红队审查真实 Diff，拦截 P0/P1 缺陷 | 隔离 `codex exec` `Astra` (`High` / 核心 `Extra High`) | 隔离 `agy -p` `Carbon` (`High`, `--mode=plan`) | 隔离 `codex exec` `Astra` (`High` / `Extra High`) |
| **交付简报汇总** | 基于真实 Diff 与日志做结构化摘要 | AGY `Hydrogen` (`Medium`) 或 Codex `Sol/Astra` (`Medium`) | AGY `Hydrogen` (`Medium`) | Codex `Astra` (`Medium`) |

---

## 三、 需求总览清单

| 需求编号 | 类别 | 需求名称 | 优先级 | 核心目标 |
| :--- | :--- | :--- | :--- | :--- |
| **FR-01** | 功能 | 极简人类交互指令体系（`/plan`、`/goal`、`/refine` 及 `wb` 包装器） | P0 | 将人类操作收敛为起点提需求、终点提改进 3 条指令 |
| **FR-02** | 功能 | 角色化任务拆解、多拓扑适配与高内聚合包（`auto-plan.json`） | P0 | 支持双端/单端拓扑，将同模块契约+实现+单测合包为最小清晰任务卡 |
| **FR-03** | 功能 | 0 Token 确定性状态机监控内核与按阶段会话隔离 | P0 | 每阶段拉起全新无历史进程，消除长对话 $O(N^2)$ 上下文膨胀 |
| **FR-04** | 功能 | 0 Token 静态预索引与 CLI 防假成功执行层 | P0 | 消灭模型盲扫仓库；动态解析模型 slug 并拦截 Windows 权限软拒绝 |
| **FR-05** | 功能 | 0 Token 确定性质量门禁与同错一步到位根因升级 | P0 | 编译/Lint/单测全绿才进盲审；同错 2 次立即切高阶根因诊断，不空转 |
| **FR-06** | 功能 | 去人工门禁的高阶 AI 仲裁官（`arbiter.py`） | P0 | 用高思考强模型替代中间人工确认与歧义拍板，并全量留痕 `auto-decisions.md` |
| **FR-07** | 功能 | 物理隔离的 Pointer-First 增量 Diff 独立盲审 | P0 | 全新无状态进程只审增量 Diff 与上轮 Findings，强制输出严格裁决 JSON |
| **FR-08** | 功能 | 极简交付简报与多仓无侵入接入 | P1 | 输出人类一眼可读的交付简报；支持金融五仓与 AI 职达四域配置接入 |
| **NFR-01** | 非功能 | 沙箱与分支绝对安全红线 | P0 | 强制 `auto/<TASK_ID>` 分支，硬拦截 `main` 合并、生产 DDL 与实盘操作 |
| **NFR-02** | 非功能 | 模型身份自动取证与审计闭环 | P0 | 自动回填真实 `runtime_model_id` 与 `identity_verified: true` |
| **NFR-03** | 非功能 | 纯流程 Token 压降与防死循环保护（不做强制降智限流） | P0 | 通过 6 大上下文工程杠杆降耗，绝不以强制降档/换弱模型牺牲生产代码质量 |
| **NFR-04** | 非功能 | 既有基线兼容与 LangGraph 平滑演进 | P1 | 零破坏 Track A；`cli_bridge.py` 等模块可无缝迁入后续 LangGraph 节点 |

---

## 四、 功能需求详解

### FR-01：极简人类交互指令体系
在 `ai-software-workbench/.codex/prompts/` 下新增 3 条独立快捷指令（并由 `wb plan / wb goal / wb refine / wb resume` 提供跨 CLI 统一入口），不覆盖既有指令：
1. **`/plan <功能描述>`（可选前置梳理）**：
   * 先由 0 Token 静态预索引脚本扫描基线 SHA 与代码结构，再触发主控角色输出功能拆解、涉及文件白名单及预期效果，生成 `handoffs/<TASK_ID>/auto-plan.json`。
2. **`/goal <功能描述 | TASK_ID>`（一键全自动闭环）**：
   * 若传入自然语言功能描述，自动完成拆解并直接启动全自动执行；若传入已有 `TASK_ID`，直接加载 `auto-plan.json` 启动。全程零人工微操，直至产出《交付与审阅简报》。
3. **`/refine <TASK_ID> "<改进想法>"`（交付后增量迭代）**：
   * 承接针对交付成果提出的自然语言反馈（调整交互、补充字段、推翻某条 AI 自主决策），在原 `auto/<TASK_ID>` 分支上增量拆解、修改、重跑门禁与增量盲审并输出新版简报。

### FR-02：角色化任务拆解、多拓扑适配与高内聚合包
* 新增 `templates/auto-plan.schema.json` 与 `config/workflow-optimization.yaml`，支持根据当前环境自动选用 `CODEX_ANTIGRAVITY`、`ANTIGRAVITY_ONLY` 或 `CODEX_ONLY` 拓扑。
* **高内聚任务合包原则**：在 `task_decomposer.py` 中按模块边界合并琐碎步骤——同一子仓、同一文件白名单内的“契约 + 实现 + 对应单元测试”合并为**单次清晰任务卡**交由主力模型一次成型，避免拆成多次碎调用重复灌入系统提示词与规范。跨仓任务仅按依赖边界拆分（如 `mcp → backend → front`）。

### FR-03：0 Token 确定性状态机监控内核与按阶段会话隔离
* 新增 `runtime/auto/runner.py`，主链路：`PRE_INDEX → INIT_BRANCH → DESIGN → DESIGN_REVIEW → IMPLEMENT → DETERMINISTIC_GATE → BUILD_HANDOFF → CODE_BLIND_REVIEW → DELIVERY`。
* **按阶段物理重置会话**：每个阶段均拉起全新无历史上下文的独立 CLI 进程，只喂入“角色规范指针 + 阶段目标 + 上游精简产物（`context-index.md` / `diff.patch`）”，彻底打破长对话 $O(N^2)$ 上下文膨胀。
* **租约与白名单守卫**：自动领取/释放 `writer_lease`；每轮研发结束比对 `git diff --name-only` 与 `file_whitelist`，越界立即拦截。

### FR-04：0 Token 静态预索引与 CLI 防假成功执行层
* **0 Token 静态预索引**：在规划与编码前，由本地 Python 脚本先生成目录树、`git status`、POM/`package.json` 依赖摘要及 `rg`/AST 命中的类与接口行号索引，写入 `handoffs/<TASK_ID>/context-index.md`，消除模型盲扫仓库（单次勘探上下文可压降 50%–70%）。
* **CLI 适配与防假成功**（`runtime/tools/cli_bridge.py`）：
  * 启动时执行 `agy models` 动态建立真实 slug 映射表，不硬编码易失效模型名。
  * 显式传入 `--output-format json` 与 `--print-timeout 15m~20m`（父进程超时 = `print-timeout + 60s`）。
  * 强制检查 `stderr` 权限软拒绝信号与真实 `git diff` 非空，杜绝 Windows 下“退出码 0 但未干活”的假成功。

### FR-05：0 Token 确定性质量门禁与同错一步到位根因升级
* **100% 前置拦截**：每次编码完成后，必须先在本地执行项目配置的确定性门禁（`pytest`、`npm run typecheck && npm run build`、`mvn test`、`validate_skills.py` + 敏感信息扫描）。未全绿前**绝不唤醒评审模型**。
* **报错日志噪声剥离**：失败时由脚本仅提取失败用例名与根因堆栈**前后 30 行**，不向模型灌入数千行构建日志。
* **同错一步到位根因升级**：对报错堆栈做归一化哈希存入 `last_error_signature`。首次失败由原实施模型定向修复；连续 2 次相同错误签名立即中断无效重试，直接交由高阶旗舰模型（双端切 `Astra Extra High` / `Carbon High`；单端切最高档只读根因诊断模式）一次性定位根因并给出精确修法，再落盘验证（总修复上限 3 轮）。

### FR-06：去人工门禁的高阶 AI 仲裁官
* 新增 `runtime/auto/arbiter.py`，全面接管中间人工门禁：
  1. **计划/方案自动签发**：由异构强模型（或隔离高思考进程）审阅方案，无 P0 冲突即自动签发 `AUTO_APPROVED`。
  2. **需求/技术歧义自动拍板**：遇未明确细则时不暂停等人，调用 `Astra Extra High` / `Carbon High` 依据仓库 Specs 与现有代码惯例按最稳健生产方案拍板。
  3. **决策全量透明留痕**：所有自主拍板强制写入 `handoffs/<TASK_ID>/auto-decisions.md`（争议点、备选方案、AI 选择与理由），并在交付简报置顶展示，支持后续通过 `/refine` 一键修正。

### FR-07：物理隔离的 Pointer-First 增量 Diff 独立盲审
* 确定性门禁全绿后，自动调用 `scripts/build_handoff.py` 生成只含真实变更 hunk 的 `diff.patch` 与 `evidence-bundle.md`。
* 强制拉起全新无历史子进程执行盲审，仅喂入 `diff.patch` + 冻结契约指针 + 测试退出码，按需局部读取关联调用链，不灌全量源码。
* **增量复审机制**：首轮打回修复后的 Round 2 复审**仅审增量修复 Diff + 上轮 P0/P1 Findings 对照表**，不重复通读首轮已通过部分。
* 新增 `templates/review-verdict.schema.json`，强制输出严格 JSON（`verdict: PASS | REVISE | BLOCKED`、`p0_count`、`p1_count`、`findings[]`）；存在任意 P0 或 P1 均不允许放行。

### FR-08：极简交付简报与多仓无侵入接入
* **面向人类的《交付与审阅简报》**（`runtime/auto/delivery_brief.py`）：每次 `/goal` 或 `/refine` 跑完，在终端和 `handoffs/<TASK_ID>/delivery-brief.md` 输出不超过 1 屏的精简报告，固定包含 4 块：
  1. **实现了什么**（按功能点列出变更、涉及仓库与 Commit SHA）；
  2. **验证与盲审结论**（确定性校验命令与退出码、独立盲审模型 ID 与最终 `PASS` 记录）；
  3. **AI 自主拍板清单**（摘要列出 `auto-decisions.md` 中 AI 替你做的决定）；
  4. **下一步操作提示**（满意如何合并 `auto/<TASK_ID>`；不满意直接复制 `/refine <TASK_ID> "..."`）。
* **业务项目无侵入接入**：业务仓仅需在根目录放置轻量化 `auto-track.config.json`：
  * **`ai-financial-investment-assistant`（金融五仓）**：声明 `primary`/`backend`/`front`/`mcp`/`specs` 路径与各仓 0 Token 门禁命令，锁定仅允许操作内存/测试库。
  * **`ai-recruitment-assistent`（AI 职达四域）**：声明 `kunlun`/`kunlun-tenant`/`pangu-crm-mgt`/`zhuanxu` 路径与 Maven 校验命令，自动挂载四域隔离规范与 AI 调用链稳定性红线。

---

## 五、 非功能需求与核心配置基线

### NFR-01：沙箱与分支绝对安全红线
1. **分支隔离**：严禁直接写入 `main` / `master`，严禁自动合并主分支，严禁 `git push --force`。所有自动提交严格限定在 `auto/<TASK_ID>` 特性分支或 detached worktree。
2. **环境与数据隔离**：严禁连接生产数据库、严禁执行生产 DDL 迁移、严禁触发 CI/CD 生产发布或实盘交易下单接口。
3. **本地最小权限白名单**：通过 `clients/antigravity/settings.example.json` 配置 `~/.gemini/antigravity-cli/settings.json`，仅放行授权仓库目录的读写与编译测试命令，拦截破坏性删除与越权访问。

### NFR-02：模型身份自动取证与审计闭环
* 升级 `scripts/build_handoff.py` 支持接收真实 CLI 采集的 `runtime_model_id`、`thinking`、`verified_at` 与 `identity_evidence_sha256`，自动写入 `state.json` 并将 `identity_verified` 置为 `true`。

### NFR-03：纯流程 Token 压降与防死循环保护（不做强制降智限流）
* **不设硬性额度节流阀，不强制降低模型思考等级或切换弱模型**，确保核心代码、架构与盲审始终维持生产级模型水准。
* 通过 **6 大纯工程杠杆** 降低单任务总 Token：0 Token 静态预索引、按阶段物理重置会话、高内聚模块合包、100% 确定性门禁前置 + 30 行堆栈截断、Pointer-First 增量 Diff 复审、同错 2 次即切根因诊断（单阶段修复上限 3 轮）。

### NFR-04：既有基线兼容与 LangGraph 长期演进
* 严禁修改 Track A 现有的 `skills/` 触发逻辑、`handoffs/ACTIVE_TASK.json` 指针契约与手工接力流程。
* `runtime/config.py`、`runtime/tools/cli_bridge.py` 与 `runtime/auto/arbiter.py` 保持无状态模块化设计，后续可直接作为 Node 挂载至 `docs/基于 LangGraph 的 AI 研发助手演进方案.md` 的 `SDLCOrchestratorGraph`。

### 核心配置基线（`config/workflow-optimization.yaml`）

```yaml
workflow_optimization:
  # 1. 上下文与 Token 压降策略（0 Token 前置，不降智）
  context_engineering:
    enable_static_pre_index: true         # 启动前自动跑目录树 + rg/AST 预索引
    pointer_first_handoff: true           # 阶段间只传路径指针与 Diff，不传聊天历史
    isolated_session_per_stage: true      # 每阶段独立新进程，消除长对话 O(N^2) 膨胀
    bundle_cohesive_module_tasks: true    # 同模块契约+实现+单测合包单次执行
    max_error_stack_context_lines: 30     # 门禁报错仅截取根因前后 30 行
    incremental_rereview_only: true       # 复审仅喂入增量修复 Diff 与上轮 Findings

  # 2. 生产级质量门禁与收敛控制
  quality_gates:
    require_deterministic_pass_before_review: true
    enforce_file_whitelist: true
    detect_cli_soft_denial: true          # 拦截 Windows 退出码 0 但权限软拒绝
    require_verified_model_identity: true
    block_on_p0_or_p1: true
    duplicate_error_escalation_threshold: 2   # 同错 2 次立即切根因诊断，不空转
    max_fix_loops: 3
    forbid_auto_merge_main: true

  # 3. 生产级模型分配（按职责匹配，不强制降档）
  role_profiles:
    CODEX_ANTIGRAVITY:
      architect:       { engine: codex, profile: Astra,        effort: high }
      design_review:   { engine: agy,   profile: Carbon,       effort: high, mode: plan }
      core_impl:       { engine: agy,   profile: Neon,         effort: high, mode: accept-edits }
      multi_file_impl: { engine: agy,   profile: Orchestrator, effort: high, mode: accept-edits }
      hard_impl:       { engine: agy,   profile: Carbon,       effort: high, mode: accept-edits }
      standard_test:   { engine: agy,   profile: Hydrogen,     effort: medium, mode: accept-edits }
      code_review:     { engine: codex, profile: Astra,        effort: high }
      arbiter:         { engine: codex, profile: Astra,        effort: extra_high }
    ANTIGRAVITY_ONLY:
      architect:       { engine: agy,   profile: Neon,         effort: high, mode: plan }
      design_review:   { engine: agy,   profile: Carbon,       effort: high, mode: plan }
      core_impl:       { engine: agy,   profile: Neon,         effort: high, mode: accept-edits }
      multi_file_impl: { engine: agy,   profile: Orchestrator, effort: high, mode: accept-edits }
      hard_impl:       { engine: agy,   profile: Carbon,       effort: high, mode: accept-edits }
      standard_test:   { engine: agy,   profile: Hydrogen,     effort: medium, mode: accept-edits }
      code_review:     { engine: agy,   profile: Carbon,       effort: high, mode: plan }
      arbiter:         { engine: agy,   profile: Carbon,       effort: high, mode: plan }
    CODEX_ONLY:
      architect:       { engine: codex, profile: Astra,        effort: high }
      design_review:   { engine: codex, profile: Astra,        effort: high }
      core_impl:       { engine: codex, profile: Astra,        effort: high }
      standard_test:   { engine: codex, profile: Astra,        effort: medium }
      code_review:     { engine: codex, profile: Astra,        effort: high }
      arbiter:         { engine: codex, profile: Astra,        effort: extra_high }
```

---

## 六、 验收标准矩阵

| 验收维度 | 具体验收场景 | 通过标准 |
| :--- | :--- | :--- |
| **双轨与三拓扑验收** | 分别在 `CODEX_ANTIGRAVITY`、`ANTIGRAVITY_ONLY`、`CODEX_ONLY` 下运行全自动任务 | 三拓扑均可闭环交付；`main` 分支零变动；Track A 既有规范与 `validate_skills.py` 100% 通过 |
| **纯流程降 Token 验收** | 对比“长对话直连”与“预索引 + 分阶段隔离 + 高内聚合包 + 增量复审” | 相同功能交付下，无模型盲扫与无效重传，复审仅消费增量 Diff，质量不降级 |
| **去人工门禁仲裁** | 故意给出包含 1 处细节歧义的需求 | 流程不暂停，由高阶仲裁官自主拍板并清晰记录在 `auto-decisions.md` 与交付简报中 |
| **增量反馈闭环** | 针对交付结果输入 `/refine <TASK_ID> "<2点修改意见>"` | 在原 `auto/<TASK_ID>` 分支增量修改、重跑单测与增量盲审，并产出新版简报 |
| **异常与安全护栏** | (1) 模拟 Windows `agy` 权限软拒绝；(2) 制造连续 2 次相同单测报错；(3) 尝试改动白名单外文件 | (1) 准确拦截不误报成功；(2) 立即触发高阶根因诊断不空转；(3) 越界文件被拦截阻断 |
| **审计可核验性** | 检查任务结束后的 `handoffs/<TASK_ID>/state.json` | 完整记录真实 `runtime_model_id`、`identity_verified: true` 及各仓 40 位 SHA |
