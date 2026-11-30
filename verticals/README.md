# 垂直领域能力包

通用 Skills 维护在根目录 `skills/`；领域包按需加载，不能复制通用阶段。项目 Adapter 决定是否启用某个领域。

| Domain | 内容 |
|---|---|
| finance | 12 个金融专业 Skills、数据/策略/风险/交易知识、审查清单和模板 |
| zhida | AI 职达项目规则、四项目域映射和通用 Skills 路由 |
| legal | 法规检索、合同审查、版本差异和风险备忘录 |
| writing | 研究简报、提纲初稿、事实核查和编辑审校 |
| short-drama | 概念、分集、剧本分镜和连续性审查 |

标准目录：`DOMAIN.md`、`adapter.yaml`、`skills/<skill-id>/SKILL.md`，以及按需使用的 `references/`、`templates/`、`scripts/`。角色视角优先合并进专业 Skill，不单独复制一份角色说明。领域知识与领域 Skills 采用渐进加载，不得在一个项目中无差别加载所有领域。

迁移素材的许可证与归属见 [notices/codex-deepseek-MIT.txt](../notices/codex-deepseek-MIT.txt)。
