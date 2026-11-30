# Codex 客户端适配

- Codex 仓库级 Skill 发现目录为 `.agents/skills/`；工作台打包脚本会将 18 个通用 Skills 放入 Codex 工作区包，领域包按需单独导入。
- `.codex/agents/` 保存轻量角色入口，分别委托根级 `skills/` 中的规范 Skill，不复制完整研发流程。
- `github-mcp.example.json` 是可选的远程 GitHub MCP 配置示例。使用前核对当前 Codex 版本的 MCP 配置格式、认证方式和授权范围；不要在仓库中保存 Token。
- 模型 Provider、模型 ID、推理档位、沙箱与网络权限属于本机运行配置，不在仓库中固定某个供应商的模型别名。

~~~bash
python3 scripts/package_clients.py
~~~

打包结果写入本地 `dist/codex/`，不会自动安装或授予 GitHub、文件、网络、服务或生产写权限。
