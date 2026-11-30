# 研发任务

| 字段 | 内容 |
|---|---|
| task_id / owner | 稳定 ID、负责人 |
| workflow_mode | HYBRID / GPT_FULL / GEMINI_FULL |
| execution_engine / review_engine | 实际执行引擎、合格评审引擎/模型 |
| project / vertical | 项目 ID、启用的垂直领域 |
| repositories / baseline | 仓库、分支、各仓提交 SHA |
| module / scope | 模块、范围内与范围外 |
| requirements | 需求、Feature、验收条件和来源 |
| permissions | 允许的文件、工具、环境和操作 |
| stage_plan | 阶段、主 Skill、作者、评审者、门禁 |
| outputs | 产物路径、版本/哈希、证据 |
| status | PENDING / RUNNING / WAITING_INPUT / WAITING_APPROVAL / PAUSED / FAILED / COMPLETED / CANCELLED |

## 已确认事实 / 假设 / 未知
- CONFIRMED：
- INFERRED：
- UNKNOWN：
- MIRROR_ONLY：

## 决策与风险
- 已确认决策：
- 待用户输入/审批：
- Finding：
- 未验证项：

## 恢复指针
- current_stage：
- current_substage：
- checkpoint：
- next_action（只允许一个）：

## 交付
- 结果：
- 真实验证证据：
- 未执行事项：
- 剩余风险：
- 各仓提交 SHA（仅记录真实提交）：
