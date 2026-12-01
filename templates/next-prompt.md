# 下一棒接力卡（Next Hop Prompt）：{{TASK_ID}}

> **目标客户端**：{{NEXT_CLIENT}}  
> **推荐模型与思考等级**：{{NEXT_MODEL}}（{{NEXT_THINKING}}）  
> **研发模式 / 风险等级**：{{MODE}} / {{RISK_LEVEL}}  
> **本轮任务目标**：{{NEXT_GOAL}}

## 必读上下文（仅读以下指针，勿凭空猜测）
1. 状态锚点：`handoffs/{{TASK_ID}}/state.json`
2. 证据包：`handoffs/{{TASK_ID}}/evidence-bundle.md`
3. 核心契约文档：`{{PLAN_DOC_PATH}}`
4. 已冻结人工裁定：`{{FROZEN_DECISIONS_PATH}}`

## 不可突破的硬约束
* 严格遵守已冻结的人工裁定，不得擅自推翻或放宽边界口径。
* 遵循独立评审铁律：如当前会话无法直接访问源码或运行环境，且证据包中缺少关键 Diff 或实测日志，**必须判定证据不足并退回补证，严禁放行**。
* 如涉及多仓联动，仅以 `state.json` 中记录的各仓 Commit SHA 为准。

## 期望输出格式（便于直接落盘与接力）
1. **结论与门禁状态**：`approved` / `rejected` / `blocked`（一句话说明原因）。
2. **结构化交付正文 / 评审意见**：按严重级别（P0 / P1 / P2）列出具体文件与修改要求，或给出可直接落盘的 Markdown 正文。
3. **本轮新增冻结裁定（≤ 10 行）**：供写入 `state.json` 与人工裁定基线。
