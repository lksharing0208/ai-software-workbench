# AI Software Workbench 统一入口

所有研发任务从 ai-rd-workflow 进入；先核验目标仓库、分支、提交、工作区和授权范围，再按 intent-router 选择一个主 Skill。

## 通用与垂直领域分层
- 根目录 skills/ 是唯一通用研发 Skill 源。
- verticals/<domain>/ 保存领域规则、专属 Skills、参考资料、模板和确定性脚本。
- 目标业务仓库通过项目 Adapter 声明启用哪些领域包；未声明的领域不得自动加载。
- 领域 Skills 扩展通用流程，不复制需求、架构、实现、Review、测试和交付等通用阶段。
- 真实源码、当前契约、用户确认的业务规则优先于历史摘要、样例和模型推断。

## 执行规则
- 单阶段任务只加载一个主 Skill，辅助 Skill 按需加载；全链路任务按阶段渐进加载。
- 同一批文件只指定一个主写者；Reviewer 对被审产物只读。
- 记录 CONFIRMED、INFERRED、UNKNOWN、MIRROR_ONLY，缺证据不得猜测。
- 任务复杂度 S0–S3 与风险 L1–L4 分开判断。
- GPT_FULL / GEMINI_FULL 模式下，评审者必须是同一引擎内未参与被审产物编写的不同模型；无合格评审者时暂停。
- HYBRID 模式按任务计划分配 GPT/Gemini，并记录每个产物的实际作者及评审者。
- 静态 Review、测试执行、服务联调和业务验收是不同证据，不得互相替代。
- 未经明确授权不执行生产写入、资金/交易操作、破坏性数据变更、Git push/merge、发布或 CI/CD。

## 任务与交付
跨阶段任务在业务仓库既有任务根维护 task.md、checkpoint.md、review.md、delivery.md。恢复前核对真实 HEAD、工作区和新 Diff；每次检查点只保留一个 next_action。交付必须区分 completed、verified、not_verified、blocked。

详细规范见 docs/通用 Skills 链路实施规范.md、docs/垂直领域生产级 Skills 方案.md 和 docs/通用 Skills 生成垂直领域教程.md。


## 网页端与桌面端接力

- 跨客户端接力统一遵循 [网页端与客户端协同接力规范](docs/网页端与客户端协同接力规范.md)；Schema 以 templates/handoff-state.schema.json 为准。
- 一个跨阶段任务只在编排仓库维护 handoffs/ACTIVE_TASK.json 和 handoffs/<TASK_ID>/；子仓库不得复制 LATEST_*.md、handoff-packs 或多个活动指针。
- 每棒读取 state.json 后核验真实仓库 URL、分支、完整 40 位 SHA、工作区状态、授权范围和模型身份；基线变化时暂停。
- 网页端不可默认读取本地未提交文件；桌面端交网页端审查必须提供可读取的真实 Diff 与运行证据。
- 同一文件范围单写者；Reviewer 只读。模型 Profile 不等于实际模型 ID，无法核验时不得签署独立 PASS。

## 双轨研发流程边界

- 默认入口 `ai-rd-workflow` 继续服务现有交互式 AI 研发助手；它保持人工可控、阶段可接力的原有工作方式，不自动切换到 Runtime。
- AI 自动化研发流程是独立产品流程，只有用户明确选择自动化入口（例如未来的 `wb plan` / `wb goal`）且 Runtime 已实现、授权和门禁通过时才运行。
- 两套流程共享根级 Skills、领域知识、项目事实和经验证的确定性工具；不得共享或覆盖彼此的活动任务指针、任务状态、计划、租约和 Review 历史。
- 现有助手状态根保持 `handoffs/`；自动化流程使用独立的 `automation/handoffs/`。新增自动化能力不得迁移或重写现有助手任务。
- 修改共享资产前必须验证交互式助手与自动化流程的兼容性；只影响单一流程的缺陷在该流程边界内修复，不为统一而强行合并实现。
- 垂直领域由 `verticals/<domain>/DOMAIN.md` 和领域资产提供；自动化领域适配采用可选的 `automation-adapter.yaml`，不修改既有 `adapter.yaml` 的助手默认语义。
