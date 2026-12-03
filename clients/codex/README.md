# Codex 客户端接力

Codex 适合真实仓库探索、代码修改、Git 操作、Diff 采集、测试和联调准备。

## 接手与交回

- 接手前读取编排仓库 handoffs/ACTIVE_TASK.json、state.json、项目 Adapter 和授权文件范围。
- 对每个仓库核验 remote URL、当前分支、完整 HEAD SHA、git status、staged/unstaged/untracked 文件。
- 只修改 state 授权的文件范围；同一任务同一批文件只允许一个主写者。
- 测试/构建/服务调用只在任务明确授权时执行，记录命令、环境、退出码、日志路径和未执行项。
- 交回网页端前生成真实 Diff 和 SHA-256，排除密钥、环境变量、账户数据和个人路径。
- 更新任务 state、evidence-bundle、next-prompt，并释放 writer_lease。

工作台脚本：python3 scripts/build_handoff.py --project-root PATH_TO_REPO --task-id TASK-YYYYMMDD-TOPIC。

## 统一操作入口

逐棒接手和交回流程见 [网页端与客户端接力实操手册](../../docs/网页端与客户端接力实操手册.md)。桌面端交回时必须提供完整 SHA、工作区状态、脱敏 Diff/哈希、实际测试命令与退出码，并释放 writer_lease。


## 自动化 Runtime 安全规则

Runtime 只能通过 `runtime/cli/codex.py` 构造命令，并由 `runtime/os_adapter.ProcessSupervisor` 管理进程。

- Reviewer / Planner 必须使用 `--sandbox read-only`。
- Implementer / Tester 只能使用 `--sandbox workspace-write`，并覆盖 `sandbox_workspace_write.network_access=false`。
- 使用 `--ask-for-approval never`，任何超出沙箱的请求都失败关闭，不等待无人值守审批。
- 使用 `--ephemeral` 和固定 `--cd`。
- 禁止 `--yolo`、`--full-auto`、`danger-full-access` 和绕过审批参数。
- 不把请求的 model_id 当成真实运行模型身份。
- CLI 参数存在不代表沙箱已生效；没有可信 Sandbox Capability 时不得启动执行。

当前 Runtime 尚未接入真实 Sandbox Provider，以上命令只作为受控参数规范，不应手工当作生产无人值守命令执行。
