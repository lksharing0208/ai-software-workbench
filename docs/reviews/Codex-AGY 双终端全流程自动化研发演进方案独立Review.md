# Codex CLI × AGY 双终端全流程自动化研发演进方案独立 Review

> **Review 日期**：2026-12-02  
> **Review 结论**：**REVISE**  
> **严重度汇总**：P0 × 3、P1 × 8、P2 × 3  
> **审查仓库**：lksharing0208/ai-software-workbench  
> **审查分支**：main  
> **审查基线 HEAD**：40385d94ea242e1cb050879c98c9f736c73961ae  
> **被审方案**：docs/Codex-AGY 双终端全流程自动化研发演进方案.md  
> **被审方案 Blob SHA**：a80aa761d3c4d7a67fdfbf7a83ff61a77c3786af  
> **修订方案提交**：dab9db77d83c249da3a68681399feb3fb7e7670d  
> **Review 类型**：静态架构 / 状态协议 / CLI 契约 / 安全边界 / 多仓交付 Review

---

## 一、执行摘要

方案采用 Codex 规划与独立评审、Antigravity CLI（AGY）实施、Python 确定性 Runtime 调度的方向正确，且可以复用工作台已有的 handoff、Skills、模型路由、项目 Adapter 和 Reviewer Agent 资产。

但原方案尚不具备无人值守执行条件。最大风险不是模型代码质量，而是自动化控制面可能：
- 重置正在使用的 Writer Lease 和授权记录；
- 覆盖另一个任务的 ACTIVE_TASK；
- 将请求模型误记为已核验的实际运行模型；
- 把 accept-edits 错当成终端命令完全自动批准；
- 在 Windows 沙箱不可用时仍继续执行；
- 通过路径白名单以外的未跟踪文件、符号链接或子进程写入越界；
- 在多仓部分成功时误报整体完成；
- 在没有固定 SHA / Diff / 验证证据时产生 Review PASS。

**结论：REVISE。** 必须先完成 P0 和 P1 对应的协议与安全修订，再进入 Runtime 实施。仅修改文档不等于这些风险已经在代码层关闭。

## 二、审查范围与证据基线

### 2.1 已核对文件

| 文件 | Review 时 Blob SHA | 核验用途 |
|---|---|---|
| docs/Codex-AGY 双终端全流程自动化研发演进方案.md | a80aa761d3c4d7a67fdfbf7a83ff61a77c3786af | 本轮主审方案 |
| scripts/build_handoff.py | 40fa297bb17afc0ed54a64445ca2bb86d204ff8f | 状态生成、Writer Lease、ACTIVE_TASK 和证据打包 |
| templates/handoff-state.schema.json | e938add8911e835796b12e578a03a12209a00157 | v1.1.0 状态契约 |
| docs/多模型路由与成本控制规范.md | 902ba3c65811f7ebeb97bdd2f06b6e3f0a318f85 | HYBRID / GPT_FULL / GEMINI_FULL 与风险路由 |
| docs/基于 LangGraph 的 AI 研发助手演进方案.md | 06a6868d651768d0065f400ae83096b06bf7b835 | 未来编排架构与迁移目标 |
| .codex/agents/reviewer.toml | 2a09248d81b5a3bd3093576ac045476a9d6c4e2a | Reviewer Agent 现有配置 |

### 2.2 跨仓状态核验

Review 同时核对了金融试点仓库的活动任务和五仓 main SHA。当前活动任务指向 TASK-20261201-BACKTEST-TRADING-DESIGN，其 state 中记录的 primary/workbench 冻结基线与 Review 时实际 main 存在差异；该任务的独立评审身份门禁也仍为 BLOCKED。

因此，金融试点不得直接沿用旧 state 自动恢复。进入试点前必须重新勘探、逐仓 compare、冻结最新 SHA，并由任务所有者确认任务是否继续。

### 2.3 审查限制

本轮为仓库静态 Review：
- 已读取方案、handoff 生成脚本、状态 Schema、路由规范和 LangGraph 演进文档。
- 已核验 GitHub main 快照、金融项目活动任务和相关仓库 SHA。
- 未在用户 Windows 环境运行 agy 或 codex CLI。
- 未执行测试、构建、进程权限、沙箱、模型身份和多进程并发实测。
- 未修改运行时代码、handoff Schema、数据库或业务仓库。

因此，本报告不声称 Windows CLI 能力、Provider 运行时模型身份或 Runtime 故障恢复已经通过实测。

---

## 三、Findings 汇总

| ID | 严重度 | 问题 | 处理要求 |
|---|---|---|---|
| F01 | P0 | build_handoff.py 重建 state 会重置租约、授权、Review 策略和重试状态，并无条件更新活动指针 | Phase 0 必须修复 |
| F02 | P0 | 模型身份核验可被命令行布尔参数或请求模型值伪造 | Phase 0 必须修复 |
| F03 | P0 | AGY 执行模式、终端权限和沙箱边界不足以支撑无人值守 | Phase 0 必须修复 |
| F04 | P1 | 状态机只覆盖实施—门禁—Review，未覆盖完整 SDLC | 实施前补齐 |
| F05 | P1 | 模型路由与现有三模式、L1/L2/L3 规范不完全一致 | 统一路由单一事实源 |
| F06 | P1 | Writer Lease 缺少并发锁、心跳、fencing token 和进程身份 | Phase 0 必须补齐 |
| F07 | P1 | L3 门禁主要依赖路径匹配，未覆盖操作类型和授权维度 | Phase 0 必须补齐 |
| F08 | P1 | Reviewer Agent 加载、独立性、只读和输出 Schema 契约不完整 | Phase 1 必须补齐 |
| F09 | P1 | 证据包缺少全量 Diff 内容级敏感信息扫描 | Phase 0 必须补齐 |
| F10 | P1 | 特性分支交付方式与项目 main-only 约定冲突 | 修订交付方式 |
| F11 | P1 | 多仓部分失败、基线漂移和跨仓 Review 失效机制不完整 | Phase 2/4 必须补齐 |
| F12 | P2 | v1.1.0 Schema const 与“v1.2.0 完全向后兼容”表述冲突 | Schema 升级阶段修复 |
| F13 | P2 | LangGraph “零返工”迁移承诺缺少接口和状态适配契约 | Phase 5 以接口验证 |
| F14 | P2 | 成本遥测不完整，AGY print-timeout 默认值描述错误 | CLI Adapter 阶段修复 |

---

## 四、详细 Findings

### F01 — P0：handoff 更新会破坏已有状态和活动任务

**证据**

scripts/build_handoff.py 在生成 state 对象时重新构造多个状态块，包括：
- writer_lease 初始为 free；
- retry_control 重新置零；
- review_policy 从本次命令参数重新生成；
- authorization 从本次命令参数重新生成；
- handoff.state_revision 重新设为 1；
- ACTIVE_TASK.json 根据当前命令参数无条件写入。

**风险**

普通的证据打包或状态刷新可能释放正在使用的租约、丢失授权和 Review 排除名单、重置重试计数，甚至覆盖其他任务的活动指针。这会造成并发写入、错误恢复和授权绕过。

**修复要求**

1. 拆分 create_handoff 与 update_handoff。
2. update 只允许字段级 Patch，保留所有未明确修改的字段和未知扩展字段。
3. 增加 expected_state_revision、previous_state_sha 和 expected_active_task_id。
4. ACTIVE_TASK 变更使用 CAS；普通证据打包不得改写活动指针。
5. 使用临时文件、flush/fsync 和原子替换；失败时旧状态保持不变。
6. Review 历史追加保存，不覆盖历史报告。

**验收标准**

- 并发更新使用旧 revision 时必须拒绝。
- Writer Lease、授权、Review 策略和重试计数不会因普通更新丢失。
- 其他 task_id 的 ACTIVE_TASK 不会被覆盖。
- 故障注入发生在写入各阶段时，状态文件始终是旧的完整版本或新的完整版本。

### F02 — P0：模型身份核验不能由请求参数或模型自述完成

**证据**

现有状态生成脚本允许通过命令行参数写入 identity_verified；方案又提出根据 agy models 的模型列表和 CLI 请求参数自动回填 runtime_model_id / identity_verified。

AGY CLI 文档将 agy models 定义为可用模型列表命令，将 --model 定义为本次会话的模型选择参数。这两者不能单独证明 Provider 本次实际解析和运行的模型身份。

**风险**

系统可能把请求模型、逻辑 Profile 或模型列表误认为实际运行身份，错误签署独立 Review。不同客户端、不同会话或不同逻辑别名也不能证明 Reviewer 与作者是不同模型。

**修复要求**

记录 requested_profile、requested_model_id、resolved_model_id、provider、client、cli_version、effort、session_id、identity_source、identity_evidence_sha256 和 run_id。

identity_verified=true 必须同时满足：
1. 有可信 CLI / Provider / 受信审计元数据给出实际解析模型 ID；
2. 证据与本次 run_id、会话和时间关联；
3. 证据来源可复核且哈希已记录。

若 CLI / Provider 不公开可信的最终模型身份，保持 UNKNOWN / false；正式独立 Review 门禁 BLOCKED。删除由普通命令行布尔参数直接置 true 的路径。

**验收标准**

- 请求模型与实际模型不一致时能检测或保持 UNKNOWN。
- 没有可信证据时 identity_verified 永远不能为 true。
- 身份证据缺失、哈希不一致或会话不匹配时独立 Review 不通过。

### F03 — P0：AGY accept-edits 不是无人值守终端授权，沙箱不可默认假设可用

**证据**

AGY 官方 CLI 文档：
- accept-edits 自动批准工作区内文件创建和编辑，但终端命令仍会请求批准。
- auto 模式扩展自动命令执行，但属于受平台、版本和账号类型限制的能力；Windows 支持条件包括 CLI 1.4.4+ 和终端沙箱可用，Business / Enterprise 账号可能不可用。
- --sandbox 在沙箱不可用时可能不生效。
- --dangerously-skip-permissions 会自动批准所有工具权限请求。

官方参考：
- https://antigravity.google/docs/cli/reference/
- https://antigravity.google/docs/cli/modes/

**风险**

将 accept-edits 当作全权限无人值守会导致终端命令等待人工确认、流程挂起；若为了消除交互而使用危险跳过权限参数，则可能执行破坏性命令。仅在执行后检查文件白名单，不能防止越界写入。

**修复要求**

1. 启动时探测 CLI 版本、平台、账号能力、mode 和 sandbox 实际可用性。
2. accept-edits 仅用于文件修改自动批准；终端命令按 allow/ask/deny 权限规则管理。
3. auto 仅在官方支持且沙箱确认可用时启用；否则暂停或走人工审批。
4. 禁止 --dangerously-skip-permissions。
5. 使用独立 worktree，执行前/后双重审计。
6. 超时后终止完整子进程树并确认无残留写进程。

**验收标准**

Windows 环境分别验证 sandbox 可用/不可用、accept-edits、auto 不可用、终端命令拒绝、超时和子进程退出；任何能力未知时均失败关闭。

### F04 — P1：当前自动状态机没有覆盖完整 SDLC

**问题**

原方案主要定义 IMPLEMENTING → DETERMINISTIC_GATE → BUILD_HANDOFF → BLIND_REVIEW → PASS / REVISE / BLOCKED，未将工程勘探、需求澄清、架构设计、独立设计 Review、服务联调、最终业务验收和交付归档纳入统一阶段模型。

**风险**

Runtime 可能在设计未冻结、上游需求未确认或业务验收缺失时直接进入编码；代码 Review PASS 可能被误认为最终业务验收。

**修复要求**

将完整 SDLC 作为主状态机，实施、确定性门禁、代码 Review 和有限修复作为子流程。区分 stage、task_status 和 gate_status。模型只能提出状态迁移建议，Runtime 根据确定性规则和人工授权推进。

**验收标准**

每个阶段均有明确输入、产物、责任角色、退出条件和失败路径；代码 Review PASS 不等于 final_acceptance 或 delivery 完成。

### F05 — P1：模型路由与既有规范存在冲突和误映射

**依据**

docs/多模型路由与成本控制规范.md 已定义 HYBRID、GPT_FULL、GEMINI_FULL、3.1/3.2 跨池路由和 L1/L2/L3 风险策略。

其中：
- L1 默认可走 GEMINI_FULL 轻量路径，确定性脚本加 Neon 抽检，不要求每个任务都调用 Codex 高成本盲审。
- L2 可以使用 GEMINI_FULL 或 3.2 跨池 Review。
- L3 必须使用 HYBRID 或跨池高风险 Review，并保留 human-gate。
- Orchestrator 是 Neon + Hydrogen 组合，不是固定的单一模型 ID。

**风险**

新 Runtime 若把所有任务强制改成 AGY 实施 + Codex Review，会改变现有路由策略、提高不必要成本，并可能把 Orchestrator 当成真实模型 slug。

**修复要求**

- 以现有多模型路由规范为唯一策略来源。
- Runtime 只实现配置解析、能力探测和 CLI 执行，不另造模型职责矩阵。
- L1/L2/L3 依照既有策略选择 Review 强度。
- Orchestrator 作为组合调度 Profile 解析；不支持组合执行时使用已批准的单模型 Profile 或暂停。
- 双终端只是执行通道，不是新的研发模式。

**验收标准**

路由单元测试覆盖三种模式、跨池 3.1/3.2、L1/L2/L3、模型不可用和降级；不允许静默改变 Review 配对。

### F06 — P1：Writer Lease 只有状态字段，没有真正的并发防护

**证据**

v1.1.0 writer_lease 主要包含 status、client、model_profile、runtime_model_id、scope、acquired_at、expires_at。未发现 fencing token、heartbeat、process_id、workspace_id 和可证明的原子锁实现。

**风险**

租约过期后，旧进程可能仍在运行并继续写入；新进程误认为租约可回收，造成双写。仅检查 JSON status=held 不能构成互斥锁。

**修复要求**

增加 lease_id、fencing_token、heartbeat_at、process_id、workspace_id、scope 和 owner 信息。获取/续租/释放都必须原子校验 lease_id 与 fencing_token。过期租约回收前必须确认旧进程已退出。多机执行使用事务型共享状态存储，不能依赖本地 JSON 锁。

**验收标准**

并发领取、租约过期、进程僵死、旧进程恢复、重复释放和两个 worktree 重叠写入等场景均能阻止旧持有者继续写入。

### F07 — P1：L3 门禁不能只依赖路径白名单

**问题**

仅使用 l3_human_gate_paths 不能识别同一路径下不同操作风险，也可能遗漏通过脚本、MCP、环境变量或命令行触发的高风险操作。

**修复要求**

按风险等级、操作类型、仓库范围、文件/资源范围和用户授权五个维度做门禁。策略阈值、风控规则、DDL 执行、生产配置、生产数据写入、部署和真实交易必须有独立授权。风险等级只允许人工确认升级，不允许模型或 Runtime 自动降级。

**验收标准**

对同一文件的只读、文档修改、规则修改、DDL 执行和生产写入分别判定；未授权高风险动作均在执行前阻断。

### F08 — P1：Codex Reviewer 调用和独立性证明不完整

**问题**

仓库已有 .codex/agents/reviewer.toml，但原方案没有证明 codex exec 子进程确实加载并选择该 Reviewer Agent，也没有冻结 Review 的 base/head SHA 和 Diff 哈希。

**修复要求**

- 每轮 Review 使用全新独立 codex exec 进程，不恢复实施会话。
- 使用 --ephemeral、--sandbox read-only、--model 和 --output-schema；按当前安装版本校验参数。
- 验证 Reviewer Agent 配置真实生效，不以文件存在代替加载证据。
- Reviewer 只读取固定 SHA、真实 Diff、Specs 和验证证据。
- 检查作者与 Reviewer 的可信 runtime identity 不重叠。
- 输出 JSON Schema 校验的结构化 verdict。

Codex 官方参考：
- https://learn.chatgpt.com/docs/cli/reference
- https://learn.chatgpt.com/docs/non-interactive-mode

**验收标准**

Review 输入、输出和报告均记录 base/head SHA、Diff SHA-256、Reviewer identity evidence；只读 Review 不得修改源码；身份无法证明独立时 BLOCKED。

### F09 — P1：证据包没有完整的内容级敏感信息扫描

**问题**

现有脚本包含路径过滤和日志脱敏，但未证明所有 tracked / untracked Diff、配置文件和日志都经过完整内容级凭证扫描。

**风险**

密钥、Token、连接串、Cookie、生产数据和用户信息可能进入 evidence-bundle、Review Prompt 或 Git 提交。

**修复要求**

在证据生成和 Review 调用前，对完整 staged / unstaged / untracked Diff 和日志做内容级扫描；扫描命中时阻断外发。脱敏必须可审计，不能把原始敏感值写入扫描报告。

**验收标准**

使用合成 Token、私钥、连接串、Authorization Header 和个人数据构造测试样本，确保均被阻断或安全脱敏；不得将真实凭证用于测试。

### F10 — P1：特性分支与 main-only 项目约定冲突

**问题**

原方案的 waiting_merge 交付路径依赖特性分支，与项目统一 main、不创建新分支的既定约定不一致。

**修复要求**

使用从冻结 main SHA 创建的 detached worktree 进行隔离实施，不创建命名分支。Review 通过后等待人工审批，再将审查过的提交应用到最新 main；main 前进后必须重新校验冲突和受影响门禁。不得自动推送、强推或绕过审批。

**验收标准**

全流程不创建新分支；AGY 和 Reviewer 不共享可写目录；未经人工批准不更新 main。

### F11 — P1：多仓部分失败与基线漂移缺少恢复协议

**问题**

多个 Git 仓库不能组成原子事务。原方案未完整定义部分仓库成功、其他仓库失败时的状态、补偿和 Review 失效机制。

同时，金融试点当前活动任务记录的冻结 SHA 与实际 main 有差异，说明只依赖历史 state 恢复并不安全。

**修复要求**

- 每个仓库独立记录 URL、branch、base SHA、observed HEAD、worktree、lease、Diff、验证和提交 SHA。
- 跨仓契约先冻结，再并行执行互不依赖的任务。
- 一个仓库失败时停止整体交付，保留已完成仓证据，不宣称全部完成。
- 上游契约变化使所有受影响仓库旧 Review 失效。
- 每次恢复都重新读取远端 main 并 compare；不能直接信任旧 state。
- 多仓提交采用分仓人工审批和统一交付清单，不宣称跨仓原子提交。

**验收标准**

故障注入覆盖一仓失败、多仓基线漂移、上游接口变化、部分提交和恢复；任务状态准确反映每个仓库结果。

### F12 — P2：v1.2.0 Schema 兼容声明与当前 const 冲突

**证据**

当前 templates/handoff-state.schema.json 的 schema_version 使用 const=1.1.0。若直接将该文件升级为 1.2.0，旧版本验证器不会接受新版本；“同一 Schema 完全向后兼容”的表述不成立。

**修复要求**

保留 v1.1.0 Schema，新增独立 v1.2.0 Schema 或版本分发 Schema；提供确定性迁移器，保留未知字段、租约、授权、Review 和历史决策。迁移必须记录源/目标 SHA 和工具版本。

**验收标准**

历史 v1.1.0 任务可继续读取；迁移后语义和关键字段不丢失；旧任务未经显式迁移不得被静默重写。

### F13 — P2：LangGraph “零返工”迁移承诺不成立

**问题**

CLI Bridge、配置和 JSON handoff 可复用，但文件状态机与 LangGraph State / Reducer / Checkpointer 不是天然等价契约。直接声称零返工会掩盖状态适配和并发语义差异。

**修复要求**

Phase 1–2 明确 Adapter 接口：CLI Adapter、State Store、Lease、Gate、Evidence、Review Provider、Workflow Transition。LangGraph 通过显式 State Adapter / Reducer 接入，迁移前进行状态一致性和故障恢复测试。

**验收标准**

以接口契约测试证明可替换性；不以文件路径或类名相同作为零返工证明。

### F14 — P2：成本遥测不足，AGY print-timeout 默认值描述错误

**证据**

原方案将 AGY --print-timeout 默认值写为 5m。当前 Antigravity CLI Reference 标注默认值为 0s，表示不设置 CLI 内部时限、等待本轮完成。

官方参考：https://antigravity.google/docs/cli/reference/

**修复要求**

- 不依赖默认超时；每种任务显式设置 CLI 超时和父进程 watchdog。
- 记录每次模型调用的 usage、输入/输出 Token、耗时、模型升级原因和失败成本。
- 配置任务预算、阶段预算、熔断阈值。
- 预算耗尽、同错重复或进程残留时停止自动重试。

**验收标准**

超时行为有确定性测试；usage 缺失时明确标记 unknown，不估算成真实 Token；成本统计可按 task_id / run_id / attempt_id 对账。

---

## 五、修订方案与 Findings 对应关系

修订后的主方案路径：
docs/Codex-AGY 双终端全流程自动化研发演进方案.md

| Findings | 修订方案章节 |
|---|---|
| F01 | 第六章：create/update、字段 Patch、CAS、原子写入 |
| F02 | 第五章：请求身份与实际身份分离、证据哈希 |
| F03 | 第四章、第七章：AGY mode、sandbox、权限和 worktree |
| F04 | 第三章：完整 SDLC 主状态机 |
| F05 | 第五章：统一既有三模式和风险路由 |
| F06 | 第六章：Lease、心跳、fencing token 和进程回收 |
| F07 | 第七章：操作级五维风险门禁 |
| F08 | 第四章、第八章：独立 Codex Review、只读和结构化输出 |
| F09 | 第八章：全量内容级敏感信息扫描 |
| F10 | 第七章：main-only + detached worktree |
| F11 | 第一章、第八章、第十章：多仓重新基线和部分失败恢复 |
| F12 | 第九章：Schema 版本化迁移 |
| F13 | 第十章：显式 Adapter / State Adapter |
| F14 | 第四章、第十一章：超时和成本遥测 |

**注意：** 本次修订只更新设计文档，没有修改 build_handoff.py、handoff Schema、Runtime、AGY 配置或任何业务仓库代码。F01–F14 的设计要求已纳入修订方案，但在对应实现和测试通过前，不能标记为工程风险已关闭。

## 六、建议实施顺序与准入门禁

1. **Phase 0 — 协议、安全和状态完整性**：先修 F01、F02、F03、F06、F07、F09。
2. **Phase 1 — 双 CLI Adapter**：处理 F08、F14，完成真实 Windows 能力探测。
3. **Phase 2 — Runtime 状态机**：处理 F04、F11，补齐状态迁移、恢复和多仓协调。
4. **Phase 3 — 工作台 L1/L2 试点**：先在非金融高风险任务验证 PASS、REVISE、BLOCKED、超时和恢复。
5. **Phase 4 — 金融多仓试点**：重新冻结五仓 SHA；L3 只运行明确授权的设计修订、证据整理和独立 Review；DDL、生产和真实交易继续人工审批。
6. **Phase 5 — LangGraph**：处理 F12、F13，基于稳定接口迁移，不承诺零返工。

准入条件：
- 所有 P0 实现并通过测试。
- P1 对应阶段门禁已关闭。
- 模型身份和 Reviewer 独立性可以证明，或系统能正确 BLOCKED。
- 多仓基线、状态、权限和证据可以复核。
- 用户明确批准下一阶段的仓库范围和操作权限。

## 七、最终验收标准

| 指标 | 必须达到 |
|---|---:|
| 状态丢失 / 并发覆盖 | 0 |
| ACTIVE_TASK 误覆盖 | 0 |
| 旧租约持有者继续写入 | 0 |
| 模型身份错误通过 | 0 |
| 白名单越界交付 | 0 |
| 敏感信息进入证据包 | 0 |
| Review SHA / Diff SHA 不一致 | 0 |
| L3 未授权操作 | 0 |
| 未执行测试虚报通过 | 0 |
| 未经人工批准提交 main | 0 |

自动收敛率、首轮 Review 通过率、成本、耗时和多仓并行收益必须以真实任务样本计算，不能用预估值或演示任务作为已达标证据。

## 八、参考资料

### 仓库内依据
- [被审原始方案](../Codex-AGY 双终端全流程自动化研发演进方案.md)
- [build_handoff.py](../../scripts/build_handoff.py)
- [handoff-state.schema.json](../../templates/handoff-state.schema.json)
- [多模型路由与成本控制规范](../多模型路由与成本控制规范.md)
- [网页端与客户端协同接力规范](../网页端与客户端协同接力规范.md)
- [LangGraph 研发助手演进方案](../基于 LangGraph 的 AI 研发助手演进方案.md)

### 官方 CLI 参考
- [Antigravity CLI Reference](https://antigravity.google/docs/cli/reference/)
- [Antigravity CLI Execution Modes](https://antigravity.google/docs/cli/modes/)
- [Codex CLI Reference](https://learn.chatgpt.com/docs/cli/reference)
- [Codex CLI Non-interactive Mode](https://learn.chatgpt.com/docs/non-interactive-mode)

---

## 九、Review 结论与签署边界

**结论：REVISE。**

本轮已完成静态方案审查并将修订要求纳入主方案。Review 不是 Runtime 实现验收；未运行的 CLI、Windows 沙箱、并发锁、模型身份和自动恢复仍然是待验证项。

Reviewer 标签：本次 ChatGPT 会话可用模型标识为 GPT-6.2。该标识不是 Provider 审计日志，不构成运行时模型身份的独立取证证据。若后续流程要求可审计的异构身份签署，必须由运行环境采集本轮 Reviewer 的可信 runtime identity evidence。

**下一步**：由未参与本方案修订的 Antigravity Neon High 对修订方案进行独立设计复审；复审只读，逐项核验 F01–F14 的设计关闭情况。若模型身份不能证明独立，必须保持 BLOCKED，不得签署独立 PASS。

## 十、P0 整改追踪（2026-12-03）

本节记录整改实现状态，不替代未参与实现的独立 Reviewer 复核。

| Finding | 本轮处理 | 证据与限制 | 状态 |
|---|---|---|---|
| F01 — state / ACTIVE_TASK 覆盖 | 新增 `scripts/handoff_state.py`；create-only 初始化、跨进程锁、原子替换、revision/SHA CAS、显式 ACTIVE_TASK CAS；`build_handoff.py` 重复执行只刷新证据 | 新增状态保留、并发创建、旧 revision、旧 SHA、活动任务切换、终态指针 CAS、原子替换故障、路径穿越和冻结 SHA 测试；本地 23 项测试通过 | IMPLEMENTED / 独立 Review 待完成 |
| F02 — 模型身份可伪造 | 拒绝 `--last-identity-verified` / `--next-identity-verified`；请求模型记录为 `requested_model_id`；实际模型 ID 和身份状态保持 UNKNOWN；普通 Patch 禁止写身份字段 | 新增命令行布尔参数拒绝和身份字段 Patch 拒绝测试；当前没有可信 Provider 身份适配器，不能签署 VERIFIED | IMPLEMENTED / 独立 Review 待完成 |
| F03 — AGY 无人值守权限与沙箱 | 当前仓库未发现 Runtime、CLI Adapter、OS Adapter 或真实 Sandbox Probe | 没有执行真实 AGY CLI/Windows 沙箱测试；自动化无人值守执行继续禁止 | BLOCKED / 待 P1 实施 |

### 10.1 双轨流程保护

本轮将现有交互式 AI 研发助手与新增自动化研发流程定义为两个独立流程：

- 现有助手默认入口 `skills/ai-rd-workflow` 不变，继续人工控制和网页端/客户端接力。
- 自动化流程必须由独立 Runtime 入口显式启动。
- 助手状态根保持 `handoffs/`；自动化状态根为 `automation/handoffs/`。
- 共用状态工具必须显式传入状态根；默认路径保持兼容。
- 不共享 ACTIVE_TASK、Writer Lease、计划、授权历史和 Review 历史。
- 共享修复必须兼容两条流程；自动化专属问题不得修改助手默认行为。

### 10.2 当前 P0 总结

F01、F02 已有代码实现和本地测试，但独立 Review 尚未签署。F03 由于 Runtime 不存在，尚未完成代码层关闭。因此 **P0 总体状态仍为 BLOCKED，不允许开放无人值守 Runtime**。本次本地测试不是跨平台实测，也不代表 AGY 沙箱或 Provider 身份已核验。


## 十一、通用 P0 复审与二次整改记录（2026-12-03）

> 复审基线：`ai-software-workbench/main`，复审输入为本轮开始时最新 HEAD。以下为源码复核与整改记录；未取得 Provider 可信运行身份取证，因此不将本节作为异构独立 Reviewer 的正式签署。

### 11.1 复审结论

| Finding | 复审结果 | 处置 |
|---|---|---|
| F01 — state / ACTIVE_TASK 覆盖 | 原 create-only、CAS、锁机制保留；发现同一 task 重跑会用当前仓库快照覆盖旧 evidence，且 state 与 ACTIVE_TASK 两文件写入缺少失败回滚 | 本轮新增冻结快照比对、同任务证据只读保护、每任务构建锁、状态/指针写入失败回滚及 handoff_root 项目根约束 |
| F02 — 模型身份伪造 | 请求模型与实际模型分离；布尔参数和普通 Patch 不能将身份标记为 VERIFIED | 继续保持实际模型身份 UNKNOWN；无可信 Provider Adapter，不允许独立 Review 身份通过 |
| F03 — AGY 无人值守与沙箱 | 仓库仍无 Runtime、CLI Adapter、OS Adapter 和 Sandbox Probe | BLOCKED，转入下一阶段安全底座实施 |

### 11.2 F01 新发现与修复

**Finding F01-R1：冻结基线与证据包可能漂移**

原实现重复执行 `build_handoff.py` 时虽然不重建 state，但仍重新采集当前 HEAD/Diff 并覆盖固定的 `evidence-bundle.md` 和 `next-prompt.md`。因此 state 中冻结的仓库 SHA/Diff SHA 与证据包可能不一致。

整改：
- 同一 task 的构建由独立文件锁串行化；
- 已有 state 时比较仓库集合、URL、branch、base SHA、observed HEAD、dirty 状态、Diff SHA 和 changed paths；
- 基线一致时不重写 state、Diff、evidence 或 next-prompt；
- 基线不一致时以 BLOCKED 退出，要求新建 task 或走显式审查过的基线刷新流程；
- 新任务的 Diff/evidence 先准备，再 create-only 初始化 state，避免重跑覆盖既有证据。
- 采集源码快照时排除 `handoffs/` 工作流元数据，避免构建器把自身生成的 state、Diff、锁文件和证据再次纳入下一轮源码 Diff。

**Finding F01-R2：state 与 ACTIVE_TASK 双文件提交存在部分失败窗口**

原实现先替换 state，再替换 ACTIVE_TASK。如果第二步失败，可能出现 state 已终结而 ACTIVE_TASK 仍指向旧任务的情况。

整改：
- 初始化时 ACTIVE_TASK 写入失败，删除本次新建 state；
- Patch 同时切换 ACTIVE_TASK 时，指针写入失败则将 state 原子回滚到原始字节；
- 回滚本身失败时抛出明确的人工恢复错误，不吞掉异常；
- `handoff_root` 经 resolve 后必须位于 project_root 内，阻止路径穿越、外部目录和符号链接越界。

### 11.3 F02 复审边界

- `requested_model_id` 仅表示请求值，不作为真实模型身份。
- `runtime_model_id` 保持 UNKNOWN/null，`identity_verified` 保持 false。
- CLI 布尔参数不能写入身份通过状态；普通 Patch 不能改写 last_hop / next_hop 身份取证字段。
- 尚无可信 Provider/CLI 身份适配器，因此 F02 的“防伪造”代码边界已实现，但可信身份核验能力尚未实现。

### 11.4 验证与签署状态

本轮新增 3 项状态安全测试和 1 项集成测试扩展，覆盖 handoff_root 越界、ACTIVE_TASK 写入失败回滚、Patch 双文件回滚、同任务证据保持和基线漂移阻断。**新增测试尚未在本执行环境运行**；上一轮记录的 23 项测试结果不自动适用于本次修改。

复审模型会话标签为 GPT-6.2；没有可信 Provider runtime identity evidence，不能证明与先前实现者的模型身份独立。因此：
- 技术复审结论：F01 代码整改已补强，等待本地测试复跑；
- F02：防伪造路径已实现，真实 Provider 身份仍 UNKNOWN；
- F03：BLOCKED；
- **P0 总体：BLOCKED，不签署正式独立 PASS。**


## 十二、自动化执行安全底座实现复核（2026-12-03）

本轮新增安全代码已建立，但本节不构成生产就绪或 P0 F03 关闭签署。

| Finding / 风险 | 当前整改 | 剩余门禁 |
|---|---|---|
| F03 — Sandbox / unattended execution | 新增 Sandbox Capability fail-closed、OS ProcessSupervisor、Codex/AGY Adapter | 无可信 Sandbox Provider；真实 CLI、账户和 OS 沙箱探测未完成，仍 BLOCKED |
| F06 — Writer Lease fencing | 新增自动化独立 LeaseManager、单调 fencing token、heartbeat、scope 和本机过期进程核验 | 未集成每次文件写入和失租进程终止；跨主机租约不自动回收 |
| F07 — 操作权限不足 | 新增 Operation allowlist、hard deny、风险级别、项目根路径约束 | 尚未接入 Runtime 调度与每个工具调用 |
| F09 — 内容级敏感信息 | 新增 token/private key/credential URL scanner，并接入 handoff Diff、remote URL、敏感路径和测试日志 | 新增测试未运行；模型输出和 Runtime 日志保存链路尚未接入 |

### 12.1 Codex Adapter

- Reviewer/Planner 使用 `--sandbox read-only`；
- Implementer/Tester 使用 `--sandbox workspace-write`；
- 使用 `--ask-for-approval never`，使沙箱外请求失败而不是无人值守放行；
- 显式覆盖 `sandbox_workspace_write.network_access=false`；
- 使用 `--ephemeral`，禁止 `--yolo`、`danger-full-access` 和绕过审批参数；
- CLI help 探测不等于真实 sandbox canary，仍需 Provider 证明。

### 12.2 Antigravity Adapter

- AGY `--mode=auto` 只有在账户、CLI 版本、平台和沙箱全部核验后才能运行；
- headless auto-mode 在沙箱不可用时可能回退到默认模式；
- fine-grained permission deny 必须包含 `unsandboxed(*)`、网络/MCP 和 Git push/merge、CI/CD、发布、生产工具禁止规则；
- `--effort xhigh` 对应 Extra High；
- 当前 Windows Adapter 明确拒绝无人值守运行，等待 Windows permission/sandbox provider。

### 12.3 当前结论

新增代码的测试尚未在本轮执行；不引用上一轮测试结果作为本轮证据。没有可信 Sandbox Provider，因此 ProcessSupervisor 不会启动真实 Agent 执行。F03 仍 BLOCKED；F06/F07/F09 为实现部分原语、等待 Runtime 集成和测试的状态。


## 十三、通用 Runtime / Finance Adapter 实施复核状态

本轮新增 Runtime 计划编排内核和 Finance plan-only Adapter：

- `PlanValidator`：校验 main 分支、冻结 SHA、项目根路径 allowlist、禁止操作、风险门禁、独立 Reviewer 和 DAG 无环。
- `RuntimeStateStore`：自动化独立状态根、create-only、CAS revision/SHA、plan SHA 防篡改。
- `RuntimeOrchestrator`：显式 opt-in 创建计划；goal 需要可信审批、sandbox/CLI/model/account readiness 和 executor。
- `FinanceProjectContext`：仓库与路径范围从真实 Project Adapter 注入，金融执行默认关闭。

**未签署项：** 新增 Runtime/Finance 测试未执行；Project Adapter YAML 可信加载器、用户 CLI、Sandbox Provider、ApprovalProvider、GoalExecutor 和跨平台验证尚未完成。F03 仍 BLOCKED，不能开放 Agent 自动执行。
