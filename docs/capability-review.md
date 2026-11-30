# 工作台能力复核

本轮基于 GitHub main 的真实目录与文件进行静态盘点和结构调整。已逐项回读 18 个根级 Skill 和 24 个垂直 Skill 的 frontmatter/name/目录对应关系；未执行本地 Python 校验脚本、客户端原生安装、业务构建、服务联调或 CI/CD。

| 能力 | 当前文件基线 | 状态 |
|---|---|---|
| 通用 Skills | 18 个根级 Skills | 已建立 |
| 金融领域 | 12 个金融 Skills + Adapter/References/Templates/Scripts/Roles | 已建立 |
| AI 职达 | Adapter + 通用 Skill 映射 | 已归纳 |
| 法律/写作/短剧 | 各 4 个领域 Skills | 已迁移 |
| 重复通用 Skills | feature-delivery、code-review、test-plan、security-review、release-checklist 等 | 合并至通用主控/审查/测试/交付 |
| 旧 Codex + DeepSeek 包装 | 独立 plugin manifest、安装器、重复角色和文档 | 领域资产迁移后删除 |
| 客户端 | ChatGPT、Claude、Codex、Gemini、Antigravity | 提供接入说明；真实客户端能力需分别验证 |
| 校验/打包 | validate_skills.py、package_clients.py | 已更新；本地运行待验证 |

Finance 生产边界：数据来源/时间/单位/修订/算法/参数/规则版本可追溯；缺失或冲突 fail-closed；禁止未来函数；账户/账本/风控由可信服务端确定性执行；MCP 不持有交易账本、不执行委托；Frontend 不直连 MCP。AI 专家意见不替代真实交易员对关键规则的确认。

## 未验证项
- 本地运行 Python 校验和打包脚本。
- ChatGPT/Claude/Codex 原生 Skill 安装。
- Gemini/Antigravity 当前模型身份、档位、文件和终端权限。
- Finance 领域脚本在真实项目测试数据上的行为。
- 任何业务服务、数据库、行情同步、策略计算、账户操作和生产部署。
