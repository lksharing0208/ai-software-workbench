# 从需求到交付

| 阶段 | 主能力 | 必要输入 | 交给下一阶段的材料 |
|---|---|---|---|
| 登记/勘探 | project-analysis | 目标、仓库、分支、基线、项目规范 | 真实入口、调用链、模块图、事实/未知项 |
| 需求/产品 | requirement-analysis + 必要领域专家 | 业务目标、角色、场景、约束 | PRD、Feature 清单、业务规则、验收 ID |
| UI/UX（适用时） | ui-prototype | 已确认需求、用户旅程、设计系统 | 页面清单、交互、状态矩阵、原型和体验验收 |
| 概要设计 | architecture-design | 已确认需求、工程事实 | 模块责任、接口边界、数据流、风险与取舍 |
| 设计审查 | design-review | 设计、需求、真实源码证据 | PASS/REVISE/WAITING_HUMAN 与 Findings |
| 详细设计 | design-detail + api/database（按需） | 已审概要和当前源码 | API/DTO/DDL/状态/事务/幂等/迁移/回滚 |
| 实现 | code-implementation / code-refactoring | 已确认规格、文件白名单 | 实际 Diff、设计差异、自检和未验证项 |
| 代码 Review | code-review | 最新 Diff、调用链、需求/设计 | Findings、修复要求、复审结论 |
| 测试/联调 | test-design / service-integration | 验收条件、授权环境 | 命令、退出码、请求 ID、脱敏响应、测试报告 |
| 独立验收 | acceptance-review | 需求、实现、测试、联调证据 | 需求到实际结果追踪、PASS/REVISE/阻塞 |
| 交付/归档 | project-delivery | 全阶段产物和门禁状态 | 提交、文档、未验证项、遗留风险、归档 |

单阶段请求只执行适用阶段。已确认产物可核验后复用。任何设计语义变化都返回受影响的设计审查；代码变更后重新审查最新 Diff。静态 Review PASS 不等于测试、联调、验收或发布通过。

## 检查点与恢复
任务状态：PENDING、RUNNING、WAITING_INPUT、WAITING_APPROVAL、PAUSED、FAILED、COMPLETED、CANCELLED。阶段状态单独记录。阶段完成、用户决策、失败或交接时更新 checkpoint.md，保留唯一 next_action。恢复先核对 task_id、项目、分支、基线、未提交改动和新 Diff；不得重复外部写操作。

## 验证层次
- 静态：源码、契约、Diff 和配置审查。
- 测试：真实测试命令及结果。
- 联调：授权服务/HTTP/RPC/MCP 调用证据。
- 验收：需求与业务场景对照真实结果。
- 发布：单独授权、审批和业务项目发布流程。

未运行的检查必须标为 not_run；不以设计推演代替实际测试。
