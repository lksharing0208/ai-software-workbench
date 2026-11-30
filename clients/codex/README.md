# Codex 适配

Codex 仓库级 Skill 发现目录为 .agents/skills。工作台打包脚本会将 18 个通用 Skills 放入 Codex 工作区包；领域包按需单独导入。Codex Agent 角色配置在 .codex/agents/。

~~~bash
python3 scripts/package_clients.py
~~~

不要把 DeepSeek Provider 示例误认为当前模型选择；Provider、API Key、MCP、模型 ID 和沙箱权限按本机 Codex 版本与用户授权配置。
