---
name: auto-rd
description: 用户明确选择自动化研发轨道或 /plan、/goal、/refine 时使用；旧 Track B Runner 已阻断，只提供安全只读规划与接力。
---

# 自动化研发入口

读取项目 Adapter、当前 main SHA、真实源码、Specs 与当前授权。旧 runtime.auto.runner 的 plan/goal/refine 一律 BLOCKED；不得调用其低层 helper 或特性分支实现。无可信 Runtime 接口时只输出计划，不写入状态。

- /plan：只读勘探、生成拟冻结计划；若已具备审核过的 ProjectContext/ExecutionPlan，使用独立 Runtime create_plan。
- /goal：仅核验授权及安全门禁，当前不得执行自动写入。
- /refine：只读分析增量需求，历史状态不修改，受影响 Review 待重新验证。
- 状态根为 automation/，与现有 handoffs 隔离。保持 main-only；不创建分支、不执行 CI/CD。
- 参见 docs/多引擎多终端自动化研发实施计划.md 和 runtime/README.md。
