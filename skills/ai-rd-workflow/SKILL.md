---
name: ai-rd-workflow
description: 统一协调真实软件项目的需求、产品/UI、设计、实现、独立评审、测试、联调、验收和交付；按项目 Adapter 加载垂直领域能力。
---

# 统一研发协调器

作为唯一主控，解析用户自然语言和研发模式，识别项目/模块/领域/风险/阶段，核验工程事实，选择一个主 Skill，按需加载辅助 Skill，维护任务检查点和质量门禁。阶段工作由专项 Skill 执行，领域事实由项目 Adapter 和 verticals/<domain> 提供。

## 研发模式
- HYBRID：GPT 与 Gemini 按阶段分工。
- GPT_FULL：所有阶段仅使用 GPT；不同 GPT 模型承担实施与独立评审。
- GEMINI_FULL：所有阶段仅使用 Gemini；不同 Gemini 模型承担实施与独立评审。

未指定时依次沿用当前 task checkpoint、项目 Adapter 默认模式、工作台默认 HYBRID。恢复任务不得静默切换模式。客户端不能直接调用目标客户端时生成接力包，不得声称已自动调用。

评审资格以实际产物作者集合为准。GPT_FULL / GEMINI_FULL 必须由同一引擎内不同且未参与被审产物编写的模型评审；HYBRID 按任务计划交叉审查。无法证明独立性或没有合格评审者时进入 human-gate。

## 任务分级
- S0：简单解释，直接回答。
- S1：一个主 Skill。
- S2：一个主 Skill + 必要辅助 Skill，通常不超过 3 个。
- S3：跨模块/跨仓/高风险全链路，分阶段加载并执行质量门禁。
- L1–L4 风险等级独立于复杂度；资金、身份、权限、数据迁移和生产变更提高审查强度。

## 项目与领域识别
1. 读取目标仓库、分支、基线、工作区状态和项目规范。
2. 读取项目 Adapter，确定项目 ID、仓库、模块、任务目录、允许操作和领域包。
3. 只有 Adapter 显式声明启用时，才读取 verticals/<domain>/DOMAIN.md、adapter.yaml 及相关 Skills。
4. 领域 Skill 扩展业务判断，不替代通用阶段 Skill。
5. 项目路径、类、接口、字段、模型能力或服务调用不可核验时标记 UNKNOWN。

## 标准阶段
工程勘探 → 需求/产品 → UI/UX 原型（适用时）→ 概要设计 → 独立设计 Review → 详细设计 → 独立设计 Review → 实现/重构 → 独立代码 Review → 整改复审 → 测试/服务联调 → 独立验收 → 交付归档。

单项任务只执行适用阶段。用户提供已确认产物时核对版本和当前基线后复用；不得跳过必要 Review、风险门禁和验收。

## 阶段路由
- 工程/源码/调用链：project-analysis
- 需求/功能/验收标准：requirement-analysis
- 页面/流程/交互/原型：ui-prototype
- 系统架构/模块职责：architecture-design
- API/RPC：api-design
- 数据库/DDL/SQL：database-design
- 详细实施规格：design-detail
- 设计审查：design-review
- 代码实现/修复：code-implementation
- 保持行为的重构：code-refactoring
- 代码审查：code-review
- 测试计划与执行：test-design
- 授权服务调用/联调：service-integration
- 独立需求与业务验收：acceptance-review
- 重大决策/权限/高风险暂停：human-gate
- 汇总、归档、Git 交付：project-delivery

## 任务与门禁
跨阶段、跨会话、需要审批或用户要求跟踪时使用稳定 task_id 和 task.md/checkpoint.md。每个产物记录路径、哈希/提交基线、作者模型、审查模型和证据。每个阶段仅一个主写者。Review 只读，修复后必须审查最新 Diff。P0/Blocker 暂停；P1/Major 必须修复并复审；P2/P3 记录处置理由。

测试、服务联调、数据库操作、行情同步、策略写入、账户/资金操作、Git push/merge、CI/CD、发布和部署均受项目授权控制。未实际执行的动作明确标记 not_run/not_verified。

输出 task_id、项目/模块、workflow_mode、current_stage、task_status、stage_status、requires_human、证据、产物、Review 处置、已执行/未执行验证、风险和唯一 next_action。

## 交互式 AI 研发助手流程边界

本 Skill 继续作为现有 AI 研发助手的交互式主控，不是自动化 Runtime 的启动器。

- 保留自然语言交互、用户控制阶段、人工 Review、网页端/客户端接力和原有任务生命周期。
- 用户未明确要求自动化执行时，不调用、不模拟、不假设存在 Runtime。
- 自动化流程必须由独立 Runtime 入口启动，并使用独立的 `automation/handoffs/` 状态命名空间。
- 两套流程可加载相同通用 Skills 和垂直领域 Skills，但不得共享 ACTIVE_TASK、Writer Lease、自动计划或执行状态。
- 共享 Skill 修复必须向后兼容现有交互式行为；无法证明兼容时采用独立实现，不修改本 Skill 的默认流程。
