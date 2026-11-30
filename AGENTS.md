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
