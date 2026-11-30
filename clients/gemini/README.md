# Gemini 客户端适配

Gemini 模型 ID、思考档位、上下文窗口和工具能力以当前客户端实际可选项为准；本仓库不固定模型别名，也不推断账号订阅权限。

适合需求澄清、金融交易场景分析、量化规则审查、概要设计和独立 Review。执行前读取 task_id、workflow_mode、项目 Adapter、当前阶段、基线和验收标准。只加载当前阶段通用 Skill 与 Adapter 声明的垂直 Skill。

GEMINI_FULL 模式中，实施与独立 Review 必须使用同一引擎内不同且未参与被审产物编写的模型。网页端不能读取的本地仓库内容，必须通过授权连接或明确提供文件/差异。输出 changed_files（如有）、evidence、review_findings、risks、not_verified 和 next_action。

本文件定义接力方式，不代表 Gemini 网页端具备 Codex/Antigravity 的本地文件系统或终端权限。
