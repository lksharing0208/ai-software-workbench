# Codex 桌面端执行交接：自动化研发四阶段实施

> 文档用途：交由 Codex Desktop 按阶段实施、验证、留档和提交。
> 目标仓库：lksharing0208/ai-software-workbench
> 基线核验时间：2026-12-03
> 代码基线快照：bd63040250352dcb3a6f1abac8c17788830d60c3
> 执行顺序：通用 P0 独立复审 → 自动化执行安全底座 → 通用 Runtime 独立建设 → AI 金融投资自动化研发助手
> 当前总状态：P0 / 安全执行链未关闭；Runtime 与 Finance 只允许 plan-only。

---

## 一、交接目标

基于当前 main 的真实代码和已记录的 Review Findings，按既定顺序完成四阶段建设。目标不是重写工作台，也不是把现有交互式 AI 研发助手替换成自动化 Runtime，而是在保留原流程的前提下，形成独立、可审计、失败关闭的自动化研发执行体系。

最终能力目标：

1. 通用 P0 问题经过独立复审、修复和复核，形成可签署的安全基线。
2. 自动化执行安全底座具备可信 OS 沙箱、强制写入 fencing、进程树管理、权限策略、身份验证和证据扫描。
3. 通用 Runtime 提供独立任务状态、项目解析、计划冻结、DAG 调度、/plan、/goal、恢复、Review 和交付能力。
4. Finance 领域在通用 Runtime 通过验收后接入，复用既有 DOMAIN、Skills、References、Templates 和 Scripts，不复制通用流程。

## 二、不可变更的执行约束

- 只在 main 分支工作，不创建新分支；开始前同步远端并核验最新 HEAD。
- 不执行 CI/CD，不部署，不发布，不触碰生产环境。
- 未经本任务明确授权，不执行 git push、merge、force push；禁止绕过仓库权限策略。
- 不允许自动真实交易、券商下单、账户或资金写入、生产 DDL、生产数据写入。
- 不允许通过 --yolo、--full-auto、danger-full-access、--dangerously-bypass-approvals-and-sandbox、--dangerously-skip-permissions 等参数绕过权限或沙箱。
- 未通过安全门禁前，Runtime 只能运行只读勘探和 plan-only；禁止启动 Agent 无人值守源码写入。
- 不改变现有交互式助手的默认入口、handoffs/、ACTIVE_TASK、任务生命周期和人工接力方式。
- 自动化任务只能使用 automation/handoffs/、automation/plans/、automation/artifacts/；不得覆盖或迁移助手 handoffs/。
- 复用现有 Skills、领域知识和工具；不重复造轮子，不引入无必要的新框架或依赖。
- 所有未知能力、未知模型身份、未知权限、未知仓库基线和未知沙箱状态均 fail closed。
- 每阶段记录实际执行命令、环境、退出码、测试摘要、文件 Diff、Review 结果和 commit SHA；未执行的项目明确写“未执行”，不得推断通过。
- 不以模拟 Provider 的 VERIFIED 结果代替真实 OS 沙箱、CLI 账户资格或模型身份验证。
- 变更必须保持业务语义和现有目录/命名规范；文档中文优先，不新增版本号命名。

## 三、当前基线事实

### 3.1 Git 基线

本次核验的 main HEAD：

- 仓库：lksharing0208/ai-software-workbench
- 代码快照：bd63040250352dcb3a6f1abac8c17788830d60c3
- 本文提交后 main HEAD 会继续前进。Codex 开始实施前必须执行 fetch/pull --ff-only，记录实际 HEAD，并确认它包含上述基线；不得直接把本文 SHA 当作永久最新基线。
- 现有《多引擎多终端自动化研发实施计划.md》含有较早基线和部分过时的“尚未实现”描述。执行时以当前源码、当前 Review 报告和本文交接顺序为准；不要按旧文档重建已存在的 Runtime 模块。

### 3.2 已存在代码

| 路径 | 当前能力 | 当前边界 |
|---|---|---|
| runtime/state/lease.py | Writer Lease、单调 fencing token、获取/心跳/释放、作用域检查 | assert_current 只在读取状态时持锁；锁释放后才做完整校验，且没有与实际文件写入绑定，不能视为强制 fencing |
| runtime/state/store.py | 自动化独立状态、create-only、CAS、状态迁移、冻结 plan SHA | 不负责拦截模型进程直接写文件 |
| runtime/plan.py | ExecutionPlan、TaskStep、仓库 main SHA、路径 allowlist、DAG、风险和独立 Review 校验 | Path 导入缺陷已修复并增加 round-trip 测试；测试尚未执行 |
| runtime/orchestrator.py | 显式 opt-in 的 create_plan / execute_goal；默认 Readiness/Approval Provider fail-closed；执行后迁移 WAITING_REVIEW | 允许注入任意 ReadinessProvider / GoalExecutor；尚未强制 Policy、Lease、Sandbox、CLI、ProcessSupervisor 形成不可绕过的执行链 |
| runtime/security/policy.py | 操作 allowlist、hard deny、风险等级和路径校验 | 尚未接入完整 Runtime 执行链 |
| runtime/security/content_scan.py | 私钥、Token、凭证 URL、密码赋值扫描与脱敏 | 需要覆盖模型输入/输出、命令输出、Diff、Review 和所有持久化证据 |
| runtime/security/sandbox.py | Sandbox Capability 数据结构、当前进程 HMAC 校验、UNKNOWN 默认阻断 | UnavailableSandboxProbe 当前恒为 UNKNOWN；进程内 HMAC 不是 OS 隔离证明 |
| runtime/os_adapter.py | argv 数组、shell=False、环境变量白名单、超时、进程组/Windows Job Object 管理 | Job Object / 进程组解决进程生命周期，不等于文件系统或网络沙箱 |
| runtime/cli/codex.py | Codex CLI 探测和受限参数构建 | CLI 参数存在不等于实际沙箱生效 |
| runtime/cli/antigravity.py | AGY CLI 探测、deny 规则校验和参数构建 | 账户资格、auto-mode、沙箱状态仍 UNKNOWN；Windows 无人值守执行保持阻断 |
| runtime/adapters/project.py | ProjectContext / RepositoryBaseline 协议 | 需要真实、可信的 ProjectContextProvider |
| runtime/adapters/finance.py | Finance plan-only ProjectContext、金融禁止动作、人工门禁和质量门禁 | planning_enabled=true、execution_enabled=false |
| verticals/finance/automation-adapter.yaml | Finance 独立自动化入口和 plan-only 配置 | 执行关闭，Provider 未注册 |
| tests/ | handoff、Runtime、CLI、OS、Lease、Security、Finance 测试 | 当前记录没有本轮实际执行证据 |

### 3.3 当前 Review Findings

权威报告：docs/reviews/自动化研发流程阶段一独立静态复审报告.md

| Finding | 严重度 | 当前结论 | 处理阶段 |
|---|---|---|---|
| R01 | P0 | Lease 校验与真实写入未原子绑定，失租 Worker 仍可能写入共享工作区 | 阶段二 |
| R02 | P0 | Orchestrator 未强制使用可信策略、Lease、Sandbox、CLI 和 ProcessSupervisor 执行链 | 阶段二 |
| R03 | P1 | Executor 成功后仍停留 EXECUTING | 代码已改为 CAS → WAITING_REVIEW；需实际运行回归测试 |
| R04 | P1 | OS 进程管理不能证明文件/网络隔离，且 Lease 未连接进程生命周期 | 阶段二 |
| R05 | P1 | 测试中使用模拟 VERIFIED Provider，不能证明真实 Provider | 阶段二 |
| R06 | P1 | 新增 Runtime 测试尚未执行 | 阶段一/二 |
| R07 | P0（plan-only） | ExecutionPlan.from_dict 使用 Path 未导入 | 代码已修复并新增 round-trip 测试；需实际运行 |

本报告属于静态复核，不是未参与实现者的正式独立签署。Codex 是实施者，不得自行签署自己编写代码的独立 Review。正式签署必须由未参与该 Diff 编写的 Reviewer 完成，并核验实际模型身份、审查 SHA 和证据。

### 3.4 当前测试资产

当前仓库已有以下测试文件：

- tests/test_handoff_state.py
- tests/test_build_handoff_identity.py
- tests/test_build_handoff_integration.py
- tests/test_runtime_lease.py
- tests/test_runtime_orchestrator.py
- tests/test_runtime_security.py
- tests/test_runtime_os_adapter.py
- tests/test_runtime_cli_adapters.py
- tests/test_finance_runtime_adapter.py

当前树未发现 pyproject.toml、requirements.txt 或 Makefile。优先沿用 Python 标准库 unittest，不为运行现有测试擅自增加依赖。

建议本地验证命令：

Windows:
~~~powershell
py -3 -m unittest discover -s tests -p "test_*.py" -v
py -3 scripts/validate_skills.py
~~~

macOS / Linux:
~~~bash
python3 -m unittest discover -s tests -p "test_*.py" -v
python3 scripts/validate_skills.py
~~~

如果实际 Python 版本、测试发现规则或依赖与上述命令不匹配，先检查仓库实际配置并记录原因，不得用伪造结果替代。

---

## 四、阶段一：通用 P0 独立复审

### 目标

对当前 main 重新建立可复现的审查基线，确认 R01–R07 的根因、影响范围、修复边界和验收证据。先完成独立复审与整改方案冻结，不得在审查证据不足时宣称 P0 已关闭。

### 执行任务

1. 同步 main，记录当前 HEAD、工作区状态、目标文件 SHA；确认当前代码包含本文基线。
2. 读取以下文件及其引用的真实源码：
   - docs/reviews/自动化研发流程阶段一独立静态复审报告.md
   - docs/自动化执行安全底座实施与验收.md
   - docs/多引擎多终端自动化研发实施计划.md
   - runtime/state/lease.py
   - runtime/orchestrator.py
   - runtime/security/
   - runtime/os_adapter.py
   - runtime/cli/
   - runtime/plan.py
   - runtime/state/store.py
   - tests/ 中对应测试
3. 运行现有 unittest 全量测试，优先确认 R03、R07 回归；记录命令、Python 版本、逐项结果和退出码。
4. 复核 R01：指出 assert_current 的锁释放时点，明确普通“先检查、后写文件”无法防止检查后失租。
5. 复核 R02：明确当前 Orchestrator 的依赖注入边界；确认生产运行不能把任意 mock ReadinessProvider 返回的 VERIFIED 当作可信证明。
6. 对 R04–R06 确认 OS 沙箱、进程终止、身份、内容扫描和测试覆盖缺口。
7. 检查现有 F01–F14 历史整改与当前代码是否一致，只保留仍有证据支持的 Finding；不得机械复制已解决问题。
8. 由独立 Reviewer 对 Finding、风险和阶段二技术方案进行审查；Reviewer 必须排除本轮 Codex 实施作者。

### 阶段一交付

- 更新独立 Review 报告：保留原始 Finding ID，记录状态、证据、影响、建议和复核人。
- 输出 R01/R02 的安全架构整改设计和测试矩阵，作为阶段二的冻结输入。
- 输出 R03/R07 的实际测试结果。
- 输出最新 main SHA、关键文件 SHA、测试环境、模型身份来源。

### 阶段一退出门禁

- Finding 有源码证据，不使用推测。
- R03/R07 测试实际通过；失败则先修复并记录。
- R01/R02 有可实施、可验证、无绕过路径的整改设计。
- 独立 Reviewer 确认 Findings 和整改设计。
- 阶段一只完成复审与方案冻结，不把 R01/R02 标记为已关闭；其代码整改在阶段二完成。

---

## 五、阶段二：自动化执行安全底座

### 目标

关闭 R01/R02，并补齐 R04/R05/R06。使模型进程不能绕过 Runtime 直接写入权威工作区；只有经过可信授权、策略检查、有效 Lease、真实 OS 沙箱和受控 Writer 的变更才能进入交付工作区。

### 5.1 R01：强制 Lease fencing 与写入隔离

不得只给 assert_current 增加一次检查后就宣称 fencing 已解决。当前检查和实际写入之间存在竞态。

推荐采用“Worker 隔离工作区 + 受控晋升写入”的模型：

1. 每个 Worker 使用独立 staging worktree / 临时工作区。模型进程只能写自己的 staging 工作区，不直接持有权威工作区的写权限。
2. 权威工作区的文件创建、替换、删除和补丁应用只能经过 FencedWorkspaceWriter / 等价受控写入器。
3. 受控写入器使用与 LeaseManager 相同的跨进程锁协议；在同一个临界区内重新读取 Lease 状态、校验 lease_id、fencing_token、expires_at、workspace_id、scope 和任务状态，然后执行原子文件晋升。
4. 晋升时再次校验目标路径、符号链接、路径穿越、仓库根、allowlist、文件类型和目标文件状态；拒绝越界或不确定路径。
5. 写入前在 staging 区完成 Diff 解析、内容扫描和必要验证；持锁区尽可能短，只执行最后的状态复核与原子晋升。
6. 多文件变更要有事务清单、逐文件结果和可恢复日志；不能把多个 os.replace 描述为跨文件原子事务。
7. Lease 续租失败、过期、token 变化、Worker 崩溃或无法确认进程身份时，立即阻止后续晋升并终止对应进程树；不自动回收身份未知的租约。
8. 旧 token 永远不能晋升文件；新 token 获取后，旧 Worker 的 staging 结果只能隔离留档或丢弃，不能直接覆盖权威工作区。

需要新增或调整的核心能力：

- FencedWorkspaceWriter（或职责等价模块）。
- LeaseManager 的原子验证/受控写入接口。
- Worker staging workspace 管理。
- Lease heartbeat/watchdog 与 ProcessSupervisor 终止联动。
- 写入审计记录：task_id、worker_id、lease_id、fencing_token、scope、target、before/after SHA、时间、结果。

禁止把普通 Python 文件锁当作 OS 强制访问控制。只要模型进程仍可直接写权威工作区，应用层 assert_current 就不能构成不可绕过的 fencing。

### 5.2 R02：建立唯一可信 Secure Executor

建立生产唯一执行路径，例如 SecureGoalExecutor + RuntimeFactory。可继续使用接口注入，但生产构造必须来自可信 Factory，不能接受任意返回 VERIFIED 的 Provider 作为生产证据。

生产执行链必须按顺序强制：

1. 校验显式用户 opt-in、任务状态、冻结 Plan SHA、Project Adapter 和当前各仓 main SHA。
2. 校验任务动作、风险等级、路径范围和硬禁止操作。
3. 校验必要的人类审批、审批对象、审批人、授权范围和有效期。
4. 通过可信 OS Sandbox Provider 获取当前平台、当前 worktree、当前 CLI、当前操作范围的沙箱证明。
5. 校验实际 CLI 可用性、版本、账户资格、模型解析结果和模型身份来源；requested_model_id 不能代替 resolved_model_id。
6. 获取 Writer Lease；模型进程只能访问自己的 staging workspace。
7. 使用 ProcessSupervisor 启动 CLI：argv 数组、shell=False、最小环境变量、超时、进程树归属和受控工作目录。
8. 运行期间续租并监控 Lease；失租时终止完整进程树，阻断写入晋升。
9. 对模型输出、命令输出、Diff、测试日志和 Review 产物执行内容扫描；敏感内容不得进入持久化证据。
10. 变更只能经 FencedWorkspaceWriter 晋升；写入前后记录 SHA 和审计事件。
11. 实施完成后进入 WAITING_REVIEW；独立 Review、确定性测试、业务验收和交付门禁完成前不得进入 COMPLETED。

要求：

- Orchestrator 不得把“Provider 返回 VERIFIED”当作唯一信任根。
- 生产 Factory 必须绑定可信 Provider、Policy Engine、Lease、Sandbox、CLI Adapter、ProcessSupervisor、Content Scanner 和 Fenced Writer。
- 测试 mock 必须明确标记 test-only，不能进入生产注册路径。
- 任何 Provider 缺失、证明过期、签名不可信、模型身份 UNKNOWN、账户资格 UNKNOWN、网络能力未知均 BLOCKED。
- 不能通过配置把 Finance 的 execution_enabled 或通用执行开关提前打开来绕过安全检查。

### 5.3 真实 OS Sandbox Provider

为目标操作系统实现可验证的 Provider。先探测 Codex Desktop 实际执行环境，再决定该平台的具体系统机制；不要把 Windows Job Object、POSIX 进程组、CLI sandbox 参数或进程内 HMAC 当作文件系统/网络沙箱。

每个平台 Provider 必须证明：

- 允许写入任务 staging workspace。
- 拒绝写入 workspace 外目录。
- 拒绝读取指定的敏感目录 canary。
- 拒绝网络访问（除非任务单独获批且策略明确允许；当前基线默认网络关闭）。
- 只允许声明的命令、进程和操作。
- 沙箱证明绑定 OS/build、Provider 版本、CLI 版本、worktree、operation、网络策略、时间和证据 SHA。
- 证明过期、工作区变化、CLI 变化或 Provider 不可用时失效。

平台策略：

- 当前开发机平台先完成端到端验证；未验证平台维持 BLOCKED。
- Windows 上 AGY 无人值守执行当前明确 BLOCKED，不得因为 CLI 支持参数而解除。
- macOS / Linux 也必须分别实测；不得将一个平台的结果推广到另一个平台。
- Provider 的真实 canary 必须使用临时目录和无敏感数据测试对象，不得访问真实密钥或生产文件。

### 5.4 测试与故障注入

必须新增/补齐：

- Lease token 1 失效后 token 2 获取成功，token 1 晋升必须失败。
- Lease 检查与写入并发竞争时，旧 Worker 无法修改权威工作区。
- 两个 Worker 重叠 scope 时不能双写；不重叠 scope 的并发策略必须有明确测试。
- staging workspace 与权威工作区隔离。
- 路径穿越、符号链接、目标文件替换、路径大小写和重解析攻击。
- 心跳失败、Lease 过期、进程崩溃、父进程退出、子进程脱离进程组和超时。
- 沙箱外写入、敏感目录读取、网络访问 canary 均被真实 OS 拒绝。
- 沙箱证明伪造、重放、过期、错误 workspace、错误 operation、network_access=true 均失败。
- 任意 mock VERIFIED Provider 不能通过生产 Runtime Factory。
- 模型身份 UNKNOWN、CLI 不存在、AGY 账户资格 UNKNOWN 均 BLOCKED。
- 凭证扫描覆盖 prompt、stdout、stderr、Diff、测试日志和 Review 文件。
- Codex / AGY dangerous flags 全部被拒绝。
- 状态 CAS 冲突、进程重启恢复和部分文件晋升失败均有可恢复证据。

### 阶段二退出门禁

- R01：不存在模型进程绕过 Fenced Writer 写入权威工作区的路径；旧 token 无法晋升。
- R02：生产 Runtime 只有唯一 Secure Executor 执行路径；无法通过任意 DI 或 mock Provider 绕过。
- R04：进程生命周期与 Lease 失效联动；沙箱能力由 OS Provider 真实证明。
- R05：单元测试与真实集成测试区分；mock 不能冒充平台证明。
- R06：所有新增单元测试通过，平台集成测试有逐平台证据。
- 当前主机平台完成 canary；其他平台未完成则继续 BLOCKED。
- 未参与实现的 Reviewer 对最新 Diff 和测试证据独立签署。
- 阶段二通过前，不开放 Runtime Agent 无人值守源码写入。

---

## 六、阶段三：通用 Runtime 独立建设

### 目标

在阶段二安全门禁通过后，将现有 Plan、State Store、Orchestrator 从核心 API 建设为可运行的通用 Runtime。Runtime 是独立产品流程，复用通用 Skills 和领域包，但不接管交互式助手状态。

### 6.1 项目与配置

- 实现可信 ProjectContextProvider，读取已审核的 Project Adapter；不接受模型任意传入的路径、SHA、权限或 allowlist 作为信任依据。
- 每个仓库独立记录 path、branch=main、main SHA、允许路径、技术栈、测试入口和工程约束。
- 每次 /plan 和 /goal 开始前核验远端 main 和本地工作区；发生基线漂移必须重新计划或 BLOCKED。
- 兼容现有 HYBRID / GPT_FULL / GEMINI_FULL 工作模式；执行引擎、终端组织、角色、模型 Profile 和实际模型 ID 分开记录。
- 状态、计划和证据分别位于 automation/handoffs/、automation/plans/、automation/artifacts/。
- 不修改现有助手 handoffs/ 和 ACTIVE_TASK。

### 6.2 /plan

实现 Workbench CLI 入口，例如 wb plan：

1. 显式选择自动化流程。
2. 解析 Project Adapter 和目标仓库。
3. 冻结每个仓库的 main SHA、路径 allowlist 和项目规则。
4. 识别需求、领域、风险等级、角色、引擎、模型和终端组织。
5. 生成任务 DAG、依赖、输入/输出、角色作者和独立 Reviewer。
6. 明确每个步骤的允许操作、文件范围、人工门禁、预算、超时和验收标准。
7. 生成 plan.json、plan hash、state.json 和可读计划报告。
8. 创建任务只写 automation/，不修改业务源码、不启动 Agent 写入。

/plan 验收：

- 相同冻结输入可复现计划摘要；计划变更产生新 hash 和审计记录。
- 空仓库清单、SHA 不合法、非 main、路径越界、DAG 循环和 Reviewer 与作者重合均拒绝。
- 计划只写自动化状态目录，不污染助手 handoffs/。
- 计划可以被另一个终端读取和恢复。

### 6.3 /goal

实现 wb goal / wb resume / wb status 等真实 CLI 入口。不得把不存在的命令写进文档或报告为已完成。

Goal 必须执行冻结 Plan，而不是直接让模型自由发挥：

- 按 DAG 调度，先只读勘探，再按任务授权实施。
- 每个步骤检查权限、路径、Lease、沙箱、CLI、模型身份和预算。
- 单终端先串行实现；确认稳定后再支持多终端 Worker。
- 每个 Worker 使用独立 staging workspace，文件晋升经受控 Writer。
- 记录 attempt_id、worker_id、role、engine、requested/resolved model、effort、CLI version、session、exit code、耗时、输入输出证据 hash。
- 超时、模型不可用、沙箱失效、Lease 失效、状态 CAS 冲突或超预算时停止并可恢复。
- 默认最多 3 次修复尝试；相同错误签名连续复现时熔断。每次修复生成新 Diff 并重新 Review。
- 独立 Reviewer 只读，Reviewer 必须排除所有产物作者；模型身份不可验证时不能签署独立 Review。
- 修改后旧 Review 失效；只对最新 Diff 和最新 SHA 进行签署。

### 6.4 Runtime 状态机

当前代码已支持 PLANNED、APPROVED、EXECUTING、WAITING_REVIEW、BLOCKED、FAILED、COMPLETED 的部分迁移。实施时必须对照 Schema 和 store 的实际迁移表，补齐完整状态协议，不得仅修改文档。

目标语义：

- PLANNED：计划冻结。
- APPROVED：所需审批已记录。
- EXECUTING：当前有受控 Worker 执行。
- WAITING_REVIEW：实现阶段完成，等待独立 Review。
- Review REVISE：回到 EXECUTING，创建新 attempt 和 Diff。
- Review PASS：进入确定性验证与最终验收。
- 验收与交付门禁通过后才可 COMPLETED。
- BLOCKED / FAILED：保留原因、最近成功检查点、执行证据和恢复指引。

如需新增 WAITING_ACCEPTANCE、READY_TO_DELIVER 等状态，必须同步更新 Schema、迁移器、状态转换表、兼容测试和恢复逻辑；不得只改其中一处。

### 6.5 CLI 与终端能力

- 先实现 SINGLE_TERMINAL；单终端稳定后再启用 MULTI_TERMINAL。
- 支持 CODEX_ONLY、ANTIGRAVITY_ONLY、CODEX_ANTIGRAVITY，但每种模式必须以当前 CLI 探测结果为准。
- 不把客户端名称、Profile 名称或用户请求的模型名当作实际模型身份。
- Codex / AGY 只通过对应 Adapter 调用；不在业务 Skill 中硬编码 CLI 参数。
- Windows 上 AGY unattended 继续 BLOCKED，直到专门 Provider 和端到端测试通过。
- 多终端共享 task_id，但 Worker、Lease、scope、workspace、attempt 和审计记录独立。
- 多终端不重叠写入；多机共享执行需要事务型协调存储，普通网络盘文件锁不算分布式互斥。

### 阶段三退出门禁

- /plan 真实可运行且不修改业务源码。
- /goal 只有在阶段二安全门禁通过后才可启用。
- 至少完成一个低风险 L1 和一个受控 L2 的本地端到端任务。
- 覆盖 PASS、REVISE、BLOCKED、超时、模型不可用、Lease 失效、进程崩溃和恢复。
- 单终端闭环通过后才启用多终端。
- 任务状态、Diff、测试、Review、模型身份和交付证据可追溯。
- 未经授权的 Git push/merge、CI/CD、部署、生产写入、真实交易始终阻断。
- 未参与实现的 Reviewer 对最新 main Diff 签署。

---

## 七、阶段四：AI 金融投资自动化研发助手

### 目标

将通用 Runtime 作为执行内核，独立接入 Finance Automation Adapter。复用既有金融领域知识和质量门禁，不复制金融业务规则，也不改变现有交互式 AI 金融投资研发助手。

### 7.1 接入边界

- 领域入口：verticals/finance/automation-adapter.yaml。
- 领域事实：verticals/finance/DOMAIN.md。
- 领域 Skills：verticals/finance/skills/ 下现有 12 个专业 Skills。
- 参考知识、模板和脚本：复用 verticals/finance/references/、templates/、scripts/。
- 当前 Finance Adapter 为 planning_enabled=true、execution_enabled=false；在阶段二、三门禁通过前不得修改为执行开启。
- Finance 项目仓库必须由目标项目的可信 Project Adapter 解析；不在领域包里硬编码仓库路径或 SHA。
- 每个仓库单独冻结 main SHA 和路径 allowlist；空仓库清单、缺失 SHA、路径未知或基线漂移均 BLOCKED。
- Finance 自动化状态使用 automation/handoffs/，不得复用现有助手 handoffs/。

### 7.2 Finance 专项硬门禁

必须保留并落实以下质量门禁：

- 市场数据来源、时点、覆盖范围和 lineage 可追溯。
- Point-in-time correctness，禁止未来数据泄漏。
- 缺失、过期、冲突或质量异常数据必须 fail closed。
- 前端不得直接访问 MCP。
- 账户、交易账本和风险由 Backend 权威管理。
- MCP 不承担账户账本和订单执行。
- 金额精度、幂等、事务、对账和审计必须有确定性测试。
- 策略规则、指标参数、交易事件和证据按冻结规则记录。
- 策略、账户账本、MCP 读写边界均需独立 Review。
- 交易规则和风险参数变更必须有真实业务负责人确认。

### 7.3 Finance 人工门禁

以下操作保持 HUMAN_ONLY / 必须人工确认：

- 策略规则或指标阈值变更。
- 账户、资金和权限边界变更。
- 风控放行逻辑变更。
- 历史行情或交易数据重写。
- 生产 DDL、生产数据写入。
- 真实交易、券商下单。
- 部署、发布和生产配置变更。

通用代码写入能力开放不代表以上领域操作自动开放。Finance Adapter 的 execution_enabled 即使未来开启，也只能授权明确的源码路径和允许动作，不得扩张到真实交易或生产系统。

### 7.4 Finance 验收场景

1. 只读解析真实 Finance Project Adapter，列出仓库、main SHA、模块、路径白名单和缺失事实。
2. 生成多仓 Finance plan，验证仓库依赖、跨仓契约、任务 DAG 和领域 Skills 选择。
3. 模拟某一仓 SHA 漂移，必须阻断整个相关计划或要求重新冻结。
4. 模拟数据时点缺失、过期、冲突和未来数据，相关门禁必须失败关闭。
5. 模拟策略参数、账户边界、生产 DDL、真实交易操作，必须触发人工门禁或硬拒绝。
6. 先做 plan-only 验收；后续源码实施只允许在通用 Runtime 和安全门禁签署通过后按用户授权逐步开放。
7. Finance Review 必须由未参与实现的金融领域 Reviewer 完成。

### 阶段四退出门禁

- Finance 多仓 Project Adapter 来源可信、仓库清单非空、SHA 和路径均冻结。
- Finance plan-only 端到端通过。
- 所有 Finance 质量门禁和人工门禁有可执行测试与证据。
- 通用 Runtime 的安全执行链已经正式签署。
- 不自动交易、不写账户资金、不执行生产 DDL、不部署、不触发 CI/CD。
- 现有交互式 Finance 助手完全兼容，状态目录不互相覆盖。

---

## 八、每阶段统一交付物与 Review 规则

每阶段必须提交：

1. 代码 Diff 和受影响文件清单。
2. 当前 main SHA、每个目标仓库 SHA、关键文件 SHA。
3. Findings 清单：ID、严重度、状态、证据、修复提交、复核结果。
4. 测试清单：命令、环境、退出码、通过/失败/跳过数量。
5. 安全证据：沙箱 canary、Lease fencing、进程树、权限、模型身份和内容扫描。
6. 阶段实施报告和下一阶段交接摘要。
7. 最新 commit SHA 和 main 状态。

Review 规则：

- Codex Desktop 是实施者，不得自我签署独立 Review。
- Reviewer 必须未参与对应实现和修订稿编写。
- Review 必须基于最新 main SHA 和实际 Diff，不得审查旧 SHA。
- Reviewer 需要核验作者集合、实际模型 ID、effort、身份来源；无法验证时记录 UNKNOWN。
- 任意源码修改后，旧 Review 对应的 Diff SHA 失效，必须重新 Review。
- P0/P1 未关闭不得标记阶段通过。
- 测试未执行不得标记 PASS；模拟测试不能替代 OS/CLI 真实集成测试。

## 九、Codex Desktop 执行节奏

严格按以下节奏执行，不得跳阶段：

1. 基线核验：同步 main、检查工作区、记录 SHA、读取本文和全部关联文档。
2. 阶段一：复核 R01–R07，运行现有测试，冻结整改方案；等待独立 Reviewer 对复审结论确认。
3. 阶段二：先完成 R01 强制 fencing，再完成 R02 唯一 Secure Executor，接入 OS Sandbox Provider、进程/Lease 联动、身份和内容扫描；完成故障注入和真实平台 canary。
4. 阶段二复审：由独立 Reviewer 对 R01/R02 和沙箱证据签署。未签署则停留 BLOCKED，不进入可执行 Runtime。
5. 阶段三：建设通用 Project Adapter、/plan、Secure /goal、状态机、单终端闭环；通过后再推进多终端。
6. 阶段四：接入 Finance Adapter，先 plan-only 多仓验证，再根据用户明确授权开放限定源码操作。
7. 每阶段完成后更新实施文档、Review 报告、状态和下一步动作；按仓库约定提交 main。不得创建新分支，不执行 CI/CD。

### 停止条件

遇到以下任一情况立即停止当前执行并记录 BLOCKED：

- main 基线漂移且无法解释，或工作区存在未授权改动。
- Project Adapter、仓库 SHA、路径 allowlist 或权限来源不可信。
- Lease token 过期、变化、无法续租或进程身份未知。
- OS Sandbox Provider 缺失、证明失效、canary 未通过。
- CLI、账户资格、模型身份或模型实际解析结果 UNKNOWN。
- 出现越权写入、网络访问、凭证泄露或内容扫描失败。
- 进程树无法可靠终止。
- Review 作者与 Reviewer 重合，或 Review SHA 与最新 Diff 不一致。
- 测试失败、证据不完整、状态 CAS 冲突或恢复结果不确定。
- 任务要求触及生产写入、真实交易、账户资金、生产 DDL、CI/CD 或部署。

停止后不得自动扩大权限、切换到危险参数、换模型绕过门禁或继续写入。

---

## 十、交给 Codex Desktop 的直接执行指令

你是本任务的研发实施者。请以本文件为执行交接规范，直接读取当前仓库源码和关联文档，不要只根据文档推断实现。

执行要求：

1. 首先同步远端 main，记录实际 HEAD、工作区状态和关键文件 SHA；确认当前 main 包含基线快照 bd63040250352dcb3a6f1abac8c17788830d60c3。若 main 已前进，先分析新增提交和差异，再基于最新 main 继续。
2. 先完成阶段一复审与测试，不得跳到 Runtime 或 Finance 功能开发。
3. 严格按阶段二、阶段三、阶段四推进。每阶段先列出实施计划、受影响文件、风险和验收测试，再修改代码。
4. 先修 R01/R02。特别注意：不能仅在文件写入前调用 assert_current；必须让所有权威工作区写入经过受控 Writer，且旧 fencing token 无法提交任何文件变更。
5. 不得把 Windows Job Object、POSIX 进程组、CLI sandbox 参数或进程内 HMAC 当作真实 OS 沙箱。必须做实际 canary，未验证平台保持 BLOCKED。
6. 不得让任意依赖注入的 mock Provider 作为生产 VERIFIED 证明。实现可信 Runtime Factory 和唯一 Secure Executor 执行路径。
7. 阶段二通过前，保持 Finance execution_enabled=false，保持 Runtime plan-only，不启动 Agent 无人值守源码写入。
8. 先实现 SINGLE_TERMINAL 和 /plan；/goal 仅在安全底座签署通过后开放。多终端在单终端闭环通过后再实施。
9. Finance 多仓清单、路径、main SHA 必须来自真实 Project Adapter；不得猜测或硬编码。
10. 执行本地单元/集成测试并保存真实结果；不触发 CI/CD，不部署，不执行生产操作。
11. 保持 main-only，不创建分支；完成每阶段验收和独立 Review 后，按已授权范围提交 main。不得 force push 或擅自扩大 Git 权限。
12. 最终输出阶段状态、Findings 关闭情况、测试证据、平台覆盖、未完成事项、最新 SHA 和下一步交接摘要。任何未实测项目必须标记 UNKNOWN / BLOCKED。

第一轮只从阶段一开始。不要在同一轮跳过 P0 Review 和安全设计冻结，直接实现 /goal 或 Finance 自动执行。
