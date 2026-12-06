# 全自动研发轨道（Track B）

旧特性分支 Runner 已停用（BLOCKED）。`python -m runtime.auto.runner plan|goal|refine` 在公共入口拒绝执行，保留原源码供迁移和审查，不接受配置、环境变量或自然语言绕过。历史自动化任务、交互式 handoffs 与已有特性分支不迁移、不删除、不修改。

当前计划入口为 `runtime.orchestrator.RuntimeOrchestrator.create_plan`（须使用审核过的 ProjectContext 和 ExecutionPlan）；用户可在插件内只读勘探、形成待冻结计划。尚无可信 CLI 包装器，不把对话命令当作实际执行。自动化状态使用 automation/handoffs、automation/plans、automation/artifacts；执行须待 R01/R02/R09/R10、真实 OS sandbox、身份与独立验收关闭。禁止创建新分支，禁止自动提交 main。

历史 Track B 行为与示例以原 Git 提交 46a3321c580b8e58bc5717b6fad385107bf9e79f 为准。低层旧模块不属于获准运行接口，不得直接调用 workspace、handoff 或 CLI helper 绕过入口。本次封锁不等于 Secure Executor 已实现。详见 [统一实施计划](../../docs/多引擎多终端自动化研发实施计划.md)。
