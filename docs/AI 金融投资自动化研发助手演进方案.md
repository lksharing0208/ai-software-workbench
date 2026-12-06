# AI 金融投资自动化研发助手演进方案

> 定位：在保留现有 AI 金融投资研发助手的前提下，新增独立的金融自动化研发流程。
> 目标仓库：`lksharing0208/ai-software-workbench`。
> 当前状态：Finance plan-only；计划内核已存在，真实自动写入仍受安全门禁阻断。

## 一、建设目标

将现有 AI 金融投资研发助手升级为可选的 AI 金融投资自动化研发助手，但不是替换现有助手，也不是把所有金融任务强制改成自动化。

现有助手继续负责交互式需求澄清、金融专业角色协作、策略/数据/风控评审、人工裁定、网页端/客户端接力和现有交付。新增自动化流程负责在用户明确授权后，根据冻结计划自动推进金融软件研发、测试、独立 Review、整改和交付。

## 二、现有资产复用

自动化金融研发助手复用当前 `verticals/finance/`：
- `DOMAIN.md`：金融数据、策略、账户、MCP、Front/Backend 边界和风险红线；
- `adapter.yaml`：保留给现有交互式 AI 金融投资研发助手，不修改其默认语义；
- 12 个金融专业 Skills：交易员专家、数据验证、市场研究、量化研究、策略设计/验证、情景风险、组合风险、账户账本、MCP 集成、交易复盘、生产就绪；
- `references/`：数据契约和生产审查清单；
- `templates/`：策略规格、交易员 Review、任务简报和验收模板；
- `scripts/`：金融确定性数据校验工具。

不得复制一套金融 DOMAIN 或重复实现 12 个金融 Skills。通用研发阶段仍由 Workbench 通用 Skills 定义；自动化 Runtime 只负责调度和执行。

## 三、独立自动化 Adapter

新增 `verticals/finance/automation-adapter.yaml`：
- `enabled: true`、`planning_enabled: true`、`execution_enabled: false`；执行须待通用 Runtime 安全门禁、独立验证及授权完成；
- `handoff_root: automation/handoffs`；
- 计划、任务状态、活动指针、Review 和证据独立保存；
- 目标仓库从具体 Finance Project Adapter 读取，不在领域包中硬编码猜测；
- 默认 main-only，不创建临时分支；
- 不自动执行 CI/CD、生产写入、生产 DDL、部署和真实交易。

## 四、目标研发闭环

```text
自然语言金融研发目标
  -> Finance 项目基线勘探与多仓 SHA 冻结
  -> 需求/交易场景/量化/风控规则梳理
  -> 金融概要与详细设计
  -> 独立设计 Review
  -> MCP / Backend / Front 分仓实施
  -> 金融数据、策略、账本、API、MCP 专项确定性验证
  -> 独立代码 Review
  -> Findings 修复与受影响测试复跑
  -> 金融业务验收与生产就绪审查
  -> 人工授权后的 main 交付
```

跨仓按真实契约依赖推进。MCP Finance Data 负责行情、指标和研究证据；Backend 是账户、持仓、交易计划、账本和组合风控权威入口；Frontend 只通过 Backend 访问业务数据，不直连 MCP。

## 五、Finance 自动化专属质量门禁

| 领域 | 必须验证 |
|---|---|
| 数据 | 来源、交易日、时区、as-of、复权、单位、覆盖率、新鲜度、修订和质量 |
| 量化 | 指标公式、参数、样本、PIT、未来函数、幸存者偏差和可复现性 |
| 策略 | 冻结规则、状态机、入出场、失效条件、费用滑点、成交假设 |
| 账户账本 | 用户/账户隔离、金额精度、事务、幂等、并发、对账和审计 |
| MCP | 工具契约、scope、只读/写隔离、分页、数据溯源和内部网关 |
| Front/Backend | Front 不直连 MCP；业务计算和风控由 Backend 权威执行 |
| 生产 | 监控、数据质量、规则哈希、生效日期、迁移/回滚和运行手册 |

AI 交易员专家输出不能代替真实交易员或业务负责人签署。

## 六、必须保留的人工门禁

- 策略规则和指标阈值变更；
- 账户、资金和权限边界变化；
- 风控放行逻辑变化；
- 历史数据重写、生产 DDL 和生产数据写入；
- 券商订单、资金划转和真实交易；
- 部署、发布和 CI/CD；
- 缺少可信数据、模型身份或独立 Reviewer 的情况。

自动化研发只自动化金融软件工程，不获得实盘交易权限，不承诺投资收益。

## 七、分阶段演进

| 阶段 | 交付 | 退出条件 |
|---|---|---|
| A | 通用 P0 状态和身份修复 | F01/F02 独立 Review 通过；F03 未关闭前保持禁止无人值守 |
| B | Finance Automation Adapter | 引用既有 Finance 资产；独立状态根；项目仓库范围明确 |
| C | 金融 `/plan` | 只读勘探、多仓 SHA 冻结、任务 DAG、金融门禁和人工审批矩阵完整 |
| D | 金融 `/goal` | 只在隔离 worktree 实施，完成确定性测试和独立 Review |
| E | 多仓联调与验收 | MCP/Backend/Front 契约一致，金融专项验收通过 |
| F | 受控试点 | 先低风险任务，记录真实用量、缺陷、返工和验收数据，再逐步扩展 |

## 八、当前状态与禁止事项

当前已有 Finance 领域包、交互式助手、计划内核和 CLI 安全原语；真实 OS Sandbox、可信身份及正式执行链仍需验证。新 Adapter 仅允许 plan-only。不得将设计文件或插件安装视为自动执行上线。

保持 main-only；不创建新分支；不执行 CI/CD；不自动 push/merge；不自动部署；不执行生产 DDL、资金写入和真实交易。

## 九、参考资产

- `verticals/finance/DOMAIN.md`
- `verticals/finance/adapter.yaml`
- `verticals/finance/README.md`
- `docs/AI 金融投资研发助手 — 自动化全链路实施升级计划.md`
- `docs/双轨研发流程与垂直领域自动化扩展规范.md`
- `docs/多引擎多终端自动化研发实施计划.md`


## 十、当前实施状态：Finance 计划模式

本轮已新增 `runtime/adapters/finance.py`，并将 `verticals/finance/automation-adapter.yaml` 调整为 **planning_only**：

- `enabled: true`：允许用户显式选择金融自动化研发的计划模式；
- `planning_enabled: true`：可创建只读勘探与研发计划；
- `execution_enabled: false`：禁止启动 Agent 自动写入；
- 仓库路径、main SHA 和允许文件范围必须来自目标项目的真实 Project Adapter；不硬编码猜测 ai-finance-front/backend/MCP 仓库路径；
- 复用现有 Finance DOMAIN、12 个专业 Skills、References、Templates 和 Scripts；
- 计划门禁包含数据血缘、PIT、策略冻结、账本权威、MCP scope、独立策略/账本 Review；
- 真实交易、账户资金写入、生产 DDL、CI/CD、部署、push/merge 始终禁止。

通用 Runtime 已有 `create_plan` / `execute_goal` API，但尚无 `wb plan` / `wb goal` 命令包装器。当前 `execute_goal` 因 Finance execution disabled、可信 Sandbox/Approval/Model Identity Provider 缺失而 BLOCKED。新增测试尚未执行，不能标记生产就绪。

## 十一、独立 Skills 插件入口

[AI金融自动化研发](../clients/chatgpt/ai-finance-investment-automation-rd/README.md) 提供四个薄 Skills：主控、计划、执行门禁和 Review 交付。`/plan`、`/status`、`/resume`、`/refine` 仅按真实能力规划或只读核验；`/goal` 当前只做执行资格判断，不能启动自动写入。所有命令是对话入口，不宣称已实现原生 CLI slash command。项目业务仓库由真实 Adapter 决定。

现有 `runtime/auto` 的 `auto/<TASK_ID>` 分支交付与 main-only 冲突，禁止插件调用该 Runner；独立状态根、真实 OS 安全链、可信模型身份和审批未关闭前保持 BLOCKED。当前插件不增加底层 Runtime 权限。通用执行与验收统一引用 [Codex-AGY 基线](Codex-AGY%20双终端全流程自动化研发演进方案.md) 和 [实施计划](多引擎多终端自动化研发实施计划.md)。
