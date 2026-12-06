# 权威基线索引
仓库：https://github.com/lksharing0208/ai-software-workbench
本次设计读取快照：`0c4eeb3c786be36abf821d3a4102f4df235215b2`；每个新任务读取真实 main 后冻结完整 SHA，不能把快照当最新。

按需读取（仓库根相对路径）：
- docs/Codex-AGY 双终端全流程自动化研发演进方案.md：安全、状态机、CLI、Review、交付基线。
- docs/多引擎多终端自动化研发执行架构方案.md；docs/多引擎多终端自动化研发实施计划.md：拓扑、角色和实施阶段。
- docs/多模型路由与成本控制规范.md；docs/双轨研发流程与垂直领域自动化扩展规范.md：模式与隔离。
- docs/AI 金融投资自动化研发助手演进方案.md；verticals/finance/automation-adapter.yaml；verticals/finance/DOMAIN.md；verticals/finance/skills/；skills/：领域和现有 Skills。
- docs/自动化执行安全底座实施与验收.md；docs/通用 Runtime 计划编排实施与验收.md；docs/reviews/：证据和未关闭项。
- runtime/README.md；runtime/auto/README.md：不同实现轨道；当前 auto 特性分支模式不可用于 main-only。
- 目标业务 Project Adapter、实际源码、当前 Specs、已确认人工裁定：业务权威；冲突记录后阻断，不擅自选择。

本插件只含 Skills，无本地 CLI bridge、MCP server 或新权限。用户需在实际客户端连接获准仓库和工具；当前支持只读计划、审查意见和交接，真实自动写入 BLOCKED。
