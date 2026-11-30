# 客户端接入

工作台的通用 Skills 源是根目录 skills/；领域包在 verticals/。不同客户端的能力、Skill 发现路径、模型身份和授权不同，不能假定同一 ZIP/配置在所有客户端可直接运行。

| 客户端 | 推荐用途 | 入口与边界 |
|---|---|---|
| ChatGPT 网页端 | 需求分析、研究、文档设计、插件可用的 Skills | 使用支持的插件包或直接提供相关 Skill/材料；仓库访问取决于 GitHub 连接授权 |
| Codex | 本地真实仓库探索、修改、测试和 Review | 需要将选定 Skills 放入仓库级 .agents/skills；打包脚本生成基础 Codex 包 |
| Claude / Claude Code | 文档、需求、设计、代码与 Skills 工作流 | 兼容客户端按各自方式加载单 Skill；Claude Code 使用根级插件入口 |
| Gemini 网页端 | 需求/策略/架构/独立分析与审查 | 使用 clients/gemini/README.md 的接力约定；网页端不能读取的源码需通过授权连接或文件提供 |
| Antigravity | 工作区工程实施、原型、服务联调和测试（以当前实际权限为准） | 使用 clients/antigravity/README.md；模型、文件和终端权限分别核验 |

## 校验与打包
~~~bash
python3 scripts/validate_skills.py
python3 scripts/package_clients.py
~~~

输出位于本地 dist/：
- ChatGPT 通用包：仅包含 18 个通用 Skills。
- Claude：通用 Skills 和垂直 Skills 的单 Skill 包。
- Codex：根 AGENTS、通用 Agent 配置和 .agents/skills 目录。
- 垂直领域：按领域独立打包 DOMAIN、Adapter、Skills、References、Templates、Scripts。

GPT_FULL/GEMINI_FULL 需要同一引擎内不同模型对未参与编写的产物独立审查；HYBRID 按任务计划交叉审查。客户端不同不等于模型不同，模型身份不可核验时不得签独立 PASS。API/CLI 访问不等于网页订阅权限。安装 Skills 不会自动连接 GitHub/MCP，也不会获得文件、网络、服务或生产写权限。
