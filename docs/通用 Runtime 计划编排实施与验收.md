# 通用 Runtime 计划编排实施与验收

> 当前状态：通用 Runtime 的 Plan / State / Orchestrator 核心已建立；真实 Agent 执行保持 BLOCKED。
> 产品边界：现有交互式 AI 研发助手不迁移、不覆盖；自动化 Runtime 使用独立状态根。

## 一、已实现能力

| 模块 | 实现 | 说明 |
|---|---|---|
| 项目上下文 | `runtime/adapters/project.py` | 由可信 Project Adapter 提供仓库、SHA、路径和权限 |
| 计划模型 | `runtime/plan.py` | 任务 DAG、仓库基线、引擎/终端拓扑、路径和操作 allowlist |
| 计划校验 | `PlanValidator` | main-only、冻结 SHA、路径约束、禁止操作、风险和人工门禁、独立 Reviewer、DAG 无环 |
| 任务状态 | `runtime/state/store.py` | create-only、CAS revision + SHA、状态转换和冻结 plan SHA |
| Orchestrator | `runtime/orchestrator.py` | 显式 opt-in 的 plan API；goal API 需可信审批、readiness 和 executor |
| Writer Lease | `runtime/state/lease.py` | 自动化状态根、fencing token、heartbeat、scope 和失租核验 |

## 二、/plan 生命周期

1. 用户明确选择自动化研发流程。
2. Project Adapter Resolver 提供真实仓库路径、main SHA、允许路径、动作、风险和人工门禁。
3. PlanValidator 校验仓库基线、任务 DAG、依赖、操作权限、路径范围、独立 Reviewer 和人工门禁。
4. RuntimeStateStore 在 `automation/plans/<TASK_ID>/plan.json` 和 `automation/handoffs/<TASK_ID>/state.json` create-only 写入。
5. plan 文件 SHA 写入 state；执行前重新校验，任何计划篡改或基线漂移均 BLOCKED。

Plan 只生成计划和状态，不启动模型或修改项目源码。

## 三、/goal 生命周期

Goal 必须同时满足：
- 用户显式 opt-in；
- Project Adapter 的 `execution_enabled=true`；
- ApprovalProvider 验证当前 task 和所有人工门禁；
- ReadinessProvider 验证 OS sandbox、CLI、账户和真实模型身份均 VERIFIED；
- 任务状态为 PLANNED / APPROVED；
- 独立 GoalExecutor 已注册；
- 执行期间持有 Writer Lease，失租后终止进程树。

当前默认 Provider 均不可用，Finance Adapter 的 `execution_enabled=false`，因此 `execute_goal` 返回 BLOCKED，不会启动 CLI 或写入源码。

## 四、状态隔离

- 交互式助手：`handoffs/`。
- 自动化 Runtime：`automation/handoffs/`。
- 计划：`automation/plans/`。
- 生成证据：`automation/artifacts/`。

RuntimeStateStore 与 LeaseManager 使用相同自动化锁和 revision/SHA 协议，不写现有助手 ACTIVE_TASK。自动化状态路径不纳入源码快照。

## 五、金融垂直领域接入

`runtime/adapters/finance.py` 将 Finance 专业规则转换为 ProjectContext：
- 仓库清单、路径、main SHA 必须来自目标项目 Project Adapter；
- 证券、策略、账户、账本、MCP 和 Front/Backend 质量门禁复用 Finance DOMAIN；
- 默认只开放计划生成，执行关闭；
- 禁止真实交易、资金写入、生产 DDL、CI/CD、push/merge。

详见 [AI 金融投资自动化研发助手演进方案](AI%20金融投资自动化研发助手演进方案.md)。

## 六、尚未实现

- 用户可直接调用的 `wb plan` / `wb goal` CLI 包装器；
- Project Adapter YAML 可信解析与仓库发现器；
- 可信 Sandbox Provider、真实 CLI 账户/模型身份验证；
- ApprovalProvider、GoalExecutor；
- Runtime 对每次文件写入强制校验 Lease、心跳失效后的进程树终止；
- macOS/Linux/Windows 端到端实测。

## 七、当前验收

新增 Runtime / Finance 测试已提交，但本轮未执行。当前代码是可审查的计划与状态编排内核，不是生产可执行 Runtime。F03 保持 BLOCKED。
