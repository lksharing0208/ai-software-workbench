---
name: auto-rd
description: 用户选择全自动研发轨道、发起 /plan、/goal 或针对已交付任务 /refine 时使用。把可验证的功能范围冻结为工作台任务图，驱动异构设计与代码盲审，交付本地特性分支。
---

# 全自动研发（Track B）

从工作台根运行命令。先读用户指定项目的 `auto-track.config.json`、项目规则与当前授权。按 `.codex/agents/explorer.toml` 和 `skills/project-analysis/SKILL.md` 只读勘探 Adapter 引用的仓库。核对 `origin`、当前分支、完整 `main` SHA、脏文件、受影响调用方、测试和冻结 Specs。记录未提交改动，若与任务范围重叠先解冲突。业务授权禁止特性分支或涉及生产变更时停止；仲裁只能解释已授权范围内的业务细节。

## /plan 和自然语言 /goal

从功能描述提炼可验收的 `goal`，列出每仓的精确相对文件、只读 `context` 文件和风险 `L1/L2/L3`。需要预览时把演示入口写入验收条件。使用 Adapter 已审核的门禁和路径前缀。生成临时 UTF-8 JSON，例如：

```json
{"task_id":"TASK-20261202-TOTAL","goal":"空清单合计返回 0，由现有单测验证","risk_level":"L1","files":{"primary":["src/total.py","tests/test_total.py"]},"context":{"primary":["docs/total.md"]}}
```

执行 `python3 -m runtime.auto.runner plan --config <adapter> --task-id <id> --spec <json>`（亦可直接传 `--goal "<自然语言需求>"` 由 Runner 自动完成只读勘探拆解）。读回 `auto-plan.json`，向用户展示预期效果、范围、路由、SHA。自然语言 `/goal` 把命令中的 `plan` 替换为 `goal`，单次完成冻结和启动。

## /goal TASK_ID

执行 `python3 -m runtime.auto.runner goal --config <adapter> --task-id <id>`。使用终端后台任务托管该进程，输出保存至任务专属日志。监控交由 Python 0 Token 状态机；读取退出状态和 `delivery-brief.md`，检查证据再向用户报告。状态为 `BLOCKED` 时展示节点和诊断，同错重试与跨家族救援由 Runner 管理。

## /refine

读取原任务 `state.json`、`auto-decisions.md`、`delivery-brief.md` 以及上轮提交。支持仅修改原任务涉及仓库的子集或从 `auto-track.config.json` 增量纳入关联仓库。把用户的修改意见、继续生效的目标和被推翻的裁定写入新的 `goal`，生成增量 `spec`（或直接传 `--feedback "<修改意见>"`），执行 `python3 -m runtime.auto.runner refine --config <adapter> --task-id <原id> --spec <json>`。历史证据保存在 `revisions/`，新一轮复用原 `auto/<TASK_ID>` 分支增量交付。
