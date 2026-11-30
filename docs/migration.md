# 工作台迁移与清理记录

## 统一原则
- 根目录 skills/ 是通用研发 Skills 唯一源。
- verticals/<domain>/ 保存可复用领域知识、领域 Skills、模板、脚本和 Adapter。
- 业务项目 Adapter 保存项目专属事实和规则，不把私有业务源码复制进工作台。
- 客户端只负责 Skill 发现/打包/接力，不维护通用研发流程副本。

## 来源归纳
| 来源 | 可复用内容 | 归属 |
|---|---|---|
| 工作台根级 15 Skills | 主控、路由、需求、分析、架构、API/DB、实现、Review、测试、门禁、交付 | 保留并扩展为 18 个通用 Skills |
| AI 职达研发助手 | 主控、七阶段工作流、真实源码证据、租户/身份/资产规则 | 通用阶段映射至根级 Skills；项目规则归 verticals/zhida |
| AI 金融投资研发助手 | 金融协调器、数据时序、策略/账户/风险、双引擎、P0–P3 Review、恢复门禁 | 通用阶段映射至根级 Skills；金融专属检查归 verticals/finance |
| 旧 Codex + DeepSeek 插件 | 金融/法律/写作/短剧领域 Skills、场景规则和领域脚本 | 迁移到 verticals/；Codex/DeepSeek 专属插件包装删除 |

## 去重映射
| 旧入口 | 统一维护位置 |
|---|---|
| AI 职达 ai-zhida-dev-workflow / 金融 finance-dev-coordinator | skills/ai-rd-workflow |
| 两领域 req-clarify | skills/requirement-analysis + 领域规则 |
| 两领域 design-outline | skills/architecture-design + 领域规则 |
| 两领域 design-detail / design-review | skills/design-detail / skills/design-review |
| 两领域 code-implement / code-review | skills/code-implementation / skills/code-review |
| 两领域 human-gate | skills/human-gate + 领域门禁 |
| feature-delivery | ai-rd-workflow + requirement/design/implementation/review/delivery |
| programming-test-plan | skills/test-design |
| programming-security-review | skills/code-review/references/security-checklist.md |
| bug-investigation | skills/project-analysis 的故障调查模式 |
| release-checklist | skills/project-delivery + templates/release.md |

迁移自 MIT 来源的实质内容继续保留原许可声明，见 notices/codex-deepseek-MIT.txt。
