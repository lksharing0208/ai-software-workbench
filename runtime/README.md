# 自动化 Runtime 安全底座

> 状态：安全基础模块已建立；Runtime 的 Plan / State / Orchestrator 核心已实现；可信 Sandbox Provider 和 GoalExecutor 尚未实现。默认禁止实际 Agent 执行。

## 模块

- `runtime/security/policy.py`：按操作、风险等级、仓库路径和任务授权执行 fail-closed 门禁。
- `runtime/security/content_scan.py`：扫描 Diff、日志和远端 URL 中的密钥、Token、私钥和凭证。
- `runtime/security/sandbox.py`：进程内签名的 Sandbox Capability；未取得可信探测证明时返回 UNKNOWN 并阻断。
- `runtime/os_adapter.py`：argv-only 子进程启动、工作区路径约束、环境变量白名单、超时和进程树终止。
- `runtime/cli/codex.py`：Codex CLI 版本/参数探测及安全执行参数构建。
- `runtime/cli/antigravity.py`：AGY CLI 版本/参数探测、权限 deny 规则校验及安全参数构建。
- `runtime/state/lease.py`：自动化任务独立 Writer Lease、fencing token、心跳和作用域检查。
- `runtime/plan.py`：冻结仓库基线、任务 DAG、风险和独立 Review 校验。
- `runtime/state/store.py`：自动化计划/状态 create-only、CAS 和 plan SHA 防篡改。
- `runtime/orchestrator.py`：显式 opt-in 的计划 API 与 fail-closed Goal API。
- `runtime/adapters/finance.py`：金融领域计划模式 ProjectContext。

## 重要限制

1. `UnavailableSandboxProbe` 是当前默认探测器，结果恒为 UNKNOWN；没有可信 Provider 会签发 VERIFIED。
2. `ProcessSupervisor.run` 必须取得绑定当前 workspace、operation 且网络关闭的有效 Sandbox Capability，否则拒绝启动。
3. CLI `--version` / `--help` 只证明 CLI 存在和参数被声明，不证明账户资格、实际沙箱或模型身份。
4. Codex Adapter 使用 `read-only` / `workspace-write`、`--ask-for-approval never`、临时会话和终端网络关闭覆盖；禁止 `--yolo`、`danger-full-access` 和绕过审批参数。
5. AGY Adapter 要求 `permissions.deny` 包含 `unsandboxed(*)`、网络/MCP 禁止规则及高风险命令禁止规则。Windows 当前直接阻断无人值守执行；AGY auto-mode 账户资格和沙箱状态仍须真实验证。
6. `LeaseManager` 只操作 `automation/handoffs/`，不修改现有助手的 `handoffs/`。跨主机过期租约不自动回收。
7. Writer Lease 尚未接入 Runtime 每次写操作与进程终止链路；不能把 Lease 原语视为完整 fencing 已上线。

## 状态隔离

- 现有交互式 AI 研发助手：`handoffs/`
- 新增自动化研发流程：`automation/handoffs/`
- 两者共享通用规则与领域知识，不共享活动指针、状态、租约和授权记录。

## 当前禁止事项

没有可信 Sandbox Provider、ApprovalProvider、GoalExecutor 和跨平台验收前，不得调用模型进行无人值守代码写入，不得执行 CI/CD、push/merge、生产写入、真实交易或资金操作。


## 安全整改候审状态

- 独立状态根只接受 automation/handoffs、automation/plans，拒绝别名、链接及直接指向交互式 handoffs。此检查仅用于可信宿主，不能替代 OS 隔离。
- 同一个自动化状态根内保守地串行所有 writer；跨项目/跨主机仓库互斥、文件晋升原子 fencing、失租终止仍未实现。
- 公共 execute_goal 禁止调用注入式任意 Executor，即使它自报 VERIFIED；保留 plan-only。
- runtime.commands.RuntimeCommands 提供宿主调用 plan/status/resume/goal API；不提供原生 CLI 或未经审查的 Adapter 导入。goal 当前只报告 BLOCKED。
