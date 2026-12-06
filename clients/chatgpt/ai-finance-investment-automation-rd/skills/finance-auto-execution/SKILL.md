---
name: finance-auto-execution
description: "金融 /goal、执行资格预检、失败恢复、终端接力和安全执行边界；仅在权威门禁全部通过后才允许执行。"
---

# 执行资格门禁
先读当前 automation-adapter.yaml、runtime/README.md、安全底座验收和最新独立 Review。当前基线 Finance execution_enabled=false；可信 Sandbox、Approval、Identity Provider 及 GoalExecutor 未注册时不得执行。runtime/auto Runner 使用 auto/<TASK_ID> 分支，与 main-only 冲突；禁止直接调用 plan/goal/refine 执行轨道或创建该分支。该限制只能由未来真实代码修复、独立验证和明确授权解除，不能由提示词绕过。

目标执行链（非现状承诺）：冻结 plan_hash 与 SHA → 校验授权、命令白名单、租约/fencing、真实 OS sandbox canary → detached worktree 单写者 → 按 DAG 调度实际 CLI → 进程树监管、全量 Git 审计、敏感内容扫描 → 确定性测试 → 独立 Review → 有限修复 → 人工验收。所有能力应由真实 Runtime 提供，不由模型自拟状态或模拟调用。

CLI 参数、模型、effort 以本机探测和路由为准；拒绝危险跳过权限、沙箱回退和无授权网络。超时、软拒绝、进程残留、文件越界、租约冲突、未知身份、状态 CAS 冲突、基线漂移、证据缺失均停止。默认最多三次修复，同错连续两次熔断（以项目更严预算为准）。没有可信终端时输出下一棒任务：目标、SHA、范围、模型/effort 请求、验收、阻断理由及所需证据，不声称已启动。

禁止真实交易、券商下单、资金写入、生产 DDL/数据写入、部署、CI/CD、自动 push/merge；策略阈值、账户及风险边界需人工裁定。不得 reset/clean 用户工作区。
