# ChatGPT 网页端接力

适合需求澄清、研究、产品/金融规则设计、文档产出、独立设计/代码审查和业务验收。

## 接手桌面端任务

1. 确认 GitHub 连接已授权访问编排仓库和任务涉及的业务仓库。
2. 读取 handoffs/ACTIVE_TASK.json、state.json、evidence-bundle.md 和 next-prompt.md。
3. 以 state.repos 中的完整 SHA 为审查基线；审查代码时读取对应 Commit 的真实 Diff 和相关源码。
4. 如果证据包只包含本地路径、未提交改动或无法访问的日志，标记 blocked / evidence_missing，要求桌面端补充，不得推断通过。
5. 将 Review 写入任务 reviews/，更新状态与下一棒指针。

网页端不会自动获得桌面文件系统、终端、服务或数据库权限。已连接 GitHub 也不代表能读取未推送的本地改动。

## 统一操作入口

逐棒接手和交回流程见 [网页端与客户端接力实操手册](../../docs/网页端与客户端接力实操手册.md)。网页端 Review 必须基于可读取的提交 SHA、Diff 和上下文；本地证据缺失时标记 blocked，不以摘要替代代码证据。
