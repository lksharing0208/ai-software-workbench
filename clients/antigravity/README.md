# Antigravity 客户端接力

Antigravity 适合在授权工作区内进行工程勘探、实现、修复、终端验证和多文件协同。

- 执行前读取根 AGENTS.md、编排仓库 ACTIVE_TASK、state、项目 Adapter 和文件白名单。
- 当前模型 ID、思考档位、文件/终端/网络/服务权限逐项核验；不得根据 Profile 名称推断。
- 领取 writer_lease 后再修改；Reviewer 必须排除所有实质参与被审产物编写的模型。
- 完成后提供真实 Git SHA、工作区状态、完整 Diff、实际命令与退出码、脱敏日志和未执行项。
- 网页端不能访问的本地证据必须通过安全补丁或提交文件提供；证据不足时暂停。

Antigravity 是客户端入口，不是新的研发模式。遵循 HYBRID / GPT_FULL / GEMINI_FULL 和统一 handoffs 状态机。