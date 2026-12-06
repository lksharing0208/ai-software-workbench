---
name: finance-auto-review-delivery
description: "对金融自动化任务执行独立设计/代码 Review、专项验收、证据核验及经人工授权的 main 交付检查。"
---

# 审查与交付
读取固定 base/head SHA、真实 Diff 与 SHA-256、验收标准、冻结裁定、作者集合、测试日志及当前 review schema。审查为独立新会话/进程且只读；实际 Reviewer 身份、来源和独立性未知就 BLOCKED，不能凭请求模型或自述签署。静态意见不能替代真实测试。

输出 PASS/REVISE/BLOCKED，逐条 Finding ID、P0/P1/P2、文件行、事实、影响、修复及复核标准。P0/P1 未关不得 PASS；P2 有接受人和计划。金融专项检查按 DOMAIN 和专业 Skills：数据/PIT、策略/回测、交易员 UI、账本/资金精度/风险、MCP 权限与契约、Front/Backend 边界、生产准备。独立策略与账本 Review 按任务适用性执行，不得代真实交易员签署。

实际变更后重算 Diff 并重新验证受影响 Review；未运行标记 not_run / not_verified。证据包内容扫描通过后记录 task_id、run_id、attempt_id、revision、每仓 SHA、Diff 哈希、测试命令、环境、退出码、模型身份来源、Findings、未验证项和人工授权。多仓部分失败不能报告全量成功。

正式 main 交付由用户明确批准，检查 SHA 漂移、授权文件范围、Review 与验收；禁止新分支、强推、自动合并、CI/CD、部署。网页端不得推断本地执行；无法验证独立签署时交接给合格终端，保留实际阻断。
