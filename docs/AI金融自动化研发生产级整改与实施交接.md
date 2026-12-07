# AI金融自动化研发生产级整改与实施交接

> 编制日期：2026-12-06  
> 目标仓库：`lksharing0208/ai-software-workbench`  
> 执行终端：Antigravity（AGY）  
> 请求实施模型：Neon；建议思考等级 Extra High（以终端实际支持值为准）  
> 建议独立任务 ID：`TASK-20261206-AUTO-RD-PRODUCTION`（仅建议，尚未创建）  
> 当前总状态：PARTIAL / BLOCKED；正式生产执行未开放。

## 1. 交付目标与不可变约束

在现有统一工作台基础上完成 AI 金融自动化研发助手的生产级研发执行闭环：安全隔离、可信宿主执行、计划冻结与 DAG、实际 Codex/AGY 调度、金融多仓试点、独立 Review 和人工授权交付 main。不得重新搭建与现有 Runtime 重复的框架，不以提示词、模拟执行或关闭所有入口代替功能实现。

**保留两个独立产品。** Track A（AI金融投资研发助手）继续正常使用 `ai-rd-workflow`、`handoffs/` 及原接力规范；Track B（AI金融自动化研发）仅经显式选择进入自动化 Runtime，使用 `automation/` 状态根。共享 Skills、领域知识、真实项目 Adapter 及确定性工具；不共享活动指针、计划、租约记录、Review 历史和授权。共享业务仓的实际写入必须受兼容的跨轨仲裁控制，不能把状态隔离当作并发写入许可。

- 只允许 main 作为正式目标分支；隔离开发使用 detached worktree，不创建新分支、不强推、不 reset/clean 用户工作区、不自动 push/merge。
- 不执行 CI/CD、部署、生产 DDL/数据写入、真实交易、券商下单、资金操作。Specs 默认只读；策略、阈值和账户边界变更须人工裁定。
- 不修改原 Track A 的任务、活动指针、插件默认入口和业务语义。共享工具确需修复时，保留兼容性并分别验证两轨；不能强制迁移已有任务。
- 实施者不可签署自身产物的独立 PASS。每个阶段先验收再进入下一阶段；P0/P1 未关闭不正式签署。缺主机能力、审批或真实身份时保持 BLOCKED。
- 交付授权：本文件授权范围为待用户交接的实施任务建议，非新增账号/生产权限。前序要求正式交付 main，但仓库规范要求 push 单独明确授权；若交接时用户明确授权本任务 push main，仍需通过所有门禁及远端 SHA CAS，否则只交付候审产物。

## 2. 真实项目基线

### 2.1 工作台 main 与累计候审必须分开

| 对象 | 完整 SHA | 含义 |
|---|---|---|
| 当前远端 main | `46a3321c580b8e58bc5717b6fad385107bf9e79f` | 2026-12-06 本轮重新读取确认 |
| 累计候审提交 | `33f500f7daa34e483363740f477262f77e218a14` | 尚未进入 main；包含此前双轨隔离、Runtime 防护与文件晋升整改 |
| 候审树 | `a56ae859f9cc054dc052a0f0728c3ab7124e848c` | 候审提交对应 Git tree |
| 上轮候审 | `fc858374455e43abf66d2e22b15a44cd8a9fd649` | 已被累计候审内容覆盖，不应再重复 cherry-pick |

候审提交的唯一父提交为当前 main。此前 `46f9f017...`、`fc858374...` 等候审不是需要逐个叠加的线性提交链；以最新累计候审的真实 Diff 为准。进入本地实施前重新读取远端 main；如发生漂移，暂停并评估冲突，不盲目覆盖。

- [当前 main 固定提交](https://github.com/lksharing0208/ai-software-workbench/commit/46a3321c580b8e58bc5717b6fad385107bf9e79f)
- [累计候审固定提交](https://github.com/lksharing0208/ai-software-workbench/commit/33f500f7daa34e483363740f477262f77e218a14)
- [累计候审实施计划](https://github.com/lksharing0208/ai-software-workbench/blob/33f500f7daa34e483363740f477262f77e218a14/docs/多引擎多终端自动化研发实施计划.md)

### 2.2 金融五仓远端基线

本轮通过 GitHub 重新核验下列远端 main；并不证明本地 HEAD、dirty、依赖或运行环境已核验。

| 仓库（均为 lksharing0208 下） | 完整 main SHA | 角色 |
|---|---|---|
| ai-financial-investment-assistant | `4770a7d159fbb431884daf7eaf138059f2080cdb` | 编排仓、项目 Adapter、原助手与接力 |
| ai-finance-backend | `bb41681da1fca7c97ecf0a7e47e1d485f61a1f0a` | 账户、账本、风控、API |
| ai-finance-front | `6223a45e166b2407308d309fb94920da1133ae01` | 前端 |
| mcp-server-finance-data | `141feaf9691bd9dc9dcca9cca8b678aa75731178` | 行情、指标、策略证据 |
| ai-finance-assistant | `5d5db22deb36d55d5ad5ae7d95afacc626c76e3c` | Specs |

真实仓名以本轮 Adapter 和仓库 URL 为准，不将历史目录名 `ai-finance-frontend` 作为仓库名，不将 `mcp-finance-data` 与 `mcp-server-finance-data` 混同。

原 Track A 活动任务：`TASK-20261201-BACKTEST-TRADING-DESIGN`，`WAITING_APPROVAL` / `waiting_independent_review`，记录中的 writer_lease 为 free。此前冻结记录与当前远端多仓存在漂移。free 不意味着 Track B 获得写入权限；不得接管、关闭、重建或清空该任务。试点使用独立任务，存在活动任务冲突时先只读。

### 2.3 必须先读的权威材料

以下路径均相对工作台根；候审路径优先以固定 SHA 读回，main 对照读取。以真实代码、用户裁定和实际测试优先于过时文档状态。

| 材料 | 用途 |
|---|---|
| `AGENTS.md` | 双轨边界、模型独立性、交付约束 |
| `docs/Codex-AGY 双终端全流程自动化研发演进方案.md` | 总体架构、安全与执行设计 |
| `docs/多引擎多终端自动化研发实施计划.md` | 统一实施计划、候审记录、出口条件 |
| `docs/多引擎多终端自动化研发执行架构方案.md` | Runtime 与引擎拓扑 |
| `docs/多模型路由与成本控制规范.md` | 模型路由、成本、思考档 |
| `docs/双轨研发流程与垂直领域自动化扩展规范.md` | 交互式与自动化隔离 |
| `docs/自动化执行安全底座实施与验收.md`、`docs/通用 Runtime 计划编排实施与验收.md` | 已有实现和验收契约 |
| `docs/reviews/自动化研发流程阶段一独立静态复审报告.md`、`docs/reviews/Codex-AGY 双终端全流程自动化研发演进方案独立Review.md` | F/R Findings、历史证据及设计修订 |
| `runtime/README.md`、`runtime/auto/README.md` | 双实现轨道与旧入口限制 |
| `verticals/finance/automation-adapter.yaml`、`verticals/finance/DOMAIN.md`、`verticals/finance/skills/` | Finance 领域门禁、能力复用 |
| `clients/chatgpt/ai-finance-investment-automation-rd/` | 当前自动化 Skills 插件源 |
| 金融编排仓 `AGENTS.md`、`auto-track.config.json`、`ai-agent/dev-skills/project-adapters/ai-finance-investment-assistant/` | 实际项目契约、旧配置迁移依据 |

## 3. 当前基线问题清单（统一整改台账）

本表 ID 为本次交接管理编号；保留历史 R/F 编号映射，不覆盖历史 Review。候审已有代码仍须重新检查、测试；标注“待复核”的风险不得直接认定为已经发生的生产故障。

| ID | 级别 | 当前事实 / 待复核风险 | 源码证据 | 实施要求 |
|---|---|---|---|---|
| P01 | P0 | main 的旧 Track B 在 `/plan`、`/goal`、`/refine` 可提前调模型、写 handoffs、创建 auto 分支；候审只关闭入口 | `runtime/auto/runner.py`、`workspace.py`、`state.py` | R09：迁移正式入口；旧路径所有副作用在门禁前为零；不可把关停当作完成 |
| P02 | P0 | 状态根隔离在候审已有固定路径与链接检查，但仍依赖可信宿主目录，不能替代 OS 隔离；路径竞态、状态文件身份及锁文件替换须复核 | `runtime/state/paths.py`、`store.py`、`lease.py` | 严格独立根、真实目录句柄、禁止链接/别名/重解析及错误状态根；双轨回归 |
| P03 | P0 | 同状态根跨任务保守串行已在候审实现，跨轨、跨项目、跨主机的仓库写入仲裁未实现 | `LeaseManager._assert_no_other_writer`；Track A 接力协议 | R01：共享仓库权威仲裁；未参与协议的活动/未知人工写入阻断 Track B；不强制迁移 Track A |
| P04 | P0 | `assert_current` 仅瞬时检查；候审 `promote_candidate` 只覆盖 POSIX 私有候选单文件；尚未绑定任务冻结 plan、repo、审批及全链路真实 Lease | `lease.py`、`promotion.py` | R01：逐文件最终授权点、真实 Lease、仓库 ID、scope、plan/hash 与目标摘要绑定；独占宿主目标；旧 token 拒绝 |
| P05 | P0 | 候选晋升缺少持久化事务清单、崩溃对账、多仓部分失败与回滚策略；rename 后 fsync 失败不可盲目重试 | `promotion.py` | 每文件 intent/result、before/after SHA、fsync、恢复分类；不把多文件替换宣称原子事务 |
| P06 | P0 | main 的 Orchestrator 可接受注入的 Provider/Executor；候审 `execute_goal` 无条件 BLOCKED，没有生产可用替代执行器 | `runtime/orchestrator.py` | R02：可信宿主 Factory + SecureExecutor；统一 Policy/Approval/Identity/Sandbox/Lease/Supervisor/Scanner/Writer；禁任意 DI 绕过 |
| P07 | P0 | 默认 Sandbox Probe 为 UNKNOWN；进程内 HMAC、CLI 参数、临时目录不是 OS 强制隔离 | `runtime/security/sandbox.py`、`runtime/os_adapter.py` | F03/R04/R05：实现并实测同一受限执行环境的文件、敏感 canary、网络及进程隔离；未知平台关闭 |
| P08 | P0 | 进程监管尚未与 lease watchdog、跨进程失租和完整后代终止闭环 | `runtime/os_adapter.py`、`runtime/cli/` | R04：续租失败终止、退出/超时/脱离进程组测试；Windows Job Object 等只负责进程，不证明文件隔离 |
| P09 | P0 | 审批与真实模型、账号身份 Provider 未注册；旧 Track B 证据接口 R10 未闭环，不能接受模型自报或普通参数伪造 | `runtime/auto/handoff.py`、`runner.py`、`scripts/build_handoff.py`、`automation-adapter.yaml` | 签署可信审批、绑定 plan/adapter/SHA/scope/expiry/操作者；实际模型身份来源可验证；无证据保持 UNKNOWN |
| P10 | P0 | 测试/构建同样可能执行不可信用户代码；旧 local-isolated、readonly_deps 软链、agy_worktree_edit 不能作为沙箱证据 | `runtime/auto/workspace.py`、`auto-track.config.json` | 所有可执行步骤走同一可信 OS 执行链，禁回退；真实凭证不传 Worker；处理模型推理网络与任务禁网的边界 |
| P11 | P1 | `RuntimeCommands` 仅宿主 API，`wb` CLI 与 refine 未实现；候审 goal 无实际执行 | `runtime/commands.py`、`plan.py`、`orchestrator.py` | 可信 Adapter 解析、CLI、计划冻结、DAG 调度、resume/refine、CAS、异常与恢复 |
| P12 | P1 | Runtime 实际枚举（HYBRID/GPT/GEMINI、SINGLE/MULTI、WEB/CLIENT/MIXED）与设计中的流程模式/引擎拓扑/终端布局命名不完全一致 | `runtime/plan.py:PlanValidator.validate`、模型路由规范、插件 Skills | 明确兼容映射与迁移契约，分别表达引擎、终端数量、终端类型；不隐式变更历史计划 |
| P13 | P1 | 旧 12 项成功路径测试被显式 skip；当前完整仓库回归、可信身份 Review、真实 CLI 均未运行 | `runtime/auto/tests/test_track.py`、`tests/` | R05/R06/R10：恢复等价业务能力覆盖，记录每项替代测试；全量测试与真实平台证据，不将 skip 计为通过 |
| P14 | P1 | 无真实三种引擎拓扑及单双终端调度、独立 Review 路由、预算熔断验收 | `runtime/cli/`、`runtime/roles.yaml`、路由文档 | 实际 CLI 发现、角色路由、模型/effort 记录、任务调度、有限修复及独立复审 |
| P15 | P1 | Finance Adapter 仍 planning_only，execution_enabled=false，4 类 Provider 未注册；真实多仓试点未执行 | `runtime/adapters/finance.py`、`verticals/finance/automation-adapter.yaml` | 安全门禁后逐步开放已验证目标；多仓契约/质量/人工门禁、Specs 只读、原助手无回归 |
| P16 | P1 | 最新累计候审未进入 main，未获独立 Reviewer 正式签署；文档含历史状态与重复章节 | 远端 SHA、实施计划第十八至二十节 | 复核全部 Diff，收敛当前状态与历史证据索引、更新插件源码，真实签署后 CAS 交付 |

补充静态复核重点：当前候选目录只有 task_id 层级，多仓同名文件需明确 repo 隔离；`promote_candidate` 接收 manager/grant 对象、replacement bytes 和 expected digest，不能当作对不可信 Worker 开放的 RPC；应由可信宿主从冻结 manifest 读取并验证这些参数。检查状态读写与租约是否使用同一锁协议，校验任务状态、权限撤销、状态 root/plan root 与仓库标识。不得用扩大文件白名单解决失败。

## 4. 目标架构

```mermaid
flowchart TD
  A[Track A 交互式研发助手] --> S[共享 Skills / DOMAIN / Project Adapter]
  B[Track B 自动化研发助手] --> S
  A --> H[handoffs 独立状态]
  B --> P[Runtime plan / goal / status / resume / refine]
  P --> Z[automation 独立计划与状态]
  P --> F[可信 Runtime Factory]
  F --> G[冻结基线 / Policy / Approval / Identity]
  G --> L[跨轨仓库仲裁 / Writer Lease]
  H -.只读冲突检查或兼容仲裁.-> L
  L --> O[真实 OS Sandbox / Process Supervisor]
  O --> W[隔离 Worker staging / Codex / AGY]
  W --> C[内容扫描 / 全量 Diff / 受控单文件晋升]
  C --> T[私有候选树 / 确定性测试 / 恢复日志]
  T --> R[独立 Review / 有限修复 / 重新验证]
  R --> D[人工验收与授权交付 main]
```

推荐状态目录（目标设计，使用前对照实际 Schema，不直接迁移历史）：

```text
handoffs/                         # Track A 原样保留
automation/
  handoffs/<TASK_ID>/state.json     # revision / CAS / task status
  plans/<TASK_ID>/plan.json        # immutable frozen plan
  artifacts/<TASK_ID>/
    candidate/<repo-id>/          # 宿主私有候选，禁止 Worker 直接写
    staging/<repo-id>/<attempt>/  # 独立隔离 Worker 工作区（实际位置按 OS 方案）
    evidence/                     # 结构化证据、摘要、测试、审计
    reviews/                      # 绑定实际 diff 与作者集合
    journals/                     # 晋升事务与恢复记录
```

真实生产宿主的状态/锁/审计目录权限须由宿主控制，不允许通过仓库内任意用户可写目录伪造信任根。共享仓库仲裁索引须在所有相关写者能遵守的权威宿主层；Git common-dir 标识可识别本机多个 worktree，但不等于跨主机远端仓库唯一标识，必须额外绑定可信 remote/repo ID 与远端并发交付策略。不能证明跨主机协调时限定单宿主执行并在交付时 CAS。

## 5. 分阶段实施计划

每一阶段输出实际 Diff、测试/验收记录、独立 Review、未关闭问题和唯一 next_action。可并行只读设计，但禁止跳过阶段退出门禁开放写入。实施具体类名/文件名可按现有项目风格调整；以下新增组件名称为设计建议，并非已存在的类。

### 阶段一：接管累计候审与双轨兼容整改（P01/P02/P13/P16）

1. 核验本地路径、origin、main、HEAD、工作区、其他 worktree、活动任务和授权；在只读勘探阶段获取候审对象。候审与 main 的父子关系必须核验；不可将候审误当 main，也不要重复应用各候审。
2. 在独立 detached worktree 检出累计候审（如对象可获取），记录完整 Diff 和 SHA-256。主工作区存在修改时不清理、不覆盖；若候审对象不可获取，停止并请求可信补丁，不凭摘要重建。
3. 基于候审执行全量测试，定位真实失败。复核 `runtime/auto/runner.py` 的所有公共入口及低层调用路径、`.codex/prompts/`、`runtime/auto/skills/auto-rd/`。保留 legacy 代码的审计价值，但不得继续作为可调用写入通道。
4. Track A 默认行为、`handoffs/ACTIVE_TASK.json`、状态 schema、身份/证据、技能路由及用户接力不得变化；用隔离 fixture 验证两个轨道同 task_id 不冲突。修复共享缺陷必须同时做回归。
5. 将旧 Runner 能力逐项迁移到独立 Runtime；列出 12 个暂停用例与新覆盖映射，旧特性分支行为退役的测试可换为 main-only/detached 行为，不可无理由删除。

**退出门禁**：旧入口无模型调用、无写状态、无锁副作用、无新分支；Track A 原任务不变；完整静态/单元测试报告；独立设计/安全复核；确认下一阶段实现范围。此阶段允许旧生产入口继续 BLOCKED，不能以此宣称最终交付。

### 阶段二：可信执行安全底座（P03–P10）

#### 2A. 跨轨仓库仲裁、租约与晋升

- 复用 `runtime/state/lease.py`、`promotion.py`、`paths.py`；必要时新增 repository arbitration、fenced writer、promotion journal 模块。设计 host-owned 共享仓库锁，以实际 repo ID + 本地 Git common-dir 标识、计划 scope 与任务标识为权威输入。
- Track A 已有任务状态和租约协议不变：如无法确认共同锁协议、其他 worktree、人工编辑或远端漂移，Track B 拒绝写入。第一期可保守单写者串行；不得以“不同任务”放行同仓双写。
- Worker 只写隔离 staging；宿主候选树不暴露给 Worker，按 repo-id 分区。可信宿主读取全量 staged/unstaged/untracked 变更，验证冻结文件范围、类型、大小、内容、before/after SHA；拒绝 .git、链接、子模块变更、未声明二进制等不支持类型。
- 在与续租、撤销、换租相同的锁临界区，逐文件最后检查 lease_id/token/expiry、owner/worker identity、workspace/repo、scope、plan hash、审批、任务状态、目标摘要；授权线性化点位于原子替换前。旧 token、仅过期无新租约、已撤销、状态 CAS 冲突全部拒绝。慢扫描/准备移到最终授权点之前。
- 持久化 intent（预期 before/after SHA、文件操作、task/repo/attempt、token、时间），执行原子文件替换/删除，fsync，记录 result。崩溃恢复根据实际摘要判定未执行/已执行/冲突；未决事务阻断后续晋升，禁止盲重试。多仓部分成功不等于全量成功。
- 执行期间 lease watchdog 与 ProcessSupervisor 联动；失租立即停止后续晋升，终止真实进程树，验证终止后释放。不能确认已死亡则保留阻断和人工对账。

#### 2B. OS 沙箱、进程控制与网络/凭证边界

- 读取当前实际平台、版本和本地 CLI 支持；从可信宿主装配平台适配器，禁止用户配置任意执行器模块或伪造能力证书。可评估 Linux namespace/bwrap、受控容器或其他系统原语，macOS/Windows 选择实际支持的机制；不预设某技术已安装或有效。先做无敏感 canary。
- 同一实际执行环境证明：允许 staging 写入；禁止候选/原仓/.git/控制状态及外部目录写入；禁止读取虚拟敏感 canary；禁止未经授权的网络与服务调用；进程后代受控。测试、构建、模型工具、钩子都走强制边界，不能使用普通临时目录、CLI sandbox flag 或 HMAC 作为充分证据。
- 云模型推理必须联网时，将可信模型调用通道与不可信工具/测试执行环境隔离，凭证保留于宿主或受信任服务；Worker 无通用网络或宿主凭证。若当前 CLI 无法证明此边界，在该平台/引擎保持 BLOCKED，不擅自启用网络或弱化策略。
- 校验实际 CLI 版本、账户资格、参数能力、模型解析、effort；拒绝危险跳过权限参数、沙箱回退、软拒绝、未知进程归属。CLI help 仅证明参数声明，不证明真实权限。
- 真实验证超时、父进程崩溃、子进程脱离组、心跳失败、停止后无残留。Windows 上 AGY 当前明确 BLOCKED，未取得证据不得解封；macOS/Linux 也须逐平台验证。

#### 2C. 唯一可信 Secure Executor

生产 Factory 绑定真实 Adapter、冻结 plan、审批、身份、Policy、仓库仲裁、Sandbox、Lease、CLI/ProcessSupervisor、扫描、FencedWriter 和审计；不接受任意自报 VERIFIED 的 Provider 作为信任根。测试注入仅限单测装配，不得通过配置进入生产路径。每一个可执行操作在启动前检查硬禁止项与允许范围；写入及提交前再检查。

执行资格：显式 opt-in → 状态和 plan SHA → 可信仓库/Adapter 和当前 SHA → 任务风险/操作/路径 → 可信审批及有效期 → 实际 CLI/账号/模型身份 → 同环境 Sandbox → 仲裁与 lease → 受控执行 → 全量 Diff/扫描/晋升 → 测试 → WAITING_REVIEW。成功执行只代表等待 Review，不代表交付完成。任何证明过期、漂移、UNKNOWN、缺失或不一致均 BLOCKED。

审批与证据绑定 task_id、run_id/attempt_id、冻结 plan hash、adapter digest、目标 repo/SHA、操作/路径/风险、有效期、审批人及可信来源；模型的 requested ID 不能代替实际 resolved ID。扫描 prompt、stdout/stderr、Diff、测试日志、Review、URL；敏感值禁止落盘/回传，仅记录类型、位置和必要的不可逆摘要。

**退出门禁**：R01/R02/R04 与 F03 实质关闭于已验证的平台/引擎；真实 lease 集成和跨轨冲突测试通过；实际 OS canary/进程树证明通过；所有负例均不启动或不晋升；完整单测通过、独立安全 Review 签署。未验证平台仍 BLOCKED；未完成的共性 P0 不得以平台限制掩盖。

### 阶段三：通用 Runtime、CLI 与 DAG（P11/P12/P13）

- 复用 `runtime/plan.py`、`state/store.py`、`commands.py`、`orchestrator.py`、`adapters/project.py`，落地可信 ProjectContextProvider、命令入口及统一 Schema。命令实现位置按实际 packaging 选型，保持 `python -m ...` 或经验证的 `wb` 安装入口；不能假设存在 `wb` 可执行文件。
- `plan` 只读勘探并创建独立自动化计划/状态，不运行未经授权的模型或用户代码；冻结全部依赖仓库 SHA、Adapter、精确路径、DAG、角色、模型请求、预算、测试、风险、人类门禁、审批矩阵。计划摘要由真实工具计算，禁止可变对象重算 created_at 破坏冻结语义；实际远端/本地 dirty 不能假设。
- `goal` 只接受冻结 plan/task ID，执行已通过阶段二的 Secure Executor；不能自然语言直接绕过计划冻结。DAG 调度使用确定性拓扑顺序，明确跨仓依赖、同仓单写者、无冲突只读并发；真实失败停止依赖节点。限制超时、token/调用成本、修复次数和同错熔断（以项目更严规范为准）。
- `status` 只读，输出状态、revision、SHA、阻断原因；`resume` 核验基线、plan hash、租约/事务与最新证据，禁止自动接管未知任务；`refine` 生成新冻结计划/修订记录，不覆盖历史，重新审批并使受影响旧 Review 失效。
- 对齐当前 `ExecutionPlan` 枚举与正式模型路由规范：流程 HYBRID/GPT_FULL/GEMINI_FULL、执行引擎拓扑 CODEX_ANTIGRAVITY/CODEX_ONLY/ANTIGRAVITY_ONLY、单/多终端及 web/client/mixed。保留历史可读或显式迁移，不能把当前 `SINGLE/MULTI` 当引擎拓扑。
- 状态迁移由权威 CAS 控制：PLANNED → APPROVED → EXECUTING → WAITING_REVIEW → COMPLETED；失败走 BLOCKED/FAILED，恢复需核验。Review 与测试必须绑定当前产物 hash，不能自签或旧证据重用。

建议命令契约（目标接口，开发后以实际 `--help` 验证）：

```text
wb plan --project <trusted-project-id> --spec <scoped-plan-input>
wb status --project <trusted-project-id> --task-id <id>
wb goal --project <trusted-project-id> --task-id <id> --approval-ref <trusted-ref>
wb resume --project <trusted-project-id> --task-id <id>
wb refine --project <trusted-project-id> --task-id <id> --feedback <input>
```

**退出门禁**：CLI 真正可调用；plan/goal/status/resume/refine 的合法与失败路径有回归；DAG、漂移、审批失效、并发、恢复、Review 失效与证据契约通过；旧 12 个跳过成功路径全部有等价新测试；独立 Review 通过。

### 阶段四：真实 Codex/Antigravity 调度与平台验证（P14）

1. 使用实际客户端发现模型/CLI 参数和权限；记录真实模型 ID、实际/请求 effort、engine、terminal、run_id、账号能力来源、OS、命令退出码、隔离证据。不用历史 UI 名称推断 CLI slug。
2. 从一个已验证平台和低风险 fixture 起步，先单引擎单终端，再双引擎、再多终端；每种布局实测角色调用、隔离、故障、证据和恢复。支持范围以实测矩阵声明，不支持的组合保持 BLOCKED。
3. 覆盖 CODEX_ONLY、ANTIGRAVITY_ONLY、CODEX_ANTIGRAVITY；同引擎全链路模式的 Reviewer 依项目规则必须为同引擎不同且未参与产物的实际模型；HYBRID 以冻结角色分配为准。无合格 Reviewer 就暂停。
4. 验证错误重试上限、同错熔断、盲审独立性、成本/高成本调用占比及超时，保留旧治理语义的可执行覆盖，不把模型自评当计量证据。

**退出门禁**：至少明确所支持平台与引擎组合的真实执行证据；生产开放范围仅限通过者。若目标要求三平台和全部拓扑均可用，任一未通过则不得宣称全平台完成；完整项目目标仍未全部验收。独立复核通过。

### 阶段五：Finance 多仓试点与正式交付（P15/P16）

- 使用真实金融 Project Adapter 解析五仓及目录，不直接信任旧 `auto-track.config.json` 的 local-isolated/agy_worktree_edit/readonly_deps。核对 `verticals/finance/automation-adapter.yaml` 与 Python Finance Adapter 的门禁命名、动作、Schema 和实际实现，确保无配置漂移。
- 先独立 task_id 的 plan-only 试点，不碰现有回测任务；冻结 MCP → Backend → Front 契约、Specs 只读引用与真实仓库 SHA。再在阶段二至四已验收且明确授权的范围内选择低风险 fixture/独立小任务，使用隔离数据验证多仓计划、DAG、测试与证据；任何共享活动任务冲突保持只读或 BLOCKED。
- 专项检查：交易日/时区/as-of/来源/复权/单位/数据质量；PIT/未来函数/幸存者偏差；策略规则、参数与失效证据；费用滑点与成交假设；账户隔离、资金精度、幂等、事务、对账与风控；Front 不直连 MCP；Backend 为账户/账本/风控权威，MCP 不承担订单/账本。缺失、过期、冲突 fail-closed。不得执行真实交易和生产操作。
- 人工裁定与独立金融 Review 按任务适用性执行，不能冒充交易员、量化或风控签署；跨仓部分失败不报整体成功。
- 安全执行链、独立 Review、业务验收和实际授权齐备后，仅在已验证的目标平台/能力范围开启 Finance execution。更新 YAML、Python 默认装配、文档与插件源同步；不得仅翻转 execution_enabled。已安装私有插件实际更新属于独立交付动作，若无权限提供包和更新说明，不宣称已更新。
- 收敛实施计划重复/过时段落为当前基线、Findings、验收矩阵与历史固定提交索引；保留独立 Review 和证据记录。原交互式助手文件非必要不改。

**退出门禁**：Finance plan-only 与授权范围内真实执行验收通过；原助手全量兼容；P0/P1 关闭；所有声明支持范围具备真实证据；独立 Reviewer 签署；用户明确批准提交/推送范围；按远端 SHA 防漂移策略正式交付 main。未获授权或任一关键门禁不满足，保留候审与明确下一棒，不生成虚假完成状态。

## 6. 测试与验收执行清单

### 6.1 已有证据（历史记录，本轮未复跑）

| 证据 | 历史记录 | 不能推出的结论 |
|---|---|---|
| 路径辅助函数专项 | 7 项通过；候审文档记录 0.010s | 非全仓、非沙箱、非跨轨并发 |
| 私有候选晋升专项 | 11 项通过；候审文档记录 0.027s | 真实文件 I/O，授权/lease 模块使用测试替身，不证明真实 lease 集成 |
| 旧成功路径 | 12 项显式 skip | 不计为通过，不代表行为已迁移 |
| 全仓测试、实际 Codex/AGY、真实 sandbox、独立 Reviewer、Finance 试点 | 最新累计候审未取得完整证据 | 不允许标记生产就绪 |

候审中被记录的 Blob SHA：`runtime/state/paths.py` = `341de37923b7f62842afdaf94ed6fe2c5166958c`；`runtime/state/promotion.py` = `6a6e36c5cbb674eb1ea660685795b17d9235e273`；`tests/test_candidate_promotion.py` = `35b24428be5b3056606028f1f5c6b9528c238732`。这些远端 Blob 已确认存在；测试真实性、环境、覆盖范围必须由本地执行重新验证。

### 6.2 本地命令建议（在获准的独立工作区执行）

先从实际仓库读取依赖、支持 Python 与环境要求。以下为检查与回归入口，非本轮已执行命令。实际测试代码属于可执行内容：先静态核验测试/构建命令、环境与隔离；不使用旧不安全 Runner 启动真实 Agent。

```bash
# 只读预检；在实际 workbench 仓根
pwd
git remote -v                      # 注意脱敏 URL，不回传凭证
git status --porcelain=v1 -uall
git rev-parse HEAD
git worktree list --porcelain
git ls-remote origin refs/heads/main

# 候审对象确认；如本地不存在，获准后尝试 fetch 精确 SHA
# 不得 checkout/reset 用户当前工作区，不得创建分支
CANDIDATE=33f500f7daa34e483363740f477262f77e218a14
BASE=46a3321c580b8e58bc5717b6fad385107bf9e79f
git cat-file -t "$CANDIDATE"
git show -s --format='%H %P %T' "$CANDIDATE"
git diff --stat "$BASE" "$CANDIDATE"
git diff --check "$BASE" "$CANDIDATE"
# 目标目录需先确认不存在且位于批准的隔离路径
# git worktree add --detach <approved-isolated-dir> "$CANDIDATE"

# 从独立、获准的测试环境执行；保存完整脱敏日志及实际退出码
python3 -m unittest discover -s tests -p 'test_*.py' -v
python3 -m unittest discover -s runtime/auto/tests -v
python3 scripts/validate_skills.py
# 定向回归（不替代全量）
python3 -m unittest discover -s tests -p 'test_automation_state_paths.py' -v
python3 -m unittest discover -s tests -p 'test_candidate_promotion.py' -v
python3 -m unittest discover -s tests -p 'test_runtime_lease.py' -v
python3 -m unittest discover -s tests -p 'test_runtime_orchestrator.py' -v
```

如 GitHub 不允许精确 SHA fetch，使用授权连接读取候审完整 diff/对象并核验摘要；不要切换、合并未审核分支或以最新 main 代替候审。若采用 Windows PowerShell，按等价语法执行，不改变命令语义。`git diff --check` 只验证文本格式，不能替代 Review。

### 6.3 生产安全负面测试矩阵

| 测试组 | 必测场景 | 通过标准 |
|---|---|---|
| 双轨 | 相同 task_id、现有 ACTIVE_TASK、旧 plan/goal/refine 各输入形态、共享工具回归 | Track A 目录字节/指针/授权不被改写；旧入口未启动模型或执行副作用 |
| 权威仲裁 | 同仓不同任务/项目/轨道、不同 worktree、不同路径别名、远端竞争、未知人工写入 | 重叠冲突阻断；单宿主限制明确；远端漂移拒绝 |
| Lease | token1 → token2、纯过期、撤销、续租失败、同一锁下最终授权、文件间过期、失租进程终止 | 旧 token 无法再晋升；临界区只授权单个原子操作；无进程残留 |
| 路径与 Diff | traversal、symlink、hardlink、junction、大小写、路径替换、忽略/未跟踪文件、.git、子模块 | 未授权变化全部拒绝；目标树摘要不变；无真实业务文件被改 |
| 崩溃恢复 | intent 前后、rename 前后、fsync 失败、部分文件/多仓成功、CAS 失败 | 根据真实 SHA 对账；未决事务阻断；无重复写入或伪完成 |
| 真实 Sandbox | staging 正例；外部/权威目录写、虚拟敏感读、网络负例；同环境测试/构建/工具/后代 | OS 层真实拒绝负例；有效证明与本次 run/operation 绑定；不回退 |
| 可信装配 | 假 VERIFIED、过期/重放 proof、错 workspace、无审批、错 SHA、未知账号/模型、危险参数 | 不启动真实进程，不晋升文件，不记录伪成功 |
| 证据与内容 | prompt、stdout、stderr、Diff、日志、Review 中注入无效测试凭证；身份参数伪造 | 扫描阻断；不保存原始敏感值；真实身份来源可复核 |
| Runtime | DAG cycle、依赖失败、漂移、状态 CAS、重启、refine 失效、无独立 Reviewer、预算/超时 | 状态与实际一致；错误熔断；旧审批/Review 不可复用 |
| Finance | 多仓依赖/契约，Specs 默认只读，数据质量/PIT、策略与账户权限、生产操作禁止、原助手回归 | 真实 fixture 验收；错误 fail-closed；无实际交易或资金操作 |

### 6.4 旧 Track B 测试迁移清单

在候审 `runtime/auto/tests/test_track.py` 中以下测试被明确 skip。必须逐项关联新测试 ID 和真实通过证据；不得仅删除 skip 或让旧特性分支 runner 重新生产可用。

| 原测试 | 新执行链验收语义 |
|---|---|
| `test_goal_refine_preserves_history_and_pointer` | 新冻结计划、历史证据保存、原助手指针不变 |
| `test_same_error_rescue_precedes_blind_review` | 同错熔断/有限修复与独立 Review 顺序 |
| `test_gate_exhaustion_never_blind_reviews` | 质量门耗尽后不进入通过型 Review |
| `test_whitelist_blocks_before_write` | 非白名单内容在晋升前阻断 |
| `test_adapter_drift_blocks_existing_plan` | Adapter/基线漂移拒绝 |
| `test_gate_repair_restoring_baseline_never_enters_review` | 无有效变更不得虚假交付 |
| `test_review_ambiguity_requires_another_model` | 独立 Reviewer 资格及歧义处理 |
| `test_timeout_reenters_gate_loop` | 超时分类、受控恢复和重试预算 |
| `test_blocked_refine_has_no_stale_evidence` | refine 阻断与历史证据隔离 |
| `test_cost_governance_l1_and_l2_within_nfr03_budget` | 低/中风险路由与实际调用预算治理 |
| `test_single_codex_model_rescue_falls_back_to_heterogeneous_agy_reviewer` | HYBRID 合格异构复审；同引擎模式不违规跨引擎 |
| `test_natural_language_goal_and_subset_multi_repo_refine` | 自然语言先冻结，子集多仓增量计划与重新授权 |

## 7. 模型、角色及接力设计

本次主实施者请求 Antigravity Neon，建议 Extra High。实际可用模型 ID、effort、账号资格以本机证据为准，不因用户指定名称就宣称已调用某个真实模型。复杂安全设计和高风险修复建议使用高推理档，常规确定性检查优先脚本，减少无意义模型调用。

| 环节 | 建议实施安排 | 强制条件 |
|---|---|---|
| 基线勘探 / 设计修订 | AGY Neon（Extra High 或实际支持高档） | 实际身份记录，读真实源码；未授权不写 |
| 阶段实施 / 修复 | AGY Neon | 单主写者、冻结范围、真实测试 |
| 安全设计和代码独立 Review | HYBRID 下建议交 GPT 独立高推理会话；若采用 GEMINI_FULL，选择 AGY 内不同未参与作者模型 | 遵循现有路由规范，排除所有参与作者，记录实际身份和来源；无合格评审者则 BLOCKED |
| 确定性验收 | Python/Git/实际测试工具 | 保存命令、环境、退出码、摘要；无模型自报 |
| 金融专业 Review | 独立合格金融领域 Reviewer；适用时人工交易员/量化/风控裁定 | 不能代人签署；与通用代码 Review 分开 |
| 正式交付 | 经用户授权的交付执行者 | 所有门禁通过，远端 main SHA 仍一致，无新分支 |

建议按现有项目选择 HYBRID（Neon 主实施 + 独立 GPT Review）；若用户选择纯 Gemini 或纯 GPT，则严格遵守该引擎的独立评审规则。此处不把模型名称硬编码为现行 CLI 参数，也不声称 GPT/AGY 已实际调用。

## 8. 阶段证据、Review 与正式交付规范

### 8.1 交付产物

复用仓库现有任务协议与 Schema。为新自动化建设任务生成独立接力包（路径以当前 Runtime/Schema 为准，以下是建议产物名），不要写到原金融任务目录：

```text
automation/handoffs/<TASK_ID>/
  state.json                 # 权威 CAS 更新，不能手工伪造
  next-prompt.md             # 唯一 next_action
automation/plans/<TASK_ID>/plan.json
automation/artifacts/<TASK_ID>/
  基线与问题清单.md
  工程设计与安全门禁.md
  阶段实施记录.md
  evidence-bundle.md
  diff.patch                 # 脱敏、绑定 base/head
  test-results.json          # 实际命令/退出码/环境/日志摘要
  platform-capabilities.json # 真实 OS/CLI/canary 支持矩阵
  repository-baseline.json
  review/                    # 真实独立 Review 与 Findings
  delivery.md                # 正式/候审/阻断结论
```

证据包最少记录：task_id、run_id、attempt_id、revision、repo URL/branch/base/head、dirty 状态、实际 Diff SHA-256、计划与 Adapter 摘要、变更文件、测试命令/平台/退出码/通过失败跳过数量、OS canary、租约与故障注入、实际模型 ID/effort/来源、作者/Reviewer 排除集合、审批引用、未验证项和下一动作。只读阶段不得伪造 Runtime state 或写 ACTIVE_TASK。

### 8.2 独立 Review 格式

每阶段 Review 输出 PASS / REVISE / BLOCKED；每个 Finding 包括 ID、P0/P1/P2、文件与行号、可复核证据、影响、修复要求、复验命令和关闭状态。独立 Reviewer 只读；修复后 Diff/证据重算，受影响 Review 失效。P2 需明确接受人及计划。旧报告仅历史证据，不替代当前候审的签署。

### 8.3 正式 main 交付条件

1. 核对最新 main 与冻结 base、候审 head、真实 Diff，确认无未知业务改动；原助手和活动任务保持独立。
2. P0/P1 全部关闭；实际支持平台/拓扑的证据齐全；全量回归、Finance 专项、独立 Review 签署；未验证平台/组合明确不可运行。
3. 校验提交/推送授权和分支保护；没有授权时只保留本地候审及交接，不创建新分支、不自动 push。
4. 在独立工作区生成正式候选提交，使用非强制 fast-forward/CAS 机制更新 main；更新前再次核验远端 SHA，漂移即停，绝不 force push。Git 具体命令按当前客户端能力与授权选择；不执行 CI/CD。
5. 交付后读取远端 main 完整 SHA 与树、复核各文件及变更范围；多仓逐仓登记，部分交付必须显式标明，不报告全部成功。

当前阶段要求是继续实施至真实门禁通过，不能把“旧入口 BLOCKED”本身视为生产级交付。若宿主实际能力无法满足全部平台或引擎要求，交付可验证部分和剩余阻断，不擅自改写用户目标。

## 9. 直接交给 Antigravity Neon 的执行提示词

将本节与整个文件一起交接。新会话建议选择 Neon 和实际支持的 Extra High 思考档。

```text
/plan

任务：AI 金融自动化研发生产级整改与正式交付
目标仓库：lksharing0208/ai-software-workbench
参考：本交接文档《AI金融自动化研发生产级整改与实施交接.md》
当前远端 main（交接时核验）：46a3321c580b8e58bc5717b6fad385107bf9e79f
累计候审：33f500f7daa34e483363740f477262f77e218a14
请求实施模型：Antigravity Neon，Extra High（以真实可用档位为准）

先读取 AGENTS.md、当前 main 与累计候审真实 Diff、Codex-AGY 演进方案、统一实施计划、最新独立 Review、安全底座与 Runtime 源码、Finance Adapter 和真实项目规则。区分主线、候审、历史证据；重新核验远端 SHA、本地 HEAD、dirty、worktree、CLI/OS/账号及身份能力。不要创建新分支，不覆盖用户工作区，不重复应用历史候审。候审的唯一父提交为上述 main；如漂移，先冻结新基线并记录冲突。

以本交接文档 P01–P16 为统一整改台账，优先完成阶段一双轨隔离与候审接管，再实施阶段二真实 Secure Executor、跨轨仓库仲裁、Writer Lease/fencing、事务恢复、可信 OS Sandbox、失租进程终止、审批/身份及内容扫描。阶段二通过后实施阶段三实际 Runtime CLI/DAG/resume/refine，恢复旧 12 项成功路径等价测试。随后实施阶段四真实 Codex/AGY 单双引擎与单双终端验证；阶段五 Finance 五仓 plan-only 和经授权的低风险试点、专项验收与独立 Review。

Track A 原 AI金融投资研发助手保持独立，默认入口、handoffs、ACTIVE_TASK、历史任务、业务规则不修改。原回测活动任务 TASK-20261201-BACKTEST-TRADING-DESIGN 不接管；未证明跨轨共同仲裁时不允许 Track B 并发写共享仓库。Specs 默认只读。不执行 CI/CD、部署、真实交易、资金/账户写入、生产 DDL、危险权限绕过，不允许 auto/<TASK_ID> 分支。

每阶段按真实源码实施并运行测试，记录命令、环境、退出码、真实 Diff、完整 SHA、模型身份、沙箱与租约证据。缺证据标记 UNKNOWN/BLOCKED；禁止将 Mock、CLI help、局部测试、skip 当作生产通过。Reviewer 必须独立且只读，排除全部作者；按冻结 HYBRID 或同引擎模式路由，不满足则交接独立 Review。每次修改后重新验证受影响审查。仅在全量回归、独立签署及正式授权齐备后，采用非强制 CAS/fast-forward 交付 main，不能自动 push/merge。

输出：当前基线问题清单、冻结实施计划、真实代码与测试、逐阶段 Review、证据包、平台支持矩阵、未关闭问题、唯一下一步动作与交付记录。不要仅给建议或重复文档；优先实际实施可验证的整改。
```

完成可信计划冻结后，在实际客户端根据已支持的入口及授权推进实施（此处是交接意图，不是对当前未完成 CLI 的可执行保证）：

```text
/goal <实际冻结的任务 ID>
按已冻结的五阶段计划实施，逐阶段满足退出门禁；任何 P0、未知身份、OS 沙箱或授权问题先修复或标记 BLOCKED，不跳过独立评审。完成真实代码、测试与证据后，等待符合路由规则的独立 Review；获授权且全部门禁满足后正式交付 main。
```

## 10. 本次文档编制边界

- 本轮实际读取工作台 main、累计候审 commit/tree/父提交关系、相关源码、实施计划、Finance Adapter 及金融五仓远端 main、原活动任务状态。
- 本文件是实施交接文档，不是新的代码提交、真实主机测试报告或独立 PASS。未执行本地代码、未读取用户本机工作区、未调用 Neon/Codex、未修改任何仓库或插件、未创建任务状态。
- 历史 7/11 项测试仅引用候审仓库所载记录，本轮不将其升级为经独立复验的结果。所有平台、CLI、完整测试与签署仍需接手者取得真实证据。
- 目录布局、任务 ID、模型档位、组件命名与目标命令为建议，最终按实际项目 Schema 和本机能力落实；未新增用户授权。
