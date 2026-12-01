# Gemini 网页端接力

适合需求澄清、金融场景分析、量化规则审查、概要设计和独立 Review。

接手时读取 ACTIVE_TASK、state、证据包和项目 Adapter；按完整 Commit SHA 审查已提交内容。网页端不能默认访问 Codex/Antigravity 的本地工作区、未提交文件或终端日志。若需要审查本地改动，要求桌面端提交安全 Diff/补丁和可复核运行证据。

GEMINI_FULL 模式必须由同一引擎内未参与被审产物编写的不同模型独立审查。Neon、Carbon 等仅是逻辑 Profile；必须在当前客户端核验实际模型 ID、思考档位和工具权限。