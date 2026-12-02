# AI 自动化研发流程需求文档（PRD / SRS）

> **文档定位**：基于 `ai-software-workbench` 既有基线，追加一套“**双轨并行、去中间人工门禁、Codex 主控 × AGY 动态研发 × 高阶 AI 仲裁**”的全流程自动化研发链路需求规格说明书。  
> **适用范围**：通用底座 `lksharing0208/ai-software-workbench`；首批接入试点 `lksharing0208/ai-financial-investment-assistant`（金融五仓）与 `lksharing0208/ai-recruitment-assistent`（AI 职达四域）。  
> **基准基线**：`ai-software-workbench@main`（含 `handoffs/` 协议 v1.1.0、18 个通用 Skills、`.codex/agents/*.toml`、`docs/多模型路由与成本控制规范.md`、`docs/Codex-AGY 双终端全流程自动化研发演进方案.md`）。  
> **文档日期**：2026-12-02

---

## 一、 需求背景与建设目标

### 1. 现状痛点
1. **跨端接力人工负担重**：当前“开发 → 打包证据 → 切终端启动评审 → 粘贴打回修复”仍需人工手动切换窗口与粘贴提示词，打断研发心流。
2. **中间人工门禁过多**：常规功能的方案确认、细节歧义、单测修复与代码评审均需人工介入拍板，导致人类被迫陷入过程微操，而非聚焦产品功能与交付效果。
3. **模型身份取证缺失**：人工手填模型名无法证明异构独立性（如 `state.json` 中 `identity_verified: false` 导致独立签署门禁阻塞）。
4. **单会话监控隐患**：若由同一个 Codex 长对话直接轮询监控 AGY 并顺手做评审，会导致高价上下文膨胀，且破坏“写审物理隔离”的盲审铁律。

### 2. 建设目标
在不破坏现有 **“网页端 + 人工门禁 + 客户端”** 工作流的前提下，复用现有 Skills、角色定义与交接协议，追加一套完整的 **全自动研发链路（Auto Track）**：
* **人类只做首尾两件事**：起点梳理并输入功能需求（`/plan` / `/goal`），终点审阅交付成果并提出改进想法（`/refine`）。
* **中间全流程 AI 自治**：由 Codex CLI 担任主控，0 Token Python 状态机负责调度监控，AGY CLI 按任务难度动态切换模型研发，所有中间评审、方案确认与歧义拍板交由**更高思考档位或更强异构模型（AI 仲裁官）**自动完成。
* **安全可控、零侵入**：通过独立特性分支与沙箱白名单兜底安全，不修改既有手工流程，不侵入业务源码。

---

## 二、 双轨并行原则与角色边界

### 1. 双轨共存设计
| 对比维度 | Track A：既有基线（完全保留，零改动） | Track B：新增全自动链路（复用追加） |
| :--- | :--- | :--- |
| **适用场景** | 强合规/生产变更/需人工逐棒把关的任务 | 日常功能研发、原型验证、重构、缺陷批量修复 |
| **人类参与点** | 需求、设计、代码、合并各阶段人工门禁 | **仅首尾两端**：梳理功能 + 针对交付提改进意见 |
| **中间确认与评审** | `skills/human-gate` 暂停等人 | **高阶 AI 仲裁官**（`Astra Extra High` / `Carbon High`）自动评审拍板 |
| **复用资产** | 原始事实源（`skills/`、`.codex/agents/`、`verticals/`、`build_handoff.py`） | 只读复用同一套资产，仅新增 `runtime/auto/` 与 `.codex/prompts/` |
| **状态与分支隔离** | 沿用现有 `handoffs/` 与分支规则 | 强制独立分支 `auto/<TASK_ID>`；`state.json` 标记 `execution_track: "FULL_AUTO"` |

### 2. 全自动链路核心角色职责
| 角色 | 默认执行引擎与模型 | 核心职责 | 互斥与隔离要求 |
| :--- | :--- | :--- | :--- |
| **主控入口（Controller）** | Codex CLI（`Astra High`） | 接收 `/plan`、`/goal`、`/refine`，勘探基线、拆解任务图、触发调度内核 | 不承担长循环轮询，不自审代码 |
| **监控调度内核（Runner）** | Python 确定性脚本（**0 Token**） | 驱动状态机流转、写锁/白名单校验、门禁执行、同错熔断与路由升档 | 纯确定性逻辑，零 LLM 消耗 |
| **架构与设计（Architect）** | Codex（`Astra High`） | 产出技术方案、接口契约与实现拆解 | 必须由异构模型评审 |
| **设计评审（Design Reviewer）** | AGY（`Carbon High --mode=plan`） | 只读盲审架构与详细设计，输出结构化裁决 | 严禁修改设计稿 |
| **AI 仲裁官（Arbiter）** | Codex（`Astra Extra High`）或 AGY（`Carbon High`） | 替代中间人工门禁：拍板需求/技术歧义、签发计划批准、连续报错异构救援 | 所有自主拍板必须落盘 `auto-decisions.md` |
| **工程研发（Implementer）** | AGY CLI（`Hydrogen` / `Orchestrator` / `Neon` / `Carbon`） | 按任务复杂度动态切模型写代码、补单测、修缺陷 | 严禁越界修改文件白名单外文件 |
| **代码盲审（Code Reviewer）** | 隔离 `codex exec`（`Astra High / Extra High`） | 全新无历史进程，只读审查真实 Diff 与测试日志，输出 JSON 裁决 | 物理隔离，排除所有参与编码的模型 |
| **交付汇总（Delivery）** | Codex / AGY 轻量档 | 提交特性分支，生成面向人类的极简《交付与审阅简报》 | 严禁自动合并 `main` |

---

## 三、 需求总览清单

| 需求编号 | 类别 | 需求名称 | 优先级 | 核心目标 |
| :--- | :--- | :--- | :--- | :--- |
| **FR-01** | 功能 | 极简人类交互指令体系（`/plan`、`/goal`、`/refine`） | P0 | 将人类操作收敛为起点提需求、终点提改进 3 条指令 |
| **FR-02** | 功能 | 角色化任务拆解与机读任务图（`auto-plan.json`） | P0 | 将自然语言需求转化为可自动执行的阶段 DAG、角色与文件白名单 |
| **FR-03** | 功能 | 0 Token 确定性状态机监控内核（`runner.py`） | P0 | 承接“设计↔评审→研发→门禁→盲审→交付”全自动循环，避免主会话烧 Token |
| **FR-04** | 功能 | AGY CLI 动态模型路由与防假成功执行层 | P0 | 实现 `agy -p` 按难度切模型、动态解析 slug 及 Windows 软拒绝拦截 |
| **FR-05** | 功能 | 0 Token 确定性质量门禁与异构救援机制 | P0 | 编译/Lint/单测全绿才进盲审；连续同错自动触发跨家族旗舰救援 |
| **FR-06** | 功能 | 去人工门禁的高阶 AI 仲裁官（`arbiter.py`） | P0 | 用高思考异构模型替代中间人工确认与歧义拍板，并全量留痕 |
| **FR-07** | 功能 | 物理隔离的跨模型独立代码盲审 | P0 | 拉起全新无状态 `codex exec` 盲审 Diff，强制输出结构化裁决 JSON |
| **FR-08** | 功能 | 极简交付简报与多仓无侵入接入 | P1 | 输出人类一眼可读的交付简报；支持金融五仓与 AI 职达四域配置接入 |
| **NFR-01** | 非功能 | 沙箱与分支绝对安全红线 | P0 | 强制 `auto/<TASK_ID>` 分支，硬拦截 `main` 合并、生产 DDL 与实盘操作 |
| **NFR-02** | 非功能 | 模型身份自动取证与审计闭环 | P0 | 自动回填真实 `runtime_model_id` 与 `identity_verified: true` |
| **NFR-03** | 非功能 | 成本控制与重试上限保护 | P1 | 确定性拦截率 ≥ 70%，高成本模型调用占比 ≤ 25%，防止无限死循环 |
| **NFR-04** | 非功能 | 既有基线兼容与 LangGraph 平滑演进 | P1 | 零破坏 Track A；`cli_bridge.py` 等模块可无缝迁入后续 LangGraph 节点 |

---

## 四、 功能需求详解

### FR-01：极简人类交互指令体系
在 `ai-software-workbench/.codex/prompts/` 下新增 3 条独立快捷指令，不覆盖既有指令：
1. **`/plan <功能描述>`（可选前置梳理）**：
   * 触发 Codex 调用 `explorer` 核验目标仓库真实源码与基线 SHA。
   * 输出功能拆解、预期效果、涉及文件范围及预估路由模式，生成 `handoffs/<TASK_ID>/auto-plan.json`。
   * 适用于需求较模糊或体量较大的功能，供你补充功能点后再启动执行。
2. **`/goal <功能描述 | TASK_ID>`（一键全自动闭环）**：
   * 若传入自然语言功能描述，自动完成 `/plan` 拆解并直接启动全自动执行；若传入已有 `TASK_ID`，直接加载 `auto-plan.json` 启动。
   * 启动后全程无需人工干预，直至产出最终《交付与审阅简报》。
3. **`/refine <TASK_ID> "<改进想法>"`（交付后增量迭代）**：
   * 承接你针对交付成果提出的自然语言反馈（如调整交互、补充字段、推翻某条 AI 自主决策）。
   * 自动在原 `auto/<TASK_ID>` 分支上增量拆解修改单，重跑研发、门禁、盲审并输出新版交付简报。

### FR-02：角色化任务拆解与机读任务图
* 新增 `templates/auto-plan.schema.json` 与 `runtime/roles.yaml`，固化“任务步骤 → 角色 → 执行引擎 → 模型档位 → 互斥评审角色”的映射关系。
* `auto-plan.json` 必须包含：
  * `task_id`、`execution_track: "FULL_AUTO"`、`working_branch: "auto/<TASK_ID>"`、`risk_level`（L1/L2/L3）；
  * `repos`（各关联仓真实 URL、分支、完整 40 位基线 SHA）；
  * `steps[]`（每步明确 `role`、`engine`、`model_profile`、`thinking`、`reviewer_role`、`file_whitelist`、`gate_commands`）。

### FR-03：0 Token 确定性状态机监控内核
* 新增 `runtime/auto/runner.py`，由 Codex 在初始化 `auto-plan.json` 后通过本地终端拉起，彻底解放 Codex 主对话。
* 状态机主链路：`INIT_BRANCH → DESIGN → DESIGN_REVIEW → IMPLEMENT → DETERMINISTIC_GATE → BUILD_HANDOFF → CODE_BLIND_REVIEW → DELIVERY`。
* 并发与边界控制：
  * 自动领取与释放 `writer_lease`，防止多任务并发写同一文件范围。
  * 每轮研发结束后自动比对 `git diff --name-only` 与 `file_whitelist`，发现越界修改立即回滚越界文件或拦截报错。

### FR-04：AGY CLI 动态模型路由与防假成功执行层
* 新增 `runtime/config.py` 与 `runtime/tools/cli_bridge.py`：
  * **动态模型探针**：启动时执行 `agy models` 建立本地真实可用 slug 映射表（`Hydrogen`、`Orchestrator`、`Neon`、`Carbon` → 真实 slug），严禁脚本硬编码易失效的模型名。
  * **按难度动态切模型**：
    * L1 单文件 / 单测 / UI 微调 → `agy -p --model <Hydrogen> --effort medium --mode=accept-edits`
    * L2 常规多文件开发 → `agy -p --model <Orchestrator> --effort high --mode=accept-edits`
    * 核心业务开发 / 首轮打回修复 → `agy -p --model <Neon> --effort high --mode=accept-edits`
    * 高难度开发 / 二次攻坚 → `agy -p --model <Carbon> --effort high --mode=accept-edits`
    * 异构设计盲审 → `agy -p --model <Carbon> --effort high --mode=plan`
  * **Windows 防假成功机制**：
    * 显式传入 `--output-format json` 与 `--print-timeout 15m~20m`（父进程超时 = `print-timeout + 60s`）。
    * 强制解析 `stderr` 关键词与真实 `git diff`：若 `agy -p` 返回退出码 `0` 但 `stderr` 含权限软拒绝或未产生有效代码改动，立即判定为 `PERMISSION_DENIED` / `NO_OP`，杜绝假成功放行。

### FR-05：0 Token 确定性质量门禁与异构救援
* **前置拦截铁律**：AGY 每次写完代码，必须先由 `runner.py` 执行项目配置的确定性校验命令（如 `pytest -q`、`npm run typecheck && npm run build`、`mvn test`、`validate_skills.py`）。未全部返回退出码 `0` 前，**严禁调用高阶盲审模型**。
* **阶梯升级与跨家族异构救援**：
  * Attempt 0：按风险最低可行档位执行。
  * Attempt 1（首次门禁失败）：截取报错前后 30 行注入 `next-prompt.md`，升档至 `Neon (High)` 定向修复。
  * Attempt 2（再次失败且错误签名不同）：升档至 `Carbon (High)` 攻坚。
  * **同错异构救援（不直接停机等人）**：对报错堆栈做归一化哈希写入 `last_error_signature`；若连续 2 次同错，自动唤醒 **Codex `Astra Extra High`** 进行跨家族根因诊断并产出修复方案，再交 AGY 落地验证。仅当异构救援也耗尽上限（默认总计 4 轮）时才终止并输出诊断报告。

### FR-06：去人工门禁的高阶 AI 仲裁官
* 新增 `runtime/auto/arbiter.py` 与 `runtime/auto/policy.yaml`，全面接管原人工门禁节点：
  1. **计划/方案自动签发**：`AGY Carbon (High)` 盲审 `Codex Astra (High)` 的方案，无 P0 冲突即自动签发 `AUTO_APPROVED` 进入研发。
  2. **需求/技术歧义自动拍板**：当研发或评审遇到未明确细则时，不暂停等待人工回复，而是调用 `Codex Astra (Extra High)` 基于仓库现有 Specs 与代码惯例按最稳健方案直接拍板。
  3. **决策全量透明留痕**：所有由 AI 自主拍板的事项强制追加写入 `handoffs/<TASK_ID>/auto-decisions.md`（包含：争议点、备选方案、AI 最终选择、理由），并在交付简报中置顶展示，确保你事后可一键通过 `/refine` 推翻修正。

### FR-07：物理隔离的跨模型独立代码盲审
* 确定性门禁全绿后，`runner.py` 自动调用 `scripts/build_handoff.py` 生成干净的 `diff.patch` 与 `evidence-bundle.md`。
* 强制拉起**全新无历史上下文的 `codex exec` 子进程**（挂载 `.codex/agents/reviewer.toml`），按任务风险自动选用 `Astra High`（常规）或 `Astra Extra High`（核心/复杂逻辑）。
* 盲审输入严格遵循 Pointer-First：仅传入冻结契约指针、`auto-decisions.md`、`diff.patch` 与实测退出码/日志。
* 新增 `templates/review-verdict.schema.json`，强制盲审输出严格 JSON：
  * `verdict`: `"PASS" | "REVISE" | "BLOCKED"`
  * `p0_count`、`p1_count`、`findings[]`（含文件、行号、原因、修复要求）
  * `REVISE` 时自动将 P0/P1 清单写回 `next-prompt.md` 回流 AGY 修复；`PASS` 时自动放行进入交付。

### FR-08：极简交付简报与多仓无侵入接入
* **面向人类的《交付与审阅简报》**（`runtime/auto/delivery_brief.py`）：每次 `/goal` 或 `/refine` 跑完，在终端和 `handoffs/<TASK_ID>/delivery-brief.md` 输出不超过 1 屏的精简报告，固定包含 4 块：
  1. **实现了什么**（按功能点列出变更与演示/预览入口）；
  2. **验证与盲审结论**（确定性校验命令与退出码、独立盲审轮次与最终 `PASS` 记录）；
  3. **AI 自主拍板清单**（摘要列出 `auto-decisions.md` 中 AI 替你做的决定，方便你快速确认或推翻）；
  4. **下一步操作提示**（满意如何合并 `auto/<TASK_ID>`；不满意直接复制 `/refine <TASK_ID> "..."`）。
* **业务项目无侵入接入**：业务仓仅需在根目录放置轻量化 `auto-track.config.json` 即可接入：
  * **`ai-financial-investment-assistant`（金融五仓）**：声明 `primary`/`backend`/`front`/`mcp`/`specs` 路径、各仓 0 Token 门禁命令，锁定仅允许操作内存/测试库。
  * **`ai-recruitment-assistent`（AI 职达四域）**：声明 `kunlun`/`kunlun-tenant`/`pangu-crm-mgt`/`zhuanxu` 路径与 Maven 校验命令，自动挂载四域隔离规范与 AI 调用链稳定性红线。

---

## 五、 非功能需求与安全护栏详解

### NFR-01：沙箱与分支绝对安全红线（替代人工门禁的底线）
正因为取消了中间人工门禁，必须通过 `runtime/auto/policy.yaml` 与客户端权限配置实施**硬隔离**：
1. **分支隔离**：严禁直接写入 `main` / `master`，严禁自动合并主分支，严禁 `git push --force`。所有自动提交严格限定在 `auto/<TASK_ID>` 特性分支。
2. **环境与数据隔离**：严禁连接生产数据库、严禁执行生产 DDL 迁移、严禁触发 CI/CD 生产发布或实盘交易下单接口。
3. **本地最小权限白名单**：通过 `clients/antigravity/settings.example.json` 配置 `~/.gemini/antigravity-cli/settings.json`，仅放行授权仓库目录的读写与编译测试命令，拦截破坏性删除与越权访问。

### NFR-02：模型身份自动取证与审计闭环
* 升级 `scripts/build_handoff.py` 支持接收 `--runtime-model-id`、`--identity-verified`、`--verified-at` 参数。
* 每次 `cli_bridge.py` 执行完毕，自动将真实解析的模型 slug、思考档位、退出码、耗时与变更文件数写入 `state.json`，将 `identity_verified` 置为 `true`，彻底消除人工填写导致的审计阻断。

### NFR-03：成本控制与防死循环保护
* 确定性脚本前置拦截率目标 **≥ 70%**，禁止带编译或单测错误进入评审模型。
* 高成本档位（`Carbon High` / `Astra High+`）调用占比控制在总调用次数 **≤ 25%**，常规编码坚持 `Hydrogen (Medium)` / `Orchestrator` 起步。
* 强制设置单阶段最大重试上限（默认门禁修复 ≤ 4 轮含异构救援，盲审打回 ≤ 3 轮），触达上限强制收敛输出诊断简报，杜绝无限烧 Token。

### NFR-04：既有基线兼容与 LangGraph 长期演进
* 严禁修改 Track A 现有的 `skills/` 触发逻辑、`handoffs/ACTIVE_TASK.json` 指针契约与手工接力流程。
* `runtime/config.py`、`runtime/tools/cli_bridge.py` 与 `runtime/auto/arbiter.py` 保持无状态模块化设计，未来升级至 `docs/基于 LangGraph 的 AI 研发助手演进方案.md` 中的 `SDLCOrchestratorGraph` 时，可直接作为 Graph Node 挂载，实现零返工平滑演进。

---

## 六、 验收标准矩阵

| 验收维度 | 具体验收场景 | 通过标准 |
| :--- | :--- | :--- |
| **双轨隔离验收** | 运行 Track B 全自动任务期间，核查 Track A 既有规范、Skills 与 `main` 分支 | `main` 分支零变动；Track A 手工接力流程与 `validate_skills.py` 100% 通过 |
| **端到端全自动闭环** | 在 `ai-software-workbench` 输入一条 `/goal` 需求 | 全程零人工干预完成“拆解 → 设计与 Carbon 评审 → AGY 编码 → 0 Token 单测 → 隔离 Codex 盲审 → 输出交付简报” |
| **去人工门禁仲裁** | 故意给出包含 1 处细节歧义的需求 | 流程不暂停，由 `Astra Extra High` 自主拍板并清晰记录在 `auto-decisions.md` 与交付简报中 |
| **增量反馈闭环** | 针对交付结果输入 `/refine <TASK_ID> "<2点修改意见>"` | 在原 `auto/<TASK_ID>` 分支增量修改、重跑单测与盲审，并产出新版简报 |
| **异常与安全护栏** | (1) 模拟 Windows `agy` 权限软拒绝；(2) 故意制造连续 2 次相同单测报错；(3) 尝试改动白名单外文件 | (1) 准确拦截不误报成功；(2) 自动触发 `Astra Extra High` 异构救援；(3) 越界文件被拦截阻断 |
| **审计可核验性** | 检查任务结束后的 `handoffs/<TASK_ID>/state.json` | 完整记录真实 `runtime_model_id`、`identity_verified: true` 及各仓 40 位 SHA |
