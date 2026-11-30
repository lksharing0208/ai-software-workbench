# Finance Vertical Pack

AI 金融投资研发助手领域扩展包。通用研发链路由根级 `skills/` 承担；本目录只提供金融业务事实、专业审查和金融专项门禁。

## 加载顺序
1. 读取 `DOMAIN.md` 与 `adapter.yaml`。
2. 核验目标项目最新 Specs、AGENTS、源码和多仓调用边界。
3. 按任务加载一个主通用 Skill，再加载 1–2 个相关 Finance Skills。
4. 需求/功能/UI 任务优先 `finance-trader-expert`；量化/策略任务按需加载 quant/strategy Skills；账户/MCP/生产任务加载对应专项 Skills。
5. 所有数据、策略、账户和风险结论都必须保留来源、时点、版本和证据。

## 目录职责
- `skills/`：12 个金融专业工作流；交易员、量化研究和风控角色视角已分别合并进对应 Skills，不再维护重复的 `roles/` 文件。
- `references/finance-data-contract.md`：数据来源、时序、质量和可复现性语义清单。
- `references/production-review-checklist.md`：跨数据、策略、账本、MCP 和运行的生产审查清单。
- `templates/`：策略规格、Trading Domain Pack、交易员评审和业务验收模板。
- `templates/dual-engine-screener-implementation-prompt.md`：GPT + Gemini 双引擎选股模块实施提示词，包含现有终端/模型/思考等级路由、Skills 编排、P0–P8 阶段任务、独立盲审、测试联调和验收启动指令。
- `scripts/validate_market_csv.py`：只检查本地 CSV 的基本字段、时间戳、证券代码和价格格式；不核实来源真实性、实时性、复权、币种、交易日历或数据完整性。

金融数据、策略、账户和风险结论必须以目标项目当前确认的 Specs、真实源码和授权数据为准。生产审查清单不是动态验证或上线批准。
