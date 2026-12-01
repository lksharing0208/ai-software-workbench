# 证据包（Evidence Bundle）：{{TASK_ID}}

> **生成时间**：{{UPDATED_AT}}  
> **当前阶段**：{{STAGE}} ｜ **研发模式**：{{MODE}} ｜ **风险等级**：{{RISK_LEVEL}}  
> **上一棒执行**：{{LAST_CLIENT}} / {{LAST_MODEL}}（{{LAST_THINKING}}）

## 1. 仓库基线快照（Commit SHA）
{{REPOS_TABLE}}

## 2. 本轮变更摘要（`git diff --stat`）
```text
{{DIFF_STAT}}
```

## 3. 确定性校验与运行证据（0 Token 前置门禁）
* **校验状态**：{{TEST_STATUS}}
* **测试/日志摘要**：
```text
{{TEST_OUTPUT}}
```

## 4. 关键契约与文档指针（Pointer-First）
* **方案/需求文档**：`{{PLAN_DOC_PATH}}`
* **人工冻结裁定**：`{{FROZEN_DECISIONS_PATH}}`
* **独立评审留档**：`handoffs/{{TASK_ID}}/reviews/`

## 5. 待本轮重点核查的问题 / 风险点
* {{OPEN_QUESTIONS}}
