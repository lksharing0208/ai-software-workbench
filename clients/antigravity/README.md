# Antigravity 客户端接力

Antigravity 适合在授权工作区内进行工程勘探、实现、修复、终端验证和多文件协同。

- 执行前读取根 AGENTS.md、编排仓库 ACTIVE_TASK、state、项目 Adapter 和文件白名单。
- 当前模型 ID、思考档位、文件/终端/网络/服务权限逐项核验；不得根据 Profile 名称推断。
- 领取 writer_lease 后再修改；Reviewer 必须排除所有实质参与被审产物编写的模型。
- 完成后提供真实 Git SHA、工作区状态、完整 Diff、实际命令与退出码、脱敏日志和未执行项。
- 网页端不能访问的本地证据必须通过安全补丁或提交文件提供；证据不足时暂停。

Antigravity 是客户端入口，不是新的研发模式。遵循 HYBRID / GPT_FULL / GEMINI_FULL 和统一 handoffs 状态机。

## 统一操作入口

逐棒接手和交回流程见 [网页端与客户端接力实操手册](../../docs/网页端与客户端接力实操手册.md)。领取租约前核验任务指针、基线、工具权限和文件白名单；同一文件范围禁止多客户端并发写入。


## 自动化 Runtime 安全规则

Runtime 只能通过 `runtime/cli/antigravity.py` 构造命令，并验证当前用户的 `~/.gemini/antigravity-cli/settings.json`。

- `--effort xhigh` 表示 Extra High。
- 只有账户资格、CLI 版本、OS 平台、sandbox 和 permission deny 均通过验证后，才可请求 `--mode=auto --sandbox`。
- headless auto-mode 在沙箱不可用时可能回退到默认模式；不能将参数存在或退出码为 0 当作沙箱证据。
- fine-grained permissions deny 必须包含 `unsandboxed(*)`、`read_url(*)`、`execute_url(*)`、`mcp(*)` 和高风险命令禁止规则。可参考 `templates/antigravity-safe-settings.json`。
- 不自动修改全局 settings；不使用 `--dangerously-skip-permissions`。
- Windows 当前由 Adapter 明确阻断无人值守执行，直到 Windows permission/sandbox provider 和 OS build 实测完成。

当前没有可信 Sandbox Provider，AGY 实际执行保持 BLOCKED。
