---
name: finance-auto-workflow
description: "用户显式选择 AI金融自动化研发，或提出金融软件自动化 /plan、/goal、/status、/resume、/refine 时使用；不替换交互式金融研发助手。"
---

# 主控入口
先读 [基线索引](references/baseline.md)，按目标项目的实际 main SHA 读取所需规范和真实 Project Adapter；插件不是业务事实来源。找不到仓库、状态或权限时标记 UNKNOWN/BLOCKED。一个阶段仅加载一个主 Skill，必要时委托现有通用及 Finance Skills；不复制其正文。

- `/plan`：调用 finance-auto-plan，仅只读勘探和计划设计。
- `/goal <task_id>`：调用 finance-auto-execution 核验冻结计划及授权。当前 adapter 为 planning_only / execution_enabled=false，不调用自动写入 Runtime。
- `/status`：读取 automation/handoffs/<task_id>/state.json、计划、门禁、证据；不修改状态。
- `/resume`：核对 SHA、状态 revision、租约、授权、最新证据；漂移、缺失或冲突即 BLOCKED。
- `/refine`：只读分析用户反馈，形成增量计划；重新冻结并使受影响的旧 Review 失效。禁止调用依赖特性分支的 runner。
- 评审与交付：调用 finance-auto-review-delivery。

模式 HYBRID / GPT_FULL / GEMINI_FULL 从现有模型路由规范取值；CODEX_ANTIGRAVITY / CODEX_ONLY / ANTIGRAVITY_ONLY 与 SINGLE_TERMINAL / MULTI_TERMINAL 独立配置。记录实际角色、引擎、客户端、请求模型、effort；实际模型及身份来源无法核验即 UNKNOWN。独立 Review 必须排除作者集合、符合当前路由规范。不得模拟其他终端调用。

状态独立于原助手：automation/handoffs、automation/plans、automation/artifacts；仅通过可信状态接口进行 CAS 更新。无接口则生成交接材料，不直接重建 state 或覆盖 ACTIVE_TASK。main-only，不创建新分支，不执行 CI/CD 或生产操作。
