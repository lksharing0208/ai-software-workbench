# 金融领域扩展包

AI 金融投资研发助手领域扩展包。通用研发链路由根级 skills/ 承担；本目录只提供金融业务事实、专业审查和金融专项门禁。

## 加载顺序
1. 读取 DOMAIN.md 与 adapter.yaml。
2. 核验目标项目当前演进基线、最新 main、AGENTS、源码、数据库迁移和多仓调用边界。
3. 按任务加载一个主通用 Skill，再加载 1–2 个相关 Finance Skills。
4. 需求/功能/UI 任务优先 finance-trader-expert；量化/策略任务按需加载 quant/strategy Skills；账户/MCP/生产任务加载对应专项 Skills。
5. 所有数据、策略、账户和风险结论必须保留来源、时点、规则哈希和证据。

## 目录职责
- skills/：十二个金融专业工作流。
- references/finance-data-contract.md：数据来源、时序、质量和可复现性语义清单。
- references/production-review-checklist.md：跨数据、策略、账本、MCP 和运行的生产审查清单。
- references/trading-domain-pack-template.md：交易领域知识登记模板。
- templates/：策略规格、交易员评审、UI/UX 审查、业务验收和任务简报模板。
- templates/十五五核心板块候选池实施任务.md：当前核心主题候选池实施交接任务。
- templates/dual-engine-screener-implementation-prompt.md：历史英文入口，转向中文任务模板。
- scripts/validate_market_csv.py：只检查本地 CSV 基础结构，不核实来源真实性或数据新鲜度。

## 基线与输出规范
当前用户决策优先；当前演进基线优先于历史文件。历史文件保留原文，不得覆盖新裁决。新输出文档不写文档版本号；文件名和普通业务名称优先中文，类名、函数名、字段、API、枚举和任务标识保留英文原名。每份交付末尾列出实际参考基线文件。


执行前读取《基线演进与中文交付规范.md》。当前选股任务先独立设计审查，不直接执行实施模板。

## 自动化研发助手扩展（独立流程）

现有 `adapter.yaml` 继续服务交互式 AI 金融投资研发助手，不因自动化研发而修改或迁移。新增 `automation-adapter.yaml` 作为独立的金融自动化研发适配入口，当前 `enabled: true` 仅开放 plan-only 计划能力，`execution_enabled: false`。

自动化流程复用本目录的 DOMAIN、12 个金融 Skills、References、Templates 和 Scripts，但任务状态根使用 `automation/handoffs/`，不共享现有助手的 `handoffs/ACTIVE_TASK.json`。启用前必须完成通用 Runtime P0/P1、Finance 专项门禁和真实多仓验证。详见 [AI 金融投资自动化研发助手演进方案](../../docs/AI%20金融投资自动化研发助手演进方案.md)。


## AI 金融投资自动化研发助手（计划模式）

- `automation-adapter.yaml` 是独立自动化入口；现有 `adapter.yaml` 和交互式 AI 金融投资研发助手不变。
- 当前仅启用显式选择的 plan-only 能力：`planning_enabled: true`、`execution_enabled: false`。
- 仓库、main SHA、路径 allowlist 必须从目标项目 Project Adapter 读取；领域包不硬编码仓库路径。
- 复用同一份 Finance DOMAIN、12 个金融 Skills、References、Templates 和 Scripts。
- 真实 Agent 执行仍 BLOCKED；不得自动下单、资金写入、生产 DDL、CI/CD 或部署。
