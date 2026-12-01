# 客户端接入与接力

工作台通用 Skills 唯一来源为根目录 skills/；领域包位于 verticals/。跨客户端状态、证据和任务路由统一遵循 docs/网页端与客户端协同接力规范.md。

| 客户端 | 主要职责 | 接力边界 |
|---|---|---|
| ChatGPT 网页端 | 需求、研究、文档设计、独立审查和验收 | 只能读取当前会话已授权的 GitHub/文件；不能默认读取桌面未提交改动或执行本地命令 |
| Gemini 网页端 | 需求、策略、架构分析和独立审查 | 本地源码必须通过授权连接或证据包提供；不能假定拥有终端 |
| Codex | 本地仓库探索、代码修改、Git、测试和 Diff 采集 | 先核验工作区、分支、SHA、文件范围和命令权限 |
| Antigravity | 授权工作区内的工程实施、终端验证和工具协同 | 当前模型、文件、终端、网络和服务权限逐项核验 |
| Claude / Claude Code | 文档、设计、代码和 Skills 工作流 | 按当前客户端支持的 Skills 入口使用；不假定与其他客户端共享本地上下文 |

## 每次接力

1. 读取编排仓库 handoffs/ACTIVE_TASK.json 和对应 state.json。
2. 核验 task_id、完整 SHA、当前 HEAD、工作区状态、模型身份和权限。
3. 按 state.next_hop 执行唯一下一步；同一文件范围只有一个写者。
4. 将产物、Diff、验证结果、未验证项写回同一任务目录。
5. 更新 state.json、evidence-bundle.md 和 next-prompt.md；完成任务后清空活动指针。

逻辑 Profile（Sol、Astra、Carbon、Neon、Hydrogen 等）不是实际模型 ID。实际模型身份无法核验时，必须标记 UNKNOWN，不得作为独立评审通过依据。

## 打包与校验

~~~bash
python3 scripts/validate_skills.py
python3 scripts/package_clients.py
~~~

输出位于本地 dist/，不自动安装客户端插件，也不会授予 GitHub、文件、网络、服务、数据库或生产权限。

## 统一实操入口

每棒的完整操作顺序、状态推进、模型身份核验、异常恢复和金融项目门禁，统一参照 [网页端与客户端接力实操手册](../docs/网页端与客户端接力实操手册.md)。各客户端说明只补充本客户端的能力边界，不另建状态或流程。
