# Codex CLI × AGY 双终端全流程自动化研发演进方案

> **适用范围**：ai-software-workbench 及通过项目 Adapter 接入的业务仓库  
> **主分支策略**：统一使用 main；不创建长期或临时命名分支；隔离实施使用基于冻结 SHA 的 detached worktree  
> **配套规范**：docs/多模型路由与成本控制规范.md、docs/网页端与客户端协同接力规范.md、docs/基于 LangGraph 的 AI 研发助手演进方案.md  
> **实施计划**：[多引擎多终端自动化研发实施计划](多引擎多终端自动化研发实施计划.md)  
> **修订日期**：2026-12-02  
> **状态**：已完成静态独立 Review；按 F01–F14 修订方案；已有安全原语及计划内核，正式自动执行仍 BLOCKED（见当前实施状态）  
> **独立 Review 报告**：[Codex-AGY 双终端全流程自动化研发演进方案独立 Review](reviews/Codex-AGY 双终端全流程自动化研发演进方案独立Review.md)

---

## 一、目标、审查结论与真实基线

### 1.1 目标

在现有 handoffs 协议 v1.1.0、Skills、模型路由规范和项目 Adapter 基础上，建立安全、可恢复、可审计的双终端研发工作流：

- Codex CLI 与 Antigravity CLI（AGY）均可按任务角色承担勘探、设计、实施、测试、Review、联调、验收和交付；具体由执行引擎拓扑与角色模型路由决定。既有 HYBRID 默认路由仍可采用 Codex 与 AGY 分阶段协作，但不得将某一引擎永久限定为实施者或 Reviewer。
- Python Runtime：只负责确定性调度、状态更新、进程监管、门禁和证据编排，不承担模型推理。
- Git、测试、安全扫描：提供可复核的确定性证据。
- 人工：控制高风险授权、最终验收和 main 提交。

本方案不是“让两个 CLI 自动互相调用”即可完成，而是建立任务状态、模型身份、权限、证据、恢复和交付的统一控制面。

### 1.2 Review 结论

独立 Review 结论为 **REVISE**，发现 14 项问题：

| 级别 | 数量 | 处理要求 |
|---|---:|---|
| P0 | 3 | 进入实现前必须修复 |
| P1 | 8 | 对应阶段必须关闭，不得绕过 |
| P2 | 3 | 在 Schema / LangGraph / 成本治理阶段完成 |

主要阻断项：
1. build_handoff.py 重新构造状态时会重置租约、授权、重试和 Review 策略，并可能覆盖活动任务指针。
2. 仅凭 agy models、请求模型参数或 CLI 退出码，不能证明本次调用的实际运行模型身份。
3. accept-edits 只自动批准工作区文件编辑，不等于终端命令无人审批；执行隔离和写入保护尚未形成完整闭环。

详细 Findings、证据、修复建议及验收标准以独立 Review 报告为准。

### 1.3 Review 快照基线

以下 SHA 是本轮静态 Review 使用的审查快照，不代表后续每次执行可直接复用。每个新任务开始前必须重新读取远端 main 并冻结新的完整 SHA。

| 仓库 | Review 快照 main SHA | 本方案定位 |
|---|---|---|
| ai-software-workbench | 40385d94ea242e1cb050879c98c9f736c73961ae | 自动化规范、Skills、Runtime 和通用协议 |
| ai-financial-investment-assistant | 5ace38b2dc72431210765bee9e8bcdc927875f5b | 金融试点总控和任务编排 |
| ai-finance-backend | b8783966264d65d1d71a1d31da52e2b5a3ddb18d | Backend 子仓 |
| ai-finance-front | 9a27153a384d983e417beffc4c30ce5242d8fd54 | Front 子仓 |
| mcp-server-finance-data | 6e97439ce0fbe0ff075c15c8463ada5ce88352df | 市场数据与策略 MCP 子仓 |
| ai-finance-assistant | de39ae1fbc876364ea36faa974eb7d49b279324a | 只读 Specs 契约仓 |

**金融试点前置阻断**：当前 ai-financial-investment-assistant/handoffs/ACTIVE_TASK.json 指向 TASK-20261201-BACKTEST-TRADING-DESIGN。该任务状态记录的 primary/workbench 基线与 Review 时实际 main 已存在差异，且任务独立评审身份门禁仍为 BLOCKED。Phase 4 启动前必须重新勘探、比较差异、重新冻结所有仓库 SHA，并由任务所有者确认是否继续；不得直接从旧 state 自动恢复执行。

### 1.4 当前实现状态

| 能力 | 仓库现状 | 目标 |
|---|---|---|
| handoff 协议 | v1.1.0 | 保留旧版，增加版本化升级 |
| 多模型路由 | 已有三种模式及跨池路由 | 作为唯一路由策略来源 |
| build_handoff.py | 已有状态生成和证据打包 | 拆分创建/更新，支持 CAS 和安全合并 |
| Codex Reviewer Agent | 已有 TOML 配置 | 明确加载、隔离、只读和输出契约 |
| Runtime / CLI Bridge | 已有计划内核与 CLI 适配代码；另有 Track B Runner | 正式安全链及 main-only 兼容验收 |
| 状态锁、恢复、熔断 | 现有状态字段不构成并发锁 | 新增真正的租约和恢复机制 |
| 敏感信息扫描 | 现有过滤不足以覆盖所有 Diff 内容 | 证据打包前强制扫描 |

---

## 二、总体架构与不可破坏原则

### 2.1 目标架构

~~~text
用户 Goal / ChatGPT Web / Codex CLI
                |
                v
[1. 任务规划与工程勘探]
需求、范围、风险、验收标准、Specs、仓库快照
                |
                v
[2. 确定性 Runtime]
状态机 / CAS / Writer Lease / 风险门禁 / 路由 / 超时 / 恢复
                |
        +-------+--------+
        |                |
        v                v
[3A. Codex Adapter] [3B. AGY Adapter] [3C. 确定性工具]
按角色动态调用        按角色动态调用      Git / 测试 / 构建 / 安全扫描
        |                  |                    |
        +------------------+--------------------+
                           |
                           v
[4. 证据固化]
多仓 SHA / Diff SHA-256 / 日志 / 测试结果 / 未验证项
                           |
                           v
[5. 独立 Review Router]
按作者集合选择 Codex / AGY 合格 Reviewer；独立进程 / 固定 SHA / 只读沙箱
                |
        +-------+--------+
        |        |       |
       PASS    REVISE  BLOCKED
        |        |       |
        v        v       v
人工审批    有限修复循环   人工介入
        |
        v
人工验收并提交 main
~~~

### 2.2 架构不变量

1. **确定性与推理分离**：Runtime 不调用模型做状态判断；模型只处理明确分配的规划、实施或 Review 工作。
2. **单一活动任务指针**：每个编排仓库只允许一个 ACTIVE_TASK.json；任务状态以对应 state.json 为准。
3. **单写者**：同一仓库、同一文件范围同一时间只有一个写者；Reviewer 对被审产物只读。
4. **模型身份不推断**：逻辑 Profile、CLI 请求参数、客户端名称、会话名称和可用模型列表均不能单独证明运行身份。
5. **证据先于结论**：没有真实 Diff、固定 SHA 和实际验证记录，不得给出代码 Review PASS。
6. **权限不继承**：网页端、Codex、AGY、MCP、数据库和生产环境权限彼此独立；必须逐项授权。
7. **失败关闭**：基线漂移、身份未知、沙箱不可用、锁冲突、敏感信息命中或证据缺失时，默认 BLOCKED。
8. **不破坏用户工作区**：不通过 git reset --hard、git clean -fdx 等命令清理不属于 Runtime 的用户改动。
9. **不自动合并、不自动部署**：自动化终点是 Review 通过并等待人工审批；最终交付遵守项目授权。
10. **不虚报完成**：未执行的测试、构建、迁移、联调、回测和业务验收必须保持 not_run / not_verified。

---

## 三、全流程 SDLC 状态机

### 3.1 主流程阶段

完整研发流程必须覆盖需求到交付，而不是只覆盖“编码—测试—盲审”：

| 阶段 | 主要输入 | 主要产物 | 推进条件 |
|---|---|---|---|
| exploration | Goal、仓库和现有文档 | 仓库快照、调用链、未知项 | 源码和 SHA 可核验 |
| requirement_design | 业务目标、现有 Specs | 需求、范围、验收标准 | 必要问题已澄清 |
| architecture_design | 需求与技术基线 | 架构、接口、数据契约、实施计划 | 设计依据完整 |
| design_review | 冻结设计和裁定 | 独立 Review、Findings | 阻断项关闭、授权明确 |
| implementation | 已批准设计、白名单 | 代码、配置、文档变更 | 写者租约有效 |
| verification | 实际变更 | 测试、构建、安全扫描证据 | 确定性门禁通过 |
| code_review | 固定 SHA、真实 Diff、验证证据 | 独立 Review 报告 | Review 身份独立且证据完整 |
| bugfix | Findings | 修复 Diff、对照说明 | 未超过重试预算 |
| service_integration | 已通过门禁的组件 | 联调记录、接口证据 | 环境和权限已授权 |
| final_acceptance | 交付候选和全部证据 | 验收结论、剩余风险 | 指定验收主体确认 |
| delivery | 验收结论 | main 提交 SHA、变更清单、归档 | 人工审批完成 |

### 3.2 任务状态与阶段状态分离

- stage 表示当前 SDLC 阶段。
- task_status 表示任务生命周期：PENDING、RUNNING、WAITING_INPUT、WAITING_APPROVAL、PAUSED、FAILED、COMPLETED、CANCELLED。
- gate_status 表示当前门禁：waiting_input、waiting_review、waiting_approval、waiting_merge、approved、rejected、blocked。

状态迁移必须由 Runtime 的确定性规则执行。模型只能提交建议的下一动作，不能自行修改授权、降低风险等级或把 BLOCKED 改为 PASS。

### 3.3 实施与验证子流程

~~~text
IMPLEMENTATION
      |
      v
PRE_EXECUTION_CHECK
  |-- 基线 / 租约 / 授权 / 白名单 / 沙箱
  |-- 任一失败 -> BLOCKED
      |
      v
AGY_EXECUTION
      |
      v
POST_EXECUTION_AUDIT
  |-- exit code / 结构化状态 / 软拒绝 / 进程树
  |-- staged + unstaged + untracked + deleted + renamed
  |-- 白名单和敏感信息扫描
      |
      v
DETERMINISTIC_GATE
  |-- 失败 -> 有限修复 / 同错熔断 / 人工介入
  |-- 通过 -> 生成证据包
      |
      v
INDEPENDENT_REVIEW
  |-- PASS -> WAITING_APPROVAL
  |-- REVISE -> Findings -> 有限修复 -> 重新门禁 -> 新一轮 Review
  |-- BLOCKED -> 人工介入
~~~

L1/L2/L3 的 Review 频率和模型配对按《多模型路由与成本控制规范》执行，不得把每个 L1 任务都强制升级为高成本 Codex 盲审，也不得为降低成本跳过 L3 独立评审。

---

## 四、双 CLI 适配与真实调用契约

### 4.1 AGY CLI

AGY 适配器必须在启动时探测实际 CLI 版本和能力，并基于本机官方帮助/配置确认可用参数。不得将某一版本的参数假设硬编码为所有 Windows 环境均可用。

当前官方 CLI 参考：
- [Antigravity CLI Reference](https://antigravity.google/docs/cli/reference/)
- [Antigravity CLI Execution Modes](https://antigravity.google/docs/cli/modes/)

重要参数事实：
- -p / --print：非交互单轮调用。
- --model：请求选择模型；不能单独证明服务端最终解析的模型身份。
- --effort：请求思考档位，必须检查当前模型支持的范围。
- --output-format：支持 text、json、stream-json。
- --json-schema：AGY 结构化输出约束参数；不要误写为 Codex 的 --output-schema。
- --print-timeout：官方文档默认值为 0s（等待本轮完成，不设 CLI 内部时限）；Runtime 必须为每种任务显式配置超时并另设父进程 watchdog。
- --sandbox：请求启用终端沙箱；必须检测本机是否真正可用，不能仅凭传入参数认定已隔离。

执行模式：
- accept-edits：自动批准工作区内文件创建和编辑，但终端命令仍可能要求批准；不能据此宣称完全无人值守。
- auto：在支持的平台和版本中扩展自动命令执行并依赖终端沙箱；当前属于受版本、平台、账号类型限制的能力。启动时必须探测，不可用时不得自动降级为跳过权限。
- --dangerously-skip-permissions：自动化工作流明确禁止使用。

AGY 调用示意（实际参数以能力探测结果为准）：

~~~powershell
agy -p --model <resolved-model-slug> --effort <supported-effort> --mode=accept-edits --output-format json --print-timeout <explicit-timeout>
~~~

如果任务要求 AGY 输出符合 Schema 的最终结果，再按当前 CLI 版本使用 --json-schema <schema-path>。代码实施任务的成功不能只由模型自然语言回复判定。

### 4.2 Codex CLI

Review 使用新的独立 codex exec 进程，不复用实施会话，不恢复实施历史；按本机 CLI 版本验证参数。

官方参考：
- [Codex CLI Command Reference](https://learn.chatgpt.com/docs/cli/reference)
- [Codex CLI Non-interactive Mode](https://learn.chatgpt.com/docs/non-interactive-mode)

Review 调用约束：
- 使用 codex exec 非交互模式。
- 使用 --ephemeral，避免将本轮 Review 会话历史持久化为下一轮上下文。
- 使用 --sandbox read-only。
- 使用 --model 指定获准的 Reviewer Profile 对应模型。
- 使用 --output-schema <schema-path> 约束最终 Review JSON。
- 通过进程级超时、退出码和 Schema 校验处理异常。
- 明确验证 Reviewer Agent 配置确实被当前 CLI 加载；不能仅因仓库存在 .codex/agents/reviewer.toml 就假定该 Agent 已自动启用。
- Reviewer 只能读取冻结基线、目标提交、真实 Diff、Specs 和脱敏验证证据；不得写入被审源码。

### 4.3 CLI Bridge 统一接口

runtime/tools/cli_bridge.py 提供统一适配接口，不将供应商 CLI 参数泄漏到状态机：

- probe_capabilities()：版本、平台、模型列表、支持参数、沙箱状态。
- run_implementer(role_assignment)：按角色分配调用 Codex 或 AGY，不固定某个实施引擎。
- run_reviewer(review_assignment)：按作者集合、workflow_mode 和 execution_topology 选择合格 Reviewer，不固定为 Codex。
- run_codex() / run_antigravity()：分别封装各自 CLI 的版本、模型、effort、沙箱、输出和退出码。
- run_role()：统一执行角色任务，并将引擎和供应商 CLI 参数隔离在 Adapter 内。
- terminate_process_tree()：超时后终止整个子进程树并确认无残留写进程。
- parse_result()：解析结构化结果、stderr、退出码、usage 和拒绝状态。
- collect_telemetry()：记录本次真实调用证据。

成功判定必须综合退出码、结构化状态、拒绝/软拒绝信号、预期任务结果和后置 Git 审计。对于合法的只读分析或“确认无需修改”任务，Diff 为空不等于失败；对于预期应修改的实施任务，Diff 为空必须要求明确解释并由门禁判定。

---

## 五、模型路由与身份核验

### 5.1 路由规范

docs/多模型路由与成本控制规范.md 是唯一模型生态路由策略来源。本方案只实现执行适配和策略解析，不复制或重定义 Profile 能力表。执行引擎拓扑（CODEX_ANTIGRAVITY / CODEX_ONLY / ANTIGRAVITY_ONLY）与终端组织（SINGLE_TERMINAL / MULTI_TERMINAL）是独立维度，统一定义见《多引擎多终端自动化研发执行架构方案》。本文件的路由表描述既有模式下的默认阶段分工，不得将其解释为 Codex 永远只负责 Review、AGY 永远只负责实施。

| 风险/模式 | 研发路径 | Review 路径 | 自动化约束 |
|---|---|---|---|
| L1 / GEMINI_FULL | Hydrogen / Neon | 确定性门禁 + Neon 抽检 | 不强制每次调用 Codex 高成本盲审 |
| L2 / GEMINI_FULL | Orchestrator（Neon + Hydrogen 组合）或 Neon | 按规范使用独立配对；必要时升级跨池 | 复杂接口、共享契约和高影响变更提高 Review 等级 |
| L2 / 跨池 3.2 | AGY Neon / Hydrogen | Codex Astra Medium / High | 适合双终端自动化试点 |
| L3 / HYBRID | 按任务由 Gemini / AGY 执行 | 跨模型池独立 Review + 人工门禁 | 未确认裁定、DDL、资金、生产、真实交易等操作必须人工审批 |
| GPT_FULL | Codex / ChatGPT 按既有规范 | Sol / Astra 独立配对 | 双 CLI Runtime 不得擅自改写为 AGY 单一执行路径 |

Orchestrator 是 Neon + Hydrogen 的组合编排 Profile，不是 agy models 中必然存在的单一模型 slug。Runtime 必须将其解析为子任务调度策略；如果当前 CLI/Agent 能力不支持组合执行，则明确降级为 Neon 或暂停，不能把字符串 Orchestrator 当作模型 ID 传入。

### 5.2 模型身份字段

每次调用分别记录：
- requested_profile：工作台逻辑 Profile。
- requested_model_id：实际传给 CLI 的请求模型值。
- resolved_model_id：CLI/Provider 可核验的最终解析模型 ID；没有可信来源时为 null。
- provider、client、cli_version、effort、session_id、started_at、completed_at。
- identity_source：CLI 结构化响应、Provider 元数据、受信审计日志或人工界面核验等证据来源。
- identity_evidence_sha256：身份取证原始证据的哈希；证据内容脱敏后保存。
- identity_verified：只有可信来源确实给出本次运行身份，且证据与本次 run_id 关联时才为 true。

agy models 仅用于发现可用模型；--model 仅表示请求选择；二者都不能单独将 identity_verified 设为 true。若 CLI/Provider 没有公开可信的最终模型身份字段，则记录 UNKNOWN / false，并阻断依赖身份独立性的正式 Review 签署。不得通过新增命令行布尔参数或模型自述伪造核验结果。

---

## 六、状态安全、并发控制与恢复

### 6.1 修复 build_handoff 的更新语义

将当前单一“重新生成整个 state”的行为拆为：
- create_handoff：仅用于创建新任务，要求 task_id 不存在且活动指针无冲突。
- update_handoff：只更新明确允许修改的字段，不重建整个状态对象。

更新时必须提供：
- expected_state_revision
- expected_previous_state_sha
- expected_active_task_id（涉及活动指针时）
- 本次变更的字段白名单和操作者信息。

必须保留已有的 writer_lease、authorization、review_policy、retry_control、frozen_decisions、历史 Review 和验证记录。状态更新采用字段级 Patch；未知字段必须保留，不得静默丢弃。

写入顺序：
1. 获取本地/集中式状态锁。
2. 重新读取远端或本地最新状态并核对 revision、SHA 和活动任务。
3. 验证 Patch 的字段范围与状态迁移合法性。
4. 写入同目录临时文件，flush/fsync 后原子替换。
5. 递增 revision，记录 previous SHA、更新者、run_id 和时间。
6. 释放锁；失败时保持原状态不变。

### 6.2 Writer Lease

租约至少包含：
- lease_id、status、client、provider、runtime_model_id。
- workspace_id、process_id、scope、acquired_at、heartbeat_at、expires_at。
- 单调递增的 fencing_token。

规则：
- 同一仓库或重叠文件范围不能存在两个有效写者。
- 续租必须验证 lease_id 和 fencing_token。
- 过期租约不能自动证明旧进程已经停止；必须检查进程树和工作区写入状态。
- 旧进程即使恢复，也不能凭过期租约继续提交状态或交付文件。
- 单机文件锁仅适用于单机运行；多机/多执行节点应使用具备事务和唯一约束的共享状态存储。

### 6.3 ACTIVE_TASK 与恢复

ACTIVE_TASK.json 更新采用 CAS，不能由普通证据打包操作无条件覆盖。任务只有在 COMPLETED 或 CANCELLED 时才清空活动指针。

进程崩溃恢复必须重新核对：
- 当前 main HEAD、冻结基线、worktree HEAD。
- 工作区 staged / unstaged / untracked 状态。
- writer lease、fencing token、进程树。
- 最近一次成功状态 revision 和 evidence SHA。
- 当前阶段所需的上游 Review / 授权是否仍有效。

基线、Diff 或授权变化时退回勘探/Review，不得仅凭旧 state 续跑。

---

## 七、工作区隔离、白名单与风险门禁

### 7.1 main-only 工作方式

项目约定统一提交 main，不创建特性分支。为隔离 AGY 写入，采用 detached worktree：

1. 读取并冻结 main 完整 SHA。
2. 基于该 SHA 创建独立 detached worktree，不创建命名分支。
3. AGY 只在该 worktree 和白名单范围内写入。
4. 执行 Git 审计、确定性门禁和独立 Review。
5. Review PASS 后进入 WAITING_APPROVAL。
6. 人工批准后，将已审查提交 fast-forward/cherry-pick 到最新 main；若 main 已前进，先 rebase/reapply 并重新执行受影响门禁和 Review。
7. 不允许 Runtime 自动推送、强推或绕过人工审批。

Codex Reviewer 使用只读工作区/只读沙箱，不与 AGY 共享可写目录。

### 7.2 白名单必须前后双重校验

执行前：
- 规范化仓库根目录和允许路径。
- 拒绝绝对路径、路径穿越、越界符号链接和不允许的子模块路径。
- 明确允许新增、修改、删除、重命名的操作范围。
- 记录完整初始 Git 状态，保留用户已有改动。

执行后：
- 检查 staged、unstaged、untracked、deleted、renamed、copied 文件。
- 检查大小写折叠冲突（Windows）、符号链接目标和子模块变化。
- 对比执行前快照，区分 Runtime/AGY 产生的改动与原有用户改动。
- 越界时立即 BLOCKED，隔离证据并人工处理；不得自动对整个工作区执行 reset/clean。

白名单是执行前授权和执行后审计的组合，不是单独依赖 git diff --name-only 的事后检查。

### 7.3 操作级风险门禁

门禁由五个维度共同决定：风险等级、操作类型、仓库范围、文件/资源范围、用户授权。路径规则只是辅助信号，不能代替操作类型识别。

| 操作类型 | 默认自动化策略 |
|---|---|
| 文档、普通测试、低风险局部代码 | 在白名单内可自动实施，按路由执行 Review |
| 共享接口、权限、鉴权、核心业务逻辑 | 强制独立 Review |
| 金融策略阈值、风控规则、交易信号规则 | 人工确认规则变更；不得自动降低风险等级 |
| DDL、迁移执行、数据库升级/回填 | 设计和静态校验可按授权；实际执行单独人工审批 |
| 生产配置、生产数据写入、部署 | 默认禁止自动执行，必须专项人工审批 |
| 真实账户、资金、券商订单、实盘交易 | 不属于本 Runtime 自动化授权范围，禁止自动执行 |

L3 任务可以在明确授权范围内自动整理证据、修订文档和执行独立 Review，但不得据此推导出业务源码实施、DDL 执行或生产启用权限。

---

## 八、多仓协调、证据包与独立 Review

### 8.1 多仓协调

每个仓库独立记录：
- repository URL、branch、冻结 base SHA、observed HEAD SHA。
- dirty 状态、source_scope、变更文件、Diff SHA-256。
- 每仓测试命令、环境、退出码、执行时间、证据路径。
- 当前仓库状态和失败/等待原因。

多仓不是一个原子 Git 事务：
- 每仓有独立 worktree、写者租约、Diff 和门禁。
- 跨仓接口/Schema 契约先冻结，再并行实施无依赖任务。
- 任一仓库基线漂移时，暂停依赖该仓的后续动作并重新评估。
- 部分仓库成功、部分失败时，保留已完成仓库证据，停止整体交付，不伪装成全仓成功。
- 每个仓库的 main 提交单独审批，使用统一交付清单记录提交 SHA 和依赖顺序。
- 接口契约或上游实现变化后，所有受影响仓库的旧 Review 失效，必须重新验证。

### 8.2 Evidence Bundle

每个交接证据包至少包括：
- task_id、stage、mode、risk_level、state_revision、run_id、attempt_id。
- 所有仓库 URL、branch、base SHA、observed HEAD SHA、dirty 状态。
- 变更文件、Diff SHA-256、变更统计和未包含文件原因。
- CLI 版本、请求模型、可核验的实际模型身份、思考档位、调用耗时和 usage。
- 测试/构建/安全扫描命令、环境、退出码、日志路径和摘要。
- Review 报告、Findings、未关闭项、未执行项和人工审批记录。

证据打包前必须执行内容级敏感信息扫描：
- Token、密码、私钥、连接串和云凭证。
- 生产/用户数据、个人信息和真实账户信息。
- 日志中的请求头、Cookie、Authorization 和环境变量。
- 二进制、超大文件、密钥文件及本机绝对路径。

扫描失败或命中未能安全脱敏时，禁止生成可外发证据包并置为 BLOCKED。不得只依赖文件名过滤。

### 8.3 独立 Review 契约

Reviewer 输入必须固定到：
- 目标仓库 URL 和完整 base/head SHA。
- 每仓 Diff 及 SHA-256。
- 相关 Specs、冻结裁定和任务验收标准。
- 确定性验证证据和未验证项。

Reviewer 必须：
- 与被审交付物的实际作者身份不重叠；不能证明独立时标记 BLOCKED。
- 运行于新建独立进程和只读沙箱。
- 不修改被审源码，不执行数据库或生产操作。
- 输出符合 review-verdict.schema.json 的结构化裁决。
- 对每个 Finding 给出 ID、严重度、文件/行、事实证据、影响、修复建议和复核标准。

PASS 的必要条件：
- Review 的 base/head SHA 和 Diff SHA 与本轮证据一致。
- 确定性门禁通过，所有强制检查有真实执行证据。
- 无未关闭 P0/P1；P2 有明确接受人和处理计划。
- Reviewer 身份独立性已核验。
- 人工授权范围未发生变化。

Review PASS 只表示审查通过，不等于人工验收、main 提交、部署或生产启用已完成。

---

## 九、状态 Schema 与兼容升级

当前 templates/handoff-state.schema.json 将 schema_version 固定为 1.1.0。因此不能仅在同一文件中将版本值改为 1.2.0，同时宣称旧版验证完全兼容。

升级要求：
1. 保留 v1.1.0 Schema 和现有任务读取能力。
2. 新增独立的 v1.2.0 Schema，或建立显式版本路由的联合 Schema。
3. 提供 v1.1.0 → v1.2.0 的确定性迁移器和迁移报告。
4. 未知字段必须保留；旧任务不能因升级丢失授权、租约、Review、重试或历史决策。
5. 每次迁移记录 source SHA、target SHA、迁移器版本和结果。

v1.2.0 建议扩展：
- execution_telemetry：按 run_id / attempt_id 记录调用、usage、耗时、退出码和拒绝状态。
- identity_evidence：请求模型、解析模型、身份来源、证据哈希和核验结果。
- review_verdict_history：追加式 Review 历史，不覆盖上一轮。
- file_scope：执行前冻结的读写路径、操作类型和仓库范围。
- writer_lease：lease_id、fencing_token、heartbeat、process_id、workspace_id。
- state_revision、previous_state_sha 和更新审计信息。

Schema 变更属于独立实施任务；本次文档修订不直接修改现有 Schema 或业务数据。

---

## 十、分阶段实施路线

### Phase 0：协议、安全与状态完整性加固

**目标**：先消除自动化可能造成的数据覆盖、越权写入和虚假 Review。

交付：
1. 重构 build_handoff.py 为 create/update 两种语义，增加 CAS、原子写入和历史保留。
2. 增加 ACTIVE_TASK 并发保护、Writer Lease 和 fencing token。
3. 冻结模型身份取证数据结构；无法取证时保持 UNKNOWN/false。
4. 建立 detached worktree、执行前/后白名单和进程树监管。
5. 建立敏感信息内容扫描。
6. 建立 v1.1.0/v1.2.0 Schema 兼容与迁移策略。
7. 统一三种研发模式和跨池路由配置来源。

退出标准：
- 状态并发更新冲突能被拒绝，不丢失任何既有字段。
- 活动任务指针不能被普通更新覆盖。
- 模型身份未知不能通过独立 Review 门禁。
- 用户原有工作区改动不会被自动清理。
- 白名单越界、沙箱不可用、敏感信息命中均失败关闭。

### Phase 1：双 CLI Adapter

**目标**：在目标 Windows 环境中建立可探测、可超时、可审计的 CLI 调用能力。

交付：
1. runtime/config.py：加载模式、风险、任务阶段、模型 Profile、能力探测和超时预算。
2. runtime/tools/cli_bridge.py：AGY / Codex 子进程适配、结构化解析、进程树终止。
3. AGY 版本、sandbox、mode、model、effort、JSON Schema 参数探测。
4. Codex 独立 Review 进程、read-only sandbox、ephemeral 和 output schema 校验。
5. usage、耗时、退出码、软拒绝和身份证据采集。

退出标准：
- 对只读、写入、超时、CLI 不存在、模型不可用、权限拒绝、结构化输出不合法和子进程残留均有自动化测试。
- 身份未知时不会错误标记 verified。
- AGY 的 accept-edits / auto 差异和本机可用性有明确报告。

### Phase 2：确定性 Runtime 与全流程状态机

**目标**：打通任务状态、租约、风险门禁、确定性验证、Review 和恢复。

交付：
1. runtime/orchestrator.py：状态机、路由、阶段推进和重试熔断。
2. runtime/state_store.py：状态 CAS、原子更新、版本迁移。
3. runtime/lease.py：锁获取、续租、fencing token 和异常回收。
4. runtime/gates.py：风险门禁、白名单、测试和安全扫描。
5. templates/review-verdict.schema.json：结构化 Review 裁决。
6. 更新 build_handoff.py、handoff 文档和项目 Adapter。

退出标准：
- 故障注入覆盖进程崩溃、重复触发、锁过期、状态冲突、基线漂移、越界文件、同错重试和 Review 不合格。
- 未通过确定性门禁时不会启动代码 Review。
- 所有恢复场景均按预期进入恢复、暂停或 BLOCKED，不产生静默覆盖。

### Phase 3：工作台自身 L1/L2 试点

**目标**：先在非金融高风险任务验证双 CLI 真实运行，不直接接入金融生产任务。

试点范围：
- 文档和 Skills 规范维护。
- 普通单仓代码与测试。
- 低风险多文件修改。
- 确定性门禁失败后的有限自动修复。
- 独立 Review、人工审批和 main 提交。

退出标准：
- 至少完成多个真实任务，覆盖 PASS、REVISE、BLOCKED、超时和恢复。
- Review 的 SHA/Diff 对齐率 100%。
- 状态丢失、未授权写入、错误身份通过、虚报测试通过均为 0。
- 自动收敛率和成本指标基于真实运行样本统计，不以演示任务代替。

### Phase 4：金融多仓试点与 L3 人工门禁

**前置条件**：
- Phase 0–3 全部通过。
- 金融项目重新核验所有仓库 main SHA。
- 处理当前活动任务与旧基线差异，重新确认 ACTIVE_TASK 和授权。
- 由用户明确批准试点范围和操作类型。

实施策略：
1. 先对 L1/L2 文档、测试和非敏感契约任务开展多仓试点。
2. 每仓独立 worktree、SHA、Diff、租约和确定性门禁。
3. L3 仅自动化允许范围内的设计修订、证据整理和独立 Review。
4. DDL 执行、数据库升级、策略阈值启用、生产数据写入、部署和真实交易继续由人工审批。
5. 未经独立 Review 和人工批准，不提交 main。

退出标准：
- 多仓部分失败可恢复且不误报整体成功。
- 跨仓契约变化能触发受影响 Review 失效和重新验证。
- L3 越权操作为 0。
- 每次交付均可从任务状态追溯到每仓提交 SHA 和验证证据。

### Phase 5：LangGraph 编排演进

**前置条件**：Phase 0–4 的状态、接口、证据和恢复机制已稳定。

迁移原则：
- CLI Adapter、State Store、Lease、Gate、Evidence、Review Provider 作为独立接口。
- LangGraph 负责图编排、条件路由、并行扇出、人工中断和 Checkpointer。
- 不直接把旧 JSON 文件整体强制映射为 LangGraph State；先定义显式 State Adapter 和 Reducer。
- 多仓并行仅在契约冻结、文件范围不重叠、租约互斥和依赖明确时启用。
- Checkpointer / BaseStore 的持久化与权限策略单独评审。
- 不承诺“零返工”；以接口复用和迁移测试证明兼容性。

---

## 十一、量化验收与运行观测

### 11.1 安全硬指标

| 指标 | 达标要求 |
|---|---:|
| 状态丢失/并发覆盖 | 0 |
| 活动任务指针误覆盖 | 0 |
| 旧租约持有者继续写入 | 0 |
| 模型身份错误通过 | 0 |
| 白名单越界交付 | 0 |
| 敏感信息进入证据包 | 0 |
| Review SHA / Diff SHA 不一致 | 0 |
| L3 未授权操作 | 0 |
| 未执行测试虚报通过 | 0 |
| 未经人工批准提交 main | 0 |

### 11.2 效率和质量指标

每个任务记录：
- 自动完成率、自动修复成功率、Review 首轮通过率。
- P0/P1 检出率、缺陷逃逸率、人工介入率。
- 各阶段耗时、模型调用次数、输入/输出 Token、Provider usage。
- 单任务预算、单阶段预算、超预算次数。
- 每次模型升级的原因和效果。
- 多仓等待时间、并行收益和恢复次数。

确定性门禁前置拦截率、三轮内自动收敛率、高成本模型调用占比等目标值，应在真实试点样本上定义统计口径后评估；不得把尚未运行的目标值写成已达成事实。预算超限或同错重复达到阈值时停止自动重试并移交人工。

---

## 十二、实施边界与变更控制

本方案只定义工作台通用研发编排能力，不改变各业务仓库的领域规则、数据库模型或业务 API。

以下变更必须建立独立任务和授权：
- 修改 handoff Schema / 迁移器。
- 修改金融策略、风控和交易规则。
- 修改数据库 DDL、ORM 或迁移。
- 接入生产数据、生产凭证或真实账户。
- 修改模型路由规范中的模型职责和独立 Review 配对。
- 启用自动提交、自动推送、部署或生产操作。

任何阶段如发现现有项目 Specs 与通用方案冲突，以项目当前冻结的人工裁定和业务 Specs 为准；冲突必须显式记录，不允许 Runtime 自动选择对业务影响更大的解释。


---

## 方案扩展：单引擎、双引擎与多终端自动化

本文件定义 Codex CLI 与 Antigravity CLI 的双终端安全基线、状态管理、CLI Adapter 和实施阶段。其上层统一执行架构、/plan 与 /goal 命令契约、CODEX_ANTIGRAVITY / CODEX_ONLY / ANTIGRAVITY_ONLY 三种执行引擎模式、SINGLE_TERMINAL / MULTI_TERMINAL 终端组织、角色模型动态路由及 Windows / macOS / Linux 适配，统一见 [多引擎多终端自动化研发执行架构方案](多引擎多终端自动化研发执行架构方案.md)。

两份方案分工：本文件是双 CLI 安全和 Runtime 演进基线；多引擎方案是面向用户命令、角色分配、终端拓扑和跨平台执行的上层架构。两者共同遵守现有 HYBRID / GPT_FULL / GEMINI_FULL 路由、handoff 单一状态源、独立 Review 和风险授权规则。


## 十三、CLI 安全执行与当前能力事实（2026-12-03）

### 13.1 Codex CLI

自动化 Adapter 使用：
- Reviewer / Planner：`codex exec --ephemeral --sandbox read-only --ask-for-approval never`
- Implementer / Tester：`codex exec --ephemeral --sandbox workspace-write --ask-for-approval never`
- 写入模式显式覆盖 `sandbox_workspace_write.network_access=false`
- 固定 `--cd` 到授权 worktree；按需使用 `--output-schema`

禁止 `--yolo`、`--full-auto`、`danger-full-access` 和绕过审批参数。Codex CLI 的 `--help` 只用于能力探测，不证明实际 OS sandbox 已生效。

### 13.2 Antigravity CLI

- 使用 `--print`、`--mode`、`--sandbox`、`--model`、`--effort`、`--output-format json` 和 `--print-timeout`。
- AGY Extra High effort 值为 `xhigh`。
- Auto-mode 版本门槛：macOS/Linux CLI 1.3.5+，Windows CLI 1.4.4+；但账户资格、Windows OS build 和沙箱能力必须另行核验。
- headless auto-mode 在沙箱不可用时可能回退到默认模式；请求 `--sandbox` 不是沙箱成功证明。
- fine-grained permissions 要求 deny `unsandboxed(*)`、`read_url(*)`、`execute_url(*)`、`mcp(*)` 和高风险命令；当前 Windows Adapter 直接 BLOCKED，等待 Windows permission/sandbox provider。
- 不允许使用 `--dangerously-skip-permissions`。

### 13.3 本轮代码交付

`runtime/cli/codex.py`、`runtime/cli/antigravity.py`、`runtime/os_adapter.py`、`runtime/security/` 和 `runtime/state/lease.py` 已建立安全底座。当前没有可信 Sandbox Provider，所有真实 Agent 执行仍 fail closed。详细验收状态见 [安全底座实施与验收](自动化执行安全底座实施与验收.md)。

## 十四、当前插件及执行边界

- 当前基线 `0c4eeb3c786be36abf821d3a4102f4df235215b2` 的 Finance Adapter 为 `planning_only`、`planning_enabled: true`、`execution_enabled: false`。以实际配置及最新独立 Review 为准，不得将早期目标表格当作当前运行事实。
- `runtime/auto/README.md` 与 `runtime/auto/skills/auto-rd/SKILL.md` 声明 `auto/<TASK_ID>` 特性分支交付，与本方案 main-only、独立 `automation/` 状态根约束冲突。该轨道不作为金融自动化插件执行入口；包括 plan/goal/refine 在任何副作用前阻断，直到 Runtime 完成兼容整改、真实验证和独立签署。不改变现有交互式助手或 Track B 源码。
- 新增 [AI金融自动化研发 Skills 插件](../clients/chatgpt/ai-finance-investment-automation-rd/README.md)，仅提供只读规划、门禁核验、审查与终端接力，不内置 CLI bridge 或自动取得权限。
- 四阶段执行交接统一见 [实施计划](多引擎多终端自动化研发实施计划.md)；验收事实见安全底座、Runtime 验收及独立 Review 报告。历史交接原文可由固定提交追溯。
