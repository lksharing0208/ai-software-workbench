---
name: finance-auto-plan
description: "为金融软件任务执行 /plan、基线勘探、需求设计、冻结多仓计划与审批矩阵；不执行代码写入。"
---

# 只读计划
1. 核验真实 Project Adapter、目标仓库 main 完整 SHA、工作区状态、已有任务及冻结 Specs。路径、构建测试命令、权限不得猜测。未能观察本地 dirty 状态就标记 UNKNOWN。
2. 明确目标、非目标、验收、交易员/量化/风控审查要求。依据现有通用 project-analysis、requirement-analysis、architecture-design、design-review 及 Finance DOMAIN，按需读取相应 Skill。
3. 冻结 MCP → Backend → Front 的真实契约与依赖；Specs 默认只读，未经授权不改。前端不直连 MCP；Backend 是账户账本与风控权威；MCP 不执行真实交易。
4. 输出 plan.md、plan.json、role-assignments.json、repository-baseline.json、approval-matrix.md 的拟交付内容；实际格式以当前 Runtime / Schema 为准。每节点列明仓库、文件增删改范围、风险、依赖、测试、角色、预算、超时、失败门禁及负责人。只有真实工具计算才能称 plan_hash 已冻结。
5. 检查活动任务、身份、数据、授权及基线冲突；不能满足前置门禁则明确 BLOCKED 或待人工，禁止通过推测补全。网页端无 Runtime 时仅输出可交接计划，不能声称创建了状态文件或实际执行 Runtime。

专项验收：交易日、as-of、时区、复权、单位、数据质量、PIT/未来函数/幸存者偏差；策略参数和失效规则冻结、回测成交费用滑点；账本精度、幂等、事务、账户隔离、对账；MCP scope 与数据血缘；交易员、量化和风控证据。
